"""Servicios de aplicación: aquí viven las reglas de negocio de Piggi.

La interfaz web solo llama a estos servicios; así la lógica se puede probar
con pytest sin abrir el navegador.
"""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional

from . import config
from .calculadora import TIPOS_HORA, CalculadoraHorasExtra
from .excepciones import (ErrorAutenticacion, ErrorPermiso, ErrorValidacion,
                          RecursoNoEncontrado)
from .modelos import (EstadoSolicitud, Intervalo, ResultadoCalculo, Rol,
                      SolicitudHoras, Usuario)
from .repositorios import (RepositorioAuditoria, RepositorioNotificaciones,
                           RepositorioSolicitudes, RepositorioUsuarios)
from .seguridad import GestorClaves

PATRON_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ServicioAutenticacion:
    def __init__(self, usuarios: RepositorioUsuarios, auditoria: RepositorioAuditoria) -> None:
        self._usuarios = usuarios
        self._auditoria = auditoria

    def iniciar_sesion(self, correo: str, clave: str) -> Usuario:
        if not correo or not clave:
            raise ErrorAutenticacion("Ingresa tu correo y tu contraseña.")
        usuario = self._usuarios.buscar_por_correo(correo)
        # Mismo mensaje si falla el correo o la clave: no revela qué cuentas existen.
        if usuario is None or not GestorClaves.verificar(usuario.hash_clave, clave):
            raise ErrorAutenticacion("Correo o contraseña incorrectos.")
        if not usuario.activo:
            raise ErrorAutenticacion("Tu usuario está inactivo. Contacta a talento humano.")
        self._auditoria.registrar(usuario, "Inicio de sesión", "Ingreso al sistema")
        return usuario

    def cerrar_sesion(self, usuario: Usuario) -> None:
        self._auditoria.registrar(usuario, "Cierre de sesión", "Salida del sistema")


@dataclass
class Validacion:
    errores: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def es_valida(self) -> bool:
        return not self.errores


class ServicioSolicitudes:
    def __init__(self, solicitudes: RepositorioSolicitudes, usuarios: RepositorioUsuarios,
                 notificaciones: RepositorioNotificaciones, auditoria: RepositorioAuditoria,
                 calculadora: CalculadoraHorasExtra) -> None:
        self._solicitudes = solicitudes
        self._usuarios = usuarios
        self._notificaciones = notificaciones
        self._auditoria = auditoria
        self._calc = calculadora

    # -------------------------------------------------------------- consultas
    def calculo_de(self, s: SolicitudHoras) -> ResultadoCalculo:
        """Cálculo de una solicitud con el salario del empleado."""
        empleado = self._usuarios.obtener(s.empleado_id)
        return self._calc.calcular(empleado.salario, s.fecha, s.hora_inicio, s.hora_fin)

    def de_empleado(self, empleado: Usuario, estado: Optional[EstadoSolicitud] = None) -> list[SolicitudHoras]:
        return self._solicitudes.listar(empleado_id=empleado.id, estado=estado)

    def de_area(self, supervisor: Usuario) -> list[SolicitudHoras]:
        ids = {e.id for e in self._usuarios.empleados_de_area(supervisor.area)}
        return [s for s in self._solicitudes.listar() if s.empleado_id in ids]

    def todas(self) -> list[SolicitudHoras]:
        return self._solicitudes.listar()

    # ------------------------------------------------------------- validación
    def validar(self, empleado: Usuario, fecha: Optional[date], hora_inicio: Optional[time],
                hora_fin: Optional[time], motivo: str, hoy: Optional[date] = None) -> Validacion:
        hoy = hoy or date.today()
        v = Validacion()
        if not (fecha and hora_inicio and hora_fin):
            v.errores.append("Completa la fecha y el horario.")
            return v
        if len((motivo or "").strip()) < config.LONGITUD_MINIMA_MOTIVO:
            v.errores.append("Describe brevemente la actividad (mínimo 5 caracteres).")
        if fecha > hoy:
            v.errores.append("No puedes registrar horas en una fecha futura.")
        if hora_inicio == hora_fin:
            v.errores.append("La hora de inicio y la de fin no pueden ser iguales.")
            return v
        nuevo = Intervalo.desde_horas(fecha, hora_inicio, hora_fin)
        if nuevo.horas > config.MAXIMO_HORAS_POR_REGISTRO:
            v.errores.append("Un registro no puede superar 12 horas.")
        for existente in self._solicitudes.listar(empleado_id=empleado.id):
            if existente.estado is not EstadoSolicitud.RECHAZADA and nuevo.se_cruza_con(existente.intervalo):
                v.errores.append(f"Ya tienes un registro ({existente.codigo}) que se cruza con ese horario.")
                break
        if config.LIMITE_DIARIO_HORAS_EXTRA < nuevo.horas <= config.MAXIMO_HORAS_POR_REGISTRO:
            v.avisos.append(f"Atención: superas el límite legal de {config.LIMITE_DIARIO_HORAS_EXTRA} horas "
                            "extra diarias. El supervisor deberá justificar la aprobación.")
        return v

    # --------------------------------------------------------------- acciones
    def registrar(self, empleado: Usuario, fecha: date, hora_inicio: time, hora_fin: time,
                  motivo: str, hoy: Optional[date] = None) -> SolicitudHoras:
        if not empleado.tiene_rol(Rol.EMPLEADO):
            raise ErrorPermiso("Solo los empleados registran horas extras.")
        validacion = self.validar(empleado, fecha, hora_inicio, hora_fin, motivo, hoy)
        if not validacion.es_valida:
            raise ErrorValidacion(validacion.errores[0])
        solicitud = self._solicitudes.guardar(SolicitudHoras(
            id=None, empleado_id=empleado.id, fecha=fecha, hora_inicio=hora_inicio,
            hora_fin=hora_fin, motivo=motivo.strip()))
        self._auditoria.registrar(empleado, "Registro de horas",
                                  f"Creó la solicitud {solicitud.codigo} ({fecha} "
                                  f"{hora_inicio:%H:%M}-{hora_fin:%H:%M})")
        for supervisor in self._usuarios.listar():
            if supervisor.rol is Rol.SUPERVISOR and supervisor.area == empleado.area:
                self._notificaciones.crear(supervisor.id,
                                           f"{empleado.nombre} registró la solicitud {solicitud.codigo}.")
        return solicitud

    def revisar(self, supervisor: Usuario, solicitud_id: int, aprobar: bool, comentario: str = "") -> SolicitudHoras:
        if not supervisor.tiene_rol(Rol.SUPERVISOR):
            raise ErrorPermiso("Solo un supervisor puede aprobar o rechazar solicitudes.")
        solicitud = self._solicitudes.obtener(solicitud_id)
        if solicitud is None:
            raise RecursoNoEncontrado("La solicitud no existe.")
        empleado = self._usuarios.obtener(solicitud.empleado_id)
        if empleado.area != supervisor.area:
            raise ErrorPermiso("La solicitud no pertenece a tu equipo.")
        if not solicitud.esta_pendiente:
            raise ErrorValidacion("Esta solicitud ya fue revisada.")
        comentario = (comentario or "").strip()
        if not aprobar and len(comentario) < config.LONGITUD_MINIMA_COMENTARIO_RECHAZO:
            raise ErrorValidacion("Indica el motivo del rechazo.")

        solicitud.estado = EstadoSolicitud.APROBADA if aprobar else EstadoSolicitud.RECHAZADA
        solicitud.comentario = comentario
        solicitud.revisada_por = supervisor.id
        if aprobar:  # el valor se congela: un cambio de salario posterior no lo altera
            solicitud.valor_aprobado = self.calculo_de(solicitud).total
        self._solicitudes.guardar(solicitud)

        verbo = "Aprobó" if aprobar else "Rechazó"
        self._auditoria.registrar(supervisor, "Aprobación" if aprobar else "Rechazo",
                                  f"{verbo} la solicitud {solicitud.codigo}")
        mensaje = f"Tu solicitud {solicitud.codigo} fue {solicitud.estado.value.lower()} por {supervisor.nombre}."
        if comentario:
            mensaje += f" Comentario: {comentario}"
        self._notificaciones.crear(empleado.id, mensaje)
        return solicitud


@dataclass
class FilaReporte:
    empleado: Usuario
    horas_por_tipo: dict[str, float]
    total_horas: float
    total_valor: int


class ServicioReportes:
    def __init__(self, solicitudes: ServicioSolicitudes, usuarios: RepositorioUsuarios,
                 auditoria: RepositorioAuditoria) -> None:
        self._solicitudes = solicitudes
        self._usuarios = usuarios
        self._auditoria = auditoria

    def aprobadas_del_mes(self, mes: str, empleado_id: Optional[int] = None) -> list[SolicitudHoras]:
        return [s for s in self._solicitudes.todas()
                if s.estado is EstadoSolicitud.APROBADA and s.fecha.isoformat().startswith(mes)
                and (empleado_id is None or s.empleado_id == empleado_id)]

    def meses_disponibles(self) -> list[str]:
        return sorted({s.fecha.isoformat()[:7] for s in self._solicitudes.todas()}, reverse=True)

    def resumen(self, mes: str, empleado_id: Optional[int] = None) -> list[FilaReporte]:
        acumulado: dict[int, dict] = defaultdict(lambda: {"tipos": dict.fromkeys(TIPOS_HORA, 0.0),
                                                          "horas": 0.0, "valor": 0})
        for s in self.aprobadas_del_mes(mes, empleado_id):
            calculo = self._solicitudes.calculo_de(s)
            datos = acumulado[s.empleado_id]
            for d in calculo.detalle:
                datos["tipos"][d.tipo] += d.horas
            datos["horas"] += calculo.total_horas
            datos["valor"] += s.valor_aprobado if s.valor_aprobado is not None else calculo.total
        return [FilaReporte(self._usuarios.obtener(eid), d["tipos"], d["horas"], d["valor"])
                for eid, d in acumulado.items()]

    def archivo_nomina_csv(self, usuario: Usuario, mes: str) -> str:
        """Archivo plano para el sistema de nómina (plan alterno del riesgo R3)."""
        salida = io.StringIO()
        escritor = csv.writer(salida, delimiter=";")
        escritor.writerow(["id_solicitud", "id_empleado", "empleado", "fecha", "tipo_hora", "horas", "valor"])
        for s in self.aprobadas_del_mes(mes):
            empleado = self._usuarios.obtener(s.empleado_id)
            for d in self._solicitudes.calculo_de(s).detalle:
                escritor.writerow([s.codigo, empleado.id, empleado.nombre, s.fecha.isoformat(),
                                   d.tipo, f"{d.horas:.2f}", d.valor])
        self._auditoria.registrar(usuario, "Exportación", f"Archivo de nómina CSV {mes}")
        return "﻿" + salida.getvalue()   # BOM para que Excel lea las tildes


class ServicioUsuarios:
    def __init__(self, usuarios: RepositorioUsuarios, auditoria: RepositorioAuditoria) -> None:
        self._usuarios = usuarios
        self._auditoria = auditoria

    def listar(self) -> list[Usuario]:
        return self._usuarios.listar()

    def guardar(self, admin: Usuario, *, usuario_id: Optional[int], nombre: str, correo: str,
                rol: str, area: str, cargo: str, salario: int, activo: bool = True,
                clave: Optional[str] = None) -> Usuario:
        if not admin.tiene_rol(Rol.ADMINISTRADOR):
            raise ErrorPermiso("Solo el administrador gestiona usuarios.")
        nombre, correo = nombre.strip(), correo.strip().lower()
        if len(nombre) < 3 or not PATRON_CORREO.match(correo):
            raise ErrorValidacion("Revisa el nombre y el correo.")
        if salario < config.SALARIO_MINIMO_2026:
            raise ErrorValidacion("El salario no puede ser inferior al mínimo de 2026 ($1.750.905).")
        otro = self._usuarios.buscar_por_correo(correo)
        if otro and otro.id != usuario_id:
            raise ErrorValidacion("Ya existe un usuario con ese correo.")

        if usuario_id is None:
            usuario = Usuario(id=None, nombre=nombre, correo=correo,
                              hash_clave=GestorClaves.cifrar(clave or "piggi123"),
                              rol=Rol(rol), area=area.strip(), cargo=cargo.strip(), salario=salario)
            accion = "Creación de usuario"
        else:
            usuario = self._usuarios.obtener(usuario_id)
            if usuario is None:
                raise RecursoNoEncontrado("El usuario no existe.")
            usuario.nombre, usuario.correo, usuario.rol = nombre, correo, Rol(rol)
            usuario.area, usuario.cargo, usuario.salario, usuario.activo = area.strip(), cargo.strip(), salario, activo
            accion = "Edición de usuario"
        self._usuarios.guardar(usuario)
        self._auditoria.registrar(admin, accion, f"{usuario.nombre} ({usuario.rol.value})")
        return usuario

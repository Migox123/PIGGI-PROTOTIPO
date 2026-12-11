"""Modelos de dominio de Piggi (clases de la capa de negocio)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum
from typing import Optional


class Rol(str, Enum):
    """Roles disponibles en el sistema."""
    EMPLEADO = "Empleado"
    SUPERVISOR = "Supervisor"
    ADMINISTRADOR = "Administrador"


class EstadoSolicitud(str, Enum):
    """Estados por los que pasa una solicitud de horas extras."""
    PENDIENTE = "Pendiente"
    APROBADA = "Aprobada"
    RECHAZADA = "Rechazada"


@dataclass
class Usuario:
    """Persona que usa Piggi. La contraseña nunca se guarda en texto plano."""
    id: Optional[int]
    nombre: str
    correo: str
    hash_clave: str
    rol: Rol
    area: str
    cargo: str
    salario: int
    activo: bool = True

    @property
    def iniciales(self) -> str:
        """Dos primeras letras del nombre para el avatar."""
        partes = self.nombre.split()[:2]
        return "".join(p[0] for p in partes).upper()

    @property
    def primer_nombre(self) -> str:
        return self.nombre.split()[0]

    def tiene_rol(self, *roles: Rol) -> bool:
        return self.rol in roles


@dataclass
class Intervalo:
    """Rango de tiempo trabajado. Si la hora fin es menor, pasa al día siguiente."""
    inicio: datetime
    fin: datetime

    @classmethod
    def desde_horas(cls, fecha: date, hora_inicio: time, hora_fin: time) -> "Intervalo":
        inicio = datetime.combine(fecha, hora_inicio)
        fin = datetime.combine(fecha, hora_fin)
        if fin <= inicio:
            fin += timedelta(days=1)
        return cls(inicio, fin)

    @property
    def horas(self) -> float:
        return (self.fin - self.inicio).total_seconds() / 3600

    def se_cruza_con(self, otro: "Intervalo") -> bool:
        return self.inicio < otro.fin and otro.inicio < self.fin


@dataclass
class DetalleCalculo:
    """Una línea del cálculo: un tipo de hora con sus horas y su valor."""
    tipo: str
    nombre: str
    horas: float
    factor: float
    valor: int


@dataclass
class ResultadoCalculo:
    """Resultado completo del cálculo de una solicitud."""
    valor_hora: int
    detalle: list[DetalleCalculo] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(d.valor for d in self.detalle)

    @property
    def total_horas(self) -> float:
        return sum(d.horas for d in self.detalle)

    @property
    def tipos(self) -> str:
        return " + ".join(d.tipo for d in self.detalle)


@dataclass
class SolicitudHoras:
    """Registro de horas extras hecho por un empleado."""
    id: Optional[int]
    empleado_id: int
    fecha: date
    hora_inicio: time
    hora_fin: time
    motivo: str
    estado: EstadoSolicitud = EstadoSolicitud.PENDIENTE
    comentario: str = ""
    revisada_por: Optional[int] = None
    creada: datetime = field(default_factory=datetime.now)
    valor_aprobado: Optional[int] = None   # se "congela" al aprobar

    @property
    def codigo(self) -> str:
        """Código visible para el usuario, por ejemplo HE-101."""
        return f"HE-{self.id}"

    @property
    def intervalo(self) -> Intervalo:
        return Intervalo.desde_horas(self.fecha, self.hora_inicio, self.hora_fin)

    @property
    def esta_pendiente(self) -> bool:
        return self.estado is EstadoSolicitud.PENDIENTE

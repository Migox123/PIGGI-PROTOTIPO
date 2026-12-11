"""Capa de persistencia con SQLite (patrón Repositorio).

Todas las consultas usan parámetros (?) en lugar de concatenar texto, lo que
evita inyección SQL. Si mañana se cambia SQLite por PostgreSQL, solo cambia
este módulo: los servicios y la interfaz siguen igual.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, time
from pathlib import Path
from typing import Iterator, Optional

from .modelos import EstadoSolicitud, Rol, SolicitudHoras, Usuario

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE COLLATE NOCASE,
    hash_clave TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('Empleado','Supervisor','Administrador')),
    area TEXT NOT NULL,
    cargo TEXT NOT NULL,
    salario INTEGER NOT NULL CHECK (salario > 0),
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS solicitudes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empleado_id INTEGER NOT NULL REFERENCES usuarios(id),
    fecha TEXT NOT NULL,
    hora_inicio TEXT NOT NULL,
    hora_fin TEXT NOT NULL,
    motivo TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'Pendiente',
    comentario TEXT NOT NULL DEFAULT '',
    revisada_por INTEGER REFERENCES usuarios(id),
    creada TEXT NOT NULL,
    valor_aprobado INTEGER
);
CREATE TABLE IF NOT EXISTS notificaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    mensaje TEXT NOT NULL,
    fecha TEXT NOT NULL,
    leida INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    usuario TEXT NOT NULL,
    rol TEXT NOT NULL,
    accion TEXT NOT NULL,
    detalle TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_solicitudes_empleado ON solicitudes(empleado_id);
"""


class BaseDatos:
    """Administra la conexión a SQLite y la creación del esquema."""

    def __init__(self, ruta: str | Path) -> None:
        self.ruta = str(ruta)
        with self.conexion() as con:
            con.executescript(ESQUEMA)

    @contextmanager
    def conexion(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(self.ruta)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        except Exception:
            con.rollback()
            raise
        finally:
            con.close()

    def esta_vacia(self) -> bool:
        with self.conexion() as con:
            return con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0


class RepositorioUsuarios:
    def __init__(self, bd: BaseDatos) -> None:
        self._bd = bd

    @staticmethod
    def _a_usuario(fila: sqlite3.Row) -> Usuario:
        return Usuario(id=fila["id"], nombre=fila["nombre"], correo=fila["correo"],
                       hash_clave=fila["hash_clave"], rol=Rol(fila["rol"]),
                       area=fila["area"], cargo=fila["cargo"],
                       salario=fila["salario"], activo=bool(fila["activo"]))

    def listar(self) -> list[Usuario]:
        with self._bd.conexion() as con:
            filas = con.execute("SELECT * FROM usuarios ORDER BY id").fetchall()
        return [self._a_usuario(f) for f in filas]

    def obtener(self, usuario_id: int) -> Optional[Usuario]:
        with self._bd.conexion() as con:
            fila = con.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
        return self._a_usuario(fila) if fila else None

    def buscar_por_correo(self, correo: str) -> Optional[Usuario]:
        with self._bd.conexion() as con:
            fila = con.execute("SELECT * FROM usuarios WHERE correo = ?", (correo.strip(),)).fetchone()
        return self._a_usuario(fila) if fila else None

    def empleados_de_area(self, area: str) -> list[Usuario]:
        return [u for u in self.listar() if u.area == area and u.rol is Rol.EMPLEADO]

    def guardar(self, u: Usuario) -> Usuario:
        datos = (u.nombre, u.correo, u.hash_clave, u.rol.value, u.area, u.cargo, u.salario, int(u.activo))
        with self._bd.conexion() as con:
            if u.id is None:
                cur = con.execute(
                    "INSERT INTO usuarios (nombre, correo, hash_clave, rol, area, cargo, salario, activo)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", datos)
                u.id = cur.lastrowid
            else:
                con.execute(
                    "UPDATE usuarios SET nombre=?, correo=?, hash_clave=?, rol=?, area=?, cargo=?,"
                    " salario=?, activo=? WHERE id=?", datos + (u.id,))
        return u


class RepositorioSolicitudes:
    def __init__(self, bd: BaseDatos) -> None:
        self._bd = bd

    @staticmethod
    def _a_solicitud(fila: sqlite3.Row) -> SolicitudHoras:
        return SolicitudHoras(
            id=fila["id"], empleado_id=fila["empleado_id"],
            fecha=date.fromisoformat(fila["fecha"]),
            hora_inicio=time.fromisoformat(fila["hora_inicio"]),
            hora_fin=time.fromisoformat(fila["hora_fin"]),
            motivo=fila["motivo"], estado=EstadoSolicitud(fila["estado"]),
            comentario=fila["comentario"], revisada_por=fila["revisada_por"],
            creada=datetime.fromisoformat(fila["creada"]),
            valor_aprobado=fila["valor_aprobado"])

    def listar(self, empleado_id: Optional[int] = None,
               estado: Optional[EstadoSolicitud] = None) -> list[SolicitudHoras]:
        consulta, parametros = "SELECT * FROM solicitudes WHERE 1=1", []
        if empleado_id is not None:
            consulta += " AND empleado_id = ?"
            parametros.append(empleado_id)
        if estado is not None:
            consulta += " AND estado = ?"
            parametros.append(estado.value)
        consulta += " ORDER BY id DESC"
        with self._bd.conexion() as con:
            filas = con.execute(consulta, parametros).fetchall()
        return [self._a_solicitud(f) for f in filas]

    def obtener(self, solicitud_id: int) -> Optional[SolicitudHoras]:
        with self._bd.conexion() as con:
            fila = con.execute("SELECT * FROM solicitudes WHERE id = ?", (solicitud_id,)).fetchone()
        return self._a_solicitud(fila) if fila else None

    def guardar(self, s: SolicitudHoras) -> SolicitudHoras:
        datos = (s.empleado_id, s.fecha.isoformat(), s.hora_inicio.strftime("%H:%M"),
                 s.hora_fin.strftime("%H:%M"), s.motivo, s.estado.value, s.comentario,
                 s.revisada_por, s.creada.isoformat(timespec="seconds"), s.valor_aprobado)
        with self._bd.conexion() as con:
            if s.id is None:
                cur = con.execute(
                    "INSERT INTO solicitudes (empleado_id, fecha, hora_inicio, hora_fin, motivo, estado,"
                    " comentario, revisada_por, creada, valor_aprobado) VALUES (?,?,?,?,?,?,?,?,?,?)", datos)
                s.id = cur.lastrowid
            else:
                con.execute(
                    "UPDATE solicitudes SET empleado_id=?, fecha=?, hora_inicio=?, hora_fin=?, motivo=?,"
                    " estado=?, comentario=?, revisada_por=?, creada=?, valor_aprobado=? WHERE id=?",
                    datos + (s.id,))
        return s


class RepositorioNotificaciones:
    def __init__(self, bd: BaseDatos) -> None:
        self._bd = bd

    def crear(self, usuario_id: int, mensaje: str) -> None:
        with self._bd.conexion() as con:
            con.execute("INSERT INTO notificaciones (usuario_id, mensaje, fecha) VALUES (?, ?, ?)",
                        (usuario_id, mensaje, datetime.now().isoformat(timespec="seconds")))

    def de_usuario(self, usuario_id: int, limite: int = 8) -> list[dict]:
        with self._bd.conexion() as con:
            filas = con.execute("SELECT * FROM notificaciones WHERE usuario_id = ? ORDER BY id DESC LIMIT ?",
                                (usuario_id, limite)).fetchall()
        return [dict(f) for f in filas]

    def no_leidas(self, usuario_id: int) -> int:
        with self._bd.conexion() as con:
            return con.execute("SELECT COUNT(*) FROM notificaciones WHERE usuario_id = ? AND leida = 0",
                               (usuario_id,)).fetchone()[0]

    def marcar_leidas(self, usuario_id: int) -> None:
        with self._bd.conexion() as con:
            con.execute("UPDATE notificaciones SET leida = 1 WHERE usuario_id = ?", (usuario_id,))


class RepositorioAuditoria:
    def __init__(self, bd: BaseDatos) -> None:
        self._bd = bd

    def registrar(self, usuario: Optional[Usuario], accion: str, detalle: str) -> None:
        with self._bd.conexion() as con:
            con.execute("INSERT INTO auditoria (fecha, usuario, rol, accion, detalle) VALUES (?, ?, ?, ?, ?)",
                        (datetime.now().isoformat(timespec="seconds"),
                         usuario.nombre if usuario else "Sistema",
                         usuario.rol.value if usuario else "-", accion, detalle))

    def listar(self, limite: int = 200) -> list[dict]:
        with self._bd.conexion() as con:
            filas = con.execute("SELECT * FROM auditoria ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
        return [dict(f) for f in filas]

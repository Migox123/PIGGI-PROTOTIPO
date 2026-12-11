"""Contenedor de dependencias: arma todos los objetos en un solo lugar.

Esto aplica el principio de inversión de dependencias: los servicios reciben
sus repositorios por el constructor, así en las pruebas se puede usar una base
de datos temporal sin cambiar ni una línea de la lógica.
"""
from pathlib import Path

from .calculadora import CalculadoraHorasExtra
from .repositorios import (BaseDatos, RepositorioAuditoria, RepositorioNotificaciones,
                           RepositorioSolicitudes, RepositorioUsuarios)
from .servicios import (ServicioAutenticacion, ServicioReportes, ServicioSolicitudes,
                        ServicioUsuarios)


class Contenedor:
    def __init__(self, ruta_bd: str | Path, cargar_demo: bool = True) -> None:
        self.bd = BaseDatos(ruta_bd)
        self.calculadora = CalculadoraHorasExtra()
        self.repo_usuarios = RepositorioUsuarios(self.bd)
        self.repo_solicitudes = RepositorioSolicitudes(self.bd)
        self.repo_notificaciones = RepositorioNotificaciones(self.bd)
        self.repo_auditoria = RepositorioAuditoria(self.bd)

        self.autenticacion = ServicioAutenticacion(self.repo_usuarios, self.repo_auditoria)
        self.solicitudes = ServicioSolicitudes(self.repo_solicitudes, self.repo_usuarios,
                                               self.repo_notificaciones, self.repo_auditoria,
                                               self.calculadora)
        self.reportes = ServicioReportes(self.solicitudes, self.repo_usuarios, self.repo_auditoria)
        self.usuarios = ServicioUsuarios(self.repo_usuarios, self.repo_auditoria)

        if cargar_demo and self.bd.esta_vacia():
            from .datos_demo import cargar_datos_demo
            cargar_datos_demo(self)

    def base_datos_reiniciar_secuencia(self, valor: int) -> None:
        """Hace que los códigos de solicitud empiecen en HE-101, como en el prototipo."""
        with self.bd.conexion() as con:
            con.execute("DELETE FROM sqlite_sequence WHERE name = 'solicitudes'")
            con.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('solicitudes', ?)", (valor,))

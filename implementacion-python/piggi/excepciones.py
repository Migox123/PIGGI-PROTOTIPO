"""Excepciones propias del dominio.

Usar excepciones con nombre propio permite que la capa web muestre un mensaje
claro al usuario sin exponer detalles técnicos (buena práctica de seguridad).
"""


class PiggiError(Exception):
    """Error base de la aplicación."""


class ErrorValidacion(PiggiError):
    """Los datos enviados no cumplen una regla de negocio."""


class ErrorAutenticacion(PiggiError):
    """Credenciales incorrectas o usuario inactivo."""


class ErrorPermiso(PiggiError):
    """El usuario no tiene el rol necesario para la acción."""


class RecursoNoEncontrado(PiggiError):
    """El registro solicitado no existe."""

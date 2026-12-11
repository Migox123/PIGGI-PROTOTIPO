"""Utilidades de seguridad: cifrado de contraseñas y protección CSRF."""
import hmac
import secrets

from werkzeug.security import check_password_hash, generate_password_hash


class GestorClaves:
    """Cifra y verifica contraseñas con hash + sal (algoritmo scrypt)."""

    @staticmethod
    def cifrar(clave: str) -> str:
        return generate_password_hash(clave, method="scrypt")

    @staticmethod
    def verificar(hash_guardado: str, clave: str) -> bool:
        return check_password_hash(hash_guardado, clave)


class ProteccionCSRF:
    """Token aleatorio por sesión que evita envíos de formularios falsos."""

    CLAVE_SESION = "_csrf"

    @classmethod
    def obtener_token(cls, sesion) -> str:
        if cls.CLAVE_SESION not in sesion:
            sesion[cls.CLAVE_SESION] = secrets.token_urlsafe(32)
        return sesion[cls.CLAVE_SESION]

    @classmethod
    def es_valido(cls, sesion, token_recibido: str | None) -> bool:
        esperado = sesion.get(cls.CLAVE_SESION)
        return bool(esperado and token_recibido
                    and hmac.compare_digest(esperado, token_recibido))

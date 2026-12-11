"""Configuración compartida de las pruebas: cada prueba usa su propia base temporal."""
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import crear_app  # noqa: E402
from piggi.contenedor import Contenedor  # noqa: E402

HOY = date(2026, 12, 11)


@pytest.fixture
def contenedor(tmp_path):
    return Contenedor(tmp_path / "prueba.db")


@pytest.fixture
def app(tmp_path):
    aplicacion = crear_app(tmp_path / "web.db", hoy=HOY)
    aplicacion.config.update(TESTING=True, TESTING_SIN_CSRF=True)
    return aplicacion


@pytest.fixture
def cliente(app):
    return app.test_client()


def iniciar_sesion(cliente, correo):
    return cliente.post("/login", data={"correo": correo, "clave": "piggi123"}, follow_redirects=True)

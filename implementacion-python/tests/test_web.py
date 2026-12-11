"""Pruebas de la interfaz web (rutas, permisos y flujo completo)."""
from conftest import iniciar_sesion


def test_login_redirige_al_inicio(cliente):
    respuesta = iniciar_sesion(cliente, "empleado@piggi.co")
    assert "Hola, Laura" in respuesta.get_data(as_text=True)


def test_login_incorrecto_muestra_error(cliente):
    respuesta = cliente.post("/login", data={"correo": "empleado@piggi.co", "clave": "mala"})
    assert "Correo o contraseña incorrectos" in respuesta.get_data(as_text=True)


def test_rutas_protegidas_sin_sesion(cliente):
    assert cliente.get("/inicio").status_code == 302


def test_empleado_no_entra_a_usuarios(cliente):
    iniciar_sesion(cliente, "empleado@piggi.co")
    assert cliente.get("/usuarios").status_code == 403


def test_flujo_registro_y_aprobacion(cliente):
    iniciar_sesion(cliente, "empleado@piggi.co")
    r = cliente.post("/registrar", data={"fecha": "2026-12-10", "hora_inicio": "18:00",
                                         "hora_fin": "20:00", "motivo": "Inventario del rack 4"},
                     follow_redirects=True)
    assert "HE-106" in r.get_data(as_text=True)
    cliente.post("/logout")
    iniciar_sesion(cliente, "supervisor@piggi.co")
    r = cliente.post("/aprobaciones/106", data={"accion": "aprobar"}, follow_redirects=True)
    assert "HE-106 aprobada" in r.get_data(as_text=True)


def test_api_calculo_en_vivo(cliente):
    iniciar_sesion(cliente, "empleado@piggi.co")
    datos = cliente.post("/api/calcular", json={"fecha": "2026-12-10", "hora_inicio": "18:00",
                                                "hora_fin": "21:00"}).get_json()
    assert datos["calculo"]["total"] == "$ 47.500"
    assert datos["avisos"]


def test_csv_de_nomina(cliente):
    iniciar_sesion(cliente, "admin@piggi.co")
    r = cliente.get("/reportes/nomina.csv?mes=2026-12")
    assert r.status_code == 200 and "text/csv" in r.content_type


def test_cabeceras_de_seguridad(cliente):
    r = cliente.get("/login")
    assert r.headers["X-Frame-Options"] == "DENY"

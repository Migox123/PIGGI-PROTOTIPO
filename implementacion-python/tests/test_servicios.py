"""Pruebas de las reglas de negocio, la seguridad y la persistencia."""
from datetime import date, time

import pytest

from piggi.excepciones import ErrorAutenticacion, ErrorPermiso, ErrorValidacion
from piggi.modelos import EstadoSolicitud

HOY = date(2026, 12, 11)


def usuario(contenedor, correo):
    return contenedor.repo_usuarios.buscar_por_correo(correo)


def test_claves_se_guardan_cifradas(contenedor):
    laura = usuario(contenedor, "empleado@piggi.co")
    assert laura.hash_clave != "piggi123"
    assert laura.hash_clave.startswith("scrypt:")


def test_inicio_sesion_correcto_e_incorrecto(contenedor):
    assert contenedor.autenticacion.iniciar_sesion("empleado@piggi.co", "piggi123").nombre == "Laura Gómez Rincón"
    with pytest.raises(ErrorAutenticacion, match="incorrectos"):
        contenedor.autenticacion.iniciar_sesion("empleado@piggi.co", "otra")


def test_registro_valido_notifica_al_supervisor(contenedor):
    laura = usuario(contenedor, "empleado@piggi.co")
    s = contenedor.solicitudes.registrar(laura, date(2026, 12, 10), time(17), time(19), "Inventario de equipos", hoy=HOY)
    assert s.codigo == "HE-106" and s.estado is EstadoSolicitud.PENDIENTE
    carlos = usuario(contenedor, "supervisor@piggi.co")
    assert any("HE-106" in n["mensaje"] for n in contenedor.repo_notificaciones.de_usuario(carlos.id))


@pytest.mark.parametrize("fecha, ini, fin, motivo, mensaje", [
    (date(2026, 12, 20), time(17), time(19), "Inventario", "futura"),
    (date(2026, 12, 3), time(19), time(20), "Inventario", "se cruza"),
    (date(2026, 12, 10), time(17), time(17), "Inventario", "iguales"),
    (date(2026, 12, 10), time(17), time(19), "ok", "mínimo 5"),
])
def test_validaciones_de_registro(contenedor, fecha, ini, fin, motivo, mensaje):
    laura = usuario(contenedor, "empleado@piggi.co")
    with pytest.raises(ErrorValidacion, match=mensaje):
        contenedor.solicitudes.registrar(laura, fecha, ini, fin, motivo, hoy=HOY)


def test_aviso_limite_legal_diario(contenedor):
    laura = usuario(contenedor, "empleado@piggi.co")
    v = contenedor.solicitudes.validar(laura, date(2026, 12, 10), time(18), time(21), "Inventario", hoy=HOY)
    assert v.es_valida and "límite legal" in v.avisos[0]


def test_rechazo_exige_comentario(contenedor):
    carlos = usuario(contenedor, "supervisor@piggi.co")
    with pytest.raises(ErrorValidacion, match="motivo del rechazo"):
        contenedor.solicitudes.revisar(carlos, 103, aprobar=False, comentario="")


def test_aprobacion_congela_el_valor(contenedor):
    carlos = usuario(contenedor, "supervisor@piggi.co")
    s = contenedor.solicitudes.revisar(carlos, 104, aprobar=True)
    assert s.estado is EstadoSolicitud.APROBADA and s.valor_aprobado == 43_000
    laura = usuario(contenedor, "empleado@piggi.co")
    laura.salario = 3_000_000
    contenedor.repo_usuarios.guardar(laura)
    assert contenedor.repo_solicitudes.obtener(104).valor_aprobado == 43_000


def test_empleado_no_puede_aprobar(contenedor):
    laura = usuario(contenedor, "empleado@piggi.co")
    with pytest.raises(ErrorPermiso):
        contenedor.solicitudes.revisar(laura, 103, aprobar=True)


def test_no_se_revisa_dos_veces(contenedor):
    carlos = usuario(contenedor, "supervisor@piggi.co")
    with pytest.raises(ErrorValidacion, match="ya fue revisada"):
        contenedor.solicitudes.revisar(carlos, 101, aprobar=True)


def test_reporte_y_archivo_de_nomina(contenedor):
    admin = usuario(contenedor, "admin@piggi.co")
    filas = contenedor.reportes.resumen("2026-12")
    assert sum(f.total_valor for f in filas) == 55_000
    csv = contenedor.reportes.archivo_nomina_csv(admin, "2026-12")
    assert "HE-101;" in csv and "id_solicitud;id_empleado" in csv


def test_salario_minimo_y_correo_unico(contenedor):
    admin = usuario(contenedor, "admin@piggi.co")
    with pytest.raises(ErrorValidacion, match="mínimo"):
        contenedor.usuarios.guardar(admin, usuario_id=None, nombre="Prueba Uno", correo="p@piggi.co",
                                    rol="Empleado", area="Operaciones", cargo="Aux", salario=1_000_000)
    with pytest.raises(ErrorValidacion, match="Ya existe"):
        contenedor.usuarios.guardar(admin, usuario_id=None, nombre="Prueba Uno", correo="andres@piggi.co",
                                    rol="Empleado", area="Operaciones", cargo="Aux", salario=2_000_000)


def test_consultas_resisten_inyeccion_sql(contenedor):
    assert contenedor.repo_usuarios.buscar_por_correo("' OR '1'='1") is None

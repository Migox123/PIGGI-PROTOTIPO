"""Carga los datos de demostración la primera vez que se ejecuta Piggi."""
from datetime import date, datetime, time

from .modelos import EstadoSolicitud, Rol, SolicitudHoras, Usuario
from .seguridad import GestorClaves

CLAVE_DEMO = "piggi123"


def cargar_datos_demo(contenedor) -> None:
    """Crea los usuarios y solicitudes de ejemplo (diciembre de 2026)."""
    clave = GestorClaves.cifrar(CLAVE_DEMO)
    usuarios = contenedor.repo_usuarios
    laura = usuarios.guardar(Usuario(None, "Laura Gómez Rincón", "empleado@piggi.co", clave,
                                     Rol.EMPLEADO, "Operaciones", "Analista de soporte", 2_100_000))
    andres = usuarios.guardar(Usuario(None, "Andrés Pardo Ruiz", "andres@piggi.co", clave,
                                      Rol.EMPLEADO, "Operaciones", "Técnico de campo", 1_890_000))
    carlos = usuarios.guardar(Usuario(None, "Carlos Mejía Torres", "supervisor@piggi.co", clave,
                                      Rol.SUPERVISOR, "Operaciones", "Supervisor de turno", 3_800_000))
    usuarios.guardar(Usuario(None, "Natalia Ríos Vargas", "admin@piggi.co", clave,
                             Rol.ADMINISTRADOR, "Talento humano", "Coordinadora de nómina", 4_500_000))

    calc = contenedor.calculadora
    ejemplos = [
        (laura, date(2026, 12, 1), time(17), time(19), "Cierre de incidentes del turno",
         EstadoSolicitud.APROBADA, "Validado con bitácora"),
        (laura, date(2026, 12, 3), time(18), time(20), "Migración de servidores",
         EstadoSolicitud.APROBADA, ""),
        (andres, date(2026, 12, 2), time(19), time(21), "Mantenimiento preventivo UPS",
         EstadoSolicitud.PENDIENTE, ""),
        (laura, date(2026, 12, 6), time(8), time(10), "Ventana de cambios dominical",
         EstadoSolicitud.PENDIENTE, ""),
        (andres, date(2026, 12, 8), time(15), time(17), "Soporte en sitio a cliente",
         EstadoSolicitud.RECHAZADA, "No hay orden de trabajo asociada"),
    ]
    contenedor.base_datos_reiniciar_secuencia(100)
    for empleado, fecha, ini, fin, motivo, estado, comentario in ejemplos:
        valor = calc.calcular(empleado.salario, fecha, ini, fin).total if estado is EstadoSolicitud.APROBADA else None
        contenedor.repo_solicitudes.guardar(SolicitudHoras(
            id=None, empleado_id=empleado.id, fecha=fecha, hora_inicio=ini, hora_fin=fin,
            motivo=motivo, estado=estado, comentario=comentario,
            revisada_por=None if estado is EstadoSolicitud.PENDIENTE else carlos.id,
            creada=datetime.combine(fecha, time(23)), valor_aprobado=valor))

    contenedor.repo_notificaciones.crear(laura.id, "Tu solicitud HE-101 fue aprobada por Carlos Mejía Torres.")
    contenedor.repo_notificaciones.crear(carlos.id, "Andrés Pardo Ruiz registró la solicitud HE-103.")
    contenedor.repo_auditoria.registrar(None, "Carga inicial", "Datos de demostración creados")

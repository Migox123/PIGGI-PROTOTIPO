"""Piggi - capa web (Flask).

Ejecutar:  python app.py   ->  http://127.0.0.1:5000
Esta capa solo recibe peticiones, llama a los servicios y muestra las
plantillas. Toda la lógica de negocio está en el paquete `piggi`.
"""
from __future__ import annotations

import os
import secrets
from datetime import date, datetime, time
from functools import wraps
from pathlib import Path

from flask import (Flask, Response, abort, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)

from piggi import config
from piggi.contenedor import Contenedor
from piggi.excepciones import PiggiError
from piggi.modelos import EstadoSolicitud, Rol

DIRECTORIO_BASE = Path(__file__).resolve().parent
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
DIAS = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")


# --------------------------------------------------------------------------
# Filtros de formato para las plantillas
# --------------------------------------------------------------------------
def formato_pesos(valor: float) -> str:
    return "$ " + f"{round(valor or 0):,}".replace(",", ".")


def formato_horas(horas: float) -> str:
    texto = f"{horas:.2f}".rstrip("0").rstrip(".")
    return texto.replace(".", ",") + " h"


def formato_fecha(fecha: date) -> str:
    return f"{DIAS[fecha.weekday()]}, {fecha.day:02d} {MESES[fecha.month - 1]} {fecha.year}"


def formato_hora(hora: time) -> str:
    sufijo = "p. m." if hora.hour >= 12 else "a. m."
    return f"{(hora.hour + 11) % 12 + 1}:{hora.minute:02d} {sufijo}"


def leer_fecha(texto: str | None) -> date | None:
    try:
        return date.fromisoformat(texto) if texto else None
    except ValueError:
        return None


def leer_hora(texto: str | None) -> time | None:
    try:
        return time.fromisoformat(texto) if texto else None
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Fábrica de la aplicación
# --------------------------------------------------------------------------
def crear_app(ruta_bd: str | Path | None = None, hoy: date | None = None) -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("PIGGI_SECRET_KEY") or secrets.token_hex(32)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    ruta_bd = ruta_bd or DIRECTORIO_BASE / "datos" / config.NOMBRE_BASE_DATOS
    Path(ruta_bd).parent.mkdir(parents=True, exist_ok=True)
    app.extensions["piggi"] = Contenedor(ruta_bd)
    app.config["PIGGI_HOY"] = hoy

    for nombre, funcion in (("pesos", formato_pesos), ("horas", formato_horas),
                            ("fecha_larga", formato_fecha), ("hora12", formato_hora)):
        app.add_template_filter(funcion, nombre)

    registrar_rutas(app)
    return app


def piggi() -> Contenedor:
    from flask import current_app
    return current_app.extensions["piggi"]


def hoy() -> date:
    from flask import current_app
    return current_app.config.get("PIGGI_HOY") or date.today()


def requiere_rol(*roles: Rol):
    """Decorador: exige sesión iniciada y, si se indica, un rol específico."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if g.usuario is None:
                return redirect(url_for("login"))
            if roles and g.usuario.rol not in roles:
                abort(403)
            return vista(*args, **kwargs)
        return envoltura
    return decorador


def opciones_menu(rol: Rol) -> list[tuple[str, str, str]]:
    opciones = [("inicio", "🏠", "Inicio")]
    if rol is Rol.EMPLEADO:
        opciones += [("registrar", "➕", "Registrar horas"), ("mis_solicitudes", "📋", "Mis solicitudes")]
    elif rol is Rol.SUPERVISOR:
        opciones += [("aprobaciones", "✅", "Aprobaciones"), ("reportes", "📊", "Reportes")]
    else:
        opciones += [("usuarios", "👥", "Usuarios y roles"), ("reportes", "📊", "Reportes y nómina"),
                     ("auditoria", "🛡️", "Auditoría"), ("parametros", "⚙️", "Parámetros legales")]
    return opciones


def registrar_rutas(app: Flask) -> None:
    from piggi.seguridad import ProteccionCSRF

    @app.before_request
    def cargar_usuario_y_validar_csrf():
        usuario_id = session.get("usuario_id")
        g.usuario = piggi().repo_usuarios.obtener(usuario_id) if usuario_id else None
        if g.usuario is not None and not g.usuario.activo:
            session.clear()
            g.usuario = None
        if request.method == "POST" and not app.config.get("TESTING_SIN_CSRF"):
            token = request.form.get("csrf") or request.headers.get("X-CSRF-Token")
            if not ProteccionCSRF.es_valido(session, token):
                abort(400, "Token de seguridad inválido. Recarga la página.")

    @app.context_processor
    def variables_globales():
        datos = {"csrf_token": ProteccionCSRF.obtener_token(session), "usuario": g.usuario,
                 "Rol": Rol, "EstadoSolicitud": EstadoSolicitud}
        if g.usuario is not None:
            datos["menu"] = opciones_menu(g.usuario.rol)
            datos["notificaciones"] = piggi().repo_notificaciones.de_usuario(g.usuario.id)
            datos["notificaciones_nuevas"] = piggi().repo_notificaciones.no_leidas(g.usuario.id)
        return datos

    @app.after_request
    def cabeceras_seguridad(respuesta: Response) -> Response:
        respuesta.headers["X-Content-Type-Options"] = "nosniff"
        respuesta.headers["X-Frame-Options"] = "DENY"
        respuesta.headers["Referrer-Policy"] = "same-origin"
        return respuesta

    # ------------------------------------------------------------ sesión
    @app.route("/")
    def raiz():
        return redirect(url_for("inicio" if g.usuario else "login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        error = None
        if request.method == "POST":
            try:
                usuario = piggi().autenticacion.iniciar_sesion(request.form.get("correo", ""),
                                                               request.form.get("clave", ""))
                session.clear()
                session["usuario_id"] = usuario.id
                return redirect(url_for("inicio"))
            except PiggiError as e:
                error = str(e)
        return render_template("login.html", error=error, correo=request.form.get("correo", ""))

    @app.post("/logout")
    @requiere_rol()
    def logout():
        piggi().autenticacion.cerrar_sesion(g.usuario)
        session.clear()
        return redirect(url_for("login"))

    # ------------------------------------------------------------ inicio
    @app.route("/inicio")
    @requiere_rol()
    def inicio():
        servicio = piggi().solicitudes
        if g.usuario.rol is Rol.EMPLEADO:
            lista = servicio.de_empleado(g.usuario)
        elif g.usuario.rol is Rol.SUPERVISOR:
            lista = servicio.de_area(g.usuario)
        else:
            lista = servicio.todas()
        filas = [(s, servicio.calculo_de(s), piggi().repo_usuarios.obtener(s.empleado_id)) for s in lista]
        aprobadas = [(s, c) for s, c, _ in filas if s.estado is EstadoSolicitud.APROBADA]
        indicadores = {
            "pendientes": sum(1 for s, _, _ in filas if s.estado is EstadoSolicitud.PENDIENTE),
            "horas_aprobadas": sum(c.total_horas for _, c in aprobadas),
            "valor_aprobado": sum(s.valor_aprobado or c.total for s, c in aprobadas),
            "rechazadas": sum(1 for s, _, _ in filas if s.estado is EstadoSolicitud.RECHAZADA),
        }
        return render_template("inicio.html", titulo="Inicio", filas=filas[:5], indicadores=indicadores)

    # ------------------------------------------------------------ empleado
    @app.route("/registrar", methods=["GET", "POST"])
    @requiere_rol(Rol.EMPLEADO)
    def registrar():
        formulario = {"fecha": hoy().isoformat(), "hora_inicio": "17:00", "hora_fin": "19:00", "motivo": ""}
        if request.method == "POST":
            formulario = {k: request.form.get(k, "") for k in formulario}
            try:
                solicitud = piggi().solicitudes.registrar(
                    g.usuario, leer_fecha(formulario["fecha"]), leer_hora(formulario["hora_inicio"]),
                    leer_hora(formulario["hora_fin"]), formulario["motivo"], hoy=hoy())
                flash(f"Solicitud {solicitud.codigo} enviada a aprobación ✔", "exito")
                return redirect(url_for("mis_solicitudes"))
            except PiggiError as e:
                flash(str(e), "error")
        return render_template("registrar.html", titulo="Registrar horas", formulario=formulario,
                               hoy=hoy().isoformat(), config=config)

    @app.post("/api/calcular")
    @requiere_rol(Rol.EMPLEADO)
    def api_calcular():
        """Cálculo en vivo mientras el empleado llena el formulario."""
        datos = request.get_json(silent=True) or {}
        fecha, ini, fin = leer_fecha(datos.get("fecha")), leer_hora(datos.get("hora_inicio")), leer_hora(datos.get("hora_fin"))
        validacion = piggi().solicitudes.validar(g.usuario, fecha, ini, fin, "xxxxx", hoy=hoy())
        respuesta = {"errores": validacion.errores, "avisos": validacion.avisos, "calculo": None}
        if fecha and ini and fin and ini != fin:
            c = piggi().calculadora.calcular(g.usuario.salario, fecha, ini, fin)
            respuesta["calculo"] = {
                "valor_hora": formato_pesos(c.valor_hora), "total": formato_pesos(c.total),
                "detalle": [{"nombre": d.nombre, "horas": formato_horas(d.horas),
                             "factor": f"×{d.factor:.2f}".replace(".", ","), "valor": formato_pesos(d.valor)}
                            for d in c.detalle]}
        return jsonify(respuesta)

    @app.route("/mis-solicitudes")
    @requiere_rol(Rol.EMPLEADO)
    def mis_solicitudes():
        estado = request.args.get("estado") or None
        filtro = EstadoSolicitud(estado) if estado in {e.value for e in EstadoSolicitud} else None
        servicio = piggi().solicitudes
        filas = [(s, servicio.calculo_de(s), g.usuario) for s in servicio.de_empleado(g.usuario, filtro)]
        return render_template("mis_solicitudes.html", titulo="Mis solicitudes", filas=filas, estado=estado)

    # ------------------------------------------------------------ supervisor
    @app.route("/aprobaciones")
    @requiere_rol(Rol.SUPERVISOR)
    def aprobaciones():
        servicio = piggi().solicitudes
        filas = [(s, servicio.calculo_de(s), piggi().repo_usuarios.obtener(s.empleado_id))
                 for s in servicio.de_area(g.usuario)]
        return render_template("aprobaciones.html", titulo="Aprobaciones",
                               pendientes=[f for f in filas if f[0].esta_pendiente],
                               revisadas=[f for f in filas if not f[0].esta_pendiente])

    @app.post("/aprobaciones/<int:solicitud_id>")
    @requiere_rol(Rol.SUPERVISOR)
    def revisar(solicitud_id: int):
        aprobar = request.form.get("accion") == "aprobar"
        try:
            s = piggi().solicitudes.revisar(g.usuario, solicitud_id, aprobar, request.form.get("comentario", ""))
            flash(f"Solicitud {s.codigo} {s.estado.value.lower()}", "exito")
        except PiggiError as e:
            flash(str(e), "error")
        return redirect(url_for("aprobaciones"))

    # ------------------------------------------------------------ reportes
    @app.route("/reportes")
    @requiere_rol(Rol.SUPERVISOR, Rol.ADMINISTRADOR)
    def reportes():
        servicio = piggi().reportes
        meses = servicio.meses_disponibles()
        mes = request.args.get("mes") or (meses[0] if meses else hoy().isoformat()[:7])
        empleado = request.args.get("empleado", type=int)
        filas = servicio.resumen(mes, empleado)
        empleados = [u for u in piggi().repo_usuarios.listar() if u.rol is Rol.EMPLEADO]
        return render_template("reportes.html", titulo="Reportes", filas=filas, meses=meses, mes=mes,
                               empleado=empleado, empleados=empleados, total=sum(f.total_valor for f in filas),
                               generado=datetime.now())

    @app.route("/reportes/nomina.csv")
    @requiere_rol(Rol.SUPERVISOR, Rol.ADMINISTRADOR)
    def nomina_csv():
        mes = request.args.get("mes") or hoy().isoformat()[:7]
        contenido = piggi().reportes.archivo_nomina_csv(g.usuario, mes)
        return Response(contenido, mimetype="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f"attachment; filename=piggi_nomina_{mes}.csv"})

    # ------------------------------------------------------------ administrador
    @app.route("/usuarios")
    @requiere_rol(Rol.ADMINISTRADOR)
    def usuarios():
        return render_template("usuarios.html", titulo="Usuarios y roles", lista=piggi().usuarios.listar())

    @app.route("/usuarios/nuevo", methods=["GET", "POST"], defaults={"usuario_id": None})
    @app.route("/usuarios/<int:usuario_id>", methods=["GET", "POST"])
    @requiere_rol(Rol.ADMINISTRADOR)
    def editar_usuario(usuario_id: int | None):
        existente = piggi().repo_usuarios.obtener(usuario_id) if usuario_id else None
        if usuario_id and existente is None:
            abort(404)
        if request.method == "POST":
            try:
                piggi().usuarios.guardar(
                    g.usuario, usuario_id=usuario_id, nombre=request.form.get("nombre", ""),
                    correo=request.form.get("correo", ""), rol=request.form.get("rol", "Empleado"),
                    area=request.form.get("area", ""), cargo=request.form.get("cargo", ""),
                    salario=request.form.get("salario", type=int) or 0,
                    activo=bool(request.form.get("activo")) if usuario_id else True)
                flash("Usuario guardado ✔", "exito")
                return redirect(url_for("usuarios"))
            except PiggiError as e:
                flash(str(e), "error")
        return render_template("usuario_form.html", titulo="Usuarios y roles", existente=existente,
                               roles=list(Rol), salario_minimo=config.SALARIO_MINIMO_2026)

    @app.route("/auditoria")
    @requiere_rol(Rol.ADMINISTRADOR)
    def auditoria():
        return render_template("auditoria.html", titulo="Auditoría", registros=piggi().repo_auditoria.listar())

    @app.route("/parametros")
    @requiere_rol(Rol.ADMINISTRADOR)
    def parametros():
        return render_template("parametros.html", titulo="Parámetros legales", config=config,
                               festivos=sorted(config.FESTIVOS_2026))

    @app.post("/notificaciones/leidas")
    @requiere_rol()
    def notificaciones_leidas():
        piggi().repo_notificaciones.marcar_leidas(g.usuario.id)
        return jsonify(ok=True)

    @app.errorhandler(403)
    def prohibido(_):
        return render_template("error.html", titulo="Acceso denegado",
                               mensaje="No tienes permiso para ver esta página."), 403

    @app.errorhandler(404)
    def no_encontrado(_):
        return render_template("error.html", titulo="No encontrado",
                               mensaje="La página que buscas no existe."), 404


if __name__ == "__main__":
    crear_app().run(debug=False, host="127.0.0.1", port=5000)

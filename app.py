"""Aplicación web principal (Flask). Ejecuta:  python app.py"""
import hmac
import secrets
import sqlite3
import time
from datetime import timedelta
from functools import wraps
from io import BytesIO

from flask import (Flask, abort, flash, redirect, render_template, request,
                   send_file, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import config
import database
import excel
import onedrive
import servicios
from api import api

if len(config.SECRET_KEY) < 16:
    raise RuntimeError("Falta SECRET_KEY. Ejecuta primero:  python preparar.py")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=config.PRODUCCION,
    PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    MAX_CONTENT_LENGTH=1024 * 1024,
)
database.inicializar()
app.teardown_appcontext(database.cerrar_bd)
app.register_blueprint(api)

# Se usa para que un usuario inexistente tarde lo mismo que una clave errada
HASH_FALSO = generate_password_hash(secrets.token_hex(8))


def con_sesion(vista):
    """Decorador: solo entra quien haya iniciado sesión."""
    @wraps(vista)
    def envuelta(*args, **kwargs):
        if "usuario" not in session:
            return redirect(url_for("entrar"))
        return vista(*args, **kwargs)
    return envuelta


@app.before_request
def proteger_formularios():
    """Protección CSRF: cada formulario debe traer el token de la sesión."""
    if request.method == "POST" and request.blueprint != "api":
        esperado = session.get("csrf", "")
        recibido = request.form.get("csrf", "")
        if not esperado or not hmac.compare_digest(esperado.encode(), recibido.encode()):
            abort(400, "El formulario venció. Recarga la página e intenta de nuevo.")


@app.context_processor
def variables_comunes():
    """Datos disponibles en todas las plantillas HTML."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"ajustes": database.leer_ajustes(database.obtener_bd()), "csrf": session["csrf"]}


@app.template_filter("dinero")
def dinero(valor):
    texto = f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return texto.removesuffix(",00")


@app.template_filter("cantidad")
def cantidad(valor):
    return f"{valor:.3f}".rstrip("0").rstrip(".").replace(".", ",")


@app.route("/entrar", methods=["GET", "POST"])
def entrar():
    if request.method == "POST":
        usuario = request.form.get("usuario", "").strip()
        fila = database.obtener_bd().execute(
            "SELECT * FROM usuarios WHERE usuario = ?", (usuario,)).fetchone()
        clave_ok = check_password_hash(
            fila["clave_hash"] if fila else HASH_FALSO, request.form.get("clave", ""))
        if fila and clave_ok:
            session.clear()
            session.permanent = True
            session["usuario"] = usuario
            return redirect(url_for("inicio"))
        time.sleep(1)  # frena un poco los intentos repetidos
        flash("Usuario o clave incorrectos.", "error")
    return render_template("entrar.html")


@app.post("/salir")
def salir():
    session.clear()
    return redirect(url_for("entrar"))


@app.get("/")
@con_sesion
def inicio():
    buscar = request.args.get("buscar", "")
    productos = servicios.listar_productos(database.obtener_bd(), buscar)
    bajos = sum(1 for p in productos if p["stock"] <= p["stock_minimo"])
    return render_template("inventario.html", productos=productos, buscar=buscar, bajos=bajos)


@app.route("/producto/nuevo", methods=["GET", "POST"])
@app.route("/producto/<int:producto_id>", methods=["GET", "POST"])
@con_sesion
def producto(producto_id=None):
    bd = database.obtener_bd()
    actual = None
    if producto_id:
        actual = bd.execute(
            "SELECT * FROM productos WHERE id = ? AND activo = 1", (producto_id,)).fetchone()
        if actual is None:
            abort(404)
    datos = request.form if request.method == "POST" else (dict(actual) if actual else {})
    if request.method == "POST":
        try:
            servicios.guardar_producto(bd, request.form, producto_id)
            flash("Producto guardado. Precio de venta calculado.", "ok")
            return redirect(url_for("inicio"))
        except servicios.ErrorDatos as error:
            flash(str(error), "error")
    elif actual:  # mostrar números en formato local
        datos["costo"] = cantidad(actual["costo"])
        datos["stock_minimo"] = cantidad(actual["stock_minimo"])
    tipos = bd.execute("SELECT * FROM tipos ORDER BY nombre").fetchall()
    return render_template("producto.html", datos=datos, tipos=tipos, actual=actual)


@app.post("/producto/<int:producto_id>/archivar")
@con_sesion
def archivar(producto_id):
    bd = database.obtener_bd()
    with bd:  # no se borra, para conservar el historial
        bd.execute("UPDATE productos SET activo = 0 WHERE id = ?", (producto_id,))
    flash("Producto archivado.", "ok")
    return redirect(url_for("inicio"))


@app.route("/movimientos", methods=["GET", "POST"])
@con_sesion
def movimientos():
    bd = database.obtener_bd()
    if request.method == "POST":
        f = request.form
        try:
            servicios.registrar_movimiento(
                bd, f.get("producto_id", type=int), f.get("clase"),
                f.get("cantidad"), f.get("valor"), f.get("nota"))
            flash("Movimiento registrado.", "ok")
            return redirect(url_for("movimientos"))
        except servicios.ErrorDatos as error:
            flash(str(error), "error")
    return render_template(
        "movimientos.html",
        productos=servicios.listar_productos(bd),
        movimientos=servicios.listar_movimientos(bd, 50),
    )


@app.route("/ajustes", methods=["GET", "POST"])
@con_sesion
def ajustes():
    bd = database.obtener_bd()
    if request.method == "POST":
        f = request.form
        try:
            with bd:
                if f.get("accion") == "tienda":
                    nombre = f.get("nombre_tienda", "").strip() or "Mi Tienda"
                    redondeo = servicios.a_numero(f.get("redondeo"), "Redondeo")
                    database.guardar_ajuste(bd, "nombre_tienda", nombre[:60])
                    database.guardar_ajuste(bd, "moneda", f.get("moneda", "$").strip()[:5] or "$")
                    database.guardar_ajuste(bd, "redondeo", f"{redondeo:.2f}")
                else:
                    nombre = f.get("nombre", "").strip()
                    if not nombre:
                        raise servicios.ErrorDatos("Escribe el nombre del tipo.")
                    margen = servicios.a_numero(f.get("margen"), "Margen")
                    if f.get("tipo_id"):
                        bd.execute("UPDATE tipos SET nombre = ?, margen = ? WHERE id = ?",
                                   (nombre, margen, f.get("tipo_id", type=int)))
                    else:
                        bd.execute("INSERT INTO tipos (nombre, margen) VALUES (?, ?)",
                                   (nombre, margen))
                servicios.recalcular_precios(bd)
            flash("Ajustes guardados y precios recalculados.", "ok")
            return redirect(url_for("ajustes"))
        except servicios.ErrorDatos as error:
            flash(str(error), "error")
        except sqlite3.IntegrityError:
            flash("Ya existe un tipo con ese nombre.", "error")
    return render_template(
        "ajustes.html",
        tipos=bd.execute("SELECT * FROM tipos ORDER BY nombre").fetchall(),
        od_listo=onedrive.configurado(),
        od_conectado=bool(database.leer_ajustes(bd).get("ms_refresh_token")),
    )


@app.get("/excel")
@con_sesion
def descargar_excel():
    contenido = excel.generar_excel(database.obtener_bd())
    return send_file(
        BytesIO(contenido), as_attachment=True,
        download_name=f"inventario_{database.ahora()[:10]}.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/onedrive/conectar")
@con_sesion
def onedrive_conectar():
    if not onedrive.configurado():
        flash("Falta configurar MS_CLIENT_ID y MS_CLIENT_SECRET en .env", "error")
        return redirect(url_for("ajustes"))
    session["od_estado"] = secrets.token_urlsafe(16)
    return redirect(onedrive.url_autorizacion(session["od_estado"]))


@app.get("/onedrive/respuesta")
@con_sesion
def onedrive_respuesta():
    estado = session.pop("od_estado", None)
    codigo = request.args.get("code")
    if not estado or request.args.get("state") != estado or not codigo:
        flash("No se completó la conexión con OneDrive.", "error")
    else:
        try:
            onedrive.guardar_codigo(database.obtener_bd(), codigo)
            flash("OneDrive conectado.", "ok")
        except servicios.ErrorDatos as error:
            flash(str(error), "error")
    return redirect(url_for("ajustes"))


@app.post("/onedrive/subir")
@con_sesion
def onedrive_subir():
    bd = database.obtener_bd()
    try:
        nombre = f"inventario_{database.ahora()[:10]}.xlsx"
        onedrive.subir(bd, nombre, excel.generar_excel(bd))
        flash(f"Guardado en tu OneDrive: carpeta Inventario, archivo {nombre}", "ok")
    except servicios.ErrorDatos as error:
        flash(str(error), "error")
    return redirect(url_for("inicio"))


if __name__ == "__main__":
    # debug solo en tu computador; en la web publicada este bloque no se usa
    app.run(debug=not config.PRODUCCION)

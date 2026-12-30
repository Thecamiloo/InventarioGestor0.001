"""API REST en formato JSON. Toda petición lleva el encabezado X-API-Key."""
import hmac

from flask import Blueprint, jsonify, request

import config
import database
import servicios

api = Blueprint("api", __name__, url_prefix="/api")


@api.before_request
def revisar_llave():
    llave = request.headers.get("X-API-Key", "")
    if not config.API_KEY or not hmac.compare_digest(llave.encode(), config.API_KEY.encode()):
        return jsonify(error="Llave de API inválida o ausente."), 401


@api.errorhandler(servicios.ErrorDatos)
def error_datos(error):
    return jsonify(error=str(error)), 400


def _json():
    datos = request.get_json(silent=True)
    if not isinstance(datos, dict):
        raise servicios.ErrorDatos("Envía un objeto JSON.")
    return datos


@api.get("/productos")
def ver_productos():
    filas = servicios.listar_productos(database.obtener_bd(), request.args.get("buscar", ""))
    return jsonify([dict(f) for f in filas])


@api.post("/productos")
def crear_producto():
    nuevo = servicios.guardar_producto(database.obtener_bd(), _json())
    return jsonify(id=nuevo), 201


@api.get("/movimientos")
def ver_movimientos():
    return jsonify([dict(f) for f in servicios.listar_movimientos(database.obtener_bd(), 100)])


@api.post("/movimientos")
def crear_movimiento():
    d = _json()
    producto_id = int(servicios.a_numero(d.get("producto_id"), "producto_id", mayor_que_cero=True))
    nuevo = servicios.registrar_movimiento(
        database.obtener_bd(), producto_id, d.get("clase"), d.get("cantidad"),
        d.get("valor_unitario"), d.get("nota", ""),
    )
    return jsonify(id=nuevo), 201

"""Todo lo que toca la base de datos (SQLite viene incluido con Python)."""
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo

from flask import g

import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    usuario TEXT UNIQUE NOT NULL,
    clave_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ajustes (
    clave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tipos (
    id INTEGER PRIMARY KEY,
    nombre TEXT UNIQUE NOT NULL COLLATE NOCASE,
    margen REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY,
    codigo TEXT UNIQUE NOT NULL COLLATE NOCASE,
    nombre TEXT NOT NULL,
    tipo_id INTEGER NOT NULL REFERENCES tipos(id),
    costo REAL NOT NULL,
    precio_venta REAL NOT NULL,
    stock REAL NOT NULL DEFAULT 0,
    stock_minimo REAL NOT NULL DEFAULT 0,
    activo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS movimientos (
    id INTEGER PRIMARY KEY,
    fecha TEXT NOT NULL,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    clase TEXT NOT NULL CHECK (clase IN ('entrada', 'salida')),
    cantidad REAL NOT NULL CHECK (cantidad > 0),
    valor_unitario REAL NOT NULL,
    nota TEXT NOT NULL DEFAULT ''
);
"""

AJUSTES_INICIALES = {
    "nombre_tienda": "Mi Tienda",
    "moneda": "$",
    "redondeo": "100",  # el precio de venta sube al siguiente múltiplo de este número
}


def conectar():
    bd = sqlite3.connect(config.RUTA_BD, timeout=10)# abre el archivo (si no existe, lo crea)
    bd.row_factory = sqlite3.Row # permite usar fila["nombre"] en vez de fila[1]
    bd.execute("PRAGMA foreign_keys = ON")    
    return bd


def obtener_bd():
    """Una conexión por cada visita a la web."""
    if "bd" not in g:
        g.bd = conectar()
    return g.bd


def cerrar_bd(_error=None):
    bd = g.pop("bd", None)
    if bd is not None:
        bd.close()


def inicializar():
    """Crea las tablas y los datos iniciales si no existen."""
    bd = conectar()
    with bd:
        bd.executescript(ESQUEMA)
        for clave, valor in AJUSTES_INICIALES.items():
            bd.execute("INSERT OR IGNORE INTO ajustes VALUES (?, ?)", (clave, valor))
        if not bd.execute("SELECT 1 FROM tipos LIMIT 1").fetchone():
            bd.executemany(
                "INSERT INTO tipos (nombre, margen) VALUES (?, ?)",
                [("Abarrotes", 25), ("Bebidas", 30), ("Aseo", 30), ("Otros", 35)],
            )
    bd.close()


def leer_ajustes(bd):
    return {f["clave"]: f["valor"] for f in bd.execute("SELECT * FROM ajustes")}


def guardar_ajuste(bd, clave, valor):
    bd.execute(
        "INSERT INTO ajustes VALUES (?, ?) ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor",
        (clave, valor),
    )


def ahora():
    return datetime.now(ZoneInfo(config.ZONA_HORARIA)).strftime("%Y-%m-%d %H:%M:%S")

"""Reglas del negocio. La web y la API usan estas mismas funciones."""
import math
import re
from decimal import ROUND_CEILING, Decimal

import database


class ErrorDatos(ValueError):
    """Error que se le puede mostrar al usuario."""


def a_numero(texto, campo, minimo=0, mayor_que_cero=False):
    """Acepta 1500, 1.500, 1.500,50 o 2,5 (formato colombiano)."""
    if isinstance(texto, (int, float)) and not isinstance(texto, bool):
        numero = float(texto)
    else:
        limpio = str(texto or "").strip().replace("$", "").replace(" ", "")
        if re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+(,\d+)?", limpio):
            limpio = limpio.replace(".", "")
        limpio = limpio.replace(",", ".")
        try:
            numero = float(limpio)
        except ValueError:
            raise ErrorDatos(f"{campo}: escribe un número válido.")
    if not math.isfinite(numero) or numero > 1e12:
        raise ErrorDatos(f"{campo}: número fuera de rango.")
    if numero < minimo or (mayor_que_cero and numero <= 0):
        raise ErrorDatos(f"{campo}: el número es demasiado pequeño.")
    return numero


def precio_recomendado(costo, margen, redondeo):
    """costo + margen %, redondeado hacia arriba al múltiplo elegido."""
    precio = Decimal(str(costo)) * (1 + Decimal(str(margen)) / 100)
    paso = Decimal(str(redondeo))
    if paso > 0:
        precio = (precio / paso).to_integral_value(rounding=ROUND_CEILING) * paso
    return float(round(precio, 2))


def listar_productos(bd, buscar=""):
    patron = f"%{buscar.strip()}%"
    return bd.execute(
        """SELECT p.*, t.nombre AS tipo, t.margen FROM productos p
           JOIN tipos t ON t.id = p.tipo_id
           WHERE p.activo = 1 AND (p.nombre LIKE ? OR p.codigo LIKE ?)
           ORDER BY p.nombre""",
        (patron, patron),
    ).fetchall()


def guardar_producto(bd, datos, producto_id=None):
    """Crea (producto_id=None) o edita un producto. Calcula solo el precio de venta."""
    codigo = str(datos.get("codigo") or "").strip()
    nombre = str(datos.get("nombre") or "").strip()
    if not codigo or not nombre:
        raise ErrorDatos("El código y el nombre son obligatorios.")
    tipo_id = int(a_numero(datos.get("tipo_id"), "Tipo de producto", mayor_que_cero=True))
    tipo = bd.execute("SELECT * FROM tipos WHERE id = ?", (tipo_id,)).fetchone()
    if tipo is None:
        raise ErrorDatos("Ese tipo de producto no existe.")
    costo = a_numero(datos.get("costo"), "Costo unitario", mayor_que_cero=True)
    minimo = a_numero(datos.get("stock_minimo") or 0, "Stock mínimo")
    ajustes = database.leer_ajustes(bd)
    precio = precio_recomendado(costo, tipo["margen"], ajustes["redondeo"])

    repetido = bd.execute(
        "SELECT id, activo FROM productos WHERE codigo = ?", (codigo,)
    ).fetchone()
    if repetido and repetido["id"] != producto_id:
        estado = "" if repetido["activo"] else " (está archivado)"
        raise ErrorDatos(f"Ya existe un producto con ese código{estado}.")

    if producto_id is None:
        inicial = a_numero(datos.get("stock_inicial") or 0, "Cantidad inicial")
        with bd:
            nuevo = bd.execute(
                """INSERT INTO productos
                   (codigo, nombre, tipo_id, costo, precio_venta, stock_minimo)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (codigo, nombre, tipo_id, costo, precio, minimo),
            ).lastrowid
        if inicial > 0:
            registrar_movimiento(bd, nuevo, "entrada", inicial, nota="Inventario inicial")
        return nuevo

    with bd:
        cambiado = bd.execute(
            """UPDATE productos SET codigo=?, nombre=?, tipo_id=?, costo=?,
               precio_venta=?, stock_minimo=? WHERE id=? AND activo=1""",
            (codigo, nombre, tipo_id, costo, precio, minimo, producto_id),
        ).rowcount
    if not cambiado:
        raise ErrorDatos("Producto no encontrado.")
    return producto_id


def registrar_movimiento(bd, producto_id, clase, cantidad, valor=None, nota=""):
    """Entrada: suma al stock. Salida: resta y nunca deja el stock en negativo."""
    if clase not in ("entrada", "salida"):
        raise ErrorDatos("La clase debe ser 'entrada' o 'salida'.")
    cantidad = round(a_numero(cantidad, "Cantidad", mayor_que_cero=True), 3)
    if cantidad <= 0:
        raise ErrorDatos("Cantidad: el número es demasiado pequeño.")
    producto = bd.execute(
        "SELECT * FROM productos WHERE id = ? AND activo = 1", (producto_id,)
    ).fetchone()
    if producto is None:
        raise ErrorDatos("Producto no encontrado.")
    if valor in (None, ""):
        valor = producto["costo"] if clase == "entrada" else producto["precio_venta"]
    valor = a_numero(valor, "Valor unitario", mayor_que_cero=True)

    with bd:  # si algo falla, no se guarda nada a medias
        if clase == "entrada":
            bd.execute(
                "UPDATE productos SET stock = ROUND(stock + ?, 3) WHERE id = ?",
                (cantidad, producto_id),
            )
            if valor != producto["costo"]:  # llegó con costo nuevo: recalcular precio
                margen = bd.execute(
                    "SELECT margen FROM tipos WHERE id = ?", (producto["tipo_id"],)
                ).fetchone()["margen"]
                redondeo = database.leer_ajustes(bd)["redondeo"]
                bd.execute(
                    "UPDATE productos SET costo = ?, precio_venta = ? WHERE id = ?",
                    (valor, precio_recomendado(valor, margen, redondeo), producto_id),
                )
        else:
            hecho = bd.execute(
                "UPDATE productos SET stock = ROUND(stock - ?, 3) WHERE id = ? AND stock >= ?",
                (cantidad, producto_id, cantidad),
            ).rowcount
            if not hecho:
                raise ErrorDatos(f"No hay suficiente stock. Disponible: {producto['stock']:g}")
        return bd.execute(
            """INSERT INTO movimientos
               (fecha, producto_id, clase, cantidad, valor_unitario, nota)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (database.ahora(), producto_id, clase, cantidad, valor, str(nota or "").strip()[:200]),
        ).lastrowid


def listar_movimientos(bd, limite=-1):
    return bd.execute(
        """SELECT m.*, p.codigo, p.nombre AS producto FROM movimientos m
           JOIN productos p ON p.id = m.producto_id
           ORDER BY m.id DESC LIMIT ?""",
        (limite,),
    ).fetchall()


def recalcular_precios(bd):
    """Se usa al cambiar un margen o el redondeo."""
    redondeo = database.leer_ajustes(bd)["redondeo"]
    filas = bd.execute(
        "SELECT p.id, p.costo, t.margen FROM productos p JOIN tipos t ON t.id = p.tipo_id"
    ).fetchall()
    for f in filas:
        bd.execute(
            "UPDATE productos SET precio_venta = ? WHERE id = ?",
            (precio_recomendado(f["costo"], f["margen"], redondeo), f["id"]),
        )

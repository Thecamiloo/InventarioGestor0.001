"""Genera el archivo de Excel con openpyxl."""
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

import servicios


def _hoja(libro, titulo, encabezados, filas, anchos, columnas_dinero):
    hoja = libro.create_sheet(titulo)
    hoja.append(encabezados)
    for numero, fila in enumerate(filas, start=2):
        for columna, valor in enumerate(fila, start=1):
            celda = hoja.cell(row=numero, column=columna, value=valor)
            if isinstance(valor, str):
                celda.data_type = "s"  # un texto que empieza por "=" no se vuelve fórmula
            elif columna in columnas_dinero:
                celda.number_format = "#,##0.##"
    for celda in hoja[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1F4E5F")
        celda.alignment = Alignment(horizontal="center")
    for indice, ancho in enumerate(anchos):
        hoja.column_dimensions[chr(ord("A") + indice)].width = ancho
    hoja.freeze_panes = "A2"
    hoja.auto_filter.ref = hoja.dimensions


def generar_excel(bd):
    """Devuelve el Excel como bytes, con las hojas Inventario y Movimientos."""
    libro = Workbook()
    libro.remove(libro.active)
    _hoja(
        libro,
        "Inventario",
        ["Código", "Producto", "Tipo", "Costo unitario", "Precio venta", "Stock", "Stock mínimo"],
        [
            [p["codigo"], p["nombre"], p["tipo"], p["costo"], p["precio_venta"], p["stock"], p["stock_minimo"]]
            for p in servicios.listar_productos(bd)
        ],
        [14, 36, 18, 16, 16, 10, 14],
        {4, 5},
    )
    _hoja(
        libro,
        "Movimientos",
        ["Fecha", "Clase", "Código", "Producto", "Cantidad", "Valor unitario", "Total", "Nota"],
        [
            [m["fecha"], m["clase"], m["codigo"], m["producto"], m["cantidad"],
             m["valor_unitario"], round(m["cantidad"] * m["valor_unitario"], 2), m["nota"]]
            for m in servicios.listar_movimientos(bd)
        ],
        [20, 10, 14, 36, 10, 16, 16, 30],
        {6, 7},
    )
    memoria = BytesIO()
    libro.save(memoria)
    return memoria.getvalue()

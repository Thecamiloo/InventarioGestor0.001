"""Pruebas automáticas:  python -m unittest pruebas -v"""
import os
import tempfile
import unittest
from io import BytesIO

carpeta = tempfile.mkdtemp()
os.environ.update(RUTA_BD=os.path.join(carpeta, "prueba.db"), SECRET_KEY="x" * 32,
                  API_KEY="llave-de-prueba", PRODUCCION="0")

from openpyxl import load_workbook  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

import database  # noqa: E402
import servicios  # noqa: E402
from app import app  # noqa: E402

LLAVE = {"X-API-Key": "llave-de-prueba"}


class Pruebas(unittest.TestCase):
    def setUp(self):
        self.bd = database.conectar()
        with self.bd:
            for tabla in ("movimientos", "productos", "usuarios"):
                self.bd.execute(f"DELETE FROM {tabla}")
            self.bd.execute("INSERT INTO usuarios (usuario, clave_hash) VALUES (?, ?)",
                            ("ana", generate_password_hash("clave-segura")))
        self.tipo = self.bd.execute("SELECT id FROM tipos WHERE nombre='Bebidas'").fetchone()[0]
        self.cliente = app.test_client()

    def tearDown(self):
        self.bd.close()

    def crear(self, codigo="A1", nombre="Gaseosa", inicial="10"):
        return servicios.guardar_producto(self.bd, {
            "codigo": codigo, "nombre": nombre, "tipo_id": self.tipo,
            "costo": "1.500", "stock_inicial": inicial})

    def producto(self, pid):
        return self.bd.execute("SELECT * FROM productos WHERE id=?", (pid,)).fetchone()

    def entrar(self):
        self.cliente.get("/entrar")
        with self.cliente.session_transaction() as s:
            token = s["csrf"]
        self.cliente.post("/entrar", data={"usuario": "ana", "clave": "clave-segura", "csrf": token})
        self.cliente.get("/")
        with self.cliente.session_transaction() as s:
            return s["csrf"]

    def test_numeros_colombianos(self):
        for texto, valor in [("1.500", 1500), ("1.500,50", 1500.5), ("2,5", 2.5),
                             ("0.500", 0.5), ("1500", 1500)]:
            self.assertEqual(servicios.a_numero(texto, "n"), valor, texto)
        for malo in ["", "abc", "-1", "nan", "inf"]:
            with self.assertRaises(servicios.ErrorDatos):
                servicios.a_numero(malo, "n")

    def test_precio_automatico(self):
        p = self.producto(self.crear())
        self.assertEqual(p["precio_venta"], 2000)  # 1500 + 30% = 1950, sube a 2000
        self.assertEqual(p["stock"], 10)

    def test_entradas_y_salidas(self):
        pid = self.crear()
        servicios.registrar_movimiento(self.bd, pid, "salida", "3")
        self.assertEqual(self.producto(pid)["stock"], 7)
        with self.assertRaises(servicios.ErrorDatos):
            servicios.registrar_movimiento(self.bd, pid, "salida", "8")
        self.assertEqual(self.producto(pid)["stock"], 7)
        servicios.registrar_movimiento(self.bd, pid, "entrada", "5", "2.000")
        p = self.producto(pid)
        self.assertEqual((p["stock"], p["costo"], p["precio_venta"]), (12, 2000, 2600))

    def test_web_completa(self):
        self.assertEqual(self.cliente.get("/").status_code, 302)
        token = self.entrar()
        r = self.cliente.post("/producto/nuevo", follow_redirects=True, data={
            "csrf": token, "codigo": "B2", "nombre": "Agua", "tipo_id": self.tipo,
            "costo": "1000", "stock_inicial": "4"})
        self.assertIn("Agua", r.text)
        pid = self.bd.execute("SELECT id FROM productos WHERE codigo='B2'").fetchone()[0]
        r = self.cliente.post("/movimientos", follow_redirects=True, data={
            "csrf": token, "producto_id": pid, "clase": "salida", "cantidad": "1"})
        self.assertIn("Movimiento registrado", r.text)
        for ruta in ["/", "/movimientos", "/ajustes", "/producto/nuevo", f"/producto/{pid}"]:
            self.assertEqual(self.cliente.get(ruta).status_code, 200, ruta)
        r = self.cliente.post("/ajustes", follow_redirects=True, data={
            "csrf": token, "accion": "tienda", "nombre_tienda": "La Esquina",
            "moneda": "$", "redondeo": "50"})
        self.assertIn("La Esquina", r.text)
        self.assertEqual(self.producto(pid)["precio_venta"], 1300)
        self.assertEqual(self.cliente.post("/producto/nuevo", data={}).status_code, 400)

    def test_excel(self):
        self.crear(nombre="=1+1")
        self.entrar()
        r = self.cliente.get("/excel")
        libro = load_workbook(BytesIO(r.data))
        self.assertEqual(libro.sheetnames, ["Inventario", "Movimientos"])
        self.assertEqual(libro["Inventario"]["B2"].value, "=1+1")
        self.assertEqual(libro["Inventario"]["B2"].data_type, "s")

    def test_api(self):
        self.assertEqual(self.cliente.get("/api/productos").status_code, 401)
        r = self.cliente.post("/api/productos", headers=LLAVE, json={
            "codigo": "C3", "nombre": "Jugo", "tipo_id": self.tipo, "costo": 1000})
        self.assertEqual(r.status_code, 201)
        r = self.cliente.post("/api/movimientos", headers=LLAVE, json={
            "producto_id": r.json["id"], "clase": "salida", "cantidad": 1})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(len(self.cliente.get("/api/productos", headers=LLAVE).json), 1)


if __name__ == "__main__":
    unittest.main()

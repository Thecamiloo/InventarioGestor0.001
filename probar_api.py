"""Ejemplo de cómo otro programa usa tu API. Con la web encendida: python probar_api.py"""
import requests

import config

URL = "http://127.0.0.1:5000/api"  # cámbiala por https://TUUSUARIO.pythonanywhere.com/api
CABECERAS = {"X-API-Key": config.API_KEY}

r = requests.get(f"{URL}/productos", headers=CABECERAS, timeout=20)
print(r.status_code, r.json())

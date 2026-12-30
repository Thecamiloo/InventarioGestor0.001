"""Se ejecuta una vez: crea el .env con claves aleatorias y tu usuario."""
import secrets
from getpass import getpass
from pathlib import Path

ruta_env = Path(__file__).resolve().parent / ".env"
if not ruta_env.exists():
    ruta_env.write_text(
        f"SECRET_KEY={secrets.token_hex(32)}\nAPI_KEY={secrets.token_urlsafe(32)}\n"
        "PRODUCCION=0\nZONA_HORARIA=America/Bogota\n"
        "MS_CLIENT_ID=\nMS_CLIENT_SECRET=\n"
        "MS_REDIRECT_URI=http://localhost:5000/onedrive/respuesta\n",
        encoding="utf-8",
    )
    print("Archivo .env creado.")

from werkzeug.security import generate_password_hash  # noqa: E402

import database  # noqa: E402  (se importa después de crear el .env)

database.inicializar()
usuario = input("Nombre de usuario: ").strip()
print("La clave no se ve mientras la escribes; es normal.")
clave = getpass("Clave (mínimo 8 caracteres): ")
if not usuario or len(clave) < 8 or clave != getpass("Repite la clave: "):
    raise SystemExit("No se guardó: usuario vacío, clave corta o claves distintas.")

bd = database.conectar()
with bd:
    bd.execute(
        "INSERT INTO usuarios (usuario, clave_hash) VALUES (?, ?) "
        "ON CONFLICT(usuario) DO UPDATE SET clave_hash = excluded.clave_hash",
        (usuario, generate_password_hash(clave)),
    )
bd.close()
print("Usuario guardado.")

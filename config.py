"""Configuración general. Los secretos se leen del archivo .env (nunca van en el código)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "")
API_KEY = os.getenv("API_KEY", "")
RUTA_BD = os.getenv("RUTA_BD") or str(BASE_DIR / "inventario.db")
ZONA_HORARIA = os.getenv("ZONA_HORARIA", "America/Bogota")
# Pon PRODUCCION=1 en la web publicada (con https)
PRODUCCION = os.getenv("PRODUCCION", "0") == "1"

# OneDrive (opcional)
MS_CLIENT_ID = os.getenv("MS_CLIENT_ID", "")
MS_CLIENT_SECRET = os.getenv("MS_CLIENT_SECRET", "")
MS_REDIRECT_URI = os.getenv("MS_REDIRECT_URI", "http://localhost:5000/onedrive/respuesta")

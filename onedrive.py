"""Conexión con OneDrive personal usando Microsoft Graph (OAuth 2.0)."""
from urllib.parse import urlencode

import requests

import config
import database
from servicios import ErrorDatos

AUTORIDAD = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
PERMISOS = "offline_access Files.ReadWrite"
DESTINO = "https://graph.microsoft.com/v1.0/me/drive/root:/Inventario/{nombre}:/content"


def configurado():
    return bool(config.MS_CLIENT_ID and config.MS_CLIENT_SECRET)


def url_autorizacion(estado):
    """Paso 1: enviar al usuario a iniciar sesión en Microsoft."""
    return f"{AUTORIDAD}/authorize?" + urlencode({
        "client_id": config.MS_CLIENT_ID,
        "response_type": "code",
        "redirect_uri": config.MS_REDIRECT_URI,
        "scope": PERMISOS,
        "state": estado,
    })


def _pedir_token(bd, datos):
    datos.update(client_id=config.MS_CLIENT_ID, client_secret=config.MS_CLIENT_SECRET)
    try:
        respuesta = requests.post(f"{AUTORIDAD}/token", data=datos, timeout=30)
        cuerpo = respuesta.json()
    except (requests.RequestException, ValueError):
        raise ErrorDatos("No se pudo conectar con Microsoft. Revisa tu conexión o tu hosting.")
    if not respuesta.ok:
        raise ErrorDatos(f"Microsoft rechazó la conexión ({cuerpo.get('error', respuesta.status_code)}). "
                         "Vuelve a conectar OneDrive en Ajustes.")
    if cuerpo.get("refresh_token"):
        with bd:
            database.guardar_ajuste(bd, "ms_refresh_token", cuerpo["refresh_token"])
    return cuerpo["access_token"]


def guardar_codigo(bd, codigo):
    """Paso 2: cambiar el código que devuelve Microsoft por un token."""
    _pedir_token(bd, {
        "grant_type": "authorization_code",
        "code": codigo,
        "redirect_uri": config.MS_REDIRECT_URI,
    })


def subir(bd, nombre, contenido):
    """Paso 3: subir el archivo a la carpeta 'Inventario' de tu OneDrive."""
    refresco = database.leer_ajustes(bd).get("ms_refresh_token")
    if not refresco:
        raise ErrorDatos("Primero conecta tu OneDrive en Ajustes.")
    token = _pedir_token(bd, {"grant_type": "refresh_token", "refresh_token": refresco})
    try:
        respuesta = requests.put(
            DESTINO.format(nombre=nombre),
            headers={"Authorization": f"Bearer {token}"},
            data=contenido,
            timeout=60,
        )
    except requests.RequestException:
        raise ErrorDatos("No se pudo subir el archivo a OneDrive.")
    if not respuesta.ok:
        raise ErrorDatos(f"OneDrive respondió con error {respuesta.status_code}.")

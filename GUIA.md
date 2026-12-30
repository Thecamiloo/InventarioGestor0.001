# Gestor de inventario: guía paso a paso

## 0. Qué hace
Entradas y salidas de productos, tipos con margen propio, precio de venta recomendado automático, aviso de stock bajo, Excel, API y OneDrive (opcional). No hace facturación ni contabilidad de costos.

**Precio recomendado** = costo × (1 + margen %), redondeado hacia arriba.
Ejemplo: 1.500 + 30 % = 1.950, sube a 2.000 (redondeo de 100).

## 1. Instalar herramientas
1. Python desde https://www.python.org/downloads/ (en Windows marca **Add python.exe to PATH**).
2. Visual Studio Code desde https://code.visualstudio.com/
3. En VS Code, Extensiones (Ctrl+Shift+X): instala **Python** (de Microsoft).

## 2. Ejecutarlo en tu computador
Descomprime el .zip. En VS Code: **Archivo > Abrir carpeta > inventario**. Abre **Terminal > Nuevo terminal**.

Windows:

    py -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python preparar.py
    python app.py

Si PowerShell bloquea la activación, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
En Mac o Linux: `python3 -m venv .venv` y `source .venv/bin/activate`; lo demás es igual.

Abre http://localhost:5000 y entra con el usuario que creaste. Para apagarlo: Ctrl+C.

El **entorno virtual** (.venv) guarda las librerías de este proyecto aparte de las demás.
Para depurar: clic a la izquierda de un número de línea (punto rojo) y pulsa F5.

## 3. Cómo está armado

| Archivo | Para qué sirve | Qué aprendes |
|---|---|---|
| app.py | Páginas web (rutas) | Flask, GET/POST, sesiones |
| api.py | API en JSON | Códigos 200, 201, 400, 401 |
| servicios.py | Reglas: precios y stock | Funciones, validaciones |
| database.py | Base de datos SQLite | SQL, tablas |
| excel.py | Genera el Excel | openpyxl |
| onedrive.py | Sube a OneDrive | OAuth 2.0 |
| config.py y .env | Claves y ajustes | Secretos fuera del código |
| templates/, static/ | HTML y CSS | Plantillas Jinja |
| pruebas.py | Pruebas automáticas | unittest |

La lógica es Python. La apariencia usa HTML y CSS, que es lo que entiende el navegador.

El recorrido de una venta: navegador → ruta en `app.py` → `registrar_movimiento` en `servicios.py` → SQLite → página actualizada.

## 4. Probar tu API
Con la web encendida, abre otro terminal, activa .venv y ejecuta `python probar_api.py`.

| Método y ruta | Hace | Datos JSON |
|---|---|---|
| GET /api/productos | Lista productos | (opcional ?buscar=) |
| POST /api/productos | Crea producto | codigo, nombre, tipo_id, costo, stock_inicial |
| GET /api/movimientos | Últimos 100 | |
| POST /api/movimientos | Entrada o salida | producto_id, clase, cantidad |

Todas llevan el encabezado `X-API-Key` con el valor de tu `.env`. No la publiques.

## 5. Publicarlo gratis (PythonAnywhere)
Tu dirección será `https://TUUSUARIO.pythonanywhere.com`. Es un subdominio gratuito; un dominio propio (.com) cuesta.

Límites del plan gratis (diciembre de 2026): una web, 512 MB, 100 segundos de CPU al día, salida a internet solo a sitios permitidos, y **la web se apaga al mes si no la renuevas**.

1. Crea la cuenta **Beginner** en https://www.pythonanywhere.com
2. Pestaña **Files**: sube `inventario.zip`.
3. Pestaña **Consoles > Bash** (cambia la versión si usas otra):

        unzip inventario.zip
        cd inventario
        python3.13 -m venv .venv
        source .venv/bin/activate
        pip install -r requirements.txt
        python preparar.py
        nano .env

   En `nano` cambia `PRODUCCION=0` por `PRODUCCION=1`. Guarda con Ctrl+O, Enter, Ctrl+X.
4. Pestaña **Web > Add a new web app > Manual configuration**, con la misma versión de Python.
5. En **Virtualenv** escribe `/home/TUUSUARIO/inventario/.venv`
6. Abre el **WSGI configuration file**, borra todo y pega:

        import sys
        sys.path.insert(0, "/home/TUUSUARIO/inventario")
        from app import app as application

7. En **Static files**: URL `/static/`, carpeta `/home/TUUSUARIO/inventario/static`
8. Activa **Force HTTPS** y pulsa **Reload**. Abre tu enlace.

Cada mes: pestaña Web, botón para extender un mes. Si algo falla, mira el **Error log** en la misma pestaña.

Los datos de tu computador y los de la web son bases distintas.

## 6. Excel en OneDrive
OneDrive es de Microsoft. Con tu correo Gmail puedes crear una **cuenta Microsoft** en https://account.microsoft.com

**Opción fácil (recomendada para empezar):** botón **Descargar Excel** y arrastra el archivo a https://onedrive.live.com

**Opción automática** (botón Guardar en OneDrive). Microsoft pide registrar tu app en un directorio de Azure; crear la cuenta gratuita de Azure normalmente exige una tarjeta para verificar identidad.
1. En https://portal.azure.com : **Microsoft Entra ID > App registrations > New registration**.
2. Tipo de cuentas: las que incluyan **personal Microsoft accounts**.
3. Redirect URI, plataforma **Web**: `http://localhost:5000/onedrive/respuesta`. Luego, en Authentication, añade `https://TUUSUARIO.pythonanywhere.com/onedrive/respuesta`
4. **API permissions > Microsoft Graph > Delegated**: `Files.ReadWrite` y `offline_access`.
5. **Certificates & secrets > New client secret**. Copia el **Value** (se ve una sola vez y vence; anota la fecha).
6. En `.env` llena `MS_CLIENT_ID` (Application ID), `MS_CLIENT_SECRET` y, en la web, `MS_REDIRECT_URI` con la dirección https.
7. Reinicia, entra en **Ajustes > Conectar OneDrive**. En tu computador usa `localhost`, no `127.0.0.1`.

En el plan gratis de PythonAnywhere no pude confirmar que las direcciones de Microsoft estén permitidas. Si falla solo en la web, usa la opción fácil.

## 7. Antes de usarlo en un negocio real
- **Copia de seguridad:** descarga `inventario.db` y el Excel cada semana. El Excel es un reporte; la copia completa es el .db.
- Para cambiar o recuperar tu clave: `python preparar.py` con el mismo usuario.
- Una instalación sirve para **una tienda**. Para vender a varias, instala una por cliente.
- El plan gratis sirve para portafolio y pruebas; para un cliente que paga, usa un plan pagado.
- No reemplaza la facturación. Confirma con un contador qué exige la ley al negocio.

## 8. Portafolio y siguientes retos
Sube el proyecto a GitHub (`.gitignore` ya excluye tus claves y datos) y agrega capturas y el enlace. No publiques tu usuario real; muestra datos de ejemplo.

Retos, de fácil a difícil (después de cada uno corre `python -m unittest pruebas -v`):
1. Cambia los colores en `static/estilo.css`.
2. Añade el campo "proveedor" al producto.
3. Filtra movimientos por fecha.
4. Muestra el total vendido hoy.
5. Crea varios usuarios con distintos permisos.

# ============================================================================
# URLS DE DESPLIEGUE
# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"

URL_PRUEBA = URL_DESARROLLO

"""
Flujo: 01R_login_no_registrado — registro de cuenta nueva con OTP por correo.
Proyecto: Kobe (Sushi Corp)
Entorno: la URL la pregunta conftest / al ejecutar el script (Enter = URL_PRUEBA).

Alcance:
- Correo con alias Gmail único en cada ejecución (+reg…); el OTP llega al mismo buzón (KW_GMAIL_CUENTA).
- NO guarda .auth/registrado.json (la sesión nueva no debe pisar la cuenta fija de 02R).
- Bloqueado contra producción si URL_PRODUCCION está configurada en config.py.

Selectores: grabación Playwright codegen (nov-2026) sobre kobe-dev-sushicorp.vercel.app.
  Confirmados: «Ingresar», «Acceder con correo electrónico», «Correo electrónico», «Iniciar sesión»,
  casillas «Dígito N de», «Número telefónico», «Fecha de nacimiento», checkbox términos, «Crear cuenta».
  Ruido ignorado: navegación a /signin?guest=1, OTP hardcodeado y clic que abre «Términos de uso» en otra pestaña.

Ejecución:  python 01R_login_no_registrado.py
Pytest:     python -m pytest 01R_login_no_registrado.py -s

Variables (.env, KW_*): KW_REG_NOMBRE, KW_REG_APELLIDO, KW_GMAIL_CUENTA, KW_GMAIL_APP_PASSWORD, KW_MODO_OTP, KW_REG_TELEFONO,
  KW_REG_FECHA_NACIMIENTO, KW_OTP_*, KW_SLOWMO_MS (opcional).
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "01R_login_no_registrado_web"
TITULO_TEST = "Usuario no registrado › Registro de cuenta nueva con OTP por correo"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
# Tiempos cortos: en dev Kobe suele no haber pop-ups; fallar rápido si no aparecen modales/cookies
TIMEOUT_CORTO = 4_000
TIMEOUT_NAV = 20_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000
ESPERA_FORMULARIO_REGISTRO = 6_000

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import ejecutor, entorno, login_no_registrado
from r_flujos.ctx import ProveedorOTP


def _pasos(page, url, correo, obtener_otp, tracker):
    login_no_registrado.ejecutar_registro(page, url, correo, obtener_otp, _DATOS, tracker)


_DATOS: dict[str, str] = {}


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP, datos: dict[str, str]) -> None:
    global _DATOS
    _DATOS = datos
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos)


def test_login_no_registrado(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp, datos = entorno.preguntar_configuracion_registro()
        _ejecutar(url, correo, obtener_otp, datos)


if __name__ == "__main__":
    _url, _correo, _obtener_otp, _datos = entorno.preguntar_configuracion_registro()
    _ejecutar(_url, _correo, _obtener_otp, _datos)
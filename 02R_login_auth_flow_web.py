# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
02R_login_auth_flow_web
Usuario registrado › login OTP › perfil › guardar sesión › cerrar sesión.
Origen: grabación CSV 28-nov-2026 15:33 (kobe-dev-sushicorp.vercel.app).

- Correo fijo KW_USUARIO_CORREO (cuenta de pruebas definida en el .env).
- Tras OTP válido guarda .auth/registrado.json para fixtures `flujo_registrado`.
- Valida saludo «Hola, {KW_REG_NOMBRE} {KW_REG_APELLIDO}» y correo en perfil.

Ejecución:  python 02R_login_auth_flow_web.py
Pytest:     python -m pytest 02R_login_auth_flow_web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_REG_NOMBRE, KW_REG_APELLIDO, KW_REG_TELEFONO,
  KW_GMAIL_* / KW_OTP_* según KW_MODO_OTP, KW_SLOWMO_MS (opcional).
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "02R_login_auth_flow_web"
TITULO_TEST = "Usuario registrado › Login OTP › perfil › cerrar sesión"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 4_000
TIMEOUT_NAV = 20_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000
ESPERA_FORMULARIO_REGISTRO = 6_000

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import ejecutor, entorno, login_auth_flow
from r_flujos.ctx import ProveedorOTP

_DATOS_PERFIL: dict[str, str] = {}


def _pasos(page, url, correo, obtener_otp, tracker):
    login_auth_flow.ejecutar_login_auth_flow(page, url, correo, obtener_otp, _DATOS_PERFIL, tracker)


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP, datos: dict[str, str]) -> None:
    global _DATOS_PERFIL
    _DATOS_PERFIL = datos
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos)


def test_login_auth_flow(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp, datos = entorno.preguntar_configuracion_login()
        _ejecutar(url, correo, obtener_otp, datos)


if __name__ == "__main__":
    _url, _correo, _obtener_otp, _datos = entorno.preguntar_configuracion_login()
    _ejecutar(_url, _correo, _obtener_otp, _datos)
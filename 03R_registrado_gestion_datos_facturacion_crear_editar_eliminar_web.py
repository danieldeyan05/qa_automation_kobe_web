# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
03R_registrado_gestion_datos_facturacion_crear_editar_eliminar_web
Usuario registrado › perfil › datos de facturación: crear, editar y eliminar.
Origen: grabación CSV 28-nov-2026 16:12 (kobe-dev-sushicorp.vercel.app).

Siempre hace login OTP con KW_USUARIO_CORREO (contexto limpio, sin .auth previo).
Tras el login guarda .auth/registrado.json para otros tests.

Ejecución:  python 03R_registrado_gestion_datos_facturacion_crear_editar_eliminar_web.py
Pytest:     python -m pytest 03R_registrado_gestion_datos_facturacion_crear_editar_eliminar_web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_DOC_TIPO, KW_DOC_NUMERO, KW_REG_TELEFONO o KW_FACTURA_TELEFONO,
  KW_FACTURA_NOMBRE_LEGAL, KW_FACTURA_NOMBRE_EDITADO, KW_FACTURA_TIENDA (opcional), OTP según KW_MODO_OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "03R_registrado_gestion_datos_facturacion_crear_editar_eliminar_web"
TITULO_TEST = "Registrado › datos de facturación › crear / editar / eliminar"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000
ESPERA_FORMULARIO_REGISTRO = 8_000

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import ejecutor, entorno, gestion_datos_facturacion
from r_flujos.ctx import ProveedorOTP

_DATOS: dict[str, str] = {}


def _pasos(page, url, correo, obtener_otp, tracker):
    gestion_datos_facturacion.ejecutar_gestion_datos_facturacion(
        page, url, correo, obtener_otp, _DATOS, tracker,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP, datos: dict[str, str]) -> None:
    global _DATOS
    _DATOS = datos
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_gestion_datos_facturacion(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp, datos = entorno.preguntar_configuracion_facturacion()
        _ejecutar(url, correo, obtener_otp, datos)


if __name__ == "__main__":
    _url, _correo, _obtener_otp, _datos = entorno.preguntar_configuracion_facturacion()
    _ejecutar(_url, _correo, _obtener_otp, _datos)
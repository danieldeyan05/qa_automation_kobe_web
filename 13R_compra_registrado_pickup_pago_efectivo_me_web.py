# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
13R_compra_registrado_pickup_pago_efectivo_me_web
Usuario registrado › Pide y Retira (KOBE_LAB) › facturación guardada › efectivo valor exacto.
Origen: grabación CSV 28-nov-2026 19:37 (kobe-dev-sushicorp.vercel.app).

Login OTP › tienda KOBE LAB › 30 BOCADOS (NO SALSAS) › checkout datos facturación › efectivo ME.

Ejecución:  python 13R_compra_registrado_pickup_pago_efectivo_me_web.py
Pytest:     python -m pytest 13R_..._web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_REG_*, KW_DOC_NUMERO, KW_TIENDA_PICKUP,
  KW_BUSQUEDA_TIENDA_PICKUP, KW_FRAGMENTO_FACTURA_PERFIL, OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "13R_compra_registrado_pickup_pago_efectivo_me_web"
TITULO_TEST = "Registrado › Pickup › facturación guardada › efectivo exacto"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
TIMEOUT_PEDIDO = 90_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000
ESPERA_FORMULARIO_REGISTRO = 8_000

TIENDA_PICKUP = os.getenv("KW_TIENDA_PICKUP", "KOBE_LAB").strip()
BUSQUEDA_TIENDA_PICKUP = os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "kobe lab").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()
# En checkout el bloque suele mostrar «Deyan Deyan CI …»; el match prioriza KW_DOC_NUMERO.
FRAGMENTO_PERFIL_FACTURA = os.getenv("KW_FRAGMENTO_FACTURA_PERFIL", "").strip()
FRAGMENTO_DOC_FACTURA = os.getenv("KW_DOC_NUMERO", "").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.ctx import ProveedorOTP
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, correo, obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra_registrado_pickup_efectivo(
        page,
        url,
        correo,
        obtener_otp,
        tracker,
        nombre_tienda_pickup=TIENDA_PICKUP,
        busqueda_tienda_pickup=BUSQUEDA_TIENDA_PICKUP,
        producto_alt=PRODUCTO_ALT,
        opcion_wasabi="WASABI Y JENGIBRE",
        opcion_salsa="NO SALSAS",
        bebida="COCA COLA ORIGINAL 500 ML",
        pago_efectivo_modo="exacto",
        fragmento_perfil_factura=FRAGMENTO_PERFIL_FACTURA,
        fragmento_doc_factura=FRAGMENTO_DOC_FACTURA,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP) -> None:
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_compra_registrado_pickup_efectivo_me(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp = entorno.preguntar_configuracion_compra_registrado()
        _ejecutar(url, correo, obtener_otp)


if __name__ == "__main__":
    _url, _correo, _obtener_otp = entorno.preguntar_configuracion_compra_registrado()
    _ejecutar(_url, _correo, _obtener_otp)
# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
17R_compra_registrado_pickup_pago_tarjeta_cupon_producto_gratis_web
Usuario registrado › pickup › SPARKCOCA100 + producto regalo › tarjeta Nuvei.
Origen: grabación CSV 28-nov-2026 19:52 (kobe-dev-sushicorp.vercel.app).

Login OTP › KOBE_LAB › 30 BOCADOS › cupón producto › Agregar regalo › retiro › Nuvei.

Ejecución:  python 17R_..._web.py
Pytest:     python -m pytest 17R_..._web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_TARJETA_*, KW_CUPON_PRODUCTO (SPARKCOCA100),
  KW_TIENDA_PICKUP, KW_PUNTO_ENTREGA_VALUE, OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "17R_compra_registrado_pickup_pago_tarjeta_cupon_producto_gratis_web"
TITULO_TEST = "Registrado › Pickup › cupón producto gratis › tarjeta"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
TIMEOUT_PEDIDO = 90_000
TIMEOUT_PASARELA = 90_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000
ESPERA_FORMULARIO_REGISTRO = 8_000

TIENDA_PICKUP = os.getenv("KW_TIENDA_PICKUP", "KOBE_LAB").strip()
BUSQUEDA_TIENDA_PICKUP = os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()
CUPON_PRODUCTO = os.getenv("KW_CUPON_PRODUCTO", "SPARKCOCA100").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.ctx import ProveedorOTP
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, correo, obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra_registrado_pickup_tarjeta(
        page,
        url,
        correo,
        obtener_otp,
        tracker,
        nombre_tienda_pickup=TIENDA_PICKUP,
        busqueda_tienda_pickup=BUSQUEDA_TIENDA_PICKUP,
        producto_alt=PRODUCTO_ALT,
        opcion_wasabi="WASABI Y JENGIBRE",
        opcion_salsa="SOYA Y ANGUILA",
        bebida="COCA COLA ORIGINAL 500 ML",
        codigo_cupon=CUPON_PRODUCTO,
        regalo_tras_cupon=True,
        checkout_pickup_consumidor=False,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP) -> None:
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_compra_registrado_pickup_cupon_producto_tarjeta(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp = entorno.preguntar_configuracion_compra_registrado(tarjeta=True)
        print(f"▶ Cupón producto: {CUPON_PRODUCTO}")
        _ejecutar(url, correo, obtener_otp)


if __name__ == "__main__":
    _url, _correo, _obtener_otp = entorno.preguntar_configuracion_compra_registrado(tarjeta=True)
    print(f"▶ Cupón producto: {CUPON_PRODUCTO}")
    _ejecutar(_url, _correo, _obtener_otp)
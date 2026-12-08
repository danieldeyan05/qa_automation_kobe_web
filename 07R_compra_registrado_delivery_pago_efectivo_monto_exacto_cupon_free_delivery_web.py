# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
07R_compra_registrado_delivery_pago_efectivo_monto_exacto_cupon_free_delivery_web
Usuario registrado › domicilio › cupón KOBEDLVSPARK › efectivo valor exacto.
Origen: grabación CSV 28-nov-2026 17:39 (kobe-dev-sushicorp.vercel.app).

Login OTP › dirección guardada (TEST B) › 30 BOCADOS › cupón en carrito › checkout registrado › valor exacto.

Ejecución:  python 07R_compra_registrado_delivery_pago_efectivo_monto_exacto_cupon_free_delivery_web.py
Pytest:     python -m pytest 07R_..._web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_REG_*, KW_DOC_*, KW_CUPON_FREE_DELIVERY (default KOBEDLVSPARK), OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "07R_compra_registrado_delivery_pago_efectivo_monto_exacto_cupon_free_delivery_web"
TITULO_TEST = "Registrado › Delivery › cupón free delivery › efectivo exacto"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
TIMEOUT_PEDIDO = 90_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000
ESPERA_FORMULARIO_REGISTRO = 8_000

FRAGMENTO_DIRECCION_LISTA = os.getenv("KW_DIRECCION_LISTA_REGISTRADO", "TEST B").strip()
FRAGMENTO_DIRECCION_CABECERA = (
    os.getenv("KW_DIRECCION_CABECERA_REGISTRADO", "").strip()
    or FRAGMENTO_DIRECCION_LISTA
    or os.getenv("KW_DIRECCION_REFERENCIA", "KOBE LAB").strip()
)
LINEA_DIRECCION = os.getenv("KW_DIRECCION_REFERENCIA", "KOBE LAB").strip()
NOTA_ENTREGA = os.getenv("KW_NOTA_ENTREGA", LINEA_DIRECCION).strip()
PUNTO_ENTREGA = os.getenv("KW_PUNTO_ENTREGA_CHECKOUT", "KOBE LAB").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()
CODIGO_CUPON = os.getenv("KW_CUPON_FREE_DELIVERY", "KOBEDLVSPARK").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.ctx import ProveedorOTP
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, correo, obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra_registrado_delivery(
        page,
        url,
        correo,
        obtener_otp,
        tracker,
        fragmento_direccion_cabecera=FRAGMENTO_DIRECCION_CABECERA,
        fragmento_direccion_lista=FRAGMENTO_DIRECCION_LISTA,
        punto_entrega=PUNTO_ENTREGA,
        linea_direccion=LINEA_DIRECCION,
        nota_entrega=NOTA_ENTREGA,
        producto_alt=PRODUCTO_ALT,
        opcion_wasabi="WASABI Y JENGIBRE",
        metodo_pago="efectivo",
        pago_efectivo_modo="exacto",
        codigo_cupon=CODIGO_CUPON,
        facturacion_predeterminada=False,
        facturacion_consumidor=False,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP) -> None:
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_compra_registrado_delivery_cupon_efectivo_exacto(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp = entorno.preguntar_configuracion_compra_registrado()
        print(f"▶ Cupón: {CODIGO_CUPON}")
        _ejecutar(url, correo, obtener_otp)


if __name__ == "__main__":
    _url, _correo, _obtener_otp = entorno.preguntar_configuracion_compra_registrado()
    print(f"▶ Cupón: {CODIGO_CUPON}")
    _ejecutar(_url, _correo, _obtener_otp)
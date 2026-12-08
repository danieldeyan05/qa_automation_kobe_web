# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
12R_compra_registrado_delivery_pago_tarjeta_cupon_producto_gratis_mas_free_delivery_web
Usuario registrado › SPARKCOCA100 + producto regalo › KOBEDLVSPARK › predeterminados › tarjeta.
Origen: grabación CSV 28-nov-2026 19:25 (kobe-dev-sushicorp.vercel.app).

Login OTP › Casa predeterminada › 30 BOCADOS › cupón producto + Agregar regalo › free delivery › Nuvei.

Ejecución:  python 12R_..._web.py
Pytest:     python -m pytest 12R_..._web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_TARJETA_*, KW_CUPON_PRODUCTO (SPARKCOCA100),
  KW_CUPON_FREE_DELIVERY, KW_FRAGMENTO_ENTREGA_LINEA, KW_DOC_NUMERO, OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = (
    "12R_compra_registrado_delivery_pago_tarjeta_cupon_producto_gratis_mas_free_delivery_web"
)
TITULO_TEST = "Registrado › Delivery › cupón producto gratis + free delivery › tarjeta"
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

FRAGMENTO_DIRECCION_CABECERA = os.getenv("KW_PUNTO_ENTREGA", "Toledo").strip()
FRAGMENTO_DIRECCION_LISTA = os.getenv("KW_DIRECCION_LISTA_REGISTRADO", "Predeterminado").strip()
LINEA_DIRECCION = os.getenv("KW_DIRECCION_REFERENCIA", "TEST").strip()
NOTA_ENTREGA = os.getenv("KW_NOTA_ENTREGA", LINEA_DIRECCION).strip()
PUNTO_ENTREGA = os.getenv("KW_PUNTO_ENTREGA_CHECKOUT", "KOBE LAB").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()
CUPON_PRODUCTO = os.getenv("KW_CUPON_PRODUCTO", "SPARKCOCA100").strip()
CUPON_FREE_DELIVERY = os.getenv("KW_CUPON_FREE_DELIVERY", "KOBEDLVSPARK").strip()
FRAGMENTO_ENTREGA_CHECKOUT = os.getenv(
    "KW_FRAGMENTO_ENTREGA_LINEA",
    f"{LINEA_DIRECCION} · {LINEA_DIRECCION}",
).strip()
FRAGMENTO_FACTURA_CHECKOUT = os.getenv("KW_DOC_NUMERO", "").strip()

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
        metodo_pago="tarjeta",
        codigos_cupon=[CUPON_PRODUCTO, CUPON_FREE_DELIVERY],
        regalo_tras_primer_cupon=True,
        checkout_predeterminado_doble=True,
        fragmento_factura_checkout=FRAGMENTO_FACTURA_CHECKOUT,
        fragmento_entrega_checkout=FRAGMENTO_ENTREGA_CHECKOUT,
        facturacion_consumidor=False,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP) -> None:
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_compra_registrado_delivery_cupones_producto_tarjeta(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp = entorno.preguntar_configuracion_compra_registrado(tarjeta=True)
        print(f"▶ Cupones: {CUPON_PRODUCTO} + {CUPON_FREE_DELIVERY}")
        _ejecutar(url, correo, obtener_otp)


if __name__ == "__main__":
    _url, _correo, _obtener_otp = entorno.preguntar_configuracion_compra_registrado(tarjeta=True)
    print(f"▶ Cupones: {CUPON_PRODUCTO} + {CUPON_FREE_DELIVERY}")
    _ejecutar(_url, _correo, _obtener_otp)
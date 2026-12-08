# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
25A_compra_anonimo_delivery_a_pickup_pago_tarjeta_web
Usuario anónimo › Domicilio › cambio a Pide y Retira (vaciar carrito) › tarjeta Nuvei.
Origen: CSV 14:53 (kobe-dev-sushicorp-2026-11-28-14-53-10.csv).

KW_DIRECCION_BUSQUEDA por defecto «Kobe, Francisco Salazar, Quito» en este test; tienda KOBE LAB.
Checkout pickup: consumer + bill + tarjeta (KW_TARJETA_*).
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "25A_compra_anonimo_delivery_a_pickup_pago_tarjeta_web"
TITULO_TEST = "Usuario anónimo › Delivery → Pickup › tarjeta"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
TIMEOUT_PEDIDO = 90_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000

BUSCAR_DIRECCION = os.getenv(
    "KW_DIRECCION_BUSQUEDA_25A",
    os.getenv(
        "KW_DIRECCION_BUSQUEDA_17A",
        os.getenv("KW_DIRECCION_BUSQUEDA_19A", "Kobe, Francisco Salazar, Quito"),
    ),
).strip()
TIENDA_PICKUP = os.getenv("KW_TIENDA_PICKUP", "KOBE_LAB").strip()
BUSQUEDA_TIENDA_PICKUP = os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, _correo, _obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra_delivery_a_pickup_tarjeta(
        page,
        url,
        tracker,
        buscar_direccion=BUSCAR_DIRECCION,
        nombre_tienda_pickup=TIENDA_PICKUP,
        busqueda_tienda_pickup=BUSQUEDA_TIENDA_PICKUP,
        producto_alt=PRODUCTO_ALT,
        opcion_wasabi="WASABI Y JENGIBRE",
        opcion_salsa="SOYA Y ANGUILA",
        bebida="COCA COLA ORIGINAL 500 ML",
        facturacion_consumidor=True,
        tipo_factura_pago="bill",
    )


def _ejecutar(url: str) -> None:
    ejecutor.ejecutar_flujo(url, "", lambda *_a, **_k: "", _pasos)


def test_compra_anonimo_delivery_a_pickup_pago_tarjeta(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, _, _ = entorno.preguntar_configuracion_compra_invitado()
        _ejecutar(url)


if __name__ == "__main__":
    _url, _, _ = entorno.preguntar_configuracion_compra_invitado()
    _ejecutar(_url)
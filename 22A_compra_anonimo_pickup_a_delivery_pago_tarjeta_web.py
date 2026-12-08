# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
22A_compra_anonimo_pickup_a_delivery_pago_tarjeta_web
Usuario anónimo › Pide y Retira (KOBE_LAB) › cambio a Domicilio vaciando carrito › tarjeta Nuvei.
Origen: CSV 14:00 (pickup → vaciar → Entregar en → buscar dirección como 12A–13A; checkout + Nuvei).

KW_DIRECCION_BUSQUEDA=KOBE AYCE (domicilio); KW_BUSQUEDA_TIENDA_PICKUP=KOBE LAB (tienda pickup).
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "22A_compra_anonimo_pickup_a_delivery_pago_tarjeta_web"
TITULO_TEST = "Usuario anónimo › Pickup → Delivery › tarjeta"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
TIMEOUT_PEDIDO = 90_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000

TIENDA_PICKUP = os.getenv("KW_TIENDA_PICKUP", "KOBE_LAB").strip()
BUSCAR_DIRECCION = os.getenv("KW_DIRECCION_BUSQUEDA", "KOBE AYCE").strip()
BUSQUEDA_TIENDA_PICKUP = os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB").strip()
LINEA_DIRECCION = os.getenv("KW_DIRECCION_REFERENCIA", "KOBE LAB").strip()
NOTA_ENTREGA = os.getenv("KW_NOTA_ENTREGA", LINEA_DIRECCION).strip()
PUNTO_ENTREGA = os.getenv("KW_PUNTO_ENTREGA", "Toledo 1278").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, _correo, _obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra_pickup_a_delivery(
        page,
        url,
        tracker,
        nombre_tienda_pickup=TIENDA_PICKUP,
        buscar_direccion=BUSCAR_DIRECCION,
        busqueda_tienda_pickup=BUSQUEDA_TIENDA_PICKUP,
        punto_entrega=PUNTO_ENTREGA,
        linea_direccion=LINEA_DIRECCION,
        nota_entrega=NOTA_ENTREGA,
        producto_alt=PRODUCTO_ALT,
        opcion_wasabi="WASABI Y JENGIBRE",
        metodo_pago="tarjeta",
    )


def _ejecutar(url: str) -> None:
    ejecutor.ejecutar_flujo(url, "", lambda *_a, **_k: "", _pasos)


def test_compra_anonimo_pickup_a_delivery_pago_tarjeta(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, _, _ = entorno.preguntar_configuracion_compra_invitado()
        _ejecutar(url)


if __name__ == "__main__":
    _url, _, _ = entorno.preguntar_configuracion_compra_invitado()
    _ejecutar(_url)
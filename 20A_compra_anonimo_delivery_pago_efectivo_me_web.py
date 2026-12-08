# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
20A_compra_anonimo_delivery_pago_efectivo_me_web
Usuario anónimo › domicilio › pago en efectivo (valor exacto).
Origen: grabación CSV 28-nov-2026 (kobe-dev-sushicorp.vercel.app).

Constantes del flujo (o variables KW_* en .env):
  KW_DIRECCION_BUSQUEDA, KW_DIRECCION_REFERENCIA, KW_PUNTO_ENTREGA
  KW_INVITADO_* o KW_REG_* + KW_USUARIO_CORREO, KW_DOC_TIPO, KW_DOC_NUMERO
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "20A_compra_anonimo_delivery_pago_efectivo_me_web"
TITULO_TEST = "Usuario anónimo › Delivery › pago en efectivo (valor exacto)"
SLOW_MO_MS = int(os.getenv("KW_SLOWMO_MS", "0"))
TIMEOUT_CORTO = 5_000
TIMEOUT_NAV = 25_000
TIMEOUT_PEDIDO = 60_000
MAX_MODALES_INICIALES = 3
ESPERA_PRIMER_MODAL = 800
ESPERA_SIGUIENTE_MODAL = 400
ESPERA_CIERRE_MODAL = 1_000

BUSCAR_DIRECCION = os.getenv("KW_DIRECCION_BUSQUEDA", "KOBE AYCE").strip()
LINEA_DIRECCION = os.getenv("KW_DIRECCION_REFERENCIA", "KOBE LAB").strip()
NOTA_ENTREGA = os.getenv("KW_NOTA_ENTREGA", LINEA_DIRECCION).strip()
PUNTO_ENTREGA = os.getenv("KW_PUNTO_ENTREGA", "Toledo 1278").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, _correo, _obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra(
        page,
        url,
        tracker,
        buscar_direccion=BUSCAR_DIRECCION,
        punto_entrega=PUNTO_ENTREGA,
        linea_direccion=LINEA_DIRECCION,
        nota_entrega=NOTA_ENTREGA,
        producto_alt=PRODUCTO_ALT,
    )


def _ejecutar(url: str) -> None:
    ejecutor.ejecutar_flujo(url, "", lambda *_a, **_k: "", _pasos)


def test_compra_anonimo_delivery_pago_efectivo_me(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, _, _ = entorno.preguntar_configuracion_compra_invitado()
        _ejecutar(url)


if __name__ == "__main__":
    _url, _, _ = entorno.preguntar_configuracion_compra_invitado()
    _ejecutar(_url)
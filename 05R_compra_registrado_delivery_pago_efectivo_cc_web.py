# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
05R_compra_registrado_delivery_pago_efectivo_cc_web
Usuario registrado › domicilio (dirección guardada) › 30 BOCADOS PROMO › efectivo con cambio.
Origen: grabación CSV 2-dic-2026 8:32 (chip Entregar en → TEST B · TESTB); checkout KOBE LAB.

Siempre login OTP. Listado: KW_DIRECCION_LISTA_REGISTRADO (TEST B), checkout KW_PUNTO_ENTREGA_CHECKOUT, monto KW_MONTO_EFECTIVO (25).

Ejecución:  python 05R_compra_registrado_delivery_pago_efectivo_cc_web.py
Pytest:     python -m pytest 05R_compra_registrado_delivery_pago_efectivo_cc_web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_REG_*, KW_DOC_*, KW_PUNTO_ENTREGA, KW_DIRECCION_REFERENCIA,
  KW_MONTO_EFECTIVO, OTP según KW_MODO_OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "05R_compra_registrado_delivery_pago_efectivo_cc_web"
TITULO_TEST = "Registrado › Delivery › efectivo con cambio"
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
MONTO_EFECTIVO = os.getenv("KW_MONTO_EFECTIVO", "25").strip()

import r_flujos.ctx as ctx

ctx.vincular(globals())

from r_flujos import compra_delivery_efectivo, ejecutor, entorno
from r_flujos.ctx import ProveedorOTP
from r_flujos.reporte import RastreadorPasos


def _pasos(page, url, correo, obtener_otp, tracker: RastreadorPasos) -> None:
    compra_delivery_efectivo.ejecutar_compra_registrado_delivery_efectivo(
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
        pago_efectivo_modo="cambio",
        monto_efectivo_cambio=MONTO_EFECTIVO,
        facturacion_consumidor=False,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP) -> None:
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_compra_registrado_delivery_pago_efectivo_cc(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp = entorno.preguntar_configuracion_compra_registrado()
        _ejecutar(url, correo, obtener_otp)


if __name__ == "__main__":
    _url, _correo, _obtener_otp = entorno.preguntar_configuracion_compra_registrado()
    _ejecutar(_url, _correo, _obtener_otp)
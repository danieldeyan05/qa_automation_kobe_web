# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
08R_compra_registrado_delivery_pago_tarjeta_cupon_descuento_porcentual_web
Usuario registrado › domicilio › cupón descuento › factura (bill) predeterminada › tarjeta Nuvei.
Origen: grabación CSV 28-nov-2026 17:52 (kobe-dev-sushicorp.vercel.app).

Login OTP › dirección KOBE LAB › 30 BOCADOS › cupón DESC$5 › checkout bill + predeterminado › tarjeta.

Ejecución:  python 08R_compra_registrado_delivery_pago_tarjeta_cupon_descuento_porcentual_web.py
Pytest:     python -m pytest 08R_..._web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_REG_*, KW_TARJETA_*, KW_CUPON_DESCUENTO (default DESC$5),
  KW_PUNTO_ENTREGA_VALUE, OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "08R_compra_registrado_delivery_pago_tarjeta_cupon_descuento_porcentual_web"
TITULO_TEST = "Registrado › Delivery › cupón descuento › bill › tarjeta"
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
FRAGMENTO_DIRECCION_LISTA = os.getenv("KW_DIRECCION_LISTA_REGISTRADO", "KOBE LAB").strip()
LINEA_DIRECCION = os.getenv("KW_DIRECCION_REFERENCIA", "KOBE LAB").strip()
NOTA_ENTREGA = os.getenv("KW_NOTA_ENTREGA", LINEA_DIRECCION).strip()
PUNTO_ENTREGA = os.getenv("KW_PUNTO_ENTREGA_CHECKOUT", "KOBE LAB").strip()
PRODUCTO_ALT = os.getenv("KW_PRODUCTO", "30 BOCADOS PROMO").strip()
CODIGO_CUPON = os.getenv("KW_CUPON_DESCUENTO", "DESC$5").strip()
FRAGMENTO_PERFIL_FACTURA = (
    os.getenv("KW_FRAGMENTO_FACTURA_PERFIL", "").strip()
    or f"{os.getenv('KW_REG_NOMBRE', 'Daniel').strip()} {os.getenv('KW_REG_APELLIDO', 'Deyan').strip()}".strip()
)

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
        codigo_cupon=CODIGO_CUPON,
        checkout_bill_tarjeta=True,
        fragmento_perfil_factura=FRAGMENTO_PERFIL_FACTURA,
        facturacion_consumidor=False,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP) -> None:
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_compra_registrado_delivery_cupon_descuento_tarjeta(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp = entorno.preguntar_configuracion_compra_registrado(tarjeta=True)
        print(f"▶ Cupón: {CODIGO_CUPON}")
        _ejecutar(url, correo, obtener_otp)


if __name__ == "__main__":
    _url, _correo, _obtener_otp = entorno.preguntar_configuracion_compra_registrado(tarjeta=True)
    print(f"▶ Cupón: {CODIGO_CUPON}")
    _ejecutar(_url, _correo, _obtener_otp)
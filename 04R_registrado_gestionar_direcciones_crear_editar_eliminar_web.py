# ============================================================================
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRUEBA = URL_DESARROLLO

"""
04R_registrado_gestionar_direcciones_crear_editar_eliminar_web
Usuario registrado › perfil › dirección de entrega: crear, editar y eliminar.
Origen: grabación CSV 29-nov-2026 12:57 (kobe-dev-sushicorp.vercel.app).

Siempre hace login OTP con KW_USUARIO_CORREO (contexto limpio).
Tras el login guarda .auth/registrado.json.

Ejecución:  python 04R_registrado_gestionar_direcciones_crear_editar_eliminar_web.py
Pytest:     python -m pytest 04R_registrado_gestionar_direcciones_crear_editar_eliminar_web.py -s

Variables (.env): KW_USUARIO_CORREO, KW_DIRECCION_BUSQUEDA_04R
  (Kobe, Francisco Salazar, Quito; no usa KW_DIRECCION_BUSQUEDA de las compras),
  KW_DIRECCION_TEXTO_CREAR (KOBE TEST), KW_DIRECCION_TEXTO_EDITAR (KOBE TEST QA),
  KW_DIRECCION_LINEA2_EDITAR / REFERENCIA_EDITAR (por defecto el texto editado),
  KW_DIRECCION_ETIQUETA (Other / Otros, alias #alias), KW_DIRECCION_PROTEGIDA_FRAGMENTO (KOBE LAB), OTP.
"""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

NOMBRE_TEST = "04R_registrado_gestionar_direcciones_crear_editar_eliminar_web"
TITULO_TEST = "Registrado › direcciones › crear / editar / eliminar"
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

from r_flujos import ejecutor, entorno, gestion_direcciones_perfil
from r_flujos.ctx import ProveedorOTP

_DATOS: dict[str, str] = {}


def _pasos(page, url, correo, obtener_otp, tracker):
    gestion_direcciones_perfil.ejecutar_gestion_direcciones(
        page, url, correo, obtener_otp, _DATOS, tracker,
    )


def _ejecutar(url: str, correo: str, obtener_otp: ProveedorOTP, datos: dict[str, str]) -> None:
    global _DATOS
    _DATOS = datos
    ejecutor.ejecutar_flujo(url, correo, obtener_otp, _pasos, usar_sesion_guardada=False)


def test_gestionar_direcciones(pytestconfig):
    with ejecutor.consola_libre(pytestconfig):
        url, correo, obtener_otp, datos = entorno.preguntar_configuracion_direcciones()
        _ejecutar(url, correo, obtener_otp, datos)


if __name__ == "__main__":
    _url, _correo, _obtener_otp, _datos = entorno.preguntar_configuracion_direcciones()
    _ejecutar(_url, _correo, _obtener_otp, _datos)
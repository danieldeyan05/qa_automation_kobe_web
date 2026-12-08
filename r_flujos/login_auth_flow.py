"""Login OTP usuario registrado, perfil y cierre de sesión (02R; CSV 28-nov-2026 15:33)."""
import re
import time

from playwright.sync_api import Page, expect

import config
from r_flujos import ctx
from r_flujos.ctx import ProveedorOTP
from r_flujos import pw_ui
from r_flujos.login_no_registrado import _casillas_otp, _digitos_otp
from r_flujos.reporte import RastreadorPasos

click_y_verificar = pw_ui.click_y_verificar
click_y_verificar_ocultar = pw_ui.click_y_verificar_ocultar
llenar_campo = pw_ui.llenar_campo
cerrar_modales_iniciales = pw_ui.cerrar_modales_iniciales
aceptar_cookies = pw_ui.aceptar_cookies

_T = lambda: ctx.TIMEOUT_CORTO
_AP = lambda: min(ctx.TIMEOUT_NAV, 12_000)


def _guardar_sesion_registrada(page: Page) -> None:
    ruta = config.RUTA_ESTADO_SESION
    ruta.parent.mkdir(parents=True, exist_ok=True)
    page.context.storage_state(path=str(ruta))
    print(f"   Sesión guardada en {ruta}")


def _sesion_iniciada(page: Page) -> bool:
    """«Perfil» en cabecera no implica sesión; sin sesión sigue visible «Ingresar»."""
    ingresar = page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True)
    if ingresar.count() and ingresar.first.is_visible():
        return False
    cerrar = page.get_by_role("button", name="Cerrar sesión", exact=True).filter(visible=True)
    if cerrar.count() and cerrar.first.is_visible():
        return True
    return True


def _confirmar_cerrar_sesion(page: Page) -> None:
    dialogo = page.get_by_role("dialog").filter(has=page.get_by_role("button", name="Cancelar", exact=True))
    confirmar = dialogo.get_by_role("button", name=re.compile(r"^Cerrar sesión", re.I)).last
    click_y_verificar_ocultar(confirmar, dialogo, _T(), que="confirmar cierre de sesión")


def asegurar_sesion_registrada(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    tracker: RastreadorPasos,
    *,
    guardar_sesion: bool = False,
    ya_en_sitio: bool = False,
    forzar_login: bool = False,
) -> None:
    """Abre el sitio y deja al usuario con sesión (OTP si hace falta). Reutilizable en 02R/03R."""
    if not forzar_login and _sesion_iniciada(page):
        if guardar_sesion:
            _guardar_sesion_registrada(page)
        return

    if not ya_en_sitio:
        with tracker.paso("SUB_1", f"ABRIR SITIO ({url})"):
            page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("SUB_2", "CERRAR POP-UPS INICIALES (si aparecen)"):
        cerrados = cerrar_modales_iniciales(
            page,
            timeout=_T(),
            espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800),
            espera_siguiente=min(ctx.ESPERA_SIGUIENTE_MODAL, 400),
        )
        if cerrados:
            print(f"   Pop-ups cerrados: {cerrados}")

    with tracker.paso("SUB_3", "ACEPTAR COOKIES (si aparece el banner)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Banner de cookies no apareció")

    enlace_ingresar = page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True).first
    boton_correo = page.get_by_role("button", name="Acceder con correo electrónico", exact=True)
    with tracker.paso("SUB_4", "ABRIR INICIO DE SESIÓN ('Ingresar')"):
        click_y_verificar(enlace_ingresar, boton_correo, _T())

    campo_correo = page.get_by_role("textbox", name="Correo electrónico")
    with tracker.paso("SUB_5", "ELEGIR 'ACCEDER CON CORREO ELECTRÓNICO'"):
        click_y_verificar(boton_correo, campo_correo, _T())

    casilla_otp = _casillas_otp(page).first
    with tracker.paso("SUB_6", f"ESCRIBIR CORREO Y ENVIAR OTP ({correo})"):
        llenar_campo(campo_correo, correo, timeout=_T())
        desde = time.time()
        boton_iniciar = page.get_by_role("button", name="Iniciar sesión", exact=True)
        pw_ui.enviar_otp(page, boton_iniciar, casilla_otp, _AP())

    with tracker.paso("SUB_7", "OBTENER CÓDIGO OTP"):
        longitud = _casillas_otp(page).count() or 6
        codigo = obtener_otp(correo, desde, longitud)

    with tracker.paso("SUB_8", f"DIGITAR OTP ({longitud} CASILLAS) Y VALIDAR SESIÓN"):
        _digitos_otp(page, codigo, longitud, _T())
        expect(page.get_by_role("textbox", name="Número telefónico")).to_be_hidden(timeout=3_000)
        expect(enlace_ingresar).to_be_hidden(timeout=ctx.ESPERA_FORMULARIO_REGISTRO)

    if guardar_sesion:
        _guardar_sesion_registrada(page)


def ejecutar_login_auth_flow(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    datos_perfil: dict[str, str],
    tracker: RastreadorPasos,
) -> None:
    """Ingresar › correo › OTP › perfil › guardar .auth › cerrar sesión (grabación 15:33)."""
    asegurar_sesion_registrada(page, url, correo, obtener_otp, tracker, guardar_sesion=True)

    enlace_perfil = page.get_by_role("link", name="Perfil", exact=True).filter(visible=True)
    enlace_ingresar = page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True).first

    saludo = f"Hola, {datos_perfil['nombre']} {datos_perfil['apellido']}"
    with tracker.paso("PASO_9", "ABRIR PERFIL"):
        click_y_verificar(
            enlace_perfil.first,
            page.get_by_text(saludo, exact=False),
            _AP(),
        )

    with tracker.paso("PASO_10", f"VALIDAR PERFIL ({saludo} / {correo})"):
        expect(page.get_by_text(saludo, exact=False).first).to_be_visible(timeout=_T())
        correo_perfil = page.get_by_text(correo, exact=False).filter(visible=True).first
        expect(correo_perfil).to_be_visible(timeout=_T())
        correo_perfil.click(timeout=_T())

    boton_cerrar = page.get_by_role("button", name="Cerrar sesión", exact=True).filter(visible=True).first
    with tracker.paso("PASO_11", "CERRAR SESIÓN (confirmar modal)"):
        click_y_verificar(
            boton_cerrar,
            page.get_by_role("button", name="Cancelar", exact=True),
            _T(),
        )
        _confirmar_cerrar_sesion(page)

    with tracker.paso("PASO_12", "VALIDAR CIERRE DE SESIÓN"):
        expect(enlace_ingresar).to_be_visible(timeout=_AP())
        print("   Sesión cerrada correctamente")
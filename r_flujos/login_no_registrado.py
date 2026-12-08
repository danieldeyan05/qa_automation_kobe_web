"""Registro de cuenta nueva: correo alias + OTP + formulario (01R)."""
import re
import time

from playwright.sync_api import Locator, Page, expect

from r_flujos import ctx
from r_flujos.ctx import ProveedorOTP
from r_flujos import pw_ui
from r_flujos.reporte import RastreadorPasos

click_y_verificar = pw_ui.click_y_verificar
resaltar = pw_ui.resaltar
llenar_campo = pw_ui.llenar_campo
marcar_checkbox = pw_ui.marcar_checkbox
cerrar_modales_iniciales = pw_ui.cerrar_modales_iniciales
aceptar_cookies = pw_ui.aceptar_cookies

_T = lambda: ctx.TIMEOUT_CORTO
_AP = lambda: min(ctx.TIMEOUT_NAV, 12_000)  # aparición de OTP / cierre de formulario


def _casillas_otp(page: Page) -> Locator:
    # Localizador perezoso: se evalúa al usarse. Antes se decidía con count() al crearlo (pantalla OTP aún
    # inexistente) y quedaba fijo en get_by_placeholder("-"), que nunca aparece (fallo PASO_6 del 28-nov).
    return page.get_by_role("textbox", name=re.compile(r"Dígito \d+ de", re.I)).or_(page.get_by_placeholder("-"))


def _digitos_otp(page: Page, codigo: str, longitud: int, timeout: int) -> None:
    casillas = _casillas_otp(page)
    expect(casillas.first).to_be_visible(timeout=timeout)
    if casillas.count() != longitud:
        longitud = casillas.count()
    if len(codigo) != longitud:
        raise AssertionError(f"El OTP '{codigo}' tiene {len(codigo)} dígitos y hay {longitud} casillas")
    for indice, digito in enumerate(codigo):
        casilla = casillas.nth(indice)
        resaltar(casilla)
        casilla.press_sequentially(digito)
        if indice < longitud - 1:
            expect(casilla).to_have_value(digito, timeout=timeout)


def ejecutar_registro(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    datos: dict[str, str],
    tracker: RastreadorPasos,
) -> None:
    """Flujo Kobe: Ingresar › correo › OTP › nombres, apellidos, teléfono, fecha y términos › Crear cuenta (codegen nov-2026)."""
    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("PASO_2", "CERRAR POP-UPS INICIALES (si aparecen)"):
        cerrados = cerrar_modales_iniciales(
            page,
            timeout=_T(),
            espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800),
            espera_siguiente=min(ctx.ESPERA_SIGUIENTE_MODAL, 400),
        )
        if cerrados:
            print(f"   Pop-ups cerrados: {cerrados}")

    with tracker.paso("PASO_3", "ACEPTAR COOKIES (si aparece el banner)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Banner de cookies no apareció")

    enlace_ingresar = page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True).first
    boton_correo = page.get_by_role("button", name="Acceder con correo electrónico", exact=True)
    with tracker.paso("PASO_4", "ABRIR INICIO DE SESIÓN ('Ingresar')"):
        click_y_verificar(enlace_ingresar, boton_correo, _T())

    campo_correo = page.get_by_role("textbox", name="Correo electrónico")
    with tracker.paso("PASO_5", "ELEGIR 'ACCEDER CON CORREO ELECTRÓNICO'"):
        click_y_verificar(boton_correo, campo_correo, _T())

    casilla_otp = _casillas_otp(page).first
    with tracker.paso("PASO_6", f"ESCRIBIR ALIAS ÚNICO Y ENVIAR OTP ({correo})"):
        llenar_campo(campo_correo, correo, timeout=_T())
        desde = time.time()
        boton_iniciar = page.get_by_role("button", name="Iniciar sesión", exact=True)
        pw_ui.enviar_otp(page, boton_iniciar, casilla_otp, _AP())

    with tracker.paso("PASO_7", "OBTENER CÓDIGO OTP"):
        longitud = _casillas_otp(page).count() or 6
        codigo = obtener_otp(correo, desde, longitud)

    campo_telefono = page.get_by_role("textbox", name="Número telefónico")
    campo_fecha = page.get_by_role("textbox", name="Fecha de nacimiento")
    with tracker.paso("PASO_8", f"DIGITAR OTP ({longitud} CASILLAS) Y ABRIR REGISTRO"):
        _digitos_otp(page, codigo, longitud, _T())
        expect(campo_telefono).to_be_visible(timeout=ctx.ESPERA_FORMULARIO_REGISTRO)

    with tracker.paso("PASO_9", "COMPLETAR NOMBRES, APELLIDOS, TELÉFONO Y FECHA DE NACIMIENTO"):
        llenar_campo(page.get_by_role("textbox", name="Nombres", exact=True), datos["nombre"], timeout=_T())
        llenar_campo(page.get_by_role("textbox", name="Apellidos", exact=True), datos["apellido"], timeout=_T())
        llenar_campo(campo_telefono, datos["telefono"], comparar_digitos=True, timeout=_T())
        llenar_campo(campo_fecha, datos["fecha_nacimiento"], timeout=_T())

    with tracker.paso("PASO_10", "ACEPTAR TÉRMINOS DE USO"):
        terminos = page.get_by_role("checkbox", name=re.compile(r"He leído y acepto", re.I))
        marcar_checkbox(terminos.first, timeout=_T())

    with tracker.paso("PASO_11", "CREAR CUENTA"):
        boton_crear = page.get_by_role("button", name="Crear cuenta", exact=True)
        resaltar(boton_crear, timeout=_T())
        expect(boton_crear).to_be_enabled(timeout=_T())
        boton_crear.click(timeout=_T())
        expect(campo_telefono).to_be_hidden(timeout=_AP())
        print(f"   Cuenta creada con {correo}")

    with tracker.paso("PASO_12", "VALIDAR SESIÓN (mejor esfuerzo)"):
        cerrar = page.get_by_text("Cerrar sesión", exact=True).filter(visible=True)
        ingresar = page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True)
        try:
            expect(cerrar.first).to_be_visible(timeout=2_500)
        except AssertionError:
            expect(ingresar).to_be_hidden(timeout=2_500)
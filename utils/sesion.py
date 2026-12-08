"""Login del usuario registrado con OTP por correo.
Fuente: grabación grabaciones/<grabacion-codegen>.csv (pasos 1-12).
Los pasos 2 (Recargar) y 13-17 (Navigate back + reintentos de OTP) no se automatizan."""
from datetime import datetime, timezone

from playwright.sync_api import Locator, expect

import config
from utils.otp import obtener_otp
from utils.pw_helpers import Flujo, click_visible


def _escribir_otp(cajas: Locator, codigo: str, timeout: int) -> None:
    expect(cajas).to_have_count(len(codigo), timeout=timeout)
    for indice, digito in enumerate(codigo):
        caja = cajas.nth(indice)
        caja.press_sequentially(digito, timeout=timeout)
        if indice < len(codigo) - 1:
            # Se lee lo que quedó en pantalla. El último no: puede enviar y cerrar el modal
            expect(caja).to_have_value(digito, timeout=config.TIMEOUT_EXPECT_MS)


def iniciar_sesion(flujo: Flujo, correo: str, timeout: int = config.TIMEOUT_ACCION_MS) -> None:
    page = flujo.page
    flujo.url = config.url_base()

    with flujo.paso("Abrir el sitio", "abrir_sitio"):
        page.goto(flujo.url)

    with flujo.paso("Abrir Perfil (ícono del header)", "abrir_perfil"):
        # Link de solo ícono: su nombre accesible sale de title="Perfil"
        click_visible(page.get_by_role("link", name="Perfil", exact=True), timeout)

    with flujo.paso("Clic en 'Ingresa o crea tu cuenta'", "click_ingresa_o_crea_tu_cuenta"):
        # Clases "hidden md:flex": solo visible con viewport >= 768 px (config.VIEWPORT es 1440)
        click_visible(page.get_by_role("button", name="Ingresa o crea tu cuenta"), timeout)

    modal = page.get_by_role("dialog")  # el login es un <dialog> nativo
    with flujo.paso("Elegir 'Continuar con correo electrónico'", "continuar_con_correo"):
        click_visible(modal.get_by_role("button", name="Continuar con correo electrónico"), timeout)

    with flujo.paso("Ingresar el correo", "ingresar_correo"):
        campo_correo = modal.get_by_role("textbox", name="Correo electrónico")  # id=email confirmado
        campo_correo.fill(correo, timeout=timeout)
        expect(campo_correo).to_have_value(correo, timeout=config.TIMEOUT_EXPECT_MS)

    with flujo.paso("Solicitar el OTP ('Continuar')", "solicitar_otp"):
        marca_envio = datetime.now(timezone.utc)  # antes del click: descarta OTP viejos del buzón
        # exact=True para no chocar con "Continuar con correo electrónico"
        click_visible(modal.get_by_role("button", name="Continuar", exact=True), timeout)
        cajas = modal.get_by_placeholder("-")
        expect(cajas.first).to_be_visible(timeout=timeout)

    with flujo.paso("Escribir el OTP (5 cajas)", "escribir_otp"):
        _escribir_otp(cajas, obtener_otp(correo, marca_envio), timeout)

    with flujo.paso("Verificar sesión iniciada", "verificar_sesion_iniciada"):
        # NO VALIDADO: la grabación no muestra el estado tras el 5.º dígito. Mejor esfuerzo:
        # el modal se cierra. Con OTP inválido no se cierra y falla aquí.
        expect(modal).to_be_hidden(timeout=timeout)


def guardar_sesion(flujo: Flujo) -> None:
    config.RUTA_ESTADO_SESION.parent.mkdir(parents=True, exist_ok=True)
    flujo.context.storage_state(path=str(config.RUTA_ESTADO_SESION))

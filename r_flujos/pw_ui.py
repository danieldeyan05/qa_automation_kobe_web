"""Helpers Playwright: clicks con verificación y reintento."""
import os
import re
import time
from collections.abc import Callable
from typing import TypeVar

from playwright.sync_api import Error as PWError, Locator, Page, TimeoutError as PWTimeout, expect

from r_flujos import ctx

T = TypeVar("T")

_ERRORES_REINTENTO = (AssertionError, PWTimeout, TimeoutError, PWError)


def reintentos_accion() -> int:
    """Intentos por acción (KW_REINTENTOS_ACCION, mínimo 1). Por defecto 4: tres reintentos si falla."""
    try:
        return max(1, int(os.getenv("KW_REINTENTOS_ACCION", "4")))
    except ValueError:
        return 4


def reintentar(accion: Callable[[], T], *, intentos: int | None = None, espera_s: float = 2.0, que: str = "acción") -> T:
    """Ejecuta `accion` y, si falla con timeout/assert, espera y vuelve a intentar."""
    total = reintentos_accion() if intentos is None else max(1, intentos)
    ultimo: BaseException | None = None
    for n in range(1, total + 1):
        try:
            return accion()
        except _ERRORES_REINTENTO as error:
            ultimo = error
            if n >= total:
                break
            print(f"   ↻ {que} falló ({type(error).__name__}: {error}): reintento {n}/{total - 1} en {espera_s:.0f}s")
            time.sleep(espera_s)
    assert ultimo is not None
    raise ultimo


# ============================================================================
def resaltar(objetivo: Locator, timeout: int = ctx.TIMEOUT_CORTO) -> None:
    """Espera a que el elemento sea visible y lo marca en rojo (evidencia visual, sin pausas)."""
    expect(objetivo).to_be_visible(timeout=timeout)
    objetivo.evaluate("el => { el.style.outline = '3px solid #FF3B30'; el.style.outlineOffset = '2px'; }")


ESPERA_ENTRE_REINTENTOS_S = 1.0


def _clic_con_verificacion(objetivo: Locator, se_cumplio: Callable[[int], None], timeout: int,
                           reintentar: bool, que: str) -> None:
    """Núcleo de los clics verificados: click → comprueba el efecto → si la pantalla NO avanzó y el objetivo
    sigue ahí, vuelve a pulsar. Hasta `reintentos_accion()` intentos (por defecto 1 + 3 reintentos).
    No reintenta si el objetivo ya no está (la pantalla cambió a otra cosa: el error original es más útil)."""
    total = reintentos_accion() if reintentar else 1
    ultimo: BaseException | None = None
    for n in range(1, total + 1):
        try:
            if n == 1:
                resaltar(objetivo, timeout)
            objetivo.click(timeout=timeout)
        except _ERRORES_REINTENTO as error:  # el clic mismo no respondió (tapado, desprendido, timeout)
            ultimo = error
        else:
            try:
                se_cumplio(timeout)
                if n > 1:
                    print(f"   ✓ {que}: avanzó en el intento {n}/{total}")
                return
            except AssertionError as error:  # el clic se hizo pero la pantalla no avanzó
                ultimo = error
        if n >= total:
            break
        try:
            if not objetivo.is_visible():
                break
        except PWError:
            break
        print(f"   ↻ {que}: la pantalla no avanzó ({type(ultimo).__name__}); reintento {n}/{total - 1}")
        time.sleep(ESPERA_ENTRE_REINTENTOS_S)
    assert ultimo is not None
    raise ultimo


def click_y_verificar(objetivo: Locator, cambio: Locator, timeout: int = ctx.TIMEOUT_CORTO,
                      reintentar: bool = True, que: str = "clic") -> None:
    """Click y verifica que `cambio` quede visible. Si la pantalla NO cambió, reintenta (hasta 3 veces).
    `reintentar=False` para acciones que no deben repetirse (pagar, enviar OTP)."""
    _clic_con_verificacion(objetivo, lambda t: expect(cambio).to_be_visible(timeout=t), timeout, reintentar, que)


def click_hasta_ocultar(objetivo: Locator, timeout: int = ctx.TIMEOUT_CORTO, que: str = "cerrar") -> None:
    """Click y verifica que el propio elemento desaparezca (modales, banner de cookies). Hasta 3 reintentos."""
    _clic_con_verificacion(objetivo, lambda t: expect(objetivo).to_be_hidden(timeout=t), timeout, True, que)


def click_y_verificar_ocultar(objetivo: Locator, ocultar: Locator, timeout: int = ctx.TIMEOUT_CORTO,
                              reintentar: bool = True, que: str = "clic") -> None:
    """Click y verifica que `ocultar` (p. ej. un diálogo) desaparezca. Si sigue visible, reintenta (hasta 3 veces)."""
    _clic_con_verificacion(objetivo, lambda t: expect(ocultar).to_be_hidden(timeout=t), timeout, reintentar, que)


def enviar_otp(page: Page, boton: Locator, casilla_otp: Locator, timeout: int = ctx.TIMEOUT_CORTO) -> None:
    """Pulsa «Iniciar sesión» (envía el OTP) y espera la pantalla de códigos. Si el clic no responde, reintenta
    (hasta 3 veces), PERO ante un HTTP 429 de /api/auth/otp/request falla de inmediato: es un límite del servidor
    (demasiados códigos al mismo correo) y cada reintento lo prolonga. La UI no muestra ningún aviso en ese caso."""
    estados: list[tuple[int, str]] = []

    def _al_responder(r) -> None:
        if "/api/auth/otp/request" in r.url:
            estados.append((r.status, r.headers.get("retry-after", "")))

    page.on("response", _al_responder)
    try:
        total = reintentos_accion()
        for n in range(1, total + 1):
            estados.clear()
            resaltar(boton, timeout)
            boton.click(timeout=timeout)
            try:
                expect(casilla_otp).to_be_visible(timeout=timeout)
                if n > 1:
                    print(f"   ✓ enviar OTP: avanzó en el intento {n}/{total}")
                return
            except AssertionError:
                limitado = next((e for e in estados if e[0] == 429), None)
                if limitado:
                    espera = f"{int(limitado[1]) // 60 + 1} min" if limitado[1].isdigit() else "unos minutos"
                    raise AssertionError(
                        f"El servidor limitó el envío de OTP (HTTP 429 en /api/auth/otp/request): se pidieron "
                        f"demasiados códigos a este correo. Reintentar no sirve; espera ~{espera} o usa otro correo."
                    ) from None
                if n >= total:
                    raise
                print(f"   ↻ enviar OTP: la pantalla no avanzó; reintento {n}/{total - 1}")
                time.sleep(ESPERA_ENTRE_REINTENTOS_S)
    finally:
        page.remove_listener("response", _al_responder)


def llenar_campo(campo: Locator, valor: str, timeout: int = ctx.TIMEOUT_CORTO, comparar_digitos: bool = False) -> None:
    """Escribe y LEE lo que quedó en pantalla. `comparar_digitos`: para campos con máscara/formato
    (teléfono), se compara solo por dígitos, sin importar espacios o guiones que agregue el sitio."""
    resaltar(campo, timeout)
    campo.fill(valor, timeout=timeout)
    if comparar_digitos:
        digitos = re.sub(r"\D", "", valor)
        patron = re.compile(r"^\D*" + r"\D*".join(digitos) + r"\D*$")
        expect(campo).to_have_value(patron, timeout=timeout)
    else:
        expect(campo).to_have_value(valor, timeout=timeout)


def marcar_checkbox(casilla: Locator, timeout: int = ctx.TIMEOUT_CORTO) -> None:
    """Deja la casilla MARCADA y lo verifica (no hace toggle: si ya estaba marcada no la toca).
    El sitio usa label estilizado: Playwright.check a veces no cambia el estado; se pulsa el label."""
    if casilla.is_checked():
        return
    label = casilla.locator("xpath=ancestor::label[1]")
    try:
        casilla.check(timeout=timeout)
    except Exception:
        if label.count():
            resaltar(label, timeout)
            label.click(timeout=timeout)
        else:
            casilla.click(force=True, timeout=timeout)
    try:
        expect(casilla).to_be_checked(timeout=timeout)
        return
    except AssertionError:
        if casilla.is_checked():
            return
    if label.count():
        label.click(force=True, timeout=timeout)
    elif casilla.is_visible():
        casilla.click(force=True, timeout=timeout)
    expect(casilla).to_be_checked(timeout=timeout)


def desmarcar_checkbox(casilla: Locator, timeout: int = ctx.TIMEOUT_CORTO) -> None:
    """Deja la casilla DESMARCADA y lo verifica (si ya lo estaba no la toca). Mismo criterio que marcar_checkbox."""
    if not casilla.is_checked():
        return
    resaltar(casilla, timeout)
    try:
        casilla.uncheck(timeout=timeout)
    except PWTimeout:
        casilla.uncheck(force=True, timeout=timeout)
    expect(casilla).not_to_be_checked(timeout=timeout)


def _indice_boton_superior(botones: Locator) -> int:
    """Índice del botón que está realmente ENCIMA (recibe los clicks). Con modales apilados, el primero del DOM
    puede quedar tapado por otro. Si ninguno está encima (p. ej. fuera de pantalla), usa el primero."""
    indice = botones.evaluate_all("""els => els.findIndex(e => {
        const r = e.getBoundingClientRect();
        const encima = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        return encima === e || e.contains(encima);
    })""")
    return max(indice, 0)


def cerrar_modales_iniciales(page: Page, timeout: int = ctx.TIMEOUT_CORTO,
                             espera_primer_modal: int = ctx.ESPERA_PRIMER_MODAL,
                             espera_siguiente: int = ctx.ESPERA_SIGUIENTE_MODAL) -> int:
    """Cierra los modales "×" (aria-label="Cerrar") que salen al cargar, uno tras otro: el siguiente puede
    aparecer al cerrar el anterior. El dev muestra 3; se acota a MAX. Cada cierre se verifica en pantalla.
    Antes espera (hasta `espera_primer_modal`) al modal promocional: llega con retraso y, si se cierra otra X
    antes, el modal aparece encima e intercepta el click (fallo del 16-nov 21:29)."""
    botones = page.get_by_role("button", name="Cerrar", exact=True)
    # Confirmado por el error: <div id="ec-pop" role="dialog" aria-modal="true" aria-label="<campaña>">.
    # Se ubica por rol, no por aria-label, porque el texto cambia con cada campaña.
    # 25-nov: el pop-up NO es role=dialog, así que esperar un dialog costaba el tope completo (10 s) en balde:
    # se espera directamente la primera X, con el tope corto `espera_primer_modal`.
    t0 = time.time()
    cerrados = 0
    for _ in range(ctx.MAX_MODALES_INICIALES):
        # Hasta `timeout` para la primera X; las siguientes solo `espera_siguiente` (ya están abiertas)
        espera = espera_primer_modal if cerrados == 0 else espera_siguiente
        try:
            expect(botones.first).to_be_visible(timeout=espera)
        except AssertionError:
            print(f"   [modales] no hay más X ({time.time() - t0:.1f}s)")
            return cerrados  # no hay más modales
        inicio_cierre = time.time()
        objetivo = botones.nth(_indice_boton_superior(botones))  # el de encima, no el primero del DOM
        boton = objetivo.element_handle(timeout=timeout)  # el elemento concreto: .nth() podría pasar al siguiente
        boton.evaluate("el => { el.style.outline = '3px solid #FF3B30'; el.style.outlineOffset = '2px'; }")
        boton.click(timeout=timeout)
        reclick = False
        try:
            boton.wait_for_element_state("hidden", timeout=ctx.ESPERA_CIERRE_MODAL)
        except PWTimeout:
            reclick = True
            boton.click(timeout=timeout)  # la pantalla no cambió: un único click real adicional
            boton.wait_for_element_state("hidden", timeout=timeout)
        cerrados += 1
        print(f"   [modales] X {cerrados} cerrada en {time.time() - inicio_cierre:.1f}s"
              f"{' (necesitó 2.º click)' if reclick else ''}")
    if botones.count():
        raise AssertionError(f"Quedan modales abiertos después de cerrar {cerrados}")
    return cerrados


def leer_monto(texto: str) -> int:
    """'$54,000' / 'Pagar ahora$54,000' -> 54000 (formato COP: coma de miles, sin decimales)."""
    encontrado = re.search(r"\$\s*([\d.,]+)", texto)
    if not encontrado:
        raise AssertionError(f"No hay un monto en {texto!r}")
    return int(re.sub(r"\D", "", encontrado.group(1)))


def cerrar_dialogos_abiertos(page: Page, timeout: int = ctx.TIMEOUT_CORTO) -> bool:
    """Cierra un <dialog open> que tape menú/header (Cerrar, Escape o dialog.close)."""
    dialogo = page.locator("dialog[open]").first
    if not dialogo.count():
        return False
    # Escape primero: cierra el <dialog> nativo sin buscar botones (el clic a "Cerrar" fallaba y costaba ~5 s)
    page.keyboard.press("Escape")
    try:
        expect(dialogo).to_be_hidden(timeout=1_000)
        print("   Se cerró el diálogo que tapaba la página (Escape)")
        return True
    except AssertionError:
        pass
    cerrar = page.get_by_role("button", name="Cerrar", exact=True).filter(visible=True).first
    try:
        if cerrar.count():
            cerrar.click(force=True, timeout=min(timeout, 1_000))
            expect(dialogo).to_be_hidden(timeout=800)
            print("   Se cerró el diálogo que tapaba la página")
            return True
    except Exception:
        pass
    page.evaluate(
        "() => document.querySelectorAll('dialog[open]').forEach(d => { try { d.close(); } catch (e) { d.removeAttribute('open'); } })"
    )
    try:
        expect(dialogo).to_be_hidden(timeout=2_000)
        print("   Se cerró el diálogo (JS)")
        return True
    except AssertionError:
        print("   Quedó un diálogo abierto; el menú se abrirá por URL si hace falta")
        return False


def aceptar_cookies(page: Page, timeout: int = ctx.TIMEOUT_CORTO) -> bool:
    # Texto confirmado; rol NO validado (la grabación solo muestra un <span>): botón por rol o, si no, texto exacto
    boton = page.get_by_role("button", name="Aceptar todas", exact=True).or_(
        page.get_by_text("Aceptar todas", exact=True)).first
    try:
        expect(boton).to_be_visible(timeout=timeout)
    except AssertionError:
        return False  # contexto con consentimiento previo: no aparece el banner
    click_hasta_ocultar(boton, timeout)
    return True

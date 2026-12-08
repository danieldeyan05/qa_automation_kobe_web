"""Flujos 20A–25A anónimo y 05R registrado delivery / pickup (CSV 28-nov-2026)."""
import os
import re
import time

from playwright.sync_api import Error as PWError, Frame, Locator, Page, expect

from r_flujos import ctx, entorno, pw_ui
from r_flujos.ctx import ProveedorOTP
from r_flujos.login_auth_flow import asegurar_sesion_registrada
from r_flujos.reporte import RastreadorPasos

click_y_verificar = pw_ui.click_y_verificar
click_y_verificar_ocultar = pw_ui.click_y_verificar_ocultar
llenar_campo = pw_ui.llenar_campo
cerrar_modales_iniciales = pw_ui.cerrar_modales_iniciales
aceptar_cookies = pw_ui.aceptar_cookies

_T = lambda: ctx.TIMEOUT_CORTO
_AP = lambda: min(ctx.TIMEOUT_NAV, 15_000)

_TIPO_DOC_UI: dict[str, tuple[str, ...]] = {
    "Cédula": ("Cédula", "ID card"),
    "Pasaporte": ("Pasaporte", "Passport"),
    "RUC": ("RUC",),
}


def _opcion_producto(page: Page, texto: str) -> None:
    loc = page.get_by_role("button", name=re.compile(re.escape(texto), re.I)).first
    loc.click(timeout=_T())


def _abrir_seccion(page: Page, patron: re.Pattern[str]) -> None:
    btn = page.get_by_role("button", name=patron).first
    if btn.is_visible():
        btn.click(timeout=_T())


def _panel_ubicacion(page: Page):
    # Por rol de diálogo (perezoso): el combobox de búsqueda NO existe hasta pulsar el botón interno
    # «Selecciona una dirección», así que no se puede ubicar el panel a partir de él (fallo 28-nov).
    # Hay dos diálogos en cadena: «Selecciona una dirección» y luego «Encuentra tu dirección» (con el combobox);
    # se toma el último abierto, sin filtrar por título.
    return page.get_by_role("dialog").last


def _cerrar_overlays_activos(page: Page) -> None:
    """Cierra diálogos/overlays que tapan la cabecera (p. ej. tras vaciar carrito en 22A)."""
    for _ in range(4):
        dialogo = page.get_by_role("dialog")
        if dialogo.count() and dialogo.last.is_visible():
            cerrar = dialogo.last.get_by_role("button", name=re.compile(r"^Cerrar$|^Close$", re.I))
            if cerrar.is_visible():
                cerrar.click(timeout=_T())
            else:
                page.keyboard.press("Escape")
        overlay = page.locator("div.fixed.inset-0.z-50")
        if overlay.count() and overlay.first.is_visible():
            try:
                expect(overlay.first).to_be_hidden(timeout=1_500)
            except AssertionError:
                page.keyboard.press("Escape")
                continue
        return


def seleccionar_ubicacion_delivery(
    page: Page, busqueda: str, *, tras_cambio_desde_pickup: bool = False,
) -> None:
    """Cabecera → Busca una dirección (KW_DIRECCION_BUSQUEDA) → sugerencia → Confirmar ×2 (mismo flujo 20A–22A)."""
    _cerrar_overlays_activos(page)
    cabecera = page.locator("header").first
    if tras_cambio_desde_pickup:
        entregar = cabecera.locator("button").filter(
            has_text=re.compile(r"Entregar en|Deliver to", re.I),
        ).first
        expect(entregar).to_be_visible(timeout=_AP())
        entregar.click(timeout=_AP())
    else:
        domicilio = _boton_modo_domicilio(page)
        expect(domicilio).to_be_visible(timeout=_AP())
        domicilio.scroll_into_view_if_needed(timeout=_T())
        if domicilio.get_attribute("aria-pressed") != "true":
            domicilio.click(timeout=_AP())
        expect(domicilio).to_have_attribute("aria-pressed", "true", timeout=_AP())
        abrir = cabecera.locator("button").filter(
            has_text=re.compile(r"Selecciona una dirección|Select an address|Entregar en|Deliver to", re.I),
        ).or_(
            cabecera.get_by_role("button", name=re.compile(
                r"Select an address|Selecciona una dirección|Entregar en|Deliver to", re.I,
            )),
        ).first
        expect(abrir).to_be_visible(timeout=_AP())
        abrir.click(timeout=_AP())

    panel = _panel_ubicacion(page)
    expect(panel).to_be_visible(timeout=_AP())
    btn_dentro = panel.get_by_role("button", name=re.compile(r"Select an address|Selecciona una dirección", re.I))
    if btn_dentro.is_visible():
        btn_dentro.click(timeout=_T())

    confirmar = panel.get_by_role("button", name=re.compile(r"Confirm location|Confirmar ubicación", re.I))
    buscar = panel.get_by_role("combobox", name=re.compile(r"Search address|Buscar dirección", re.I)).or_(
        panel.get_by_placeholder(re.compile(r"Search for an address|Buscar dirección", re.I))
    ).first
    expect(buscar).to_be_visible(timeout=_AP())
    buscar.click(timeout=_T())
    buscar.fill(busqueda, timeout=_AP())
    buscar.press("ArrowDown", timeout=_T())

    texto_busqueda = (busqueda or "KOBE AYCE").strip()
    sugerencia = page.get_by_role("option").filter(
        has_text=re.compile(re.escape(texto_busqueda), re.I),
    ).first
    try:
        expect(sugerencia).to_be_visible(timeout=3_000)
    except AssertionError:
        sugerencia = page.get_by_role("option").filter(
            has_text=re.compile(r"KOBE\s*AYCE|KOBE\s*LAB|KOBE|Kobe|Toledo|Francisco Salazar", re.I),
        ).first
        expect(sugerencia).to_be_visible(timeout=_AP())
    sugerencia.click(timeout=_T())

    expect(confirmar).to_be_enabled(timeout=_AP())
    # El sitio pide confirmar dos veces (grabación: pasos 6 y 7): la 1.ª pulsación NO cierra el panel, así que
    # la espera intermedia es corta (antes 15 s en balde) y se repite hasta que cierre.
    for _ in range(3):
        confirmar.click(timeout=_T())
        try:
            expect(panel).to_be_hidden(timeout=1_500)
            return
        except AssertionError:
            continue
    expect(panel).to_be_hidden(timeout=_AP())


_RE_BTN_NUEVA_DIRECCION = re.compile(
    r"Ingresar una nueva direcci[oó]n|Add a new address|Enter a new address", re.I,
)
_RE_TITULO_DIRECCION = re.compile(r"Direcci[oó]n de entrega|Delivery address", re.I)
_RE_SELECCIONAR_DIRECCION = re.compile(r"Selecciona una direcci[oó]n|Select an address", re.I)
_RE_FILA_DIRECCION = re.compile(r"Predeterminad|\(Default\)|KOBE LAB|TEST B", re.I)


def _boton_nueva_direccion_visible(page: Page):
    return page.get_by_role("button", name=_RE_BTN_NUEVA_DIRECCION).filter(visible=True).first


def _dialogo_direccion_entrega(page: Page):
    """Solo diálogos visibles (en el DOM hay copias ocultas que rompían click_y_verificar)."""
    visibles = page.get_by_role("dialog").filter(visible=True)
    con_nueva = visibles.filter(
        has=page.get_by_role("button", name=_RE_BTN_NUEVA_DIRECCION),
    )
    if con_nueva.count():
        return con_nueva.first
    con_titulo = visibles.filter(has=page.get_by_role("heading", name=_RE_TITULO_DIRECCION))
    if con_titulo.count():
        return con_titulo.first
    con_lista = visibles.filter(
        has=page.get_by_role("button").filter(has_text=_RE_FILA_DIRECCION),
    )
    if con_lista.count():
        return con_lista.first
    return page.get_by_role("dialog", name=_RE_TITULO_DIRECCION).filter(visible=True).last


def _dialogo_seleccionar_direccion(page: Page):
    """Paso intermedio (CSV 2-dic 8:32): tras «Entregar en» → ubicación actual o listado."""
    return page.get_by_role("dialog", name=_RE_SELECCIONAR_DIRECCION).filter(visible=True).first


def _listado_guardadas_abierto(page: Page) -> bool:
    if _boton_nueva_direccion_visible(page).count():
        return True
    dialogo = _dialogo_direccion_entrega(page)
    try:
        return dialogo.count() > 0 and dialogo.is_visible()
    except PWError:
        return False


def _senal_listado_direcciones(page: Page):
    nueva = _boton_nueva_direccion_visible(page)
    if nueva.count():
        return nueva
    return _dialogo_direccion_entrega(page)


def _cabecera_sitio(page: Page):
    return page.locator("header, [role=banner]").first


def _boton_entrega_en_cabecera(page: Page):
    """Chip «Entregar en …» (nombre accesible suele ser el alias, p. ej. TEST B; el texto va en has_text)."""
    patron = re.compile(r"Entregar en|Deliver to|Selecciona una direcci[oó]n|Select an address", re.I)
    for raiz in (_cabecera_sitio(page), page.locator("[role=banner]").first):
        botones = raiz.locator("button, [role='button']").filter(has_text=patron).filter(visible=True)
        if botones.count():
            return botones.first
    return page.locator("button, [role='button']").filter(has_text=patron).filter(visible=True).first


def _cabecera_muestra_fragmento(page: Page, *fragmentos: str) -> bool:
    fragmentos = [f.strip() for f in fragmentos if f and f.strip()]
    if not fragmentos:
        return False
    boton = _boton_entrega_en_cabecera(page)
    if not boton.count():
        return False
    try:
        texto = boton.inner_text(timeout=_T()) or ""
    except Exception:
        return False
    return any(re.search(re.escape(f), texto, re.I) for f in fragmentos)


def _boton_direccion_guardada(dialogo, fragmento: str):
    """Fila guardada (CSV: span «TEST B · TESTB» dentro del botón)."""
    excluir = re.compile(
        r"Ingresar una nueva direcci|Add a new address|Abrir acciones|Open actions|^Cerrar$|^Close$|"
        r"Selecciona una direcci|Usar mi ubicaci|Select an address|Use my",
        re.I,
    )
    candidatos = dialogo.locator("button, [role='button']").filter(has_not_text=excluir)
    if fragmento:
        for patron in (fragmento, "KOBE LAB", "Predeterminad", "TEST B", "TESTB"):
            con_texto = candidatos.filter(has_text=re.compile(re.escape(patron), re.I))
            if con_texto.count():
                return con_texto.first
            span = dialogo.locator("span").filter(has_text=re.compile(re.escape(patron), re.I))
            if span.count():
                boton = span.first.locator("xpath=ancestor::button[1]")
                if boton.count():
                    return boton.first
    return candidatos.first


def _confirmar_direccion_en_modal(page: Page, fragmento: str) -> None:
    """Espera el modal, elige la dirección guardada y no sigue hasta que el diálogo se oculte."""
    dialogo = _dialogo_direccion_entrega(page)
    expect(dialogo).to_be_visible(timeout=_AP())
    opcion = _boton_direccion_guardada(dialogo, fragmento)
    expect(opcion).to_be_visible(timeout=_AP())
    click_y_verificar_ocultar(opcion, dialogo, _AP(), que="seleccionar dirección y cerrar modal")


def _pasar_dialogo_seleccionar_si_aparece(page: Page) -> None:
    """CSV pasos 14–15: chip «Entregar en» → modal «Selecciona una dirección» → botón del mismo nombre."""
    inter = _dialogo_seleccionar_direccion(page)
    if not inter.count() or not inter.is_visible():
        return
    siguiente = inter.get_by_role("button", name=_RE_SELECCIONAR_DIRECCION)
    if not siguiente.count():
        siguiente = inter.get_by_text(_RE_SELECCIONAR_DIRECCION)
    expect(siguiente.first).to_be_visible(timeout=_T())
    destino = _senal_listado_direcciones(page)
    click_y_verificar(siguiente.first, destino, _AP(), que="listado de direcciones guardadas")


def _abrir_modal_direccion_entrega(page: Page) -> None:
    if _listado_guardadas_abierto(page):
        return
    abrir = _boton_entrega_en_cabecera(page)
    expect(abrir).to_be_visible(timeout=_AP())
    abrir.scroll_into_view_if_needed(timeout=_T())
    chip_entregar = abrir.locator("span").filter(
        has_text=re.compile(r"Entregar en|Deliver to", re.I),
    ).first
    clic_chip = chip_entregar if chip_entregar.count() else abrir
    dialogo_visible = page.get_by_role("dialog").filter(visible=True).first
    click_y_verificar(clic_chip, dialogo_visible, _AP(), que="chip Entregar en")
    _pasar_dialogo_seleccionar_si_aparece(page)
    if not _listado_guardadas_abierto(page):
        expect(_senal_listado_direcciones(page)).to_be_visible(timeout=_AP())


def _cerrar_modal_direccion_si_abierto(page: Page, fragmento: str = "Predeterminado") -> None:
    dialogo = _dialogo_direccion_entrega(page)
    if dialogo.is_visible():
        print("   Modal «Dirección de entrega» abierto; se elige la dirección y se espera el cierre")
        _confirmar_direccion_en_modal(page, fragmento)


def seleccionar_direccion_guardada_delivery(
    page: Page,
    *,
    fragmento_cabecera: str = "Toledo",
    fragmento_lista: str = "Predeterminado",
) -> None:
    """Registrado: espera el modal «Dirección de entrega», elige la guardada y verifica que cierre."""
    _cerrar_overlays_activos(page)
    fragmento = (fragmento_lista or fragmento_cabecera or "Predeterminado").strip()
    candidatos_cabecera = [fragmento_cabecera, fragmento]
    if re.search(r"predeterminad", fragmento, re.I):
        candidatos_cabecera.append("KOBE LAB")
    if _cabecera_muestra_fragmento(page, *candidatos_cabecera):
        print(f"   Cabecera ya muestra la dirección ({fragmento}); se omite el modal")
        return
    domicilio = _boton_modo_domicilio(page)
    expect(domicilio).to_be_visible(timeout=_AP())
    if domicilio.get_attribute("aria-pressed") != "true":
        domicilio.click(timeout=_AP())
    dialogo = _dialogo_direccion_entrega(page)
    if not (dialogo.count() and dialogo.is_visible()):
        _abrir_modal_direccion_entrega(page)
    _confirmar_direccion_en_modal(page, fragmento)


def _elegir_radio(page: Page, texto: str) -> None:
    """Opción de un grupo «Elige 1»: radio, listitem o botón (UI pickup 22A CSV 14:00)."""
    dialogo = page.get_by_role("dialog").last
    radio = dialogo.get_by_role("radio", name=texto, exact=True)
    if radio.count() and radio.is_visible():
        try:
            radio.check(timeout=_T())
        except Exception:
            radio.click(force=True, timeout=_T())
        expect(radio).to_be_checked(timeout=_T())
        return
    opcion = dialogo.locator("li").filter(has_text=re.compile(rf"^{re.escape(texto)}", re.I)).first
    if not opcion.is_visible():
        opcion = dialogo.get_by_role("button", name=re.compile(rf"^{re.escape(texto)}", re.I)).first
    expect(opcion).to_be_visible(timeout=_T())
    opcion.click(timeout=_T())


def personalizar_30_bocados_promo(
    page: Page,
    opcion_wasabi: str = "NO WASABI NI JENGIBRE",
    opcion_salsa: str = "SOYA Y ANGUILA",
    bebida: str = "COCA COLA ORIGINAL 500 ML",
) -> None:
    """Opciones obligatorias del combo (grupos Elige 1; UI de radios, verificado 28-nov-2026)."""
    for texto in (
        "ROLLO KIOTO", "ROLLO ACEVICHADO BY KOBE", "ROLLO CALIFORNIA", bebida,
        opcion_salsa, opcion_wasabi, "PALILLOS",
    ):
        _elegir_radio(page, texto)


def personalizar_30_bocados_promo_secciones(
    page: Page,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    bebida: str = "COCA COLA ORIGINAL 500 ML",
) -> None:
    """22A/10R: grupo California plegado; expandir ACEVICHADO, colapsar, CALIFORNIA + bebida."""
    dialogo = page.get_by_role("dialog").last
    _elegir_radio(page, "ROLLO KIOTO")
    seccion_cal = dialogo.get_by_role("button").filter(has_text=re.compile(r"California", re.I)).first
    seccion_cal.click(timeout=_T())
    _elegir_radio(page, "ROLLO ACEVICHADO BY KOBE")
    if seccion_cal.is_visible():
        seccion_cal.click(timeout=_T())
    _elegir_radio(page, "ROLLO CALIFORNIA")
    for texto in (bebida, "SOYA Y ANGUILA", opcion_wasabi, "PALILLOS"):
        _elegir_radio(page, texto)


def _agregar_regalo_cupon_en_carrito(page: Page) -> None:
    """11R/12R/17R: tras cupón producto, «Agregar» / «Agregar$ 1.99» del regalo."""
    agregar = page.locator("button").filter(has_text=re.compile(r"^Agregar", re.I)).first
    if not agregar.count():
        agregar = page.get_by_role("button", name=re.compile(r"^Agregar$|^Add$", re.I)).first
    expect(agregar).to_be_visible(timeout=_AP())
    agregar.click(timeout=_T())
    ver_carrito = page.get_by_role("button", name=re.compile(r"Ver carrito|View cart", re.I)).first
    if ver_carrito.is_visible():
        ver_carrito.click(timeout=_T())


def _aplicar_cupones_en_carrito(
    page: Page,
    codigos: list[str],
    *,
    regalo_tras_primer_cupon: bool = False,
) -> None:
    for i, codigo in enumerate(codigos):
        _aplicar_cupon_en_carrito(page, codigo)
        if i == 0 and regalo_tras_primer_cupon:
            _agregar_regalo_cupon_en_carrito(page)


def _boton_agregar(page: Page):
    add = page.get_by_role("button", name=re.compile(r"^Add\$|Agregar", re.I))
    if add.count():
        return add.last
    precio = page.get_by_text(re.compile(r"\$\s*17\.98")).first
    if precio.is_visible():
        return precio
    return page.get_by_test_id("product-add")


def _agregar_al_carrito(page: Page) -> None:
    """«Agregar»: verifica que el modal del producto se cierre (si no, reintenta hasta 3 veces).
    El botón se busca DENTRO del diálogo del producto: así un reintento nunca pulsa otro «Agregar» de la página."""
    patron = re.compile(r"^Add\$|Agregar", re.I)
    modal = page.get_by_role("dialog").filter(has=page.get_by_role("button", name=patron))
    if modal.count():
        boton = modal.last.get_by_role("button", name=patron).last
        click_y_verificar_ocultar(boton, modal, _AP(), que="agregar al carrito")
        return
    _boton_agregar(page).click(timeout=_T())  # sin modal reconocible: clic simple (comportamiento anterior)


def _abrir_producto(page: Page, producto) -> None:
    """Abre el producto y verifica que aparezca su modal con el botón «Agregar» (reintenta si no abrió)."""
    agregar = page.get_by_role("dialog").last.get_by_role("button", name=re.compile(r"^Add\$|Agregar", re.I))
    click_y_verificar(producto, agregar, _AP(), que="abrir producto")


def _dialogo_carrito(page: Page) -> Locator:
    return page.get_by_role("dialog", name=re.compile(r"^Carrito$|^Cart$", re.I)).filter(visible=True).last


def _campo_cupon_carrito(page: Page) -> Locator:
    """Etiqueta accesible «Ingresa tu cupón»; placeholder UI dic-2026: «Código del cupón»."""
    dialogo = _dialogo_carrito(page)
    base = dialogo if dialogo.count() else page
    por_nombre = base.get_by_role("textbox", name=re.compile(r"Ingresa tu cupón|Enter your coupon", re.I))
    if por_nombre.count():
        return por_nombre.first
    por_placeholder = base.get_by_placeholder(
        re.compile(r"Código del cupón|Coupon code|Ingresa tu cupón|Enter your coupon", re.I),
    )
    if por_placeholder.count():
        return por_placeholder.first
    return page.get_by_role("textbox", name=re.compile(r"cupón|coupon", re.I)).first


def _abrir_panel_carrito_si_cerrado(page: Page) -> None:
    campo = _campo_cupon_carrito(page)
    if campo.count() and campo.is_visible():
        return
    ver_carrito = page.get_by_role("button", name=re.compile(r"Ver carrito|View cart", re.I)).first
    if ver_carrito.count() and ver_carrito.is_visible():
        ver_carrito.click(timeout=_T())
        # «Ver carrito» del aviso «Has añadido» ya abre el panel: no pulsar además el icono (lo cerraría).
        try:
            expect(_dialogo_carrito(page)).to_be_visible(timeout=_AP())
            return
        except AssertionError:
            pass
    icono = page.get_by_role("button", name=re.compile(r"carrito|cart", re.I)).filter(visible=True).first
    if icono.count() and icono.is_visible():
        icono.click(timeout=_T())
        page.wait_for_timeout(300)


def _texto_carrito(dialogo: Locator) -> str:
    try:
        return dialogo.inner_text(timeout=_T()) or ""
    except PWError:
        return ""


def _cupon_aplicado_en_carrito(dialogo: Locator, codigo: str) -> bool:
    texto = _texto_carrito(dialogo)
    if re.search(re.escape(codigo), texto, re.I):
        return True
    if re.search(r"Delivery\s*\$?\s*0(?:\.0+)?", texto, re.I):
        return True
    if re.search(r"Env[ií]o\s+gratis|free\s+delivery", texto, re.I):
        return True
    if re.search(r"Descuentos\s+-\s*\$\s*(?!0(?:\.0+)?\b)\d", texto, re.I):
        return True
    return False


def _aplicar_cupon_desde_billetera(page: Page, codigo: str) -> bool:
    dialogo = _dialogo_carrito(page)
    if not dialogo.count():
        return False
    billetera = dialogo.get_by_role("button", name=re.compile(r"Mi billetera|My wallet", re.I)).first
    if not billetera.count() or not billetera.is_visible():
        return False
    billetera.click(timeout=_T())
    modal = page.get_by_role("dialog").filter(visible=True).last
    expect(modal).to_be_visible(timeout=_AP())
    opcion = modal.get_by_role("button").filter(has_text=re.compile(re.escape(codigo), re.I)).first
    if not opcion.count():
        opcion = modal.get_by_text(re.compile(re.escape(codigo), re.I)).first
    if not opcion.count():
        return False
    opcion.click(timeout=_T())
    page.wait_for_timeout(600)
    return _cupon_aplicado_en_carrito(dialogo, codigo)


def _aplicar_cupon_en_carrito(page: Page, codigo: str) -> None:
    """Carrito lateral: código + Añadir; éxito = envío $0 / descuento / código visible (no siempre repite el código)."""
    _abrir_panel_carrito_si_cerrado(page)
    dialogo = _dialogo_carrito(page)
    expect(dialogo).to_be_visible(timeout=_AP())
    if _cupon_aplicado_en_carrito(dialogo, codigo):
        print(f"   Cupón {codigo} ya aplicado en carrito")
        return

    campo = _campo_cupon_carrito(page)
    expect(campo).to_be_visible(timeout=_AP())

    def _enviar_codigo() -> None:
        campo.click(timeout=_T())
        llenar_campo(campo, codigo, timeout=_AP())
        anadir = dialogo.get_by_role("button", name=re.compile(r"^Añadir$|^Add$", re.I)).first
        expect(anadir).to_be_visible(timeout=_T())
        anadir.click(timeout=_T())
        no_disponible = page.get_by_text(
            re.compile(r"ya no se encuentra disponible|no longer available", re.I),
        ).filter(visible=True).first
        limite = time.time() + 4
        while time.time() < limite:  # el aviso del sitio puede tardar en aparecer
            if no_disponible.count():
                raise RuntimeError(
                    f"El sitio rechazó el cupón {codigo}: «{(no_disponible.inner_text(timeout=_T()) or '').strip()}». "
                    "Problema de datos del ambiente (producto regalo del cupón), no del script.",
                )
            if _cupon_aplicado_en_carrito(dialogo, codigo):
                return
            page.wait_for_timeout(250)
        if _cupon_aplicado_en_carrito(dialogo, codigo):
            return
        campo.press("Enter")
        page.wait_for_timeout(800)
        if _cupon_aplicado_en_carrito(dialogo, codigo):
            return
        raise AssertionError(f"El cupón {codigo} no se reflejó en el resumen del carrito")

    try:
        pw_ui.reintentar(_enviar_codigo, intentos=2, espera_s=1.0, que="aplicar cupón por código")
    except AssertionError:
        if _aplicar_cupon_desde_billetera(page, codigo):
            return
        raise


def _elegir_en_dialogo_checkout(page: Page, *, patron: str) -> None:
    dialogo = page.get_by_role("dialog").last
    expect(dialogo).to_be_visible(timeout=_T())
    opcion = dialogo.get_by_role("button").filter(has_text=re.compile(patron, re.I)).first
    expect(opcion).to_be_visible(timeout=_T())
    opcion.click(timeout=_T())
    expect(dialogo).to_be_hidden(timeout=_AP())


def _elegir_facturacion_predeterminada_checkout(page: Page, *, fragmento: str = "KOBE LAB") -> None:
    """Checkout: bloque facturación/entrega → modal «(Predeterminado)» (CSV 17:39 pasos 26–27)."""
    bloque = page.locator("section").get_by_role("button").filter(
        has_text=re.compile(re.escape(fragmento), re.I),
    ).first
    if bloque.is_visible():
        bloque.click(timeout=_T())
        _elegir_en_dialogo_checkout(page, patron=r"Predeterminado")


def _checkout_registrado_bill_y_entrega(
    page: Page,
    *,
    fragmento_perfil_factura: str,
    punto_entrega: str,
    fragmento_entrega_bloque: str | None = None,
    modal_entrega_patron: str | None = None,
) -> None:
    """08R/10R: bill → facturación (Predeterminado) → entrega → confirmar."""
    bill = page.locator("button[value='bill']").first
    expect(bill).to_be_visible(timeout=_T())
    bill.click(timeout=_T())
    # El perfil de facturación puede tener otro nombre que la cuenta («Deyan Deyan CI …» vs «Daniel Deyan»):
    # se acepta el fragmento configurado o el número de documento del .env.
    _, doc_num = entorno.datos_documento()
    candidatos = [c for c in (fragmento_perfil_factura, doc_num) if c]
    patron_factura = re.compile("|".join(re.escape(c) for c in candidatos), re.I)
    datos = page.locator("section").get_by_role("button").filter(has_text=patron_factura).first
    expect(datos).to_be_visible(timeout=_T())
    datos.click(timeout=_T())
    _elegir_en_dialogo_checkout(page, patron=r"Predeterminado")
    bloque = fragmento_entrega_bloque or punto_entrega
    entrega = page.locator("section").get_by_role("button").filter(
        has_text=re.compile(re.escape(bloque), re.I),
    ).last
    expect(entrega).to_be_visible(timeout=_T())
    entrega.click(timeout=_T())
    if modal_entrega_patron:
        _elegir_en_dialogo_checkout(page, patron=modal_entrega_patron)
    else:
        dialogo = page.get_by_role("dialog").last
        if dialogo.is_visible():
            opcion = dialogo.get_by_role("button").filter(has_text=re.compile(re.escape(punto_entrega), re.I)).first
            if opcion.count():
                opcion.click(timeout=_T())
                expect(dialogo).to_be_hidden(timeout=_AP())
    _mantener_carrito_si_aparece(page)
    _confirmar_direccion_y_terminos(page)
    _confirmar_punto_entrega_en_checkout(page)
    _mantener_carrito_si_aparece(page)
    _confirmar_direccion_y_terminos(page)  # idempotente: el cambio de dirección puede desmarcar la confirmación


def _seleccionar_factura_en_modal_checkout(
    page: Page,
    *,
    fragmento_perfil: str,
    fragmento_doc: str,
) -> None:
    dialogo = page.get_by_role("dialog").filter(visible=True).last
    if not dialogo.count() or not dialogo.is_visible():
        return
    for frag in (fragmento_doc, fragmento_perfil):
        if not frag:
            continue
        for parte in re.split(r"\s+", frag.strip()):
            if len(parte) < 3:
                continue
            opcion = dialogo.get_by_role("button").filter(
                has_text=re.compile(re.escape(parte), re.I),
            ).first
            if opcion.count():
                click_y_verificar_ocultar(opcion, dialogo, _AP(), que="facturación guardada")
                return
    _elegir_predeterminado_en_modal_checkout(page)


def _bloque_facturacion_cubre_fragmentos(bloque: Locator, fragmento_perfil: str, fragmento_doc: str) -> bool:
    try:
        texto = bloque.inner_text(timeout=_T()) or ""
    except PWError:
        return False
    candidatos = [fragmento_doc, fragmento_perfil, *fragmento_perfil.split()]
    return any(frag and re.search(re.escape(frag), texto, re.I) for frag in candidatos if frag)


def _checkout_pickup_facturacion_guardada(
    page: Page,
    *,
    fragmento_perfil: str,
    fragmento_doc: str,
) -> None:
    """13R: facturación guardada — checkout registrado (dic-2026) o invitado con button[value=bill]."""
    if _checkout_usa_formulario_invitado(page):
        bill = page.locator("button[value='bill']").first
        if bill.is_visible():
            bill.click(timeout=_T())
        _checkout_datos_comprador(
            page,
            entorno.datos_comprador_registrado(),
            *entorno.datos_documento(),
        )
        return

    bloque = _boton_bloque_checkout(page, re.compile(r"Datos de facturaci[oó]n|Billing", re.I))
    expect(bloque).to_be_visible(timeout=_AP())
    if _bloque_facturacion_cubre_fragmentos(bloque, fragmento_perfil, fragmento_doc):
        return
    bloque.click(timeout=_T())
    _seleccionar_factura_en_modal_checkout(
        page, fragmento_perfil=fragmento_perfil, fragmento_doc=fragmento_doc,
    )


def _checkout_pickup_registrado_consumidor(page: Page) -> None:
    """14R CSV 19:41: consumidor final › confirmar retiro › punto en tienda (UUID)."""
    cons = page.locator("button[value='consumer']").first
    expect(cons).to_be_visible(timeout=_T())
    cons.click(timeout=_T())
    _checkout_pickup_retiro_y_punto(page)


def _checkout_pickup_retiro_y_punto(page: Page) -> None:
    """15R CSV 19:48: confirmar retiro › punto en tienda (UUID)."""
    retiro = page.locator("#checkout-pickup-confirm")
    if retiro.is_visible():
        _marcar_toggle_checkout(retiro)
    _confirmar_punto_entrega_en_checkout(page)


def _checkout_registrado_predeterminado_doble(
    page: Page,
    *,
    fragmento_factura: str,
    fragmento_entrega: str,
) -> None:
    """11R/12R CSV 19:22: CI › Predeterminado; TEST·TEST › Predeterminado (sin bill)."""
    factura = page.locator("section").first.get_by_role("button").filter(
        has_text=re.compile(re.escape(fragmento_factura), re.I),
    ).first
    expect(factura).to_be_visible(timeout=_T())
    factura.click(timeout=_T())
    _elegir_en_dialogo_checkout(page, patron=r"Predeterminado")
    entrega = page.locator("section").get_by_role("button").filter(
        has_text=re.compile(re.escape(fragmento_entrega), re.I),
    ).last
    expect(entrega).to_be_visible(timeout=_T())
    entrega.click(timeout=_T())
    _elegir_en_dialogo_checkout(page, patron=r"Predeterminado")
    _confirmar_direccion_y_terminos(page)
    _confirmar_punto_entrega_en_checkout(page)


def _ir_a_checkout(page: Page, *, revisando_es: bool = True) -> None:
    """Ver carrito → botón de checkout → pantalla de checkout. Cada clic verifica que la pantalla avanzó."""
    _cerrar_modal_direccion_si_abierto(page)
    patron = r"Checking your cart|Ir a pagar|Revisando tu carrito" if revisando_es else r"Checking your cart|Ir a pagar"
    ver_carrito = page.get_by_role("button", name=re.compile(r"View cart|Ver carrito", re.I)).first
    checkout = page.get_by_test_id("cart-checkout").or_(page.get_by_role("button", name=re.compile(patron, re.I))).first
    if not (checkout.count() and checkout.is_visible()):  # con cupón el panel ya quedó abierto
        click_y_verificar(ver_carrito, checkout, _AP(), que="ver carrito")
    pantalla_checkout = page.get_by_role("heading", name=re.compile(r"^Checkout$", re.I)).or_(
        page.locator("#document_number")
    ).first
    click_y_verificar(checkout, pantalla_checkout, _AP(), que="ir al checkout")


def _boton_modo_pickup(page: Page):
    cabecera = page.locator("header").first
    grupo = cabecera.get_by_role("group", name=re.compile(r"ordenar hoy|order today", re.I))
    if grupo.count():
        return grupo.get_by_role("button", name=re.compile(r"Pide y Retira|Pick up and collect", re.I)).first
    return cabecera.get_by_role("button", name=re.compile(r"^Pide y Retira$|^Pick up and collect$", re.I)).first


def _boton_modo_domicilio(page: Page):
    cabecera = page.locator("header").first
    grupo = cabecera.get_by_role("group", name=re.compile(r"ordenar hoy|order today", re.I))
    if grupo.count():
        return grupo.get_by_role("button", name=re.compile(r"^Domicilio$|^Delivery$", re.I)).first
    return cabecera.get_by_role("button", name=re.compile(r"^Domicilio$|^Delivery$", re.I)).first


def _panel_dialogo_pickup(page: Page):
    """Modal pickup (lista o mapa); con el modal abierto el toggle de cabecera suele no estar accesible."""
    dialogos = page.get_by_role("dialog")
    for i in range(dialogos.count() - 1, -1, -1):
        dialogo = dialogos.nth(i)
        if not dialogo.is_visible():
            continue
        if dialogo.get_by_role("heading", name=re.compile(r"Pide y Retira|Pick up", re.I)).count():
            return dialogo
        if dialogo.get_by_text(re.compile(r"Buscar locales|Recoger pedido en", re.I)).count():
            return dialogo
    return None


def seleccionar_modo_pickup(page: Page) -> None:
    if _panel_dialogo_pickup(page):
        return
    pickup = _boton_modo_pickup(page)
    expect(pickup).to_be_visible(timeout=_AP())
    pickup.scroll_into_view_if_needed(timeout=_T())
    if pickup.get_attribute("aria-pressed") != "true":
        pickup.click(timeout=_AP())
    if _panel_dialogo_pickup(page):
        return
    if pickup.get_attribute("aria-pressed") == "true":
        return
    pickup.click(timeout=_AP())
    panel = _panel_dialogo_pickup(page)
    if panel:
        return
    expect(pickup).to_have_attribute("aria-pressed", "true", timeout=_AP())


def _abrir_dialogo_tienda_pickup(page: Page):
    panel = _panel_dialogo_pickup(page)
    if panel:
        return panel
    cabecera = page.locator("header").first
    abrir = cabecera.locator("button").filter(
        has_text=re.compile(r"Selecciona una tienda|Select a store|Recoger en|KOBE_", re.I),
    ).or_(
        cabecera.get_by_role("button", name=re.compile(r"Selecciona una tienda|Select a store|Retira en", re.I)),
    ).first
    expect(abrir).to_be_visible(timeout=_AP())
    abrir.click(timeout=_AP())
    panel = _panel_dialogo_pickup(page)
    expect(panel).to_be_visible(timeout=_AP())
    return panel


def _campo_busqueda_tienda(page: Page, panel):
    return panel.get_by_placeholder(re.compile(r"Busca una dirección|Search for an address", re.I)).or_(
        panel.get_by_role("combobox", name=re.compile(r"Busca una dirección|Search", re.I)),
    ).or_(page.get_by_placeholder(re.compile(r"Busca una dirección", re.I))).first


def _cabecera_muestra_tienda(page: Page, nombre_tienda: str) -> bool:
    cab = page.locator("header").first
    patron = re.compile(re.escape(nombre_tienda), re.I)
    for candidato in (
        cab.get_by_role("button", name=patron),
        cab.locator("button").filter(has_text=patron),
        cab.locator("span.truncate").filter(has_text=patron),
    ):
        if candidato.count() and candidato.first.is_visible():
            return True
    return False


def _confirmar_tienda_pickup(page: Page, panel, nombre_tienda: str) -> None:
    """Tras tarjeta en mapa: button/svg «Seleccionar tienda: KOBE_LAB» (CSV 14:24 pasos 7 y 13)."""
    for raiz in (panel, page):
        btn_exacto = raiz.locator(f"button[aria-label='Seleccionar tienda: {nombre_tienda}']").first
        if btn_exacto.count() and btn_exacto.is_visible():
            expect(btn_exacto).to_be_enabled(timeout=_AP())
            btn_exacto.click(timeout=_AP())
            return
        btn_mapa = raiz.locator(f"button:has([aria-label*='Seleccionar tienda: {nombre_tienda}'])").first
        if btn_mapa.count() and btn_mapa.is_visible():
            expect(btn_mapa).to_be_enabled(timeout=_AP())
            btn_mapa.click(timeout=_AP())
            return
        svg = raiz.locator(f"svg[aria-label='Seleccionar tienda: {nombre_tienda}']").first
        if svg.count() and svg.is_visible():
            svg.click(timeout=_AP())
            return

    bloque = panel.locator("div").filter(has_text=re.compile(re.escape(nombre_tienda), re.I)).filter(
        has_text=re.compile(r"Abierto|Open", re.I),
    ).first
    expect(bloque).to_be_visible(timeout=_AP())
    btn = bloque.get_by_role("button", name=re.compile(r"Seleccionar tienda", re.I)).first
    expect(btn).to_be_enabled(timeout=_AP())
    btn.click(timeout=_AP())


def seleccionar_tienda_pickup(page: Page, nombre_tienda: str, *, busqueda: str = "KOBE LAB") -> None:
    """Pickup: Pide y Retira → Buscar locales → KOBE LAB + Enter → tarjeta → Seleccionar (CSV 14:18)."""
    if _cabecera_muestra_tienda(page, nombre_tienda):
        pickup = _boton_modo_pickup(page)
        if pickup.get_attribute("aria-pressed") != "true":
            seleccionar_modo_pickup(page)
        return
    seleccionar_modo_pickup(page)
    panel = _abrir_dialogo_tienda_pickup(page)

    buscar_cerca = panel.get_by_role("button", name=re.compile(r"Buscar locales cerca de|Search for stores near", re.I)).or_(
        panel.get_by_text(re.compile(r"Buscar locales cerca de|Search for stores near", re.I)),
    ).first
    if buscar_cerca.is_visible() and not _campo_busqueda_tienda(page, panel).is_visible():
        buscar_cerca.click(timeout=_T())
        panel = _panel_dialogo_pickup(page) or panel

    campo = _campo_busqueda_tienda(page, panel)
    if campo.is_visible():
        texto = busqueda.strip()
        llenar_campo(campo, texto)
        campo.press("Enter", timeout=_T())
        panel = _panel_dialogo_pickup(page) or panel

        tarjeta = panel.locator("div[data-store-id='SANDBOX']").filter(
            has_text=re.compile(re.escape(nombre_tienda), re.I),
        ).first
        if not tarjeta.count():
            tarjeta = panel.locator("[class*='PickupStoreCard']").filter(
                has_text=re.compile(re.escape(nombre_tienda), re.I),
            ).first
        expect(tarjeta).to_be_visible(timeout=_AP())
        tarjeta.click(timeout=_T())

        if _cabecera_muestra_tienda(page, nombre_tienda):
            return
        panel = _panel_dialogo_pickup(page) or panel
        if panel.is_visible():
            _confirmar_tienda_pickup(page, panel, nombre_tienda)
        cab = page.locator("header").first
        expect(cab.locator("span.truncate").filter(has_text=re.compile(re.escape(nombre_tienda), re.I))).to_be_visible(
            timeout=_AP(),
        )
        return

    _confirmar_tienda_pickup(page, panel, nombre_tienda)


_PATRON_CAMBIAR_DELIVERY = re.compile(
    r"Cambiar a delivery|Cambiar a Delivery|Switch to delivery|"
    r"Cambiar a Domicilio(?!\s+y vaciar)",
    re.I,
)
_PATRON_VACIAR_CARRITO = re.compile(
    r"Cambiar a Domicilio y vaciar mi carrito|Cambiar a delivery.*vaciar|Switch to delivery and empty",
    re.I,
)
_PATRON_VACIAR_PICKUP = re.compile(
    r"Cambiar a Pide y Retira y vaciar mi carrito|Cambiar a pickup.*vaciar|Switch to pickup.*empty",
    re.I,
)


def _pulsar_pestana_domicilio_header(page: Page) -> None:
    cabecera = page.locator("header").first
    domicilio = cabecera.get_by_role("button", name=re.compile(r"^Domicilio$|^Delivery$", re.I))
    if domicilio.first.is_visible():
        domicilio.first.click(timeout=_T())
        return
    cabecera.get_by_text(re.compile(r"^Domicilio$|^Delivery$", re.I)).first.click(timeout=_AP())


def _confirmar_cambio_a_delivery(page: Page) -> None:
    """Diálogo tras pestaña Domicilio: elegir «Cambiar a delivery», no «Seguir en Pide y Retira»."""
    btn = page.get_by_role("button", name=_PATRON_CAMBIAR_DELIVERY).or_(
        page.get_by_role("menuitem", name=_PATRON_CAMBIAR_DELIVERY),
    )
    expect(btn.first).to_be_visible(timeout=_AP())
    btn.first.click(timeout=_AP())


def _boton_vaciar_carrito_al_cambiar_modo(page: Page):
    """Diálogo «Si cambias a Domicilio, tu carrito se vaciará» (CSV 13:48)."""
    return page.get_by_role("dialog").get_by_role("button", name=_PATRON_VACIAR_CARRITO).or_(
        page.get_by_role("button", name=_PATRON_VACIAR_CARRITO),
    )


def cambiar_pickup_a_delivery_vaciar_carrito(page: Page) -> None:
    """22A: pestaña Domicilio → «Cambiar a Domicilio y vaciar mi carrito» (no «Seguir en Pide y Retira»)."""
    _pulsar_pestana_domicilio_header(page)

    vaciar = _boton_vaciar_carrito_al_cambiar_modo(page).first
    if not vaciar.is_visible():
        intermedio = page.get_by_role("button", name=_PATRON_CAMBIAR_DELIVERY)
        if intermedio.first.is_visible():
            _confirmar_cambio_a_delivery(page)
    expect(vaciar).to_be_visible(timeout=_AP())
    vaciar.click(timeout=_AP())
    if vaciar.is_visible():
        vaciar.click(timeout=_T())
    _cerrar_overlays_activos(page)
    dialogo = page.get_by_role("dialog").filter(has_text=re.compile(r"Domicilio|delivery", re.I))
    if dialogo.count():
        expect(dialogo.last).to_be_hidden(timeout=_AP())


def cambiar_delivery_a_pickup_vaciar_carrito(page: Page) -> None:
    """25A: pestaña Pide y Retira → «Cambiar a Pide y Retira y vaciar mi carrito» (CSV 14:53)."""
    pickup = _boton_modo_pickup(page)
    expect(pickup).to_be_visible(timeout=_AP())
    pickup.scroll_into_view_if_needed(timeout=_T())
    pickup.click(timeout=_AP())
    vaciar = page.get_by_role("dialog").get_by_role("button", name=_PATRON_VACIAR_PICKUP).or_(
        page.get_by_role("button", name=_PATRON_VACIAR_PICKUP),
    ).first
    expect(vaciar).to_be_visible(timeout=_AP())
    vaciar.click(timeout=_AP())
    if vaciar.is_visible():
        vaciar.click(timeout=_T())
    _cerrar_overlays_activos(page)


def _ir_al_menu_y_producto(page: Page, producto_alt: str):
    menu = page.get_by_role("link", name=re.compile(r"See menu|Menú", re.I)).first
    menu.click(timeout=_T())
    producto = page.get_by_role("img", name=producto_alt).or_(
        page.get_by_role("button", name=re.compile(re.escape(producto_alt), re.I)),
    ).first
    expect(producto).to_be_attached(timeout=_AP())
    for _ in range(12):
        if producto.is_visible():
            break
        page.mouse.wheel(0, 700)
        page.wait_for_timeout(150)
    expect(producto).to_be_visible(timeout=_AP())
    producto.scroll_into_view_if_needed(timeout=_T())
    return producto


def _elegir_tipo_documento(page: Page, tipo_env: str) -> None:
    etiquetas = _TIPO_DOC_UI.get(tipo_env, (tipo_env,))
    for et in etiquetas:
        try:
            page.locator("select").first.select_option(label=et)
            return
        except Exception:
            pass
    for et in etiquetas:
        try:
            page.get_by_role("option", name=et, exact=True).click(timeout=800)
            return
        except Exception:
            pass
        try:
            page.get_by_text(et, exact=True).first.click(timeout=800)
            return
        except Exception:
            continue


def _checkout_usa_formulario_invitado(page: Page) -> bool:
    """Invitado: campos #document_number; registrado: bloques guardados (dic-2026)."""
    campo = page.locator("#document_number")
    try:
        expect(campo).to_be_visible(timeout=2_500)
        return True
    except AssertionError:
        return False


def _toggle_checkout_marcado(elemento: Locator) -> bool:
    try:
        if elemento.get_attribute("type") == "checkbox":
            return elemento.is_checked()
    except PWError:
        return False
    aria = elemento.get_attribute("aria-checked")
    if aria is not None:
        return aria == "true"
    estado = elemento.get_attribute("data-state")
    if estado is not None:
        return estado == "checked"
    return False


def _marcar_toggle_checkout(elemento: Locator) -> None:
    """#checkout-address-confirm es button con aria-checked (CSV 2-dic 8:40), no input checkbox."""
    if not elemento.count() or not elemento.is_visible():
        return
    if _toggle_checkout_marcado(elemento):
        return
    elemento.click(timeout=_T())
    if elemento.get_attribute("aria-checked") is not None:
        expect(elemento).to_have_attribute("aria-checked", "true", timeout=_T())
        return
    pw_ui.marcar_checkbox(elemento)


def _elegir_predeterminado_en_modal_checkout(page: Page) -> None:
    """Modal del bloque facturación o entrega: fila «(Predeterminado)»."""
    dialogo = page.get_by_role("dialog").filter(visible=True).last
    expect(dialogo).to_be_visible(timeout=_AP())
    opcion = dialogo.get_by_role("button").filter(
        has_text=re.compile(r"Predeterminad|\(Default\)", re.I),
    ).first
    if not opcion.count():
        opcion = dialogo.locator("button, [role='button']").filter(
            has_text=re.compile(r"Predeterminad", re.I),
        ).first
    click_y_verificar_ocultar(opcion, dialogo, _AP(), que="predeterminado en modal checkout")


def _boton_bloque_checkout(page: Page, titulo_seccion: re.Pattern[str]) -> Locator:
    titulo = page.get_by_role("heading", name=titulo_seccion).first
    if not titulo.count():
        return page.get_by_role("button").filter(visible=True).first
    seccion = page.locator("section").filter(has=titulo).first
    if seccion.count():
        return seccion.get_by_role("button").first
    return titulo.locator("xpath=following::button[1]")


def _mantener_carrito_si_aparece(page: Page) -> None:
    """Al cambiar la dirección en checkout aparece «Los productos en tu carrito» › «Mantener mi carrito»."""
    boton = page.get_by_role("button", name=re.compile(r"Mantener mi carrito|Keep my cart", re.I)).filter(visible=True).first
    try:
        expect(boton).to_be_visible(timeout=2_000)
    except AssertionError:
        return
    boton.click(timeout=_T())
    expect(boton).to_be_hidden(timeout=_AP())


def _vaciar_carrito(page: Page) -> None:
    """El carrito de la cuenta persiste entre corridas: se vacía antes de agregar el producto."""
    icono = page.get_by_role("button", name=re.compile(r"^(carrito|cart)\b", re.I)).filter(visible=True).first
    icono.click(timeout=_T())
    vaciar = page.get_by_role("button", name=re.compile(r"Vaciar carrito|Empty cart|Clear cart", re.I)).filter(visible=True).first
    try:
        expect(vaciar).to_be_visible(timeout=3_000)
    except AssertionError:
        print("   Carrito ya estaba vacío")
    else:
        vaciar.click(timeout=_T())
        confirmar = page.get_by_role("dialog").filter(visible=True).last.get_by_role(
            "button", name=re.compile(r"^(Vaciar|Sí|Si|Confirmar|Aceptar|Eliminar|Yes|Confirm)", re.I),
        ).first
        try:
            expect(confirmar).to_be_visible(timeout=1_500)
            confirmar.click(timeout=_T())
        except AssertionError:
            pass
        expect(vaciar).to_be_hidden(timeout=_AP())
        print("   Carrito vaciado antes de comprar")
    cerrar = page.get_by_role("button", name=re.compile(r"Cerrar carrito|Close cart", re.I)).filter(visible=True).first
    if cerrar.count():
        cerrar.click(timeout=_T())
        expect(cerrar).to_be_hidden(timeout=_AP())


def _checkout_registrado_delivery(
    page: Page,
    *,
    punto_entrega: str,
    linea_direccion: str,
    fragmento_factura: str = "",
) -> None:
    """CSV 2-dic 8:40: bloque facturación › Predeterminado › entrega › Predeterminado › #checkout-address-confirm."""
    expect(page.get_by_role("heading", name=re.compile(r"^Checkout$", re.I))).to_be_visible(timeout=_AP())
    factura = _boton_bloque_checkout(page, re.compile(r"Datos de facturaci[oó]n|Billing", re.I))
    if factura.count() and factura.is_visible():
        factura.click(timeout=_T())
        _elegir_predeterminado_en_modal_checkout(page)
    entrega = _boton_bloque_checkout(page, re.compile(r"Direcci[oó]n de env[ií]o|Shipping address", re.I))
    expect(entrega).to_be_visible(timeout=_AP())
    entrega.click(timeout=_T())
    _elegir_predeterminado_en_modal_checkout(page)
    _mantener_carrito_si_aparece(page)
    _marcar_toggle_checkout(page.locator("#checkout-address-confirm"))


def _checkout_datos_comprador(
    page: Page,
    comprador: dict[str, str],
    doc_tipo: str,
    doc_num: str,
    *,
    facturacion_consumidor: bool = False,
) -> None:
    _elegir_tipo_documento(page, doc_tipo)
    llenar_campo(page.locator("#document_number"), doc_num)
    llenar_campo(page.locator("#names"), comprador["nombre"])
    llenar_campo(page.locator("#lastnames"), comprador["apellido"])
    llenar_campo(page.locator("#email"), comprador["correo"])
    llenar_campo(page.locator("#phone"), comprador["telefono"], comparar_digitos=True)
    if facturacion_consumidor:
        page.locator("button[value='consumer']").click(timeout=_T())


def _elegir_punto_entrega(page: Page, fragmento: str) -> None:
    punto = page.get_by_text(re.compile(re.escape(fragmento), re.I)).first
    if punto.count():
        punto.click(timeout=_T())


def _completar_direccion_entrega(page: Page, linea: str, nota: str) -> None:
    # «Mis direcciones»: la edición está en el menú del botón «Abrir acciones» → «Editar» (UI 28-nov-2026)
    if not page.locator("#address_line1").is_visible():
        acciones = page.get_by_role("dialog").last.get_by_role("button", name=re.compile(r"Abrir acciones|Open actions", re.I)).first
        expect(acciones).to_be_visible(timeout=_T())
        editar = page.get_by_role("menuitem", name=re.compile(r"^Edit$|^Editar$", re.I)).or_(
            page.get_by_role("button", name=re.compile(r"^Edit$|^Editar$", re.I))
        ).first
        click_y_verificar(acciones, editar, _T(), que="abrir acciones de la dirección")
        click_y_verificar(editar, page.locator("#address_line1"), _T(), que="editar dirección")
    llenar_campo(page.locator("#address_line1"), linea)
    llenar_campo(page.locator("#address_line2"), linea)
    llenar_campo(page.locator("#reference"), linea)
    casa = page.get_by_text(re.compile(r"^Home$|^Casa$", re.I)).first
    if casa.is_visible():
        casa.click(timeout=_T())
    nota_campo = page.locator("#instructions")
    if nota_campo.is_visible():
        nota_campo.fill(nota, timeout=_T())
    guardar = page.get_by_role("button", name=re.compile(r"Save address|Guardar dirección", re.I)).first
    click_y_verificar_ocultar(guardar, page.locator("#address_line1"), _AP(), que="guardar dirección")
    _confirmar_punto_entrega_en_checkout(page)


def _confirmar_punto_entrega_en_checkout(page: Page) -> None:
    """Tras guardar dirección, pulsar el punto en checkout (grabación 21A/22A: botón value=UUID)."""
    uuid = os.getenv("KW_PUNTO_ENTREGA_VALUE", "").strip()
    if uuid:
        por_uuid = page.locator(f"button[value='{uuid}']").first
        if por_uuid.is_visible():
            por_uuid.click(timeout=_T())
            return
    opcion = page.locator("button[value]").filter(
        has_text=re.compile(r"Casa|Home|KOBE|Toledo", re.I),
    ).first
    if not opcion.is_visible():
        return
    try:
        if opcion.is_checked():
            return
    except Exception:
        pass
    opcion.click(timeout=_T())


def _confirmar_direccion_y_terminos(page: Page) -> None:
    confirmar_dir = page.locator("#checkout-address-confirm")
    if confirmar_dir.is_visible():
        _marcar_toggle_checkout(confirmar_dir)
    terminos = page.locator("#checkout-terms").or_(
        page.get_by_role("checkbox", name=re.compile(r"I have read and accept|He leído y acepto", re.I))
    ).first
    if terminos.is_visible():
        _marcar_toggle_checkout(terminos)


def _confirmar_pickup_y_terminos(page: Page) -> None:
    retiro = page.locator("#checkout-pickup-confirm")
    if retiro.is_visible():
        _marcar_toggle_checkout(retiro)
    terminos = page.locator("#checkout-terms").or_(
        page.get_by_role("checkbox", name=re.compile(r"I have read and accept|He leído y acepto", re.I))
    ).first
    if terminos.is_visible():
        pw_ui.marcar_checkbox(terminos)


def _activar_efectivo_valor(page: Page, *, modo: str = "exacto", monto_cambio: str = "25") -> None:
    cash = page.locator("button[value='cash']").first
    if cash.count() and cash.is_visible():
        cash.click(timeout=_T())
    else:
        _elegir_radio_metodo_pago(page, re.compile(r"Pago en efectivo|Pay in cash|Cash payment", re.I))
    exacto = page.locator("button[aria-label='Pay with exact amount']").or_(
        page.locator("button[value='on'][aria-label*='valor exacto']"),
    ).or_(
        page.get_by_role("switch", name=re.compile(r"Pay with exact amount|Pagar con el valor exacto", re.I))
    ).first
    if modo == "cambio":
        if exacto.is_visible() and exacto.get_attribute("aria-checked") == "true":
            exacto.click(timeout=_T())
        monto = page.locator("#checkout-cash-amount")
        expect(monto).to_be_visible(timeout=_T())
        llenar_campo(monto, monto_cambio)
    else:
        expect(exacto).to_be_visible(timeout=_T())
        if exacto.get_attribute("aria-checked") != "true":
            exacto.click(timeout=_T())
        expect(exacto).to_have_attribute("aria-checked", "true", timeout=_T())


def _pagar_efectivo(page: Page, *, modo: str = "exacto", monto_cambio: str = "25") -> None:
    """Delivery: dirección + efectivo (_me valor exacto, _cc cambio)."""
    _confirmar_direccion_y_terminos(page)
    _activar_efectivo_valor(page, modo=modo, monto_cambio=monto_cambio)


def _pagar_efectivo_pickup(page: Page, *, modo: str = "exacto", monto_cambio: str = "25") -> None:
    """Pickup efectivo: retiro en tienda → efectivo → términos (CSV 14:12 / 14:30)."""
    retiro = page.locator("#checkout-pickup-confirm")
    if retiro.is_visible():
        pw_ui.marcar_checkbox(retiro)
    _activar_efectivo_valor(page, modo=modo, monto_cambio=monto_cambio)
    terminos = page.locator("#checkout-terms").or_(
        page.get_by_role("checkbox", name=re.compile(r"I have read and accept|He leído y acepto", re.I))
    ).first
    if terminos.is_visible():
        pw_ui.marcar_checkbox(terminos)


def _elegir_radio_metodo_pago(page: Page, nombre: re.Pattern[str]) -> None:
    """Métodos de pago: radiogroup Radix («Pago en efectivo» / «Pago con tarjeta»), no button[value=]."""
    radio = page.get_by_role("radio", name=nombre).first
    expect(radio).to_be_visible(timeout=_T())
    if radio.is_checked():
        return
    try:
        radio.check(timeout=_T())
    except Exception:
        radio.click(force=True, timeout=_T())
    expect(radio).to_be_checked(timeout=_T())


def _seleccionar_metodo_tarjeta(page: Page) -> None:
    _elegir_radio_metodo_pago(page, re.compile(r"Pago con tarjeta|Pay with card", re.I))


_CAMPO_TITULAR_NUVEI = "input.name[name='card-holder']"


def _marco_nuvei(page: Page) -> Frame:
    """Overlay Paymentez/Nuvei: formulario dentro de un iframe en la misma pestaña (21A).
    Se busca el frame que contiene el campo del titular (no «el último iframe»: Google Maps también usa iframes).
    Ojo: Locator.content_frame es PROPIEDAD (FrameLocator); llamarla como función daba TypeError."""
    limite = time.time() + ctx.TIMEOUT_NAV / 1000
    while time.time() < limite:
        for marco in page.frames:
            try:
                if marco.locator(_CAMPO_TITULAR_NUVEI).count():
                    expect(marco.locator(_CAMPO_TITULAR_NUVEI).first).to_be_visible(timeout=_AP())
                    return marco
            except PWError:
                continue  # frame que se desprendió mientras se recorría
        page.wait_for_timeout(300)
    raise AssertionError(f"No apareció el formulario de tarjeta Nuvei ({_CAMPO_TITULAR_NUVEI}) en {ctx.TIMEOUT_NAV} ms")


def _mes_nuvei_valor(mes: str) -> str:
    """Las <option> del select usan value 1..12, no 01..12."""
    return str(int(mes))


def _llenar_numero_tarjeta_nuvei(destino: Frame, numero: str) -> None:
    campo = destino.get_by_placeholder(re.compile(r"Número de tarjeta|Card number", re.I)).or_(
        destino.locator(
            "input.card-number, input.number, input[name='number'], input[autocomplete='cc-number']",
        ),
    ).first
    expect(campo).to_be_visible(timeout=_T())
    llenar_campo(campo, numero.strip(), comparar_digitos=True)


def _completar_nuvei(page: Page, tarjeta: dict[str, str], marco: Frame) -> None:
    """Formulario del modal Nuvei (iframe) tras confirmar el pedido (21A)."""
    titular = marco.locator(f"{_CAMPO_TITULAR_NUVEI}:visible").first
    expect(titular).to_be_visible(timeout=ctx.TIMEOUT_NAV)
    llenar_campo(titular, tarjeta["titular"])
    _llenar_numero_tarjeta_nuvei(marco, tarjeta["numero"])
    marco.locator("select.expiry-month").select_option(value=_mes_nuvei_valor(tarjeta["mes"]))
    marco.locator("select.expiry-year").select_option(value=tarjeta["anio"])
    llenar_campo(marco.locator("input.cvc"), tarjeta["cvv"])
    pagar = marco.locator(".btn.payment-button-popup").or_(
        marco.get_by_role("button", name=re.compile(r"^Pagar", re.I)),
    )
    expect(pagar.first).to_be_enabled(timeout=_AP())
    pagar.first.click(timeout=_AP())
    codigo = page.get_by_text(re.compile(r"(?:Order code|Código de pedido):\s*[\d\-]+", re.I)).first
    expect(codigo).to_be_attached(timeout=ctx.TIMEOUT_PEDIDO)


def _pagar_tarjeta(page: Page) -> None:
    _confirmar_direccion_y_terminos(page)
    _seleccionar_metodo_tarjeta(page)


def _pagar_tarjeta_pickup(page: Page, *, tipo_factura: str | None = None) -> None:
    """Pickup 24A/25A: retiro → opcional bill → tarjeta → términos."""
    retiro = page.locator("#checkout-pickup-confirm")
    if retiro.is_visible():
        pw_ui.marcar_checkbox(retiro)
    if tipo_factura == "bill":
        factura = page.locator("button[value='bill']").first
        if factura.is_visible():
            factura.click(timeout=_T())
    _seleccionar_metodo_tarjeta(page)
    terminos = page.locator("#checkout-terms").or_(
        page.get_by_role("checkbox", name=re.compile(r"I have read and accept|He leído y acepto", re.I))
    ).first
    if terminos.is_visible():
        pw_ui.marcar_checkbox(terminos)


def _boton_pagar(page: Page) -> None:
    _mantener_carrito_si_aparece(page)
    pagar = page.get_by_test_id("checkout-pay").or_(
        page.get_by_role("button", name=re.compile(r"^Pagar$|Placing order|Realizar pedido|Pagar ahora", re.I))
    )
    expect(pagar.first).to_be_enabled(timeout=_AP())
    pagar.first.click(timeout=_AP())
    _completar_direccion_si_la_piden(page, pagar.first)


def _completar_direccion_si_la_piden(page: Page, pagar: Locator) -> None:
    """Pagar con dirección guardada sin nota: «Falta dirección de envío: nota de entrega» abre
    «Completa tu dirección» (nota máx. 20 caracteres). Se completa, se guarda y se vuelve a pagar."""
    dialogo = page.get_by_role("dialog", name=re.compile(r"Completa tu direcci[oó]n|Complete your address", re.I))
    try:
        expect(dialogo).to_be_visible(timeout=3_000)
    except AssertionError:
        return
    nota = dialogo.get_by_role("textbox", name=re.compile(r"nota de entrega|delivery note", re.I)).first
    expect(nota).to_be_visible(timeout=_T())
    nota.fill((os.getenv("KW_NOTA_ENTREGA", "").strip() or "KOBE LAB")[:20], timeout=_T())
    guardar = dialogo.get_by_role("button", name=re.compile(r"Guardar direcci[oó]n|Save address", re.I)).first
    guardar.click(timeout=_T())
    expect(dialogo).to_be_hidden(timeout=_AP())
    _mantener_carrito_si_aparece(page)
    expect(pagar).to_be_enabled(timeout=_AP())
    pagar.click(timeout=_AP())


def ejecutar_compra(
    page: Page,
    url: str,
    tracker: RastreadorPasos,
    *,
    buscar_direccion: str,
    punto_entrega: str,
    linea_direccion: str,
    nota_entrega: str,
    producto_alt: str,
    doc_tipo: str | None = None,
    doc_numero: str | None = None,
    opcion_wasabi: str = "NO WASABI NI JENGIBRE",
    pago_efectivo_modo: str = "exacto",
    monto_efectivo_cambio: str = "25",
    facturacion_consumidor: bool = False,
    metodo_pago: str = "efectivo",
) -> None:
    comprador = entorno.datos_invitado()
    doc_tipo_env, doc_num_env = entorno.datos_documento()
    doc_tipo = doc_tipo or doc_tipo_env
    doc_num = doc_numero or doc_num_env

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("PASO_2", "CERRAR POP-UPS (si hay)"):
        n = cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        if n:
            print(f"   Pop-ups cerrados: {n}")

    with tracker.paso("PASO_3", "ACEPTAR COOKIES (si hay)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Sin banner de cookies")

    with tracker.paso("PASO_4", f"DELIVERY Y UBICACIÓN ({buscar_direccion})"):
        seleccionar_ubicacion_delivery(page, buscar_direccion)

    with tracker.paso("PASO_5", "IR AL MENÚ"):
        producto = _ir_al_menu_y_producto(page, producto_alt)

    with tracker.paso("PASO_6", f"ABRIR Y PERSONALIZAR {producto_alt}"):
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(page, opcion_wasabi=opcion_wasabi)
        _agregar_al_carrito(page)

    with tracker.paso("PASO_7", "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    with tracker.paso("PASO_8", "DATOS DEL COMPRADOR"):
        _checkout_datos_comprador(
            page, comprador, doc_tipo, doc_num, facturacion_consumidor=facturacion_consumidor,
        )

    with tracker.paso("PASO_9", f"PUNTO DE ENTREGA ({punto_entrega})"):
        _elegir_punto_entrega(page, punto_entrega)
        _completar_direccion_entrega(page, linea_direccion, nota_entrega)

    if metodo_pago == "tarjeta":
        tarjeta = entorno.datos_tarjeta()
        with tracker.paso("PASO_10", "PAGO CON TARJETA (CHECKOUT + NUVEI)"):
            _pagar_tarjeta(page)
            _boton_pagar(page)
            _completar_nuvei(page, tarjeta, _marco_nuvei(page))
        paso_codigo = "PASO_11"
    else:
        titulo_pago = "PAGO EN EFECTIVO (CAMBIO)" if pago_efectivo_modo == "cambio" else "PAGO EN EFECTIVO (VALOR EXACTO)"
        with tracker.paso("PASO_10", f"{titulo_pago} Y CONFIRMAR PEDIDO"):
            _pagar_efectivo(page, modo=pago_efectivo_modo, monto_cambio=monto_efectivo_cambio)
            _boton_pagar(page)
        paso_codigo = "PASO_11"

    with tracker.paso(paso_codigo, "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_registrado_delivery(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    tracker: RastreadorPasos,
    *,
    fragmento_direccion_cabecera: str,
    fragmento_direccion_lista: str,
    punto_entrega: str,
    linea_direccion: str,
    nota_entrega: str,
    producto_alt: str,
    doc_tipo: str | None = None,
    doc_numero: str | None = None,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    metodo_pago: str = "efectivo",
    pago_efectivo_modo: str = "cambio",
    monto_efectivo_cambio: str = "25",
    facturacion_consumidor: bool = False,
    codigo_cupon: str | None = None,
    codigos_cupon: list[str] | None = None,
    facturacion_predeterminada: bool = False,
    checkout_bill_tarjeta: bool = False,
    fragmento_perfil_factura: str = "",
    fragmento_entrega_bloque: str | None = None,
    modal_entrega_patron: str | None = None,
    personalizar_secciones: bool = False,
    bebida_promo: str = "COCA COLA ORIGINAL 500 ML",
    regalo_tras_primer_cupon: bool = False,
    checkout_predeterminado_doble: bool = False,
    fragmento_factura_checkout: str = "",
    fragmento_entrega_checkout: str = "",
) -> None:
    """05R–12R: login OTP › dirección guardada › cupón(es) › efectivo o tarjeta Nuvei."""
    comprador = entorno.datos_comprador_registrado()
    doc_tipo_env, doc_num_env = entorno.datos_documento()
    doc_tipo = doc_tipo or doc_tipo_env
    doc_num = doc_numero or doc_num_env

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)
        cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        aceptar_cookies(page, timeout=800)

    with tracker.paso("PASO_2", f"LOGIN OTP — USUARIO REGISTRADO ({correo})"):
        asegurar_sesion_registrada(
            page, url, correo, obtener_otp, tracker,
            guardar_sesion=True, ya_en_sitio=True, forzar_login=True,
        )
        expect(page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True)).to_have_count(0, timeout=_T())

    with tracker.paso("PASO_3", f"DOMICILIO › DIRECCIÓN GUARDADA ({fragmento_direccion_cabecera})"):
        seleccionar_direccion_guardada_delivery(
            page,
            fragmento_cabecera=fragmento_direccion_cabecera,
            fragmento_lista=fragmento_direccion_lista,
        )

    with tracker.paso("PASO_4", "IR AL MENÚ"):
        _vaciar_carrito(page)
        producto = _ir_al_menu_y_producto(page, producto_alt)

    with tracker.paso("PASO_5", f"ABRIR Y PERSONALIZAR {producto_alt}"):
        _abrir_producto(page, producto)
        if personalizar_secciones:
            personalizar_30_bocados_promo_secciones(
                page, opcion_wasabi=opcion_wasabi, bebida=bebida_promo,
            )
        else:
            personalizar_30_bocados_promo(
                page, opcion_wasabi=opcion_wasabi, bebida=bebida_promo,
            )
        _agregar_al_carrito(page)

    cupones = list(codigos_cupon or [])
    if codigo_cupon and codigo_cupon not in cupones:
        cupones.insert(0, codigo_cupon)

    if cupones:
        etiqueta_cupones = ", ".join(cupones)
        with tracker.paso("PASO_6", f"APLICAR CUPÓN(ES) EN CARRITO ({etiqueta_cupones})"):
            _aplicar_cupones_en_carrito(
                page, cupones, regalo_tras_primer_cupon=regalo_tras_primer_cupon,
            )
        paso_checkout = "PASO_7"
        paso_datos = "PASO_8"
        paso_entrega = "PASO_9"
        paso_pago = "PASO_10"
        paso_codigo = "PASO_11"
    else:
        paso_checkout = "PASO_6"
        paso_datos = "PASO_7"
        paso_entrega = "PASO_8"
        paso_pago = "PASO_9"
        paso_codigo = "PASO_10"

    with tracker.paso(paso_checkout, "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    if checkout_predeterminado_doble:
        with tracker.paso(paso_datos, "CHECKOUT FACTURA Y ENTREGA (PREDETERMINADO)"):
            _checkout_registrado_predeterminado_doble(
                page,
                fragmento_factura=fragmento_factura_checkout or doc_num,
                fragmento_entrega=fragmento_entrega_checkout or linea_direccion,
            )
        if metodo_pago == "tarjeta":
            tarjeta = entorno.datos_tarjeta()
            with tracker.paso(paso_entrega, "PAGO CON TARJETA (CHECKOUT + NUVEI)"):
                _pagar_tarjeta(page)
                _boton_pagar(page)
                _completar_nuvei(page, tarjeta, _marco_nuvei(page))
        else:
            titulo = (
                "PAGO EN EFECTIVO (CAMBIO)" if pago_efectivo_modo == "cambio"
                else "PAGO EN EFECTIVO (VALOR EXACTO)"
            )
            with tracker.paso(paso_pago, f"{titulo} Y CONFIRMAR PEDIDO"):
                _pagar_efectivo(page, modo=pago_efectivo_modo, monto_cambio=monto_efectivo_cambio)
                _boton_pagar(page)
        with tracker.paso(paso_codigo, "VALIDAR CÓDIGO DE PEDIDO"):
            _validar_codigo_pedido(page, tracker)
        return

    if checkout_bill_tarjeta and metodo_pago == "tarjeta":
        with tracker.paso(paso_datos, "CHECKOUT BILL + DATOS PREDETERMINADOS + ENTREGA"):
            _checkout_registrado_bill_y_entrega(
                page,
                fragmento_perfil_factura=fragmento_perfil_factura,
                punto_entrega=punto_entrega,
                fragmento_entrega_bloque=fragmento_entrega_bloque,
                modal_entrega_patron=modal_entrega_patron,
            )
        tarjeta = entorno.datos_tarjeta()
        with tracker.paso(paso_entrega, "PAGO CON TARJETA (CHECKOUT + NUVEI)"):
            _pagar_tarjeta(page)
            _boton_pagar(page)
            _completar_nuvei(page, tarjeta, _marco_nuvei(page))
        with tracker.paso(paso_codigo, "VALIDAR CÓDIGO DE PEDIDO"):
            _validar_codigo_pedido(page, tracker)
        return

    if facturacion_predeterminada:
        with tracker.paso(
            paso_datos,
            "CHECKOUT REGISTRADO (PREDETERMINADO)"
            if not _checkout_usa_formulario_invitado(page)
            else "DATOS DE FACTURACIÓN (PREDETERMINADO)",
        ):
            if _checkout_usa_formulario_invitado(page):
                _elegir_facturacion_predeterminada_checkout(page, fragmento=punto_entrega)
            else:
                _checkout_registrado_delivery(
                    page,
                    punto_entrega=punto_entrega,
                    linea_direccion=linea_direccion,
                    fragmento_factura=doc_num,
                )
        n = int(paso_datos.replace("PASO_", ""))
        paso_datos_comprador = f"PASO_{n + 1}"
        paso_entrega = f"PASO_{n + 2}"
        paso_pago = f"PASO_{n + 3}"
        paso_codigo = f"PASO_{n + 4}"
    else:
        paso_datos_comprador = paso_datos

    checkout_invitado = _checkout_usa_formulario_invitado(page)
    titulo_datos = (
        "DATOS DEL COMPRADOR (INVITADO)"
        if checkout_invitado
        else "CHECKOUT REGISTRADO (DATOS GUARDADOS)"
    )
    omitir_checkout_registrado = facturacion_predeterminada and not checkout_invitado
    if checkout_invitado or not omitir_checkout_registrado:
        with tracker.paso(paso_datos_comprador, titulo_datos):
            if checkout_invitado:
                _checkout_datos_comprador(
                    page, comprador, doc_tipo, doc_num, facturacion_consumidor=facturacion_consumidor,
                )
            else:
                _checkout_registrado_delivery(
                    page,
                    punto_entrega=punto_entrega,
                    linea_direccion=linea_direccion,
                    fragmento_factura=comprador.get("nombre", "") or doc_num[-4:],
                )

    with tracker.paso(paso_entrega, f"PUNTO DE ENTREGA ({punto_entrega})"):
        if checkout_invitado:
            _elegir_punto_entrega(page, punto_entrega)
            if not facturacion_predeterminada:
                _completar_direccion_entrega(page, linea_direccion, nota_entrega)
            else:
                _confirmar_direccion_y_terminos(page)
        elif not facturacion_predeterminada:
            _confirmar_direccion_y_terminos(page)

    if metodo_pago == "tarjeta":
        tarjeta = entorno.datos_tarjeta()
        with tracker.paso(paso_pago, "PAGO CON TARJETA (CHECKOUT + NUVEI)"):
            _pagar_tarjeta(page)
            _boton_pagar(page)
            _completar_nuvei(page, tarjeta, _marco_nuvei(page))
    else:
        titulo_pago = "PAGO EN EFECTIVO (CAMBIO)" if pago_efectivo_modo == "cambio" else "PAGO EN EFECTIVO (VALOR EXACTO)"
        with tracker.paso(paso_pago, f"{titulo_pago} Y CONFIRMAR PEDIDO"):
            if facturacion_predeterminada and _checkout_usa_formulario_invitado(page):
                _activar_efectivo_valor(page, modo=pago_efectivo_modo, monto_cambio=monto_efectivo_cambio)
            else:
                _pagar_efectivo(page, modo=pago_efectivo_modo, monto_cambio=monto_efectivo_cambio)
            _boton_pagar(page)

    with tracker.paso(paso_codigo, "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_registrado_delivery_efectivo(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    tracker: RastreadorPasos,
    **kwargs,
) -> None:
    """Alias 05R → ejecutar_compra_registrado_delivery (efectivo)."""
    ejecutar_compra_registrado_delivery(
        page, url, correo, obtener_otp, tracker, metodo_pago="efectivo", **kwargs,
    )


def _validar_codigo_pedido(page: Page, tracker: RastreadorPasos) -> None:
    """Hasta TIMEOUT_PEDIDO; CSV 8:40: «Código de pedido: …» o encabezado «Orden: ord-SANDBOX-…»."""
    codigo = page.get_by_text(re.compile(r"(?:Order code|Código de pedido):\s*[\d\-]+", re.I)).first
    orden = page.get_by_role("heading", name=re.compile(r"^Orden:\s*ord-", re.I))
    error_pedido = page.get_by_text(
        re.compile(r"Algo sali[oó] mal al colocar|something went wrong.*order", re.I),
    ).first
    limite = time.time() + ctx.TIMEOUT_PEDIDO / 1000
    while time.time() < limite:
        if error_pedido.count() and error_pedido.is_visible():
            raise AssertionError(
                f"El pedido no se completó: {(error_pedido.inner_text(timeout=_T()) or '')[:200]}",
            )
        if codigo.count():
            expect(codigo).to_be_attached(timeout=_T())
            return
        if orden.count() and orden.first.is_visible():
            return
        page.wait_for_timeout(400)
    if orden.count():
        expect(orden.first).to_be_visible(timeout=_T())
        return
    expect(codigo).to_be_attached(timeout=_T())
    resumen = codigo.locator(
        "xpath=ancestor::*[.//*[normalize-space()='Resumen' or normalize-space()='Summary']][1]"
    )
    total = resumen.get_by_text(re.compile(r"^(Total|Total a pagar)$", re.I)).last
    resumen.evaluate("""el => {
        const r = el.getBoundingClientRect(), cabecera = 170;
        const arriba = Math.max(cabecera, (innerHeight - r.height) / 2);
        window.scrollBy(0, r.top - arriba);
    }""")
    expect(codigo).to_be_in_viewport(timeout=_T())
    expect(total).to_be_in_viewport(timeout=_T())
    codigo.evaluate("el => { el.style.outline = '3px solid #FF3B30'; el.style.outlineOffset = '2px'; }")
    texto = codigo.inner_text(timeout=_T()).strip()
    numero = re.search(r"[\d\-]+\s*$", texto).group(0).strip()
    tracker.datos["Código de pedido"] = numero
    print(f"   Código visible en pantalla: {texto}")


def ejecutar_compra_pickup_a_delivery(
    page: Page,
    url: str,
    tracker: RastreadorPasos,
    *,
    nombre_tienda_pickup: str,
    buscar_direccion: str,
    busqueda_tienda_pickup: str | None = None,
    punto_entrega: str,
    linea_direccion: str,
    nota_entrega: str,
    producto_alt: str,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    metodo_pago: str = "tarjeta",
) -> None:
    """22A: Pide y Retira → carrito → cambio a Domicilio (vaciar) → recomprar → tarjeta Nuvei."""
    comprador = entorno.datos_invitado()
    doc_tipo, doc_num = entorno.datos_documento()

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("PASO_2", "CERRAR POP-UPS (si hay)"):
        n = cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        if n:
            print(f"   Pop-ups cerrados: {n}")

    with tracker.paso("PASO_3", "ACEPTAR COOKIES (si hay)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Sin banner de cookies")

    with tracker.paso("PASO_4", f"PIDE Y RETIRA › TIENDA ({nombre_tienda_pickup})"):
        busqueda_tienda = (busqueda_tienda_pickup or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB")).strip()
        seleccionar_tienda_pickup(page, nombre_tienda_pickup, busqueda=busqueda_tienda)

    with tracker.paso("PASO_5", f"PRIMER CARRITO EN PICKUP ({producto_alt})"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(page, opcion_wasabi=opcion_wasabi)
        _agregar_al_carrito(page)

    with tracker.paso("PASO_6", "CAMBIAR A DELIVERY (VACIAR CARRITO)"):
        cambiar_pickup_a_delivery_vaciar_carrito(page)

    with tracker.paso("PASO_7", f"UBICACIÓN DELIVERY ({buscar_direccion})"):
        seleccionar_ubicacion_delivery(page, buscar_direccion, tras_cambio_desde_pickup=True)

    with tracker.paso("PASO_8", f"SEGUNDO CARRITO ({producto_alt})"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(page, opcion_wasabi=opcion_wasabi)
        _agregar_al_carrito(page)

    with tracker.paso("PASO_9", "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    with tracker.paso("PASO_10", "DATOS DEL COMPRADOR"):
        _checkout_datos_comprador(page, comprador, doc_tipo, doc_num)

    with tracker.paso("PASO_11", f"PUNTO DE ENTREGA ({punto_entrega})"):
        _elegir_punto_entrega(page, punto_entrega)
        _completar_direccion_entrega(page, linea_direccion, nota_entrega)

    if metodo_pago == "tarjeta":
        tarjeta = entorno.datos_tarjeta()
        with tracker.paso("PASO_12", "PAGO CON TARJETA (CHECKOUT + NUVEI)"):
            _pagar_tarjeta(page)
            _boton_pagar(page)
            _completar_nuvei(page, tarjeta, _marco_nuvei(page))
        paso_codigo = "PASO_13"
    else:
        raise RuntimeError("22A solo implementa pago con tarjeta (grabación CSV)")

    with tracker.paso(paso_codigo, "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_pickup_efectivo(
    page: Page,
    url: str,
    tracker: RastreadorPasos,
    *,
    nombre_tienda_pickup: str,
    busqueda_tienda_pickup: str | None = None,
    producto_alt: str,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    opcion_salsa: str = "SOLO SALSA SOYA",
    bebida: str = "SPRITE 500 ML",
    pago_efectivo_modo: str = "exacto",
    monto_efectivo_cambio: str = "25",
    facturacion_consumidor: bool = True,
    doc_tipo: str | None = None,
    doc_numero: str | None = None,
) -> None:
    """23A: pickup › checkout › efectivo con cambio (#checkout-cash-amount)."""
    comprador = entorno.datos_invitado()
    doc_tipo_env, doc_num_env = entorno.datos_documento()
    doc_tipo = doc_tipo or doc_tipo_env
    doc_num = doc_numero or doc_num_env

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("PASO_2", "CERRAR POP-UPS (si hay)"):
        n = cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        if n:
            print(f"   Pop-ups cerrados: {n}")

    with tracker.paso("PASO_3", "ACEPTAR COOKIES (si hay)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Sin banner de cookies")

    with tracker.paso("PASO_4", f"PIDE Y RETIRA › TIENDA ({nombre_tienda_pickup})"):
        busqueda_tienda = (busqueda_tienda_pickup or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB")).strip()
        seleccionar_tienda_pickup(page, nombre_tienda_pickup, busqueda=busqueda_tienda)

    with tracker.paso("PASO_5", f"MENÚ Y {producto_alt}"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(
            page, opcion_wasabi=opcion_wasabi, opcion_salsa=opcion_salsa, bebida=bebida,
        )
        _agregar_al_carrito(page)

    with tracker.paso("PASO_6", "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    paso7 = "DATOS DEL COMPRADOR (CONSUMIDOR FINAL)" if facturacion_consumidor else "DATOS DEL COMPRADOR"
    with tracker.paso("PASO_7", paso7):
        _checkout_datos_comprador(
            page, comprador, doc_tipo, doc_num, facturacion_consumidor=facturacion_consumidor,
        )

    titulo_pago = "PAGO EN EFECTIVO (CAMBIO)" if pago_efectivo_modo == "cambio" else "PAGO EN EFECTIVO (VALOR EXACTO)"
    with tracker.paso("PASO_8", f"{titulo_pago} PICKUP Y CONFIRMAR PEDIDO"):
        _pagar_efectivo_pickup(page, modo=pago_efectivo_modo, monto_cambio=monto_efectivo_cambio)
        _boton_pagar(page)

    with tracker.paso("PASO_9", "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_registrado_pickup_efectivo(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    tracker: RastreadorPasos,
    *,
    nombre_tienda_pickup: str,
    busqueda_tienda_pickup: str | None = None,
    producto_alt: str,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    opcion_salsa: str = "NO SALSAS",
    bebida: str = "COCA COLA ORIGINAL 500 ML",
    pago_efectivo_modo: str = "exacto",
    monto_efectivo_cambio: str = "25",
    fragmento_perfil_factura: str = "",
    fragmento_doc_factura: str = "",
) -> None:
    """13R: login › pickup KOBE_LAB › facturación guardada › efectivo (ME/CC)."""
    doc_tipo_env, doc_num_env = entorno.datos_documento()
    datos = entorno.datos_comprador_registrado()
    perfil = fragmento_perfil_factura.strip() or f"{datos['nombre']} {datos['apellido']}"
    fragmento_doc = fragmento_doc_factura.strip() or doc_num_env

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)
        cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        aceptar_cookies(page, timeout=800)

    with tracker.paso("PASO_2", f"LOGIN OTP — USUARIO REGISTRADO ({correo})"):
        asegurar_sesion_registrada(
            page, url, correo, obtener_otp, tracker,
            guardar_sesion=True, ya_en_sitio=True, forzar_login=True,
        )
        expect(page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True)).to_have_count(0, timeout=_T())

    with tracker.paso("PASO_3", f"PIDE Y RETIRA › TIENDA ({nombre_tienda_pickup})"):
        busqueda_tienda = (busqueda_tienda_pickup or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB")).strip()
        seleccionar_tienda_pickup(page, nombre_tienda_pickup, busqueda=busqueda_tienda)

    with tracker.paso("PASO_4", f"MENÚ Y {producto_alt}"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(
            page, opcion_wasabi=opcion_wasabi, opcion_salsa=opcion_salsa, bebida=bebida,
        )
        _agregar_al_carrito(page)

    with tracker.paso("PASO_5", "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    with tracker.paso("PASO_6", f"DATOS DE FACTURACIÓN GUARDADOS ({perfil})"):
        _checkout_pickup_facturacion_guardada(
            page, fragmento_perfil=perfil, fragmento_doc=fragmento_doc,
        )

    titulo_pago = "PAGO EN EFECTIVO (CAMBIO)" if pago_efectivo_modo == "cambio" else "PAGO EN EFECTIVO (VALOR EXACTO)"
    with tracker.paso("PASO_7", f"{titulo_pago} PICKUP Y CONFIRMAR PEDIDO"):
        _pagar_efectivo_pickup(page, modo=pago_efectivo_modo, monto_cambio=monto_efectivo_cambio)
        _boton_pagar(page)

    with tracker.paso("PASO_8", "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_registrado_pickup_tarjeta(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    tracker: RastreadorPasos,
    *,
    nombre_tienda_pickup: str,
    busqueda_tienda_pickup: str | None = None,
    producto_alt: str,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    opcion_salsa: str = "SOYA Y ANGUILA",
    bebida: str = "COCA COLA ORIGINAL 500 ML",
    codigo_cupon: str | None = None,
    regalo_tras_cupon: bool = False,
    checkout_pickup_consumidor: bool = True,
) -> None:
    """14R–17R: login › pickup › (cupón + regalo) › checkout › tarjeta Nuvei."""
    tarjeta = entorno.datos_tarjeta()

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)
        cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        aceptar_cookies(page, timeout=800)

    with tracker.paso("PASO_2", f"LOGIN OTP — USUARIO REGISTRADO ({correo})"):
        asegurar_sesion_registrada(
            page, url, correo, obtener_otp, tracker,
            guardar_sesion=True, ya_en_sitio=True, forzar_login=True,
        )
        expect(page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True)).to_have_count(0, timeout=_T())

    with tracker.paso("PASO_3", f"PIDE Y RETIRA › TIENDA ({nombre_tienda_pickup})"):
        busqueda_tienda = (busqueda_tienda_pickup or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB")).strip()
        seleccionar_tienda_pickup(page, nombre_tienda_pickup, busqueda=busqueda_tienda)

    with tracker.paso("PASO_4", f"MENÚ Y {producto_alt}"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(
            page, opcion_wasabi=opcion_wasabi, opcion_salsa=opcion_salsa, bebida=bebida,
        )
        _agregar_al_carrito(page)

    if codigo_cupon:
        with tracker.paso("PASO_5", f"APLICAR CUPÓN EN CARRITO ({codigo_cupon})"):
            ver_carrito = page.get_by_role("button", name=re.compile(r"Ver carrito|View cart", re.I)).first
            if ver_carrito.is_visible():
                ver_carrito.click(timeout=_T())
            _aplicar_cupon_en_carrito(page, codigo_cupon)
            if regalo_tras_cupon:
                _agregar_regalo_cupon_en_carrito(page)
        paso_checkout = "PASO_6"
        paso_datos = "PASO_7"
        paso_pago = "PASO_8"
        paso_codigo = "PASO_9"
    else:
        paso_checkout = "PASO_5"
        paso_datos = "PASO_6"
        paso_pago = "PASO_7"
        paso_codigo = "PASO_8"

    with tracker.paso(paso_checkout, "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    titulo_datos = (
        "CONSUMIDOR FINAL + RETIRO EN TIENDA"
        if checkout_pickup_consumidor
        else "CONFIRMAR RETIRO Y PUNTO EN TIENDA"
    )
    with tracker.paso(paso_datos, titulo_datos):
        if checkout_pickup_consumidor:
            _checkout_pickup_registrado_consumidor(page)
        else:
            _checkout_pickup_retiro_y_punto(page)

    with tracker.paso(paso_pago, "PAGO CON TARJETA (PICKUP + NUVEI)"):
        _pagar_tarjeta_pickup(page)
        _boton_pagar(page)
        _completar_nuvei(page, tarjeta, _marco_nuvei(page))

    with tracker.paso(paso_codigo, "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_pickup_tarjeta(
    page: Page,
    url: str,
    tracker: RastreadorPasos,
    *,
    nombre_tienda_pickup: str,
    busqueda_tienda_pickup: str | None = None,
    producto_alt: str,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    opcion_salsa: str = "SOYA Y ANGUILA",
    bebida: str = "COCA COLA ORIGINAL 500 ML",
    facturacion_consumidor: bool = True,
    doc_tipo: str | None = None,
    doc_numero: str | None = None,
) -> None:
    """24A: pickup › consumidor final › tarjeta Nuvei (#checkout-pickup-confirm)."""
    comprador = entorno.datos_invitado()
    doc_tipo_env, doc_num_env = entorno.datos_documento()
    doc_tipo = doc_tipo or doc_tipo_env
    doc_num = doc_numero or doc_num_env
    tarjeta = entorno.datos_tarjeta()

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("PASO_2", "CERRAR POP-UPS (si hay)"):
        n = cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        if n:
            print(f"   Pop-ups cerrados: {n}")

    with tracker.paso("PASO_3", "ACEPTAR COOKIES (si hay)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Sin banner de cookies")

    with tracker.paso("PASO_4", f"PIDE Y RETIRA › TIENDA ({nombre_tienda_pickup})"):
        busqueda_tienda = (busqueda_tienda_pickup or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB")).strip()
        seleccionar_tienda_pickup(page, nombre_tienda_pickup, busqueda=busqueda_tienda)

    with tracker.paso("PASO_5", f"MENÚ Y {producto_alt}"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(
            page, opcion_wasabi=opcion_wasabi, opcion_salsa=opcion_salsa, bebida=bebida,
        )
        _agregar_al_carrito(page)

    with tracker.paso("PASO_6", "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    paso7 = "DATOS DEL COMPRADOR (CONSUMIDOR FINAL)" if facturacion_consumidor else "DATOS DEL COMPRADOR"
    with tracker.paso("PASO_7", paso7):
        _checkout_datos_comprador(
            page, comprador, doc_tipo, doc_num, facturacion_consumidor=facturacion_consumidor,
        )

    with tracker.paso("PASO_8", "PAGO CON TARJETA (PICKUP + NUVEI)"):
        _pagar_tarjeta_pickup(page)
        _boton_pagar(page)
        _completar_nuvei(page, tarjeta, _marco_nuvei(page))

    with tracker.paso("PASO_9", "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)


def ejecutar_compra_delivery_a_pickup_tarjeta(
    page: Page,
    url: str,
    tracker: RastreadorPasos,
    *,
    buscar_direccion: str,
    nombre_tienda_pickup: str,
    busqueda_tienda_pickup: str | None = None,
    producto_alt: str,
    opcion_wasabi: str = "WASABI Y JENGIBRE",
    opcion_salsa: str = "SOYA Y ANGUILA",
    bebida: str = "COCA COLA ORIGINAL 500 ML",
    facturacion_consumidor: bool = True,
    tipo_factura_pago: str | None = "bill",
) -> None:
    """25A: Domicilio › carrito › cambio a pickup (vaciar) › tienda › recomprar › tarjeta Nuvei."""
    comprador = entorno.datos_invitado()
    doc_tipo, doc_num = entorno.datos_documento()
    tarjeta = entorno.datos_tarjeta()

    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)

    with tracker.paso("PASO_2", "CERRAR POP-UPS (si hay)"):
        n = cerrar_modales_iniciales(
            page, timeout=_T(), espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800), espera_siguiente=400,
        )
        if n:
            print(f"   Pop-ups cerrados: {n}")

    with tracker.paso("PASO_3", "ACEPTAR COOKIES (si hay)"):
        if not aceptar_cookies(page, timeout=800):
            print("   Sin banner de cookies")

    with tracker.paso("PASO_4", f"DOMICILIO Y UBICACIÓN ({buscar_direccion})"):
        seleccionar_ubicacion_delivery(page, buscar_direccion)

    with tracker.paso("PASO_5", f"PRIMER CARRITO EN DELIVERY ({producto_alt})"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(
            page, opcion_wasabi=opcion_wasabi, opcion_salsa=opcion_salsa, bebida=bebida,
        )
        _agregar_al_carrito(page)

    with tracker.paso("PASO_6", "CAMBIAR A PICKUP (VACIAR CARRITO)"):
        cambiar_delivery_a_pickup_vaciar_carrito(page)

    with tracker.paso("PASO_7", f"TIENDA PICKUP ({nombre_tienda_pickup})"):
        busqueda_tienda = (busqueda_tienda_pickup or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB")).strip()
        seleccionar_tienda_pickup(page, nombre_tienda_pickup, busqueda=busqueda_tienda)

    with tracker.paso("PASO_8", f"SEGUNDO CARRITO ({producto_alt})"):
        producto = _ir_al_menu_y_producto(page, producto_alt)
        _abrir_producto(page, producto)
        personalizar_30_bocados_promo(
            page, opcion_wasabi=opcion_wasabi, opcion_salsa=opcion_salsa, bebida=bebida,
        )
        _agregar_al_carrito(page)

    with tracker.paso("PASO_9", "CARRITO Y CHECKOUT"):
        _ir_a_checkout(page)

    paso10 = "DATOS DEL COMPRADOR (CONSUMIDOR FINAL)" if facturacion_consumidor else "DATOS DEL COMPRADOR"
    with tracker.paso("PASO_10", paso10):
        _checkout_datos_comprador(
            page, comprador, doc_tipo, doc_num, facturacion_consumidor=facturacion_consumidor,
        )

    with tracker.paso("PASO_11", "PAGO CON TARJETA (PICKUP + NUVEI)"):
        _pagar_tarjeta_pickup(page, tipo_factura=tipo_factura_pago)
        _boton_pagar(page)
        _completar_nuvei(page, tarjeta, _marco_nuvei(page))

    with tracker.paso("PASO_12", "VALIDAR CÓDIGO DE PEDIDO"):
        _validar_codigo_pedido(page, tracker)
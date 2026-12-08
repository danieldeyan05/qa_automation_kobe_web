"""Perfil › datos de facturación: crear, editar y eliminar (03R; CSV 28-nov-2026 16:12)."""
import re

from playwright.sync_api import Locator, Page, expect

from r_flujos import ctx, pw_ui
from r_flujos.ctx import ProveedorOTP
from r_flujos.login_auth_flow import asegurar_sesion_registrada
from r_flujos.reporte import RastreadorPasos

click_y_verificar = pw_ui.click_y_verificar
click_y_verificar_ocultar = pw_ui.click_y_verificar_ocultar
llenar_campo = pw_ui.llenar_campo
cerrar_modales_iniciales = pw_ui.cerrar_modales_iniciales
aceptar_cookies = pw_ui.aceptar_cookies

_T = lambda: ctx.TIMEOUT_CORTO
_AP = lambda: min(ctx.TIMEOUT_NAV, 12_000)

_TIPO_DOC_UI = {
    "Cédula": "Cédula de identidad",
    "RUC": "RUC",
}


def _etiqueta_tipo_doc(tipo_env: str) -> str:
    return _TIPO_DOC_UI.get(tipo_env, tipo_env)


def _dialogo_facturacion(page: Page):
    return page.get_by_role("dialog").filter(has=page.locator("#tax_id")).last


def _elegir_tipo_documento_factura(page: Page, dialogo, tipo_env: str) -> None:
    etiqueta = _etiqueta_tipo_doc(tipo_env)
    combo = dialogo.get_by_role("combobox").first
    if combo.count() and combo.is_visible():
        combo.click(timeout=_T())
        page.get_by_role("option", name=etiqueta, exact=True).click(timeout=_T())
        return
    dialogo.get_by_text(etiqueta, exact=True).first.click(timeout=_T())


def _elegir_tienda_factura(dialogo, tienda: str) -> None:
    patron = re.compile(re.escape(tienda), re.I)
    # select_option(label=) solo acepta TEXTO EXACTO (con un regex daba «ValidationError: options[0].label:
    # expected string, got object»): se busca la opción que coincide y se selecciona por su texto. El diálogo tiene
    # varios selectores (tipo de documento, tienda…): se revisan todos y se usa el que contiene la tienda.
    selects = dialogo.locator("select")
    for i in range(selects.count()):
        etiquetas = [t.strip() for t in selects.nth(i).locator("option").all_inner_texts()]
        etiqueta = next((t for t in etiquetas if patron.search(t)), None)
        if etiqueta is not None:
            selects.nth(i).select_option(label=etiqueta)
            return
    # Sin <select> con esa tienda: combobox de Radix (el último del diálogo)
    combo = dialogo.get_by_role("combobox").last
    combo.click(timeout=_T())
    opcion = dialogo.page.get_by_role("option", name=patron).first
    expect(opcion).to_be_visible(timeout=_T())
    opcion.click(timeout=_T())


def _llenar_formulario_factura(dialogo, datos: dict[str, str]) -> None:
    page = dialogo.page
    _elegir_tipo_documento_factura(page, dialogo, datos["doc_tipo"])
    llenar_campo(dialogo.locator("#tax_id"), datos["doc_numero"])
    llenar_campo(dialogo.locator("#legal_name"), datos["nombre_legal"])
    llenar_campo(dialogo.locator("#email"), datos["correo"])
    # Solo el campo del teléfono: antes el patrón «tel|número» también coincidía con «Número de documento»
    # (que está antes en el DOM) y el teléfono pisaba la cédula (fallo 28-nov: «debe tener 10 caracteres»).
    telefono = dialogo.get_by_role("textbox", name=re.compile(r"tel[eé]fono|phone", re.I)).first
    if not telefono.count():
        telefono = dialogo.locator("input[type='tel']").first
    llenar_campo(telefono, datos["telefono"], comparar_digitos=True)
    interruptor = dialogo.get_by_role("switch").first
    if interruptor.count() and interruptor.get_attribute("aria-checked") != "true":
        interruptor.click(timeout=_T())
    _elegir_tienda_factura(dialogo, datos["tienda"])
    preferido = dialogo.locator("#preferred")
    if preferido.count() and preferido.get_attribute("aria-checked") != "true":
        preferido.click(timeout=_T())


def _guardar_factura(dialogo) -> None:
    guardar = dialogo.get_by_role("button", name="Guardar datos de facturación", exact=True)
    click_y_verificar_ocultar(guardar, dialogo, _AP(), que="guardar datos de facturación")


def _tarjeta_facturacion(page: Page, *, nombre: str, doc: str) -> Locator:
    """Fila de facturación (UI 28-nov: menú «Abrir acciones», sin «Editar» visible en la tarjeta)."""
    return page.locator("section, article, li, div").filter(
        has_text=re.compile(re.escape(nombre), re.I),
    ).filter(has_text=re.compile(re.escape(doc))).filter(
        has=page.get_by_role("button", name=re.compile(r"Abrir acciones|Open actions", re.I)),
    ).first


def _menu_accion_facturacion(page: Page, tarjeta, etiqueta: str) -> None:
    acciones = tarjeta.get_by_role("button", name=re.compile(r"Abrir acciones|Open actions", re.I)).first
    expect(acciones).to_be_visible(timeout=_T())
    acciones.click(timeout=_T())
    opcion = page.get_by_role("menuitem", name=re.compile(rf"^{re.escape(etiqueta)}$", re.I)).or_(
        page.get_by_role("button", name=re.compile(rf"^{re.escape(etiqueta)}$", re.I)),
    ).first
    expect(opcion).to_be_visible(timeout=_T())
    opcion.click(timeout=_T())


def ejecutar_gestion_datos_facturacion(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    datos: dict[str, str],
    tracker: RastreadorPasos,
) -> None:
    """Usuario registrado › crear › editar › eliminar registro de facturación (CSV 16:12)."""
    with tracker.paso("PASO_1", f"ABRIR SITIO ({url})"):
        page.goto(url.rstrip("/") + "/", wait_until="domcontentloaded", timeout=ctx.TIMEOUT_NAV)
        cerrar_modales_iniciales(
            page,
            timeout=_T(),
            espera_primer_modal=min(ctx.ESPERA_PRIMER_MODAL, 800),
            espera_siguiente=min(ctx.ESPERA_SIGUIENTE_MODAL, 400),
        )
        aceptar_cookies(page, timeout=800)

    with tracker.paso("PASO_2", f"LOGIN OTP — USUARIO REGISTRADO ({correo})"):
        asegurar_sesion_registrada(
            page,
            url,
            correo,
            obtener_otp,
            tracker,
            guardar_sesion=True,
            ya_en_sitio=True,
            forzar_login=True,
        )
        expect(page.get_by_role("link", name="Ingresar", exact=True).filter(visible=True)).to_have_count(0, timeout=_T())

    enlace_perfil = page.get_by_role("link", name="Perfil", exact=True).filter(visible=True)
    with tracker.paso("PASO_3", "PERFIL › DATOS DE FACTURACIÓN"):
        click_y_verificar(enlace_perfil.first, page.get_by_role("navigation").first, _AP())
        link_fact = page.get_by_role("link", name=re.compile(r"Datos de facturaci[oó]n", re.I))
        agregar = page.get_by_role("button", name="Agregar datos de facturación", exact=True)
        click_y_verificar(link_fact.first, agregar, _AP())

    doc = datos["doc_numero"]
    nombre = datos["nombre_legal"]
    tarjeta = _tarjeta_facturacion(page, nombre=nombre, doc=doc)
    with tracker.paso("PASO_4", f"CREAR REGISTRO ({doc} / {nombre})"):
        if tarjeta.count() and tarjeta.is_visible():
            print(f"   Ya existe «{nombre}» ({doc}); se continúa con editar/eliminar")
        else:
            page.get_by_role("button", name="Agregar datos de facturación", exact=True).click(timeout=_T())
            dialogo = _dialogo_facturacion(page)
            expect(dialogo).to_be_visible(timeout=_T())
            _llenar_formulario_factura(dialogo, datos)
            _guardar_factura(dialogo)
        expect(_tarjeta_facturacion(page, nombre=nombre, doc=doc)).to_be_visible(timeout=_AP())

    nombre_editado = datos["nombre_legal_editado"]
    with tracker.paso("PASO_5", f"EDITAR NOMBRE LEGAL → {nombre_editado}"):
        tarjeta = _tarjeta_facturacion(page, nombre=nombre, doc=doc)
        _menu_accion_facturacion(page, tarjeta, "Editar")
        dialogo = _dialogo_facturacion(page)
        expect(dialogo).to_be_visible(timeout=_T())
        llenar_campo(dialogo.locator("#legal_name"), nombre_editado)
        _guardar_factura(dialogo)
        expect(_tarjeta_facturacion(page, nombre=nombre_editado, doc=doc)).to_be_visible(timeout=_AP())

    with tracker.paso("PASO_6", "ELIMINAR REGISTRO"):
        tarjeta = _tarjeta_facturacion(page, nombre=nombre_editado, doc=doc)
        _menu_accion_facturacion(page, tarjeta, "Eliminar")
        dialogo = page.get_by_role("dialog").last
        confirmar = dialogo.get_by_role("button", name=re.compile(r"^Eliminar|Eliminando", re.I))
        click_y_verificar_ocultar(confirmar.first, dialogo, _AP(), que="confirmar eliminación")

    with tracker.paso("PASO_7", "VALIDAR REGISTRO ELIMINADO"):
        expect(_tarjeta_facturacion(page, nombre=nombre_editado, doc=doc)).to_have_count(0, timeout=_AP())
        print(f"   Datos de facturación eliminados (doc {datos['doc_numero']})")
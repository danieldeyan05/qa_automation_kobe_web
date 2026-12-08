"""Perfil › dirección de entrega: crear, editar y eliminar (04R; CSV 29-nov-2026 12:57)."""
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

# Direcciones ya guardadas en la cuenta (p. ej. KOBE LAB): no editar ni eliminar en 04R.
_FRAGMENTOS_DIRECCION_PROTEGIDA = re.compile(
    r"KOBE\s*LAB|TEST\s*QA\s*DIRECCION",
    re.I,
)
_RE_ACCIONES = re.compile(r"Abrir acciones|Open actions", re.I)
_RE_AGREGAR = re.compile(r"^Agregar nueva direcci[oó]n$|^Add new address$", re.I)
_RE_GUARDAR = re.compile(r"^Guardar direcci[oó]n$|^Save address$", re.I)
_RE_EDITAR = re.compile(r"^Editar$|^Edit$", re.I)
_RE_ELIMINAR = re.compile(r"^Eliminar$|^Delete$|^Eliminando|^Deleting", re.I)
_RE_PREDETERMINADA = re.compile(r"Predeterminad|\(Default\)", re.I)
_RE_OTROS = re.compile(r"^Otros$|^Other$", re.I)
_RE_DIALOGO_BUSCAR = re.compile(r"Direcci[oó]n de entrega|Delivery address", re.I)
_RE_DIALOGO_COMPLETA = re.compile(r"Completa tu direcci[oó]n|Complete your address", re.I)


def _dialogo_buscar_direccion(page: Page) -> Locator:
    return page.get_by_role("dialog", name=_RE_DIALOGO_BUSCAR).last


def _formulario_tiene_campos_direccion(form) -> bool:
    if form.locator("#address_line1").is_visible():
        return True
    calle = form.get_by_role("textbox", name=re.compile(r"Calle primaria|Primary street|Main street", re.I)).first
    return calle.count() > 0 and calle.is_visible()


def _formulario_direccion(page: Page) -> Locator:
    """Diálogo de búsqueda o «Completa tu dirección» (campos por id o por etiqueta)."""
    for i in range(page.get_by_role("dialog").filter(visible=True).count()):
        dialogo = page.get_by_role("dialog").filter(visible=True).nth(i)
        if _formulario_tiene_campos_direccion(dialogo):
            return dialogo
        if _campo_buscar_direccion(dialogo).count():
            return dialogo
    raiz = page.locator("form").filter(has=page.locator("#address_line1")).last
    return raiz if raiz.count() else page


def _campo_linea1(form) -> Locator:
    if form.locator("#address_line1").count():
        return form.locator("#address_line1")
    return form.get_by_role("textbox", name=re.compile(r"Calle primaria|Primary street|Main street", re.I)).first


def _campo_linea2(form) -> Locator:
    if form.locator("#address_line2").count():
        return form.locator("#address_line2")
    return form.get_by_role("textbox", name=re.compile(r"Calle secundaria|Secondary street|Cross street", re.I)).first


def _campo_referencia(form) -> Locator:
    if form.locator("#reference").count():
        return form.locator("#reference")
    return form.get_by_role("textbox", name=re.compile(r"^Referencia$|^Reference$", re.I)).first


def _campo_nota(form) -> Locator:
    if form.locator("#instructions").count():
        return form.locator("#instructions")
    return form.get_by_role(
        "textbox",
        name=re.compile(r"nota de entrega|delivery note", re.I),
    ).first


def _esperar_campos_direccion(page: Page) -> Locator:
    completa = page.get_by_role("dialog", name=_RE_DIALOGO_COMPLETA).last
    if completa.count():
        expect(completa).to_be_visible(timeout=_AP())
        expect(_campo_linea1(completa)).to_be_visible(timeout=_AP())
        return completa
    legacy = page.get_by_role("dialog").filter(has=page.locator("#address_line1")).last
    expect(legacy).to_be_visible(timeout=_AP())
    return legacy


def _campo_buscar_direccion(form) -> Locator:
    return form.get_by_placeholder(re.compile(r"Busca una direcci[oó]n", re.I)).or_(
        form.get_by_role("combobox", name=re.compile(r"Buscar direcci[oó]n|Busca una direcci[oó]n", re.I)),
    ).or_(form.locator("input[data-slot='input']")).first


def _buscar_en_mapa(page: Page, form, busqueda: str) -> None:
    if _formulario_tiene_campos_direccion(form):
        return
    buscar = _campo_buscar_direccion(form)
    expect(buscar).to_be_visible(timeout=_AP())
    buscar.click(timeout=_T())
    buscar.fill(busqueda, timeout=_AP())
    buscar.press("ArrowDown", timeout=_T())
    partes = [p.strip() for p in re.split(r"[,|]", busqueda) if p.strip()]
    fragmento = max(partes, key=len) if partes else busqueda.strip()
    sugerencia = page.get_by_role("option").filter(has_text=re.compile(re.escape(fragmento), re.I)).first
    if not sugerencia.count():
        sugerencia = page.get_by_role("option").filter(
            has_text=re.compile(r"Francisco Salazar|Kobe|KOBE|Quito", re.I),
        ).first
    expect(sugerencia).to_be_visible(timeout=_AP())
    sugerencia.click(timeout=_T())
    form = _esperar_campos_direccion(page)
    expect(_campo_linea1(form)).to_be_visible(timeout=_AP())


def _desmarcar_predeterminada(form) -> None:
    preferido = form.locator("#preferred")
    if preferido.count():
        if preferido.get_attribute("aria-checked") == "true":
            preferido.click(timeout=_T())
            expect(preferido).to_have_attribute("aria-checked", "false", timeout=_T())
        return
    pred = form.get_by_role("checkbox", name=re.compile(r"predeterminad|default", re.I)).first
    if pred.count():
        pw_ui.desmarcar_checkbox(pred)


def _tarjeta_muestra_predeterminada(tarjeta: Locator) -> bool:
    try:
        texto = tarjeta.inner_text(timeout=_T()) or ""
    except Exception:
        return False
    return bool(_RE_PREDETERMINADA.search(texto))


def _lista_tarjetas_direccion(page: Page) -> Locator:
    """Cada fila es el ancestro del botón «Abrir acciones» que también contiene el radio.

    La UI de nov-2026 ya no marca la fila como section.rounded-2xl.bg-card.p-6.
    """
    botones = page.get_by_role("button", name=_RE_ACCIONES)
    con_radio = botones.locator("xpath=ancestor::*[.//*[@role='radio']][1]")
    if con_radio.count():
        return con_radio
    return botones.locator("xpath=ancestor::*[1]")


def _tarjetas_con_texto(page: Page, texto: str) -> Locator:
    """Tarjetas del scrib por el texto creado o editado. Excluye KOBE LAB y similares."""
    return _lista_tarjetas_direccion(page).filter(
        has_text=re.compile(re.escape(texto), re.I),
    ).filter(has_not_text=_FRAGMENTOS_DIRECCION_PROTEGIDA)


def _tarjeta_scrib(page: Page, texto_crear: str, texto_editar: str) -> Locator:
    """La editada («KOBE TEST QA») contiene el texto de alta («KOBE TEST»): priorizar la más específica."""
    especifica = _tarjetas_con_texto(page, texto_editar)
    if especifica.count():
        return especifica.first
    return _tarjetas_con_texto(page, texto_crear).first


def _tarjeta_predeterminada_cuenta(page: Page) -> Locator:
    return _lista_tarjetas_direccion(page).filter(has_text=_RE_PREDETERMINADA).first


def _tarjeta_direccion_protegida(page: Page, fragmento: str) -> Locator:
    return _lista_tarjetas_direccion(page).filter(
        has_text=re.compile(re.escape(fragmento), re.I),
    ).first


def _assert_no_eliminar_protegida(tarjeta: Locator, texto_esperado: str) -> None:
    texto = tarjeta.inner_text(timeout=_T()) or ""
    if _FRAGMENTOS_DIRECCION_PROTEGIDA.search(texto) and not re.search(
        re.escape(texto_esperado), texto, re.I,
    ):
        raise AssertionError(
            f"No se debe tocar la dirección guardada (p. ej. KOBE LAB); buscada: «{texto_esperado}»",
        )


def _asegurar_puede_eliminar_direccion(page: Page, texto_crear: str, texto_editar: str) -> None:
    """Si la tarjeta del scrib quedó predeterminada, se edita solo esa para desmarcarla."""
    tarjeta = _tarjeta_scrib(page, texto_crear, texto_editar)
    if not tarjeta.count():
        return
    if not _tarjeta_muestra_predeterminada(tarjeta):
        return
    _assert_no_eliminar_protegida(tarjeta, texto_editar)
    print("   Se desmarca predeterminada solo en la tarjeta del scrib")
    _menu_accion_direccion(page, tarjeta, _RE_EDITAR)
    form = _formulario_direccion(page)
    expect(_campo_linea1(form)).to_be_visible(timeout=_T())
    _desmarcar_predeterminada(form)
    _guardar_direccion(page, form)
    tarjeta = _tarjeta_scrib(page, texto_crear, texto_editar)
    if tarjeta.count() and _tarjeta_muestra_predeterminada(tarjeta):
        raise AssertionError(
            "La dirección del scrib sigue predeterminada; crear con «Guardar como predeterminada» desmarcada.",
        )


def _assert_eliminar_solo_scrib_no_predeterminada(page: Page, tarjeta: Locator, texto_editar: str) -> None:
    _assert_no_eliminar_protegida(tarjeta, texto_editar)
    if _tarjeta_muestra_predeterminada(tarjeta):
        raise AssertionError(
            f"No se elimina la dirección predeterminada; solo «{texto_editar}» creada en el scrib.",
        )
    pred = _tarjeta_predeterminada_cuenta(page)
    if not pred.count():
        return
    texto_tarjeta = (tarjeta.inner_text(timeout=_T()) or "").strip()
    texto_pred = (pred.inner_text(timeout=_T()) or "").strip()
    if texto_tarjeta == texto_pred:
        raise AssertionError(
            "La tarjeta a eliminar es la predeterminada de la cuenta; se omite el borrado.",
        )


def _campo_alias(form) -> Locator:
    if form.locator("#alias").count():
        return form.locator("#alias")
    return form.get_by_role("textbox", name=re.compile(r"^Otros$|^Other$|^Alias$", re.I)).first


def _marcar_etiqueta(form, etiqueta: str, alias: str) -> None:
    """CSV 12:57: «Other» / «Otros» abre #alias. Casa/Trabajo solo marcan el radio."""
    if not etiqueta and not alias:
        return
    es_otros = (not etiqueta) or bool(_RE_OTROS.match(etiqueta))
    grupo = form.get_by_role("radiogroup").first
    raiz = grupo if grupo.count() else form
    if es_otros:
        destino = raiz.get_by_text(_RE_OTROS).first
    else:
        destino = raiz.get_by_text(etiqueta, exact=True).first
    if destino.count():
        destino.click(timeout=_T())
    if not es_otros:
        radio = form.get_by_role("radio", name=re.compile(rf"^{re.escape(etiqueta)}$", re.I)).first
        if radio.count():
            expect(radio).to_be_checked(timeout=_T())
        return
    campo = _campo_alias(form)
    if campo.count():
        expect(campo).to_be_visible(timeout=_T())
        llenar_campo(campo, alias)


def _llenar_campos_direccion(form, linea1: str, linea2: str, referencia: str, nota: str) -> None:
    llenar_campo(_campo_linea1(form), linea1)
    llenar_campo(_campo_linea2(form), linea2)
    llenar_campo(_campo_referencia(form), referencia)
    nota_campo = _campo_nota(form)
    if nota_campo.count() and nota_campo.is_visible():
        llenar_campo(nota_campo, nota)


def _boton_agregar(page: Page) -> Locator:
    return page.get_by_role("button", name=_RE_AGREGAR)


def _guardar_direccion(page: Page, form) -> None:
    """«Guardar dirección» / «Save address» cierra el diálogo y deja el listado."""
    guardar = form.get_by_role("button", name=_RE_GUARDAR).first
    expect(guardar).to_be_enabled(timeout=_AP())
    guardar.scroll_into_view_if_needed()
    dialogo = page.get_by_role("dialog").filter(visible=True).last
    click_y_verificar_ocultar(guardar, dialogo, _AP(), que="guardar dirección")
    expect(_boton_agregar(page).first).to_be_visible(timeout=_AP())


def _menu_accion_direccion(page: Page, tarjeta, patron: re.Pattern) -> None:
    acciones = tarjeta.get_by_role("button", name=_RE_ACCIONES).first
    expect(acciones).to_be_visible(timeout=_T())
    acciones.click(timeout=_T())
    opcion = page.get_by_role("menuitem", name=patron).or_(
        page.get_by_role("button", name=patron),
    ).or_(page.get_by_text(patron, exact=True)).last
    expect(opcion).to_be_visible(timeout=_T())
    opcion.click(timeout=_T())


def ejecutar_gestion_direcciones(
    page: Page,
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    datos: dict[str, str],
    tracker: RastreadorPasos,
) -> None:
    """Usuario registrado › crear › editar › eliminar dirección de entrega (CSV 12:57)."""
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
        ingresar = page.get_by_role("link", name=re.compile(r"^Ingresar$|^Sign in$|^Log in$", re.I)).filter(visible=True)
        expect(ingresar).to_have_count(0, timeout=_T())

    texto_crear = datos["texto_crear"]
    texto_editar = datos["texto_editar"]
    etiqueta = (datos.get("etiqueta") or "Other").strip()
    enlace_perfil = page.get_by_role("link", name=re.compile(r"^Perfil$|^Profile$", re.I)).filter(visible=True)
    with tracker.paso("PASO_3", "PERFIL › DIRECCIÓN DE ENTREGA"):
        click_y_verificar(enlace_perfil.first, page.get_by_role("navigation").first, _AP())
        link_dir = page.get_by_role("link", name=_RE_DIALOGO_BUSCAR)
        click_y_verificar(link_dir.first, _boton_agregar(page), _AP())

    fragmento_protegido = (datos.get("direccion_protegida") or "KOBE LAB").strip()
    with tracker.paso("PASO_4", f"CREAR DIRECCIÓN ({datos['busqueda']} / {texto_crear})"):
        if _tarjeta_scrib(page, texto_crear, texto_editar).count():
            print(f"   Ya existe «{texto_crear}» o «{texto_editar}»; se edita y elimina esa tarjeta")
            tarjeta_scrib = _tarjeta_scrib(page, texto_crear, texto_editar)
            if _tarjeta_muestra_predeterminada(tarjeta_scrib):
                _menu_accion_direccion(page, tarjeta_scrib, _RE_EDITAR)
                form = _formulario_direccion(page)
                expect(_campo_linea1(form)).to_be_visible(timeout=_T())
                _desmarcar_predeterminada(form)
                _guardar_direccion(page, form)
        else:
            _boton_agregar(page).click(timeout=_T())
            form = _formulario_direccion(page)
            expect(_dialogo_buscar_direccion(page)).to_be_visible(timeout=_AP())
            _buscar_en_mapa(page, form, datos["busqueda"])
            form = _formulario_direccion(page)
            _llenar_campos_direccion(form, texto_crear, texto_crear, texto_crear, texto_crear)
            _desmarcar_predeterminada(form)
            _marcar_etiqueta(form, etiqueta, texto_crear)
            _guardar_direccion(page, form)
        tarjeta_scrib = _tarjeta_scrib(page, texto_crear, texto_editar)
        expect(tarjeta_scrib).to_be_visible(timeout=_AP())
        expect(tarjeta_scrib).to_contain_text(
            re.compile(rf"{re.escape(texto_crear)}|{re.escape(texto_editar)}", re.I),
            timeout=_AP(),
        )
        _assert_no_eliminar_protegida(tarjeta_scrib, texto_crear)

    linea2 = datos.get("linea2_editar") or texto_editar
    referencia = datos.get("referencia_editar") or texto_editar
    titulo_5 = f"EDITAR DIRECCIÓN → {texto_editar}"
    if etiqueta:
        titulo_5 += f" ({etiqueta})"
    with tracker.paso("PASO_5", titulo_5):
        tarjeta = _tarjeta_scrib(page, texto_crear, texto_editar)
        expect(tarjeta).to_be_visible(timeout=_AP())
        _assert_no_eliminar_protegida(tarjeta, texto_crear)
        _menu_accion_direccion(page, tarjeta, _RE_EDITAR)
        form = _formulario_direccion(page)
        expect(_campo_linea1(form)).to_be_visible(timeout=_T())
        _llenar_campos_direccion(form, texto_editar, linea2, referencia, texto_editar)
        _marcar_etiqueta(form, etiqueta, texto_editar)
        _guardar_direccion(page, form)
        tarjeta = _tarjetas_con_texto(page, texto_editar).first
        expect(tarjeta).to_contain_text(re.compile(re.escape(texto_editar), re.I), timeout=_AP())

    with tracker.paso("PASO_6", f"ELIMINAR DIRECCIÓN ({texto_editar})"):
        _asegurar_puede_eliminar_direccion(page, texto_crear, texto_editar)
        tarjeta = _tarjeta_scrib(page, texto_crear, texto_editar)
        expect(tarjeta).to_be_visible(timeout=_AP())
        _assert_eliminar_solo_scrib_no_predeterminada(page, tarjeta, texto_editar)
        _menu_accion_direccion(page, tarjeta, _RE_ELIMINAR)
        dialogo = page.get_by_role("dialog").last
        confirmar = dialogo.get_by_role("button", name=_RE_ELIMINAR)
        click_y_verificar_ocultar(confirmar.first, dialogo, _AP(), que="confirmar eliminación")
        toast_error = page.get_by_text(
            re.compile(
                r"No puedes eliminar la direcci[oó]n predeterminada|can.?t delete the default address",
                re.I,
            ),
        ).first
        if toast_error.count() and toast_error.is_visible():
            raise AssertionError("La app impidió eliminar la dirección predeterminada")

    with tracker.paso("PASO_7", f"VALIDAR «{texto_editar}» ELIMINADA Y PREDETERMINADA INTACTA"):
        expect(_tarjetas_con_texto(page, texto_editar)).to_have_count(0, timeout=_AP())
        print(f"   Eliminada la dirección del scrib ({texto_editar})")
        pred = _tarjeta_predeterminada_cuenta(page)
        expect(pred).to_be_visible(timeout=_AP())
        print("   Dirección predeterminada de la cuenta conservada")
        kobe = _tarjeta_direccion_protegida(page, fragmento_protegido)
        if kobe.count():
            expect(kobe).to_be_visible(timeout=_T())
            print(f"   «{fragmento_protegido}» sigue en el listado")
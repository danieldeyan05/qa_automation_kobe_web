"""Correo, registro, URL y preguntas antes del navegador (KW_*)."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import config
from r_flujos import ctx
from r_flujos.ctx import ProveedorOTP
from r_flujos import otp as otp_mod
from utils.consola import hay_consola, leer_consola
from utils.otp import alias_gmail_unico


def correo_registrado() -> str:
    correo = os.getenv("KW_USUARIO_CORREO", "").strip()
    if not correo:
        raise RuntimeError("Falta KW_USUARIO_CORREO en el entorno/.env")
    return correo


def correo_alias_unico(prefijo: str = "reg") -> str:
    """Alias + único por ejecución; el OTP llega al buzón de KW_GMAIL_CUENTA."""
    return alias_gmail_unico(prefijo)


def datos_registro() -> dict[str, str]:
    """Nombre, apellido y teléfono del usuario registrado (perfil 02R / formulario incompleto)."""
    variables = {"nombre": "KW_REG_NOMBRE", "apellido": "KW_REG_APELLIDO", "telefono": "KW_REG_TELEFONO"}
    faltantes = [v for v in variables.values() if not os.getenv(v, "").strip()]
    if faltantes:
        raise RuntimeError(f"Faltan variables en el .env: {', '.join(faltantes)}")
    return {clave: os.environ[variable].strip() for clave, variable in variables.items()}


def datos_registro_nuevo() -> dict[str, str]:
    """Campos del registro tras OTP en cuenta nueva (01R / grabación codegen nov-2026)."""
    variables = {
        "nombre": "KW_REG_NOMBRE",
        "apellido": "KW_REG_APELLIDO",
        "telefono": "KW_REG_TELEFONO",
        "fecha_nacimiento": "KW_REG_FECHA_NACIMIENTO",
    }
    faltantes = [v for v in variables.values() if not os.getenv(v, "").strip()]
    if faltantes:
        raise RuntimeError(f"Faltan variables de registro en el .env: {', '.join(faltantes)}")
    return {clave: os.environ[variable].strip() for clave, variable in variables.items()}


def resolver_proveedor_otp(interactivo: bool = True) -> ProveedorOTP:
    return otp_mod.resolver_proveedor_otp(interactivo)


def _validar_url(url: str) -> str:
    url = (url or "").strip()
    partes = urlparse(url)
    if partes.scheme not in ("http", "https") or not partes.netloc:
        raise ValueError(f"URL inválida: {url!r} (debe empezar por http:// o https://)")
    return url


HOSTS_PERMITIDOS = ("localhost", "127.0.0.1", ".vercel.app")  # entornos no productivos; ampliable con KW_HOSTS_PERMITIDOS


def _bloquear_creacion_cuenta(url: str) -> None:
    """Este test crea una cuenta real: solo corre en hosts de desarrollo/staging (lista blanca)."""
    host = (urlparse(url).hostname or "").lower()
    prod = (urlparse(config.URL_PRODUCCION).hostname or "").lower() if "<" not in config.URL_PRODUCCION else ""
    if prod and host == prod:
        raise RuntimeError(f"Este test crea una cuenta real: no se ejecuta contra producción ({url})")
    extra = tuple(h.strip().lower() for h in os.getenv("KW_HOSTS_PERMITIDOS", "").split(",") if h.strip())
    if not any(host == h.lstrip(".") or (h.startswith(".") and host.endswith(h)) for h in HOSTS_PERMITIDOS + extra):
        raise RuntimeError(
            f"Host no permitido para crear cuentas: {host!r}. Se permiten {HOSTS_PERMITIDOS}; "
            "agrega otros en KW_HOSTS_PERMITIDOS (separados por coma)."
        )


def elegir_url(defecto: str) -> str:
    if os.getenv("KW_URL_FIJADA") == "1" and os.getenv("KW_URL", "").strip():
        return _validar_url(os.environ["KW_URL"])
    base = _validar_url(os.getenv("KW_URL", "").strip() or defecto)
    if not hay_consola():
        os.environ["KW_URL"] = base
        os.environ["KW_URL_FIJADA"] = "1"
        return base
    respuesta = leer_consola(f"¿URL? [1] {base}  [2] Otra: ")
    if respuesta in ("", "1"):
        url = base
    elif respuesta == "2":
        url = _validar_url(leer_consola(">> URL: "))
    elif respuesta.lower().startswith(("http://", "https://")):
        url = _validar_url(respuesta)
    else:
        print("   No reconocí la opción: se usa [1]")
        url = base
    os.environ["KW_URL"] = url
    os.environ["KW_URL_FIJADA"] = "1"
    return url


def resolver_url() -> str:
    url = elegir_url(ctx.URL_PRUEBA or config.URL_DESARROLLO)
    ctx.URL_PRUEBA = url
    return url


def datos_documento() -> tuple[str, str]:
    tipo = os.getenv("KW_DOC_TIPO", "").strip() or "Cédula"
    numero = os.getenv("KW_DOC_NUMERO", "").strip()
    if not numero:
        raise RuntimeError("Falta KW_DOC_NUMERO en el .env")
    return tipo, numero


_VARIABLES_INVITADO = {
    "nombre": ("KW_INVITADO_NOMBRE", "KW_REG_NOMBRE"),
    "apellido": ("KW_INVITADO_APELLIDO", "KW_REG_APELLIDO"),
    "telefono": ("KW_INVITADO_TELEFONO", "KW_REG_TELEFONO"),
    "correo": ("KW_INVITADO_CORREO", "KW_USUARIO_CORREO"),
}


TARJETA_PRUEBA = "4111111111111111"  # Visa de prueba (sandbox Paymentez/Nuvei)


def datos_tarjeta() -> dict[str, str]:
    """Sandbox Paymentez (21A): titular, número, vencimiento MM/AA y CVV."""
    # Visa de prueba estándar del sandbox: se usa siempre salvo que el .env indique otra
    os.environ.setdefault("KW_TARJETA_NUMERO", TARJETA_PRUEBA)
    if not os.environ["KW_TARJETA_NUMERO"].strip():
        os.environ["KW_TARJETA_NUMERO"] = TARJETA_PRUEBA
    variables = ("KW_TARJETA_TITULAR", "KW_TARJETA_NUMERO", "KW_TARJETA_VENCE", "KW_TARJETA_CVV")
    faltantes = [v for v in variables if not os.getenv(v, "").strip()]
    if faltantes:
        raise RuntimeError(f"Faltan datos de tarjeta en el .env: {', '.join(faltantes)}")
    vence = os.environ["KW_TARJETA_VENCE"].strip()
    if "/" not in vence:
        raise RuntimeError("KW_TARJETA_VENCE debe tener formato MM/AA o MM/AAAA (p. ej. 01/29)")
    mes, anio = (p.strip() for p in vence.split("/", 1))
    mes = mes.zfill(2)
    if len(anio) == 4:
        anio = anio[-2:]
    return {
        "titular": os.environ["KW_TARJETA_TITULAR"].strip(),
        "numero": re.sub(r"\D", "", os.environ["KW_TARJETA_NUMERO"]),  # admite «4111 1111 …»
        "mes": mes,
        "anio": anio,
        "cvv": os.environ["KW_TARJETA_CVV"].strip(),
    }


def datos_invitado() -> dict[str, str]:
    datos, faltantes = {}, []
    for clave, (principal, respaldo) in _VARIABLES_INVITADO.items():
        valor = os.getenv(principal, "").strip() or os.getenv(respaldo, "").strip()
        if not valor:
            faltantes.append(f"{principal} (o {respaldo})")
        datos[clave] = valor
    if faltantes:
        raise RuntimeError(f"Faltan datos del comprador en el .env: {', '.join(faltantes)}")
    return datos


def _bloquear_pedido(url: str) -> None:
    if "<" in config.URL_PRODUCCION:
        return
    host = (urlparse(url).hostname or "").lower()
    prod = (urlparse(config.URL_PRODUCCION).hostname or "").lower()
    if prod and host == prod:
        raise RuntimeError(f"Este flujo crea un pedido real: no corre contra producción ({url})")


def datos_comprador_registrado() -> dict[str, str]:
    """Checkout delivery registrado: nombre, apellido, teléfono y correo de la cuenta (05R)."""
    datos = datos_registro()
    return {
        "nombre": datos["nombre"],
        "apellido": datos["apellido"],
        "telefono": datos["telefono"],
        "correo": correo_registrado(),
    }


def preguntar_configuracion_compra_registrado(*, tarjeta: bool = False) -> tuple[str, str, ProveedorOTP]:
    """05R/06R: login OTP + compra delivery como usuario registrado."""
    url = resolver_url()
    _bloquear_pedido(url)
    print(f"▶ URL de prueba: {url}")
    correo = correo_registrado()
    datos = datos_comprador_registrado()
    tipo, numero = datos_documento()
    print(f"▶ Comprador: {datos['nombre']} {datos['apellido']} | {tipo} ****{numero[-4:]} | {correo}")
    if tarjeta:
        t = datos_tarjeta()
        print(f"▶ Tarjeta de prueba: ****{t['numero'][-4:]} vence {t['mes']}/{t['anio']}")
    obtener_otp = resolver_proveedor_otp(interactivo=True)
    return url, correo, obtener_otp


def preguntar_configuracion_compra_invitado() -> tuple[str, str, ProveedorOTP]:
    """Compra sin login: (url, correo vacío, OTP no usado)."""
    url = resolver_url()
    _bloquear_pedido(url)
    print(f"▶ URL de prueba: {url}")
    datos = datos_invitado()
    tipo, numero = datos_documento()
    print(f"▶ Comprador: {datos['nombre']} {datos['apellido']} | {tipo} ****{numero[-4:]} | {datos['correo']}")

    def _otp_no_aplica(*_args, **_kwargs) -> str:
        raise RuntimeError("Este flujo no usa OTP")

    return url, "", _otp_no_aplica


def preguntar_configuracion_registro() -> tuple[str, str, ProveedorOTP, dict[str, str]]:
    url = resolver_url()
    _bloquear_creacion_cuenta(url)
    print(f"▶ URL de prueba: {url}")
    correo = correo_alias_unico()
    print(f"▶ Correo nuevo (alias único): {correo}")
    datos = datos_registro_nuevo()
    obtener_otp = resolver_proveedor_otp(interactivo=True)
    return url, correo, obtener_otp, datos


def preguntar_configuracion_login() -> tuple[str, str, ProveedorOTP, dict[str, str]]:
    """02R: cuenta fija (KW_USUARIO_CORREO) + OTP; nombre/apellido para validar perfil."""
    url = resolver_url()
    print(f"▶ URL de prueba: {url}")
    correo = correo_registrado()
    print(f"▶ Usuario registrado: {correo}")
    datos = datos_registro()
    obtener_otp = resolver_proveedor_otp(interactivo=True)
    return url, correo, obtener_otp, datos


def datos_facturacion_perfil() -> dict[str, str]:
    """Campos del formulario «Datos de facturación» en perfil (03R)."""
    doc_tipo, doc_numero = datos_documento()
    correo = correo_registrado()
    telefono = os.getenv("KW_FACTURA_TELEFONO", "").strip() or os.getenv("KW_REG_TELEFONO", "").strip()
    tienda = os.getenv("KW_FACTURA_TIENDA", "").strip() or os.getenv("KW_BUSQUEDA_TIENDA_PICKUP", "KOBE LAB").strip()
    nombre_legal = os.getenv("KW_FACTURA_NOMBRE_LEGAL", "Deyan Deyan").strip()
    nombre_editado = os.getenv("KW_FACTURA_NOMBRE_EDITADO", "Enrique Deyan").strip()
    if not telefono:
        raise RuntimeError("Falta KW_FACTURA_TELEFONO o KW_REG_TELEFONO en el .env")
    return {
        "doc_tipo": doc_tipo,
        "doc_numero": doc_numero,
        "nombre_legal": nombre_legal,
        "nombre_legal_editado": nombre_editado,
        "correo": correo,
        "telefono": telefono,
        "tienda": tienda,
    }


def preguntar_configuracion_facturacion() -> tuple[str, str, ProveedorOTP, dict[str, str]]:
    """03R: sesión registrada + datos para crear/editar/eliminar facturación."""
    url = resolver_url()
    print(f"▶ URL de prueba: {url}")
    correo = correo_registrado()
    factura = datos_facturacion_perfil()
    print(
        f"▶ Facturación: {factura['doc_tipo']} {factura['doc_numero']} | "
        f"{factura['nombre_legal']} → {factura['nombre_legal_editado']} | tienda {factura['tienda']}",
    )
    obtener_otp = resolver_proveedor_otp(interactivo=True)
    return url, correo, obtener_otp, factura


def datos_direccion_perfil() -> dict[str, str]:
    """Campos del formulario «Dirección de entrega» en perfil (04R, CSV 29-nov-2026 12:57).

    La búsqueda no hereda KW_DIRECCION_BUSQUEDA: ese valor es de los flujos de compra
    (p. ej. KOBE AYCE) y no es el texto del mapa de este scrib.
    """
    busqueda = os.getenv("KW_DIRECCION_BUSQUEDA_04R", "Kobe, Francisco Salazar, Quito").strip()
    texto_crear = os.getenv("KW_DIRECCION_TEXTO_CREAR", "KOBE TEST").strip()
    texto_editar = os.getenv("KW_DIRECCION_TEXTO_EDITAR", "KOBE TEST QA").strip()
    linea2_editar = os.getenv("KW_DIRECCION_LINEA2_EDITAR", "").strip() or texto_editar
    referencia_editar = os.getenv("KW_DIRECCION_REFERENCIA_EDITAR", "").strip() or texto_editar
    etiqueta = os.getenv("KW_DIRECCION_ETIQUETA", "Other").strip()
    direccion_protegida = os.getenv("KW_DIRECCION_PROTEGIDA_FRAGMENTO", "KOBE LAB").strip()
    return {
        "busqueda": busqueda,
        "texto_crear": texto_crear,
        "texto_editar": texto_editar,
        "linea2_editar": linea2_editar,
        "referencia_editar": referencia_editar,
        "etiqueta": etiqueta,
        "direccion_protegida": direccion_protegida,
    }


def preguntar_configuracion_direcciones() -> tuple[str, str, ProveedorOTP, dict[str, str]]:
    """04R: login OTP + datos para crear/editar/eliminar dirección de entrega."""
    url = resolver_url()
    print(f"▶ URL de prueba: {url}")
    correo = correo_registrado()
    direccion = datos_direccion_perfil()
    print(
        f"▶ Dirección: mapa «{direccion['busqueda']}» | "
        f"{direccion['texto_crear']} → {direccion['texto_editar']} "
        f"(sec/ref {direccion['linea2_editar']}/{direccion['referencia_editar']})"
        + (f" | etiqueta {direccion['etiqueta']}" if direccion["etiqueta"] else ""),
    )
    obtener_otp = resolver_proveedor_otp(interactivo=True)
    return url, correo, obtener_otp, direccion


def _sesion_es_del_host(url: str, ruta: Path) -> bool:
    host = urlparse(url).hostname or ""
    try:
        estado = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    dominios = [c.get("domain", "").lstrip(".") for c in estado.get("cookies", [])]
    dominios += [urlparse(o.get("origin", "")).hostname or "" for o in estado.get("origins", [])]
    return any(d and (host == d or host.endswith("." + d)) for d in dominios)
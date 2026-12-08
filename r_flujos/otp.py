"""OTP manual y Gmail IMAP (scripts ##R / ##A)."""
import email
import imaplib
import os
import re
import time
from email.header import decode_header, make_header
from email.message import Message
from html import unescape

from r_flujos.ctx import ProveedorOTP

# ============================================================================
def obtener_otp_manual(destino: str, desde: float, longitud: int) -> str:
    from utils.consola import leer_consola

    for _ in range(3):
        codigo = leer_consola(f"\n>> Escribe el OTP de {longitud} dígitos enviado a {destino}: ")
        if codigo.isdigit() and len(codigo) == longitud:
            return codigo
        print(f"   Código inválido: se esperaban {longitud} dígitos.")
    raise ValueError("OTP manual inválido tras 3 intentos")


def _texto_correo(mensaje: Message) -> str:
    planos, htmls = [], []
    for parte in mensaje.walk():
        tipo = parte.get_content_type()
        if tipo not in ("text/plain", "text/html"):
            continue
        carga = parte.get_payload(decode=True) or b""
        texto = carga.decode(parte.get_content_charset() or "utf-8", errors="replace")
        (planos if tipo == "text/plain" else htmls).append(texto)
    html = "\n".join(htmls)
    html = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", html)
    return unescape(re.sub(r"<[^>]+>", " ", html)) + "\n" + "\n".join(planos)


_UIDS_USADOS: set[bytes] = set()


def _remitentes_aceptados() -> list[str]:
    raw = os.getenv("KW_OTP_REMITENTE", "").strip()
    if not raw:
        return []
    return [p.strip().lower() for p in re.split(r"[,;]", raw) if p.strip()]


def _correo_coincide_otp(mensaje: Message, destino: str) -> bool:
    """Filtro en Python: el dev actual envía desde devops@trade.ec, no desde no-reply@kobe."""
    remitentes = _remitentes_aceptados()
    if remitentes:
        de = (_encabezado(mensaje, "From") or "").lower()
        if not any(r in de for r in remitentes):
            return False
    asunto_filtro = os.getenv("KW_OTP_ASUNTO", "verificar tu cuenta").strip().lower()
    if asunto_filtro:
        asunto = (_encabezado(mensaje, "Subject") or "").lower()
        if asunto_filtro not in asunto:
            return False
    para = (_encabezado(mensaje, "To") or "").lower()
    destino_l = destino.lower()
    if destino_l not in para and destino_l.split("@")[0] not in para:
        entregado = (mensaje.get("Delivered-To") or mensaje.get("X-Original-To") or "").lower()
        if destino_l not in entregado:
            return False
    return True


def obtener_otp_gmail(destino: str, desde: float, longitud: int, intervalo_s: int = 1) -> str:
    usuario = os.environ["KW_GMAIL_CUENTA"]
    clave = os.environ["KW_GMAIL_APP_PASSWORD"]
    carpeta = os.getenv("KW_GMAIL_CARPETA", "").strip() or "INBOX"
    timeout_s = int(os.getenv("KW_OTP_TIMEOUT_S", "").strip() or "60")
    # Sin `from:` en Gmail: en dev el OTP viene de devops@trade.ec; `from:` viejo dejaba 0 correos.
    consulta = f"deliveredto:{destino} newer_than:1h"
    regex_propia = os.getenv("KW_OTP_REGEX", "").strip()
    limite = time.time() + timeout_s
    revisados: dict[bytes, Message] = {}

    with imaplib.IMAP4_SSL("imap.gmail.com") as imap:
        imap.login(usuario, clave)
        while True:
            imap.select(f'"{carpeta}"', readonly=True)
            estado, datos = imap.uid("SEARCH", "X-GM-RAW", f'"{consulta}"')
            uids = datos[0].split() if estado == "OK" and datos and datos[0] else []
            for uid in reversed(uids):
                if uid in _UIDS_USADOS:
                    continue
                estado, partes = imap.uid("FETCH", uid, "(INTERNALDATE BODY.PEEK[])")
                if estado != "OK" or not partes or not isinstance(partes[0], tuple):
                    continue
                fecha = imaplib.Internaldate2tuple(partes[0][0])
                if fecha is None or time.mktime(fecha) < desde - 30:
                    break
                mensaje = email.message_from_bytes(partes[0][1])
                if not _correo_coincide_otp(mensaje, destino):
                    continue
                revisados[uid] = mensaje
                codigo = _extraer_otp(_texto_correo(mensaje), longitud, regex_propia)
                if codigo:
                    _UIDS_USADOS.add(uid)
                    return codigo
            if time.time() >= limite:
                _diagnostico_otp(imap, carpeta, revisados, longitud)
                raise TimeoutError(
                    f"No llegó un OTP de {longitud} dígitos a {destino} en {timeout_s}s "
                    f"(consulta Gmail: {consulta!r}, carpeta: {carpeta!r}; "
                    f"correos nuevos revisados: {len(revisados)})")
            time.sleep(intervalo_s)


def _extraer_otp(texto: str, longitud: int, regex_propia: str = "") -> str | None:
    if regex_propia:
        m = re.search(regex_propia, texto)
        return (m.group(1) if m.groups() else m.group(0)) if m else None
    m = re.search(r"(?<![\d#])\d{%d}(?!\d)" % longitud, texto)
    if m:
        return m.group(0)
    for m in re.finditer(r"(?<![\d#])\d(?:[\s\-]+\d)*(?!\d)", texto):
        digitos = re.sub(r"\D", "", m.group(0))
        if len(digitos) == longitud:
            return digitos
    return None


def _encabezado(mensaje: Message, campo: str) -> str:
    try:
        return str(make_header(decode_header(mensaje.get(campo, ""))))
    except Exception:
        return mensaje.get(campo, "")


def _diagnostico_otp(imap: imaplib.IMAP4_SSL, carpeta: str, revisados: dict, longitud: int) -> None:
    print(f"\n   [diagnóstico OTP] Correos candidatos tras filtro remitente/asunto: {len(revisados)}")
    if _remitentes_aceptados():
        print(f"   [diagnóstico OTP] KW_OTP_REMITENTE={os.getenv('KW_OTP_REMITENTE', '')!r}")
    estado, datos = imap.uid("SEARCH", "X-GM-RAW", '"newer_than:1h"')
    uids = datos[0].split()[-3:] if estado == "OK" and datos and datos[0] else []
    print(f"   [diagnóstico OTP] Últimos {len(uids)} correos de '{carpeta}' (sin filtro de destinatario):")
    for uid in reversed(uids):
        estado, partes = imap.uid("FETCH", uid, "(BODY.PEEK[])")
        if estado != "OK" or not partes or not isinstance(partes[0], tuple):
            continue
        mensaje = email.message_from_bytes(partes[0][1])
        numeros = re.findall(r"\d[\d\s\-]{0,20}\d", _texto_correo(mensaje))[:6]
        print(f"     - Fecha: {_encabezado(mensaje, 'Date')}\n"
              f"       De: {_encabezado(mensaje, 'From')} | Para: {_encabezado(mensaje, 'To')}\n"
              f"       Asunto: {_encabezado(mensaje, 'Subject')}\n"
              f"       Números en el texto (se busca uno de {longitud} dígitos): {numeros}")


def resolver_proveedor_otp(interactivo: bool = True) -> ProveedorOTP:
    from utils.consola import hay_consola, leer_consola

    modo = os.getenv("KW_MODO_OTP", "").strip().lower()
    if modo == "fijo":
        codigo_fijo = os.getenv("KW_OTP_FIJO", "").strip()
        if not codigo_fijo:
            raise RuntimeError("KW_MODO_OTP=fijo sin KW_OTP_FIJO en el .env")
        return lambda destino, desde, longitud: codigo_fijo
    if modo not in ("manual", "gmail"):
        if not interactivo or not hay_consola():
            raise RuntimeError("Define KW_MODO_OTP=gmail para correr sin consola")
        respuesta = leer_consola("¿Cómo obtener el OTP? [1] Manual (consola)  [2] Gmail IMAP: ")
        modo = "gmail" if respuesta == "2" else "manual"
    if modo == "gmail":
        faltantes = [v for v in ("KW_GMAIL_CUENTA", "KW_GMAIL_APP_PASSWORD") if not os.getenv(v)]
        if faltantes:
            raise RuntimeError(f"Modo gmail sin variables: {', '.join(faltantes)}")
        return obtener_otp_gmail
    if not interactivo:
        raise RuntimeError("El modo manual requiere consola interactiva")
    return obtener_otp_manual
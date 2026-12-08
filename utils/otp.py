"""Obtención del OTP de login (en dev: 6 dígitos, remitente devops@trade.ec vía Amazon SES).

KW_MODO_OTP:  gmail  -> lee el correo por IMAP (cuenta Gmail de QA + contraseña de aplicación)
              manual -> lo pide por consola
              fijo   -> KW_OTP_FIJO
"""
import email
import imaplib
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from email.message import Message
from email.utils import parsedate_to_datetime
from html import unescape
from typing import Optional

from config import variable_obligatoria
from utils.consola import leer_consola

GMAIL_IMAP_HOST = "imap.gmail.com"
MODO_OTP = os.getenv("KW_MODO_OTP", "manual").strip().lower()
GMAIL_CARPETA = os.getenv("KW_GMAIL_CARPETA", "INBOX")
OTP_REGEX = os.getenv("KW_OTP_REGEX") or r"(?<![\d#])(\d{6})(?!\d)"  # 6 casillas en dev (captura 16-nov)
OTP_REMITENTE = os.getenv("KW_OTP_REMITENTE", "")                  # confirmado: devops@trade.ec
OTP_TIMEOUT_S = int(os.getenv("KW_OTP_TIMEOUT_S", "60"))
OTP_INTERVALO_S = 3                                                # sondeo IMAP, no de la UI
OTP_MARGEN_RELOJ = timedelta(seconds=30)
_MESES_IMAP = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def alias_gmail(etiqueta: str) -> str:
    """qa@gmail.com + 'login' -> qa+login@gmail.com"""
    usuario, dominio = variable_obligatoria("KW_GMAIL_CUENTA").split("@")
    return f"{usuario}+{etiqueta}@{dominio}"


def alias_gmail_unico(prefijo: str = "qa") -> str:
    """Alias irrepetible para tests de registro de cuenta nueva."""
    return alias_gmail(f"{prefijo}.{datetime.now():%Y%m%d%H%M%S}.{secrets.token_hex(2)}")


def _fecha_imap(fecha: datetime) -> str:
    # A mano: strftime('%b') en Windows con locale español da 'nov.' y Gmail lo rechaza
    return f"{fecha.day:02d}-{_MESES_IMAP[fecha.month - 1]}-{fecha.year}"


def _texto_del_correo(mensaje: Message) -> str:
    plano, html = "", ""
    for parte in mensaje.walk():
        if parte.get_content_maintype() == "multipart":
            continue
        if parte.get("Content-Disposition", "").lower().startswith("attachment"):
            continue
        carga = parte.get_payload(decode=True)
        if carga is None:
            continue
        texto = carga.decode(parte.get_content_charset() or "utf-8", errors="replace")
        if parte.get_content_type() == "text/plain":
            plano += texto
        elif parte.get_content_type() == "text/html":
            html += texto
    # AMBAS versiones, HTML primero: el código está en el HTML y el text/plain puede venir sin él
    sin_bloques = re.sub(r"(?is)<(style|script)[^>]*>.*?</\1>", " ", html)  # sin números de CSS/JS
    return unescape(re.sub(r"<[^>]+>", " ", sin_bloques)) + "\n" + plano


def _buscar_otp_en_buzon(imap: imaplib.IMAP4_SSL, destinatario: str, desde: datetime) -> Optional[str]:
    imap.select(GMAIL_CARPETA, readonly=True)  # re-select refresca el buzón en cada sondeo
    # deliveredto: (no TO) coincide también si el correo llega en CCO o a un alias +
    estado, datos = imap.search(None, "X-GM-RAW", f'"deliveredto:{destinatario} newer_than:1d"')
    if estado != "OK" or not datos[0]:
        return None
    for uid in reversed(datos[0].split()):  # del más reciente al más antiguo
        estado, partes = imap.fetch(uid, "(RFC822)")
        if estado != "OK":
            continue
        mensaje = email.message_from_bytes(partes[0][1])
        fecha_correo = parsedate_to_datetime(mensaje["Date"])
        if fecha_correo.tzinfo is None:
            fecha_correo = fecha_correo.replace(tzinfo=timezone.utc)
        if fecha_correo < desde - OTP_MARGEN_RELOJ:
            return None  # de aquí hacia atrás son OTP de solicitudes anteriores
        if OTP_REMITENTE and OTP_REMITENTE.lower() not in (mensaje["From"] or "").lower():
            continue
        coincidencia = re.search(OTP_REGEX, _texto_del_correo(mensaje))
        if coincidencia:
            return coincidencia.group(1)
    return None


def leer_otp_gmail(destinatario: str, desde: datetime, timeout_s: int = OTP_TIMEOUT_S) -> str:
    cuenta = variable_obligatoria("KW_GMAIL_CUENTA")
    clave_app = variable_obligatoria("KW_GMAIL_APP_PASSWORD")
    limite = time.monotonic() + timeout_s
    imap = imaplib.IMAP4_SSL(GMAIL_IMAP_HOST)
    try:
        imap.login(cuenta, clave_app)
        while True:
            codigo = _buscar_otp_en_buzon(imap, destinatario, desde)
            if codigo:
                return codigo
            if time.monotonic() >= limite:
                raise TimeoutError(
                    f"No llegó OTP a {destinatario} en {timeout_s}s "
                    f"(carpeta={GMAIL_CARPETA}, regex={OTP_REGEX}, remitente={OTP_REMITENTE or 'cualquiera'})")
            time.sleep(OTP_INTERVALO_S)
    finally:
        try:
            imap.logout()
        except Exception:
            pass


def obtener_otp(destinatario: str, desde: datetime) -> str:
    """`desde`: instante UTC tomado ANTES del click que envía el código (descarta OTP viejos)."""
    if MODO_OTP == "gmail":
        return leer_otp_gmail(destinatario, desde)
    if MODO_OTP == "fijo":
        return variable_obligatoria("KW_OTP_FIJO")
    if MODO_OTP == "manual":
        return leer_consola(f"\nIngresa el OTP enviado a {destinatario}: ")
    raise RuntimeError(f"KW_MODO_OTP inválido: '{MODO_OTP}'. Opciones: gmail | manual | fijo")

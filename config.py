# ══════════════════════════════════════════════════════════════
# URLs DE DESPLIEGUE (centralizadas: se editan solo aquí)
# ══════════════════════════════════════════════════════════════
URL_DESARROLLO = "https://kobe-dev-sushicorp.vercel.app/"
URL_PRODUCCION = "<URL_PRODUCCION_POR_CONFIRMAR>"
URL_STAGING = "<URL_STAGING_POR_CONFIRMAR>"
# ══════════════════════════════════════════════════════════════

"""Configuración del proyecto KOBE Web (estructura basada en MULTICINES)."""
import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent
load_dotenv(RAIZ / ".env")

CLIENTE = "KOBE"
PLATAFORMA = "Web"
AMBIENTES = {"desarrollo": URL_DESARROLLO, "produccion": URL_PRODUCCION, "staging": URL_STAGING}

# ─────────── Rutas (todas fuera del repo vía .gitignore) ───────────
DIR_EVIDENCIAS = RAIZ / "evidencias"     # steps_*.json, evidencia_*.png, trace_*.zip
DIR_VIDEOS = RAIZ / "videos"             # <test>.webm (lo lee el dashboard)
DIR_GRABACION_TMP = RAIZ / "recordings"  # Playwright escribe aquí y luego se mueve a videos/
RUTA_ESTADO_SESION = RAIZ / ".auth" / "registrado.json"

# ─────────── Navegador y timeouts (ms): cortos para fallar rápido ───────────
HEADLESS = os.getenv("HEADLESS", "0") == "1"
VIEWPORT = {"width": 1440, "height": 900}
TIMEOUT_EXPECT_MS = 5_000
TIMEOUT_ACCION_MS = 10_000
TIMEOUT_NAVEGACION_MS = 30_000


_url_elegida: Optional[str] = None  # la fija conftest al inicio (--url, KW_URL o pregunta por consola)


def normalizar_url(url: str) -> str:
    """Limpia espacios y, si la URL quedó pegada dos veces (https://x/https://x/), usa la última (de Multicines)."""
    url = (url or "").strip()
    if url.count("http") > 1:
        url = url[url.rfind("http"):]
    return url.rstrip("/")


def fijar_url(url: str) -> str:
    """Reemplaza la URL de prueba para toda la corrida."""
    global _url_elegida
    url = normalizar_url(url)
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"URL inválida: '{url}' (debe empezar por http:// o https://)")
    _url_elegida = url
    return url


def ambiente() -> str:
    nombre = os.getenv("KW_AMBIENTE", "desarrollo").strip().lower()
    if nombre not in AMBIENTES:
        raise RuntimeError(f"KW_AMBIENTE inválido: '{nombre}'. Opciones: {list(AMBIENTES)}")
    return nombre


def url_base() -> str:
    """Prioridad: URL fijada en la corrida (--url / pregunta) > KW_URL > ambiente de config.py."""
    if _url_elegida:
        return _url_elegida
    if os.getenv("KW_URL", "").strip():
        return fijar_url(os.environ["KW_URL"])
    url = AMBIENTES[ambiente()]
    if "<" in url:
        raise RuntimeError(f"Falta configurar la URL del ambiente '{ambiente()}' al inicio de config.py")
    return url.rstrip("/")


def _dominio(url: str) -> str:
    return urlparse(url).netloc.lower().removeprefix("www.")


def es_produccion() -> bool:
    """True si la URL en uso apunta al dominio de producción (aunque se haya escrito a mano)."""
    return _dominio(url_base()) == _dominio(URL_PRODUCCION)


def nombre_ambiente() -> str:
    """Nombre para el reporte: el ambiente de config.py que coincide con la URL, o 'Personalizada'."""
    for nombre, url in AMBIENTES.items():
        if "<" not in url and _dominio(url) == _dominio(url_base()):
            return nombre.capitalize()
    return "Personalizada"


def variable_obligatoria(nombre: str) -> str:
    valor = os.getenv(nombre, "").strip()
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {nombre} (defínela en .env)")
    return valor


def correo_registrado() -> str:
    """Login con OTP: solo correo de la cuenta de prueba, sin clave."""
    return variable_obligatoria("KW_USUARIO_CORREO")

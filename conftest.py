"""conftest de KOBE Web — dashboard ejecutivo TRD Global portado de MULTICINES/conftest.py.

Cambios respecto a Multicines (reglas del proyecto):
  - NO se borra report.longrepr: el reporte muestra la excepción original.
  - Resumen con IA (Ollama local) solo si KW_RESUMEN_IA=1 (antes costaba hasta 12 s por test).
  - Fixtures de usuario registrado: login una vez y storage_state reutilizado.
  - Los tests marcados `checkout` no corren contra producción.

Evidencias en el reporte (reporte.html):
  - Flujos ##R/##A (r_flujos.ejecutor): se toma la carpeta más reciente de esta sesión,
    evidencias/<NOMBRE_TEST>_<fecha>[_intentoN]/, con sus capturas por paso (pasos.json), video, trace.zip
    (solo si falló) y el reporte.html propio del flujo.
  - Tests con la fixture `flujo`/`flujo_registrado` (utils.pw_helpers): steps_*.json, evidencia_*.png,
    videos/<test>.webm y trace, como antes.
  - Tamaño: en tests aprobados solo se incrustan las 2 últimas capturas (el reporte del flujo las trae todas);
    en fallidos, todas. KW_CAPTURAS=todas incrusta todas siempre.

El JS del dashboard vive en reporte_dashboard.js (se inyecta en el HTML autocontenido) y el estilo en style.css.
"""
import base64
import glob
import json
import os
import re
import time
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from functools import lru_cache
from html import escape
from pathlib import Path
from urllib.parse import quote

import pytest

import config
from utils.consola import registrar_gestor_captura
from utils.pw_helpers import abrir_flujo, nombre_seguro
from utils.sesion import guardar_sesion, iniciar_sesion

SESSION_START_TIME = time.time()

CLIENT_NAME = config.CLIENTE
TEST_PLATFORM = config.PLATAFORMA

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
CAPTURAS_APROBADO = 2  # capturas incrustadas en un test aprobado (KW_CAPTURAS=todas las incrusta todas)


def cargar_logo_base64(nombre_archivo="logo_kobe.png"):
    ruta = config.RAIZ / nombre_archivo
    if ruta.exists():
        return base64.b64encode(ruta.read_bytes()).decode("utf-8")
    return ""


CLIENT_LOGO_B64 = cargar_logo_base64()


# ─────────── Configuración de la sesión de pytest ───────────
def pytest_configure(config):  # aquí `config` es el de pytest (sombrea al módulo solo en esta función)
    # Permite pedir el OTP por consola (modo manual) aunque pytest capture la salida
    registrar_gestor_captura(config.pluginmanager.getplugin("capturemanager"))


def pytest_addoption(parser):
    parser.addoption("--url", action="store", default=None,
                     help="URL a probar; no pregunta (ej. --url https://staging.kobe.example)")
    parser.addoption("--sin-preguntas", action="store_true", default=False,
                     help="No pregunta la URL: usa --url, KW_URL o la de desarrollo en config.py")


def pytest_sessionstart(session):
    """Pregunta la URL una vez, salvo que la suite, --url o --sin-preguntas ya la hayan fijado."""
    opciones = session.config
    if opciones.getoption("--url"):
        url = config.fijar_url(opciones.getoption("--url"))
        os.environ["KW_URL"] = url
        os.environ["KW_URL_FIJADA"] = "1"
    elif opciones.getoption("--sin-preguntas"):
        os.environ["KW_URL"] = os.getenv("KW_URL", "").strip() or config.URL_DESARROLLO
        os.environ["KW_URL_FIJADA"] = "1"
        url = config.fijar_url(os.environ["KW_URL"])
    else:
        from r_flujos import entorno
        defecto = os.getenv("KW_URL", "").strip() or config.URL_DESARROLLO
        url = config.fijar_url(entorno.elegir_url(defecto))
    terminal = opciones.pluginmanager.get_plugin("terminalreporter")
    mensaje = f"▶ URL de prueba: {url} ({config.nombre_ambiente()})"
    terminal.write_line(mensaje, bold=True) if terminal else print(mensaje)


def pytest_runtest_setup(item):
    if item.get_closest_marker("checkout") and config.es_produccion():
        pytest.fail("Test marcado 'checkout' bloqueado en producción: usa KW_AMBIENTE=staging "
                    "(regla: nunca finalizar pagos reales)", pytrace=False)


# ─────────── Fixtures de flujo ───────────
@pytest.fixture
def flujo(request):
    """Navegador Playwright (Chromium) con video, pasos y evidencias, en contexto LIMPIO (usuario anónimo).
    El nombre del test es el de evidencias/steps_*.json, evidencias/evidencia_*.png y videos/*.webm."""
    with abrir_flujo(nombre_seguro(request.node.name)) as f:
        yield f


@pytest.fixture(scope="session")
def estado_sesion_registrado():
    """Login con OTP UNA sola vez (sin video ni trace) si no hay sesión guardada o si KW_RELOGIN=1."""
    if not config.RUTA_ESTADO_SESION.exists() or os.getenv("KW_RELOGIN") == "1":
        with abrir_flujo("setup_login_registrado", grabar=False) as f:
            iniciar_sesion(f, config.correo_registrado())
            guardar_sesion(f)
    return config.RUTA_ESTADO_SESION


@pytest.fixture
def flujo_registrado(request, estado_sesion_registrado):
    """Igual que `flujo`, pero arranca con la sesión del usuario registrado (storage_state)."""
    with abrir_flujo(nombre_seguro(request.node.name), storage_state=estado_sesion_registrado) as f:
        yield f


# ─────────── Aislamiento de r_flujos.ctx entre scripts ───────────
from r_flujos import ctx as ctx_flujos  # noqa: E402

# Valores por defecto de ctx ANTES de que pytest importe los ##R/##A (conftest se carga primero)
_CTX_POR_DEFECTO = {nombre: getattr(ctx_flujos, nombre) for nombre in ctx_flujos._NOMBRES}


@pytest.fixture(autouse=True)
def _ctx_del_script(request):
    """Cada script llama ctx.vincular(globals()) al importarse. pytest importa TODOS antes de correr el
    primero, así que el último (ej. 11R) pisaba el ctx de los demás: título, carpeta de evidencias,
    dirección, PAGO, CANTIDAD_PRODUCTOS... Antes de cada test se restaura el ctx y se vincula el del
    script de ese test, igual que cuando se corre solo."""
    for nombre, valor in _CTX_POR_DEFECTO.items():
        setattr(ctx_flujos, nombre, valor)
    ctx_flujos.extra.clear()
    ctx_flujos.vincular(vars(request.module))
    yield


# ─────────── Evidencias de cada test ───────────
@dataclass
class Evidencia:
    """Lo que dejó un test para el reporte. Las capturas son (título, ruta)."""
    capturas: list = field(default_factory=list)
    pasos: list = field(default_factory=list)  # una línea por paso (para el prompt de la IA)
    video: Path | None = None
    trace: Path | None = None
    reporte_flujo: Path | None = None


def _leer_json(ruta: Path):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _con_contenido(ruta: Path | None) -> Path | None:
    return ruta if ruta is not None and ruta.is_file() and ruta.stat().st_size > 0 else None


def _ruta_relativa(ruta: Path) -> str:
    """Ruta para href/src del reporte (se escribe en la raíz del proyecto): relativa, con '/' y URL-encoded."""
    try:
        relativa = os.path.relpath(ruta, config.RAIZ)
    except ValueError:  # otro disco en Windows: no hay ruta relativa posible
        return ruta.resolve().as_uri()
    return quote(relativa.replace("\\", "/"))


def _evidencia_flujo_r() -> Evidencia | None:
    """Flujos ##R/##A: la carpeta evidencias/<NOMBRE_TEST>_<fecha>[_intentoN]/ más reciente de ESTA sesión."""
    nombre = ctx_flujos.NOMBRE_TEST
    if not nombre:
        return None
    base = Path(ctx_flujos.CARPETA_EVIDENCIAS)
    if not base.is_absolute():
        base = Path.cwd() / base  # igual que ejecutor.py: relativa al directorio desde donde se corre
    if not base.is_dir():
        return None
    patron = re.compile(rf"^{re.escape(nombre)}_\d{{8}}_\d{{6}}(_intento\d+)?$")
    carpetas = [d for d in base.iterdir()
                if d.is_dir() and patron.match(d.name) and d.stat().st_mtime >= SESSION_START_TIME - 1]
    if not carpetas:
        return None
    carpeta = max(carpetas, key=lambda d: d.name)

    ev = Evidencia()
    for p in _leer_json(carpeta / "pasos.json") or []:
        linea = f"Paso {p.get('paso')} [{p.get('codigo')}]: {p.get('descripcion')}"
        ev.pasos.append(f"- {linea}")
        captura = _con_contenido(carpeta / p["captura"]) if p.get("captura") else None
        if captura:
            ev.capturas.append((linea if p.get("estado") == "PASSED" else f"{linea} — FALLÓ", captura))
    for archivo, titulo in (("pasarela_resultado.png", "Resultado de la pasarela de pago"),
                            ("resumen_pedido_completo.png", "Resumen del pedido")):
        captura = _con_contenido(carpeta / archivo)
        if captura:
            ev.capturas.append((titulo, captura))
    videos = sorted((carpeta / "video").glob("*.webm")) if (carpeta / "video").is_dir() else []
    ev.video = next((v for v in map(_con_contenido, videos) if v), None)
    ev.trace = _con_contenido(carpeta / "trace.zip")  # el ejecutor solo lo guarda si el flujo falló
    ev.reporte_flujo = _con_contenido(carpeta / "reporte.html")
    return ev


def _evidencia_fixture_flujo(nombre_test: str, flujo_activo) -> Evidencia:
    """Tests con la fixture `flujo`: steps_*.json, evidencia_*.png y videos/<test>.webm (esquema de Multicines)."""
    seguro = nombre_seguro(nombre_test)
    ev = Evidencia()
    pasos = _leer_json(config.DIR_EVIDENCIAS / f"steps_{seguro}.json") or []
    titulos = {}
    for s in pasos:
        ev.pasos.append(f"- Paso {s['step']} [{s['type']}]: {s['description']}")
        if s.get("screenshot"):
            titulos[s["screenshot"]] = f"Paso {s['step']} [{s['type']}]: {s['description']}"
    imagenes = sorted(glob.glob(str(config.DIR_EVIDENCIAS / f"evidencia_{glob.escape(seguro)}_paso_*.png")),
                      key=os.path.getmtime)
    for img in imagenes:
        nombre = os.path.basename(img)
        ev.capturas.append((titulos.get(nombre, f"Evidencia de Captura ({nombre})"), Path(img)))
    ev.video = _con_contenido(config.DIR_VIDEOS / f"{seguro}.webm")
    trace = getattr(flujo_activo, "trace_path", None)
    ev.trace = Path(trace) if trace else None
    return ev


def _resolver_evidencia(item, flujo_activo) -> Evidencia:
    return _evidencia_flujo_r() or _evidencia_fixture_flujo(item.name, flujo_activo)


def _capturas_a_incrustar(capturas: list, fallo: bool) -> list:
    if fallo or os.getenv("KW_CAPTURAS", "").strip().lower() == "todas":
        return capturas
    return capturas[-CAPTURAS_APROBADO:]


# ─────────── Resumen con IA (opcional) ───────────
def _resumen_ia(nombre: str, aprobado: bool, pasos: list, error_texto: str) -> str:
    """Resumen ejecutivo de 2 oraciones con Ollama local. Solo si KW_RESUMEN_IA=1; ante cualquier fallo, texto fijo."""
    if aprobado:
        fallback = f"El flujo de la prueba '{nombre}' se ejecutó y validó exitosamente sin encontrar errores."
    else:
        fallback = f"El flujo de la prueba '{nombre}' se interrumpió debido a un error técnico. Revisar evidencias."
    if os.getenv("KW_RESUMEN_IA") != "1":
        return fallback

    detalle = "\n".join(pasos) if pasos else "No se adjuntaron pasos detallados de navegación."
    if aprobado:
        prompt = (
            f"Eres un Lead QA corporativo. La prueba '{nombre}' finalizó EXITOSAMENTE.\n\n"
            f"A continuación tienes la secuencia exacta de acciones:\n{detalle}\n\n"
            f"Escribe un resumen ejecutivo fluido de 2 oraciones en español explicando la ruta validada."
        )
    else:
        error_limpio = error_texto[-400:].replace('"', "'").replace("\n", " ")
        prompt = (
            f"Eres un Lead QA corporativo. La prueba '{nombre}' ha FALLADO.\n\n"
            f"Secuencia antes del fallo:\n{detalle}\n\n"
            f"Error detectado:\n{error_limpio}\n\n"
            f"Explica en 2 oraciones en español dónde se interrumpió la prueba y por qué."
        )
    try:
        peticion = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=json.dumps({"model": "llama3.2", "prompt": prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(peticion, timeout=12) as respuesta:
            return json.loads(respuesta.read()).get("response") or fallback
    except Exception:
        return fallback


# ─────────── Piezas HTML del reporte ───────────
def pytest_html_report_title(report):
    report.title = "Proyectos Corporativos - TRD Global"


ICONOS_ESTADO = {
    "passed": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"></polyline></svg>',
    "failed": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"></line><line x1="6" y1="6" x2="18" y2="18"></line></svg>',
    "skipped": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="8" y1="12" x2="16" y2="12"></line></svg>',
    "warning": '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>',
}
ETIQUETAS_ESTADO = {"passed": "Aprobado", "failed": "Fallido", "skipped": "Omitido", "warning": "Advertencia"}

ICONO_PLAY = '<svg width="14" height="14" viewBox="0 0 24 24"><path d="M8 5v14l11-7z" fill="black"/></svg>'
ICONO_GLOBO = '<svg width="14" height="14" viewBox="0 0 24 24"><path d="M12 2a10 10 0 1 0 .001 20.001A10 10 0 0 0 12 2zm6.9 8h-3.1a15.6 15.6 0 0 0-1.2-4.6A8.03 8.03 0 0 1 18.9 10zM12 4.1c.3-3 1-4.7 1.9-5.9H10.1c.3-3 1-4.7 1.9-5.9zM4.3 14a7.9 7.9 0 0 1 0-4h3.4a17 17 0 0 0 0 4H4.3zm.8 2h3.1c.3 1.8.7 3.3 1.2 4.6A8.03 8.03 0 0 1 5.1 16zm3.1-8H5.1a8.03 8.03 0 0 1 4.3-4.6C8.9 4.7 8.5 6.2 8.2 8zM12 19.9c-.9-1.2-1.6-2.9-1.9-5.9h3.8c-.3 3-1 4.7-1.9 5.9zM10 14a15 15 0 0 1 0-4h4a15 15 0 0 1 0 4h-4zm4.7 5.9c.5-1.3.9-2.8 1.2-4.6h3.1a8.03 8.03 0 0 1-4.3 4.6zM15.9 14a17 17 0 0 0 0-4h3.4a7.9 7.9 0 0 1 0 4h-3.4z" fill="black"/></svg>'
ICONO_DOCUMENTO = '<svg width="14" height="14" viewBox="0 0 24 24"><path d="M6 2h9l5 5v15H6V2zm8 1.5V8h4.5L14 3.5zM8 12h8v1.5H8V12zm0 3.5h8V17H8v-1.5z" fill="black"/></svg>'


def pytest_html_results_table_header(cells):
    cells.insert(2, '<th class="col-plataforma-header">PLATAFORMA</th>')
    cells.insert(4, '<th class="col-estado-header" style="text-align: center;">ESTADO</th>')
    cells.insert(5, '<th class="col-video-header" style="text-align: center;">VIDEO</th>')
    cells[-1] = '<th class="col-links col-enlaces-header" style="text-align: center;">ENLACES</th>'


def pytest_html_results_table_row(report, cells):
    if report.when not in ("call", "setup"):
        return
    if report.when == "setup" and not (report.failed or report.skipped):
        return  # setup OK: pytest-html no genera fila; setup fallido u omitido (skip/skipif) sí, y necesita las mismas columnas

    if report.passed:
        clave_estado = "passed"
    elif report.failed:
        clave_estado = "failed"
    elif report.skipped:
        clave_estado = "skipped"
    else:
        clave_estado = "warning"

    chip_estado = (
        f'<span class="status-pill" data-filter="{clave_estado}">'
        f'{ICONOS_ESTADO[clave_estado]} {ETIQUETAS_ESTADO[clave_estado]}</span>'
    )

    video_rel = getattr(report, "video_rel", None)  # lo fija pytest_runtest_makereport
    if video_rel:
        video_html = (
            f'<button type="button" class="video-btn" '
            f'onclick="abrirModalVideo(\'{video_rel}\')">🎬 Ver Video</button>'
        )
    else:
        video_html = '<span class="video-btn video-btn--empty">Sin video</span>'

    url_prueba = escape(getattr(report, "url_prueba", None) or config.url_base(), quote=True)
    enlaces = (
        f'<a href="{url_prueba}" target="_blank" class="col-links__extra url">Acceder al Entorno</a>'
    )
    reporte_rel = getattr(report, "reporte_flujo_rel", None)
    if reporte_rel:
        enlaces += (
            f' <a href="{reporte_rel}" target="_blank" class="col-links__extra url">'
            'Reporte del flujo</a>'
        )

    cells.insert(2, f'<td class="col-plataforma" style="text-align: center;">{escape(TEST_PLATFORM)}</td>')
    cells.insert(4, f'<td class="col-estado-cell" style="text-align: center;">{chip_estado}</td>')
    cells.insert(5, f'<td class="col-video" style="text-align: center;">{video_html}</td>')
    cells[-1] = f'<td class="col-links" style="text-align: center;">{enlaces}</td>'

    titulo = dict(report.user_properties).get("titulo")
    if titulo:  # data-limpio="1": el JS del dashboard no lo vuelve a transformar
        cells[1] = (f'<td class="col-testId" data-limpio="1" title="{escape(report.nodeid, quote=True)}">'
                    f'{escape(titulo)}</td>')


def _tarjeta_evidencia(titulo: str, contenido: str, color_borde: str) -> str:
    """Caja blanca centrada (max 960 px) con un título y el contenido: imagen, video, etc."""
    return f"""
            <div style="text-align: center; margin: 15px auto; max-width: 960px; width: 100%; box-sizing: border-box; background: #ffffff; padding: 15px; border-radius: 8px; border: 1px solid #e2e8f0; box-shadow: 0 2px 8px rgba(0,0,0,0.04);">
                <div style="font-weight: 700; font-size: 13px; color: #1e293b; margin-bottom: 10px; text-align: left; border-left: 3px solid {color_borde}; padding-left: 8px;">
                    {titulo}
                </div>
                {contenido}
            </div>
            """


def image_to_base64_html(filepath, titulo=""):
    try:
        with open(filepath, "rb") as image_file:
            encoded = base64.b64encode(image_file.read()).decode("utf-8")
    except OSError:
        return ""
    imagen = (
        f'<img src="data:image/png;base64,{encoded}" class="screenshot-thumb" onclick="openLightbox(this.src)" '
        f'style="max-width: 100%; width: auto; max-height: 550px; border-radius: 6px; box-shadow: 0 2px 6px rgba(0,0,0,0.08); '
        f'border: 1px solid #cbd5e1; display: block; margin: 0 auto; cursor: pointer; transition: transform 0.2s ease;">'
    )
    return _tarjeta_evidencia(f"📸 {escape(titulo)}", imagen, "#3b82f6")


def _caja_ia(aprobado: bool, nombre: str, resumen: str) -> str:
    fondo, borde, texto = ("#f0fdf4", "#16a34a", "#14532d") if aprobado else ("#fef2f2", "#dc2626", "#7f1d1d")
    titulo = (f"🤖 Análisis de Ejecución: {escape(nombre)}" if aprobado
              else f"⚠️ Análisis de Incidencia: {escape(nombre)} (Fallado)")
    return f"""
        <div style="background-color: {fondo}; border-left: 5px solid {borde}; color: {texto}; padding: 14px 18px; margin: 12px auto; max-width: 960px; border-radius: 12px; font-family: 'Segoe UI', sans-serif; text-align: left; width: 100%; box-sizing: border-box; box-shadow: 0 4px 12px rgba(0,0,0,0.03);">
            <strong style="font-size: 14px; display: block; margin-bottom: 4px;">{titulo}</strong>
            <span style="font-size: 13px; line-height: 1.4;">{escape(resumen).replace(chr(10), "<br>")}</span>
        </div>
        """


def _html_video(video_rel: str) -> str:
    reproductor = (
        f'<video controls preload="metadata" style="width: 100%; max-width: 900px; border-radius: 6px; '
        f'border: 1px solid #cbd5e1; display: block; margin: 0 auto;">'
        f'<source src="{video_rel}" type="video/webm">Tu navegador no soporta la reproducción de video.</video>'
    )
    return _tarjeta_evidencia("🎬 Video de Ejecución (Playwright)", reproductor, "#10b981")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    pytest_html = item.config.pluginmanager.getplugin('html')
    outcome = yield
    report = outcome.get_result()

    if not hasattr(report, 'extras'):
        report.extras = []
    extras = report.extras

    if not (report.when == "call" or (report.when == "setup" and report.failed)):
        return
    item.rep_call = report

    # Cierra el navegador ahora (no al teardown): así Playwright termina de escribir el video
    # y ya existe en videos/ cuando se arma el reporte. finalizar() es idempotente.
    funcargs = getattr(item, "funcargs", {})
    flujo_activo = funcargs.get("flujo") or funcargs.get("flujo_registrado")
    if flujo_activo is not None:
        flujo_activo.finalizar(fallo=report.failed)
        report.url_prueba = flujo_activo.url
    elif ctx_flujos.URL_PRUEBA:
        report.url_prueba = ctx_flujos.URL_PRUEBA

    marca_titulo = item.get_closest_marker("titulo")
    titulo = marca_titulo.args[0] if marca_titulo else (ctx_flujos.TITULO_TEST or None)
    if titulo:
        report.user_properties.append(("titulo", titulo))
    nombre = titulo or item.name.replace("test_", "").replace("_", " ").capitalize()

    # A diferencia de Multicines, report.longrepr NO se borra: se ve la excepción original
    error_texto = str(report.longrepr) if report.failed else ""
    report.sections = []

    ev = _resolver_evidencia(item, flujo_activo)
    if ev.video:
        report.video_rel = _ruta_relativa(ev.video)
    if ev.reporte_flujo:
        report.reporte_flujo_rel = _ruta_relativa(ev.reporte_flujo)

    if not pytest_html:
        return
    aprobado = report.passed
    resumen = _resumen_ia(nombre, aprobado, ev.pasos, error_texto)
    extras.append(pytest_html.extras.html(_caja_ia(aprobado, nombre, resumen)))
    incrustadas = _capturas_a_incrustar(ev.capturas, report.failed)
    for titulo_foto, ruta in incrustadas:
        html_img = image_to_base64_html(ruta, titulo=titulo_foto)
        if html_img:
            extras.append(pytest_html.extras.html(html_img))
    if len(incrustadas) < len(ev.capturas):
        extras.append(pytest_html.extras.html(
            '<div style="margin: 8px auto; max-width: 960px; font-size: 12px; color: #64748b;">'
            'Se muestran las últimas capturas; el resto está en el reporte del flujo o con KW_CAPTURAS=todas.</div>'))
    if getattr(report, "video_rel", None):
        extras.append(pytest_html.extras.html(_html_video(report.video_rel)))
    if ev.trace:
        trace = str(ev.trace.resolve())
        extras.append(pytest_html.extras.html(
            f'<div style="margin: 12px auto; max-width: 960px;">🧭 Trace de Playwright: '
            f'<code>{escape(trace)}</code> — abrir con <code>playwright show-trace "{escape(trace)}"</code></div>'))


# ─────────── Dashboard (resumen general, filtros, modales) ───────────
@lru_cache(maxsize=1)
def _js_dashboard() -> str:
    ruta = config.RAIZ / "reporte_dashboard.js"
    try:
        return ruta.read_text(encoding="utf-8")
    except OSError:
        print(f"⚠️ Falta {ruta.name}: el reporte se genera sin dashboard")
        return ""


def _duracion_legible(segundos: int) -> str:
    horas, resto = divmod(segundos, 3600)
    minutos, segs = divmod(resto, 60)
    if horas:
        return f"{horas}h {minutos}m {segs}s"
    if minutos:
        return f"{minutos}m {segs}s"
    return f"{segs}s"


_SCRIPT_SUITE = re.compile(r"^[0-9]{2}[RA]_")
_PRIORIDAD_ESTADO = {"failed": 3, "error": 3, "skipped": 2, "passed": 1}


def _archivos_suite_en_orden(config) -> list[str]:
    """Orden de ejecución (p. ej. el que pasa 00_correr_todos_web.py a pytest)."""
    orden: list[str] = []
    for arg in getattr(config, "args", []) or []:
        nombre = Path(arg).name
        if _SCRIPT_SUITE.match(nombre):
            orden.append(nombre)
    return orden


def _recolectar_resultados_suite(terminalreporter) -> dict[str, tuple[str, float]]:
    """nombre.py -> (passed|failed|skipped, segundos del 'call')."""
    vistos: dict[str, tuple[str, float]] = {}
    for clave in ("passed", "failed", "skipped", "error"):
        for rep in terminalreporter.stats.get(clave, []):
            if rep.when not in ("call", "setup"):
                continue
            if clave == "passed" and rep.when != "call":
                continue
            nombre = Path(rep.nodeid.split("::", 1)[0]).name
            if not _SCRIPT_SUITE.match(nombre):
                continue
            estado = "passed" if clave == "passed" else "failed" if clave in ("failed", "error") else "skipped"
            dur = float(rep.duration or 0) if rep.when == "call" else 0.0
            prev = vistos.get(nombre)
            if prev is None or _PRIORIDAD_ESTADO[estado] >= _PRIORIDAD_ESTADO[prev[0]]:
                vistos[nombre] = (estado, dur if dur or not prev else prev[1])
    return vistos


@pytest.hookimpl(trylast=True)
def pytest_terminal_summary(terminalreporter, exitstatus, config):
    """Tabla final al correr la suite con 00_correr_todos_web.py (KW_RESUMEN_SUITE=1)."""
    if os.getenv("KW_RESUMEN_SUITE") != "1":
        return
    orden = _archivos_suite_en_orden(config)
    if not orden:
        return
    resultados = _recolectar_resultados_suite(terminalreporter)
    ancho = max(len(n) for n in orden)
    ok = fail = omitidos = 0
    total_s = 0.0
    terminalreporter.write_sep("=", "RESUMEN SUITE (por script)", bold=True)
    for nombre in orden:
        if nombre not in resultados:
            marca, dur_txt = "—", "—"
            omitidos += 1
        else:
            estado, dur = resultados[nombre]
            marca = "✓" if estado == "passed" else "✗" if estado == "failed" else "—"
            if estado == "passed":
                ok += 1
                total_s += dur
            elif estado == "failed":
                fail += 1
                total_s += dur
            else:
                omitidos += 1
            dur_txt = _duracion_legible(int(round(dur))) if dur > 0 else "—"
        terminalreporter.write_line(f" {marca}  {nombre.ljust(ancho)}  {dur_txt}")
    partes = [f"{ok} pasaron", f"{fail} fallaron"]
    if omitidos:
        partes.append(f"{omitidos} no corridos")
    terminalreporter.write_line(
        " · ".join(partes) + f" · tiempo en tests {_duracion_legible(int(round(total_s)))}",
        bold=True,
    )


_NOMBRE_SUITE = ""


def _nombre_suite(items) -> str:
    """KW_SUITE manda. Si no: un solo script -> su nombre sin ##R_/##A_; solo R -> registrado; solo A -> anonimo; mezcla -> completa."""
    fijo = os.getenv("KW_SUITE", "").strip()
    if fijo:
        return fijo
    scripts = sorted({Path(i.nodeid.split("::", 1)[0]).name for i in items})
    if len(scripts) == 1:
        return re.sub(r"^[0-9]{2}[RA]_", "", Path(scripts[0]).stem).replace("_", "-")
    tipos = {n[2] for n in scripts if _SCRIPT_SUITE.match(n)}
    return {"R": "registrado", "A": "anonimo"}.get("".join(tipos), "completa")


def pytest_collection_finish(session):
    global _NOMBRE_SUITE
    _NOMBRE_SUITE = _nombre_suite(session.items)


def pytest_unconfigure(config):
    """Al terminar, reporte.html pasa a HTML estático (filas escritas, sin JS): un solo archivo, apto para subir a la página."""
    ruta = getattr(config.option, "htmlpath", None)
    if not ruta or not Path(ruta).is_file():
        return
    try:
        import generar_informe_estatico
        generar_informe_estatico.convertir_en_sitio(Path(ruta))
    except Exception as error:  # el reporte.html original se conserva
        print(f"⚠️ No se pudo convertir {ruta} a informe estático: {error}")


def pytest_html_results_summary(prefix, summary, postfix):
    ahora = datetime.now()
    configuracion = {
        "cliente": escape(CLIENT_NAME),
        "ambiente": escape(config.nombre_ambiente()),
        "plataforma": escape(TEST_PLATFORM),
        "suite": escape(_NOMBRE_SUITE or "—"),
        "fecha": ahora.strftime("%d/%m/%Y"),
        "duracion": _duracion_legible(int(time.time() - SESSION_START_TIME)),
        "iconos": ICONOS_ESTADO,
    }
    # "</" escapado: evita que un valor cierre el <script> antes de tiempo
    configuracion_js = json.dumps(configuracion, ensure_ascii=False).replace("</", "<\\/")

    prefix.extend([
        f"""
        <style>
        #results-table tr.collapsible td.col-result {{
            background-image: url('data:image/png;base64,{CLIENT_LOGO_B64}');
        }}
        </style>

        <div id="video-modal" class="video-modal">
            <div class="video-modal__backdrop" onclick="cerrarModalVideo()"></div>
            <div class="video-modal__box">
                <button type="button" class="video-modal__close" onclick="cerrarModalVideo()">✕</button>
                <video id="video-modal__player" controls></video>
            </div>
        </div>

        <script>
        const CONFIG = {configuracion_js};
        </script>
        <script>
{_js_dashboard()}
        </script>
        """
    ])

"""
Helpers Playwright de KOBE Web (estructura portada de MULTICINES/utils/pw_helpers.py).

Lo que se mantiene de Multicines: Flujo + StepTracker (steps_*.json, evidencia por paso, video en
videos/<test>.webm que lee el dashboard) y abrir_flujo() con sync_playwright.

Lo que cambia por las reglas del proyecto:
  - Sin pausas ni wait_for_timeout: auto-waiting + expect() con timeout corto.
  - Un click solo se repite si el estado esperado NO cambió (click_y_verificar).
  - Todos los helpers reciben `timeout` en ms.
  - Trace nativo (trace.zip) cuando el test falla.
  - Sin evasión de detección de bots (Multicines ocultaba navigator.webdriver).
  - Evidencias en evidencias/ en vez de sueltas en la raíz.
"""
import json
import re
import shutil
import time
from contextlib import contextmanager
from typing import Optional

from playwright.sync_api import Locator, Page, expect, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

import config


def nombre_seguro(nombre: str) -> str:
    return re.sub(r"[^\w-]", "_", nombre)


# ─────────── Reporte por pasos ───────────
class StepTracker:
    def __init__(self, nombre: str):
        self.nombre = nombre_seguro(nombre)
        self.steps: list[dict] = []
        self.inicio = time.time()
        config.DIR_EVIDENCIAS.mkdir(parents=True, exist_ok=True)

    @property
    def ruta_json(self):
        return config.DIR_EVIDENCIAS / f"steps_{self.nombre}.json"

    def add_step(self, etiqueta: str, descripcion: str, duracion_s: float,
                 page: Optional[Page] = None, status: str = "PASSED") -> None:
        numero = len(self.steps) + 1
        imagen = f"evidencia_{self.nombre}_paso_{numero}.png"
        if page is not None:
            try:
                page.screenshot(path=str(config.DIR_EVIDENCIAS / imagen))
            except Exception:  # la captura es evidencia, nunca debe tapar el error real
                imagen = None
        else:
            imagen = None
        self.steps.append({"step": numero, "type": etiqueta, "description": descripcion,
                           "duration": f"{round(duracion_s, 2)}s", "status": status, "screenshot": imagen})
        self.ruta_json.write_text(json.dumps(self.steps, ensure_ascii=False, indent=4), encoding="utf-8")

    def imprimir_resumen(self) -> None:
        print("\n" + "=" * 70)
        print(f"RESUMEN DE EJECUCIÓN: {self.nombre}")
        for s in self.steps:
            icono = "✅" if s["status"] == "PASSED" else "❌"
            print(f"{icono} Paso {s['step']:>2} [{s['type']}] {s['description']} ({s['duration']})")


# ─────────── Flujo: navegador + página + pasos + video + trace ───────────
class Flujo:
    def __init__(self, nombre, browser, context, page, tracker, grabar: bool):
        self.nombre = nombre
        self.browser = browser
        self.context = context
        self.page = page
        self.tracker = tracker
        self.url: Optional[str] = None   # URL de prueba (la usa el dashboard)
        self.video_path = None
        self.trace_path = None
        self.fallo = False
        self._grabar = grabar
        self._paginas = [page]
        self._finalizado = False
        context.on("page", self._registrar_pagina)

    def _registrar_pagina(self, pagina) -> None:  # Playwright no acepta métodos built-in como handler
        self._paginas.append(pagina)

    @contextmanager
    def paso(self, descripcion: str, etiqueta: Optional[str] = None):
        """Mide el paso y toma captura al terminar. Si falla, deja evidencia y relanza el error ORIGINAL."""
        etiqueta = etiqueta or f"PASO_{len(self.tracker.steps) + 1}"
        print(f"▶ {etiqueta}: {descripcion}")
        t0 = time.time()
        try:
            yield
        except BaseException as exc:
            self.fallo = True
            self.tracker.add_step(etiqueta, f"Fallo en '{descripcion}': {exc}"[:1500],
                                  time.time() - t0, self.page, status="FAILED")
            raise
        else:
            self.tracker.add_step(etiqueta, descripcion, time.time() - t0, self.page)

    def finalizar(self, fallo: Optional[bool] = None) -> None:
        """Guarda el trace (solo si falló), cierra el contexto (Playwright termina de escribir el video),
        mueve el video a videos/<test>.webm y cierra el navegador. Idempotente: el dashboard la llama
        antes de leer el video y abrir_flujo() otra vez al salir."""
        if self._finalizado:
            return
        self._finalizado = True
        fallo = self.fallo if fallo is None else fallo
        try:
            self.url = self.url or self.page.url
        except Exception:
            pass
        self.tracker.imprimir_resumen()
        if self._grabar:
            try:
                if fallo:
                    self.trace_path = config.DIR_EVIDENCIAS / f"trace_{self.nombre}.zip"
                    self.context.tracing.stop(path=str(self.trace_path))
                else:
                    self.context.tracing.stop()
            except Exception as exc:
                print(f"⚠️ No se pudo guardar el trace: {exc}")
        videos = []
        for pagina in self._paginas:
            try:
                videos.append(pagina.video)
            except Exception:
                videos.append(None)
        try:
            self.context.close()
        except Exception:
            pass
        config.DIR_VIDEOS.mkdir(parents=True, exist_ok=True)
        rutas = []
        for i, video in enumerate(videos):
            if video is None:
                continue
            try:
                sufijo = "" if i == 0 else f"_ventana{i + 1}"
                destino = config.DIR_VIDEOS / f"{self.nombre}{sufijo}.webm"
                destino.unlink(missing_ok=True)
                shutil.move(video.path(), destino)
                rutas.append(destino)
            except Exception as exc:
                print(f"⚠️ No se pudo guardar el video de la ventana {i + 1}: {exc}")
        self.video_path = rutas[0] if rutas else None
        try:
            self.browser.close()
        except Exception:
            pass


@contextmanager
def abrir_flujo(nombre: str, storage_state=None, grabar: bool = True, headless: Optional[bool] = None):
    """Abre Chromium y devuelve un Flujo. `storage_state`: sesión guardada del usuario registrado.
    `grabar=False`: sin video ni trace (ej. el login de setup, para no dejar datos en artefactos)."""
    nombre = nombre_seguro(nombre)
    config.DIR_GRABACION_TMP.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=config.HEADLESS if headless is None else headless)
        opciones = {"viewport": config.VIEWPORT, "permissions": [], "locale": "es-CO"}
        if storage_state:
            opciones["storage_state"] = str(storage_state)
        if grabar:
            opciones.update(record_video_dir=str(config.DIR_GRABACION_TMP), record_video_size=config.VIEWPORT)
        context = browser.new_context(**opciones)
        context.set_default_timeout(config.TIMEOUT_ACCION_MS)
        context.set_default_navigation_timeout(config.TIMEOUT_NAVEGACION_MS)
        if grabar:
            context.tracing.start(screenshots=True, snapshots=True)
        flujo = Flujo(nombre, browser, context, context.new_page(), StepTracker(nombre), grabar)
        try:
            yield flujo
        finally:
            flujo.finalizar()


# ─────────── Utilidades de locators (sin sleeps) ───────────
def existe(loc: Locator, timeout: int = config.TIMEOUT_EXPECT_MS, estado: str = "visible") -> bool:
    """True si el locator llega a `estado` dentro de `timeout` ms. Para ramas opcionales, no para validar."""
    try:
        loc.first.wait_for(state=estado, timeout=timeout)
        return True
    except PlaywrightTimeout:
        return False


def resaltar(el: Locator) -> None:
    """Borde rojo para que el paso se vea en el video. Sin espera: no sincroniza nada."""
    try:
        el.evaluate("e => { e.style.outline = '3px solid #FF3B30'; e.style.outlineOffset = '2px'; }")
    except Exception:
        pass


def click_js(el: Locator) -> None:
    el.evaluate("e => e.click()")


def click_visible(loc: Locator, timeout: int = config.TIMEOUT_ACCION_MS) -> Locator:
    """Espera a que esté visible (auto-waiting), lo resalta y hace click real. Sin reintentos ciegos."""
    expect(loc).to_be_visible(timeout=timeout)
    resaltar(loc)
    loc.click(timeout=timeout)
    return loc


def click_y_verificar(loc_boton: Locator, loc_destino: Locator, timeout: int = config.TIMEOUT_ACCION_MS,
                      reintentos: int = 1) -> None:
    """Click y verifica que la pantalla cambió (aparece `loc_destino`). Solo si NO cambió, otro click real.
    Si se agotan los intentos, propaga el error original de expect()."""
    for intento in range(reintentos + 1):
        click_visible(loc_boton, timeout)
        try:
            expect(loc_destino.first).to_be_visible(timeout=timeout)
            return
        except AssertionError:
            if intento == reintentos:
                raise
            print(f"⚠️ La pantalla no cambió tras el click (intento {intento + 1}); se repite el click.")


def marcar_checkbox_robusto(loc: Locator, timeout: int = config.TIMEOUT_ACCION_MS) -> Locator:
    """Marca el checkbox y verifica en pantalla que quedó marcado."""
    expect(loc).to_be_visible(timeout=timeout)
    resaltar(loc)
    if not loc.is_checked():
        loc.click(timeout=timeout)
    expect(loc).to_be_checked(timeout=config.TIMEOUT_EXPECT_MS)
    return loc


def click_carrusel_js(el: Locator, timeout: int = config.TIMEOUT_ACCION_MS) -> None:
    """Carruseles tipo Swiper (usan transforms, no scroll nativo): centra el slide y click por JS.
    MEJOR ESFUERZO hasta confirmar con el HTML que el sitio usa Swiper."""
    el.wait_for(state="attached", timeout=timeout)
    el.evaluate("e => e.scrollIntoView({block: 'nearest', inline: 'center'})")
    resaltar(el)
    click_js(el)


def leer_numero(loc: Locator, timeout: int = config.TIMEOUT_EXPECT_MS) -> int:
    """Lee el número que muestra el contador en pantalla (fuente de verdad, no el éxito del click)."""
    texto = (loc.inner_text(timeout=timeout) or "").strip()
    if not texto.isdigit():
        raise AssertionError(f"El contador muestra '{texto}', no un número")
    return int(texto)


def ajustar_cantidad(boton_mas: Locator, boton_menos: Locator, valor: Locator, objetivo: int,
                     timeout: int = config.TIMEOUT_ACCION_MS) -> int:
    """Lleva el contador a `objetivo`, leyendo el valor en pantalla tras CADA click.
    `valor` debe estar filtrado por el mismo ancestro que los botones (clases compartidas)."""
    actual = leer_numero(valor)
    clicks_maximos = abs(objetivo - actual) + 2  # acotado: nunca un bucle abierto
    for _ in range(clicks_maximos):
        if actual == objetivo:
            return actual
        boton = boton_mas if actual < objetivo else boton_menos
        click_visible(boton, timeout)
        esperado = actual + (1 if actual < objetivo else -1)
        try:
            expect(valor).to_have_text(str(esperado), timeout=config.TIMEOUT_EXPECT_MS)
        except AssertionError:
            pass  # el click no movió el contador (debounce): el siguiente click real lo reintenta
        actual = leer_numero(valor)
    if actual != objetivo:
        raise AssertionError(f"Se pidió cantidad {objetivo} y el contador quedó en {actual}")
    return actual


def buscar_scope(page: Page, fabrica_locator, timeout: int = config.TIMEOUT_EXPECT_MS):
    """Devuelve el Page o el Frame (iframe de pasarela) donde existe el elemento.
    `fabrica_locator`: scope -> Locator."""
    if existe(fabrica_locator(page), timeout, "attached"):
        return page
    for frame in page.frames:
        if frame != page.main_frame and existe(fabrica_locator(frame), timeout, "attached"):
            return frame
    return None

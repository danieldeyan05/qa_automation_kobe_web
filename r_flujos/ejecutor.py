"""Playwright: abre el navegador, ejecuta los pasos del flujo y genera evidencias."""
import os
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Callable

from playwright.sync_api import sync_playwright

import config
from r_flujos import ctx, entorno
from r_flujos.ctx import ProveedorOTP
from r_flujos.reporte import RastreadorPasos


def ejecutar_flujo(
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    pasos_login: Callable,
    *,
    usar_sesion_guardada: bool = False,
) -> None:
    """Una sola corrida: si falla, se propaga el error original (sin reintentar el flujo completo)."""
    carpeta = ctx.CARPETA_EVIDENCIAS / f"{ctx.NOMBRE_TEST}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    _una_corrida(url, correo, obtener_otp, pasos_login, carpeta, usar_sesion_guardada=usar_sesion_guardada)


def _una_corrida(
    url: str,
    correo: str,
    obtener_otp: ProveedorOTP,
    pasos_login: Callable,
    carpeta: Path,
    *,
    usar_sesion_guardada: bool = False,
) -> None:
    tracker = RastreadorPasos(ctx.TITULO_TEST, carpeta)
    ruta_traza = carpeta / "trace.zip"
    with sync_playwright() as p:
        segundo_plano = os.getenv("HEADLESS", "0") == "1"  # 1 = sin ventana (lo fija 00_correr_todos_web.py)
        navegador = p.chromium.launch(
            headless=segundo_plano,
            slow_mo=ctx.SLOW_MO_MS,
            args=["--start-maximized", "--deny-permission-prompts"],
        )
        opciones_contexto: dict = {
            **({"viewport": {"width": 1920, "height": 1080}} if segundo_plano else {"no_viewport": True}),
            "record_video_dir": str(carpeta / "video"),
        }
        if usar_sesion_guardada:
            ruta = config.RUTA_ESTADO_SESION
            if ruta.exists() and entorno._sesion_es_del_host(url, ruta):
                opciones_contexto["storage_state"] = str(ruta)
            else:
                print("   Sin sesión guardada válida para este host; el flujo hará login si hace falta.")
        contexto = navegador.new_context(**opciones_contexto)
        contexto.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = contexto.new_page()
        tracker.page = page
        exito = False
        try:
            pasos_login(page, url, correo, obtener_otp, tracker)
            exito = True  # si no hubo excepción, la corrida fue exitosa
        finally:
            contexto.tracing.stop(path=None if exito else str(ruta_traza))
            video = page.video
            contexto.close()
            navegador.close()
            tracker.imprimir_resumen()
            tracker.generar_reporte_html(
                Path(video.path()) if video else None,
                None if exito else ruta_traza,
            )


@contextmanager
def consola_libre(pytestconfig):
    captura = pytestconfig.pluginmanager.getplugin("capturemanager")
    if captura is None:
        yield
        return
    captura.suspend_global_capture(in_=True)
    try:
        yield
    finally:
        captura.resume_global_capture()

"""Convierte el reporte.html de pytest-html en HTML ESTÁTICO, con la misma estructura que el informe de
Multicines (compra-mixta): top-bar, metadata, tabla con filas reales y evidencias debajo.

Por qué: pytest-html guarda las pruebas en un JSON (data-jsonblob) y las dibuja con JavaScript; un lector que
solo lee el HTML (como la página donde lo subes) no ve ninguna fila.

Es automático: conftest.py (pytest_unconfigure) lo llama al terminar pytest y deja UN solo archivo, reporte.html,
ya estático. No hace falta correrlo a mano; si quieres reconvertir uno viejo:
  python generar_informe_estatico.py [--entrada reporte.html] [--salida reporte.html] [--suite NOMBRE]
Si el archivo ya es estático no hace nada. Videos y reporte del flujo se enlazan con rutas relativas.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
ETIQUETAS = {"passed": "✔ Aprobado", "failed": "✘ Fallido", "skipped": "➖ Omitido", "warning": "⚠ Advertencia"}


def _fecha(texto: str) -> str:
    """'Jueves 26 de noviembre del 2026' -> '26/11/2026' (si ya viene dd/mm/aaaa, se deja)."""
    m = re.search(r"(\d{1,2}) de (\w+) del (\d{4})", texto)
    if m and m.group(2).lower() in MESES:
        return f"{int(m.group(1)):02d}/{MESES.index(m.group(2).lower()) + 1:02d}/{m.group(3)}"
    return texto


def _config(texto: str) -> dict:
    m = re.search(r"const CONFIG = (\{.*?\});\n", texto, re.S)
    return json.loads(m.group(1)) if m else {}


def _celda(celdas: list, clase: str) -> str:
    return next((c for c in celdas if f'class="{clase}' in c), "")


def _texto(fragmento: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragmento)).strip()


def _extras(prueba: dict) -> str:
    partes = []
    for ex in prueba.get("extras", []):
        contenido = ex.get("content", "")
        if ex.get("format_type") == "html":
            partes.append(re.sub(r'\s*onclick="openLightbox\(this\.src\)"', "", contenido))
    log = (prueba.get("log") or "").strip()
    if prueba.get("result") in ("Failed", "Error") and log and log != "No log output captured.":
        partes.append('<div style="margin: 12px auto; max-width: 960px;"><pre style="white-space: pre-wrap; '
                      'background: #fef2f2; border: 1px solid #fecaca; border-radius: 8px; padding: 12px; '
                      f'font-size: 12px; color: #7f1d1d;">{html.escape(log)}</pre></div>')
    return "\n".join(partes)


def construir(entrada: Path, css: str, suite: str) -> str:
    texto = entrada.read_text(encoding="utf-8")
    m = re.search(r'data-jsonblob="([^"]*)"', texto)
    if not m:
        raise SystemExit(f"{entrada.name}: no encontré data-jsonblob (¿es un reporte.html de pytest-html 4?)")
    datos = json.loads(html.unescape(m.group(1)))
    cfg = _config(texto)
    suite = suite or cfg.get("suite") or "completa"

    filas, extras = [], []
    for i, prueba in enumerate(datos["tests"].values(), 1):
        prueba = prueba[-1]  # el último intento de cada test
        celdas = prueba["resultsTableRow"]
        nombre = _texto(_celda(celdas, "col-testId"))
        plataforma = _texto(_celda(celdas, "col-plataforma")) or cfg.get("plataforma", "Web")
        hms = re.match(r"(\d+):(\d+):(\d+)", prueba["duration"])  # pytest-html: "00:01:13" o "35 ms"
        segundos = int(hms[1]) * 3600 + int(hms[2]) * 60 + int(hms[3]) if hms else 0
        por_resultado = {"Passed": "passed", "Failed": "failed", "Error": "failed", "Skipped": "skipped"}
        estado = (re.search(r'data-filter="(\w+)"', _celda(celdas, "col-estado-cell"))
                  or [None, por_resultado.get(prueba.get("result"), "warning")])[1]
        video = re.search(r"abrirModalVideo\(\\?'([^']+?)\\?'\)", _celda(celdas, "col-video"))
        boton = (f'<a href="{video.group(1)}" target="_blank" class="video-btn">🎬 Ver Video</a>' if video
                 else '<span class="video-btn video-btn--empty">Sin video</span>')
        enlaces = " ".join(f'<a href="{href}" target="_blank" class="col-links__extra url">{html.escape(_texto(rotulo))}</a>'
                           for href, rotulo in re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', _celda(celdas, "col-links"), re.S))
        filas.append(f"""
        <tr>
          <td class="col-result" style="text-align:center;">{i}</td>
          <td class="col-testId"><strong>{html.escape(nombre)}</strong></td>
          <td class="col-plataforma" style="text-align:center;">{html.escape(plataforma)}</td>
          <td class="col-duration" style="text-align:center;">{segundos}s</td>
          <td class="col-estado-cell" style="text-align:center;"><span class="status-pill" data-filter="{estado}">{ETIQUETAS.get(estado, estado)}</span></td>
          <td class="col-video" style="text-align:center;">{boton}</td>
          <td class="col-links" style="text-align:center;">
            {enlaces}
          </td>
        </tr>""")
        extras.append(_extras(prueba))

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <title>Proyectos Corporativos - TRD Global</title>
  <style>{css}</style>
</head>
<body>
  <div class="top-bar">
    <div class="top-bar-brand-box">
      <span class="brand-trd">TRD</span>
      <span class="brand-sub">GLOBAL</span>
    </div>
    <span class="top-bar-title">PROYECTOS CORPORATIVOS</span>
  </div>

  <div class="run-info-row">
    <div class="run-info-pills">
      <span class="info-pill">📅 Ejecución: <strong>{html.escape(_fecha(cfg.get("fecha", "")))}</strong></span>
      <span class="info-pill">🕐 Duración: <strong>{html.escape(cfg.get("duracion", ""))}</strong></span>
    </div>
  </div>

  <div class="corporate-env-card">
    <div class="env-card-header">📌 METADATA EJECUCIÓN DE LAS PRUEBAS</div>
    <div class="env-card-grid">
      <div class="env-item"><span class="env-label">Proyecto</span><span class="env-value">{html.escape(cfg.get("cliente", "KOBE"))}</span></div>
      <div class="env-item"><span class="env-label">Suite</span><span class="env-value">{html.escape(suite)}</span></div>
      <div class="env-item"><span class="env-label">Ambiente</span><span class="env-value">{html.escape(cfg.get("ambiente", ""))}</span></div>
      <div class="env-item"><span class="env-label">Plataforma</span><span class="env-value">{html.escape(cfg.get("plataforma", "Web"))} / Playwright</span></div>
    </div>
  </div>

  <table id="results-table">
    <thead>
      <tr>
        <th>#</th>
        <th>PRUEBA</th>
        <th>PLATAFORMA</th>
        <th>DURACIÓN</th>
        <th>ESTADO</th>
        <th>VIDEO</th>
        <th>ENLACES</th>
      </tr>
    </thead>
    <tbody>{"".join(filas)}
    </tbody>
  </table>

  <div class="extras-container">
{chr(10).join(extras)}
  </div>
</body>
</html>
"""


def convertir_en_sitio(ruta: Path, suite: str = "") -> bool:
    """Reemplaza `ruta` por su versión estática. False si ya lo era (no tiene data-jsonblob)."""
    if "data-jsonblob" not in ruta.read_text(encoding="utf-8"):
        return False
    css = (RAIZ / "style.css").read_text(encoding="utf-8")
    ruta.write_text(construir(ruta, css, suite), encoding="utf-8")  # construir() ya leyó todo antes de escribir
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrada", default=str(RAIZ / "reporte.html"))
    ap.add_argument("--salida", default="", help="por defecto reemplaza la entrada")
    ap.add_argument("--suite", default="")
    a = ap.parse_args()
    entrada = Path(a.entrada)
    if not a.salida or Path(a.salida) == entrada:
        print(f"✔ {entrada.name} convertido a estático" if convertir_en_sitio(entrada, a.suite)
              else f"= {entrada.name} ya es estático")
        return 0
    css = (RAIZ / "style.css").read_text(encoding="utf-8")
    salida = Path(a.salida)
    salida.write_text(construir(entrada, css, a.suite), encoding="utf-8")
    print(f"✔ {salida.name} ({salida.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

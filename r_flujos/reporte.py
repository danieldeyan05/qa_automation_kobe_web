"""RastreadorPasos y reporte HTML."""
import base64
import json
import time
from contextlib import contextmanager
from datetime import datetime
from html import escape
from pathlib import Path

from playwright.sync_api import Page

def _css_tarjeta_orden() -> str:
    """Bloque de la tarjeta de orden de style.css (así el reporte standalone reutiliza el mismo estilo)."""
    ruta = Path(__file__).resolve().parent.parent / "style.css"
    try:
        texto = ruta.read_text(encoding="utf-8")
    except OSError:
        return ""
    marca = texto.find("TARJETA DE RESUMEN DE ORDEN")
    if marca < 0:
        return ""
    return texto[texto.rfind("/***", 0, marca):]


def _tipo_entrega(titulo: str) -> str:
    t = titulo.lower()
    if "recoger" in t or "pickup" in t:
        return "Recoger en restaurante"
    if "domicilio" in t or "delivery" in t:
        return "Domicilio"
    return "—"


def _tarjeta_orden(titulo: str, datos: dict) -> str:
    """Tarjeta con código de pedido, total y tipo de entrega. Solo si el flujo llegó a leer el código."""
    codigo = datos.get("Código de pedido")
    if not codigo:
        return ""
    total = datos.get("Total a pagar", "—")
    return (
        '<div class="order-summary-card">'
        '<div class="order-card-title">Resumen del pedido</div>'
        '<div class="order-card-grid">'
        f'<div class="order-card-box"><span class="order-card-label">Código de pedido</span>'
        f'<span class="order-card-value font-code">{escape(codigo)}</span></div>'
        f'<div class="order-card-box"><span class="order-card-label">Total</span>'
        f'<span class="order-card-value text-success">{escape(total)}</span></div>'
        f'<div class="order-card-box"><span class="order-card-label">Tipo de entrega</span>'
        f'<span class="order-badge">{escape(_tipo_entrega(titulo))}</span></div>'
        '</div></div>'
    )


class RastreadorPasos:
    def __init__(self, titulo: str, carpeta: Path):
        self.titulo = titulo
        self.carpeta = carpeta
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.pasos: list[dict] = []
        self.inicio = time.time()
        self.page: Page | None = None
        self.datos: dict[str, str] = {}  # resultado del flujo (código de pedido, URL, etc.)

    @contextmanager
    def paso(self, codigo: str, descripcion: str):
        inicio = time.time()
        try:
            yield
        except Exception as error:
            self._registrar(codigo, descripcion, inicio, "FAILED", f"{type(error).__name__}: {error}")
            raise  # se detiene y propaga la excepción original
        self._registrar(codigo, descripcion, inicio, "PASSED")

    def _registrar(self, codigo, descripcion, inicio, estado, error=None):
        numero = len(self.pasos) + 1
        captura = None
        if self.page is not None and not self.page.is_closed():
            ruta = self.carpeta / f"paso_{numero:02d}_{codigo}.png"
            try:
                self.page.screenshot(path=str(ruta))
                captura = ruta.name
            except Exception as e:
                print(f"⚠️ No se pudo guardar captura: {e}")
        duracion = round(time.time() - inicio, 2)
        self.pasos.append({"paso": numero, "codigo": codigo, "descripcion": descripcion,
                           "duracion": f"{duracion}s", "estado": estado, "captura": captura, "error": error})
        icono = "✅" if estado == "PASSED" else "❌"
        print(f"{icono} {codigo} {descripcion} ({duracion}s)")
        try:
            (self.carpeta / "pasos.json").write_text(
                json.dumps(self.pasos, ensure_ascii=False, indent=4), encoding="utf-8")
        except Exception as e:
            print(f"⚠️ No se pudo guardar JSON de pasos: {e}")

    def imprimir_resumen(self):
        print("\n" + "=" * 70)
        print(f"RESUMEN DE EJECUCIÓN: {self.titulo}")
        print("=" * 70)
        for s in self.pasos:
            icono = "✅" if s["estado"] == "PASSED" else "❌"
            print(f"{icono} Paso {s['paso']:>2} [{s['codigo']}] {s['descripcion']} ({s['duracion']})")
            if s["error"]:
                print(f"    -> {s['error'].splitlines()[0]}")
        print("-" * 70)
        for clave, valor in self.datos.items():
            print(f"🧾 {clave}: {valor}")
        print(f"Duración total: {round(time.time() - self.inicio, 2)}s | Pasos registrados: {len(self.pasos)}")
        print(f"Evidencias: {self.carpeta.resolve()}")
        print("=" * 70 + "\n")

    @staticmethod
    def _a_base64(ruta: Path):
        try:
            return base64.b64encode(ruta.read_bytes()).decode("ascii")
        except Exception as e:
            print(f"⚠️ No se pudo leer '{ruta}' para embeber en el reporte: {e}")
            return None

    def generar_reporte_html(self, ruta_video: Path | None = None, ruta_traza: Path | None = None) -> Path:
        aprobados = sum(1 for s in self.pasos if s["estado"] == "PASSED")
        fallidos = len(self.pasos) - aprobados
        filas = []
        for s in self.pasos:
            color = "#16a34a" if s["estado"] == "PASSED" else "#dc2626"
            icono = "✅" if s["estado"] == "PASSED" else "❌"
            img = '<em style="color:#999;">Sin captura</em>'
            if s["captura"]:
                b64 = self._a_base64(self.carpeta / s["captura"])
                if b64:
                    img = (f'<img src="data:image/png;base64,{b64}" alt="Paso {s["paso"]}" '
                           'style="max-width:100%;border:1px solid #ddd;border-radius:6px;margin-top:6px;">')
            error = (f'<pre style="white-space:pre-wrap;background:#fef2f2;color:#991b1b;padding:8px;'
                     f'border-radius:6px;">{escape(s["error"])}</pre>') if s["error"] else ""
            filas.append(f"""
            <div style="border:1px solid #e5e7eb;border-radius:8px;padding:14px;margin-bottom:14px;">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                    <strong style="color:{color};">{icono} Paso {s['paso']} — [{escape(s['codigo'])}]</strong>
                    <span style="color:#666;font-size:0.9em;">{s['duracion']}</span>
                </div>
                <p style="margin:6px 0 0 0;">{escape(s['descripcion'])}</p>
                {error}{img}
            </div>""")
        video = ""
        if ruta_video and ruta_video.exists():
            b64 = self._a_base64(ruta_video)
            if b64:
                video = f"""
    <h2>🎥 Video de la ejecución</h2>
    <video controls style="max-width:100%;border-radius:8px;margin-bottom:24px;">
        <source src="data:video/webm;base64,{b64}" type="video/webm">
        Tu navegador no soporta la reproducción de video embebido.
    </video>"""
        traza = (f'<p>🧭 Trace: <code>{escape(str(ruta_traza.resolve()))}</code> — abrir con '
                 f'<code>playwright show-trace</code></p>') if ruta_traza and ruta_traza.exists() else ""
        datos = ""
        if self.datos:
            filas_datos = "".join(f"<tr><th style='text-align:left;padding:4px 12px 4px 0;'>{escape(k)}</th>"
                                  f"<td style='padding:4px 0;'><strong>{escape(v)}</strong></td></tr>"
                                  for k, v in self.datos.items())
            datos = f"<h2>🧾 Resultado</h2><table style='margin-bottom:16px;'>{filas_datos}</table>"
        tarjeta = _tarjeta_orden(self.titulo, self.datos)
        css_tarjeta = _css_tarjeta_orden() if tarjeta else ""
        html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"><title>Reporte de ejecución - {escape(self.titulo)}</title><style>{css_tarjeta}</style></head>
<body style="font-family:Arial,Helvetica,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#111;">
    <h1>Reporte de ejecución: {escape(self.titulo)}</h1>
    <p>
        Duración total: <strong>{round(time.time() - self.inicio, 2)}s</strong> |
        Pasos: <strong>{len(self.pasos)}</strong> |
        <span style="color:#16a34a;">✅ {aprobados} aprobados</span> |
        <span style="color:#dc2626;">❌ {fallidos} fallidos</span>
    </p>
    {tarjeta}{datos}{traza}{video}
    <h2>Pasos ejecutados</h2>
    {''.join(filas)}
</body>
</html>"""
        ruta = self.carpeta / "reporte.html"
        try:
            ruta.write_text(html, encoding="utf-8")
            print(f"📄 Reporte HTML generado (capturas y video embebidos): {ruta.resolve()}")
        except Exception as e:
            print(f"⚠️ No se pudo generar el reporte HTML: {e}")
        return ruta



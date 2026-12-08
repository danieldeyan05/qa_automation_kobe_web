# KOBE Web – Automatización E2E

Automatización E2E de KOBE Web con Python, Playwright, pytest y reporte ejecutivo TRD Global.

## Pendiente de configurar

1. `config.py`: URLs de producción y staging cuando existan.
2. `.env`: variables con prefijo `KW_` (no se sube al repo).
3. Scripts `##R_*.py` según los flujos del sitio (ver `pytest.ini`).

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

## Ejecución

```powershell
python -m pytest
```

Genera `reporte.html`, `evidencias/` y `videos/` (ignorados por git).

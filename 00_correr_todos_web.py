"""Ejecuta todos los ##R_/##A_*.py con pytest, en segundo plano, preguntando UNA sola vez (portado de EL CORRAL WEB).

Pregunta la URL (Enter usa la de desarrollo; [2] para pegar otra). El método de OTP (solo lo usa 01R) no se
pregunta: se toma de KW_MODO_OTP del .env o, si no está, gmail cuando hay credenciales y manual cuando no.
Las respuestas se pasan a pytest como variables de entorno (solo para esa corrida; el .env no se toca) y por eso
ningún test vuelve a preguntar.

Al terminar, pytest + conftest.py dejan UN informe en la raíz: reporte.html (dashboard TRD Global, estático, con
capturas, video y enlace al reporte.html de cada flujo), igual que en El Corral. Cada flujo deja además su
carpeta evidencias/<NOMBRE_TEST>_<fecha>/ con pasos, capturas, video y trace (si falló).

Uso:
  python 00_correr_todos_web.py            -> todos, en segundo plano
  python 00_correr_todos_web.py 20 22    -> solo 20A y 22A
  python 00_correr_todos_web.py --visible  -> con ventana (como el script individual)
  python 00_correr_todos_web.py -x         -> se detiene en el primer test que falle

Al terminar imprime un resumen: ✓/✗ por script y tiempo de cada uno.
"""
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))


def _cargar_env() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(RAIZ / ".env")  # override=False: lo que ya esté en el entorno manda, igual que en los scripts


def _elegir_scripts(numeros: list[str]) -> list[Path]:
    scripts = sorted(RAIZ.glob("[0-9][0-9][RA]_*_web.py"))  # R = registrado, A = anónimo/invitado
    if numeros:
        pedidos = {n.zfill(2) for n in numeros}
        scripts = [s for s in scripts if s.name[:2] in pedidos]
    if not scripts:
        raise SystemExit("No hay scripts ##R_/##A_*_web.py que correr")
    return scripts


def _fijar_url() -> str:
    """Una sola pregunta de URL para toda la suite. Los tests (y conftest) heredan KW_URL y no vuelven a preguntar."""
    from config import URL_DESARROLLO
    from r_flujos import entorno

    defecto = os.getenv("KW_URL", "").strip() or URL_DESARROLLO
    try:
        return entorno.elegir_url(defecto)  # deja KW_URL y KW_URL_FIJADA=1 en el entorno
    except EOFError:  # sin teclado (tarea programada, CI): se usa la URL por defecto
        os.environ["KW_URL"] = defecto
        os.environ["KW_URL_FIJADA"] = "1"
        print(f"\n   Sin consola interactiva: se usa {defecto}")
        return defecto


def _fijar_modo_otp(scripts: list[Path]) -> None:
    """Sin pregunta: .env > gmail si hay credenciales > manual. Solo importa si corre un ##R (01R)."""
    if not any(s.name[2] == "R" for s in scripts):
        return
    modo = os.getenv("KW_MODO_OTP", "").strip().lower()
    if modo not in ("manual", "gmail", "fijo"):
        hay_gmail = os.getenv("KW_GMAIL_CUENTA", "").strip() and os.getenv("KW_GMAIL_APP_PASSWORD", "").strip()
        modo = "gmail" if hay_gmail else "manual"
        os.environ["KW_MODO_OTP"] = modo
    print(f"▶ OTP: {modo}" + ("  (escribirás el código cuando 01R lo pida)" if modo == "manual" else ""))


def _validar_datos(scripts: list[Path]) -> None:
    """Falla ANTES de abrir navegadores si faltan datos del .env (mismas funciones que usan los scripts)."""
    from r_flujos import entorno

    if any("_compra_" in s.name for s in scripts):
        datos = entorno.datos_invitado()
        tipo, numero = entorno.datos_documento()
        print(f"▶ Comprador: {datos['nombre']} {datos['apellido']} | {tipo} ****{numero[-4:]} | {datos['correo']}")
    if any("tarjeta" in s.name for s in scripts):
        tarjeta = entorno.datos_tarjeta()
        print(f"▶ Tarjeta de prueba: ****{tarjeta['numero'][-4:]} vence {tarjeta['mes']}/{tarjeta['anio']}")


def main() -> int:
    argumentos = sys.argv[1:]
    visible = "--visible" in argumentos
    detener = "-x" in argumentos
    numeros = [a for a in argumentos if a.isdigit()]

    _cargar_env()
    scripts = _elegir_scripts(numeros)
    print("═" * 60 + f"\n SUITE KOBE: {len(scripts)} scripts | {'con ventana' if visible else 'segundo plano'}\n" + "═" * 60)
    for script in scripts:
        print(f"   {script.name}")
    _fijar_modo_otp(scripts)
    url = _fijar_url()
    print(f"▶ URL de prueba: {url}")
    _validar_datos(scripts)

    entorno = dict(os.environ)
    entorno["HEADLESS"] = "0" if visible else "1"
    entorno["KW_RESUMEN_SUITE"] = "1"
    entorno.setdefault("PYTHONUTF8", "1")  # consola de Windows: emojis/acentos sin UnicodeEncodeError
    comando = [sys.executable, "-m", "pytest", *(s.name for s in scripts)] + (["-x"] if detener else [])
    print("═" * 60 + "\n▶ Ejecutando...\n" + "═" * 60)
    codigo = subprocess.run(comando, cwd=RAIZ, env=entorno).returncode
    reporte = RAIZ / "reporte.html"
    if reporte.is_file():
        print(f"\n📊 Reporte de la suite: {reporte}")
    return codigo


if __name__ == "__main__":
    sys.exit(main())

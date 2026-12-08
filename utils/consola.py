"""Lectura por consola que funciona aunque pytest esté capturando la salida (sin necesidad de -s)."""
import sys
from contextlib import contextmanager

_gestor_captura = None


def registrar_gestor_captura(gestor) -> None:
    """Lo llama conftest.pytest_configure con el capturemanager de pytest."""
    global _gestor_captura
    _gestor_captura = gestor


@contextmanager
def _sin_captura():
    """Suspende la captura de pytest INCLUIDA la entrada estándar (in_=True); si no, input() lee de /dev/null."""
    if _gestor_captura is None:
        yield
        return
    _gestor_captura.suspend_global_capture(in_=True)
    try:
        yield
    finally:
        _gestor_captura.resume_global_capture()


def hay_consola() -> bool:
    """True si hay una terminal real para preguntar (python archivo.py, pytest en una terminal)."""
    with _sin_captura():
        try:
            return sys.stdin is not None and sys.stdin.isatty()
        except (ValueError, OSError):
            return False


def leer_consola(mensaje: str) -> str:
    with _sin_captura():
        return input(mensaje).strip()

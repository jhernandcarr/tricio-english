"""Arranque multiplataforma con un solo comando: `python run.py`.

Pasos (idempotentes):
  1. Verifica Python >= 3.10.
  2. Crea .venv si no existe.
  3. Instala requirements.txt en .venv.
  4. Copia .env.example a .env si falta.
  5. Re-ejecuta este mismo script DENTRO de .venv.
  6. Inicializa la BD, carga la semilla y lanza Uvicorn.
  7. Abre el navegador en http://localhost:<PORT>.

Para detección/cliente LLM y demás, no hace falta hacer nada: la app
autodetecta LM Studio, Ollama, vLLM y MLX-LM al arrancar.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"


def _is_windows() -> bool:
    return os.name == "nt"


def _venv_python() -> Path:
    return VENV / ("Scripts" if _is_windows() else "bin") / ("python.exe" if _is_windows() else "python")


def _running_in_venv() -> bool:
    try:
        return Path(sys.executable).resolve() == _venv_python().resolve()
    except Exception:
        return False


def _ensure_python_version() -> None:
    if sys.version_info < (3, 10):
        sys.stderr.write(
            f"Se requiere Python >= 3.10 (tienes {sys.version.split()[0]}). "
            "Instala una versión más reciente desde python.org y vuelve a intentarlo.\n"
        )
        sys.exit(1)


def _ensure_env_file() -> None:
    env = ROOT / ".env"
    example = ROOT / ".env.example"
    if not env.exists() and example.exists():
        shutil.copyfile(example, env)
        print(f"[setup] .env creado a partir de .env.example")


def _create_venv() -> None:
    if _venv_python().exists():
        return
    print(f"[setup] Creando entorno virtual en {VENV}…")
    subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])


def _install_requirements() -> None:
    """Instala dependencias núcleo. Usa una marca para no reinstalar siempre."""
    py = _venv_python()
    req = ROOT / "requirements.txt"
    stamp = VENV / ".installed.stamp"
    current_hash = req.read_bytes()
    if stamp.exists() and stamp.read_bytes() == current_hash:
        return
    print("[setup] Actualizando pip…")
    subprocess.check_call([str(py), "-m", "pip", "install", "--upgrade", "pip"])
    print("[setup] Instalando dependencias núcleo (puede tardar la primera vez)…")
    subprocess.check_call([str(py), "-m", "pip", "install", "-r", str(req)])
    stamp.write_bytes(current_hash)
    print("[setup] Dependencias instaladas.")


def _check_ffmpeg() -> None:
    if shutil.which("ffmpeg"):
        return
    msg = (
        "[aviso] ffmpeg no se encontró en el PATH. La app funciona igual, pero\n"
        "        para grabar/transcribir formatos comprimidos (webm/m4a) se\n"
        "        recomienda instalarlo:\n"
    )
    if sys.platform == "darwin":
        msg += "          macOS:   brew install ffmpeg\n"
    elif _is_windows():
        msg += "          Windows: winget install Gyan.FFmpeg   (o:  choco install ffmpeg)\n"
    else:
        msg += "          Linux:   sudo apt install ffmpeg     (o el gestor de paquetes de tu distro)\n"
    print(msg)


def _open_browser_later(url: str, delay: float = 1.4) -> None:
    def go():
        time.sleep(delay)
        try:
            webbrowser.open(url, new=2)
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()


def _bootstrap_and_relaunch() -> None:
    """Fase 1 (fuera del venv): preparar todo y re-ejecutarse dentro del venv."""
    _ensure_python_version()
    _create_venv()
    _install_requirements()
    _ensure_env_file()
    _check_ffmpeg()
    # Re-ejecutar este mismo script con el python del venv.
    cmd = [str(_venv_python()), str(Path(__file__).resolve()), *sys.argv[1:]]
    print(f"[setup] Lanzando dentro del venv: {' '.join(cmd)}")
    os.execv(cmd[0], cmd)


def _run_app_in_venv() -> None:
    """Fase 2 (dentro del venv): inicializar DB y lanzar Uvicorn."""
    _ensure_env_file()
    # pydantic-settings ya lee el .env directamente desde app/config.py.
    from app.config import settings  # type: ignore

    port = int(os.environ.get("PORT") or settings.port or 8000)
    url = f"http://localhost:{port}"

    _open_browser_later(url)
    print("=" * 64)
    print(f" C1 Speaking Trainer corriendo en {url}")
    print(" Pulsa Ctrl+C para detener.")
    print("=" * 64)

    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=port, reload=False, log_level="info")


def main() -> None:
    if not _running_in_venv() and VENV.exists() is False:
        _bootstrap_and_relaunch()
        return
    if not _running_in_venv():
        # Existe el venv pero estamos fuera: re-ejecutar dentro.
        _ensure_env_file()
        _install_requirements()
        cmd = [str(_venv_python()), str(Path(__file__).resolve()), *sys.argv[1:]]
        os.execv(cmd[0], cmd)
        return
    _run_app_in_venv()


if __name__ == "__main__":
    main()

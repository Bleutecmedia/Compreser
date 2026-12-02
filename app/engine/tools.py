"""Detección de binarios nativos: primero junto al ejecutable de la app,
luego en el PATH. Portado de pEditor/scripts/compresor/comprimir_imagenes.py."""
import os
import shutil
import sys
from pathlib import Path

# Herramientas externas que el motor puede usar. Ninguna es obligatoria:
# cada optimizador degrada a Pillow si su binario no está.
TOOL_NAMES = ("pngquant", "oxipng", "cjpeg", "jpegoptim")


def _app_dir() -> Path:
    """Directorio donde buscar binarios empaquetados junto a la app.
    En un ejecutable congelado (PyInstaller) es la carpeta del binario;
    en desarrollo, la raíz del proyecto (padre de app/)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def tool_path(name: str) -> str | None:
    """Ruta al ejecutable: primero junto a la app, luego en el PATH.
    Exige permiso de ejecución; en Linux/macOS se ignoran los candidatos
    .exe (binarios de Windows que no ejecutarían)."""
    candidates = [name, name + ".exe"] if os.name == "nt" else [name]
    for candidate in candidates:
        local = _app_dir() / candidate
        if local.exists():
            if os.access(local, os.X_OK):
                return str(local)
            print(f"  [!] '{local}' existe pero no tiene permiso de ejecución (+x)")
    return shutil.which(name)  # None si no existe en ningún lado


def detect_tools() -> dict[str, str | None]:
    """Resuelve una vez las rutas de las herramientas ({tool: ruta|None}).
    Se reutilizan en cada worker para evitar re-búsquedas por imagen."""
    return {tool: tool_path(tool) for tool in TOOL_NAMES}


def copy_intact(src: Path, dst: Path) -> None:
    """Copia el original intacto a dst (rama "sin mejora"). Tolerante a
    src == dst — modo 'Sobrescribir originales': ahí el archivo ya está en
    su sitio y shutil.copy2 lanzaría SameFileError ('are the same file').
    Compara por identidad real (misma inode), no solo por string de ruta."""
    if dst.exists() and os.path.samefile(src, dst):
        return
    shutil.copy2(src, dst)


def tool_env() -> dict[str, str]:
    """Entorno para ejecutar herramientas locales: si el bundle trae
    librerías en <app_dir>/lib (p.ej. libimagequant de pngquant copiado de
    Debian/Ubuntu), se resuelven ahí antes que en el sistema. Sin esto, un
    binario que funciona en la máquina de build se rompe en la destino y la
    app degrada a Pillow en silencio. En Windows las DLL resuelven solas
    junto al .exe; en macOS se usa DYLD_LIBRARY_PATH."""
    env = os.environ.copy()
    lib_dir = _app_dir() / "lib"
    if lib_dir.is_dir():
        var = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
        prev = env.get(var)
        env[var] = str(lib_dir) + (os.pathsep + prev if prev else "")
    return env

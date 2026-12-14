"""Optimizador JPEG: sonda descendente de calidad con Pillow (lossy) y
jpegoptim (lossless, optimiza Huffman sin recodificar) si está disponible."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .models import Profile
from .tools import copy_intact, tool_env


def _make_temp(folder: Path) -> Path:
    fd, name = tempfile.mkstemp(suffix=".jpg", prefix=".tmp_", dir=folder)
    os.close(fd)
    return Path(name)


def _encode(img, dst: Path, quality, keep_metadata: bool) -> None:
    """Re-encode JPEG a dst conservando el subsampling original ('keep');
    con o sin EXIF/ICC según keep_metadata."""
    kwargs: dict = {
        "format": "JPEG",
        "quality": quality,
        "optimize": True,
        "subsampling": "keep",
    }
    if keep_metadata:
        if "exif" in img.info:
            kwargs["exif"] = img.info["exif"]
        if "icc_profile" in img.info:
            kwargs["icc_profile"] = img.info["icc_profile"]
    img.save(dst, **kwargs)


def _run_jpegoptim(tmp: Path, jpegoptim: str, keep_metadata: bool) -> bool:
    """Optimización lossless (tablas Huffman). True si dejó el archivo válido."""
    cmd = [jpegoptim, "--quiet", "--max=100"]
    if not keep_metadata:
        cmd.append("--strip=all")
    cmd.append(str(tmp))
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, env=tool_env())
    except Exception as e:
        print(f"  [!] Error al ejecutar jpegoptim: {e}")
        return False
    if result.returncode != 0 or not tmp.exists() or tmp.stat().st_size == 0:
        print(f"  [!] jpegoptim falló: {result.stderr.strip()}")
        return False
    return True


def optimize_jpeg(
    src: Path,
    dst: Path,
    profile: Profile,
    keep_metadata: bool,
    cjpeg: str | None,
    jpegoptim: str | None,
) -> tuple[int, int, str]:
    """Optimiza src → dst (JPEG, mismas dimensiones). Devuelve (orig, final, note).
    Si no hay mejora, dst queda como copia intacta del original.

    Nota: `cjpeg` se recibe por interfaz pero no se usa — cjpeg codifica desde
    formatos crudos (PPM/TGA), no sirve para JPEG→JPEG; la sonda lossy es Pillow
    y la lossless es jpegoptim."""
    orig = src.stat().st_size
    tmp = _make_temp(dst.parent)
    try:
        from PIL import Image

        with Image.open(src) as img:
            if profile.min_quality is None:
                # Lossless: jpegoptim si existe; si no, Pillow con las tablas
                # de cuantización del original (quality='keep', sin pérdida de
                # calidad, solo Huffman optimizado).
                shutil.copy2(src, tmp)
                if not (jpegoptim and _run_jpegoptim(tmp, jpegoptim, keep_metadata)):
                    _encode(img, tmp, "keep", keep_metadata)
            else:
                # Sonda descendente: primero max_quality; si no mejora, min_quality.
                _encode(img, tmp, profile.max_quality, keep_metadata)
                if not (tmp.exists() and tmp.stat().st_size < orig):
                    tmp2 = _make_temp(dst.parent)
                    try:
                        _encode(img, tmp2, profile.min_quality, keep_metadata)
                        if tmp2.exists() and tmp2.stat().st_size < tmp.stat().st_size:
                            os.replace(tmp2, tmp)
                    finally:
                        if tmp2.exists():
                            tmp2.unlink()
                # Prueba lossless sobre el original: si supera al mejor lossy,
                # se conserva la versión sin pérdida.
                if jpegoptim and tmp.exists() and tmp.stat().st_size > 0:
                    best = tmp.stat().st_size
                    tmp3 = _make_temp(dst.parent)
                    try:
                        shutil.copy2(src, tmp3)
                        if _run_jpegoptim(tmp3, jpegoptim, keep_metadata):
                            if tmp3.stat().st_size < best:
                                os.replace(tmp3, tmp)
                    finally:
                        if tmp3.exists():
                            tmp3.unlink()

        final = tmp.stat().st_size if tmp.exists() else 0
        if final == 0 or final >= orig:
            copy_intact(src, dst)
            return orig, orig, "(sin mejora)"
        shutil.copymode(src, tmp)
        os.replace(tmp, dst)
        return orig, final, ""
    finally:
        if tmp.exists():
            tmp.unlink()

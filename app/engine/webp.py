"""Optimizador WebP con Pillow nativo. Los animados se copian intactos (v1)."""
import os
import shutil
import tempfile
from pathlib import Path

from .models import Profile
from .tools import copy_intact


def _make_temp(folder: Path) -> Path:
    fd, name = tempfile.mkstemp(suffix=".webp", prefix=".tmp_", dir=folder)
    os.close(fd)
    return Path(name)


def _encode(img, dst: Path, quality, lossless: bool, keep_metadata: bool) -> None:
    kwargs: dict = {"format": "WEBP", "method": 6, "lossless": lossless}
    if not lossless:
        kwargs["quality"] = quality
    if keep_metadata:
        if "exif" in img.info:
            kwargs["exif"] = img.info["exif"]
        if "icc_profile" in img.info:
            kwargs["icc_profile"] = img.info["icc_profile"]
    img.save(dst, **kwargs)


def optimize_webp(
    src: Path,
    dst: Path,
    profile: Profile,
    keep_metadata: bool,
) -> tuple[int, int, str]:
    """Optimiza src → dst (WebP, mismas dimensiones). Devuelve (orig, final, note).
    Animados: copia intacta. Si no hay mejora, dst queda como copia del original."""
    orig = src.stat().st_size
    from PIL import Image

    with Image.open(src) as img:
        if getattr(img, "is_animated", False):
            copy_intact(src, dst)
            return orig, orig, "(animado, se copia intacto)"

        tmp = _make_temp(dst.parent)
        try:
            best: int | None = None
            if profile.min_quality is not None:
                # Máximo primero: si ya mejora, no hace falta probar el mínimo.
                for quality in (profile.max_quality, profile.min_quality):
                    _encode(img, tmp, quality, False, keep_metadata)
                    size = tmp.stat().st_size
                    if size < orig:
                        best = size
                        break
            # Prueba lossless siempre: en gráficos planos puede ganar.
            tmp_ll = _make_temp(dst.parent)
            try:
                _encode(img, tmp_ll, None, True, keep_metadata)
                if tmp_ll.stat().st_size < orig and (best is None or tmp_ll.stat().st_size < best):
                    os.replace(tmp_ll, tmp)
                    best = tmp.stat().st_size
            finally:
                if tmp_ll.exists():
                    tmp_ll.unlink()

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

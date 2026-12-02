"""Optimizador PNG: pngquant (lossy) → oxipng (lossless + strip) → fallback Pillow.
Portado de pEditor/scripts/compresor/comprimir_imagenes.py."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .models import Profile
from .tools import copy_intact, tool_env


def _make_temp(folder: Path) -> Path:
    fd, name = tempfile.mkstemp(suffix=".png", prefix=".tmp_", dir=folder)
    os.close(fd)
    return Path(name)


def _run_pngquant(src: Path, dst: Path, pngquant: str, profile: Profile) -> bool:
    """True si generó un resultado válido en dst. rc 0 = éxito; 99 = ya
    cuantizada (con salida válida también vale); 98 = no alcanzó la calidad
    mínima (sin salida) → el caller hace fallback."""
    result = subprocess.run(
        [
            pngquant,
            "--quality", f"{profile.min_quality}-{profile.max_quality}",
            "--speed", "1",
            "--force",
            "--output", str(dst),
            str(src),
        ],
        capture_output=True,
        text=True,
        env=tool_env(),
    )
    rc = result.returncode
    ok_output = dst.exists() and dst.stat().st_size > 0
    if rc in (0, 99) and ok_output:
        return True
    if rc not in (0, 98, 99):
        print(f"  [!] pngquant falló con código {rc}: {result.stderr.strip()}")
    return False


def _run_oxipng(path: Path, oxipng: str, keep_metadata: bool):
    strip = "safe" if keep_metadata else "all"
    try:
        result = subprocess.run(
            [oxipng, "--opt", "4", "--strip", strip, "--interlace", "0", str(path)],
            capture_output=True,
            text=True,
            env=tool_env(),
        )
        if result.returncode != 0:
            print(f"  [!] oxipng falló: {result.stderr.strip()}")
    except Exception as e:
        print(f"  [!] Error al ejecutar oxipng: {e}")


def _compress_pillow(src: Path, dst: Path, keep_metadata: bool):
    from PIL import Image, PngImagePlugin

    with Image.open(src) as img:
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            clean = img.convert("RGBA")
        elif img.mode == "P" or img.mode == "L":
            # La paleta/indexación suele pesar menos que expandir a RGB.
            clean = img.copy()
        else:
            clean = img.convert("RGB")
        pnginfo = None
        if keep_metadata and img.mode != "P":
            pnginfo = PngImagePlugin.PngInfo()
            for k, v in img.info.items():
                if isinstance(v, str):
                    pnginfo.add_text(k, v)
        clean.save(
            dst,
            format="PNG",
            optimize=True,
            compress_level=9,
            pnginfo=pnginfo if pnginfo is not None else PngImagePlugin.PngInfo(),
        )


def optimize_png(
    src: Path,
    dst: Path,
    profile: Profile,
    keep_metadata: bool,
    pngquant: str | None,
    oxipng: str | None,
) -> tuple[int, int, str]:
    """Optimiza src → dst (PNG, mismas dimensiones). Devuelve (orig, final, note).
    Si no hay mejora, dst queda como copia intacta del original."""
    orig = src.stat().st_size
    tmp = _make_temp(dst.parent)
    try:
        success = False
        if pngquant and profile.min_quality is not None:
            success = _run_pngquant(src, tmp, pngquant, profile)
        if not success:
            _compress_pillow(src, tmp, keep_metadata)
        if oxipng and tmp.exists() and tmp.stat().st_size > 0:
            _run_oxipng(tmp, oxipng, keep_metadata)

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

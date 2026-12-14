"""Orquestador del motor: recolección, despacho por formato y lote con Pool."""
import os
import sys
import tempfile
from multiprocessing import cpu_count, get_context
from pathlib import Path

from .jpeg import optimize_jpeg
from .models import DEFAULT_PROFILE, PROFILES, ImageResult
from .png import optimize_png
from .tools import detect_tools
from .webp import optimize_webp

SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
# Formatos que solo se aceptan como ENTRADA de conversión (no se optimizan).
CONVERT_INPUT_SUFFIXES = {".bmp", ".gif", ".tif", ".tiff", ".tga", ".ppm", ".pgm", ".pbm"}
ACCEPTED_SUFFIXES = SUPPORTED_SUFFIXES | CONVERT_INPUT_SUFFIXES
# Formatos destino de conversión (etiqueta del combo → extensión).
TARGET_FORMATS = {"PNG": ".png", "JPEG": ".jpg", "WebP": ".webp"}
FORMAT_SUFFIXES = {
    "PNG": {".png"},
    "JPEG": {".jpg", ".jpeg"},
    "WebP": {".webp"},
}


def _same_format(suffix: str, fmt_label: str | None) -> bool:
    return bool(fmt_label) and suffix.lower() in FORMAT_SUFFIXES.get(fmt_label, ())


def _make_temp(folder: Path, suffix: str) -> Path:
    fd, name = tempfile.mkstemp(suffix=suffix, prefix=".tmp_", dir=folder)
    os.close(fd)
    return Path(name)


def _is_suffix(p: Path, suffixes: set[str]) -> bool:
    return p.is_file() and p.suffix.lower() in suffixes


def collect_images(
    paths: list[Path],
    exclude_dir: Path | None = None,
    suffixes: set[str] | None = None,
) -> list[Path]:
    """Imágenes soportadas de la lista dada; las carpetas se recorren en
    profundidad. Deduplica por ruta resuelta y conserva un orden estable.
    exclude_dir (p.ej. la carpeta de salida dentro del origen) se excluye."""
    suffixes = suffixes or SUPPORTED_SUFFIXES
    excluded = exclude_dir.resolve() if exclude_dir else None
    seen: set[Path] = set()
    result: list[Path] = []
    for path in paths:
        path = Path(path)
        if path.is_dir():
            candidates = sorted(
                p for p in path.rglob("*")
                if _is_suffix(p, suffixes) and (excluded is None or excluded not in p.resolve().parents)
            )
        elif _is_suffix(path, suffixes):
            candidates = [path]
        else:
            candidates = []
        for c in candidates:
            key = c.resolve()
            if key not in seen:
                seen.add(key)
                result.append(c)
    return result


def _convert_encode(
    src: Path,
    tmp: Path,
    fmt_label: str,
    profile,
    keep_metadata: bool,
) -> str:
    """Decodifica src y lo guarda en tmp en el formato destino. Devuelve una
    nota (p.ej. sobre animados). JPEG destino: la transparencia se aplana
    sobre blanco. Calidad de encode: la máxima del perfil (el optimizador
    del formato destino la refina después)."""
    from PIL import Image

    note = ""
    quality = profile.max_quality or 95
    with Image.open(src) as img:
        animated = getattr(img, "is_animated", False)
        if fmt_label == "JPEG":
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                rgba = img.convert("RGBA")
                img = Image.new("RGB", rgba.size, (255, 255, 255))
                img.paste(rgba, mask=rgba.split()[-1])
            elif img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
        kwargs: dict = {"format": fmt_label}
        if fmt_label == "JPEG":
            kwargs.update(quality=quality, optimize=True)
        elif fmt_label == "WebP":
            if profile.min_quality is None:
                kwargs.update(lossless=True, method=6)
            else:
                kwargs.update(quality=quality, method=6)
        else:  # PNG
            kwargs.update(optimize=True, compress_level=9)
        if animated:
            if fmt_label == "WebP":
                kwargs["save_all"] = True  # conserva todos los fotogramas
            else:
                note = "(animado → primer fotograma) "
        if keep_metadata:
            if "exif" in img.info:
                kwargs["exif"] = img.info["exif"]
            if "icc_profile" in img.info:
                kwargs["icc_profile"] = img.info["icc_profile"]
        img.save(tmp, **kwargs)
    return note


def optimize_file(
    src: Path,
    dst: Path,
    profile_name: str,
    keep_metadata: bool,
    tools: dict,
    convert_to: str | None = None,
) -> ImageResult:
    """Optimiza un archivo según su sufijo; si convert_to indica un formato
    distinto al del origen, primero convierte y luego optimiza el resultado.
    Corrupto/desconocido → ImageResult con note '(error: ...)' y dst sin
    crear. Nunca lanza hacia el lote."""
    profile = PROFILES.get(profile_name, PROFILES[DEFAULT_PROFILE])
    suffix = src.suffix.lower()
    tmp_conv: Path | None = None
    try:
        orig = src.stat().st_size
        dst.parent.mkdir(parents=True, exist_ok=True)
        note_extra = ""
        work_src = src
        if convert_to in TARGET_FORMATS and not _same_format(suffix, convert_to):
            tmp_conv = _make_temp(dst.parent, TARGET_FORMATS[convert_to])
            note_extra = _convert_encode(src, tmp_conv, convert_to, profile, keep_metadata)
            work_src = tmp_conv
            suffix = TARGET_FORMATS[convert_to]

        if suffix == ".png":
            final, note = optimize_png(
                work_src, dst, profile, keep_metadata,
                tools.get("pngquant"), tools.get("oxipng"),
            )[1:]
        elif suffix in (".jpg", ".jpeg"):
            final, note = optimize_jpeg(
                work_src, dst, profile, keep_metadata,
                tools.get("cjpeg"), tools.get("jpegoptim"),
            )[1:]
        elif suffix == ".webp":
            final, note = optimize_webp(work_src, dst, profile, keep_metadata)[1:]
        else:
            return ImageResult(src, dst, orig, orig, f"(error: formato no soportado '{suffix}')")
        # En conversiones, el "(sin mejora)" del optimizador compara contra el
        # temporal ya convertido: si contra el ORIGINAL sí hubo ahorro, la nota
        # miente y se retira.
        if tmp_conv is not None and final < orig and "(sin mejora)" in note:
            note = note.replace("(sin mejora)", "").strip()
        return ImageResult(src, dst, orig, final, (note_extra + note).strip())
    except Exception as e:
        return ImageResult(src, dst, src.stat().st_size if src.exists() else 0,
                           src.stat().st_size if src.exists() else 0, f"(error: {e})")
    finally:
        if tmp_conv is not None and tmp_conv.exists():
            tmp_conv.unlink()


def _pool_start_method() -> str:
    """Método de multiprocessing FIJO, no el default del intérprete:
    Python 3.14 cambió el defecto en Linux a forkserver, que relanza
    sys.executable — en el binario congelado (PyInstaller) cada worker
    abría una copia de la GUI y el lote no avanzaba. fork hereda el proceso
    sin relanzar nada; los workers solo usan PIL/subprocess, nunca Qt.
    En Windows/macOS spawn es la única opción estable y exige
    multiprocessing.freeze_support() en app/main.py."""
    return "spawn" if (os.name == "nt" or sys.platform == "darwin") else "fork"


def _worker(args):
    src, dst, profile_name, keep_metadata, tools, convert_to = args
    return optimize_file(src, dst, profile_name, keep_metadata, tools, convert_to)


def _dedupe(dst: Path, used: set[str]) -> Path:
    """Evita colisiones de destino (p.ej. a.png + a.jpg → a.webp en una
    conversión de lote): el segundo y siguientes reciben ' (2)', ' (3)'..."""
    key = str(dst).lower()
    if key not in used:
        used.add(key)
        return dst
    i = 2
    while True:
        cand = dst.with_name(f"{dst.stem} ({i}){dst.suffix}")
        cand_key = str(cand).lower()
        if cand_key not in used:
            used.add(cand_key)
            return cand
        i += 1


def process_batch(
    paths: list[Path],
    output_dir: Path | None,
    profile_name: str,
    keep_metadata: bool,
    workers: int = 0,
    progress_cb=None,
    convert_to: str | None = None,
    tools: dict | None = None,
) -> list[ImageResult]:
    """Procesa un lote. output_dir None → sobrescribe los originales;
    si se da, cada archivo conserva su estructura relativa a la raíz que
    el usuario pasó (el propio directorio, o el padre de un archivo suelto).
    convert_to ("PNG"/"JPEG"/"WebP") convierte el lote a ese formato: en modo
    sobrescribir, el original de distinta extensión se elimina tras una
    conversión exitosa; en modo directorio, los originales quedan intactos.
    tools: resultado de detect_tools(); si es None se resuelve una única vez
    para todo el lote (nunca por imagen)."""
    target_ext = TARGET_FORMATS.get(convert_to) if convert_to else None
    suffixes = ACCEPTED_SUFFIXES if target_ext else SUPPORTED_SUFFIXES
    images = collect_images(paths, exclude_dir=output_dir, suffixes=suffixes)
    if not images:
        return []

    # Raíz relativa por path de origen: un directorio es su propia raíz.
    roots: list[Path] = []
    for p in paths:
        p = Path(p)
        roots.append(p if p.is_dir() else p.parent)

    resolved_tools = tools if tools is not None else detect_tools()
    jobs = []
    used_dsts: set[str] = set()
    for src in images:
        if output_dir is None:
            dst = src
        else:
            rel = None
            for root in roots:
                try:
                    rel = src.resolve().relative_to(root.resolve())
                    break
                except ValueError:
                    continue
            dst = output_dir / rel if rel is not None else output_dir / src.name
        if target_ext and not _same_format(src.suffix, convert_to):
            dst = dst.with_suffix(target_ext)
        dst = _dedupe(dst, used_dsts)
        jobs.append((src, dst, profile_name, keep_metadata, resolved_tools, convert_to))

    n = workers or min(cpu_count(), len(jobs))
    results: list[ImageResult] = []
    with get_context(_pool_start_method()).Pool(processes=n) as pool:
        for res in pool.imap_unordered(_worker, jobs):
            # Sobrescribir + convertir: eliminado del original ya convertido.
            if (output_dir is None and res.dst != res.src
                    and "error" not in res.note and res.src.exists()):
                try:
                    res.src.unlink()
                except OSError as e:
                    print(f"  [!] No se pudo eliminar '{res.src}': {e}")
            results.append(res)
            if progress_cb:
                progress_cb(res)
    return results

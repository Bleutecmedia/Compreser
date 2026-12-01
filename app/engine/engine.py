"""Orquestador del motor: recolección, despacho por formato y lote con Pool."""
from multiprocessing import Pool, cpu_count
from pathlib import Path

from .jpeg import optimize_jpeg
from .models import DEFAULT_PROFILE, PROFILES, ImageResult
from .png import optimize_png
from .tools import detect_tools
from .webp import optimize_webp

SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def _is_supported(p: Path) -> bool:
    return p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES


def collect_images(paths: list[Path], exclude_dir: Path | None = None) -> list[Path]:
    """Imágenes soportadas de la lista dada; las carpetas se recorren en
    profundidad. Deduplica por ruta resuelta y conserva un orden estable.
    exclude_dir (p.ej. la carpeta de salida dentro del origen) se excluye."""
    excluded = exclude_dir.resolve() if exclude_dir else None
    seen: set[Path] = set()
    result: list[Path] = []
    for path in paths:
        path = Path(path)
        if path.is_dir():
            candidates = sorted(
                p for p in path.rglob("*")
                if _is_supported(p) and (excluded is None or excluded not in p.resolve().parents)
            )
        elif _is_supported(path):
            candidates = [path]
        else:
            candidates = []
        for c in candidates:
            key = c.resolve()
            if key not in seen:
                seen.add(key)
                result.append(c)
    return result


def optimize_file(
    src: Path,
    dst: Path,
    profile_name: str,
    keep_metadata: bool,
    tools: dict,
) -> ImageResult:
    """Optimiza un archivo según su sufijo. Corrupto/desconocido → ImageResult
    con note '(error: ...)' y dst sin crear. Nunca lanza hacia el lote."""
    profile = PROFILES.get(profile_name, PROFILES[DEFAULT_PROFILE])
    suffix = src.suffix.lower()
    try:
        orig = src.stat().st_size
        dst.parent.mkdir(parents=True, exist_ok=True)
        if suffix == ".png":
            final, note = optimize_png(
                src, dst, profile, keep_metadata,
                tools.get("pngquant"), tools.get("oxipng"),
            )[1:]
        elif suffix in (".jpg", ".jpeg"):
            final, note = optimize_jpeg(
                src, dst, profile, keep_metadata,
                tools.get("cjpeg"), tools.get("jpegoptim"),
            )[1:]
        elif suffix == ".webp":
            final, note = optimize_webp(src, dst, profile, keep_metadata)[1:]
        else:
            return ImageResult(src, dst, orig, orig, f"(error: formato no soportado '{suffix}')")
        return ImageResult(src, dst, orig, final, note)
    except Exception as e:
        return ImageResult(src, dst, src.stat().st_size if src.exists() else 0,
                           src.stat().st_size if src.exists() else 0, f"(error: {e})")


def _worker(args):
    src, dst, profile_name, keep_metadata, tools = args
    return optimize_file(src, dst, profile_name, keep_metadata, tools)


def process_batch(
    paths: list[Path],
    output_dir: Path | None,
    profile_name: str,
    keep_metadata: bool,
    workers: int = 0,
    progress_cb=None,
) -> list[ImageResult]:
    """Procesa un lote. output_dir None → sobrescribe los originales;
    si se da, cada archivo conserva su estructura relativa a la raíz que
    el usuario pasó (el propio directorio, o el padre de un archivo suelto)."""
    images = collect_images(paths, exclude_dir=output_dir)
    if not images:
        return []

    # Raíz relativa por path de origen: un directorio es su propia raíz.
    roots: list[Path] = []
    for p in paths:
        p = Path(p)
        roots.append(p if p.is_dir() else p.parent)

    jobs = []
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
        jobs.append((src, dst, profile_name, keep_metadata, detect_tools()))

    n = workers or min(cpu_count(), len(jobs))
    results: list[ImageResult] = []
    with Pool(processes=n) as pool:
        for res in pool.imap_unordered(_worker, jobs):
            results.append(res)
            if progress_cb:
                progress_cb(res)
    return results

from pathlib import Path
import pytest
from PIL import Image
from app.engine.engine import collect_images, optimize_file, process_batch


def _mk(dir_, name, size=(64, 64)):
    p = dir_ / name; p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (9, 9, 9)).save(p, quality=95)
    return p


def test_collect_images_recursivo_y_filtro(tmp_path):
    a = _mk(tmp_path, "a.png"); _mk(tmp_path, "sub/b.JPG")
    (tmp_path / "sub/nota.txt").write_text("x")
    _mk(tmp_path, "ignore.gif")
    got = collect_images([tmp_path])
    names = {p.name for p in got}
    assert names == {"a.png", "b.JPG"}


def test_collect_excluye_directorio_de_salida(tmp_path):
    _mk(tmp_path, "a.png")
    out = tmp_path / "salida"; out.mkdir()
    _mk(out, "b.png")
    assert {p.name for p in collect_images([tmp_path], exclude_dir=out)} == {"a.png"}


def test_optimize_file_corrupto_no_explota(tmp_path):
    bad = tmp_path / "bad.png"; bad.write_bytes(b"no-es-png")
    dst = tmp_path / "out.png"
    r = optimize_file(bad, dst, "balanceado", False, {})
    assert "error" in r.note and not dst.exists()


def test_process_batch_salida_preserva_estructura(tmp_path):
    src = tmp_path / "origen"
    _mk(src, "sub/x.png", size=(300, 300))
    out = tmp_path / "salida"
    results = process_batch([src], out, "balanceado", False)
    assert len(results) == 1
    assert results[0].dst == out / "sub" / "x.png"
    assert results[0].dst.exists()
    with Image.open(results[0].dst) as img:
        assert img.size == (300, 300)


def test_process_batch_overwrite_atomico(tmp_path):
    src = _mk(tmp_path, "y.png", size=(300, 300))
    before = src.stat().st_mtime_ns
    results = process_batch([src], None, "balanceado", False)
    assert results[0].dst == src
    assert src.exists() and results[0].final_size <= results[0].orig_size


def test_process_batch_detecta_herramientas_una_sola_vez(tmp_path, monkeypatch):
    """detect_tools() debe resolverse una vez por lote, no una por imagen."""
    src = tmp_path / "lote"
    for n in ("a.png", "b.png", "c.png"):
        _mk(src, n)
    calls = []
    from app.engine import engine as engine_mod
    real = engine_mod.detect_tools
    monkeypatch.setattr(
        "app.engine.engine.detect_tools", lambda: (calls.append(1), real())[1]
    )
    results = process_batch([src], tmp_path / "out", "balanceado", False)
    assert len(results) == 3
    assert len(calls) == 1


def test_process_batch_reutiliza_tools_pasadas(tmp_path, monkeypatch):
    """Si el caller entrega `tools`, no se vuelve a buscar en el sistema."""
    src = tmp_path / "lote"
    _mk(src, "a.png")
    def boom():
        raise AssertionError("detect_tools() no debía llamarse cuando tools se pasa")
    monkeypatch.setattr("app.engine.engine.detect_tools", boom)
    from app.engine.tools import detect_tools as real
    results = process_batch([src], tmp_path / "out", "balanceado", False,
                             tools=real())
    assert len(results) == 1


def test_process_batch_conversion_sin_colision_de_nombres(tmp_path):
    """a.png + a.jpg convertidos al mismo formato no pueden pisarse."""
    src = tmp_path / "lote"
    src.mkdir()
    Image.new("RGB", (64, 64), (1, 2, 3)).save(src / "a.png")
    Image.new("RGB", (64, 64), (200, 10, 10)).save(src / "a.jpg")
    out = tmp_path / "out"
    results = process_batch([src], out, "balanceado", False, convert_to="WebP")
    assert len(results) == 2
    destinos = {r.dst for r in results}
    assert len(destinos) == 2, f"colisión: ambos job escriben en {destinos}"
    for r in results:
        assert "error" not in r.note
    assert len(list(out.iterdir())) == 2


# ── Sobrescribir sin mejora (dst == src): no debe dar SameFileError ──
# Reproducido por el usuario: foto sin margen de compresión en modo
# "Sobrescribir originales" → "(error: 'x' and 'x' are the same file)".

def _pre(p: Path, fmt: str, **kw) -> Path:
    """Guarda una imagen ya optimizada: ningún optimizador podrá mejorarla."""
    Image.new("RGB", (64, 64), (7, 7, 7)).save(p, format=fmt, **kw)
    return p


def test_overwrite_sin_mejora_png_no_es_mismo_archivo(tmp_path):
    p = _pre(tmp_path / "f.png", "PNG", optimize=True, compress_level=9)
    r = optimize_file(p, p, "lossless", False, {})
    assert "error" not in r.note and r.note == "(sin mejora)"
    assert p.exists() and p.stat().st_size == r.orig_size


def test_overwrite_sin_mejora_jpeg_no_es_mismo_archivo(tmp_path):
    p = _pre(tmp_path / "f.jpg", "JPEG", quality=85, optimize=True)
    r = optimize_file(p, p, "lossless", False, {})
    assert "error" not in r.note and r.note == "(sin mejora)"
    assert p.exists() and p.stat().st_size == r.orig_size


def test_overwrite_sin_mejora_webp_no_es_mismo_archivo(tmp_path):
    # Ruido: el re-encode lossless es más grande que el original → rama
    # "sin mejora" con dst == src.
    import random
    random.seed(2)
    img = Image.new("RGB", (64, 64))
    img.putdata([(random.randint(0, 255),) * 3 for _ in range(64 * 64)])
    p = tmp_path / "f.webp"
    img.save(p, format="WEBP", quality=20, method=6)
    r = optimize_file(p, p, "lossless", False, {})
    assert "error" not in r.note and r.note == "(sin mejora)"
    assert p.exists() and p.stat().st_size == r.orig_size


def test_overwrite_webp_animado_no_es_mismo_archivo(tmp_path):
    frames = [Image.new("RGB", (50, 50), (c, 0, 0)) for c in (255, 0)]
    p = tmp_path / "anim.webp"
    frames[0].save(p, save_all=True, append_images=frames[1:], duration=100)
    size = p.stat().st_size
    r = optimize_file(p, p, "balanceado", False, {})
    assert "error" not in r.note and "animado" in r.note
    assert p.stat().st_size == size  # intacto byte a byte


# ── Pool congelado-safe (PyInstaller) ─────────────────────────────────
# Python 3.14 cambió el método por defecto en Linux a forkserver, que
# relanza sys.executable: en el binario congelado cada worker abría una
# copia de la app y el lote no procesaba nada (bug reportado con
# ./packaging/build-linux.sh).

def test_pool_fija_metodo_seguro_para_app_congelada():
    import os
    import sys as _sys
    from app.engine import engine
    esperado = "spawn" if (os.name == "nt" or _sys.platform == "darwin") else "fork"
    assert engine._pool_start_method() == esperado


def test_main_prepara_multiprocessing_congelado():
    """spawn (Windows/macOS) relanza el exe congelado; sin freeze_support()
    en el guard __main__ cada worker abre la GUI en vez de trabajar."""
    src = (Path(__file__).resolve().parents[1] / "app" / "main.py").read_text()
    assert "freeze_support()" in src

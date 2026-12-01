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

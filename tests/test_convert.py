from PIL import Image
from app.engine.engine import process_batch


def test_convert_png_a_jpeg_con_salida(tmp_path):
    src = tmp_path / "lote"; src.mkdir()
    Image.new("RGBA", (100, 100), (1, 2, 3, 255)).save(src / "a.png")
    results = process_batch([src], tmp_path / "out", "balanceado", False, convert_to="JPEG")
    assert len(results) == 1
    r = results[0]
    assert r.dst == tmp_path / "out" / "a.jpg"
    with Image.open(r.dst) as img:
        assert img.format == "JPEG" and img.mode == "RGB"  # alpha aplanada sobre blanco
    assert (tmp_path / "lote" / "a.png").exists()  # modo salida: original intacto


def test_convert_sobrescribe_elimina_original(tmp_path):
    src = tmp_path / "lote"; src.mkdir()
    Image.new("RGB", (100, 100), (9, 9, 9)).save(src / "b.png")
    results = process_batch([src], None, "balanceado", False, convert_to="WebP")
    assert results[0].dst == src / "b.webp"
    assert results[0].dst.exists()
    assert not (src / "b.png").exists()  # reemplazo: el PNG original se elimina


def test_convert_entrada_bmp(tmp_path):
    src = tmp_path / "lote"; src.mkdir()
    Image.new("RGB", (80, 80), (4, 4, 4)).save(src / "c.bmp")
    results = process_batch([src], tmp_path / "out", "balanceado", False, convert_to="PNG")
    assert results[0].dst == tmp_path / "out" / "c.png"
    with Image.open(results[0].dst) as img:
        assert img.format == "PNG" and img.size == (80, 80)


def test_convert_mismo_formato_solo_optimiza(tmp_path):
    src = tmp_path / "lote"; src.mkdir()
    Image.new("RGB", (200, 200), (9, 9, 9)).save(src / "d.jpg", quality=95)
    results = process_batch([src], tmp_path / "out", "balanceado", False, convert_to="JPEG")
    assert results[0].dst == tmp_path / "out" / "d.jpg"
    assert "error" not in results[0].note
    assert results[0].final_size <= results[0].orig_size


def test_convert_corrupto_no_elimina_original(tmp_path):
    src = tmp_path / "lote"; src.mkdir()
    bad = src / "e.png"; bad.write_bytes(b"no-es-imagen")
    results = process_batch([src], None, "balanceado", False, convert_to="JPEG")
    assert "error" in results[0].note
    assert bad.exists() and not (src / "e.jpg").exists()


def test_convert_no_dice_sin_mejora_si_el_ahorro_es_real(tmp_path):
    """El '(sin mejora)' del optimizador compara contra el temporal ya
    convertido: si contra el ORIGINAL sí hay ahorro, la nota no debe aparecer
    (regresión: plano.png 594->166 mostraba '(sin mejora)')."""
    src = tmp_path / "lote"; src.mkdir()
    Image.new("RGBA", (200, 200), (10, 120, 200, 255)).save(src / "plano.png")
    results = process_batch([src], tmp_path / "out", "agresivo", False,
                            convert_to="WebP")
    r = results[0]
    assert r.final_size < r.orig_size
    assert "(sin mejora)" not in r.note

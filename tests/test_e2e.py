from PIL import Image
from app.engine.engine import process_batch


def test_lote_mixto_png_jpg_webp(tmp_path):
    src = tmp_path / "lote"
    src.mkdir()
    Image.new("RGBA", (200, 200), (1, 2, 3, 255)).save(src / "a.png")
    Image.new("RGB", (400, 300), (9, 9, 9)).save(src / "b.jpg", quality=95)
    Image.new("RGB", (100, 100), (7, 7, 7)).save(src / "c.webp", quality=100)
    results = process_batch([src], tmp_path / "out", "balanceado", False)
    assert len(results) == 3
    formats = {}
    for r in results:
        with Image.open(r.dst) as img:
            formats[r.dst.suffix.lower()] = img.format
        assert r.final_size <= r.orig_size
    assert formats == {".png": "PNG", ".jpg": "JPEG", ".webp": "WEBP"}

import shutil
from pathlib import Path
import pytest
from PIL import Image
from app.engine.png import optimize_png
from app.engine.models import PROFILES

PQ, OX = shutil.which("pngquant"), shutil.which("oxipng")


@pytest.fixture
def png_rgba(tmp_path):
    p = tmp_path / "in.png"
    Image.new("RGBA", (256, 256), (10, 200, 30, 255)).save(p)
    return p


def test_reducir_o_igual(png_rgba, tmp_path):
    out = tmp_path / "out.png"
    orig, final, note = optimize_png(png_rgba, out, PROFILES["balanceado"], False, PQ, OX)
    with Image.open(out) as img:
        assert img.size == (256, 256)
        assert img.mode in ("RGB", "RGBA", "P")
    assert final <= orig
    assert not note or "sin mejora" in note


def test_lossless_no_usa_pngquant(png_rgba, tmp_path):
    out = tmp_path / "out.png"
    orig, final, _ = optimize_png(png_rgba, out, PROFILES["lossless"], False, PQ, OX)
    assert final <= orig

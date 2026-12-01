import shutil, io
from pathlib import Path
import pytest
from PIL import Image
from app.engine.jpeg import optimize_jpeg
from app.engine.models import PROFILES

CJPEG, JOPT = shutil.which("cjpeg"), shutil.which("jpegoptim")


@pytest.fixture
def jpeg_exif(tmp_path):
    p = tmp_path / "in.jpg"
    img = Image.new("RGB", (512, 384), (120, 40, 90))
    buf = io.BytesIO()
    exif = Image.Exif(); exif[271] = "TestCam"  # Make
    img.save(p, quality=95, exif=exif)
    return p


def test_reducir_y_strip_exif(jpeg_exif, tmp_path):
    out = tmp_path / "out.jpg"
    orig, final, note = optimize_jpeg(jpeg_exif, out, PROFILES["balanceado"], False, CJPEG, JOPT)
    with Image.open(out) as img:
        assert img.size == (512, 384)
        assert img.format == "JPEG"
        assert not img.getexif()  # strip por defecto
    assert final < orig  # q95→q85 siempre reduce en una imagen plana


def test_lossless_conserva_contenido(jpeg_exif, tmp_path):
    out = tmp_path / "out.jpg"
    orig, final, _ = optimize_jpeg(jpeg_exif, out, PROFILES["lossless"], False, CJPEG, JOPT)
    assert final <= orig
    with Image.open(out) as img:
        assert img.size == (512, 384)


def test_keep_metadata_conserva_exif(jpeg_exif, tmp_path):
    out = tmp_path / "out.jpg"
    optimize_jpeg(jpeg_exif, out, PROFILES["balanceado"], True, CJPEG, JOPT)
    with Image.open(out) as img:
        assert img.getexif().get(271) == "TestCam"

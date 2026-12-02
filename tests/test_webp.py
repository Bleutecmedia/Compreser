from pathlib import Path
import pytest
from PIL import Image
from app.engine.webp import optimize_webp
from app.engine.models import PROFILES


@pytest.fixture
def webp_static(tmp_path):
    p = tmp_path / "in.webp"
    Image.new("RGB", (300, 200), (5, 5, 5)).save(p, quality=100)
    return p


def test_estatico_reducir(webp_static, tmp_path):
    out = tmp_path / "out.webp"
    orig, final, _ = optimize_webp(webp_static, out, PROFILES["balanceado"], False)
    with Image.open(out) as img:
        assert img.size == (300, 200) and img.format == "WEBP"
    assert final <= orig


def test_animado_se_copia_intacto(tmp_path):
    # crear WebP animado de 2 frames
    src = tmp_path / "anim.webp"; dst = tmp_path / "out.webp"
    frames = [Image.new("RGB", (50, 50), (c, 0, 0)) for c in (255, 0)]
    frames[0].save(src, save_all=True, append_images=frames[1:], duration=100)
    orig_src_size = src.stat().st_size
    orig, final, note = optimize_webp(src, dst, PROFILES["balanceado"], False)
    assert dst.stat().st_size == orig_src_size  # byte a byte
    assert "animado" in note


def test_keep_metadata_conserva_icc(tmp_path):
    """'Conservar metadatos' debe mantener el perfil ICC, como hace JPEG
    (regresión: el optimizador WebP solo pasaba EXIF)."""
    from PIL import ImageCms
    icc_bytes = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    src = tmp_path / "in.webp"; dst = tmp_path / "out.webp"
    Image.new("RGB", (64, 64), (0, 0, 0)).save(src, format="WEBP", icc_profile=icc_bytes)
    orig, final, _ = optimize_webp(src, dst, PROFILES["lossless"], True)
    assert final < orig  # el dst es el re-encode, no la copia del original
    with Image.open(dst) as img:
        assert img.info.get("icc_profile") == icc_bytes

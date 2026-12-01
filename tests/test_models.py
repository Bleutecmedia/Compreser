from app.engine.models import PROFILES, DEFAULT_PROFILE, ImageResult


def test_perfiles_exactos():
    assert PROFILES["agresivo"] == ("agresivo", 40, 70)
    assert PROFILES["balanceado"] == ("balanceado", 65, 85)
    assert PROFILES["lossless"] == ("lossless", None, None)
    assert DEFAULT_PROFILE == "balanceado"


def test_image_result_calculos():
    r = ImageResult(src="a", dst="b", orig_size=1000, final_size=600, note="")
    assert r.saved == 400
    assert r.pct == 40.0
    assert r.improved
    assert not ImageResult(src="a", dst="b", orig_size=500, final_size=500, note="").improved
    assert ImageResult(src="a", dst="b", orig_size=0, final_size=0, note="").pct == 0.0

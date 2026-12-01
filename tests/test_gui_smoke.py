import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pytest
pyside = pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication
from app.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_ventana_se_instancia_y_filtra_extensiones(app):
    w = MainWindow()
    w.add_paths(["/x/a.png", "/x/b.txt", "/x/c.webp"])
    assert w.file_count == 2
    assert w.profile_combo.currentText() == "balanceado"
    assert w.overwrite_radio.isChecked()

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
    assert w.convert_combo.currentText() == "No convertir"


def test_clic_en_drop_area_abre_explorador_y_anade(app, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w = MainWindow()
    monkeypatch.setattr(
        "app.ui.main_window.QFileDialog.getOpenFileNames",
        staticmethod(lambda *a, **k: (["/x/d.png", "/x/e.webp"], "img")),
    )
    QTest.mouseClick(w.drop_area, Qt.MouseButton.LeftButton)
    assert w.file_count == 2


def test_batch_worker_propaga_tools_a_process_batch(app, monkeypatch):
    """El dict de herramientas detectado por la ventana debe llegar al motor:
    sin esto, process_batch re-detecta binarios por cada imagen."""
    from app.ui.main_window import BatchWorker

    captured = {}

    def fake_process_batch(paths, output_dir, profile_name, keep_metadata,
                           progress_cb=None, convert_to=None, **kwargs):
        captured.update(kwargs)
        return []

    monkeypatch.setattr("app.ui.main_window.process_batch", fake_process_batch)
    tools = {"pngquant": "/x/pngquant", "oxipng": None}
    BatchWorker([], None, "balanceado", False, tools).run()
    assert captured.get("tools") == tools

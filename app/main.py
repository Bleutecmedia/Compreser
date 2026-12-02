"""Entrada de Compreser: `python -m app.main [rutas...]`."""
import sys
from pathlib import Path

# Permitir también `python app/main.py`: añade la raíz del proyecto al path.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtWidgets import QApplication

from app.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    if len(sys.argv) > 1:
        window.add_paths(sys.argv[1:])
    return app.exec()


if __name__ == "__main__":
    import multiprocessing

    # En Windows/macOS (spawn) los workers de multiprocessing relanzan este
    # ejecutable; freeze_support() los desvía antes de abrir otra GUI.
    # Imprescindible en el binario congelado de PyInstaller.
    multiprocessing.freeze_support()
    sys.exit(main())

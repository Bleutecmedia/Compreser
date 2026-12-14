"""Ventana principal de Compreser: drag & drop, ajustes y resultados."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QThread, Signal, QMimeData, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.engine.engine import (
    ACCEPTED_SUFFIXES,
    SUPPORTED_SUFFIXES,
    collect_images,
    process_batch,
)
from app.engine.models import DEFAULT_PROFILE, PROFILES, ImageResult
from app.engine.tools import detect_tools


class DropArea(QLabel):
    """Zona que acepta arrastre de archivos y carpetas; al hacer clic
    pide abrir el explorador de archivos."""
    paths_dropped = Signal(list)
    browse_requested = Signal()

    def __init__(self):
        super().__init__("Arrastra imágenes o carpetas aquí\no haz clic para elegirlas\n(PNG · JPG · WebP)")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(110)
        self.setStyleSheet(
            "border: 2px dashed #888; border-radius: 8px; color: #666; font-size: 14px;"
        )
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.browse_requested.emit()
        super().mousePressEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.paths_dropped.emit(paths)


class BatchWorker(QThread):
    """Ejecuta process_batch fuera del hilo de la UI."""
    file_done = Signal(object)          # ImageResult
    finished_batch = Signal(list)       # list[ImageResult]

    def __init__(self, paths, output_dir, profile_name, keep_metadata, tools, convert_to=None):
        super().__init__()
        self.paths = paths
        self.output_dir = output_dir
        self.profile_name = profile_name
        self.keep_metadata = keep_metadata
        self.tools = tools
        self.convert_to = convert_to

    def run(self):
        results = process_batch(
            self.paths,
            self.output_dir,
            self.profile_name,
            self.keep_metadata,
            progress_cb=self.file_done.emit,
            convert_to=self.convert_to,
            tools=self.tools,
        )
        self.finished_batch.emit(results)


def open_url(url: str) -> None:
    """Abre una URL en el navegador del sistema, sin depender de que
    xdg-open detecte el escritorio (falla si XDG_CURRENT_DESKTOP no está
    exportado: intenta kfmclient y acaba sin lanzar nada).

    Linux: gio open → xdg-open → navegadores conocidos (se comprueba el
    código de salida de los wrappers). Windows/macOS: su mecanismo nativo.
    Todo con listas de argumentos (sin shell=True)."""
    if sys.platform == "win32":
        os.startfile(url)  # noqa: S606
        return
    if sys.platform == "darwin":
        subprocess.Popen(["open", url])
        return

    candidates: list[list[str]] = [["gio", "open", url], ["xdg-open", url]]
    candidates += [
        [browser, url]
        for browser in ("brave", "firefox", "chromium", "google-chrome")
        if shutil.which(browser)
    ]
    for cmd in candidates:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError:
            continue
        if cmd[0] in ("gio", "xdg-open"):
            # Wrappers: devuelven 0 solo si delegaron bien el enlace.
            try:
                if proc.wait(timeout=5) == 0:
                    return
            except subprocess.TimeoutExpired:
                return  # sigue vivo: el navegador ya arrancó
        elif proc.poll() is None:
            return  # navegador lanzado


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Compreser")
        self.resize(860, 560)

        self._sources: list[Path] = []
        self._files: list[Path] = []
        self._results: list[ImageResult] = []
        self._worker: BatchWorker | None = None
        self.tools = detect_tools()

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # ── Zona de drag & drop ──
        self.drop_area = DropArea()
        self.drop_area.paths_dropped.connect(self.add_paths)
        self.drop_area.browse_requested.connect(self._browse_files)
        root.addWidget(self.drop_area)

        # ── Ajustes ──
        settings = QGroupBox("Ajustes")
        grid = QGridLayout(settings)

        grid.addWidget(QLabel("Calidad:"), 0, 0)
        self.profile_combo = QComboBox()
        self.profile_combo.addItems(list(PROFILES))
        self.profile_combo.setCurrentText(DEFAULT_PROFILE)
        grid.addWidget(self.profile_combo, 0, 1)

        grid.addWidget(QLabel("Convertir a:"), 0, 2)
        self.convert_combo = QComboBox()
        self.convert_combo.addItems(["No convertir", "PNG", "JPEG", "WebP"])
        grid.addWidget(self.convert_combo, 0, 3)

        self.overwrite_radio = QRadioButton("Sobrescribir originales")
        self.overwrite_radio.setChecked(True)
        self.output_radio = QRadioButton("Directorio de salida:")
        grid.addWidget(self.overwrite_radio, 1, 0)
        grid.addWidget(self.output_radio, 1, 1)
        self.output_edit = QLabel("(sin elegir)")
        grid.addWidget(self.output_edit, 1, 2)
        self.output_btn = QPushButton("Elegir carpeta…")
        self.output_btn.clicked.connect(self._choose_output_dir)
        grid.addWidget(self.output_btn, 1, 3)

        self.keep_metadata_check = QCheckBox("Conservar metadatos (EXIF)")
        grid.addWidget(self.keep_metadata_check, 2, 0, 1, 2)
        root.addWidget(settings)

        # ── Progreso y acción ──
        actions = QHBoxLayout()
        self.process_btn = QPushButton("Procesar")
        self.process_btn.clicked.connect(self._start_batch)
        self.process_btn.setEnabled(False)
        actions.addWidget(self.process_btn)
        self.clear_btn = QPushButton("Limpiar")
        self.clear_btn.setToolTip("Vacía la cola de imágenes y borra la tabla de resultados")
        self.clear_btn.clicked.connect(self.clear_files)
        self.clear_btn.setEnabled(False)
        actions.addWidget(self.clear_btn)
        actions.addStretch()
        self.total_label = QLabel("")
        actions.addWidget(self.total_label)
        root.addLayout(actions)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        root.addWidget(self.progress)

        # ── Tabla de resultados ──
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Nombre", "Original", "Final", "Ahorro %", "Nota"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 260)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table)

        # ── Footer: créditos ──
        footer = QLabel(
            '<a href="https://bleutecmedia.com/" style="color:#888; text-decoration:none;">'
            'Compreser © 2026 Bleutecmedia</a>'
        )
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        # setOpenExternalLinks() depura en xdg-open, que falla si el entorno no
        # exporta XDG_CURRENT_DESKTOP (kfmclient no encontrado, etc.). Se abre
        # con una cadena propia más robusta.
        footer.linkActivated.connect(open_url)
        root.addWidget(footer)

    # ── Entrada de archivos ──
    def add_paths(self, paths: list[str]) -> None:
        """Añade archivos/carpetas, filtrando por extensión soportada.
        Conserva las rutas originales (carpetas o archivos) en _sources para
        preservar la estructura de subcarpetas en modo 'Directorio de salida'.
        Los archivos no necesitan existir todavía para entrar en la cola."""
        known_sources = set(self._sources)
        found: list[Path] = []
        for p in (Path(p) for p in paths):
            if p.is_dir():
                if p not in known_sources:
                    self._sources.append(p)
                    known_sources.add(p)
                found.extend(collect_images([p], suffixes=ACCEPTED_SUFFIXES))
            elif p.suffix.lower() in ACCEPTED_SUFFIXES:
                if p not in known_sources:
                    self._sources.append(p)
                    known_sources.add(p)
                found.append(p)
        known = set(self._files)
        for f in found:
            if f not in known:
                self._files.append(f)
                known.add(f)
        self._refresh_file_label()

    def clear_files(self) -> None:
        self._sources.clear()
        self._files.clear()
        self._results.clear()
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self.total_label.setText("")
        self._refresh_file_label()

    @property
    def file_count(self) -> int:
        return len(self._files)

    def _refresh_file_label(self) -> None:
        n = len(self._files)
        self.drop_area.setText(
            f"Arrastra imágenes o carpetas aquí\no haz clic para elegirlas\n(PNG · JPG · WebP)\n\n{n} archivo(s) en cola"
            if n else "Arrastra imágenes o carpetas aquí\no haz clic para elegirlas\n(PNG · JPG · WebP)"
        )
        self.process_btn.setEnabled(n > 0 and self._worker is None)
        # Limpiar: hay cola o resultados, y ningún lote en marcha.
        self.clear_btn.setEnabled(
            (n > 0 or bool(self._results)) and self._worker is None
        )

    def _browse_files(self) -> None:
        """Explorador de archivos: selección múltiple de imágenes sueltas."""
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Elegir imágenes",
            "",
            "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tif *.tiff *.tga *.ppm *.pgm *.pbm);;Todos los archivos (*)",
        )
        if files:
            self.add_paths(files)

    def _choose_output_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Directorio de salida")
        if d:
            self.output_edit.setText(d)
            self.output_radio.setChecked(True)

    # ── Lote ──
    def _start_batch(self) -> None:
        if not self._files or self._worker is not None:
            return
        output_dir = None
        if self.output_radio.isChecked():
            d = self.output_edit.text()
            if not d or d == "(sin elegir)":
                QMessageBox.warning(self, "Compreser", "Elige un directorio de salida.")
                return
            output_dir = Path(d)

        convert_to = (
            None if self.convert_combo.currentText() == "No convertir"
            else self.convert_combo.currentText()
        )
        suffixes = ACCEPTED_SUFFIXES if convert_to else SUPPORTED_SUFFIXES
        effective_count = len(
            collect_images(self._sources, exclude_dir=output_dir, suffixes=suffixes)
        )

        self._results.clear()
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self.progress.setMaximum(effective_count or len(self._files))
        self.process_btn.setEnabled(False)
        self.clear_btn.setEnabled(False)

        self._worker = BatchWorker(
            list(self._sources),
            output_dir,
            self.profile_combo.currentText(),
            self.keep_metadata_check.isChecked(),
            self.tools,
            convert_to,
        )
        self._worker.file_done.connect(self._on_file_done)
        self._worker.finished_batch.connect(self._on_batch_finished)
        self._worker.start()

    def _on_file_done(self, result: ImageResult) -> None:
        self._results.append(result)
        row = self.table.rowCount()
        self.table.insertRow(row)
        saved_pct = f"{result.pct:+.1f}" if result.saved else "="
        values = [
            result.src.name,
            f"{result.orig_size / 1024:.1f} KB",
            f"{result.final_size / 1024:.1f} KB",
            saved_pct,
            result.note,
        ]
        for col, text in enumerate(values):
            self.table.setItem(row, col, QTableWidgetItem(text))
        self.progress.setValue(self.progress.value() + 1)

    def _on_batch_finished(self, results: list) -> None:
        orig = sum(r.orig_size for r in results)
        final = sum(r.final_size for r in results)
        saved = orig - final
        pct = (saved / orig * 100) if orig else 0.0
        self.total_label.setText(
            f"Total: {orig / 1_048_576:.2f} MB → {final / 1_048_576:.2f} MB (−{pct:.1f} %)"
        )
        self._worker = None
        self._refresh_file_label()

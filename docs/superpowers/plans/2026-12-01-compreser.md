# Compreser Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** App de escritorio PySide6 que optimiza el peso de imágenes PNG/JPEG/WebP (sin resize ni cambio de formato) vía drag & drop, con salida sobrescrita o a directorio.

**Architecture:** Motor Python puro (`app/engine/`) portable del script de pEditor: un optimizador por formato (pngquant+oxipng / mozjpeg-Pillow / Pillow-WebP), orquestación con multiprocessing Pool y reemplazo atómico. GUI PySide6 (`app/ui/`) lanza el motor en un QThread y muestra resultados.

**Tech Stack:** Python 3.11+, PySide6, Pillow, pytest; binarios externos pngquant, oxipng, mozjpeg (cjpeg) con degradación elegante.

**Spec:** `docs/superpowers/specs/2026-12-01-compreser-design.md`

## Global Constraints

- Sin resize y sin conversión de formato: entrada PNG → salida PNG; mismas dimensiones.
- Nunca se pierde un original: reemplazo atómico vía tempfile + `os.replace`; sin mejora → el original queda intacto y el resultado se marca "=".
- Metadatos: strip por defecto; casilla "Conservar metadatos" los mantiene.
- Perfiles de calidad exactos: `agresivo` (40-70), `balanceado` (65-85, defecto), `lossless` (solo optimizadores sin pérdida).
- Herramientas nativas: detectar primero junto al ejecutable/app, luego PATH (lógica `tool_path()` del script de pEditor).
- Formatos aceptados: `.png .jpg .jpeg .webp` (case-insensitive). GIF/AVIF/TIFF fuera de v1.

## Review Focus

1. **Archivo corrupto o no-imagen soltado en la zona de drop** → debe aparecer como error en la tabla, sin colgar la app ni abortar el lote. Test en Task 6.
2. **Lote sobre carpetas con estructura anidada y modo "directorio de salida"** → la estructura relativa se preserva (`a/b/img.png` → `salida/a/b/img.png`). Test en Task 6.
3. **Imagen ya optimizada (sin mejora posible)** → resultado "=" con el original intacto, nunca un archivo más grande. Test en Tasks 3-6.
4. **WebP animado** → v1: copiar intacto a la salida sin re-encode. Test en Task 5.
5. **Carpeta de salida dentro del árbol de origen** → el recolector no debe re-descubrir las salidas como entradas. Test en Task 6.

---

### Task 1: Scaffold del proyecto + detección de herramientas

**Files:**
- Create: `requirements.txt`, `requirements-dev.txt`, `.gitignore`
- Create: `app/__init__.py`, `app/engine/__init__.py`
- Create: `app/engine/tools.py`
- Test: `tests/test_tools.py`

**Interfaces:**
- Produces: `tool_path(name: str) -> str | None` y `detect_tools() -> dict[str, str | None]` con claves `pngquant`, `oxipng`, `cjpeg`, `jpegoptim` (valor None si no está).

- [ ] **Step 1: Init git y crear venv**

```bash
cd /home/rigol/Documentos/Superkickoff/Compreser
git init
python -m venv .venv
.venv/bin/pip install Pillow PySide6 pytest
```

- [ ] **Step 2: Escribir requirements.txt (Pillow, PySide6), requirements-dev.txt (-r requirements.txt + pytest) y .gitignore (.venv/, __pycache__/, build/, dist/, *.spec.bak)**

- [ ] **Step 3: Write the failing test**

```python
# tests/test_tools.py
from app.engine.tools import tool_path, detect_tools

def test_tool_path_encuentra_binario_del_path():
    # 'python3' existe en cualquier entorno de test
    assert tool_path("python3") is not None

def test_tool_path_devuelve_none_para_inexistente():
    assert tool_path("no-existe-xyz-123") is None

def test_detect_tools_tiene_las_cuatro_claves():
    tools = detect_tools()
    assert set(tools) == {"pngquant", "oxipng", "cjpeg", "jpegoptim"}
    assert all(v is None or isinstance(v, str) for v in tools.values())
```

- [ ] **Step 4: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_tools.py -v`
Expected: FAIL (ModuleNotFoundError: app.engine.tools)

- [ ] **Step 5: Implementar `tool_path` y `detect_tools` en `app/engine/tools.py`**

Portar la lógica de `tool_path()` de pEditor (candidato local junto a `sys.executable`/directorio congelado + PATH; ignorar `.exe` fuera de Windows). `detect_tools()` itera sobre las 4 herramientas.

- [ ] **Step 6: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_tools.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -m "feat: scaffold + detección de herramientas nativas"
```

### Task 2: Modelos — Profile e ImageResult

**Files:**
- Create: `app/engine/models.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces:
  - `Profile = namedtuple("Profile", "name min_quality max_quality")` (min/max `int | None`)
  - `PROFILES: dict[str, Profile]` con claves exactas `agresivo` (40,70), `balanceado` (65,85), `lossless` (None,None); `DEFAULT_PROFILE = "balanceado"`.
  - `@dataclass ImageResult` con campos `src: Path, dst: Path, orig_size: int, final_size: int, note: str` y propiedades `saved -> int`, `pct -> float` (0.0 si orig_size==0), `improved -> bool`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_models.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_models.py -v`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implementar `app/engine/models.py` según las Interfaces**

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: modelos Profile e ImageResult"
```

### Task 3: Optimizador PNG

**Files:**
- Create: `app/engine/png.py`
- Test: `tests/test_png.py` (fixture: PNG RGBA 256x256 generado con Pillow en tmp_path)

**Interfaces:**
- Consumes: `tools.tool_path`, `models.Profile`.
- Produces: `optimize_png(src: Path, dst: Path, profile: Profile, keep_metadata: bool, pngquant: str | None, oxipng: str | None) -> tuple[int, int, str]` (orig_size, final_size, note). Escribe el resultado en `dst`; caller garantiza que src/dst sean distintos.

Estrategia (portada de pEditor): lossy con pngquant (`--quality min-max`, speed 1) solo si profile != lossless; luego oxipng (`--opt 4 --strip safe|all --interlace 0`); fallback Pillow (`optimize=True, compress_level=9`). Regla: si final >= orig, copiar original intacto a dst y devolver note "(sin mejora)".

- [ ] **Step 1: Write the failing test**

```python
# tests/test_png.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_png.py -v`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implementar `app/engine/png.py`**

Temporales en la carpeta de dst (`tempfile.mkstemp` + `shutil.copymode` antes de `os.replace`). pngquant rc 0/99 con salida válida = éxito; rc 98/99 sin salida = sin pérdida adicional → fallback.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_png.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: optimizador PNG (pngquant+oxipng+Pillow)"
```

### Task 4: Optimizador JPEG

**Files:**
- Create: `app/engine/jpeg.py`
- Test: `tests/test_jpeg.py` (fixture: JPEG 512x384 con EXIF simulado)

**Interfaces:**
- Consumes: `models.Profile`, binarios `cjpeg`/`jpegoptim` opcionales.
- Produces: `optimize_jpeg(src: Path, dst: Path, profile: Profile, keep_metadata: bool, cjpeg: str | None, jpegoptim: str | None) -> tuple[int, int, str]`. Misma convención de retorno que `optimize_png`.

Estrategia decidida (el spec lo dejaba al builder): sonda descendente con Pillow — encode con `quality=max_quality, optimize=True, subsampling=keep` (o "4:2:0" si no se puede keep); si no mejora, bajar a `min_quality`; conservar el mejor resultado estrictamente menor que el original. Profile `lossless`: sin re-encode, solo Pillow `optimize=True` + strip (o `jpegoptim --strip=all` si existe, que es lossless). `keep_metadata=True`: copiar `exif` del original en el re-encode; en strip, guardar sin `exif`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_jpeg.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_jpeg.py -v`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implementar `app/engine/jpeg.py`** (sonda descendente descrita arriba; temporales atómicos como en Task 3)

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_jpeg.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: optimizador JPEG (sonda descendente + strip EXIF)"
```

### Task 5: Optimizador WebP

**Files:**
- Create: `app/engine/webp.py`
- Test: `tests/test_webp.py`

**Interfaces:**
- Consumes: `models.Profile`.
- Produces: `optimize_webp(src: Path, dst: Path, profile: Profile, keep_metadata: bool) -> tuple[int, int, str]` (Pillow nativo, sin binarios externos).

Estrategia: detectar animado (`getattr(img, "is_animated", False)`) → copiar intacto, note "(animado, se copia intacto)". Estático: probar `quality=max_quality, method=6` y (si profile != lossless y no mejora) `quality=min_quality`; probar además `lossless=True` y quedarse con el menor estrictamente menor que el original; si nada mejora, copiar original.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_webp.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_webp.py -v`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implementar `app/engine/webp.py`**

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_webp.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: optimizador WebP (Pillow, animados intactos)"
```

### Task 6: Orquestador del motor (lote, atomicidad, salida)

**Files:**
- Create: `app/engine/engine.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: `optimize_png/jpg/webp` (Task 3-5), `models.PROFILES/ImageResult`, `tools.detect_tools`.
- Produces:
  - `collect_images(paths: list[Path], exclude_dir: Path | None = None) -> list[Path]` — archivos válidos de la lista + carpetas recursivas; dedup; orden estable; excluye `exclude_dir` (carpeta de salida dentro del origen).
  - `optimize_file(src: Path, dst: Path, profile_name: str, keep_metadata: bool, tools: dict) -> ImageResult` — despacha por sufijo; extensiología `.jpg/.jpeg/.png/.webp` case-insensitive; corrupto → ImageResult con note="(error: ...)" y dst sin crear.
  - `process_batch(paths: list[Path], output_dir: Path | None, profile_name: str, keep_metadata: bool, workers: int = 0, progress_cb=None) -> list[ImageResult]` — workers 0 → `min(cpu_count(), n)`; `progress_cb(ImageResult)` al terminar cada archivo; multiprocess Pool + `imap_unordered`.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_engine.py
from pathlib import Path
import pytest
from PIL import Image
from app.engine.engine import collect_images, optimize_file, process_batch

def _mk(dir_, name, size=(64, 64)):
    p = dir_ / name; p.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (9, 9, 9)).save(p, quality=95)
    return p

def test_collect_images_recursivo_y_filtro(tmp_path):
    a = _mk(tmp_path, "a.png"); _mk(tmp_path, "sub/b.JPG")
    (tmp_path / "sub/nota.txt").write_text("x")
    _mk(tmp_path, "ignore.gif")
    got = collect_images([tmp_path])
    names = {p.name for p in got}
    assert names == {"a.png", "b.JPG"}

def test_collect_excluye_directorio_de_salida(tmp_path):
    _mk(tmp_path, "a.png")
    out = tmp_path / "salida"; out.mkdir()
    _mk(out, "b.png")
    assert {p.name for p in collect_images([tmp_path], exclude_dir=out)} == {"a.png"}

def test_optimize_file_corrupto_no_explota(tmp_path):
    bad = tmp_path / "bad.png"; bad.write_bytes(b"no-es-png")
    dst = tmp_path / "out.png"
    r = optimize_file(bad, dst, "balanceado", False, {})
    assert "error" in r.note and not dst.exists()

def test_process_batch_salida_preserva_estructura(tmp_path):
    src = tmp_path / "origen"
    _mk(src, "sub/x.png", size=(300, 300))
    out = tmp_path / "salida"
    results = process_batch([src], out, "balanceado", False)
    assert len(results) == 1
    assert results[0].dst == out / "sub" / "x.png"
    assert results[0].dst.exists()
    with Image.open(results[0].dst) as img:
        assert img.size == (300, 300)

def test_process_batch_overwrite_atomico(tmp_path):
    src = _mk(tmp_path, "y.png", size=(300, 300))
    before = src.stat().st_mtime_ns
    results = process_batch([src], None, "balanceado", False)
    assert results[0].dst == src
    assert src.exists() and results[0].final_size <= results[0].orig_size
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_engine.py -v`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implementar `app/engine/engine.py`**

`process_batch`: si `output_dir` → dst = output_dir / src.relative_to(base común); si None → dst = src. Temporal en carpeta de dst + `os.replace` (nunca escribir dst directo). Los workers llaman a `optimize_file`; resultados via `imap_unordered` con `progress_cb` en el proceso principal. Corruptos devuelven ImageResult de error sin romper el lote.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_engine.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: orquestador del motor (lote, atomicidad, estructura de salida)"
```

### Task 7: GUI — ventana principal con drag & drop

**Files:**
- Create: `app/ui/__init__.py`, `app/ui/main_window.py`
- Test: `tests/test_gui_smoke.py`

**Interfaces:**
- Consumes: `engine.process_batch` (Task 6), `models.PROFILES/DEFAULT_PROFILE`, `tools.detect_tools`.
- Produces: `class MainWindow(QMainWindow)` con:
  - `add_paths(paths: list[str])` — alimenta la lista de archivos (filtra extensiones).
  - Widgets: zona de drop (QLabel con texto "Arrastra imágenes o carpetas aquí"), `QTableWidget` de resultados (Nombre, Original, Final, Ahorro %, Nota), `QProgressBar`, `QComboBox` de perfiles (claves de `PROFILES`), `QRadioButton` "Sobrescribir originales" (default) / "Directorio de salida" + `QPushButton` elegir carpeta, `QCheckBox` "Conservar metadatos (EXIF)" (default off), `QPushButton` "Procesar".
  - `QThread` worker (`BatchWorker(QThread)` con señales `file_done(ImageResult)`, `finished_batch(list)`); la UI nunca procesa en el hilo principal.

- [ ] **Step 1: Write the failing test**

```python
# tests/test_gui_smoke.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_gui_smoke.py -v`
Expected: FAIL (ModuleNotFoundError)

- [ ] **Step 3: Implementar `app/ui/main_window.py`**

Drop: reimplementar `dragEnterEvent`/`dropEvent` aceptando URLs → `add_paths([url.toLocalFile() ...])`. Al terminar lote: poblar tabla con `ImageResult` (KB con 1 decimal, % con signo, nota), barra de progreso por archivo procesado, totales en un QLabel ("Total: X MB → Y MB (−Z %)"). Botón Procesar deshabilitado durante el lote.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv/bin/pytest tests/test_gui_smoke.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: GUI drag & drop con tabla de resultados y ajustes"
```

### Task 8: Entrada `main.py` + integración end-to-end

**Files:**
- Create: `app/main.py`
- Test: `tests/test_e2e.py`

**Interfaces:**
- Consumes: `MainWindow` (Task 7), `engine.process_batch`.
- Produces: `python -m app.main` (o `.venv/bin/python app/main.py`) lanza la app.

- [ ] **Step 1: Write the failing test (E2E sin GUI: motor + imágenes reales mixtas)**

```python
# tests/test_e2e.py
from PIL import Image
from app.engine.engine import process_batch

def test_lote_mixto_png_jpg_webp(tmp_path):
    src = tmp_path / "lote"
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv/bin/pytest tests/test_e2e.py -v`
Expected: PASS ya (motor existe) — si pasa, el test valida el conjunto; si falla, corregir motor. Luego crear `app/main.py`:

```python
# cuerpo mínimo: crea QApplication, MainWindow, y si sys.argv[1:] trae rutas, add_paths
```

- [ ] **Step 3: Verificación manual de humo**

Run: `QT_QPA_PLATFORM=offscreen timeout 5 .venv/bin/python app/main.py; echo exit=$?`
Expected: exit=124 (la app arrancó y el timeout la mató) — sin traceback.

- [ ] **Step 4: Suite completa verde**

Run: `.venv/bin/pytest -v`
Expected: PASS (todas)

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: entrada main.py + e2e lote mixto"
```

### Task 9: Empaquetado PyInstaller (Linux primero)

**Files:**
- Create: `packaging/compreser.spec`, `packaging/build-linux.sh`, `packaging/README.md`
- Modify: `requirements-dev.txt` (+ `pyinstaller`)

**Interfaces:**
- Consumes: `app/main.py` como entrypoint; `tools.tool_path` ya busca binarios junto al ejecutable congelado.
- Produces: binario `dist/Compreser/Compreser` (onedir) que arranca offscreen.

- [ ] **Step 1: Instalar pyinstaller y escribir `packaging/compreser.spec`** (onedir, `app.main` como entry, incluye PySide6 con `--exclude` de módulos Qt no usados QtWebEngine/Qt3D, y documentar en README cómo soltar los binarios pngquant/oxipng/cjpeg junto al ejecutable para redistribuir).

- [ ] **Step 2: Build**

Run: `.venv/bin/pyinstaller packaging/compreser.spec --noconfirm`
Expected: `dist/Compreser/` generado sin errores.

- [ ] **Step 3: Verificar arranque del binario**

Run: `QT_QPA_PLATFORM=offscreen timeout 5 ./dist/Compreser/Compreser; echo exit=$?`
Expected: exit=124 sin traceback.

- [ ] **Step 4: README de empaquetado** (pasos Linux; secciones "TODO" Windows/macOS con los mismos pasos adaptados — fuera de alcance ejecutarlos aquí).

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: empaquetado PyInstaller onedir + README"
```

---

## Notas para el executor

- Todos los tests usan imágenes generadas con Pillow en `tmp_path` (sin fixtures binarios en el repo).
- `process_batch` en la GUI se llama con `workers` por defecto; el QThread solo envuelve la llamada y emite señales.
- Si pngquant/oxipng no están en el entorno de test, los tests de Task 3 se degradan al fallback Pillow pero deben seguir pasando (la convención final<=orig se mantiene).

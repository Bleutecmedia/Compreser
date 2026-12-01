# Compreser — Diseño

Fecha: 2026-12-01
Estado: borrador para aprobación

## Intento y por qué

App de escritorio multiplataforma (Linux/Windows/macOS) que reduce el peso de
imágenes sin cambiar sus dimensiones ni su formato: el "tinypng.com" local.
Existe un motor probado en `pEditor/scripts/compresor/comprimir_imagenes.py`
(pngquant → oxipng → Pillow, con multiprocessing y reemplazo atómico); la app
lo generaliza a PNG + JPEG + WebP y le pone interfaz gráfica drag & drop.

## Objetivos

- Drag & drop de una o muchas imágenes (también carpetas, recursivo).
- Optimización sin resize y sin conversión de formato: entra PNG, sale PNG.
- Motor por formato:
  - PNG → pngquant (lossy, rango de calidad) → oxipng (lossless + strip) → fallback Pillow.
  - JPEG → re-encode con rango de calidad y strip de metadatos (mozjpeg si está
    disponible; si no, Pillow con optimize). Dimensión y subsampling intactos.
  - WebP → Pillow nativo (lossy con rango de calidad, lossless para WebP sin pérdida).
- Modo de salida elegible por lote: sobrescribir originales, o directorio de
  salida (se preserva la estructura relativa de carpetas).
- Informe por archivo: original → final (KB, %), más total del lote. Archivos
  donde no hay mejora se conservan/copian tal cual y se marcan "=".
- Concurrencia: multiprocessing Pool (mismo enfoque del script).
- Empaquetado: PyInstaller, binarios de herramientas incluidos por plataforma.

## No-objetivos (y anti-objetivos)

- No cambiar tamaño/dimensiones (ni siquiera opcionalmente en v1).
- No convertir formatos (PNG→WebP etc. queda fuera: es otra app).
- No subir nada a servicios externos: todo local.
- No editar imágenes (recorte, filtros…).
- Anti-objetivo: perder un original. Reemplazo atómico vía tempfile
  (`os.replace`), nunca a mitad de proceso; sin mejora, el original queda intacto.

## Restricciones

- Herramientas nativas (pngquant, oxipng, mozjpeg/jpegoptim, cwebp) se
  detectan primero junto al ejecutable de la app, luego en el PATH (misma
  lógica `tool_path()` del script). En el empaquetado viajan dentro de la app.
- Licencias de las herramientas permiten redistribución (pngquant BSD-like,
  oxipng MIT, mozjpeg BSD-style, libwebp BSD).
- Metadatos: se eliminan por defecto (strip), con casilla para conservarlos
  (relevante para EXIF de fotos).

## Enfoques considerados (cómo)

1. **Python + PySide6** — elegido. Reutiliza casi íntegro el motor Python
   existente; empaquetado ya dominado con pEditor (AppImage). Costo: binario
   grande (~80-150 MB con Qt).
2. Tauri — binario mínimo, pero reescribir el motor en Rust o puentearlo.
3. Electron + sidecar Python — dos runtimes, el paquete más pesado.

## Decisiones tomadas

- **PySide6**, un solo proceso GUI + Pool de workers.
- **Calidad**: 3 perfiles ("Agresivo", "Balanceado" por defecto, "Sin pérdida")
  que mapean al rango de calidad del motor (p.ej. 40-70 / 65-85 / lossless).
- **EXIF**: strip por defecto, casilla "Conservar metadatos".
- **GIF/AVIF/TIFF/BMP**: fuera de v1; el motor queda preparado para añadirlos
  (best-effort) después.
- Nombre de la app: **Compreser** (coincide con el directorio del proyecto).

## Estructura prevista

```
Compreser/
  app/
    main.py          # entrada, ventana PySide6
    ui/              # zona de drop, tabla de resultados, ajustes, progreso
    engine/
      engine.py      # orquestación (Pool, temporales atómicos, informe)
      png.py  jpeg.py  webp.py   # un optimizador por formato
      tools.py       # tool_path() / detección de binarios
  tools/             # binarios por plataforma para empaquetar
  packaging/         # specs PyInstaller (AppImage, Win, mac)
  docs/superpowers/specs/
```

## Lo que queda al constructor

- Detalles visuales (tema, layout fino), textos de la UI.
- Elección concreta de la forma de medir "calidad" del re-encode JPEG
  (prueba descendente tipo pngquant vs. calidad fija por perfil).
- Manejo fino de WebP animado (v1: pasarlo intacto, optimizar solo estáticos).

## Pendiente de decidir por el usuario

- Ninguno abierto.

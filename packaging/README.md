# Empaquetado de Compreser (PyInstaller)

## CI: builds multiplataforma automáticos

`.github/workflows/release.yml` se dispara al **publicar una release** y:

1. Construye la app en paralelo en `ubuntu-latest` y `windows-latest`
   (Python 3.14, alineado con el .venv de desarrollo — el comportamiento de
   multiprocessing depende del intérprete; PyInstaller + el spec de este
   directorio). macOS quedó fuera de la
   matriz: en repos privados consume minutos a 10x y la org se queda sin
   cuota (GitHub cancela el job a los ~15 min); su paso de build se retiró
   del workflow (está en el historial de git). Para reactivarlo, añadir
   `macos-latest` a la matriz con su paso `brew install pngquant oxipng
   jpegoptim` y el build equivalente al de Linux.
2. Instala las herramientas nativas de cada plataforma
   (apt / brew / chocolatey: pngquant, oxipng, jpegoptim) y las suelta junto
   al ejecutable; si alguna falta, la app degrada a Pillow (no rompe el build).
3. En Linux corre el smoke test offscreen (exit 124 esperado).
4. Empaqueta `Compreser-<plataforma>.zip` y lo sube como asset de la release
   (`gh release upload --clobber`).

Plataformas que genera: `linux-x64`, `windows-x64`.

También se puede disparar manualmente (workflow_dispatch) para probar el
pipeline sin crear release: los zips quedan como artefactos de la ejecución.

Nota de licencias en los zips generados por CI: jpegoptim es GPL-2+; si vas
a distribuir los bundles públicamente, incluye el código fuente u oferta
escrita (ver sección de licencias más abajo).

## Linux

```bash
./packaging/build-linux.sh
```

El script:

1. Crea `.venv` e instala `requirements-dev.txt` + `pyinstaller` si faltan.
2. Construye `dist/Compreser/` (onedir) con `packaging/compreser.spec`
   (entrypoint `app/main.py`, excluye los módulos Qt no usados).
3. Copia los binarios nativos disponibles en el PATH (`pngquant`, `oxipng`,
   `cjpeg`, `jpegoptim`) junto al ejecutable — `app/engine/tools.py` los busca
   primero ahí cuando corre congelado. Si alguno falta, la app degrada a
   Pillow para ese formato (no es error).

Verificación rápida:

```bash
QT_QPA_PLATFORM=offscreen timeout 5 ./dist/Compreser/Compreser   # exit 124 = arrancó
```

Para AppImage: usar `linuxdeploy`/`appimagetool` sobre `dist/Compreser/`
con un `.desktop` y un icono (pendiente, fuera del alcance v1).

## Windows (TODO)

1. `py -m venv .venv && .venv\Scripts\pip install -r requirements-dev.txt pyinstaller`
2. `.venv\Scripts\pyinstaller packaging\compreser.spec --noconfirm`
3. Soltar `pngquant.exe`, `oxipng.exe`, `cjpeg.exe`, `jpegoptim.exe` en `dist\Compreser\`
   (descargarlos de los releases oficiales de cada proyecto).
4. Verificar arranque y, opcionalmente, crear el instalador con Inno Setup.

## macOS (TODO)

1. `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt pyinstaller`
2. `.venv/bin/pyinstaller packaging/compreser.spec --noconfirm`
3. Soltar los binarios nativos (brew install pngquant oxipng mozjpeg) en `dist/Compreser/`.
4. Para un `.app` firmado: `--windowed` ya está cubierto por `console=False`;
   firmar con `codesign` y notarizar si se va a distribuir fuera de la máquina.

## Licencias de los binarios redistribuidos

- pngquant: BSD-like (patent grant de libpng) — permite redistribución.
- oxipng: MIT.
- mozjpeg (cjpeg): BSD-style.
- jpegoptim: GPL-2+ — redistribuir el binario requiere acompañar el código
  fuente o una oferta escrita (verificar antes de distribuir instaladores).

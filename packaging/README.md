# Empaquetado de Compreser (PyInstaller)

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

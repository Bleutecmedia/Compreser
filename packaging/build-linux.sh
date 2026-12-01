#!/usr/bin/env bash
# Build de Compreser para Linux (AppImage-friendly: produce dist/Compreser/).
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d .venv ]; then
    python -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt pyinstaller
fi

.venv/bin/pyinstaller packaging/compreser.spec --noconfirm

# Binarios nativos junto al ejecutable (tool_path los busca ahí primero).
for tool in pngquant oxipng cjpeg jpegoptim; do
    src="$(command -v "$tool" || true)"
    if [ -n "$src" ]; then
        cp -v "$src" dist/Compreser/
    else
        echo "  [!] '$tool' no está en el PATH: no se incluye (la app degradará a Pillow)"
    fi
done

echo "Listo: dist/Compreser/Compreser"

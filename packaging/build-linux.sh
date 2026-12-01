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
# Un binario con librerías sin resolver (p.ej. pngquant de apt enlazado a
# libimagequant.so.0 que no viaja en el zip) rompe en la máquina destino y la
# app degrada a Pillow en silencio: se verifica con ldd antes de copiarlo.
for tool in pngquant oxipng cjpeg jpegoptim; do
    src="$(command -v "$tool" || true)"
    if [ -z "$src" ]; then
        echo "  [!] '$tool' no está en el PATH: no se incluye (la app degradará a Pillow)"
        continue
    fi
    if ldd "$src" 2>/dev/null | grep -q "not found"; then
        echo "  [!] '$tool' ($src) tiene librerías sin resolver: no se incluye"
        ldd "$src" | grep "not found" || true
        continue
    fi
    cp -v "$src" dist/Compreser/
    # Dependencias no-base del binario (p.ej. libimagequant de pngquant en
    # Debian/Ubuntu, libjpeg de jpegoptim): en el runner resuelven porque el
    # paquete trae sus deps, pero en la máquina destino no existen y el
    # binario se rompe (la app degrada a Pillow en silencio). Se empaquetan
    # en dist/Compreser/lib/ y tools.tool_env() las resuelve vía LD_LIBRARY_PATH.
    mkdir -p dist/Compreser/lib
    while read -r lib; do
        [ -n "$lib" ] || continue
        case "$(basename "$lib")" in
            libc.so*|libm.so*|libdl.so*|libpthread.so*|librt.so*|ld-linux*|libgcc_s.so*|libstdc++.so*) continue ;;
        esac
        [ -e "dist/Compreser/lib/$(basename "$lib")" ] || cp -Lv "$lib" dist/Compreser/lib/
    done < <(ldd "$src" 2>/dev/null | awk '/=> \// {print $3}')
done

echo "Listo: dist/Compreser/Compreser"

# -*- mode: python ; coding: utf-8 -*-
import os
# Spec de PyInstaller para Compreser (Linux). Build:
#   .venv/bin/pyinstaller packaging/compreser.spec --noconfirm
# Resultado: dist/Compreser/ (onedir). Los binarios nativos (pngquant, oxipng,
# cjpeg, jpegoptim) se sueltan junto al ejecutable dist/Compreser/ — ver README.

a = Analysis(
    [os.path.join(SPECPATH, "..", "app", "main.py")],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        # Módulos Qt grandes que la app no usa.
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebChannel",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.Qt3DInput",
        "PySide6.Qt3DLogic",
        "PySide6.Qt3DAnimation",
        "PySide6.Qt3DExtras",
        "PySide6.QtQuick",
        "PySide6.QtQml",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "PySide6.QtMultimedia",
        "PySide6.QtPdf",
        "PySide6.QtSql",
        "PySide6.QtTest",
        "tkinter",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Compreser",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Compreser",
)

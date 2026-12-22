# PyInstaller spec for NoTrace Files (Windows portable / installer payload).
# Build:  pyinstaller NoTraceFiles.spec
# The bundled ExifTool engine is expected at bin/exiftool/ (see BUILDING.md);
# it is not stored in this repository.
# Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
import os

datas = [("assets/web/index.html", "assets/web")]
if os.path.isdir("bin/exiftool"):
    datas.append(("bin/exiftool", "bin/exiftool"))
if os.path.isfile("assets/app_icon.ico"):
    datas.append(("assets/app_icon.ico", "assets"))

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=["core.metadata_engine_legacy"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="NoTrace_Files",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/app_icon.ico" if os.path.isfile("assets/app_icon.ico") else None,
)

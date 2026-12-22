# Building NoTrace Files from source

Developer: **Yeasin Arafat Sadiq** — https://sadiqtbh.dev · Official site: https://notracefiles.app

NoTrace Files is a free, 100% offline metadata cleaner for Windows and Android.
This repository contains the desktop (Windows) app source: a Python core engine
with a WebView2 interface and a CustomTkinter fallback UI.

## Layout

- `main.py` — desktop entry point (WebView2 first, CustomTkinter fallback;
  file/folder arguments from the Explorer context menu are cleaned directly)
- `core/metadata_engine.py` — inspection: bundled ExifTool engine with a pure
  Python fallback, privacy risk classification and score
- `core/metadata_engine_legacy.py` — pure Python metadata readers
  (image EXIF/GPS/XMP, PDF, Office, audio, video)
- `core/metadata_cleaner.py` — cleaning presets (`nuclear`, `social`,
  `document`, `creator`), lossless JPEG/PNG/MP4 binary scrubbers, PDF/Office/
  audio/video cleaning, watermark, timestamp wipe, hash randomisation,
  post-scrub verification
- `core/file_utils.py` — hashing (MD5 + SHA-256), categories, atomic replace
- `core/shell_integration.py` — Windows Explorer right-click menu (HKCU)
- `gui/webview_app.py` — pywebview bridge (`window.pywebview.api`)
- `gui/app.py` — CustomTkinter fallback UI
- `assets/web/index.html` — the desktop interface
- `tests/` — engine tests (run on generated temp files only)

## Run from source

```powershell
python -m pip install -r requirements.txt
python main.py
```

## ExifTool engine

For exhaustive tag coverage (HEIC, RAW, video containers) the app uses the
ExifTool engine by Phil Harvey, bundled in the release builds at
`bin/exiftool/exiftool.exe`. It is not stored in this repository. Download
ExifTool from https://exiftool.org and place it at `bin/exiftool/`, or install
it on your PATH. Without it, the pure Python fallback still inspects and
losslessly cleans JPEG/PNG and cleans PDF, Office, audio and MP4/MOV files.

## Build the Windows executable

```powershell
python -m pip install pyinstaller
pyinstaller NoTraceFiles.spec
```

## Tests

```powershell
python -m pytest tests -q
```

## Privacy

No account, no uploads, no analytics, no telemetry. Files are inspected and
cleaned entirely on your device.

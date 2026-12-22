"""
NoTrace Files - Desktop Entry Point
Your files, Clean and Private.
Developer: Yeasin Arafat Sadiq (https://www.sadiqtbh.dev)
"""

import os
import sys


def is_msix_packaged() -> bool:
    """Detect if running inside an MSIX / AppX package container."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        length = ctypes.c_uint32(0)
        result = ctypes.windll.kernel32.GetCurrentPackageFullName(
            ctypes.byref(length), None)
        return result != 15700  # APPMODEL_ERROR_NO_PACKAGE
    except Exception:
        return False


def start_app() -> None:
    """Starts the modern Edge Chromium WebView2 app; falls back to CustomTkinter if unavailable."""
    # Files passed by the Explorer context menu / command line: clean them
    # directly (in place, timestamps wiped) and exit.
    paths = [p for p in sys.argv[1:] if os.path.exists(p)]
    if paths:
        from core.metadata_cleaner import clean_file
        from gui.webview_app import SUPPORTED_EXTENSIONS
        from pathlib import Path
        targets = []
        for path in paths:
            if os.path.isdir(path):
                for root, _dirs, names in os.walk(path):
                    targets += [os.path.join(root, n) for n in names
                                if Path(n).suffix.lower() in SUPPORTED_EXTENSIONS]
            else:
                targets.append(path)
        for target in targets:
            result = clean_file(target, in_place=True, wipe_disk_timestamps=True,
                                randomize_hash=True, preset="nuclear")
            print(f"{'Cleaned' if result.success else 'Failed'}: {target} - {result.message}")
        return
    try:
        from gui.webview_app import run_app
        run_app()
    except Exception as exc:
        print(f"WebView2 launch note ({exc}), falling back to desktop fallback UI...")
        try:
            from gui.app import main
            main()
        except Exception as fallback_exc:
            print(f"Fallback UI error: {fallback_exc}")
            raise


if __name__ == "__main__":
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "YeasinArafatSadiq.NoTraceFiles.App.2.0.3")
        except Exception:
            pass
    root_dir = os.path.dirname(os.path.abspath(__file__))
    if root_dir not in sys.path:
        sys.path.insert(0, root_dir)
    start_app()

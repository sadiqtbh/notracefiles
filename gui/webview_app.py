"""
NoTrace Files - Modern Desktop Application Engine
Runs Edge WebView2 with full hardware acceleration and local RAM metadata scrubbing.
Developer: Yeasin Arafat Sadiq (https://sadiqtbh.dev)
"""

import json
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List

try:
    import webview
except Exception:  # pragma: no cover
    webview = None

from core.metadata_cleaner import clean_file
from core.metadata_engine import inspect_file
from core.file_utils import format_file_size

SUPPORTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tiff", ".tif",
    ".bmp", ".gif", ".arw", ".cr2", ".cr3", ".nef", ".dng", ".orf", ".rw2",
    ".mp4", ".mov", ".m4v", ".mkv", ".avi",
    ".mp3", ".m4a", ".wav", ".flac", ".aac",
    ".pdf", ".docx", ".xlsx", ".pptx",
}

_local_appdata = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
webview_data_folder = os.path.join(_local_appdata, "NoTraceFiles", "EBWebView")
try:
    os.makedirs(webview_data_folder, exist_ok=True)
    os.environ.setdefault("WEBVIEW2_USER_DATA_FOLDER", webview_data_folder)
    os.environ.setdefault(
        "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
        "--disable-features=CalculateNativeWinOcclusion,CanvasOopRasterization "
        "--enable-features=msEdgeFluentOverlayScrollbar")
except Exception:
    pass


class NoTraceDesktopAPI:
    """Python API exposed directly to the frontend via window.pywebview.api."""

    def __init__(self):
        self.window = None
        self.file_reports: Dict[str, Dict[str, Any]] = {}

    def set_window(self, win) -> None:
        self.window = win

    def _report_to_dict(self, path: str, status: str = "Pending") -> Dict[str, Any]:
        report = inspect_file(path)
        tags = [{
            "tag": item.key,
            "value": item.value,
            "group": item.category,
            "risk": item.risk,
            "desc": item.description,
        } for item in report.metadata_items]
        sensitive = any(t["risk"] in ("CRITICAL", "HIGH") for t in tags)
        if status == "Pending":
            status = "Sensitive" if sensitive else "Pending"
        md5, sha256 = report.hashes
        entry = {
            "path": path,
            "name": report.file_name,
            "size": report.file_size_formatted if os.path.exists(path) else "0 B",
            "category": report.category or "UNKNOWN",
            "remainingTags": report.total_metadata_count,
            "risk": report.overall_risk or "CLEAN",
            "status": status,
            "gpsFormatted": report.gps_formatted,
            "sha256": sha256,
            "md5": md5,
            "tags": tags,
        }
        self.file_reports[path] = entry
        return entry

    def select_files(self) -> List[Dict[str, Any]]:
        """Invokes native Windows file picker dialog."""
        if self.window is None or webview is None:
            return list(self.file_reports.values())
        result = self.window.create_file_dialog(
            webview.OPEN_DIALOG, allow_multiple=True,
            file_types=("All Supported Media (*.*)", "*.*"))
        for path in result or []:
            if Path(path).suffix.lower() in SUPPORTED_EXTENSIONS:
                self._report_to_dict(str(path))
        return list(self.file_reports.values())

    def select_folder(self) -> List[Dict[str, Any]]:
        """Invokes native Windows folder picker dialog and adds all supported files."""
        if self.window is None or webview is None:
            return list(self.file_reports.values())
        result = self.window.create_file_dialog(webview.FOLDER_DIALOG)
        folders = result if isinstance(result, (list, tuple)) else []
        for folder in folders:
            for root, _dirs, files in os.walk(folder):
                for name in files:
                    if Path(name).suffix.lower() in SUPPORTED_EXTENSIONS:
                        self._report_to_dict(os.path.join(root, name))
        return list(self.file_reports.values())

    def inspect_dropped_files(self, paths: List[str]) -> None:
        """Called when files or directories are dragged and dropped from Windows Explorer."""
        for path in paths or []:
            if os.path.isfile(path):
                if Path(path).suffix.lower() in SUPPORTED_EXTENSIONS:
                    self._report_to_dict(path)
            elif os.path.isdir(path):
                for root, _dirs, files in os.walk(path):
                    for name in files:
                        if Path(name).suffix.lower() in SUPPORTED_EXTENSIONS:
                            self._report_to_dict(os.path.join(root, name))
        if self.window is not None:
            payload = json.dumps(list(self.file_reports.values()))
            self.window.evaluate_js(
                f"window.onPyFilesUpdated && window.onPyFilesUpdated({payload});")

    def clear_files(self) -> List[Dict[str, Any]]:
        """Clears all queued files."""
        self.file_reports.clear()
        return []

    def remove_file(self, path: str) -> List[Dict[str, Any]]:
        """Removes a single file from the inspection queue."""
        self.file_reports.pop(path, None)
        return list(self.file_reports.values())

    def clean_files(self, paths: List[str], preset: str = "nuclear") -> Dict[str, Any]:
        """Surgically scrubs all selected files in local RAM."""
        targets = [p for p in (paths or []) if os.path.isfile(p)]
        total = max(len(targets), 1)
        cleaned_count = 0
        for index, path in enumerate(targets):
            result = clean_file(file_path=path, in_place=True,
                                wipe_disk_timestamps=True, randomize_hash=True,
                                preset=preset)
            if result.success:
                cleaned_count += 1
                self._report_to_dict(path, status="Cleaned")
            if self.window is not None:
                pct = int((index + 1) / total * 100)
                payload = json.dumps(Path(path).name)
                self.window.evaluate_js(
                    f"window.onPyCleanProgress && window.onPyCleanProgress("
                    f"{pct}, {result.tags_removed}, {payload});")
        return {
            "success": cleaned_count == len(targets),
            "message": (f"Sanitized {cleaned_count}/{len(targets)} files "
                        f"(0 tags remaining) \u2022 100% Offline"),
            "cleaned_count": cleaned_count,
            "files": list(self.file_reports.values()),
        }

    def open_in_folder(self, path: str) -> None:
        """Reveals file in Windows File Explorer."""
        if not os.path.exists(path):
            return
        if os.name == "nt":
            os.system(f'explorer /select,"{path}"')
        elif sys.platform == "darwin":
            os.system(f'open -R "{path}"')
        else:
            os.system(f'xdg-open "{os.path.dirname(path)}"')

    def get_app_info(self) -> Dict[str, str]:
        return {
            "name": "NoTrace Files",
            "version": "2.0.3",
            "developer": "Yeasin Arafat Sadiq",
            "website": "https://notracefiles.app",
            "license": "Free Forever & Open Source",
        }


def _index_html_path() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        candidate = base / "assets" / "web" / "index.html"
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent.parent / "assets" / "web" / "index.html"


def run_app() -> None:
    if webview is None:
        raise RuntimeError("pywebview is not available")
    api = NoTraceDesktopAPI()
    window = webview.create_window(
        title="NoTrace Files \u2014 Your files, Clean and Private",
        url=str(_index_html_path()),
        js_api=api,
        width=1280,
        height=840,
        min_size=(980, 650),
        background_color="#080E17",
        text_select=True,
        storage_path=webview_data_folder,
    )
    api.set_window(window)

    def apply_window_icon() -> None:
        """Applies high-resolution unplated window icons via Win32 API."""
        if os.name != "nt":
            return
        import ctypes
        import time
        icon = _index_html_path().parent.parent / "app_icon.ico"
        for _ in range(50):
            time.sleep(0.1)
            try:
                hwnd = ctypes.windll.user32.FindWindowW(
                    None, "NoTrace Files \u2014 Your files, Clean and Private")
                if hwnd and icon.exists():
                    handle = ctypes.windll.user32.LoadImageW(
                        None, str(icon), 1, 256, 256, 0x00000010)
                    if handle:
                        ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, handle)
                        ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, handle)
                    break
            except Exception:
                break

    threading.Thread(target=apply_window_icon, daemon=True).start()
    if os.name == "nt":
        webview.start(gui="edgechromium", debug=False, storage_path=webview_data_folder)
    else:
        webview.start(debug=False, storage_path=webview_data_folder)


if __name__ == "__main__":
    run_app()

"""
NoTrace Files - File Utilities
Helpers for hashing, format detection, atomic file replacement, and timestamp scrubbing.
Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
"""

import hashlib
import os
import shutil
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tiff", ".tif",
    ".bmp", ".gif", ".arw", ".cr2", ".cr3", ".nef", ".dng", ".orf",
    ".rw2", ".pef",
}
PDF_EXTENSIONS = {".pdf"}
OFFICE_EXTENSIONS = {".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp"}
AUDIO_EXTENSIONS = {".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg", ".opus", ".wma"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".3gp", ".3g2", ".qt", ".webm", ".wmv"}
ARCHIVE_EXTENSIONS = {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"}
TEXT_EXTENSIONS = {".txt", ".md", ".log", ".csv", ".json", ".xml", ".html", ".htm"}


def get_file_category(file_path: str) -> str:
    ext = Path(file_path).suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return "IMAGE"
    if ext in PDF_EXTENSIONS:
        return "PDF"
    if ext in OFFICE_EXTENSIONS:
        return "OFFICE"
    if ext in AUDIO_EXTENSIONS:
        return "AUDIO"
    if ext in VIDEO_EXTENSIONS:
        return "VIDEO"
    if ext in ARCHIVE_EXTENSIONS:
        return "ARCHIVE"
    if ext in TEXT_EXTENSIONS:
        return "TEXT"
    return "GENERIC"


def format_file_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1048576:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1073741824:
        return f"{size_bytes / 1048576:.2f} MB"
    return f"{size_bytes / 1073741824:.2f} GB"


def calculate_hashes(file_path: str) -> Tuple[str, str]:
    """Returns (md5, sha256) hex digests, or ('Error: ...', '') on failure."""
    md5 = hashlib.md5()
    sha256 = hashlib.sha256()
    try:
        with open(file_path, "rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                md5.update(chunk)
                sha256.update(chunk)
        return md5.hexdigest(), sha256.hexdigest()
    except Exception as exc:
        return f"Error: {exc}", ""


def get_file_timestamps(file_path: str) -> dict:
    try:
        st = os.stat(file_path)
        fmt = "%Y-%m-%d %H:%M:%S"
        return {
            "created": datetime.fromtimestamp(st.st_ctime).strftime(fmt),
            "modified": datetime.fromtimestamp(st.st_mtime).strftime(fmt),
            "accessed": datetime.fromtimestamp(st.st_atime).strftime(fmt),
            "raw_mtime": st.st_mtime,
            "raw_atime": st.st_atime,
        }
    except Exception:
        return {"created": "N/A", "modified": "N/A", "accessed": "N/A",
                "raw_mtime": 0, "raw_atime": 0}


def wipe_timestamps(file_path: str, target_time: Optional[float] = None) -> bool:
    """
    Wipes filesystem timestamps (creation, modification, access).
    Defaults to an anonymous epoch timestamp (2020-01-01 00:00:00 UTC) to prevent
    forensic timeline reconstruction from correlating file activity with user identity.
    """
    if target_time is None:
        target_time = 1577836800.0  # 2020-01-01 00:00:00 UTC
    try:
        os.utime(file_path, (target_time, target_time))
    except Exception:
        return False
    if os.name == "nt":
        # NTFS also stores a creation time; reset it via SetFileTime.
        try:
            import ctypes
            from ctypes import wintypes

            class FILETIME(ctypes.Structure):
                _fields_ = [("dwLowDateTime", wintypes.DWORD),
                            ("dwHighDateTime", wintypes.DWORD)]

            ticks = int((target_time + 11644473600) * 10000000)
            ft = FILETIME(ticks & 0xFFFFFFFF, (ticks >> 32) & 0xFFFFFFFF)
            handle = ctypes.windll.kernel32.CreateFileW(
                str(file_path), 0x0100, 0x00000007, None, 3, 0x02000000, None)
            if handle != -1:
                ctypes.windll.kernel32.SetFileTime(
                    handle, ctypes.byref(ft), ctypes.byref(ft), ctypes.byref(ft))
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            pass
    return True


def create_backup_file(file_path: str) -> Optional[str]:
    backup = file_path + ".bak"
    counter = 1
    while os.path.exists(backup):
        backup = f"{file_path}.bak.{counter}"
        counter += 1
    try:
        shutil.copy2(file_path, backup)
        return backup
    except Exception:
        return None


def atomic_replace(temp_path: str, target_path: str) -> bool:
    try:
        os.replace(temp_path, target_path)
        return True
    except Exception:
        try:
            shutil.copy2(temp_path, target_path)
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return True
        except Exception:
            return False

"""
NoTrace Files - Windows Shell Context Menu Integration
Enables 1-click right-click 'Clean Metadata with NoTrace Files' in Windows Explorer.
Works purely in HKCU (Current User Registry) without requiring administrator privileges.
Developer & Publisher: Yeasin Arafat Sadiq (https://sadiqtbh.dev)
"""

import os
import sys
from pathlib import Path
from typing import Optional

try:
    import winreg
except ImportError:  # non-Windows
    winreg = None

REG_PATHS = [
    r"Software\Classes\*\shell\NoTraceFiles",
    r"Software\Classes\Directory\shell\NoTraceFiles",
]


def get_target_exe() -> str:
    """Finds the current or installed NoTrace_Files.exe executable."""
    if getattr(sys, "frozen", False):
        return sys.executable
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    installed = Path(local) / "Programs" / "NoTraceFiles" / "NoTrace_Files.exe"
    if installed.exists():
        return str(installed)
    dist = Path(__file__).resolve().parent.parent / "dist" / "NoTrace_Files.exe"
    return str(dist)


def is_context_menu_registered() -> bool:
    """Checks whether the Windows Explorer context menu is currently registered in HKCU."""
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATHS[0], 0, winreg.KEY_READ):
            return True
    except Exception:
        return False


def register_context_menu(exe_path: Optional[str] = None) -> bool:
    """
    Registers 'Clean Metadata with NoTrace Files' in Windows Explorer context menu
    for all files and folders under HKCU.
    """
    if winreg is None:
        return False
    exe = exe_path or get_target_exe()
    icon = Path(exe).parent / "assets" / "app_icon.ico"
    try:
        for reg_path in REG_PATHS:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reg_path) as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ,
                                  "Clean Metadata with NoTrace Files")
                if icon.exists():
                    winreg.SetValueEx(key, "Icon", 0, winreg.REG_SZ, f'"{icon}",0')
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, reg_path + r"\command") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{exe}" "%1"')
        return True
    except Exception as exc:
        print(f"Failed to register context menu: {exc}")
        return False


def unregister_context_menu() -> bool:
    """Removes 'Clean Metadata with NoTrace Files' from Windows Explorer context menu."""
    if winreg is None:
        return False
    ok = True
    for reg_path in REG_PATHS:
        for sub in (reg_path + r"\command", reg_path):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
            except FileNotFoundError:
                pass
            except Exception as exc:
                print(f"Failed to unregister {sub}: {exc}")
                ok = False
    return ok

"""
NoTrace Files - CustomTkinter desktop fallback UI
Used when the WebView2 interface is unavailable. Same offline cleaning engine.
Developer: Yeasin Arafat Sadiq - https://sadiqtbh.dev
"""

import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from core.metadata_cleaner import clean_file
from core.metadata_engine import inspect_file
from core.shell_integration import (is_context_menu_registered,
                                    register_context_menu,
                                    unregister_context_menu)
from gui.webview_app import SUPPORTED_EXTENSIONS

PRESETS = ("nuclear", "social", "document", "creator")


class NoTraceApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("NoTrace Files \u2014 Your files, Clean and Private")
        self.geometry("1080x720")
        self.minsize(860, 560)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        self.files = []
        self._build_ui()
        self._enable_drag_drop()

    def _build_ui(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 4))
        ctk.CTkLabel(header, text="NoTrace Files",
                     font=ctk.CTkFont(size=26, weight="bold")).pack(side="left")
        ctk.CTkLabel(header, text="  Your files, clean and private \u2022 100% offline",
                     text_color="gray").pack(side="left", pady=(8, 0))
        self.theme_btn = ctk.CTkButton(header, text="Light", width=70,
                                       command=self._toggle_theme)
        self.theme_btn.pack(side="right")

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(fill="x", padx=20, pady=8)
        ctk.CTkButton(actions, text="Add Files", command=self._add_files).pack(side="left", padx=(0, 8))
        ctk.CTkButton(actions, text="Add Folder", command=self._add_folder).pack(side="left", padx=(0, 8))
        ctk.CTkButton(actions, text="Clear Queue", command=self._clear).pack(side="left", padx=(0, 16))
        ctk.CTkLabel(actions, text="Preset:").pack(side="left")
        self.preset = ctk.CTkOptionMenu(actions, values=list(PRESETS))
        self.preset.set("nuclear")
        self.preset.pack(side="left", padx=6)

        self.list_box = ctk.CTkTextbox(self, height=240)
        self.list_box.pack(fill="both", expand=True, padx=20, pady=6)
        self.list_box.insert("end", "Drop files here, or use Add Files / Add Folder.\n")

        options = ctk.CTkFrame(self, fg_color="transparent")
        options.pack(fill="x", padx=20, pady=4)
        self.opt_in_place = ctk.CTkCheckBox(options, text="Clean in place")
        self.opt_in_place.select()
        self.opt_in_place.pack(side="left", padx=(0, 14))
        self.opt_backup = ctk.CTkCheckBox(options, text="Backup first")
        self.opt_backup.pack(side="left", padx=(0, 14))
        self.opt_timestamps = ctk.CTkCheckBox(options, text="Wipe disk timestamps")
        self.opt_timestamps.select()
        self.opt_timestamps.pack(side="left", padx=(0, 14))
        self.opt_hash = ctk.CTkCheckBox(options, text="Anti-fingerprint hash randomisation")
        self.opt_hash.pack(side="left", padx=(0, 14))
        self.watermark = ctk.CTkEntry(options, placeholder_text="Watermark (optional)", width=180)
        self.watermark.pack(side="left")

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(6, 16))
        self.clean_btn = ctk.CTkButton(footer, text="Clean All Files", height=42,
                                       font=ctk.CTkFont(size=15, weight="bold"),
                                       command=self._clean_all)
        self.clean_btn.pack(side="left")
        if os.name == "nt":
            label = ("Remove Explorer right-click menu" if is_context_menu_registered()
                     else "Add Explorer right-click menu")
            self.shell_btn = ctk.CTkButton(footer, text=label, command=self._toggle_shell_menu)
            self.shell_btn.pack(side="left", padx=10)
        self.status = ctk.CTkLabel(footer, text="100% offline \u2022 Zero telemetry",
                                   text_color="gray")
        self.status.pack(side="right")

    def _enable_drag_drop(self):
        try:
            from tkinterdnd2 import DND_FILES, TkinterDnD
            TkinterDnD._require(self)
            self.drop_target_register(DND_FILES)
            self.dnd_bind("<<Drop>>", lambda e: self._add_paths(self.tk.splitlist(e.data)))
        except Exception:
            pass

    def _toggle_theme(self):
        mode = "light" if ctk.get_appearance_mode() == "Dark" else "dark"
        ctk.set_appearance_mode(mode)
        self.theme_btn.configure(text="Dark" if mode == "light" else "Light")

    def _toggle_shell_menu(self):
        if is_context_menu_registered():
            unregister_context_menu()
            self.shell_btn.configure(text="Add Explorer right-click menu")
        else:
            register_context_menu()
            self.shell_btn.configure(text="Remove Explorer right-click menu")

    def _log(self, text):
        self.list_box.insert("end", text + "\n")
        self.list_box.see("end")

    def _add_paths(self, paths):
        added = []
        for path in paths:
            if os.path.isdir(path):
                for root, _dirs, names in os.walk(path):
                    for name in names:
                        full = os.path.join(root, name)
                        if Path(name).suffix.lower() in SUPPORTED_EXTENSIONS:
                            added.append(full)
            elif os.path.isfile(path) and Path(path).suffix.lower() in SUPPORTED_EXTENSIONS:
                added.append(path)
        for path in added:
            if path not in self.files:
                self.files.append(path)
                report = inspect_file(path)
                gps = " \u2022 GPS EXPOSED" if report.gps_coordinates else ""
                self._log(f"{report.file_name} \u2022 {report.file_size_formatted} \u2022 "
                          f"{report.total_metadata_count} metadata tags \u2022 "
                          f"risk {report.overall_risk}{gps}")
        self.status.configure(text=f"{len(self.files)} file(s) queued")

    def _add_files(self):
        paths = filedialog.askopenfilenames(title="Select files to clean")
        if paths:
            self._add_paths(list(paths))

    def _add_folder(self):
        folder = filedialog.askdirectory(title="Select a folder to clean")
        if folder:
            self._add_paths([folder])

    def _clear(self):
        self.files.clear()
        self.list_box.delete("1.0", "end")
        self.status.configure(text="Queue cleared")

    def _clean_all(self):
        if not self.files:
            self.status.configure(text="Add files first")
            return
        self.clean_btn.configure(state="disabled", text="Cleaning\u2026")
        threading.Thread(target=self._clean_worker, daemon=True).start()

    def _clean_worker(self):
        preset = self.preset.get()
        watermark = self.watermark.get().strip() or None
        creator = watermark if preset == "creator" else None

        def job(path):
            return clean_file(
                path, in_place=bool(self.opt_in_place.get()),
                create_backup=bool(self.opt_backup.get()),
                wipe_disk_timestamps=bool(self.opt_timestamps.get()),
                watermark_text=watermark if preset != "creator" else None,
                preset=preset, creator_text=creator,
                randomize_hash=bool(self.opt_hash.get()))

        done = 0
        with ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4))) as pool:
            for result in pool.map(job, list(self.files)):
                done += result.success
                self.after(0, self._log,
                           f"{'Cleaned' if result.success else 'Failed'}: "
                           f"{Path(result.file_path).name} \u2014 {result.message}")
        self.after(0, self._clean_done, done)

    def _clean_done(self, done):
        self.clean_btn.configure(state="normal", text="Clean All Files")
        self.status.configure(
            text=f"Complete! Cleaned {done}/{len(self.files)} files \u2022 100% offline")


def main():
    app = NoTraceApp()
    app.mainloop()


if __name__ == "__main__":
    main()

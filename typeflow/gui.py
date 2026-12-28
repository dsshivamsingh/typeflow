"""TypeFlow's desktop interface. Tk operations stay on the main thread."""
from __future__ import annotations

from pathlib import Path
import queue
import sqlite3
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .config import (
    CLIPBOARD, KEYBOARD, MODES, THEMES, Preferences, RunConfig,
    load_preferences, normalize_text, save_preferences, validate_text,
)
from .engine import Result, TypingJob, Update
from .history import History
from .windows import Hotkeys, WindowsBackend

PALETTES = {
    "Dark": dict(bg="#111923", panel="#192431", field="#223140", fg="#EDF4FA",
                 muted="#A7B8C9", accent="#65C9B1", ink="#102820", border="#394B5B",
                 warn="#F2BF79", selected="#30566B"),
    "Light": dict(bg="#EEF3F6", panel="#FFFFFF", field="#F0F5F8", fg="#172B39",
                  muted="#526777", accent="#167967", ink="#FFFFFF", border="#CCD8E0",
                  warn="#905313", selected="#D3EAE4"),
}


class TypeFlowApp:
    def __init__(self, root: tk.Tk, backend=None, enable_hotkeys=True):
        self.root = root
        self.backend = backend if backend is not None else WindowsBackend()
        self.events = queue.Queue()
        self.job: TypingJob | None = None
        self.worker: threading.Thread | None = None
        self.active_config: RunConfig | None = None
        self.active_history = False
        self.closing = False
        self.history = None
        self.history_error = ""
        try:
            self.history = History()
        except (OSError, sqlite3.Error) as exc:
            self.history_error = f"History unavailable: {exc}"

        prefs = load_preferences()
        self.speed = tk.StringVar(value=str(prefs.run.wpm))
        self.delay = tk.StringVar(value=str(prefs.run.start_delay))
        self.line_delay = tk.StringVar(value=str(prefs.run.line_delay))
        self.mode = tk.StringVar(value=prefs.run.mode)
        self.theme = tk.StringVar(value=prefs.theme)
        self.minimise = tk.BooleanVar(value=prefs.minimise)
        self.keep_history = tk.BooleanVar(value=prefs.record_history)
        self.stats = tk.StringVar()
        self.estimate = tk.StringVar()
        self.status = tk.StringVar(value="Ready")
        self.detail = tk.StringVar(value="Enter text, choose a mode, and select Start.")
        self.hotkey_status = tk.StringVar(value="Registering keyboard shortcuts…")
        self.progress = tk.DoubleVar(value=0)
        self.percent = tk.StringVar(value="0%")
        self.source = tk.StringVar(value="Untitled text")
        self.mode_note = tk.StringVar()
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        root.title(f"TypeFlow {__version__}")
        root.geometry("1060x760")
        root.minsize(850, 690)
        root.protocol("WM_DELETE_WINDOW", self._close)
        self._build()
        self._apply_theme()
        self._refresh_history()
        for var in (self.speed, self.delay, self.line_delay, self.mode):
            var.trace_add("write", self._refresh_stats)
        self.hotkeys = Hotkeys(
            lambda action: self.events.put(("action", action)),
            lambda status: self.events.put(("hotkey", status)),
        )
        if enable_hotkeys:
            self.hotkeys.start()
        else:
            self.hotkey_status.set("Global shortcuts disabled.")
        self._refresh_stats()
        self.root.after(50, self._poll)

    def _build(self):
        root = self.root
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        header = ttk.Frame(root, padding=(22, 17, 22, 14))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="TypeFlow", style="Title.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(header, text="Desktop text-entry automation", style="Muted.TLabel").grid(row=1, column=0, sticky="w", pady=(3, 0))
        theme = ttk.Combobox(header, textvariable=self.theme, values=THEMES, state="readonly", width=9)
        theme.grid(row=0, column=1, rowspan=2, sticky="e")
        theme.bind("<<ComboboxSelected>>", lambda _: (self._apply_theme(), self._persist_preferences()))

        self.tabs = ttk.Notebook(root)
        self.tabs.grid(row=1, column=0, sticky="nsew", padx=22)
        editor_tab = ttk.Frame(self.tabs, padding=14, style="Panel.TFrame")
        history_tab = ttk.Frame(self.tabs, padding=14, style="Panel.TFrame")
        self.tabs.add(editor_tab, text="  Composer  ")
        self.tabs.add(history_tab, text="  History  ")
        editor_tab.columnconfigure(0, weight=1)
        editor_tab.rowconfigure(0, weight=1)

        editor = ttk.Frame(editor_tab, padding=(0, 0, 14, 0), style="Panel.TFrame")
        editor.grid(row=0, column=0, sticky="nsew")
        editor.rowconfigure(2, weight=1)
        editor.columnconfigure(0, weight=1)
        ttk.Label(editor, text="Text to send", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(editor, textvariable=self.source, style="PanelMuted.TLabel").grid(row=1, column=0, sticky="w", pady=(3, 10))
        text_frame = ttk.Frame(editor, style="Panel.TFrame")
        text_frame.grid(row=2, column=0, sticky="nsew")
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)
        self.editor = tk.Text(text_frame, wrap="word", undo=True, font=("Consolas", 12),
                              bd=0, highlightthickness=1, padx=12, pady=12)
        self.editor.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(text_frame, orient="vertical", command=self.editor.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.editor.configure(yscrollcommand=scroll.set)
        self.editor.bind("<<Modified>>", self._editor_changed)
        actions = ttk.Frame(editor, style="Panel.TFrame")
        actions.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.open_button = ttk.Button(actions, text="Import .txt", command=self._import)
        self.open_button.pack(side="left", padx=(0, 6))
        self.save_button = ttk.Button(actions, text="Save as…", command=self._save_text)
        self.save_button.pack(side="left", padx=6)
        self.clear_button = ttk.Button(actions, text="Clear", command=self._clear_text)
        self.clear_button.pack(side="left", padx=6)
        ttk.Label(editor, textvariable=self.stats, style="PanelMuted.TLabel").grid(row=4, column=0, sticky="w", pady=(10, 0))

        options = ttk.Frame(editor_tab, style="Panel.TFrame", padding=(12, 0, 0, 0))
        options.grid(row=0, column=1, sticky="ns")
        options.columnconfigure(0, weight=1)
        ttk.Label(options, text="Run settings", style="Section.TLabel").grid(row=0, column=0, sticky="w", pady=(0, 10))
        ttk.Label(options, text="Input mode", style="Panel.TLabel").grid(row=1, column=0, sticky="w")
        self.mode_select = ttk.Combobox(options, textvariable=self.mode, values=MODES, state="readonly", width=27)
        self.mode_select.grid(row=2, column=0, sticky="ew", pady=(4, 6))
        ttk.Label(options, textvariable=self.mode_note, style="PanelMuted.TLabel", wraplength=260, justify="left").grid(row=3, column=0, sticky="w", pady=(0, 10))

        self.speed_widget = self._spin(options, 4, "Typing speed (WPM)", self.speed, 10, 300, 5)
        self.start_widget = self._spin(options, 6, "Start delay (seconds)", self.delay, 1, 30, 1)
        self.line_widget = self._spin(options, 8, "Extra delay after line break (seconds)", self.line_delay, 0, 5, 0.1)
        self.minimise_widget = ttk.Checkbutton(options, text="Minimise when starting", variable=self.minimise, style="Panel.TCheckbutton")
        self.minimise_widget.grid(row=10, column=0, sticky="w", pady=(5, 5))
        self.history_widget = ttk.Checkbutton(options, text="Keep metadata-only history", variable=self.keep_history, style="Panel.TCheckbutton")
        self.history_widget.grid(row=11, column=0, sticky="w", pady=(0, 10))
        ttk.Separator(options).grid(row=12, column=0, sticky="ew", pady=7)
        ttk.Label(options, text="Estimated duration", style="PanelMuted.TLabel").grid(row=13, column=0, sticky="w")
        ttk.Label(options, textvariable=self.estimate, style="Metric.TLabel", wraplength=260).grid(row=14, column=0, sticky="w", pady=(4, 12))
        ttk.Label(options, text="Safety: move the mouse to a screen corner to stop. Changing the focused window pauses keyboard input.", style="PanelMuted.TLabel", wraplength=260, justify="left").grid(row=15, column=0, sticky="w")

        history_tab.columnconfigure(0, weight=1)
        history_tab.rowconfigure(1, weight=1)
        hbar = ttk.Frame(history_tab, style="Panel.TFrame")
        hbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(hbar, text="Local run history", style="Section.TLabel").pack(side="left")
        ttk.Button(hbar, text="Export CSV", command=self._export_history).pack(side="right")
        ttk.Button(hbar, text="Clear history", command=self._clear_history).pack(side="right", padx=8)
        tree_frame = ttk.Frame(history_tab, style="Panel.TFrame")
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)
        columns = ("date", "status", "mode", "wpm", "progress", "duration")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        for name, label, width in zip(columns, ("Local time", "Status", "Input mode", "WPM", "Sent / total", "Seconds"), (180, 100, 170, 60, 100, 80)):
            self.tree.heading(name, text=label)
            self.tree.column(name, width=width, minwidth=45, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        tree_scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=tree_scroll.set)
        ttk.Label(history_tab, text="Only date, mode, status, character counts, speed and duration are saved. No text, paths or window titles.", style="PanelMuted.TLabel", wraplength=780).grid(row=2, column=0, sticky="w", pady=(10, 0))

        footer = ttk.Frame(root, padding=(22, 14, 22, 12))
        footer.grid(row=2, column=0, sticky="ew")
        footer.columnconfigure(0, weight=1)
        control = ttk.Frame(footer)
        control.grid(row=0, column=0, sticky="ew")
        self.start_button = ttk.Button(control, text="Start  ▶", command=self._start, style="Accent.TButton")
        self.start_button.pack(side="left", padx=(0, 8))
        self.pause_button = ttk.Button(control, text="Pause", command=self._toggle_pause, state="disabled")
        self.pause_button.pack(side="left", padx=(0, 8))
        self.stop_button = ttk.Button(control, text="Stop", command=self._stop, state="disabled")
        self.stop_button.pack(side="left")
        ttk.Label(control, textvariable=self.status, style="State.TLabel").pack(side="right")
        progress_row = ttk.Frame(footer)
        progress_row.grid(row=1, column=0, sticky="ew", pady=(9, 4))
        progress_row.columnconfigure(0, weight=1)
        ttk.Progressbar(progress_row, variable=self.progress, maximum=100).grid(row=0, column=0, sticky="ew")
        ttk.Label(progress_row, textvariable=self.percent, width=6, anchor="e").grid(row=0, column=1)
        ttk.Label(footer, textvariable=self.detail, style="Muted.TLabel", wraplength=780).grid(row=2, column=0, sticky="w")
        ttk.Label(footer, textvariable=self.hotkey_status, style="Muted.TLabel", wraplength=780).grid(row=3, column=0, sticky="w", pady=(5, 0))

    @staticmethod
    def _spin(parent, row, label, variable, low, high, increment):
        ttk.Label(parent, text=label, style="Panel.TLabel", wraplength=260).grid(row=row, column=0, sticky="w")
        spin = ttk.Spinbox(parent, from_=low, to=high, increment=increment, textvariable=variable, width=14)
        spin.grid(row=row + 1, column=0, sticky="ew", pady=(4, 10))
        return spin

    def _apply_theme(self):
        p = PALETTES[self.theme.get()]
        s = self.style
        self.root.configure(bg=p["bg"])
        s.configure(".", background=p["bg"], foreground=p["fg"], font=("Segoe UI", 10))
        s.configure("TFrame", background=p["bg"])
        s.configure("Panel.TFrame", background=p["panel"])
        s.configure("TLabel", background=p["bg"], foreground=p["fg"])
        s.configure("Muted.TLabel", foreground=p["muted"], font=("Segoe UI", 9))
        s.configure("Panel.TLabel", background=p["panel"])
        s.configure("PanelMuted.TLabel", background=p["panel"], foreground=p["muted"], font=("Segoe UI", 9))
        s.configure("Title.TLabel", font=("Segoe UI", 25, "bold"), foreground=p["fg"])
        s.configure("Section.TLabel", background=p["panel"], font=("Segoe UI", 13, "bold"))
        s.configure("Metric.TLabel", background=p["panel"], foreground=p["accent"], font=("Segoe UI", 16, "bold"))
        if self.theme.get() == "Light":
            s.configure("Metric.TLabel", foreground=p["accent"])
        s.configure("State.TLabel", font=("Segoe UI", 11, "bold"))
        s.configure("TButton", padding=(13, 7), background=p["field"], bordercolor=p["border"], foreground=p["fg"])
        s.map("TButton", background=[("active", p["selected"])], foreground=[("disabled", p["muted"])])
        s.configure("Accent.TButton", background=p["accent"], foreground=p["ink"], font=("Segoe UI", 10, "bold"))
        s.map("Accent.TButton", background=[("disabled", p["field"]), ("active", p["accent"])], foreground=[("disabled", p["muted"])])
        for name in ("TCombobox", "TSpinbox"):
            s.configure(name, fieldbackground=p["field"], background=p["field"], foreground=p["fg"],
                        arrowcolor=p["fg"], bordercolor=p["border"], padding=5)
            s.map(name, fieldbackground=[("readonly", p["field"]), ("disabled", p["panel"])],
                  foreground=[("readonly", p["fg"]), ("disabled", p["muted"])])
        self.root.option_add("*TCombobox*Listbox.background", p["field"])
        self.root.option_add("*TCombobox*Listbox.foreground", p["fg"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", p["selected"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", p["fg"])
        s.configure("Panel.TCheckbutton", background=p["panel"], foreground=p["fg"])
        s.map("Panel.TCheckbutton", background=[("active", p["panel"])], foreground=[("disabled", p["muted"])])
        s.configure("TNotebook", background=p["bg"], borderwidth=0)
        s.configure("TNotebook.Tab", padding=(13, 8), background=p["field"], foreground=p["muted"])
        s.map("TNotebook.Tab", background=[("selected", p["panel"])], foreground=[("selected", p["fg"])])
        s.configure("TProgressbar", background=p["accent"], troughcolor=p["field"], bordercolor=p["border"], thickness=9)
        s.configure("TScrollbar", background=p["field"], troughcolor=p["panel"], arrowcolor=p["fg"])
        s.configure("Treeview", background=p["field"], fieldbackground=p["field"], foreground=p["fg"], rowheight=29, bordercolor=p["border"])
        s.map("Treeview", background=[("selected", p["selected"])], foreground=[("selected", p["fg"])])
        s.configure("Treeview.Heading", background=p["panel"], foreground=p["fg"], padding=5)
        self.editor.configure(bg=p["field"], fg=p["fg"], insertbackground=p["fg"], selectbackground=p["selected"],
                              selectforeground=p["fg"], highlightbackground=p["border"], highlightcolor=p["accent"])

    def _get_text(self) -> str:
        return normalize_text(self.editor.get("1.0", "end-1c"))

    def _config(self) -> RunConfig:
        try:
            return RunConfig(int(self.speed.get()), int(self.delay.get()), float(self.line_delay.get()), self.mode.get())
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Check the run settings: {exc}") from exc

    def _refresh_stats(self, *_):
        text = self._get_text()
        lines = text.count("\n") + 1 if text else 0
        self.stats.set(f"{len(text):,} characters   •   {len(text.split()):,} words   •   {lines:,} lines")
        clipboard = self.mode.get() == CLIPBOARD
        self.mode_note.set(
            "Supports Hindi, emoji and other Unicode. Pastes all text at once; replaces clipboard content."
            if clipboard else "Types ASCII characters gradually. Enter and Tab are sent as real keystrokes."
        )
        if self.job is None:
            self.speed_widget.configure(state="disabled" if clipboard else "normal")
            self.line_widget.configure(state="disabled" if clipboard else "normal")
        try:
            config = self._config()
            if clipboard:
                self.estimate.set(f"{config.start_delay}s + paste time")
            else:
                seconds = round(config.estimate(text))
                self.estimate.set(f"{seconds // 60}m {seconds % 60:02d}s")
        except ValueError:
            self.estimate.set("Check settings")

    def _editor_changed(self, _event):
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            self._refresh_stats()

    def _replace_text(self, text, source):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.edit_reset()
        self.source.set(source)
        self._refresh_stats()

    def _import(self):
        path = filedialog.askopenfilename(parent=self.root, title="Import text", filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8-sig")
            self._replace_text(content, Path(path).name)
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Could not open file", str(exc), parent=self.root)

    def _save_text(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".txt", filetypes=[("Text files", "*.txt")])
        if path:
            try:
                Path(path).write_text(self._get_text(), encoding="utf-8", newline="\n")
                self.source.set(Path(path).name)
            except OSError as exc:
                messagebox.showerror("Could not save file", str(exc), parent=self.root)

    def _clear_text(self):
        if self._get_text() and not messagebox.askyesno("Clear text", "Clear the editor?", parent=self.root):
            return
        self._replace_text("", "Untitled text")

    def _persist_preferences(self):
        try:
            config = self._config()
            save_preferences(Preferences(config, self.theme.get(), self.minimise.get(), self.keep_history.get()))
        except (OSError, ValueError) as exc:
            self.detail.set(f"Settings not saved: {exc}")

    def _set_running(self, running):
        self.editor.configure(state="disabled" if running else "normal")
        for widget in (self.open_button, self.save_button, self.clear_button, self.start_button,
                       self.start_widget, self.minimise_widget, self.history_widget):
            widget.configure(state="disabled" if running else "normal")
        self.mode_select.configure(state="disabled" if running else "readonly")
        for widget in (self.speed_widget, self.line_widget):
            widget.configure(state="disabled" if running or self.mode.get() == CLIPBOARD else "normal")
        self.pause_button.configure(state="normal" if running else "disabled", text="Pause")
        self.stop_button.configure(state="normal" if running else "disabled")

    def _start(self):
        if self.job is not None or self.closing or self.root.grab_current() is not None:
            return
        try:
            config = self._config()
            text = self._get_text()
            validate_text(text, config)
        except ValueError as exc:
            self.status.set("Check input")
            self.detail.set(str(exc))
            return
        self._persist_preferences()
        self.active_config = config
        self.active_history = self.keep_history.get()
        self.job = TypingJob(text, config, self.backend, lambda event: self.events.put(("update", event)))
        job = self.job
        self.progress.set(0)
        self.percent.set("0%")
        self.status.set("Countdown")
        self.detail.set("Switch to the destination field before the countdown ends.")
        self._set_running(True)
        if self.minimise.get():
            self.root.iconify()
        def work():
            result = job.run()
            self.events.put(("result", result))
        self.worker = threading.Thread(target=work, name="typeflow-typing", daemon=True)
        self.worker.start()

    def _toggle_pause(self):
        if self.job:
            if self.job.is_paused:
                self.job.resume()
                self.detail.set("Return to your original destination before resuming.")
                self.pause_button.configure(text="Pause")
            else:
                self.job.pause()
                self.pause_button.configure(text="Resume")

    def _stop(self):
        if self.job:
            self.job.stop()
            self.detail.set("Stopping…")

    def _handle_update(self, update: Update):
        percent = update.sent / update.total * 100 if update.total else 0
        self.progress.set(percent)
        self.percent.set(f"{percent:.0f}%")
        self.status.set(update.state)
        self.detail.set(update.message)
        self.pause_button.configure(text="Resume" if update.state == "Paused" else "Pause")
        self.root.title(f"TypeFlow — {update.state} {percent:.0f}%")

    def _handle_result(self, result: Result):
        if self.history is not None and self.active_history and self.active_config:
            try:
                self.history.add(self.active_config, result)
                self._refresh_history()
            except sqlite3.Error as exc:
                self.detail.set(f"{result.message} History could not be saved: {exc}")
        self.job = None
        self.active_config = None
        self.worker = None
        self._set_running(False)
        if self.closing:
            self._finish_close()

    def _poll(self):
        try:
            # Bound work per GUI tick.
            for _ in range(200):
                kind, value = self.events.get_nowait()
                if kind == "action":
                    {"start": self._start, "pause": self._toggle_pause, "stop": self._stop}[value]()
                elif kind == "hotkey":
                    self.hotkey_status.set(value)
                elif kind == "update":
                    self._handle_update(value)
                elif kind == "result":
                    self._handle_result(value)
                    if self.closing:
                        return
        except queue.Empty:
            pass
        self.root.after(50, self._poll)

    def _refresh_history(self):
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)
        if self.history is None:
            return
        try:
            for date, status, mode, wpm, sent, total, duration in self.history.list():
                self.tree.insert("", "end", values=(date[:19].replace("T", " "), status,
                                 "Keyboard" if mode == KEYBOARD else "Clipboard", wpm or "—",
                                 f"{sent:,} / {total:,}", f"{duration:.2f}"))
        except sqlite3.Error as exc:
            self.detail.set(f"History unavailable: {exc}")

    def _clear_history(self):
        if self.history is None:
            messagebox.showinfo("History", self.history_error, parent=self.root)
            return
        if messagebox.askyesno("Clear history", "Delete all stored run history?", parent=self.root):
            try:
                self.history.clear()
                self._refresh_history()
            except sqlite3.Error as exc:
                messagebox.showerror("History", str(exc), parent=self.root)

    def _export_history(self):
        if self.history is None:
            messagebox.showinfo("History", self.history_error, parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if path:
            try:
                self.history.export_csv(Path(path))
            except (OSError, sqlite3.Error) as exc:
                messagebox.showerror("Export error", str(exc), parent=self.root)

    def _close(self):
        if self.closing:
            return
        self.closing = True
        self.hotkeys.close()
        if self.job:
            self.job.stop()
        else:
            self._finish_close()

    def _finish_close(self):
        self._persist_preferences()
        if self.history is not None:
            self.history.close()
        self.root.destroy()


def launch():
    root = tk.Tk()
    try:
        TypeFlowApp(root)
    except Exception as exc:
        root.withdraw()
        messagebox.showerror("TypeFlow could not start", str(exc), parent=root)
        root.destroy()
        return
    root.mainloop()

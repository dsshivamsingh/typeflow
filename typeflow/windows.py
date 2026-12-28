"""Windows input adapter and registered system-wide keyboard shortcuts."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import threading
from typing import Callable

from .engine import Target


class WindowsBackend:
    def __init__(self):
        if os.name != "nt":
            raise RuntimeError("TypeFlow desktop input is supported on Windows only.")
        # Import lazily so the core unit tests do not need a desktop.
        import pyautogui
        import pyperclip
        self.api = pyautogui
        self.clipboard = pyperclip
        self.api.FAILSAFE = True
        self.api.PAUSE = 0
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.GetForegroundWindow.argtypes = []
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        self.user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
        self.user32.GetAsyncKeyState.restype = ctypes.c_short

    def safety_check(self):
        self.api.failSafeCheck()

    def foreground(self) -> Target | None:
        hwnd = self.user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value or pid.value == os.getpid():
            return None
        return Target(int(hwnd), pid.value)

    def modifiers_active(self) -> bool:
        # Avoid accidentally combining user-held modifiers with generated input.
        return any(self.user32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x10, 0x11, 0x12, 0x5B, 0x5C))

    def _assert_target(self, target: Target):
        self.safety_check()
        if self.foreground() != target:
            raise RuntimeError("Window focus changed during input; stopped for safety.")
        if self.modifiers_active():
            raise RuntimeError("A modifier key was held during input; stopped for safety.")

    def type_character(self, char: str, target: Target):
        self._assert_target(target)
        if char == "\n":
            self.api.press("enter")
        elif char == "\t":
            self.api.press("tab")
        else:
            self.api.write(char, interval=0)

    def paste_text(self, text: str, target: Target):
        self._assert_target(target)
        # Intentionally leaves the submitted text on the clipboard.
        self.clipboard.copy(text)
        self._assert_target(target)
        self.api.hotkey("ctrl", "v")


class Hotkeys:
    """Register only three shortcuts; never monitor ordinary keystrokes."""

    SHORTCUTS = {7: ("start", 0x76), 8: ("pause", 0x77), 9: ("stop", 0x78)}

    def __init__(self, on_action: Callable[[str], None], on_status: Callable[[str], None]):
        self.on_action = on_action
        self.on_status = on_status
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    def start(self):
        self.thread = threading.Thread(target=self._listen, name="typeflow-hotkeys", daemon=True)
        self.thread.start()

    def close(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=1)

    def _listen(self):
        if os.name != "nt":
            self.on_status("Shortcuts require Windows.")
            return
        registered = []
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user32.RegisterHotKey.restype = wintypes.BOOL
        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UnregisterHotKey.restype = wintypes.BOOL
        user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                                        wintypes.UINT, wintypes.UINT, wintypes.UINT]
        user32.PeekMessageW.restype = wintypes.BOOL
        try:
            message = wintypes.MSG()
            # Initialise the thread's native message queue.
            user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)
            for ident, (_, key) in self.SHORTCUTS.items():
                # MOD_CONTROL | MOD_ALT | MOD_NOREPEAT
                if user32.RegisterHotKey(None, ident, 0x4003, key):
                    registered.append(ident)
            if len(registered) == len(self.SHORTCUTS):
                self.on_status("Ctrl+Alt+F7 Start  •  F8 Pause/Resume  •  F9 Stop (all with Ctrl+Alt)")
            else:
                unavailable = ", ".join(f"Ctrl+Alt+F{i}" for i in self.SHORTCUTS if i not in registered)
                self.on_status(f"Shortcut unavailable: {unavailable}. Use buttons / mouse-corner stop.")
            while not self.stop_event.is_set():
                while user32.PeekMessageW(ctypes.byref(message), None, 0x0312, 0x0312, 1):
                    ident = int(message.wParam)
                    if ident in registered:
                        self.on_action(self.SHORTCUTS[ident][0])
                self.stop_event.wait(0.03)
        except Exception as exc:
            self.on_status(f"Hotkeys unavailable: {exc}")
        finally:
            for ident in registered:
                user32.UnregisterHotKey(None, ident)

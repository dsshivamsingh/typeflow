"""Thread-friendly, UI-independent typing controller."""
from __future__ import annotations

from dataclasses import dataclass
import threading
import time
from typing import Callable, Protocol

from .config import CLIPBOARD, RunConfig, normalize_text, validate_text


class Cancelled(Exception):
    """The user requested a stop."""


@dataclass(frozen=True)
class Target:
    handle: int
    process_id: int


class Backend(Protocol):
    def safety_check(self) -> None: ...
    def foreground(self) -> Target | None: ...
    def modifiers_active(self) -> bool: ...
    def type_character(self, char: str, target: Target) -> None: ...
    def paste_text(self, text: str, target: Target) -> None: ...


@dataclass(frozen=True)
class Update:
    state: str
    message: str
    sent: int
    total: int


@dataclass(frozen=True)
class Result:
    status: str
    sent: int
    total: int
    elapsed: float
    message: str


class TypingJob:
    """One run. Only the worker sends input; controls are thread-safe."""

    def __init__(
        self,
        text: str,
        config: RunConfig,
        backend: Backend,
        on_update: Callable[[Update], None] = lambda _: None,
    ):
        self.text = normalize_text(text)
        validate_text(self.text, config)
        self.config = config
        self.backend = backend
        self.on_update = on_update
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()
        self.sent = 0
        self._state = ""
        self._message = ""

    def pause(self):
        self.pause_event.set()

    def resume(self):
        self.pause_event.clear()

    def stop(self):
        self.stop_event.set()

    @property
    def is_paused(self) -> bool:
        return self.pause_event.is_set()

    def _emit(self, state: str, message: str):
        self._state, self._message = state, message
        self.on_update(Update(state, message, self.sent, len(self.text)))

    def _checkpoint(self, target: Target | None = None):
        focus_lost = False
        while True:
            if self.stop_event.is_set():
                raise Cancelled("Stopped by user.")
            self.backend.safety_check()
            # Never silently switch to a different destination.
            if target is not None and self.backend.foreground() != target:
                if not focus_lost:
                    focus_lost = True
                    self.pause_event.set()
                    self._emit("Paused", "Focus changed. Return to the original window and press Ctrl+Alt+F8.")
                # An explicit resume can be requested from the GUI while focus
                # is elsewhere. Still wait for the original target to return.
                self.stop_event.wait(0.05)
                continue
            if self.pause_event.is_set():
                if self._state != "Paused":
                    self._emit("Paused", "Paused. Press Ctrl+Alt+F8 to resume.")
                self.stop_event.wait(0.05)
                continue
            if target is not None and self.backend.modifiers_active():
                self.stop_event.wait(0.05)
                continue
            if self._state == "Paused":
                self._emit("Countdown" if target is None else "Typing", "Resumed.")
            return

    def _delay(self, seconds: float, target: Target | None = None):
        # Small, interruptible waits. Paused time is not counted as typing time.
        remaining = seconds
        while remaining > 0:
            self._checkpoint(target)
            portion = min(remaining, 0.04)
            started = time.monotonic()
            self.stop_event.wait(portion)
            remaining -= time.monotonic() - started
        self._checkpoint(target)

    def run(self) -> Result:
        started = time.monotonic()
        status = "Completed"
        message = "Input submitted. Verify the result in the destination application."
        try:
            for seconds in range(self.config.start_delay, 0, -1):
                self._emit("Countdown", f"Click the destination field. Starting in {seconds}s…")
                self._delay(1)
            target = self.backend.foreground()
            if target is None:
                raise RuntimeError("Select a different application before the countdown ends.")
            self._checkpoint(target)
            self._emit("Typing", "Destination window locked.")
            if self.config.mode == CLIPBOARD:
                self._checkpoint(target)
                self.backend.paste_text(self.text, target)
                self.sent = len(self.text)
                self._emit("Typing", "Paste shortcut sent.")
            else:
                for i, char in enumerate(self.text):
                    self._checkpoint(target)
                    self.backend.type_character(char, target)
                    self.sent += 1
                    self._emit("Typing", f"Sent {self.sent:,} of {len(self.text):,} characters.")
                    if i < len(self.text) - 1:
                        delay = self.config.interval + (self.config.line_delay if char == "\n" else 0)
                        self._delay(delay, target)
        except Cancelled as exc:
            status, message = "Stopped", str(exc)
        except Exception as exc:
            status, message = "Stopped" if type(exc).__name__ == "FailSafeException" else "Error", str(exc) or type(exc).__name__
        self._emit(status, message)
        return Result(status, self.sent, len(self.text), time.monotonic() - started, message)

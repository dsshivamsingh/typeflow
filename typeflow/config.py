"""Application settings, validation and local preferences."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path

KEYBOARD = "Keyboard (paced ASCII)"
CLIPBOARD = "Clipboard (Unicode paste)"
MODES = (KEYBOARD, CLIPBOARD)
THEMES = ("Dark", "Light")


def data_directory() -> Path:
    base = Path(os.getenv("LOCALAPPDATA") or Path.home() / ".local" / "share")
    return base / "TypeFlow"


@dataclass(frozen=True)
class RunConfig:
    wpm: int = 40
    start_delay: int = 4
    line_delay: float = 0.5
    mode: str = KEYBOARD

    def __post_init__(self):
        if type(self.wpm) is not int or not 10 <= self.wpm <= 300:
            raise ValueError("Typing speed must be a whole number from 10 to 300 WPM.")
        if type(self.start_delay) is not int or not 1 <= self.start_delay <= 30:
            raise ValueError("Start delay must be a whole number from 1 to 30 seconds.")
        if not 0 <= self.line_delay <= 5:
            raise ValueError("Line delay must be between 0 and 5 seconds.")
        if self.mode not in MODES:
            raise ValueError("Choose a valid input mode.")

    @property
    def interval(self) -> float:
        return 60 / (5 * self.wpm)

    def estimate(self, text: str) -> float:
        if self.mode == CLIPBOARD:
            return float(self.start_delay)
        return self.start_delay + max(0, len(text) - 1) * self.interval + text[:-1].count("\n") * self.line_delay


@dataclass(frozen=True)
class Preferences:
    run: RunConfig = RunConfig()
    theme: str = "Dark"
    minimise: bool = True
    record_history: bool = True


def normalize_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def validate_text(text: str, config: RunConfig) -> None:
    if not text:
        raise ValueError("Enter some text or import a file first.")
    if "\x00" in text:
        raise ValueError("Text contains an unsupported NUL character.")
    if config.mode == KEYBOARD:
        for char in text:
            if not (char in "\n\t" or 32 <= ord(char) <= 126):
                raise ValueError(
                    f"Keyboard mode cannot reliably type {char!r} (U+{ord(char):04X}). "
                    "Select Clipboard (Unicode paste) instead."
                )


def load_preferences(path: Path | None = None) -> Preferences:
    path = path or data_directory() / "settings.json"
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return Preferences()
        run = RunConfig(
            wpm=raw.get("wpm", 40),
            start_delay=raw.get("start_delay", 4),
            line_delay=float(raw.get("line_delay", 0.5)),
            mode=raw.get("mode", KEYBOARD),
        )
        theme = raw.get("theme", "Dark")
        return Preferences(
            run=run,
            theme=theme if theme in THEMES else "Dark",
            minimise=raw.get("minimise", True) is not False,
            record_history=raw.get("record_history", True) is not False,
        )
    except (OSError, ValueError, TypeError, UnicodeError):
        return Preferences()


def save_preferences(prefs: Preferences, path: Path | None = None) -> None:
    path = path or data_directory() / "settings.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({
        "wpm": prefs.run.wpm,
        "start_delay": prefs.run.start_delay,
        "line_delay": prefs.run.line_delay,
        "mode": prefs.run.mode,
        "theme": prefs.theme,
        "minimise": prefs.minimise,
        "record_history": prefs.record_history,
    }, indent=2), encoding="utf-8")
    temporary.replace(path)

import tempfile
from pathlib import Path
import unittest

from typeflow.config import (
    CLIPBOARD, KEYBOARD, Preferences, RunConfig, load_preferences,
    normalize_text, save_preferences, validate_text,
)


class ConfigTests(unittest.TestCase):
    def test_interval(self):
        self.assertAlmostEqual(RunConfig(wpm=40).interval, 0.3)
        self.assertAlmostEqual(RunConfig(wpm=60).interval, 0.2)

    def test_estimate(self):
        config = RunConfig(wpm=60, start_delay=4, line_delay=0.5)
        self.assertAlmostEqual(config.estimate("a\nb"), 4.9)
        self.assertEqual(RunConfig(mode=CLIPBOARD).estimate("hello"), 4)

    def test_invalid_settings(self):
        for kwargs in ({"wpm": 0}, {"wpm": 40.5}, {"start_delay": 0},
                       {"start_delay": 31}, {"line_delay": -1}, {"line_delay": float("nan")},
                       {"mode": "unknown"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                RunConfig(**kwargs)

    def test_normalize_preserves_indentation(self):
        self.assertEqual(normalize_text("  A\r\n\tB\rC"), "  A\n\tB\nC")

    def test_keyboard_accepts_ascii_and_whitespace(self):
        validate_text("  Hello!\n\tHi", RunConfig(mode=KEYBOARD))

    def test_keyboard_rejects_unicode(self):
        with self.assertRaisesRegex(ValueError, "Unicode paste"):
            validate_text("नमस्ते", RunConfig())

    def test_clipboard_accepts_unicode(self):
        validate_text("नमस्ते 🌏", RunConfig(mode=CLIPBOARD))

    def test_rejects_empty_and_nul(self):
        for value in ("", "\x00"):
            with self.assertRaises(ValueError):
                validate_text(value, RunConfig(mode=CLIPBOARD))

    def test_preferences_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            prefs = Preferences(RunConfig(87, 6, 0.2, CLIPBOARD), "Light", False, False)
            save_preferences(prefs, path)
            self.assertEqual(load_preferences(path), prefs)

    def test_bad_preferences_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            for raw in ("not json", "[]", '{"wpm": 999}', '{"line_delay": null}'):
                path.write_text(raw, encoding="utf-8")
                self.assertEqual(load_preferences(path), Preferences())

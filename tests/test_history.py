import csv
from pathlib import Path
import tempfile
import unittest

from typeflow.config import CLIPBOARD, RunConfig
from typeflow.engine import Result
from typeflow.history import History


class HistoryTests(unittest.TestCase):
    def test_save_export_clear(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            history = History(base / "runs.sqlite3")
            try:
                history.add(RunConfig(wpm=50), Result("Completed", 12, 12, 3.2, "private content"))
                history.add(RunConfig(mode=CLIPBOARD), Result("Stopped", 0, 9, 1.1, "another message"))
                rows = history.list()
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0][1:6], ("Stopped", CLIPBOARD, None, 0, 9))
                self.assertEqual(rows[1][3:6], (50, 12, 12))
                path = base / "export.csv"
                history.export_csv(path)
                with path.open(encoding="utf-8-sig", newline="") as file:
                    data = list(csv.DictReader(file))
                self.assertEqual(data[1]["wpm"], "50")
                self.assertNotIn("private content", path.read_text(encoding="utf-8-sig"))
                history.clear()
                self.assertEqual(history.list(), [])
            finally:
                history.close()

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "history.sqlite3"
            history = History(path)
            history.add(RunConfig(), Result("Completed", 1, 1, 1.0, "done"))
            history.close()
            history = History(path)
            try:
                self.assertEqual(len(history.list()), 1)
            finally:
                history.close()

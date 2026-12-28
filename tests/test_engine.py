import threading
import time
import unittest

from typeflow.config import CLIPBOARD, RunConfig
from typeflow.engine import Target, TypingJob


class FakeBackend:
    def __init__(self):
        self.target = Target(101, 12345)
        self.current = self.target
        self.characters = []
        self.pasted = []
        self.on_type = lambda: None
        self.fail_safe = False
        self.modifiers = False

    def safety_check(self):
        if self.fail_safe:
            class FailSafeException(Exception):
                pass
            raise FailSafeException("Mouse in screen corner.")

    def foreground(self):
        return self.current

    def modifiers_active(self):
        return self.modifiers

    def type_character(self, char, target):
        assert target == self.current
        self.characters.append(char)
        self.on_type()

    def paste_text(self, text, target):
        assert target == self.current
        self.pasted.append(text)


class FastJob(TypingJob):
    def _delay(self, seconds, target=None):
        # Skip time but preserve interruption and destination checks.
        self._checkpoint(target)


class EngineTests(unittest.TestCase):
    def test_ascii_and_indentation(self):
        backend = FakeBackend()
        updates = []
        job = FastJob("  Hello\r\n\tworld", RunConfig(), backend, updates.append)
        result = job.run()
        self.assertEqual("".join(backend.characters), "  Hello\n\tworld")
        self.assertEqual(result.status, "Completed")
        self.assertEqual(result.sent, result.total)
        self.assertEqual(updates[-1].state, "Completed")

    def test_unicode_paste_once(self):
        backend = FakeBackend()
        text = "नमस्ते\n🌏"
        result = FastJob(text, RunConfig(mode=CLIPBOARD), backend).run()
        self.assertEqual(backend.pasted, [text])
        self.assertEqual(backend.characters, [])
        self.assertEqual(result.sent, len(text))

    def test_stop_interrupts_countdown(self):
        backend = FakeBackend()
        job = TypingJob("hello", RunConfig(start_delay=10), backend)
        results = []
        worker = threading.Thread(target=lambda: results.append(job.run()))
        worker.start()
        try:
            time.sleep(0.05)
            job.stop()
            worker.join(timeout=1)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results[0].status, "Stopped")
            self.assertEqual(results[0].sent, 0)
        finally:
            job.stop()
            worker.join(timeout=1)

    def test_stop_after_character(self):
        backend = FakeBackend()
        job = FastJob("hello", RunConfig(), backend)
        backend.on_type = job.stop
        result = job.run()
        self.assertEqual(result.status, "Stopped")
        self.assertEqual(backend.characters, ["h"])

    def test_no_destination(self):
        backend = FakeBackend()
        backend.current = None
        result = FastJob("text", RunConfig(), backend).run()
        self.assertEqual(result.status, "Error")
        self.assertEqual(result.sent, 0)

    def test_fail_safe(self):
        backend = FakeBackend()
        backend.fail_safe = True
        result = FastJob("text", RunConfig(), backend).run()
        self.assertEqual(result.status, "Stopped")
        self.assertEqual(result.sent, 0)

    def test_manual_pause_and_resume(self):
        backend = FakeBackend()
        paused = threading.Event()
        results = []
        job = FastJob("abc", RunConfig(), backend,
                      lambda update: paused.set() if update.state == "Paused" else None)
        backend.on_type = lambda: job.pause() if len(backend.characters) == 1 else None
        worker = threading.Thread(target=lambda: results.append(job.run()))
        worker.start()
        try:
            self.assertTrue(paused.wait(1))
            self.assertEqual(backend.characters, ["a"])
            job.resume()
            worker.join(timeout=1)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results[0].status, "Completed")
            self.assertEqual(backend.characters, list("abc"))
        finally:
            job.stop()
            worker.join(timeout=1)

    def test_focus_change_blocks_typing_until_explicit_resume(self):
        backend = FakeBackend()
        paused = threading.Event()
        results = []
        job = FastJob("abc", RunConfig(), backend,
                      lambda update: paused.set() if update.state == "Paused" else None)
        backend.on_type = lambda: setattr(backend, "current", Target(999, 999)) if len(backend.characters) == 1 else None
        worker = threading.Thread(target=lambda: results.append(job.run()))
        worker.start()
        try:
            self.assertTrue(paused.wait(1))
            self.assertEqual(backend.characters, ["a"])
            backend.current = backend.target
            time.sleep(0.08)
            self.assertEqual(backend.characters, ["a"])
            job.resume()
            worker.join(timeout=1)
            self.assertFalse(worker.is_alive())
            self.assertEqual(backend.characters, list("abc"))
        finally:
            job.stop()
            worker.join(timeout=1)

    def test_resume_requested_before_focus_returns(self):
        backend = FakeBackend()
        paused = threading.Event()
        results = []
        job = FastJob("ab", RunConfig(), backend,
                      lambda update: paused.set() if update.state == "Paused" else None)
        backend.on_type = lambda: setattr(backend, "current", None) if len(backend.characters) == 1 else None
        worker = threading.Thread(target=lambda: results.append(job.run()))
        worker.start()
        try:
            self.assertTrue(paused.wait(1))
            job.resume()
            time.sleep(0.1)
            self.assertEqual(backend.characters, ["a"])
            backend.current = backend.target
            worker.join(timeout=1)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results[0].status, "Completed")
        finally:
            job.stop()
            worker.join(timeout=1)

    def test_stop_while_paused(self):
        backend = FakeBackend()
        paused = threading.Event()
        results = []
        job = FastJob("abc", RunConfig(), backend,
                      lambda update: paused.set() if update.state == "Paused" else None)
        job.pause()
        worker = threading.Thread(target=lambda: results.append(job.run()))
        worker.start()
        try:
            self.assertTrue(paused.wait(1))
            job.stop()
            worker.join(timeout=1)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results[0].status, "Stopped")
        finally:
            job.stop()
            worker.join(timeout=1)

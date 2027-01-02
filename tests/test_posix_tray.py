"""Test helper lifecycle with a small synthetic subprocess; no GUI/network."""
import os
import queue
import sys
import unittest
from unittest.mock import patch

import posix_tray as p


@unittest.skipIf(os.name == "nt", "POSIX tray lifecycle only")
class TrayTests(unittest.TestCase):
    def start_fixture(self, script):
        events = queue.Queue()
        tray = p.Tray(events)
        with patch.object(p, "helper_args", return_value=[sys.executable, "-u", "-c", script]):
            self.assertTrue(tray.start())
        self.addCleanup(tray.stop)
        return tray, events

    def test_ready_and_show_then_stop(self):
        tray, events = self.start_fixture("import sys; print('READY',flush=True); print('SHOW',flush=True); sys.stdin.read()")
        self.assertTrue(tray.wait_ready())
        self.assertEqual(events.get(timeout=3), ("tray_available", None))
        self.assertEqual(events.get(timeout=3), ("tray_show", None))
        tray.stop()
        self.assertIsNotNone(tray.process.poll())
        self.assertFalse(tray.available)

    def test_unavailable_helper_never_hides_window(self):
        tray, events = self.start_fixture("print('unrecognized garbage')")
        self.assertFalse(tray.wait_ready())
        self.assertEqual(events.get(timeout=3), ("tray_unavailable", None))
        self.assertTrue(events.empty())

    def test_language_command_and_eof(self):
        tray, events = self.start_fixture("import sys; print('READY',flush=True); line=sys.stdin.readline(); print('SHOW' if line.strip()=='LANG en' else 'UNKNOWN',flush=True); sys.stdin.read()")
        self.assertTrue(tray.wait_ready())
        self.assertEqual(events.get(timeout=3), ("tray_available", None))
        tray.language = "en"
        self.assertEqual(events.get(timeout=3), ("tray_show", None))
        tray.stop()
        self.assertIsNotNone(tray.process.poll())


if __name__ == "__main__":
    unittest.main()

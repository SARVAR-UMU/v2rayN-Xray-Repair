"""Artificial state fixtures and native single-instance checks."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import state_store as s
import windows_ui as w


class StateTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            s.save({"interval": 120, "monitor_on_login": True, "history": [
                {"successful": 3, "attempts": 6, "mean_ms": 150.25}]}, path)
            self.assertEqual(s.load(path), {"interval": 120, "monitor_on_login": True, "posix_notifications": False,
                             "history": [{"successful": 3, "attempts": 6, "mean_ms": 150.2}], "language": "ru"})
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_limits_and_privacy(self):
        sample = {"successful": 6, "attempts": 6, "mean_ms": 30,
                  "opaque": "SYNTHETIC_PRIVATE_MARKER"}
        result = s.clean({"history": [sample] * 100, "interval": 99,
                          "monitor_on_login": "yes", "opaque": "SYNTHETIC_PRIVATE_MARKER"})
        self.assertEqual(len(result["history"]), 60)
        self.assertEqual(result["interval"], 60)
        self.assertFalse(result["monitor_on_login"])
        self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", json.dumps(result))

    def test_invalid_history(self):
        self.assertEqual(s.clean({"history": [
            {"successful": 10, "attempts": 6, "mean_ms": 30},
            {"successful": 1, "attempts": 6, "mean_ms": float("inf")},
            {"successful": 0, "attempts": 6, "mean_ms": 30},
            {"successful": True, "attempts": 6, "mean_ms": 30},
        ]})["history"], [])

    def test_corrupt_and_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.json"
            self.assertEqual(s.load(path), s.clean({}))
            path.write_bytes(b"synthetic invalid data")
            self.assertEqual(s.load(path), s.clean({}))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_instance_mutex(self):
        # A distinct synthetic mutex name never interferes with the running app.
        with patch.object(w, "MUTEX", r"Local\XrayDiagnosticsSyntheticTest"):
            first = w.Instance()
            second = w.Instance()
            try:
                self.assertTrue(first.acquired)
                self.assertFalse(second.acquired)
            finally:
                second.close()
                first.close()


if __name__ == "__main__":
    unittest.main()

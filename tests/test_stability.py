"""Synthetic-only tests: no network or access to installation files."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import stability as s


class StabilityTests(unittest.TestCase):
    def test_demo(self):
        result = s.analyze(s.DEMO)
        self.assertEqual(result["latency"]["success_percent"], 80)
        self.assertEqual(result["latency"]["median_ms"], 150)
        self.assertEqual(result["latency"]["p95_ms"], 220)
        for key in ("accepted", "observatory_timeout", "observatory_eof", "socks_eof"):
            self.assertEqual(result["events"][key], 1)

    def test_empty(self):
        result = s.analyze([])
        self.assertEqual(result["latency"]["checks"], 0)
        self.assertIsNone(result["latency"]["success_percent"])
        self.assertIsNone(result["latency"]["p95_ms"])

    def test_all_fail(self):
        result = s.analyze(["Latency: -1 ms"] * 3)["latency"]
        self.assertEqual(result["success_percent"], 0)
        self.assertEqual(result["longest_failure_streak"], 3)
        self.assertIsNone(result["mean_ms"])

    def test_streak_and_zero(self):
        result = s.analyze(["Latency: -1 ms", "ignored", "Latency: -1 ms",
                            "Latency: 0 ms", "Latency: -1 ms"])["latency"]
        self.assertEqual(result["longest_failure_streak"], 2)
        self.assertEqual(result["mean_ms"], 0)

    def test_error_classes(self):
        result = s.analyze([
            "[Warning] app/observatory/burst: timeout",
            "[Error] app/observatory/burst: EOF",
            "[Warning] app/observatory/burst: handshake failed",
            "[Warning] [123] proxy/socks: timed out",
            "[Error] proxy/socks: unexpected EOF",
            "from demo rejected proxy/socks: bad request",
            "[Error] other component: timeout",
            "[Error] other component: EOF",
            "[Error] other component: failure",
        ])["events"]
        for key in result:
            if key not in ("lines", "accepted", "unclassified"):
                self.assertEqual(result[key], 1, key)

    def test_accepted_is_not_success(self):
        result = s.analyze(["from demo accepted target"])
        self.assertEqual(result["events"]["accepted"], 1)
        self.assertIsNone(result["latency"]["success_percent"])

    def test_invalid_latency(self):
        result = s.analyze(["Latency: -2 ms", "Latency: not-a-number",
                            "unrelated Latency: 20 ms"])
        self.assertEqual(result["events"]["unclassified"], 3)
        self.assertEqual(result["latency"]["checks"], 0)

    def test_privacy(self):
        marker = "SYNTHETIC_PRIVATE_MARKER"
        result = s.analyze([
            f"[Warning] app/observatory/burst: EOF {marker}",
            f"from fake accepted {marker}",
            f"Latency: 40 ms {marker}",
            f"unknown {marker}",
        ])
        self.assertNotIn(marker, json.dumps(result))
        self.assertNotIn(marker, s.render_text(result))

    def test_line_limit(self):
        with self.assertRaises(s.InputLimitError):
            s.analyze(["a" * (s.MAX_LINE + 1)])

    def test_total_limit(self):
        with patch.object(s, "MAX_BYTES", 10):
            with self.assertRaises(s.InputLimitError):
                s.analyze(["a" * 6, "b" * 6])

    def test_record_limit(self):
        with patch.object(s, "MAX_LINES", 1):
            with self.assertRaises(s.InputLimitError):
                s.analyze(["first", "second"])

    def test_demo_cli(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(s.main(["--demo", "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["latency"]["checks"], 5)

    def test_file_read_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.txt"
            original = b"\xef\xbb\xbfLatency: 50 ms\n\xff\n"
            path.write_bytes(original)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(s.main(["--log", str(path), "--json"]), 0)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(json.loads(out.getvalue())["latency"]["mean_ms"], 50)
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_file_limit_and_private_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "SYNTHETIC_PRIVATE_MARKER.txt"
            path.write_bytes(b"a" * (s.MAX_LINE + 1))
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(s.main(["--log", str(path)]), 2)
                self.assertEqual(s.main(["--log", str(path) + ".missing"]), 2)
            self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", err.getvalue())


if __name__ == "__main__":
    unittest.main()

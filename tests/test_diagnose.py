"""Synthetic tests, no DNS, HTTP, process inspection or real logs."""

import contextlib
import errno
import http.client
import io
import json
import socket
import ssl
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, patch

import diagnose as d


class DiagnosisTests(unittest.TestCase):
    def test_error_classes(self):
        cases = [
            (TimeoutError("synthetic"), "TIMEOUT"),
            (urllib.error.URLError("timed out"), "TIMEOUT"),
            (urllib.error.URLError("Tunnel connection failed: 407 fake"), "PROXY_AUTH_REQUIRED"),
            (urllib.error.URLError("Tunnel connection failed: 502 fake"), "PROXY_TUNNEL_FAILED"),
            (socket.gaierror("synthetic"), "DNS_ERROR"),
            (ssl.SSLCertVerificationError("synthetic"), "TLS_CERTIFICATE"),
            (ssl.SSLEOFError("synthetic"), "TLS_EOF"),
            (ssl.SSLError("synthetic"), "TLS_ERROR"),
            (ConnectionRefusedError("synthetic"), "CONNECTION_REFUSED"),
            (ConnectionResetError("synthetic"), "CONNECTION_RESET"),
            (http.client.RemoteDisconnected("synthetic"), "EOF"),
            (urllib.error.URLError("unexpected EOF"), "EOF"),
            (OSError(errno.ENETUNREACH, "synthetic"), "NETWORK_UNREACHABLE"),
            (urllib.error.URLError("SYNTHETIC_PRIVATE_MARKER"), "UNCLASSIFIED_ERROR"),
        ]
        for error, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(d.classify_error(error), expected)

    @patch("diagnose.urllib.request.build_opener")
    def test_secret_reason_not_emitted(self, build):
        build.return_value.open.side_effect = urllib.error.URLError("SYNTHETIC_PRIVATE_MARKER")
        result = d.check_url("https://example.invalid/")
        self.assertEqual(result["error"], "UNCLASSIFIED_ERROR")
        self.assertNotIn("SYNTHETIC_PRIVATE_MARKER", json.dumps(result))

    @patch("diagnose.urllib.request.build_opener")
    def test_http_status(self, build):
        build.return_value.open.side_effect = urllib.error.HTTPError(
            "https://example.invalid/", 403, "synthetic", {}, io.BytesIO())
        result = d.check_url("https://example.invalid/")
        self.assertEqual(result["status"], 403)
        self.assertEqual(result["error"], "HTTP_STATUS")

    @patch("diagnose.urllib.request.build_opener")
    def test_success_and_direct_handler(self, build):
        build.return_value.open.return_value.__enter__.return_value.status = 204
        result = d.check_url("https://example.invalid/", False)
        self.assertEqual(result["status"], 204)
        self.assertIsNone(result["error"])
        self.assertEqual(build.call_args.args[0].proxies, {})

    def test_aggregate(self):
        result = d.summarize([
            {"status": 204, "error": None, "elapsed_ms": 100},
            {"status": None, "error": "TIMEOUT", "elapsed_ms": 5000},
            {"status": 200, "error": None, "elapsed_ms": 200},
        ])
        self.assertEqual(result["successful"], 2)
        self.assertEqual(result["success_percent"], 66.67)
        self.assertEqual(result["mean_success_ms"], 150)

    def test_no_success(self):
        self.assertIsNone(d.summarize([])["mean_success_ms"])
        self.assertIsNone(d.summarize([{"error": "TIMEOUT", "elapsed_ms": 100}])["mean_success_ms"])

    @patch("diagnose.check_url")
    def test_explicit_direct_only(self, check):
        check.return_value = {"status": 204, "error": None, "elapsed_ms": 10}
        d.network_checks(2, 5, False)
        self.assertEqual(check.call_count, 4)
        self.assertTrue(all(call.args[1] for call in check.call_args_list))
        check.reset_mock()
        d.network_checks(2, 5, True)
        self.assertEqual(check.call_count, 8)
        self.assertEqual(sum(not call.args[1] for call in check.call_args_list), 4)

    @patch("diagnose.check_installations", side_effect=AssertionError("unexpected"))
    @patch("diagnose.socket.getaddrinfo", side_effect=AssertionError("unexpected"))
    @patch("diagnose.subprocess.run", side_effect=AssertionError("unexpected"))
    @patch("diagnose.urllib.request.build_opener", side_effect=AssertionError("unexpected"))
    def test_demo_offline(self, *_):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(d.main(["--demo", "--json"]), 0)
        report = json.loads(out.getvalue())
        self.assertEqual(report["mode"], "synthetic demo")
        self.assertEqual(report["stability"]["latency"]["checks"], 5)
        self.assertEqual(report["https"][0]["successful"], 2)

    @patch("diagnose.check_installations", return_value=[])
    @patch("diagnose.check_processes", return_value={})
    @patch("diagnose.check_ports", return_value={})
    @patch("diagnose.network_checks", side_effect=AssertionError("unexpected"))
    @patch("diagnose.check_dns", side_effect=AssertionError("unexpected"))
    def test_local_only(self, *_):
        self.assertNotIn("https", d.build_report(local_only=True))

    @patch("diagnose.check_installations", return_value=[])
    @patch("diagnose.check_processes", return_value={})
    @patch("diagnose.check_ports", return_value={})
    @patch("diagnose.network_checks", side_effect=AssertionError("unexpected"))
    @patch("diagnose.check_dns", side_effect=AssertionError("unexpected"))
    def test_explicit_log_offline(self, *_):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.txt"
            path.write_text("Latency: 50 ms\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(d.main(["--log", str(path), "--json"]), 0)
            report = json.loads(out.getvalue())
            self.assertNotIn("https", report)
            self.assertEqual(report["stability"]["latency"]["mean_ms"], 50)

    def test_no_report_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.txt"
            path.write_text("keep me", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(d.main(["--demo", "--output", str(path)]), 2)
            self.assertEqual(path.read_text(encoding="utf-8"), "keep me")

    @patch("diagnose.os.name", "nt")
    @patch("diagnose.subprocess.run")
    def test_port_inspection(self, run):
        run.return_value = Mock(returncode=0, stdout="[10808,10809]")
        states = d.check_ports()
        self.assertEqual(states["10808"], "LISTENING")
        self.assertEqual(states["1080"], "not listening")
        run.return_value = Mock(returncode=1, stdout="SYNTHETIC_PRIVATE_MARKER")
        self.assertTrue(all(value == "unknown" for value in d.check_ports().values()))

    @patch("diagnose.os.name", "nt")
    @patch("diagnose.subprocess.run")
    def test_process_inspection(self, run):
        run.side_effect = [Mock(returncode=0, stdout='"v2rayN.exe","123"'),
                           Mock(returncode=0, stdout='"xray.exe","456"')]
        self.assertEqual(d.check_processes(), {"v2rayN.exe": "found", "xray.exe": "found"})


if __name__ == "__main__":
    unittest.main()

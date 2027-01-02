"""Synthetic platform tests; no live network or real startup settings."""
import os
import plistlib
import socket
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import diagnose
import desktop_platform
import platform_state
import posix_startup
import posix_state
import startup
import state_store


HEADER = "sl local_address rem_address st tx_queue"


def proc_row(address, port, state="0A"):
    packed = socket.inet_pton(socket.AF_INET6 if ":" in address else socket.AF_INET, address)
    addr = "".join(f"{struct.unpack('=I', packed[i:i+4])[0]:08X}" for i in range(0, len(packed), 4))
    return f"0: {addr}:{port:04X} 00000000:0000 {state} 0"


class PlatformTests(unittest.TestCase):
    def test_process_parser(self):
        self.assertEqual(posix_state.parse_process_names("  /opt/v2rayN/v2rayN\n/usr/local/bin/xray\nsshd\n"),
                         {"v2rayn", "xray", "sshd"})

    def test_linux_ipv4_listener(self):
        text = "\n".join([HEADER, proc_row("127.0.0.1", 10808), proc_row("0.0.0.0", 10809),
                          proc_row("192.0.2.1", 1080), proc_row("127.0.0.1", 1081, "01")])
        self.assertEqual(posix_state.parse_proc_tcp(text), {10808, 10809})

    def test_linux_ipv6_listener(self):
        text = "\n".join([HEADER, proc_row("::1", 10808), proc_row("::", 10809),
                          proc_row("2001:db8::1", 1080), proc_row("::ffff:127.0.0.1", 2080)])
        self.assertEqual(posix_state.parse_proc_tcp(text, ipv6=True), {10808, 10809, 2080})

    def test_linux_invalid_table(self):
        with self.assertRaises(ValueError):
            posix_state.parse_proc_tcp("empty")
        with self.assertRaises(ValueError):
            posix_state.parse_proc_tcp(HEADER + "\nmalformed")

    def test_macos_netstat(self):
        raw = """Active Internet connections (including servers)
Proto Recv-Q Send-Q Local Address Foreign Address (state)
tcp4 0 0 127.0.0.1.10808 *.* LISTEN
tcp6 0 0 ::1.10809 *.* LISTEN
tcp46 0 0 *.2080 *.* LISTEN
tcp4 0 0 192.0.2.1.1080 *.* LISTEN
tcp4 0 0 127.0.0.1.1081 127.0.0.1.55001 ESTABLISHED
"""
        self.assertEqual(posix_state.parse_macos_netstat(raw), {10808, 10809, 2080})
        with self.assertRaises(ValueError):
            posix_state.parse_macos_netstat("permission denied")

    def test_dispatch(self):
        for name, provider in [("win32", "windows_state"), ("linux", "posix_state"), ("darwin", "posix_state")]:
            with patch.object(platform_state.sys, "platform", name):
                self.assertEqual(platform_state.provider().__name__, provider)
        with patch.object(platform_state.sys, "platform", "unknown"):
            with self.assertRaises(OSError):
                platform_state.provider()

    def test_fixed_labels_only(self):
        with patch.object(platform_state.sys, "platform", "linux"), patch.object(platform_state, "process_names", return_value={"xray", "SYNTHETIC_PRIVATE_MARKER"}):
            self.assertEqual(diagnose.check_processes(), {"v2rayN": "not found", "xray": "found"})
        with patch.object(platform_state, "process_names", side_effect=OSError("secret")), patch.object(platform_state, "listener_ports", side_effect=OSError("secret")):
            self.assertTrue(all(v == "unknown" for v in diagnose.check_processes().values()))
            self.assertTrue(all(v == "unknown" for v in diagnose.check_ports().values()))

    def test_state_paths(self):
        for name, directory in [("win32", "local"), ("linux", "state"), ("darwin", "Library/Application Support")]:
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                with patch.object(state_store.sys, "platform", name), patch.object(Path, "home", return_value=root), patch.dict(os.environ, {"LOCALAPPDATA": str(root/"local"), "XDG_STATE_HOME": str(root/"state")}):
                    self.assertEqual(state_store.state_path(), root/directory/"v2rayN-Xray-Repair"/"diagnostics-state.json")
        with patch.object(state_store.sys, "platform", "linux"), patch.dict(os.environ, {"XDG_STATE_HOME": "relative"}):
            self.assertEqual(state_store.state_path().parent.parent, Path.home()/".local"/"state")

    @unittest.skipIf(desktop_platform.WINDOWS, "POSIX only")
    def test_posix_single_instance(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(state_store, "state_path", return_value=Path(tmp)/"state.json"):
            first = desktop_platform.Instance()
            second = desktop_platform.Instance()
            try:
                self.assertTrue(first.acquired)
                self.assertFalse(second.acquired)
            finally:
                second.close()
                first.close()
            third = desktop_platform.Instance()
            try:
                self.assertTrue(third.acquired)
            finally:
                third.close()

    def test_posix_autostart_only_own_entry(self):
        for platform in ("linux", "darwin"):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp)/"test-entry"
                with patch.object(posix_startup.sys, "platform", platform), patch.object(posix_startup, "entry_path", return_value=path), patch.object(posix_startup, "arguments", return_value=["/test/My App/python", "/test/app.py", "--startup"]):
                    self.assertEqual(startup.state(), "off")
                    self.assertEqual(startup.set_enabled(True), "on")
                    data = path.read_bytes()
                    if platform == "linux":
                        self.assertIn(b'Exec="/test/My App/python" "/test/app.py" "--startup"', data)
                    else:
                        self.assertTrue(plistlib.loads(data)["RunAtLoad"])
                    self.assertEqual(startup.set_enabled(True), "on")
                    self.assertEqual(startup.set_enabled(False), "off")
                    path.write_text("unrelated entry")
                    self.assertEqual(startup.state(), "conflict")
                    for enabled in (True, False):
                        with self.assertRaises(OSError):
                            startup.set_enabled(enabled)
                    self.assertEqual(path.read_text(), "unrelated entry")

    @unittest.skipIf(os.name == "nt", "POSIX symbolic link test")
    def test_autostart_symlink_not_touched(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test-entry"
            other = Path(tmp)/"unrelated"
            other.write_text("keep me")
            path.symlink_to(other)
            with patch.object(posix_startup.sys, "platform", "linux"), patch.object(posix_startup, "entry_path", return_value=path):
                self.assertEqual(posix_startup.state(), "unknown")
                for enabled in (True, False):
                    with self.assertRaises(OSError):
                        posix_startup.set_enabled(enabled)
            self.assertTrue(path.is_symlink())
            self.assertEqual(other.read_text(), "keep me")

    def test_desktop_argument(self):
        self.assertEqual(posix_startup.desktop_argument("/a b/100%"), '"/a b/100%%"')
        with self.assertRaises(OSError):
            posix_startup.desktop_argument("/a\nb")


if __name__ == "__main__":
    unittest.main()

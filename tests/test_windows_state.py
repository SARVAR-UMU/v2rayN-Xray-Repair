"""Artificial TCP table and autostart state tests."""

import socket
import struct
import unittest
from unittest.mock import patch

import startup
import windows_state as w


class NativeStateTests(unittest.TestCase):
    def test_listener_table(self):
        def row(port, addr, state):
            return struct.pack("<6I", state, int.from_bytes(socket.inet_aton(addr), "little"),
                               socket.htons(port), 0, 0, 1)
        data = struct.pack("<I", 3) + row(10808, "127.0.0.1", 2) + row(10809, "0.0.0.0", 2) + row(1080, "127.0.0.1", 5)
        self.assertEqual(w.parse_listener_table(data), {10808, 10809})

    def test_invalid_table(self):
        with self.assertRaises(ValueError):
            w.parse_listener_table(struct.pack("<I", 200))

    @patch("startup.sys.platform", "win32")
    @patch("startup.command", return_value="synthetic command")
    @patch("startup.read_value")
    def test_startup_state(self, read, command):
        for value, expected in ((None, "off"), ("synthetic command", "on"),
                                ("other synthetic command", "conflict")):
            read.return_value = value
            self.assertEqual(startup.state(), expected)
        read.side_effect = OSError("synthetic")
        self.assertEqual(startup.state(), "unknown")


if __name__ == "__main__":
    unittest.main()

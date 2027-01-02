"""Optional POSIX tray helper, isolated from the Tk event loop.

Private parent/child pipes transport only fixed UI events and language codes.
A lost or unavailable helper restores the main window. The helper is stopped
on close or parent EOF; it does not persist, contact the network, or monitor VPNs.
"""

import os
import queue
import select
import subprocess
import sys
import threading
from pathlib import Path

EVENTS = {"READY": "tray_available", "SHOW": "tray_show", "TOGGLE": "tray_toggle", "EXIT": "tray_exit"}


def helper_args(language):
    prefix = [sys.executable]
    if not getattr(sys, "frozen", False):
        prefix.append(str(Path(__file__).with_name("app.py").resolve()))
    return prefix + ["--tray-helper", "en" if language == "en" else "ru"]


class Tray:
    def __init__(self, events, icon_path=None):
        self.events = events
        self.process = None
        self.available = False
        self._language = "ru"
        self._closing = False
        self._ready = threading.Event()
        self._lock = threading.Lock()

    @property
    def language(self):
        return self._language

    @language.setter
    def language(self, value):
        self._language = "en" if value == "en" else "ru"
        self._send("LANG " + self._language)

    def start(self):
        try:
            self.process = subprocess.Popen(helper_args(self.language), stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            text=True, encoding="ascii", errors="replace", bufsize=1)
        except OSError:
            return False
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._timeout, daemon=True).start()
        return True

    def wait_ready(self, timeout=9):
        self._ready.wait(timeout)
        return self.available

    def _timeout(self):
        if not self._ready.wait(8):
            with self._lock:
                if self._ready.is_set() or self._closing:
                    return
                self._closing = True
                self.available = False
            self.stop()
            self.events.put(("tray_unavailable", None))

    def _send(self, text):
        with self._lock:
            if self.process is None or self._closing:
                return
            try:
                self.process.stdin.write(text + "\n")
                self.process.stdin.flush()
            except (OSError, ValueError):
                pass

    def _read(self):
        try:
            for line in self.process.stdout:
                event = EVENTS.get(line.strip())
                with self._lock:
                    if self._closing:
                        continue
                    if event == "tray_available":
                        self.available = True
                        self._ready.set()
                    if event:
                        self.events.put((event, None))
        finally:
            with self._lock:
                self.available = False
                self._ready.set()
                if not self._closing:
                    self.events.put(("tray_unavailable", None))
            self.process.stdout.close()
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.process.terminate()

    def notify(self, _title, _message, _warning=False):
        # Native desktop notifications are not yet supported on POSIX.
        pass

    def stop(self):
        with self._lock:
            self._closing = True
            self.available = False
            if self.process is not None:
                try:
                    self.process.stdin.close()
                except OSError:
                    pass
        if self.process is not None:
            try:
                self.process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self.process.terminate()
                try:
                    self.process.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
        self._ready.set()


def emit(event):
    if event not in EVENTS:
        raise ValueError("Invalid tray event")
    sys.stdout.write(event + "\n")
    sys.stdout.flush()


class ParentPipe:
    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.pending = b""
        self.closed = False

    def poll(self):
        if self.closed or not select.select([self.fd], [], [], 0)[0]:
            return None
        data = os.read(self.fd, 256)
        if not data:
            self.closed = True
            return None
        self.pending += data
        language = None
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            if line in (b"LANG ru", b"LANG en"):
                language = line[-2:].decode("ascii")
        if len(self.pending) > 32:
            self.pending = b""
        return language


def helper(language):
    try:
        pipe = ParentPipe()
        if sys.platform.startswith("linux"):
            from sni_tray import run as run_sni
            if run_sni(pipe, language, emit):
                # If an advertised item is lost, exit so the parent restores
                # its window instead of switching invisibly to another tray.
                return 0
            if pipe.closed:
                return 2
            from x11_tray import run
        elif sys.platform == "darwin":
            from macos_tray import run
        else:
            return 2
        return run(pipe, language, emit)
    except Exception:
        # Missing graphics API, closed pipe, or unsupported desktop is nonfatal.
        return 2

"""Explicit per-user autostart, independent of all VPN settings."""

import os
import subprocess
import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "V2rayNRepairDiagnostics"


def command():
    source = Path(__file__).resolve().parent
    launcher = source.parent / "XrayDiagnostics.exe"
    bundled = source.parent / "runtime" / "pythonw.exe"
    if launcher.is_file() and bundled.is_file() and Path(sys.executable).resolve().parent == bundled.resolve().parent:
        return subprocess.list2cmdline([str(launcher), "--startup"])
    exe = Path(sys.executable).with_name("pythonw.exe")
    if not exe.is_file():
        raise OSError("pythonw.exe unavailable")
    return subprocess.list2cmdline([str(exe), str(Path(__file__).with_name("app.py").resolve()),
                                    "--startup"])


def read_value():
    if os.name != "nt":
        raise OSError("Windows only")
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_QUERY_VALUE) as key:
        try:
            return winreg.QueryValueEx(key, VALUE_NAME)[0]
        except FileNotFoundError:
            return None


def state():
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        import posix_startup
        return posix_startup.state()
    try:
        value = read_value()
        return "off" if value is None else "on" if value == command() else "conflict"
    except OSError:
        return "unknown"


def set_enabled(enabled):
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        import posix_startup
        return posix_startup.set_enabled(enabled)
    if os.name != "nt":
        raise OSError("Windows only")
    import winreg
    desired = command()
    # Do not replace or delete an entry owned by a different installation.
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                        winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE) as key:
        try:
            existing = winreg.QueryValueEx(key, VALUE_NAME)[0]
        except FileNotFoundError:
            existing = None
        if existing is not None and existing != desired:
            raise OSError("Autostart entry belongs to another installation")
        if enabled:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, desired)
        elif existing is not None:
            winreg.DeleteValue(key, VALUE_NAME)
    return state()

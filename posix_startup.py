"""Opt-in per-user autostart; no services, elevation or VPN changes.

Only this installed application's exact entry can be removed or reused.
Changes apply on the next graphical login, not by starting a service now.
"""

import os
import plistlib
import sys
from pathlib import Path


NAME = "org.sarvar-umu.XrayDiagnostics"


def entry_path():
    home = Path.home()
    if sys.platform.startswith("linux"):
        xdg = Path(os.environ.get("XDG_CONFIG_HOME", ""))
        root = xdg if xdg.is_absolute() else home / ".config"
        return root / "autostart" / (NAME + ".desktop")
    if sys.platform == "darwin":
        return home / "Library" / "LaunchAgents" / (NAME + ".plist")
    raise OSError("Unsupported operating system")


def arguments():
    exe = Path(sys.executable).absolute()
    if getattr(sys, "frozen", False):
        if sys.platform.startswith("linux") and os.environ.get("APPIMAGE"):
            # AppImage mounts disappear when the application closes. Use the original file.
            image = Path(os.environ["APPIMAGE"])
            if not image.is_absolute() or not image.is_file() or not os.access(image, os.X_OK):
                raise OSError("AppImage path unavailable")
            exe = image
        if sys.platform == "darwin" and (str(exe).startswith("/Volumes/") or "AppTranslocation" in exe.parts):
            raise OSError("Move the app to a permanent location before enabling autostart")
        return [str(exe), "--startup"]
    return [str(exe), str(Path(__file__).with_name("app.py").resolve()), "--startup"]


def desktop_argument(value):
    # Reject characters requiring nested Desktop Entry escaping, rather than
    # risking interpreting a user path as an executable command or field code.
    if any(c in value for c in '\\"`$\n\r\t\x00'):
        raise OSError("Autostart path unsupported")
    return '"' + value.replace("%", "%%") + '"'


def desired_entry():
    args = arguments()
    if sys.platform.startswith("linux"):
        return ("[Desktop Entry]\nType=Application\nName=Xray Connection Diagnostics\n"
                "Exec=" + " ".join(map(desktop_argument, args)) + "\nTerminal=false\n").encode("utf-8")
    if sys.platform == "darwin":
        return plistlib.dumps({"Label": NAME, "ProgramArguments": args,
                              "RunAtLoad": True, "LimitLoadToSessionType": "Aqua"})
    raise OSError("Unsupported operating system")


def read_entry(path):
    if path.is_symlink():
        raise OSError("Autostart entry is a symbolic link")
    try:
        if not path.is_file() and path.exists():
            raise OSError("Autostart entry is not a regular file")
        with path.open("rb") as handle:
            return handle.read(65537)
    except FileNotFoundError:
        return None


def state():
    try:
        actual = read_entry(entry_path())
        return "off" if actual is None else "on" if actual == desired_entry() else "conflict"
    except OSError:
        return "unknown"


def set_enabled(enabled):
    path = entry_path()
    desired = desired_entry()
    actual = read_entry(path)
    if actual is not None and actual != desired:
        raise OSError("Autostart entry belongs to another installation")
    if enabled and actual is None:
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with path.open("xb") as handle:
            handle.write(desired)
    elif not enabled and actual is not None:
        path.unlink()
    return state()

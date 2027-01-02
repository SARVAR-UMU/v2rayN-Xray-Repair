"""Select read-only diagnostic providers; unsupported platforms stay unknown."""

import sys
from pathlib import Path
import os

import windows_state
import posix_state


def provider():
    if sys.platform == "win32":
        return windows_state
    if sys.platform.startswith("linux") or sys.platform == "darwin":
        return posix_state
    raise OSError("Unsupported operating system")


def process_labels():
    return ("v2rayN.exe", "xray.exe") if sys.platform == "win32" else ("v2rayN", "xray")


def process_names():
    return provider().process_names()


def listener_ports():
    return provider().listener_ports()


def installation_locations():
    """Fixed labels, not personal paths; do not read configuration files."""
    home = Path.home()
    if sys.platform == "win32":
        return (
            ("Program Files", Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "v2rayN"),
            ("Program Files (x86)", Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "v2rayN"),
            ("User home", home / "v2rayN"),
            ("Common root folder", Path("C:/v2rayN")),
            ("Common portable folder", Path("C:/v2rayN-windows-64")),
        )
    if sys.platform.startswith("linux"):
        return (("User home", home / "v2rayN"), ("Local application folder", home / ".local" / "share" / "v2rayN"),
                ("Optional software folder", Path("/opt/v2rayN")))
    if sys.platform == "darwin":
        return (("Applications", Path("/Applications/v2rayN.app")),
                ("User Applications", home / "Applications" / "v2rayN.app"), ("User home", home / "v2rayN"))
    return ()

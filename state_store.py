"""Local aggregate history and preferences. No logs, credentials or URLs."""

import i18n
import json
import math
import os
import tempfile
import sys
from pathlib import Path

INTERVALS = (30, 60, 120, 300)
MAX_HISTORY = 60


def state_path():
    home = Path.home()
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    elif sys.platform == "darwin":
        root = home / "Library" / "Application Support"
    elif sys.platform.startswith("linux"):
        xdg = Path(os.environ.get("XDG_STATE_HOME", ""))
        root = xdg if xdg.is_absolute() else home / ".local" / "state"
    else:
        raise OSError("Unsupported operating system")
    return root / "v2rayN-Xray-Repair" / "diagnostics-state.json"


def clean(data):
    data = data if isinstance(data, dict) else {}
    interval = data.get("interval")
    history = []
    raw = data.get("history", [])
    if isinstance(raw, list):
        for item in raw[-MAX_HISTORY:]:
            if not isinstance(item, dict):
                continue
            ok, total, mean = (item.get(k) for k in ("successful", "attempts", "mean_ms"))
            if type(ok) is not int or type(total) is not int or not 1 <= total <= 12 or not 0 <= ok <= total:
                continue
            if ok:
                if type(mean) not in (int, float) or not 0 <= mean <= 1e9 or not math.isfinite(mean):
                    continue
                mean = round(mean, 1)
            elif mean is not None:
                continue
            history.append({"successful": ok, "attempts": total, "mean_ms": mean})
    return {"interval": interval if type(interval) is int and interval in INTERVALS else 60,
            "monitor_on_login": data.get("monitor_on_login") is True,
            "posix_notifications": data.get("posix_notifications") is True,
            "history": history, "language": i18n.normalize(data.get("language"))}


def load(path=None):
    try:
        path = Path(path) if path is not None else state_path()
        with path.open("rb") as source:
            raw = source.read(65537)
        if len(raw) > 65536:
            return clean({})
        return clean(json.loads(raw))
    except (OSError, ValueError, UnicodeError, RecursionError):
        return clean({})


def save(data, path=None):
    path = Path(path) if path is not None else state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                         prefix="state-", suffix=".tmp", delete=False) as handle:
            temp = Path(handle.name)
            json.dump(clean(data), handle, indent=2, allow_nan=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
        temp = None
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

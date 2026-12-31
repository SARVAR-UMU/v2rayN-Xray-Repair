#!/usr/bin/env python3
"""Read-only diagnostics for v2rayN/Xray on Windows."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import socket
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

COMMON_PORTS = (10808, 10809, 1080, 1081, 2080)
TEST_URLS = (
    "https://www.google.com/generate_204",
    "https://www.cloudflare.com/",
)
CANDIDATE_DIRS = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "v2rayN",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "v2rayN",
    Path.home() / "v2rayN",
    Path("C:/v2rayN"),
)


def check_port(port: int, timeout: float = 1.0) -> str:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return "LISTENING"
    except OSError:
        return "not listening"


def check_processes() -> str:
    if os.name != "nt":
        return "Process check is available on Windows only."
    try:
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq v2rayN.exe", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        output = result.stdout.strip()
        return "v2rayN.exe found" if "v2rayn.exe" in output.lower() else "v2rayN.exe not found"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"Could not inspect processes ({type(exc).__name__})"


def check_installations() -> list[str]:
    found = []
    for path in CANDIDATE_DIRS:
        if path.exists():
            found.append(f"{path.parent.name}\\{path.name}" if path.parent == Path.home() else str(path))
    return found


def check_url(url: str, timeout: float = 5.0) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "v2rayN-Xray-Repair/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return f"HTTP {response.status}"
    except urllib.error.HTTPError as exc:
        return f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return f"FAILED ({type(reason).__name__})"


def build_report() -> str:
    lines = [
        "v2rayN / Xray read-only diagnostic report",
        f"Generated: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"Platform: {sys.platform}",
        f"Python: {sys.version.split()[0]}",
        "",
        "== Installation folders ==",
    ]
    installations = check_installations()
    lines.extend(installations if installations else ["No common installation folder detected."])
    lines += ["", "== Process ==" , check_processes(), "", "== Local ports =="]
    for port in COMMON_PORTS:
        lines.append(f"127.0.0.1:{port}: {check_port(port)}")
    lines += ["", "== Public HTTPS connectivity =="]
    for url in TEST_URLS:
        lines.append(f"{url}: {check_url(url)}")
    lines += [
        "",
        "Notes:",
        "- This report does not inspect or export configuration/profile contents.",
        "- Failed network tests can be caused by DNS, firewall, proxy, or network policy.",
        "- Review this report before sharing it.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run safe, read-only v2rayN/Xray diagnostics.")
    parser.add_argument("--output", type=Path, help="Optional path for saving the report.")
    args = parser.parse_args()
    report = build_report()
    print(report, end="")
    if args.output:
        args.output.write_text(report, encoding="utf-8")
        print(f"Report saved to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

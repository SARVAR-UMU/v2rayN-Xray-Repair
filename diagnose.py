#!/usr/bin/env python3
"""Read-only connection diagnostics for v2rayN/Xray."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import errno
import http.client
import json
import os
import re
import socket
import ssl
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "0.3.0"
COMMON_PORTS = (10808, 10809, 1080, 1081, 2080)
TEST_URLS = (
    "https://www.google.com/generate_204",
    "https://www.cloudflare.com/",
)
PROCESS_NAMES = ("v2rayN.exe", "xray.exe")
CANDIDATE_DIRS = (
    ("Program Files", Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "v2rayN"),
    ("Program Files (x86)", Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "v2rayN"),
    ("User home", Path.home() / "v2rayN"),
    ("Common root folder", Path("C:/v2rayN")),
    ("Common portable folder", Path("C:/v2rayN-windows-64")),
)


def classify_error(exc):
    """Return only fixed categories; never return exception messages."""
    reason = exc
    for _ in range(4):
        if not isinstance(reason, urllib.error.URLError):
            break
        reason = reason.reason
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "TLS_CERTIFICATE"
    if isinstance(reason, ssl.SSLEOFError):
        return "TLS_EOF"
    if isinstance(reason, ssl.SSLError):
        return "TLS_ERROR"
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return "TIMEOUT"
    if isinstance(reason, socket.gaierror):
        return "DNS_ERROR"
    if isinstance(reason, ConnectionRefusedError):
        return "CONNECTION_REFUSED"
    if isinstance(reason, (EOFError, http.client.RemoteDisconnected, http.client.IncompleteRead)):
        return "EOF"
    if isinstance(reason, ConnectionResetError):
        return "CONNECTION_RESET"
    if isinstance(reason, OSError):
        code = getattr(reason, "winerror", None) or reason.errno
        if code in (errno.ETIMEDOUT, 10060):
            return "TIMEOUT"
        if code in (errno.ECONNREFUSED, 10061):
            return "CONNECTION_REFUSED"
        if code in (errno.ECONNRESET, 10054):
            return "CONNECTION_RESET"
        if code in (errno.ENETUNREACH, errno.EHOSTUNREACH, 10051, 10065):
            return "NETWORK_UNREACHABLE"
    # urllib may wrap a failed CONNECT tunnel in a plain string.
    msg = str(reason).lower()
    match = re.search(r"tunnel connection failed:\s*(\d{3})\b", msg)
    if match:
        return "PROXY_AUTH_REQUIRED" if match.group(1) == "407" else "PROXY_TUNNEL_FAILED"
    if "timed out" in msg or "timeout" in msg or "deadline exceeded" in msg:
        return "TIMEOUT"
    if re.search(r"\beof\b", msg) or "remote end closed" in msg:
        return "EOF"
    if "certificate verify failed" in msg:
        return "TLS_CERTIFICATE"
    if "name or service not known" in msg or "getaddrinfo failed" in msg:
        return "DNS_ERROR"
    if "connection refused" in msg:
        return "CONNECTION_REFUSED"
    if "connection reset" in msg:
        return "CONNECTION_RESET"
    return "NETWORK_ERROR" if isinstance(reason, OSError) else "UNCLASSIFIED_ERROR"


def check_url(url, use_system_proxy=True, timeout=5.0):
    """Measure elapsed time to HTTP response headers, not ping."""
    start = time.monotonic()
    status = None
    error = None
    try:
        handler = (urllib.request.ProxyHandler() if use_system_proxy
                   else urllib.request.ProxyHandler({}))
        opener = urllib.request.build_opener(handler)
        request = urllib.request.Request(
            url, headers={"User-Agent": "v2rayN-Xray-Repair/" + VERSION})
        with opener.open(request, timeout=timeout) as response:
            status = response.status
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.close()
    except (OSError, ValueError, http.client.HTTPException, EOFError) as exc:
        error = classify_error(exc)
    if status is not None and not 200 <= status < 300:
        error = "PROXY_AUTH_REQUIRED" if status == 407 else "HTTP_STATUS"
    return {
        "status": status,
        "error": error,
        "elapsed_ms": round((time.monotonic() - start) * 1000, 1),
    }


def summarize(samples):
    good = [sample["elapsed_ms"] for sample in samples if sample["error"] is None]
    return {
        "attempts": len(samples),
        "successful": len(good),
        "failed": len(samples) - len(good),
        "success_percent": round(100 * len(good) / len(samples), 2) if samples else None,
        "mean_success_ms": round(statistics.mean(good), 1) if good else None,
        "samples": samples,
    }


def check_dns(host):
    try:
        socket.getaddrinfo(host, 443)
        return "resolved"
    except OSError as exc:
        return classify_error(exc)


def check_installations():
    # Report only predefined labels, not home directory names or user paths.
    return [label for label, path in CANDIDATE_DIRS if path.is_dir()]


def check_processes():
    result = dict.fromkeys(PROCESS_NAMES, "unknown")
    if os.name != "nt":
        return result
    for name in PROCESS_NAMES:
        try:
            proc = subprocess.run(
                ["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
                capture_output=True, text=True, errors="replace", timeout=5, check=False)
            if proc.returncode == 0:
                matches = any(row and row[0].lower() == name.lower()
                              for row in csv.reader(proc.stdout.splitlines()))
                result[name] = "found" if matches else "not found"
        except (OSError, subprocess.SubprocessError, csv.Error):
            pass
    return result


def check_ports():
    """Inspect TCP listeners without opening connections to local SOCKS ports."""
    states = {str(port): "unknown" for port in COMMON_PORTS}
    if os.name != "nt":
        return states
    command = (
        "$ErrorActionPreference='Stop'; "
        "$ports=Get-NetTCPConnection -State Listen | "
        "Where-Object { $_.LocalAddress -in @('127.0.0.1','0.0.0.0') } | "
        "Select-Object -ExpandProperty LocalPort; "
        "ConvertTo-Json -InputObject @($ports) -Compress"
    )
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True, text=True, errors="replace", timeout=15, check=False)
        if result.returncode == 0:
            ports = json.loads(result.stdout)
            if not isinstance(ports, list) or not all(type(p) is int for p in ports):
                return states
            states = {str(p): "LISTENING" if p in ports else "not listening"
                      for p in COMMON_PORTS}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return states


def network_checks(attempts, timeout, compare_direct):
    groups = []
    modes = (True, False) if compare_direct else (True,)
    for url in TEST_URLS:
        for use_system in modes:
            samples = [check_url(url, use_system, timeout) for _ in range(attempts)]
            groups.append({
                "endpoint": url,
                "mode": "system/environment settings" if use_system else "proxy handler disabled",
                **summarize(samples),
            })
    return groups


def demo_report():
    # Fixed synthetic data; no filesystem inspection, DNS, subprocess or networking.
    ok = {"status": 204, "error": None, "elapsed_ms": 120.0}
    bad = {"status": None, "error": "TIMEOUT", "elapsed_ms": 5000.0}
    return {
        "version": VERSION,
        "mode": "synthetic demo",
        "https": [{"endpoint": "https://example.invalid/check",
                   "mode": "synthetic", **summarize([ok, bad, ok])}],
    }


def build_report(attempts=1, timeout=5.0, compare_direct=False, local_only=False):
    report = {
        "version": VERSION,
        "mode": "local only" if local_only else "live checks",
        "generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "installations": check_installations(),
        "processes": check_processes(),
        "local_tcp_ports": check_ports(),
    }
    if not local_only:
        report["dns"] = {urllib.parse.urlsplit(url).hostname:
                         check_dns(urllib.parse.urlsplit(url).hostname) for url in TEST_URLS}
        report["proxy_settings_present"] = bool(urllib.request.getproxies())
        report["https"] = network_checks(attempts, timeout, compare_direct)
    return report


def render_report(report):
    rows = ["v2rayN / Xray read-only diagnostic report", "Version: " + VERSION,
            "Mode: " + report["mode"]]
    for key in ("generated", "platform", "python"):
        if key in report:
            rows.append(f"{key}: {report[key]}")
    for key in ("installations", "processes", "local_tcp_ports", "dns", "proxy_settings_present"):
        if key in report:
            rows.append(f"{key}: {json.dumps(report[key], ensure_ascii=True)}")
    for group in report.get("https", []):
        rows.append(f'\n{group["endpoint"]} [{group["mode"]}]')
        for index, sample in enumerate(group["samples"], 1):
            status = ("HTTP " + str(sample["status"]) if sample["status"] is not None
                      else "FAILED")
            if sample["error"]:
                status += " (" + sample["error"] + ")"
            rows.append(f'  {index}: {status}; {sample["elapsed_ms"]} ms')
        rows.append(f'  Successful: {group["successful"]}/{group["attempts"]}')
        rows.append(f'  Mean successful response: {group["mean_success_ms"]} ms')
    if "stability" in report:
        rows.append("\nRecorded log statistics:")
        rows.append(json.dumps(report["stability"], indent=2))
    rows += [
        "",
        "Response time measures HTTP headers, not ping.",
        "System settings may bypass the configured proxy for some destinations.",
        "Disabling the Python proxy handler does not bypass a VPN or TUN adapter.",
        "DNS resolution uses the operating system resolver.",
        "A failed test does not identify a faulty VPN node.",
        "Review reports before sharing. No settings are modified.",
    ]
    return "\n".join(rows) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="synthetic offline data")
    mode.add_argument("--local-only", action="store_true", help="no DNS or remote HTTPS checks")
    parser.add_argument("--compare-direct", action="store_true",
                        help="also test without Python proxy settings; may expose source IP")
    parser.add_argument("--attempts", type=int, choices=range(1, 4), default=1)
    parser.add_argument("--timeout", type=int, choices=range(1, 16), default=5)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--log", type=Path, help="explicit local Xray log; disables remote checks")
    parser.add_argument("--output", type=Path, help="create a new report file; never overwrite")
    args = parser.parse_args(argv)
    if args.compare_direct and (args.demo or args.local_only or args.log):
        parser.error("--compare-direct requires live checks")
    if args.demo and args.log:
        parser.error("--demo cannot be combined with a local log")
    try:
        report = demo_report() if args.demo else build_report(
            args.attempts, args.timeout, args.compare_direct, args.local_only or bool(args.log))
        if args.log or args.demo:
            import stability
            report["stability"] = stability.analyze(
                stability.DEMO if args.demo else stability.file_lines(args.log))
        output = json.dumps(report, indent=2) + "\n" if args.json else render_report(report)
        if args.output:
            with args.output.open("x", encoding="utf-8") as file:
                file.write(output)
        print(output, end="")
    except (OSError, ValueError, ImportError):
        print("Diagnostic input/output failed; use a readable log and a new report path.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

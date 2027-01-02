"""Read-only Linux/macOS process and TCP listener inspection.

Only names and port numbers are returned; raw command output is never reported.
"""

import ipaddress
import os
import struct
import subprocess
import sys
from pathlib import Path


MAX_SNAPSHOT = 16 * 1024 * 1024


def _command(*args):
    try:
        result = subprocess.run(args, check=True, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=5,
                                env={**os.environ, "LC_ALL": "C"})
    except (subprocess.SubprocessError, OSError):
        raise OSError("System snapshot unavailable") from None
    if len(result.stdout) > MAX_SNAPSHOT:
        raise OSError("System snapshot too large")
    return result.stdout.decode("utf-8", errors="replace")


def parse_process_names(text):
    return {Path(line.strip()).name.casefold() for line in text.splitlines() if line.strip()}


def process_names():
    if not (sys.platform.startswith("linux") or sys.platform == "darwin"):
        raise OSError("Unsupported operating system")
    # Absolute executable paths and no command arguments or environment export.
    return parse_process_names(_command("/bin/ps", "-A", "-o", "comm="))


def _local(address):
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip.is_unspecified


def parse_proc_tcp(text, ipv6=False):
    """Linux procfs local/wildcard TCP listeners, with host-endian address words."""
    lines = text.splitlines()
    if not lines or "local_address" not in lines[0] or "st" not in lines[0].split():
        raise ValueError("Invalid TCP snapshot")
    ports = set()
    for line in lines[1:]:
        if not line.strip():
            continue
        columns = line.split()
        if len(columns) < 4:
            raise ValueError("Invalid TCP row")
        if columns[3] != "0A":  # TCP_LISTEN
            continue
        address, port = columns[1].split(":")
        if len(address) != (32 if ipv6 else 8):
            raise ValueError("Invalid TCP address")
        packed = b"".join(struct.pack("=I", int(address[i:i+8], 16))
                          for i in range(0, len(address), 8))
        number = int(port, 16)
        if not 0 <= number <= 65535:
            raise ValueError("Invalid TCP port")
        if _local(packed):
            ports.add(number)
    return ports


def parse_macos_netstat(text):
    """Parse BSD netstat -an -p tcp, including IPv6 wildcard and loopback."""
    if not any("Local Address" in line and "Foreign Address" in line for line in text.splitlines()):
        raise ValueError("Invalid TCP snapshot")
    ports = set()
    for line in text.splitlines():
        parts = line.split()
        if not parts or parts[0] not in ("tcp4", "tcp6", "tcp46", "tcp") or "LISTEN" not in parts:
            continue
        if len(parts) < 6:
            raise ValueError("Invalid TCP row")
        address, port = parts[3].rsplit(".", 1)
        number = int(port)
        if not 0 <= number <= 65535:
            raise ValueError("Invalid TCP port")
        if address == "*" or _local(address.split("%", 1)[0]):
            ports.add(number)
    return ports


def _read_proc(path):
    with Path(path).open("rb") as handle:
        data = handle.read(MAX_SNAPSHOT + 1)
    if len(data) > MAX_SNAPSHOT:
        raise OSError("TCP snapshot too large")
    return data.decode("ascii")


def listener_ports():
    if sys.platform.startswith("linux"):
        ipv4 = parse_proc_tcp(_read_proc("/proc/net/tcp"))
        try:
            ipv6 = parse_proc_tcp(_read_proc("/proc/net/tcp6"), ipv6=True)
        except FileNotFoundError:
            ipv6 = set()  # IPv6 may not be enabled by the kernel.
        return ipv4 | ipv6
    if sys.platform == "darwin":
        return parse_macos_netstat(_command("/usr/sbin/netstat", "-an", "-p", "tcp"))
    raise OSError("Unsupported operating system")

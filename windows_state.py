"""Read-only Windows process and TCP listener inspection via native APIs."""

import ctypes
import os
import socket
import struct
from ctypes import wintypes


class ProcessEntry(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260),
    ]


def process_names():
    if os.name != "nt":
        raise OSError("Windows only")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    snapshot = kernel.CreateToolhelp32Snapshot
    snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    snapshot.restype = wintypes.HANDLE
    first = kernel.Process32FirstW
    next_process = kernel.Process32NextW
    for function in (first, next_process):
        function.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessEntry))
        function.restype = wintypes.BOOL
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL
    handle = snapshot(2, 0)
    if handle == ctypes.c_void_p(-1).value:
        raise OSError("Process snapshot unavailable")
    try:
        entry = ProcessEntry()
        entry.dwSize = ctypes.sizeof(entry)
        if not first(handle, ctypes.byref(entry)):
            raise OSError("Process snapshot unavailable")
        names = set()
        while True:
            names.add(entry.szExeFile.lower())
            if not next_process(handle, ctypes.byref(entry)):
                if ctypes.get_last_error() != 18:  # ERROR_NO_MORE_FILES
                    raise OSError("Process snapshot incomplete")
                break
        return names
    finally:
        close(handle)


def parse_listener_table(data):
    """Parse MIB_TCPTABLE_OWNER_PID and return only local IPv4 listener ports."""
    if len(data) < 4:
        raise ValueError("Invalid TCP table")
    count = struct.unpack_from("<I", data)[0]
    if count > (len(data) - 4) // 24:
        raise ValueError("Invalid TCP table")
    # Windows stores the address and port in network byte order.
    local_addresses = {int.from_bytes(socket.inet_aton(ip), "little")
                       for ip in ("127.0.0.1", "0.0.0.0")}
    ports = set()
    for i in range(count):
        state, addr, port, _, _, _ = struct.unpack_from("<6I", data, 4 + 24 * i)
        if state == 2 and addr in local_addresses:
            ports.add(socket.ntohs(port & 0xffff))
    return ports


def listener_ports():
    if os.name != "nt":
        raise OSError("Windows only")
    get_tcp = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    get_tcp.argtypes = (ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD),
                        wintypes.BOOL, wintypes.ULONG, ctypes.c_int, wintypes.ULONG)
    get_tcp.restype = wintypes.DWORD
    size = wintypes.DWORD(0)
    # AF_INET, TCP_TABLE_OWNER_PID_LISTENER, reserved=0.
    status = get_tcp(None, ctypes.byref(size), False, socket.AF_INET, 3, 0)
    if status != 122:
        raise OSError("TCP table unavailable")
    for _ in range(3):
        if not 4 <= size.value <= 16 * 1024 * 1024:
            raise OSError("TCP table size invalid")
        buf = ctypes.create_string_buffer(size.value)
        status = get_tcp(buf, ctypes.byref(size), False, socket.AF_INET, 3, 0)
        if status == 0:
            return parse_listener_table(buf.raw)
        if status != 122:
            break
    raise OSError("TCP table unavailable")

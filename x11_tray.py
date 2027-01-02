"""Minimal XEmbed tray icon for X11 desktop sessions, using system libX11.

A primary click restores the main window. If no tray manager embeds the icon,
no READY event is sent; losing the manager will restore the main app window.
No external Python dependency, simulated input, or access to other windows.
"""

import ctypes as C
import os
import time

Display = C.c_void_p
XID = C.c_ulong


class ClientMessage(C.Structure):
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int),
                ("display", Display), ("window", XID), ("message_type", XID),
                ("format", C.c_int), ("data", C.c_long * 5)]


class Event(C.Union):
    _fields_ = [("type", C.c_int), ("client", ClientMessage), ("pad", C.c_long * 24)]


def bind(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.restype = result
    fn.argtypes = args
    return fn


def run(pipe, _language, emit):
    if not os.environ.get("DISPLAY") or os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland":
        return 2
    x = C.CDLL("libX11.so.6")
    open_display = bind(x, "XOpenDisplay", Display, C.c_char_p)
    close_display = bind(x, "XCloseDisplay", C.c_int, Display)
    screen_of = bind(x, "XDefaultScreen", C.c_int, Display)
    root_of = bind(x, "XRootWindow", XID, Display, C.c_int)
    atom = bind(x, "XInternAtom", XID, Display, C.c_char_p, C.c_int)
    owner_of = bind(x, "XGetSelectionOwner", XID, Display, XID)
    create = bind(x, "XCreateSimpleWindow", XID, Display, XID, C.c_int, C.c_int, C.c_uint, C.c_uint, C.c_uint, XID, XID)
    select_input = bind(x, "XSelectInput", C.c_int, Display, XID, C.c_long)
    change = bind(x, "XChangeProperty", C.c_int, Display, XID, XID, XID, C.c_int, C.c_int, C.c_void_p, C.c_int)
    send = bind(x, "XSendEvent", C.c_int, Display, XID, C.c_int, C.c_long, C.POINTER(Event))
    flush = bind(x, "XFlush", C.c_int, Display)
    pending = bind(x, "XPending", C.c_int, Display)
    next_event = bind(x, "XNextEvent", C.c_int, Display, C.POINTER(Event))
    query = bind(x, "XQueryTree", C.c_int, Display, XID, C.POINTER(XID), C.POINTER(XID), C.POINTER(C.POINTER(XID)), C.POINTER(C.c_uint))
    free = bind(x, "XFree", C.c_int, C.c_void_p)
    store_name = bind(x, "XStoreName", C.c_int, Display, XID, C.c_char_p)
    gc_create = bind(x, "XCreateGC", C.c_void_p, Display, XID, C.c_ulong, C.c_void_p)
    gc_free = bind(x, "XFreeGC", C.c_int, Display, C.c_void_p)
    foreground = bind(x, "XSetForeground", C.c_int, Display, C.c_void_p, XID)
    fill = bind(x, "XFillRectangle", C.c_int, Display, XID, C.c_void_p, C.c_int, C.c_int, C.c_uint, C.c_uint)
    line = bind(x, "XDrawLine", C.c_int, Display, XID, C.c_void_p, C.c_int, C.c_int, C.c_int, C.c_int)
    geometry = bind(x, "XGetGeometry", C.c_int, Display, XID, C.POINTER(XID), C.POINTER(C.c_int), C.POINTER(C.c_int), C.POINTER(C.c_uint), C.POINTER(C.c_uint), C.POINTER(C.c_uint), C.POINTER(C.c_uint))
    destroy = bind(x, "XDestroyWindow", C.c_int, Display, XID)
    d = open_display(None)
    if not d:
        return 2
    window = gc = None
    try:
        screen, root = screen_of(d), None
        root = root_of(d, screen)
        selection = atom(d, f"_NET_SYSTEM_TRAY_S{screen}".encode("ascii"), 0)
        manager = owner_of(d, selection)
        if not manager:
            return 2
        window = create(d, root, 0, 0, 24, 24, 0, 0, 0x111827)
        if not window:
            return 2
        store_name(d, window, b"Xray Connection Diagnostics")
        select_input(d, window, (1 << 2) | (1 << 15) | (1 << 17))  # button, exposure, structure
        info_atom = atom(d, b"_XEMBED_INFO", 0)
        info = (C.c_ulong * 2)(0, 1)  # protocol version, XEMBED_MAPPED
        change(d, window, info_atom, info_atom, 32, 0, C.cast(info, C.c_void_p), 2)
        ev = Event()
        ev.client.type = 33
        ev.client.display = d
        ev.client.window = manager
        ev.client.message_type = atom(d, b"_NET_SYSTEM_TRAY_OPCODE", 0)
        ev.client.format = 32
        ev.client.data[:] = (0, 0, window, 0, 0)
        if not send(d, manager, 0, 0, C.byref(ev)):
            return 2
        flush(d)
        gc = gc_create(d, window, 0, None)
        if not gc:
            return 2

        def embedded():
            actual_root, parent = XID(), XID()
            children, count = C.POINTER(XID)(), C.c_uint()
            ok = query(d, window, C.byref(actual_root), C.byref(parent), C.byref(children), C.byref(count))
            if children:
                free(children)
            return bool(ok and parent.value not in (0, root))

        def draw():
            actual_root, x0, y0 = XID(), C.c_int(), C.c_int()
            w, h, border, depth = (C.c_uint() for _ in range(4))
            if not geometry(d, window, C.byref(actual_root), C.byref(x0), C.byref(y0), C.byref(w), C.byref(h), C.byref(border), C.byref(depth)):
                return
            width, height = min(w.value, 256), min(h.value, 256)
            foreground(d, gc, 0x111827)
            fill(d, window, gc, 0, 0, width, height)
            foreground(d, gc, 0x67E8F9)
            a, b = max(2, width // 4), max(2, height // 4)
            for offset in (0, 1):
                line(d, window, gc, a, b + offset, max(a, width - a), max(b, height - b) + offset)
                line(d, window, gc, a, max(b, height - b) + offset, max(a, width - a), b + offset)
            flush(d)

        ready = False
        deadline = time.monotonic() + 4
        while not pipe.closed:
            pipe.poll()
            if pipe.closed or owner_of(d, selection) != manager:
                break
            if embedded():
                if not ready:
                    draw()
                    ready = True
                    emit("READY")
            elif ready or time.monotonic() > deadline:
                break
            while pending(d):
                next_event(d, C.byref(ev))
                if ev.type in (12, 22):  # expose / configure
                    draw()
                elif ev.type == 4 and ready:
                    emit("SHOW")
                elif ev.type == 17:  # destroy
                    window = None
                    return 2
            time.sleep(0.1)
        return 0 if ready else 2
    finally:
        if gc:
            gc_free(d, gc)
        if window:
            destroy(d, window)
        close_display(d)

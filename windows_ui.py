"""Windows-only native tray and single-instance support; no external dependencies."""
import i18n
import ctypes as c
from ctypes import wintypes as w
import os
import queue
import threading
from pathlib import Path

MUTEX = r"Local\v2rayN-Xray-Repair.Diagnostics"
CLASS = "V2rayNRepairDiagnosticsTray"
WM_TRAY = 0x8001
WM_SHOW = 0x8002
WM_NOTICE = 0x8003
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_NULL = 0
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

if os.name == "nt":
    CALLBACK = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, c.c_size_t, c.c_ssize_t)
else:
    CALLBACK = c.CFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, c.c_size_t, c.c_ssize_t)


class WndClass(c.Structure):
    _fields_ = [("style", w.UINT), ("proc", CALLBACK), ("cbClsExtra", c.c_int),
                ("cbWndExtra", c.c_int), ("hInstance", w.HINSTANCE),
                ("hIcon", w.HICON), ("hCursor", w.HANDLE),
                ("hbrBackground", w.HBRUSH), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


class Guid(c.Structure):
    _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", c.c_ubyte * 8)]


class NotifyData(c.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT),
                ("uFlags", w.UINT), ("uCallbackMessage", w.UINT), ("hIcon", w.HICON),
                ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD),
                ("szInfo", w.WCHAR * 256), ("uTimeoutOrVersion", w.UINT),
                ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                ("guidItem", Guid), ("hBalloonIcon", w.HICON)]


def bind(dll, name, result, *args):
    func = getattr(dll, name)
    func.restype = result
    func.argtypes = args
    return func


class Instance:
    def __init__(self):
        self.handle = None
        self.acquired = True
        if os.name != "nt":
            return
        kernel = c.WinDLL("kernel32", use_last_error=True)
        create = bind(kernel, "CreateMutexW", w.HANDLE, c.c_void_p, w.BOOL, w.LPCWSTR)
        self.close_handle = bind(kernel, "CloseHandle", w.BOOL, w.HANDLE)
        self.handle = create(None, False, MUTEX)
        if not self.handle:
            raise OSError("Instance lock unavailable")
        self.acquired = c.get_last_error() != 183

    def close(self):
        if self.handle:
            self.close_handle(self.handle)
            self.handle = None


def show_existing():
    if os.name != "nt":
        return False
    user = c.WinDLL("user32")
    find = bind(user, "FindWindowW", w.HWND, w.LPCWSTR, w.LPCWSTR)
    post = bind(user, "PostMessageW", w.BOOL, w.HWND, w.UINT, c.c_size_t, c.c_ssize_t)
    handle = find(CLASS, None)
    if handle:
        return bool(post(handle, WM_SHOW, 0, 0))
    return False


class Tray:
    """A native Windows notification icon, managed on its own message-loop thread."""

    def __init__(self, events, icon):
        self.language = "ru"
        self.events = events
        self.icon_path = str(Path(icon))
        self.command = queue.Queue(maxsize=8)
        self.ready = threading.Event()
        self.hwnd = None
        self.available = False
        self.thread = None

    def start(self):
        if os.name != "nt":
            return False
        self.thread = threading.Thread(target=self.run, name="DiagnosticsTray", daemon=True)
        self.thread.start()
        self.ready.wait(3)
        return self.available

    def run(self):
        try:
            self._run()
        except Exception:
            self.available = False
            self.events.put(("tray_unavailable", None))
        finally:
            self.ready.set()

    def _run(self):
        user = c.WinDLL("user32", use_last_error=True)
        shell = c.WinDLL("shell32", use_last_error=True)
        kernel = c.WinDLL("kernel32", use_last_error=True)
        self.post = bind(user, "PostMessageW", w.BOOL, w.HWND, w.UINT, c.c_size_t, c.c_ssize_t)
        defw = bind(user, "DefWindowProcW", c.c_ssize_t, w.HWND, w.UINT, c.c_size_t, c.c_ssize_t)
        quit_loop = bind(user, "PostQuitMessage", None, c.c_int)
        destroy = bind(user, "DestroyWindow", w.BOOL, w.HWND)
        regmsg = bind(user, "RegisterWindowMessageW", w.UINT, w.LPCWSTR)
        taskbar_created = regmsg("TaskbarCreated")
        notify = bind(shell, "Shell_NotifyIconW", w.BOOL, w.DWORD, c.POINTER(NotifyData))
        load_image = bind(user, "LoadImageW", w.HANDLE, w.HINSTANCE, w.LPCWSTR,
                          w.UINT, c.c_int, c.c_int, w.UINT)
        load_icon = bind(user, "LoadIconW", w.HICON, w.HINSTANCE, c.c_void_p)
        self.icon = load_image(None, self.icon_path, 1, 32, 32, 0x10)
        custom_icon = bool(self.icon)
        if not self.icon:
            self.icon = load_icon(None, c.c_void_p(32512))
        instance = bind(kernel, "GetModuleHandleW", w.HMODULE, w.LPCWSTR)(None)
        register = bind(user, "RegisterClassW", w.ATOM, c.POINTER(WndClass))
        create = bind(user, "CreateWindowExW", w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR,
                      w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, w.HWND,
                      w.HMENU, w.HINSTANCE, c.c_void_p)
        create_menu = bind(user, "CreatePopupMenu", w.HMENU)
        append = bind(user, "AppendMenuW", w.BOOL, w.HMENU, w.UINT, c.c_size_t, w.LPCWSTR)
        cursor = bind(user, "GetCursorPos", w.BOOL, c.POINTER(w.POINT))
        foreground = bind(user, "SetForegroundWindow", w.BOOL, w.HWND)
        track = bind(user, "TrackPopupMenu", w.UINT, w.HMENU, w.UINT, c.c_int,
                     c.c_int, c.c_int, w.HWND, c.c_void_p)
        destroy_menu = bind(user, "DestroyMenu", w.BOOL, w.HMENU)
        getmsg = bind(user, "GetMessageW", c.c_int, c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
        translate = bind(user, "TranslateMessage", w.BOOL, c.POINTER(w.MSG))
        dispatch = bind(user, "DispatchMessageW", c.c_ssize_t, c.POINTER(w.MSG))

        def data(flags):
            value = NotifyData()
            value.cbSize = c.sizeof(value)
            value.hWnd = self.hwnd
            value.uID = 1
            value.uFlags = flags
            value.uCallbackMessage = WM_TRAY
            value.hIcon = self.icon
            value.szTip = "Xray Connection Diagnostics"
            return value

        def add():
            self.available = bool(notify(0, c.byref(data(1 | 2 | 4))))
            return self.available

        def menu(hwnd):
            handle = create_menu()
            if not handle:
                return
            try:
                for index, label in ((1, "Открыть"), (2, "Старт / стоп мониторинга"), (3, "Выход")):
                    append(handle, 0, index, i18n.tr(self.language, label))
                point = w.POINT()
                cursor(c.byref(point))
                foreground(hwnd)
                selected = track(handle, 0x100 | 0x2, point.x, point.y, 0, hwnd, None)
                if selected:
                    self.events.put(({1: "tray_show", 2: "tray_toggle", 3: "tray_exit"}[selected], None))
                self.post(hwnd, WM_NULL, 0, 0)
            finally:
                destroy_menu(handle)

        @CALLBACK
        def proc(hwnd, msg, wp, lp):
            try:
                if msg == WM_TRAY:
                    if lp in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                        self.events.put(("tray_show", None))
                    elif lp == WM_RBUTTONUP:
                        menu(hwnd)
                    return 0
                if msg == WM_SHOW:
                    self.events.put(("tray_show", None))
                    return 0
                if msg == WM_NOTICE:
                    while True:
                        try:
                            title, message, warning = self.command.get_nowait()
                        except queue.Empty:
                            break
                        item = data(0x10)
                        item.szInfoTitle = title[:63]
                        item.szInfo = message[:255]
                        item.dwInfoFlags = 2 if warning else 1
                        notify(1, c.byref(item))
                    return 0
                if msg == taskbar_created and taskbar_created:
                    if add():
                        self.events.put(("tray_available", None))
                    else:
                        self.events.put(("tray_unavailable", None))
                    return 0
                if msg == WM_CLOSE:
                    destroy(hwnd)
                    return 0
                if msg == WM_DESTROY:
                    notify(2, c.byref(data(0)))
                    quit_loop(0)
                    return 0
            except Exception:
                self.events.put(("tray_unavailable", None))
            return defw(hwnd, msg, wp, lp)

        klass = WndClass()
        klass.proc = proc
        klass.hInstance = instance
        klass.name = CLASS
        if not register(c.byref(klass)):
            raise OSError("Tray window unavailable")
        self.hwnd = create(0, CLASS, CLASS, 0, 0, 0, 0, 0, None, None, instance, None)
        if not self.hwnd:
            raise OSError("Tray window unavailable")
        try:
            if not add():
                self.events.put(("tray_unavailable", None))
            self.ready.set()
            msg = w.MSG()
            while getmsg(c.byref(msg), None, 0, 0) > 0:
                translate(c.byref(msg))
                dispatch(c.byref(msg))
        finally:
            if self.hwnd:
                notify(2, c.byref(data(0)))
                self.hwnd = None
            self.available = False
            if custom_icon:
                bind(user, "DestroyIcon", w.BOOL, w.HICON)(self.icon)
            bind(user, "UnregisterClassW", w.BOOL, w.LPCWSTR, w.HINSTANCE)(CLASS, instance)

    def notify(self, title, text, warning=False):
        if self.available and self.hwnd:
            try:
                self.command.put_nowait((title, text, warning))
                self.post(self.hwnd, WM_NOTICE, 0, 0)
            except queue.Full:
                pass

    def stop(self):
        if self.hwnd:
            self.post(self.hwnd, WM_CLOSE, 0, 0)
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=1)

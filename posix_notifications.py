"""Opt-in local desktop alerts; no reports, endpoints, logs or credentials.

The short-lived helper is independent of the tray and isolated from Tk. The
protocol admits only fixed event names and a language. macOS permission is
requested only by explicit UI actions (enable or test), never at startup.
"""
import asyncio
import queue
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

APP_NAME = "Xray Connection Diagnostics"
APP_ID = "org.sarvar-umu.XrayDiagnostics"
EVENTS = ("authorize", "test", "problem", "restored")
TEXT = {
    "ru": {
        "test": ("Тестовое уведомление", "Это локальная проверка уведомлений. Сетевые запросы не выполнялись."),
        "problem": ("Проблема соединения", "Некоторые HTTPS-проверки неуспешны. Открой программу для подробностей."),
        "restored": ("Соединение восстановлено", "Все HTTPS-проверки успешны."),
    },
    "en": {
        "test": ("Test notification", "This is a local notification test. No network checks were performed."),
        "problem": ("Connection problem", "Some HTTPS checks failed. Open the app for details."),
        "restored": ("Connection restored", "All HTTPS checks succeeded."),
    },
}


def notice_text(kind, language):
    return TEXT["en" if language == "en" else "ru"][kind]


def helper_args(kind, language):
    if kind not in EVENTS:
        raise ValueError("Invalid notification event")
    prefix = [sys.executable]
    if not getattr(sys, "frozen", False):
        prefix.append(str(Path(__file__).with_name("app.py").resolve()))
    return prefix + ["--notification-helper", kind, "--notification-language",
                     "en" if language == "en" else "ru"]


class Notifier:
    """Small bounded, asynchronous sender; unavailable OS services are harmless."""
    def __init__(self, events, enabled=False):
        self.enabled = bool(enabled)
        self.active_kind = None
        self.events = events
        self.pending = queue.Queue(maxsize=1)
        self.closed = threading.Event()
        self.lock = threading.Lock()
        self.process = None
        self.thread = threading.Thread(target=self._work, daemon=True)
        self.thread.start()

    def request(self, kind, language):
        with self.lock:
            if kind not in EVENTS or self.closed.is_set() or (kind in ("problem", "restored") and not self.enabled):
                return False
            try:
                self.pending.put_nowait((kind, language))
                return True
            except queue.Full:
                return False

    def set_enabled(self, enabled):
        with self.lock:
            self.enabled = bool(enabled)
            if not self.enabled and self.active_kind in ("problem", "restored") and self.process:
                try:
                    self.process.kill()
                except OSError:
                    pass

    def _work(self):
        while not self.closed.is_set():
            try:
                kind, language = self.pending.get(timeout=0.1)
            except queue.Empty:
                continue
            success = False
            try:
                with self.lock:
                    if self.closed.is_set():
                        return
                    if kind in ("problem", "restored") and not self.enabled:
                        continue
                    self.active_kind = kind
                    self.process = subprocess.Popen(helper_args(kind, language),
                                                    stdin=subprocess.DEVNULL,
                                                    stdout=subprocess.DEVNULL,
                                                    stderr=subprocess.DEVNULL)
                    process = self.process
                try:
                    success = process.wait(timeout=55 if kind in ("authorize", "test") else 8) == 0
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            except OSError:
                pass
            finally:
                with self.lock:
                    self.process = None
                    self.active_kind = None
            if kind in ("authorize", "test") and not self.closed.is_set():
                self.events.put(("notification_result", (kind, success)))

    def stop(self):
        self.closed.set()
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                try:
                    self.process.kill()
                except OSError:
                    pass
        self.thread.join(timeout=0.4)


async def linux_send(kind, language, address):
    """Call only an already-running freedesktop notification service."""
    from dbus_next import Message, MessageFlag, MessageType, Variant
    from dbus_next.aio import MessageBus
    import html

    bus = None
    try:
        title, body = notice_text(kind, language)
        bus = MessageBus(bus_address=address)
        await asyncio.wait_for(bus.connect(), 1.0)
        reply = await asyncio.wait_for(bus.call(Message(
            destination="org.freedesktop.Notifications",
            path="/org/freedesktop/Notifications", interface="org.freedesktop.Notifications",
            member="Notify", signature="susssasa{sv}i",
            body=[APP_NAME, 0, "", title, html.escape(body), [],
                  {"urgency": Variant("y", 1 if kind == "problem" else 0),
                   "transient": Variant("b", True), "desktop-entry": Variant("s", APP_ID)}, 5000],
            flags=MessageFlag.NO_AUTOSTART)), 1.5)
        return bool(reply is not None and reply.message_type == MessageType.METHOD_RETURN
                    and reply.signature == "u" and len(reply.body) == 1 and reply.body[0] > 0)
    except Exception:
        return False
    finally:
        if bus is not None:
            bus.disconnect()


def linux_notice(kind, language):
    from sni_tray import local_bus_address
    if kind == "authorize":
        return True  # freedesktop has no app-level requestAuthorization call
    address = local_bus_address()
    if not address:
        return False
    try:
        return asyncio.run(linux_send(kind, language, address))
    except (ImportError, OSError, RuntimeError):
        return False


def macos_framework():
    """Only our actual .app has the expected notification identity."""
    import Foundation as F
    import UserNotifications as U
    if F.NSBundle.mainBundle().bundleIdentifier() != APP_ID:
        raise RuntimeError("The native macOS app bundle is required")
    return F, U


def wait_callback(F, start, timeout):
    value = []
    done = threading.Event()

    def finished(*args):
        value.extend(args)
        done.set()

    start(finished)
    deadline = time.monotonic() + timeout
    while not done.is_set() and time.monotonic() < deadline:
        F.NSRunLoop.currentRunLoop().runUntilDate_(F.NSDate.dateWithTimeIntervalSinceNow_(0.05))
        done.wait(0.01)
    if not done.is_set():
        return None
    return value


def macos_notice(kind, language):
    """Use UserNotifications; respect OS permission, focus and delivery policy."""
    try:
        F, U = macos_framework()
        center = U.UNUserNotificationCenter.currentNotificationCenter()
        if center is None:
            return False
        if kind in ("authorize", "test"):
            permission = wait_callback(F, lambda callback: center.requestAuthorizationWithOptions_completionHandler_(
                U.UNAuthorizationOptionAlert, callback), 40)
            if not permission or not permission[0] or permission[1] is not None:
                return False
            if kind == "authorize":
                return True
        else:
            settings = wait_callback(F, center.getNotificationSettingsWithCompletionHandler_, 2)
            if not settings or settings[0].authorizationStatus() != U.UNAuthorizationStatusAuthorized:
                return False
        title, body = notice_text(kind, language)
        content = U.UNMutableNotificationContent.alloc().init()
        content.setTitle_(title)
        content.setBody_(body)
        # No badge, sound, thread, actions, launch payload or remote identifier.
        request = U.UNNotificationRequest.requestWithIdentifier_content_trigger_(
            str(uuid.uuid4()), content, None)
        response = wait_callback(F, lambda callback: center.addNotificationRequest_withCompletionHandler_(
            request, callback), 3)
        return response is not None and response[0] is None
    except Exception:
        return False


def probe():
    """Read-only CI probe: no authorization dialog, notification or network."""
    try:
        if sys.platform == "darwin":
            _, U = macos_framework()
            return all(hasattr(U, name) for name in (
                "UNUserNotificationCenter", "UNMutableNotificationContent",
                "UNNotificationRequest", "UNAuthorizationOptionAlert"))
        if sys.platform.startswith("linux"):
            import dbus_next
            return hasattr(dbus_next, "Message")
    except Exception:
        pass
    return False


def run(kind, language):
    if kind not in EVENTS:
        return False
    if sys.platform.startswith("linux"):
        return linux_notice(kind, language)
    if sys.platform == "darwin":
        return macos_notice(kind, language)
    return False

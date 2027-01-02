"""Linux StatusNotifierItem on the existing local D-Bus session.

Uses the widely deployed org.kde.StatusNotifier* interfaces. No D-Bus service
activation, remote bus, window inspection, or desktop configuration changes.
The optional dbus-next dependency is included in Linux GUI review bundles.
"""
import asyncio
import os
import time

WATCHER = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
ITEM = "org.kde.StatusNotifierItem"
ITEM_PATH = "/StatusNotifierItem"
BUS = "org.freedesktop.DBus"
PROPERTIES = "org.freedesktop.DBus.Properties"


def local_bus_address():
    """Never start a bus or connect to a network transport."""
    address = os.environ.get("DBUS_SESSION_BUS_ADDRESS", "")
    return address if address and all(
        part.startswith(("unix:path=", "unix:abstract="))
        for part in address.split(";")
    ) else None


def icon_pixmap(size=24):
    """Match the existing X11 tray mark: cyan X on a dark square, ARGB32 BE."""
    pixels = bytearray()
    for y in range(size):
        for x in range(size):
            cross = size // 4 <= x < size - size // 4 and (
                abs(x - y) <= 1 or abs(x + y - size + 1) <= 1)
            pixels.extend((255, 103, 232, 249) if cross else (255, 17, 24, 39))
    return [[size, size, bytes(pixels)]]


async def serve(pipe, language, emit, address):
    # Imports are deferred so source installations do not require dbus-next.
    from dbus_next import Message, MessageType, MessageFlag
    from dbus_next.aio import MessageBus
    from dbus_next.constants import PropertyAccess
    from dbus_next.service import ServiceInterface, dbus_property, method, signal

    class Item(ServiceInterface):
        def __init__(self):
            super().__init__(ITEM)
            self.language = language
            self.active = False
            self.last_show = 0.0

        @dbus_property(access=PropertyAccess.READ)
        def Category(self) -> 's':
            return "ApplicationStatus"

        @dbus_property(access=PropertyAccess.READ)
        def Id(self) -> 's':
            return "xray-connection-diagnostics"

        @dbus_property(access=PropertyAccess.READ)
        def Title(self) -> 's':
            return "Xray Connection Diagnostics"

        @dbus_property(access=PropertyAccess.READ)
        def Status(self) -> 's':
            return "Active"

        @dbus_property(access=PropertyAccess.READ)
        def WindowId(self) -> 'u':
            return 0

        @dbus_property(access=PropertyAccess.READ)
        def IconName(self) -> 's':
            return ""

        @dbus_property(access=PropertyAccess.READ)
        def IconPixmap(self) -> 'a(iiay)':
            return icon_pixmap()

        @dbus_property(access=PropertyAccess.READ)
        def OverlayIconName(self) -> 's':
            return ""

        @dbus_property(access=PropertyAccess.READ)
        def OverlayIconPixmap(self) -> 'a(iiay)':
            return []

        @dbus_property(access=PropertyAccess.READ)
        def AttentionIconName(self) -> 's':
            return ""

        @dbus_property(access=PropertyAccess.READ)
        def AttentionIconPixmap(self) -> 'a(iiay)':
            return []

        @dbus_property(access=PropertyAccess.READ)
        def AttentionMovieName(self) -> 's':
            return ""

        @dbus_property(access=PropertyAccess.READ)
        def ToolTip(self) -> '(sa(iiay)ss)':
            return ["", icon_pixmap(), "Xray Connection Diagnostics",
                    "Открыть окно" if self.language == "ru" else "Open window"]

        @dbus_property(access=PropertyAccess.READ)
        def ItemIsMenu(self) -> 'b':
            return False

        @dbus_property(access=PropertyAccess.READ)
        def Menu(self) -> 'o':
            return "/NO_DBUSMENU"

        @signal()
        def NewToolTip(self):
            pass

        def update_language(self, lang):
            self.language = lang
            self.NewToolTip()

        def show(self):
            # The session bus exposes only the harmless restore-window action.
            # Coalesce repeated events to avoid flooding the parent UI queue.
            now = time.monotonic()
            if self.active and now - self.last_show >= 0.25:
                self.last_show = now
                emit("SHOW")

        @method()
        def Activate(self, _x: 'i', _y: 'i'):
            self.show()

        @method()
        def SecondaryActivate(self, _x: 'i', _y: 'i'):
            self.show()

        @method()
        def ContextMenu(self, _x: 'i', _y: 'i'):
            # No D-Bus menu: opening the app exposes all controls instead.
            self.show()

        @method()
        def Scroll(self, _delta: 'i', _orientation: 's'):
            pass

    bus = None

    async def call(destination, path, interface, member, signature="", body=None):
        answer = await asyncio.wait_for(bus.call(Message(
            destination=destination, path=path, interface=interface,
            member=member, signature=signature, body=body or [],
            flags=MessageFlag.NO_AUTOSTART)), 0.8)
        if answer is None or answer.message_type != MessageType.METHOD_RETURN:
            raise RuntimeError("StatusNotifier service unavailable")
        return answer.body

    async def owner():
        result = await call(BUS, "/org/freedesktop/DBus", BUS, "GetNameOwner", "s", [WATCHER])
        if len(result) != 1 or not result[0].startswith(":"):
            raise RuntimeError("Invalid watcher owner")
        return result[0]

    async def property_value(watcher, name):
        result = await call(watcher, WATCHER_PATH, PROPERTIES, "Get", "ss", [WATCHER, name])
        return result[0].value

    async def registered(watcher):
        return (await property_value(watcher, "IsStatusNotifierHostRegistered") is True
                and any(value in (bus.unique_name, bus.unique_name + ITEM_PATH)
                        for value in await property_value(watcher, "RegisteredStatusNotifierItems")))

    ready = False
    try:
        # Keep a reference even if authentication/connect times out.
        bus = MessageBus(bus_address=address)
        await asyncio.wait_for(bus.connect(), 1.0)
        watcher = await owner()
        if await property_value(watcher, "IsStatusNotifierHostRegistered") is not True:
            return False
        item = Item()
        bus.export(ITEM_PATH, item)
        # KDE-compatible path registration uses the sender's unique bus name.
        await call(watcher, WATCHER_PATH, WATCHER, "RegisterStatusNotifierItem", "s", [ITEM_PATH])
        # KDE watchers may update their list asynchronously after registration.
        for _ in range(5):
            if await owner() != watcher:
                return False
            if await registered(watcher):
                break
            await asyncio.sleep(0.1)
        else:
            return False
        item.active = True
        emit("READY")
        ready = True
        next_check = time.monotonic() + 0.5
        while not pipe.closed and bus.connected:
            lang = pipe.poll()
            if pipe.closed:
                break
            if lang:
                item.update_language(lang)
            if time.monotonic() >= next_check:
                if await owner() != watcher or not await registered(watcher):
                    break
                next_check = time.monotonic() + 0.5
            await asyncio.sleep(0.1)
    except Exception:
        # Missing/disconnected watcher or unavailable session bus is nonfatal.
        pass
    finally:
        if bus is not None:
            bus.disconnect()
    return ready


def run(pipe, language, emit):
    address = local_bus_address()
    if not address:
        return False
    try:
        return asyncio.run(serve(pipe, language, emit, address))
    except (ImportError, OSError, RuntimeError):
        return False

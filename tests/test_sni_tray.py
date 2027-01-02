"""Dependency-free checks for the local-only bus policy and ARGB icon."""
import os
from importlib.util import find_spec
import unittest
from unittest.mock import patch

import sni_tray


class SniTests(unittest.TestCase):
    def test_explicit_local_unix_bus_only(self):
        for address, accepted in (
            ("unix:path=/run/user/1000/bus", True),
            ("unix:abstract=/tmp/dbus-fixture", True),
            ("unix:path=/tmp/bus;tcp:host=localhost,port=1234", False),
            ("tcp:host=localhost,port=1234", False),
            ("autolaunch:", False),
            ("", False),
        ):
            with self.subTest(address=address), patch.dict(os.environ, {"DBUS_SESSION_BUS_ADDRESS": address}):
                self.assertEqual(sni_tray.local_bus_address(), address if accepted else None)

    def test_argb_icon(self):
        width, height, data = sni_tray.icon_pixmap()[0]
        self.assertEqual((width, height, len(data)), (24, 24, 24*24*4))
        self.assertEqual(data[:4], bytes((255, 17, 24, 39)))
        self.assertIn(bytes((255, 103, 232, 249)), data)


@unittest.skipUnless(find_spec("dbus_next"), "optional D-Bus library not installed")
class SniServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_registration_properties_activation_and_parent_close(self):
        from types import SimpleNamespace
        from dbus_next import MessageFlag, MessageType, Variant

        class Bus:
            unique_name = ":1.37"
            connected = True

            def __init__(self, bus_address):
                self.address = bus_address
                self.registered = False

            async def connect(self):
                return self

            def export(self, path, item):
                self.item = item
                self.path = path

            async def call(self, message):
                assert message.flags & MessageFlag.NO_AUTOSTART
                if message.member == "GetNameOwner":
                    body = [":1.10"]
                elif message.member == "RegisterStatusNotifierItem":
                    assert message.body == [sni_tray.ITEM_PATH]
                    self.registered = True
                    body = []
                elif message.body[-1] == "IsStatusNotifierHostRegistered":
                    body = [Variant("b", True)]
                else:
                    body = [Variant("as", [self.unique_name + self.path] if self.registered else [])]
                return SimpleNamespace(message_type=MessageType.METHOD_RETURN, body=body)

            def disconnect(self):
                self.connected = False

        events = []
        pipe = SimpleNamespace(closed=False)
        bus = Bus("unix:path=/mock")

        def emit(event):
            events.append(event)
            if event == "READY":
                item = bus.item
                # Validate D-Bus introspection and payload signatures.
                properties = {p.name: p.signature for p in item.introspect().properties}
                self.assertEqual(properties["IconPixmap"], "a(iiay)")
                self.assertEqual(properties["ToolTip"], "(sa(iiay)ss)")
                Variant("a(iiay)", item.IconPixmap)
                Variant("(sa(iiay)ss)", item.ToolTip)
                self.assertEqual(item.ToolTip[-1], "Открыть окно")
                item.Activate(0, 0)
                item.Activate(0, 0)  # coalesced
                item.Scroll(1, "vertical")

        def poll():
            pipe.closed = True
            return None

        pipe.poll = poll
        with patch("dbus_next.aio.MessageBus", return_value=bus):
            self.assertTrue(await sni_tray.serve(pipe, "ru", emit, "unix:path=/mock"))
        self.assertEqual(events, ["READY", "SHOW"])
        self.assertFalse(bus.connected)

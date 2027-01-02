"""Private D-Bus fixture; run with dbus-run-session, never the user's bus."""
import asyncio
import os
import sys
from pathlib import Path

from dbus_next import Message, MessageType
from dbus_next.aio import MessageBus
from dbus_next.constants import PropertyAccess, NameFlag, RequestNameReply
from dbus_next.service import ServiceInterface, dbus_property, method

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sni_tray import WATCHER, WATCHER_PATH, ITEM, ITEM_PATH, PROPERTIES


class Watcher(ServiceInterface):
    def __init__(self):
        super().__init__(WATCHER)
        self.host = True
        self.items = []

    @dbus_property(access=PropertyAccess.READ)
    def IsStatusNotifierHostRegistered(self) -> 'b':
        return self.host

    @dbus_property(access=PropertyAccess.READ)
    def RegisteredStatusNotifierItems(self) -> 'as':
        return self.items

    @method()
    def RegisterStatusNotifierItem(self, _path: 's'):
        # The low-level handler below captures the sender like a real watcher.
        raise AssertionError("registration handler not reached")


async def test(command):
    if os.environ.get("XRAY_SNI_TEST_PRIVATE_BUS") != "1":
        raise RuntimeError("Run using dbus-run-session with XRAY_SNI_TEST_PRIVATE_BUS=1")
    env = {**os.environ, "XDG_SESSION_TYPE": "wayland"}
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    bus = await MessageBus().connect()
    watcher = Watcher()
    child = None

    def register(message):
        if (message.message_type == MessageType.METHOD_CALL
                and message.path == WATCHER_PATH and message.interface == WATCHER
                and message.member == "RegisterStatusNotifierItem"):
            assert message.body == [ITEM_PATH]
            watcher.items[:] = [message.sender + ITEM_PATH]
            return Message.new_method_return(message)
        return None

    async def start():
        watcher.items.clear()
        return await asyncio.create_subprocess_exec(*command, "--tray-helper", "ru", env=env,
                                                     stdin=asyncio.subprocess.PIPE,
                                                     stdout=asyncio.subprocess.PIPE,
                                                     stderr=asyncio.subprocess.PIPE)

    async def line():
        return (await asyncio.wait_for(child.stdout.readline(), 10)).strip()

    async def close_child(expected):
        nonlocal child
        actual = await asyncio.wait_for(child.wait(), 10)
        assert actual == expected, (actual, await child.stderr.read())
        child = None

    async def get_prop(name):
        destination = watcher.items[0].split("/")[0]
        msg = await bus.call(Message(destination=destination, path=ITEM_PATH,
                                     interface=PROPERTIES, member="Get", signature="ss",
                                     body=[ITEM, name]))
        assert msg.message_type == MessageType.METHOD_RETURN, msg.body
        return msg.body[0].value

    try:
        # Without a host, even in a Wayland-marked environment, no hiding is allowed.
        bus.export(WATCHER_PATH, watcher)
        bus.add_message_handler(register)
        assert await bus.request_name(WATCHER, NameFlag.DO_NOT_QUEUE) == RequestNameReply.PRIMARY_OWNER
        watcher.host = False
        child = await start()
        assert await line() == b""
        await close_child(2)
        watcher.host = True
        child = await start()
        assert await line() == b"READY"
        pixels = await get_prop("IconPixmap")
        assert len(pixels) == 1 and pixels[0][:2] == [24, 24] and len(pixels[0][2]) == 24*24*4
        assert (await get_prop("ToolTip"))[-1] == "Открыть окно"
        destination = watcher.items[0].split("/")[0]
        answer = await bus.call(Message(destination=destination, path=ITEM_PATH,
                                        interface=ITEM, member="Activate", signature="ii", body=[0, 0]))
        assert answer.message_type == MessageType.METHOD_RETURN
        assert await line() == b"SHOW"
        child.stdin.write(b"LANG en\n")
        await child.stdin.drain()
        for _ in range(20):
            if (await get_prop("ToolTip"))[-1] == "Open window":
                break
            await asyncio.sleep(0.1)
        else:
            raise AssertionError("Language command not applied")
        # Host removal must terminate the helper; the parent sees EOF and restores.
        watcher.host = False
        assert await line() == b""
        await close_child(0)
        watcher.host = True
        child = await start()
        assert await line() == b"READY"
        # Watcher disappearance also terminates the helper.
        await bus.release_name(WATCHER)
        assert await line() == b""
        await close_child(0)
        assert await bus.request_name(WATCHER, NameFlag.DO_NOT_QUEUE) == RequestNameReply.PRIMARY_OWNER
        child = await start()
        assert await line() == b"READY"
        child.stdin.close()
        await close_child(0)
        print("StatusNotifierItem integration: OK (private mock watcher, host loss, watcher loss, parent EOF)")
    finally:
        if child and child.returncode is None:
            child.kill()
            await child.wait()
        bus.disconnect()


if __name__ == "__main__":
    command = sys.argv[1:] or [sys.executable, str(ROOT / "app.py")]
    # The CI invocation creates an isolated session; do not invoke on a real
    # desktop with an existing watcher.
    asyncio.run(test(command))

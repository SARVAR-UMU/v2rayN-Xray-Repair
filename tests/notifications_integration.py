"""Test actual D-Bus traffic on a private session with a mock notification daemon."""
import asyncio
import os
import sys
from pathlib import Path

from dbus_next.aio import MessageBus
from dbus_next.constants import NameFlag, RequestNameReply
from dbus_next.service import ServiceInterface, method

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from posix_notifications import APP_NAME, APP_ID, notice_text


class Service(ServiceInterface):
    def __init__(self):
        super().__init__("org.freedesktop.Notifications")
        self.calls = []

    @method()
    def Notify(self, app_name: 's', replacement: 'u', icon: 's', title: 's',
               body: 's', actions: 'as', hints: 'a{sv}', timeout: 'i') -> 'u':
        self.calls.append((app_name, replacement, icon, title, body, actions, hints, timeout))
        return 42


async def test(command):
    if os.environ.get("XRAY_SNI_TEST_PRIVATE_BUS") != "1":
        raise RuntimeError("Run using dbus-run-session with XRAY_SNI_TEST_PRIVATE_BUS=1")
    bus = await MessageBus().connect()
    service = Service()
    name = "org.freedesktop.Notifications"
    bus.export("/org/freedesktop/Notifications", service)

    async def send(kind):
        args = ["--notification-test"] if kind == "test" else ["--notification-helper", kind]
        child = await asyncio.create_subprocess_exec(*command, *args, "--notification-language", "en",
                                                     stdout=asyncio.subprocess.PIPE,
                                                     stderr=asyncio.subprocess.PIPE)
        try:
            stdout, stderr = await asyncio.wait_for(child.communicate(), 15)
            return child.returncode, stdout, stderr
        finally:
            if child.returncode is None:
                child.kill()
                await child.wait()

    try:
        # Without a daemon the app does not start one.
        assert (await send("test"))[0] == 2
        assert await bus.request_name(name, NameFlag.DO_NOT_QUEUE) == RequestNameReply.PRIMARY_OWNER
        for kind in ("test", "problem", "restored"):
            code, out, err = await send(kind)
            assert code == 0, (out, err)
            app_name, replacement, icon, title, body, actions, hints, timeout = service.calls[-1]
            assert (app_name, replacement, icon, title, body, actions) == (
                APP_NAME, 0, "", *notice_text(kind, "en"), [])
            assert hints["desktop-entry"].value == APP_ID and hints["transient"].value is True
            assert hints["urgency"].value == (1 if kind == "problem" else 0)
            assert timeout == 5000
        assert len(service.calls) == 3
        await bus.release_name(name)
        assert (await send("problem"))[0] == 2
        print("Native Linux notification integration: OK (private mock service, fixed events, unavailable service)")
    finally:
        bus.disconnect()


if __name__ == "__main__":
    asyncio.run(test(sys.argv[1:] or [sys.executable, str(ROOT / "app.py")]))

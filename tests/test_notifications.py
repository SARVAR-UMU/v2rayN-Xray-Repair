"""Synthetic local notification tests; never contact an actual desktop service."""
import asyncio
import queue
import unittest
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import Mock, patch

import posix_notifications as pn
import state_store


class NotificationTests(unittest.TestCase):
    def test_opt_in_and_fixed_payload(self):
        self.assertFalse(state_store.clean({})["posix_notifications"])
        self.assertFalse(state_store.clean({"posix_notifications": "yes"})["posix_notifications"])
        self.assertTrue(state_store.clean({"posix_notifications": True})["posix_notifications"])
        for kind in ("problem", "restored", "test"):
            self.assertNotEqual(pn.notice_text(kind, "en"), pn.notice_text(kind, "ru"))
        with self.assertRaises(ValueError):
            pn.helper_args("INJECT_LOG", "en")
        self.assertEqual(pn.helper_args("problem", "invalid")[-4:],
                         ["--notification-helper", "problem", "--notification-language", "ru"])

    def test_mac_authorization_is_interactive_only(self):
        F = Mock()
        U = Mock()
        U.UNAuthorizationStatusAuthorized = 2
        center = U.UNUserNotificationCenter.currentNotificationCenter.return_value
        # A non-interactive health event only queries state and returns if denied.
        with patch.object(pn, "macos_framework", return_value=(F, U)), patch.object(
                pn, "wait_callback", return_value=[SimpleNamespace(authorizationStatus=lambda: 1)]):
            self.assertFalse(pn.macos_notice("problem", "en"))
        center.requestAuthorizationWithOptions_completionHandler_.assert_not_called()
        center.addNotificationRequest_withCompletionHandler_.assert_not_called()

    def test_mac_refused_permission_and_successful_test(self):
        F, U = Mock(), Mock()
        with patch.object(pn, "macos_framework", return_value=(F, U)), patch.object(
                pn, "wait_callback", return_value=[False, None]):
            self.assertFalse(pn.macos_notice("test", "en"))
        with patch.object(pn, "macos_framework", return_value=(F, U)), patch.object(
                pn, "wait_callback", side_effect=[[True, None], [None]]):
            self.assertTrue(pn.macos_notice("test", "en"))
        U.UNMutableNotificationContent.alloc.return_value.init.return_value.setTitle_.assert_called_with(
            "Test notification")

    def test_helper_result_without_actual_service(self):
        events = queue.Queue()
        process = Mock()
        process.wait.return_value = 0
        with patch.object(pn.subprocess, "Popen", return_value=process) as popen:
            worker = pn.Notifier(events)
            try:
                self.assertFalse(worker.request("problem", "ru"))
                self.assertTrue(worker.request("test", "ru"))
                self.assertEqual(events.get(timeout=3), ("notification_result", ("test", True)))
                self.assertEqual(popen.call_args.args[0][-4:],
                                 ["--notification-helper", "test", "--notification-language", "ru"])
                self.assertNotIn("shell", popen.call_args.kwargs)
            finally:
                worker.stop()
        self.assertFalse(worker.request("test", "en"))


@unittest.skipUnless(find_spec("dbus_next"), "optional D-Bus library not installed")
class LinuxNotificationTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_call_fixed_data_and_no_service_activation(self):
        from dbus_next import MessageFlag, MessageType
        bus = Mock()

        async def connect():
            return bus

        async def call(msg):
            self.assertTrue(msg.flags & MessageFlag.NO_AUTOSTART)
            self.assertEqual(msg.destination, "org.freedesktop.Notifications")
            self.assertEqual(msg.member, "Notify")
            self.assertEqual(msg.signature, "susssasa{sv}i")
            self.assertEqual(msg.body[:5], [pn.APP_NAME, 0, "", *pn.notice_text("problem", "en")])
            self.assertEqual(msg.body[5], [])
            self.assertTrue(msg.body[6]["transient"].value)
            return SimpleNamespace(message_type=MessageType.METHOD_RETURN, signature="u", body=[1])

        bus.connect = connect
        bus.call = call
        with patch("dbus_next.aio.MessageBus", return_value=bus):
            self.assertTrue(await pn.linux_send("problem", "en", "unix:path=/mock"))
        bus.disconnect.assert_called_once()

    async def test_unavailable_service(self):
        from dbus_next import MessageType
        bus = Mock()

        async def connect():
            return bus

        async def call(_msg):
            return SimpleNamespace(message_type=MessageType.ERROR, body=[])

        bus.connect = connect
        bus.call = call
        with patch("dbus_next.aio.MessageBus", return_value=bus):
            self.assertFalse(await pn.linux_send("test", "ru", "unix:path=/mock"))

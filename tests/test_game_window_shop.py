"""Check desktop-only shop events, sender validation, and mode separation."""

import asyncio
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import game_window_bridge as bridge
from browser_local import Viewer


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with patch.object(bridge, "WindowFrames", return_value=None):
            self.game = bridge.GameWindowBridge(SimpleNamespace(state=Path("isolated")), 8123)
        self.game.adb = "test-adb"
        self.game.serial = "emulator-5566"
        self.game.offline = True
        self.game.visible = True
        self.viewer = Viewer()
        self.game.viewers.add(self.viewer)
        self.pid = self.enterContext(patch.object(bridge, "game_pid", return_value=3456))
        self.profile = self.enterContext(patch.object(bridge, "offline_profile"))
        self.profile.gem_balance.return_value = 10
        self.profile.buy.return_value = {"id": 5, "added": 50, "count": 60}

    def packet(self, prefix=b"M"):
        packet = self.viewer.document
        self.viewer.document = None
        self.assertEqual(packet[:1], prefix)
        return json.loads(packet[1:])

    async def send(self, command, token, viewer=None, **data):
        await self.game.receive(viewer or self.viewer, json.dumps(
            dict(type="shop", token=token, command=command, **data)))

    async def test_offline(self):
        await self.game.menu_event(3456, "offline-transfer")
        self.assertIn("only when playing on a server", self.packet(b"L")["text"])
        await self.game.menu_event(3456, "offline-shop")
        opening = self.packet()
        self.assertEqual((opening["action"], opening["balance"]), ("offline-shop", 10))
        token = opening["token"]
        await self.send("items", token)
        self.assertEqual(self.packet()["action"], "error")
        self.profile.open_online_items.assert_not_called()
        await self.send("buy", token, id=5, quantity=50)
        self.profile.buy.assert_called_once_with("test-adb", "emulator-5566", Path("isolated/offline-device"), 5, 50)
        self.assertEqual(self.packet(), {"action": "purchased", "token": token, "id": 5, "count": 60, "added": 50})
        await self.send("close", token)
        await self.send("buy", token, id=5, quantity=50)
        self.profile.buy.assert_called_once()

    async def test_online(self):
        self.game.offline = False
        await self.game.menu_event(3456, "offline-shop")
        await self.game.menu_event(3456, "offline-items")
        self.assertIsNone(self.viewer.document)
        await self.game.menu_event(3456, "online-shop")
        opening = self.packet()
        self.assertNotIn("balance", opening)
        token = opening["token"]
        for command in ("switch", "infinite"):
            await self.send(command, token, id=5, quantity=1)
            self.assertEqual(self.packet()["action"], "error")
        await self.send("buy", token, id=5, quantity=1)
        self.assertEqual(self.packet()["action"], "error")
        self.profile.buy.assert_not_called()
        await self.send("refresh", token)
        self.profile.refresh_online.assert_called_once_with(self.game.adb, self.game.serial)
        await self.send("items", token)
        self.assertEqual(self.packet()["action"], "error")
        self.profile.open_online_items.assert_not_called()
        self.assertTrue(bridge.MENU_LOG.fullmatch(b"I/GrvMenu ( 3456): online-items"))
        await self.game.menu_event(3456, "online-items")
        catalog = self.packet()
        self.assertEqual(catalog["action"], "online-items")
        self.assertNotEqual(catalog["token"], token)
        await self.send("refresh", catalog["token"])
        self.assertEqual(self.profile.refresh_online.call_count, 2)
        self.profile.buy.assert_not_called()

    async def test_inventory_invalidation_is_connected_only_and_coalesces(self):
        async def change(viewer=None, **extra):
            await self.game.receive(viewer or self.viewer, json.dumps(dict(type="inventoryChanged", **extra)))
            await self.game.sync_inventory()

        await change()
        self.game.offline = False
        await change(Viewer())
        await change(id=1, quantity=99)
        self.profile.queue_online_refresh.assert_not_called()
        self.assertFalse(self.game.pending_inventory)

        self.game.visible = False
        await change()
        await change()
        self.assertTrue(self.game.pending_inventory)
        self.profile.queue_online_refresh.assert_not_called()
        self.game.visible = True
        self.pid.return_value = None
        await self.game.sync_inventory()
        self.profile.queue_online_refresh.assert_not_called()
        self.pid.return_value = 3456
        self.profile.queue_online_refresh.side_effect = [OSError(), None]
        await self.game.sync_inventory()
        self.assertTrue(self.game.pending_inventory)
        await self.game.sync_inventory()
        await self.game.sync_inventory()
        self.profile.queue_online_refresh.assert_called_with(self.game.adb, self.game.serial)
        self.assertEqual(self.profile.queue_online_refresh.call_count, 2)
        self.assertFalse(self.game.pending_inventory)
        self.profile.buy.assert_not_called()

    async def test_offline_item_shop_is_separate_from_gems(self):
        self.assertTrue(bridge.MENU_LOG.fullmatch(b"I/GrvMenu ( 3456): offline-items"))
        with patch.object(bridge.offline_profile, "shop_inventory", return_value={7002: 3}):
            await self.game.menu_event(3456, "offline-items")
        items = self.packet()
        self.assertEqual(items["action"], "offline-items")
        self.assertEqual(items["counts"], {"7002": 3})
        self.assertNotIn("balance", items)
        self.profile.gem_balance.assert_not_called()
        await self.send("buy", items["token"], id=5, quantity=1)
        self.assertEqual(self.packet()["action"], "error")
        self.profile.buy.assert_not_called()
        self.profile.buy.return_value = {"id": 7002, "added": 1, "count": 4}
        await self.send("buy", items["token"], id=7002, quantity=1)
        self.assertEqual(self.packet()["count"], 4)
        await self.game.menu_event(3456, "offline-shop")
        gems = self.packet()
        self.assertNotIn("counts", gems)
        await self.send("buy", gems["token"], id=7002, quantity=1)
        self.assertEqual(self.packet()["action"], "error")
        self.profile.buy.assert_called_once()

    async def test_offline_switch_preserves_shop_validation(self):
        self.profile.shop_inventory.return_value = {1: 500, 7002: 3}
        await self.game.menu_event(3456, "offline-items")
        token = self.packet()["token"]
        await self.send("infinite", token, id=5, quantity=1)
        self.assertEqual(self.packet()["action"], "error")
        await self.send("switch", token)
        self.assertEqual(self.packet()["action"], "offline-shop")
        for quantity in (True, None, 2, -1):
            await self.send("infinite", token, id=5, quantity=quantity)
            self.assertEqual(self.packet()["action"], "error")
        self.profile.buy.assert_not_called()
        self.profile.buy.return_value = {"id": 5, "infinite": True, "count": 999999999}
        await self.send("infinite", token, id=5, quantity=1)
        self.assertEqual(self.packet()["action"], "gems")
        self.profile.buy.assert_called_once_with("test-adb", "emulator-5566", Path("isolated/offline-device"),
                                                 5, 1, infinite=True)
        await self.send("switch", token)
        self.assertEqual(self.packet()["action"], "offline-items")
        await self.send("buy", token, id=5, quantity=1)
        self.assertEqual(self.packet()["action"], "error")

    async def test_pid_and_viewer_binding(self):
        await self.game.menu_event(6789, "offline-shop")
        self.assertIsNone(self.viewer.document)
        await self.game.menu_event(3456, "offline-shop")
        token = self.packet()["token"]
        other = Viewer()
        self.game.viewers.add(other)
        await self.send("buy", token, other, id=5, quantity=1)
        await self.send("buy", "wrong", id=5, quantity=1)
        self.pid.return_value = 5555
        await self.send("buy", token, id=5, quantity=1)
        self.assertEqual(self.packet()["action"], "error")
        self.profile.buy.assert_not_called()

    async def test_log_filter(self):
        output = asyncio.StreamReader()
        stream = SimpleNamespace(stdout=output, returncode=0)
        output.feed_data(b"I/GrvMenu ( 3456): offline-shop\nI/GrvWindow( 4321): marker\n"
                         b"I/GrvMenu ( 5555): offline-shop\nI/GrvMenu ( 3456): online-shop\n"
                         b"I/GrvMenu ( 3456): offline-shop\n")
        with (patch.object(bridge.secrets, "token_hex", side_effect=["marker", "token"]),
              patch.object(bridge, "clear_window_marker") as cleanup,
              patch.object(bridge.asyncio, "create_subprocess_exec", AsyncMock(return_value=stream))):
            watcher = asyncio.create_task(self.game.watch_menus())
            try:
                await asyncio.wait_for(self.viewer.update.wait(), timeout=1)
                self.assertEqual(self.packet()["action"], "offline-shop")
                self.profile.gem_balance.assert_called_once()
            finally:
                watcher.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await watcher
            cleanup.assert_called_once_with(self.game.adb, self.game.serial, "marker")

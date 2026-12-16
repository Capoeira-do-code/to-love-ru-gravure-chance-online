"""Exercise Club-only activities against a disposable inventory and synthetic card IDs."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import offline_activities as rules
import offline_collection as collection
from offline_profile import SETTINGS, MAX
from revival_catalog import RevivalDex

APK = ROOT / "tologra-revival-v014.apk"


@unittest.skipUnless(APK.exists(), "uses the provided local v014 assets")
class ActivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(APK) as source:
            cls.dex = RevivalDex(source.read("classes.dex"))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.profile = self.directory / SETTINGS
        self.profile.write_text('{"stage":0,"items":{"2":125,"1001":4,"1002":9},"gems":100}')
        self.cache = self.directory / collection._CACHE
        self.cache.write_text(json.dumps({"cards": [{"u_id": 25, "costume_id": 20013100}],
                                          "stages": {"1100001": 1}}))
        clock = patch.object(rules.time, "time", return_value=200000)
        clock.start()
        self.addCleanup(clock.stop)
        schedule = {"title": "Weekend", "description": "Complete the challenge", "start": 199999, "days": 1}
        self.config = {"stock": [1001, 1002], "draws": [{"title": "Eggs", "currency": "points", "cost": 30,
                       "prizes": [{"id": 1001, "kind": 0, "weight": 7, "amount": 2},
                                  {"id": 1002, "kind": 0, "weight": 3, "amount": 1}]}],
                       "events": [dict(schedule, goal="cleared", target=1, item=1001, amount=3)],
                       "contests": [dict(schedule, character=1)]}
        self.current = self.call("list")

    def call(self, action, **args):
        return rules.handle(self.directory, self.dex, True, {"action": action, **args})

    def save(self):
        self.current = self.call("save", revision=self.current["revision"], config=self.config)

    def run_activity(self, action, **args):
        return self.call(action, index=0, revision=self.current["revision"], version=self.current["version"], **args)

    def test_gift_delivery_and_inbox_across_game_and_club_login(self):
        def gift(title, repeat):
            return {"title": title, "repeat": repeat, "kind": 0, "id": 5, "amount": 10}
        self.config.update(welcome="Bienvenido", gifts=[gift(r, r) for r in ("daily", "weekly", "once", "manual")],
                           news=[dict(title="Open", start=199999, days=1, description="Hello")])
        self.save()
        login = self.call("login")
        self.assertEqual((login["message"], login["news"]), ("Bienvenido", self.config["news"]))
        self.assertEqual(len(login["gifts"]), 3)
        self.assertFalse(self.call("login")["gifts"])
        self.assertEqual(json.loads(self.profile.read_bytes())["gems"], 130)
        self.current = self.call("list")
        self.call("gift", revision=self.current["revision"], version=self.current["version"], index=3)
        with patch.object(rules.time, "time", return_value=200000 + 86400):
            self.assertEqual([r["title"] for r in self.call("login")["gifts"]], ["daily"])
        with patch.object(rules.time, "time", return_value=200000 + 7 * 86400):
            result = self.call("login")
            self.assertEqual(len(result["gifts"]), 2)
            self.assertFalse(result["news"])
        self.assertEqual(len(self.call("list")["history"]), 7)
        self.assertEqual(json.loads(self.profile.read_bytes())["gems"], 170)

    def test_offer_utc_reset_and_draw_limit(self):
        offer = {"title": "Gems", "kind": 0, "id": 5, "amount": 15, "currency": "points",
                 "cost": 20, "cooldown": 0, "reset": "daily"}
        self.config["offers"] = [offer]
        self.config["draws"][0].update(limit=1, period="daily")
        self.save()
        self.run_activity("buy")
        self.current = self.call("list")
        self.assertEqual(self.current["ready"], [259200])
        with self.assertRaises(ValueError):
            self.run_activity("buy")
        self.run_activity("draw")
        self.current = self.call("list")
        self.assertEqual(self.current["drawn"], [1])
        with self.assertRaises(ValueError):
            self.run_activity("draw")
        with patch.object(rules.time, "time", return_value=259200):
            self.assertEqual(self.call("list")["drawn"], [0])
            self.run_activity("buy")
        self.assertEqual(json.loads(self.profile.read_bytes())["gems"], 130)
        t = 1767139200  # 31 Dec 2025 UTC
        for period, target in (("weekly", 1767571200), ("monthly", 1767225600)):
            row = dict(offer, reset=period)
            self.assertEqual(rules.offer_ready(row, {rules.identity(row): t}), target)

    def test_rounds_can_be_paused_reopened_and_removed(self):
        event, contest = self.config["events"][0], self.config["contests"][0]
        event.update(recurring=True)
        contest.update(recurring=True, limit=1)
        self.save()
        self.run_activity("claim")
        self.current = self.call("list")
        self.run_activity("enter", cards=[25])
        self.current = self.call("list")
        self.assertEqual(self.current["claimed"], [True])
        self.assertEqual(self.current["entries"], [[25]])
        event["enabled"] = False
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("claim")
        event["enabled"] = True
        self.save()
        self.assertEqual(self.current["claimed"], [True])
        with patch.object(rules.time, "time", return_value=200000 + 86400):
            self.current = self.call("list")
            self.assertEqual(self.current["entries"], [[]])
            self.assertEqual(self.current["claimed"], [False])
            self.run_activity("claim")
            self.current = self.call("list")
            self.config.update(contests=[], events=[], draws=[])
            self.save()
            self.assertFalse(rules.read(self.directory)["entries"])
            self.assertFalse(self.call("list")["config"]["draws"])

    def test_live_draw_verifies_game_and_rolls_back_partial_debit(self):
        self.config["draws"][0].update(cost=125, prizes=[{"id": 1001, "amount": 2, "weight": 1, "kind": 0}])
        self.save()
        def run():
            return rules.handle(self.directory, self.dex, True, {
                "action": "draw", "index": 0, "revision": self.current["revision"], "version": self.current["version"]
            }, adb="mock", serial="emulator-5554")
        live = {1: 5, 2: 125, 5: 10, 1001: 20, 1002: 11}
        def send(adb, serial, item, amount, free):
            if item == 1001 and fail:
                raise RuntimeError("Simulated interruption")
            live[item] = amount
        with patch.object(rules, "refresh_items", side_effect=lambda *a: dict(live)), \
                patch.object(rules, "_send_shop", side_effect=send), \
                patch.object(rules, "_live_items", return_value=live), patch.object(rules, "install_items"):
            fail = True
            original = json.loads(self.profile.read_bytes())
            with self.assertRaises(RuntimeError):
                run()
            self.assertEqual(original, json.loads(self.profile.read_bytes()))
            self.assertEqual(live[2], 125)
            fail = False
            run()
            self.assertEqual((live[2], live[1001]), (0, 22))
            profile = json.loads(self.profile.read_bytes())
            self.assertEqual(profile["items"], {"2": 0, "1001": 22, "1002": 11})
            self.assertEqual((self.directory / rules.APPLIED).read_text(), rules._fingerprint(profile))

    def test_draw_weight_and_price_apply_together(self):
        self.save()
        self.assertEqual(self.call("list")["config"], self.config)
        with patch.object(rules.secrets, "randbelow", return_value=7):
            draw = self.run_activity("draw")
        self.assertEqual(draw["prize"], {"id": 1002, "amount": 1, "kind": 0})
        stored = json.loads(self.profile.read_bytes())
        self.assertEqual(stored["items"], {"2": 95, "1001": 4, "1002": 10})
        with self.assertRaises(ValueError):
            self.run_activity("draw")
        self.assertEqual(stored, json.loads(self.profile.read_bytes()))

    def test_outfit_prize_and_gems(self):
        self.config["draws"][0].update(currency="gems", prizes=[
            {"kind": 1, "id": 20013100, "amount": 1, "weight": 1}])
        self.save()
        self.run_activity("draw")
        saved = json.loads(self.profile.read_bytes())
        self.assertEqual((saved["gems"], saved["wardrobe"]["1:20013100"]), (70, 2))

    def test_empty_shop_and_styled_notice(self):
        self.config.update(stock=[], news=[dict(title="News", start=199999, days=1, description="Hello",
            format=dict(tone="accent", size="large", font="default", line="none", bold=True, italic=False))])
        self.save()
        self.assertEqual(self.call("login")["news"], self.config["news"])
        self.assertEqual(rules.read(self.directory)["config"]["stock"], [])
        self.config["news"][0]["format"]["tone"] = "unknown"
        with self.assertRaises(ValueError):
            self.save()

    def test_bad_draw_never_debits_balance(self):
        before = self.profile.read_bytes()
        self.config["draws"][0]["cost"] = 126
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("draw")
        self.config["draws"][0].update(cost=1, prizes=[{"id": 1001, "kind": 0, "weight": 1, "amount": MAX}])
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("draw")
        self.assertEqual(self.profile.read_bytes(), before)

    def test_events_use_save_progress_and_once_only_receipt(self):
        self.config["events"][0]["target"] = 2
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("claim")
        self.config["events"][0]["target"] = 1
        self.save()
        self.run_activity("claim")
        self.current = self.call("list")
        self.assertEqual(self.current["claimed"], [True])
        self.assertEqual(json.loads(self.profile.read_bytes())["items"]["1001"], 7)
        with self.assertRaises(ValueError):
            self.run_activity("claim")

    def test_contest_uses_own_cards_and_checks_dates(self):
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("enter", cards=[79])
        self.run_activity("enter", cards=[25])
        self.current = self.call("list")
        self.assertEqual(self.current["entries"], [[25]])
        self.config["contests"][0]["character"] = 2
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("enter", cards=[25])
        self.config["contests"][0].update(character=1, start=1)
        self.save()
        with self.assertRaises(ValueError):
            self.run_activity("enter", cards=[25])
        self.assertEqual(self.call("list")["entries"], [[]])

    def test_catalog_validation_and_stale_settings(self):
        stale = self.current["revision"]
        self.save()
        for stock in ([1, 1], [True], [99999999]):
            with self.assertRaises(ValueError):
                self.call("save", revision=self.current["revision"], config=dict(self.config, stock=stock))
        copy = deepcopy(self.config)
        copy["draws"][0]["prizes"][0]["weight"] = 0
        with self.assertRaises(ValueError):
            self.call("save", revision=self.current["revision"], config=copy)
        with self.assertRaises(ValueError):
            self.call("save", revision=stale, config=rules.EMPTY)
        self.assertEqual(self.call("list")["config"], self.config)

    @staticmethod
    def calendar(enabled=True, repeat=False):
        return {"enabled": enabled, "repeat": repeat,
                "days": [{"kind": 0, "id": 1001, "amount": day} for day in range(1, 11)]}

    def test_calendar_opt_in_and_daily_gift_share_one_login(self):
        before = self.profile.read_bytes()
        self.assertEqual(self.call("login")["gifts"], [])
        self.config["calendar"] = self.calendar(enabled=False)
        self.save()
        self.assertFalse(self.current["calendar"]["ready"])
        self.assertEqual(self.call("login")["gifts"], [])
        self.assertEqual(self.profile.read_bytes(), before)
        self.config["calendar"]["enabled"] = True
        self.config["gifts"] = [{"title": "Bonus", "kind": 0, "id": 1002, "amount": 1, "repeat": "daily"}]
        self.save()
        rules.time.time.return_value = 259199
        self.assertEqual([g["id"] for g in self.call("login")["gifts"]], [1002, 1001])
        self.assertEqual(self.call("login")["gifts"], [])
        self.assertEqual(self.call("list")["calendar"], {"claimed": 1, "next": 2, "ready": False})
        rules.time.time.return_value += 1  # Midnight UTC.
        self.assertEqual([g["amount"] for g in self.call("login")["gifts"]], [1, 2])
        saved = json.loads(self.profile.read_bytes())
        self.assertEqual((saved["items"]["1001"], saved["items"]["1002"]), (7, 11))
        self.assertEqual(len(saved["clubRewards"]["times"]), 1)
        self.assertEqual(len(saved["clubRewards"]["history"]), 4)

    def test_calendar_counts_visits_stops_at_ten_and_can_repeat(self):
        self.config["calendar"] = self.calendar()
        self.save()
        for day in range(1, 11):
            rules.time.time.return_value += 3 * 86400
            self.assertEqual([g["amount"] for g in self.call("login")["gifts"]], [day])
        rules.time.time.return_value += 86400
        self.assertEqual(self.call("login")["gifts"], [])
        self.assertEqual(self.call("list")["calendar"], {"claimed": 10, "next": None, "ready": False})
        self.config["calendar"]["repeat"] = True
        self.save()
        self.assertEqual(self.current["calendar"], {"claimed": 10, "next": 1, "ready": True})
        self.assertEqual(self.call("login")["gifts"][0]["amount"], 1)
        self.assertEqual(self.call("login")["gifts"], [])
        self.assertEqual(self.call("list")["calendar"]["claimed"], 1)

    def test_calendar_edit_resets_cycle_but_respects_last_delivery_date(self):
        self.config["calendar"] = self.calendar()
        self.save()
        self.call("login")
        for enabled in (False, True):
            self.config["calendar"]["enabled"] = enabled
            self.save()
            self.assertEqual(self.current["calendar"]["claimed"], 1)
        self.config["calendar"]["days"][0] = {"kind": 1, "id": 20013100, "amount": 1}
        self.save()
        self.assertEqual(self.current["calendar"], {"claimed": 0, "next": 1, "ready": False})
        self.assertEqual(self.call("login")["gifts"], [])
        rules.time.time.return_value -= 86400
        self.assertEqual(self.call("login")["gifts"], [])
        rules.time.time.return_value += 2 * 86400
        self.assertEqual(self.call("login")["gifts"][0]["kind"], 1)
        self.assertEqual(json.loads(self.profile.read_bytes())["wardrobe"]["1:20013100"], 2)

    def test_calendar_rejects_malformed_config_and_receipts(self):
        calendar = self.calendar()
        for value in (None, {}, dict(calendar, repeat=1), dict(calendar, enabled=None),
                      dict(calendar, days=calendar["days"][:-1]), dict(calendar, days=calendar["days"] * 2),
                      dict(calendar, days=[{"kind": 0, "amount": 1, "id": False}] * 10)):
            self.config["calendar"] = value
            with self.assertRaises(ValueError):
                self.save()
        receipt = {"schedule": "a" * 64, "time": 12000, "claimed": 1}
        for value in (None, {}, dict(receipt, claimed=0), dict(receipt, claimed=11), dict(receipt, claimed=True),
                      dict(receipt, schedule="bad"), dict(receipt, time=-1), dict(receipt, extra=1)):
            with self.assertRaises(ValueError):
                rules.validate_receipts({"history": [], "times": {}, "calendar": value})

    def test_calendar_failure_preserves_previous_live_receipt(self):
        self.config["calendar"] = self.calendar()
        self.save()
        self.call("login")
        rules.time.time.return_value += 86400
        before = json.loads(self.profile.read_bytes())
        live = {int(k): value for k, value in before["items"].items()}
        live[5] = before["gems"]
        with patch.object(rules, "_check_applied"), patch.object(rules, "refresh_items", return_value=live), \
                patch.object(rules, "_send_shop"), patch.object(rules, "_live_items", return_value={1001: 7}), \
                patch.object(rules, "install_items", side_effect=[RuntimeError("test rollback"), None]):
            with self.assertRaisesRegex(RuntimeError, "test rollback"):
                rules.handle(self.directory, self.dex, True, {"action": "login"}, adb="fake", serial="fake")
        self.assertEqual(json.loads(self.profile.read_bytes()), before)
        self.assertEqual(self.call("login")["gifts"][0]["amount"], 2)


if __name__ == "__main__":
    unittest.main()

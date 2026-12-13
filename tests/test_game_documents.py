"""Exercise game-only routing and plaintext extraction without opening any URLs."""

import asyncio
from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
APK = ROOT / "tologra-revival-v014.apk"
sys.path.insert(0, str(ROOT / "tools"))

from english_menu_pages import PlainText, localize_menu_pages, plain_text
from game_links import document, game_url, take_link
from local_purchase_notices import get_purchase_notice, purchase_notice_text

SITE = "https://www.cs.furyu.jp/toloveru-app/"
JAPANESE = r"[\u3040-\u30ff\u3400-\u9fff]"

ACTIVITY = """Display #0 (activities from top to bottom):
    * Hist #0: ActivityRecord{3db9373 u0 com.android.browser/.BrowserActivity t9}
        packageName=com.android.browser processName=com.android.browser
        launchedFromUid=10055 launchedFromPackage=jp.furyu.tologra userId=0
        Intent { act=android.intent.action.VIEW dat=http://www.cs.furyu.jp/toloveru-app/terms/ flg=0x10000000 cmp=com.android.browser/.BrowserActivity }
"""


class GameLinks(unittest.TestCase):
    def test_only_topmost_game_request(self):
        self.assertEqual(game_url(ACTIVITY), "http://www.cs.furyu.jp/toloveru-app/terms/")
        for other in (ACTIVITY.replace("jp.furyu.tologra", "jp.furyu.tologra.other"),
                      ACTIVITY.replace("http://", "file://"), ACTIVITY.replace("VIEW", "MAIN")):
            self.assertIsNone(game_url(other + ACTIVITY))
        self.assertIsNone(game_url("No activities"))

    def test_two_links_in_succession(self):
        with patch("game_links.subprocess.run") as run:
            run.return_value.returncode = 0
            for destination in ("terms", "privacypolicy", "contact"):
                run.return_value.stdout = ACTIVITY.replace("terms", destination).encode()
                self.assertTrue(take_link("adb", "emulator-5594").endswith("/" + destination + "/"))
                self.assertEqual(run.call_args.args[0],
                                 ["adb", "-s", "emulator-5594", "shell", "am", "force-stop", "com.android.browser"])
            run.reset_mock()
            run.return_value.stdout = ACTIVITY.replace("jp.furyu.tologra", "another").encode()
            self.assertIsNone(take_link("adb", "emulator-5594"))
            run.assert_called_once()

    def test_display_is_plain_text(self):
        html = PlainText()
        html.feed("<head><title>hidden</title></head><body><p>First &amp; second<br>Last</p>"
                  "<a href='https://invalid'>Words</a><script>alert()</script></body>")
        self.assertEqual(html.text(), "First & second\nLast\n\nWords")
        with tempfile.TemporaryDirectory() as state:
            page = document(Path(state), "https://foo.invalid/other?q=secret", "en")
            self.assertIn("foo.invalid", page["text"])
            self.assertNotIn("secret", page["text"])
            self.assertIn("missing", document(Path(state), SITE + "copyright", "en")["text"])
            self.assertIn("February 1, 2017", document(Path(state), SITE + "terms/", "en")["text"])
            self.assertIn("Google Play", document(Path(state), "market://details?id=anything", "en")["text"])

    def test_external_routes_are_local_and_distinguish_the_historical_service(self):
        routes = {
            SITE: "Original website",
            SITE + "contact/index.html": "cannot send a support request",
            "mailto:private@example.invalid": "Get help with this edition",
            "mailto:": "No email was sent",
            SITE + "terms/": "22. Language, law and courts",
            SITE + "privacypolicy/index.html": "Google Analytics",
            SITE + "privacy_policy_android.html": "ART DMP",
            "https://henkin.furyu-otome.jp/": "August 31",
            "https://test-henkin.furyu-otome.jp/": "paid gems",
            "https://play.google.com/store/apps/details": "Google Play",
            "https://toloveru-darkness-sg.com/web/html/redirect_store/redirectGooglePlay.html": "Google Play",
        }
        with tempfile.TemporaryDirectory() as state, patch("urllib.request.urlopen", side_effect=AssertionError):
            root = Path(state)
            for url, expected in routes.items():
                with self.subTest(url=url):
                    page = document(root, url + "?body=secret#hidden", "en")
                    self.assertIn(expected, page["text"])
                    self.assertNotRegex(str(page), JAPANESE + "|secret|private@example|#hidden|<script")
                    self.assertLess(len(json.dumps(page).encode()), 128 * 1024)
            self.assertNotIn("ART DMP", document(root, SITE + "privacypolicy/", "en")["text"])
            terms = document(root, SITE + "terms/", "en")["text"]
            self.assertEqual(list(map(int, re.findall(r"^(\d+)\. ", terms, re.M))), list(range(1, 23)))

    def test_shop_popups_match_both_html_variants(self):
        with tempfile.TemporaryDirectory() as state:
            for route, phrase in (("/legal", "Google Wallet"), ("/settlement", "August 31, 2018")):
                title, body = purchase_notice_text(route, "en")
                self.assertIn(phrase, body)
                self.assertIn("Historical summary", body)
                self.assertNotRegex(body, JAPANESE)
                for url in (SITE + route[1:] + "/", "https://toloveru-darkness-sg.com" + route):
                    self.assertEqual(document(Path(state), url, "en"), {"title": title, "text": body})
                for portal in (False, True):
                    html = get_purchase_notice(route, "en", portal=portal)
                    self.assertEqual(html.count(b"<h2>"), 3)
                    self.assertNotIn(b"<script", html)
                    self.assertIn(" ".join(body.split()), " ".join(plain_text(html).split()))
                self.assertRegex(plain_text(get_purchase_notice(route, "ja")), JAPANESE)

    @unittest.skipUnless(APK.is_file(), "Needs the supplied v014 archive")
    def test_verified_local_documents(self):
        with tempfile.TemporaryDirectory() as state, zipfile.ZipFile(APK) as archive:
            root = Path(state)
            source = root / "data/recovered-assets/message/msg_System.lzs"
            source.parent.mkdir(parents=True)
            source.write_bytes(archive.read("assets/message/msg_System.lzs"))
            for key, heading in (("terms", "利用規約"), ("privacypolicy", "プライバシー"),
                                 ("legal", "販売業者"), ("settlement", "資金決済法"),
                                 ("contact/index.html", "お問い合わせ"), ("copyright", "MessagePack")):
                self.assertIn(heading, document(root, SITE + key, "ja")["text"])
                page = document(root, SITE + key, "en")
                self.assertNotRegex(str(page), JAPANESE)
                self.assertNotIn("<style", page["text"])
                self.assertLess(len(page["text"].encode("utf-8")), 120000)
            credits = document(root, SITE + "copyright_android.html", "en")["text"]
            self.assertIn("Sound Effect Lab", credits)
            self.assertIn("FURUHASHI Sadayuki", credits)
            self.assertIn("Apache License, Version 2.0", credits)

    @unittest.skipUnless(APK.is_file(), "Needs the supplied v014 archive")
    def test_native_overlay_changes_only_the_two_android_menu_documents(self):
        from prepare_local_data import raw_archive
        from revival_english import _message_archive, _message_members

        with zipfile.ZipFile(APK) as archive:
            source = zipfile.Path(archive, "assets/message/msg_System.lzs")
            original = _message_archive(source)
            with self.assertRaises(ValueError):
                localize_menu_pages(source.read_bytes())
        # Exercise the actual HTML from the pinned APK without depending on an installed English cache.
        fixture = raw_archive(original)
        with patch("revival_connected_gacha_banner.RATE_SOURCE_SHA256", sha256(fixture).hexdigest()):
            updated = _message_members(localize_menu_pages(fixture))
        changed = {}
        for before, after in zip(original, updated, strict=True):
            self.assertEqual(before[:2], after[:2])
            if before != after:
                changed[before[0]] = plain_text(after[2])
                self.assertNotRegex(after[2].decode(), JAPANESE + "|<script|href=|src=")
                self.assertIn(b'lang="en"', after[2])
                if before[0] == "copyright_android.html":
                    self.assertEqual(plain_text(before[2]).partition("MessagePack")[2].strip(),
                                     plain_text(after[2]).partition("MessagePack")[2].strip())
        self.assertEqual(set(changed), {"copyright_android.html", "privacy_policy_android.html"})
        self.assertIn("ART DMP", changed["privacy_policy_android.html"])
        self.assertIn("Production Committee", changed["copyright_android.html"])

    def test_help_refreshes_only_the_english_guide_and_keeps_offline_binary(self):
        import msgpack
        from local_help import with_local_help
        from revival_catalog import MasterTable, RevivalCatalog
        from revival_offline_catalog import offline_help_binary

        # Changing the two articles used by the stock offline importer would invalidate its native digest.
        self.assertEqual(sha256(offline_help_binary()).hexdigest(),
                         "70860647f5159cde2fbea52f50f8928426fd1948b7ff9ebc43fca94879c64fb2")
        catalog = RevivalCatalog(msgpack.packb({"data": {"id": [1]}}),
                                 {1: MasterTable(1, "1234", 0, msgpack.packb({"data": {"data": []}}))})
        en = with_local_help(catalog, english=True, quest_reward_note=True)
        ja = with_local_help(catalog, english=False, quest_reward_note=True)
        self.assertEqual(en.tables[1], ja.tables[1])
        self.assertEqual(ja.tables[23].revision, "6235")
        self.assertGreater(int(en.tables[23].revision), int(ja.tables[23].revision))
        payload = msgpack.unpackb(en.tables[23].payload, raw=False)["data"]
        self.assertEqual(payload["last_date"], en.tables[23].revision)
        self.assertNotRegex(str(payload), JAPANESE + "|Usuarios e inventario")
        for phrase in ("one card", "another copy", "Gift Box"):
            self.assertIn(phrase, str(payload))

    @unittest.skipUnless(find_spec("websockets") and find_spec("grpc"), "Needs desktop bridge dependencies")
    def test_document_between_repeated_video_frames(self):
        from browser_local import LocalGame, Viewer
        from types import SimpleNamespace

        async def verify():
            viewer = Viewer()
            connection = SimpleNamespace()
            packets = []

            async def send(packet):
                packets.append(packet)

            connection.send = send
            game = SimpleNamespace(frame=b"V1", notice=None)
            writer = asyncio.create_task(LocalGame.write_frames(game, connection, viewer))
            try:
                for _ in range(2):
                    viewer.document = b"Lpage"
                    viewer.update.set()
                    await asyncio.sleep(0)
                self.assertEqual(packets, [b"Lpage", b"V1", b"Lpage"])
            finally:
                writer.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await writer

        asyncio.run(verify())

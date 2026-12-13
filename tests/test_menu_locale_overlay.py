"""English menu regression checks. Never open a live Android profile or download data."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))

import menu_locale_overlay as menu
from offline_launch_cache import english_fingerprint, ENGLISH_RELEASE
from prepare_local_data import raw_archive
from recover_revival_assets import PREFIX, ZIP_PREFIX
from revival_english import _message_members
import startup_packs


def members(data):
    return {name: content for name, _, content in _message_members(data)}


class MenuOverlayTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.state = Path(work.name).resolve()
        self.root = self.state / "localization"
        self.index = json.loads(menu.INDEX.read_text(encoding="utf-8"))

    def test_only_exact_duplicates_are_replaced(self):
        source = raw_archive([("btn_close.png", 4, b"jp"), ("title_menu.png", 4, b"custom"),
                              ("unrelated.png", 4, b"jp")])
        shared = {"btn_close.png": (b"jp", b"Close"), "title_menu.png": (b"jp", b"Menu")}
        result = menu.localize(self.state, "login/login.lzs", source, shared)
        self.assertEqual(len(result), len(source))
        self.assertEqual(members(result), {"btn_close.png": b"Close", "title_menu.png": b"custom",
                                           "unrelated.png": b"jp"})

    def test_unknown_input_is_preserved(self):
        file = self.root / "en/v80/login/login.lzs"
        file.parent.mkdir(parents=True)
        file.write_bytes(b"custom")
        with self.assertRaisesRegex(ValueError, "Unknown English"):
            menu.prepare(self.state, [file])
        self.assertEqual(file.read_bytes(), b"custom")
        self.assertFalse((self.root / "english-menu").exists())

    def test_first_run_sources_are_supported(self):
        files = startup_packs.read_index()["localization"]
        for relative, variants in self.index.items():
            self.assertIn(files["en/v80/" + relative][1], variants)
            for name, (_, digest) in files.items():
                if name.endswith("/" + relative) and name.startswith(("connected-", "offer-details/")):
                    self.assertIn(digest, variants)
            for digest in (*variants.keys(), *variants.values()):
                self.assertRegex(digest, "^[a-f0-9]{64}$")

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell only")
    def test_windows_language_switch(self):
        subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(Path(__file__).with_suffix(".ps1")), str(self.state)], check=True, timeout=15)

    def test_local_104_pack_and_real_stock_menu(self):
        apk = PROJECT / "tologra-revival-v014.apk"
        files = startup_packs.read_index()["tlr-104-english.bin"]["parts"]
        pack = PROJECT / "resources" / startup_packs.FOLDER
        if not apk.is_file() or not all((pack / item["file"]).is_file() for item in files):
            self.skipTest("Requires local English parts and the Revival APK")
        with patch.object(startup_packs, "download_source", return_value=("", None)):
            self.assertTrue(startup_packs.install(self.state, "english"))
        stock = self.state / "data/recovered-assets" / menu.COMMON
        stock.parent.mkdir(parents=True)
        with ZipFile(apk) as archive:
            stock.write_bytes(archive.read(ZIP_PREFIX + PREFIX + menu.COMMON))
        original = members(stock.read_bytes())["btn_close.png"]
        english = self.root / "en/v80"
        close = members((english / menu.COMMON).read_bytes())["btn_close.png"]
        self.assertNotEqual(original, close)
        sources = [english / name for name in self.index]
        sources += sorted((self.root / "connected-item-shop").glob("*/english-v80/menu/cycmn_data.lzs"))
        sources += [self.root / "connected-gacha-banner/v1/english-v80" / menu.GACHA,
                    self.root / "offer-details/v1" / menu.MESSAGES]
        menu.prepare(self.state, sources)
        for source in sources:
            relative = Path(*source.parts[-2:]).as_posix()
            before = source.read_bytes()
            expected = self.index[relative][sha256(before).hexdigest()]
            target = self.root / "english-menu/v1" / expected[:16] / relative
            result = target.read_bytes()
            self.assertEqual(sha256(result).hexdigest(), expected)
            old, new = members(before), members(result)
            self.assertEqual(list(old), list(new))
            if "btn_close.png" in new:
                self.assertEqual(new["btn_close.png"], close)
            changed = {name for name in old if old[name] != new[name]}
            if relative == menu.COMMON:
                self.assertEqual(changed, {"btn_cord.png"})
            elif relative == menu.GACHA:
                self.assertEqual(changed, {"btn_once.png", "btn_redraw.png"})
            elif relative == menu.MESSAGES:
                self.assertEqual(changed, {"copyright_android.html", "privacy_policy_android.html"})
            else:
                self.assertTrue(changed)
                self.assertTrue(all(name.startswith(("title_", "btn_")) for name in changed))
        self.assertEqual(english_fingerprint(self.root), ENGLISH_RELEASE)
        self.assertEqual(members(stock.read_bytes())["btn_close.png"], original)

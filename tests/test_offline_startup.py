"""Exercise the launcher cache with small synthetic assets and no installed game."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import offline_launch_cache as cache
import recover_revival_assets as recovery
import connected_registration_date as connected


class OfflineStartupTests(unittest.TestCase):
    def setUp(self):
        state = tempfile.TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.state = Path(state.name).resolve()
        root = self.state / "localization"
        self.files = {}
        for name in (
            "release/retake-stats-v1/shop-entry-v8/stock/libspsys.so",
            "release/retake-stats-v1/shop-entry-v8/english/libspsys.so",
            "en/v80/catalog.json", "en/v80/native/offline/libspsys.so", "en/v80/adv/Plot.lzs",
            "en/v80/offline/built_in/title.lzs", "stock/offline/built_in/title.lzs",
            "stock/built_in/built_in.lzs", "stock/native/offline/libspsys.so",
            "offline-catalog/v24/english/libktsys.so", "offline-catalog/v24/stock/libktsys.so",
            "offline-catalog/v24/cache-v2/english/libktsys.so", "offline-catalog/v24/cache-v2/stock/libktsys.so",
            "offline-catalog/v24/english/english-master-v19/01.bin",
            "offline-quest-previews/v2/quest-previews-v1/quest_1_001.png",
        ):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"test")
            self.files[name] = path
        sha = hashlib.sha256(b"test").hexdigest()
        self.enterContext(patch.dict(cache.GAMEPLAY, {(True, False): ("release", sha, sha)}))
        self.enterContext(patch.object(cache, "STOCK_CATALOG", sha))
        self.enterContext(patch.object(cache, "ENGLISH_RELEASE", cache.english_fingerprint(root)))

    def ready(self, english=True, **options):
        return cache.prepared(self.state, english=english, animate_home=True, include_training_events=False, **options)

    def test_native_shop_upgrade_reuses_only_verified_assets(self):
        def status():
            return cache.cache_status(self.state, english=True, animate_home=True, include_training_events=False)

        self.assertEqual(status(), "ready")
        self.files["release/retake-stats-v1/shop-entry-v8/english/libspsys.so"].unlink()
        self.assertEqual(status(), "gameplay")
        self.files["en/v80/catalog.json"].write_bytes(b"modified")
        self.assertEqual(status(), "prepare")

    def test_incomplete_or_modified_release_requires_preparation(self):
        self.assertTrue(self.ready())
        for name, file in self.files.items():
            with self.subTest(name):
                file.write_bytes(b"edit")
                self.assertFalse(self.ready())
                file.unlink()
                self.assertFalse(self.ready())
                file.write_bytes(b"test")

    def test_language_and_event_variants_do_not_share_releases(self):
        self.files["en/v80/adv/Plot.lzs"].unlink()
        self.assertTrue(self.ready(english=False))
        self.assertFalse(self.ready())
        self.assertFalse(cache.prepared(self.state, english=False, animate_home=True, include_training_events=True))

    def test_missing_resource_invokes_normal_recovery(self):
        with patch("recover_revival_assets.resource_records", return_value={"menu/test.lzs": (4, "")}):
            self.assertFalse(self.ready(check_resources=True))
            file = self.state / "data/recovered-assets/menu/test.lzs"
            file.parent.mkdir(parents=True)
            file.write_bytes(b"test")
            self.assertTrue(self.ready(check_resources=True))
            file.write_bytes(b"")
            self.assertFalse(self.ready(check_resources=True))

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell only")
    def test_adb_root_transport_and_archive_probes(self):
        subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                        str(Path(__file__).with_suffix(".ps1"))], check=True, timeout=15)


class ConnectedStartupTests(unittest.TestCase):
    def test_receipt_reuses_only_files_verified_against_pinned_manifest(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder).resolve()
            path = state / "data/recovered-assets/menu/test.lzs"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"test")
            records = {"menu/test.lzs": (4, hashlib.sha256(b"test").hexdigest())}
            receipt = state / "data/.verified-resources-v1"
            with (patch.object(recovery, "resource_records", return_value=records),
                  patch.object(recovery.hashlib, "file_digest", wraps=hashlib.file_digest) as hashed):
                self.assertIsNotNone(recovery.verify_complete_resources(state))
                self.assertIsNotNone(recovery.verify_complete_resources(state))
                self.assertEqual(hashed.call_count, 1)
                receipt.write_bytes(b"bad")
                self.assertIsNotNone(recovery.verify_complete_resources(state))
                self.assertEqual(hashed.call_count, 2)
                original = path.stat()
                path.write_bytes(b"edit")
                os.utime(path, ns=(original.st_atime_ns, original.st_mtime_ns))
                self.assertIsNone(recovery.verify_complete_resources(state))
                self.assertEqual(hashed.call_count, 3)
                path.unlink()
                self.assertIsNone(recovery.verify_complete_resources(state))

    def test_zero_row_catalog_still_writes_hash_and_count(self):
        # Native export test: zero rows go to the common serializer, a
        # nonempty array still has to have a valid data pointer.
        original = bytearray(0xAC02D)
        original[0xAC019:] = bytes.fromhex("837f20000f84bb000000837f28000f84b1000000")
        patched = connected._serialize_empty_masters(bytes(original))
        self.assertEqual(patched[:0xAC01F], original[:0xAC01F])
        self.assertEqual(0xAC023 + int.from_bytes(patched[0xAC01F:0xAC023], "little"), 0xAC02D)
        self.assertEqual(patched[0xAC023:], original[0xAC023:])
        with self.assertRaises(ValueError):
            connected._serialize_empty_masters(patched)

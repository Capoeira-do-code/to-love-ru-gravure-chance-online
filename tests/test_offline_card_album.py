"""Replay offline album reads and clean shutdowns without touching a device."""
import base64
from contextlib import closing, redirect_stderr
from copy import deepcopy
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import msgpack
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
APK = ROOT / "tologra-revival-v014.apk"
sys.path.insert(0, str(ROOT / "tools"))
import offline_collection as offline
import offline_profile


def image(slot):
    buffer = BytesIO()
    Image.new("RGB", (8, 16), (20 * slot, 30, 50)).save(buffer, "JPEG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def card(uid):
    return dict(u_id=uid, costume_id=40410100, pose_id=4001, expression_id=4002,
                accessory_id=3, background_id=7, picture_create_time=1000 + uid, picture_id=0)


def rows(*cards):
    sql = next(line.split('"')[1] for line in offline._READ.splitlines()
               if line.startswith("query cards cards "))
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as db:
        db.execute("CREATE TABLE cards(id INTEGER PRIMARY KEY, record BLOB)")
        db.executemany("INSERT INTO cards(record) VALUES(?)", [(msgpack.packb(c),) for c in cards])
        payload = "".join("|".join(map(str, row)) + "\n" for stmt in sql.split(";") if stmt.strip()
                          for row in db.execute(stmt))
    return (payload + "CARD_END\n").encode("ascii")


class AlbumTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.cache = self.root / "collection-snapshot.json"

    def stop(self, snapshot, shots=None):
        def read(adb, serial, slots, budget):
            return {str(i): shots[i] for i in slots if shots and i in shots}

        with patch.object(offline, "_device", return_value=deepcopy(snapshot)), \
                patch.object(offline, "_images", side_effect=read):
            offline.capture_collection("test", "test", self.root)
        return offline._cached(self.root)

    def test_initial_zero_ids_legacy_inline_survive_refresh_and_two_empty_photo_caches(self):
        cards = [card(i) for i in (5, 1, 4, 3, 2)]
        photos = {str(i): image(i) for i in range(1, 6)}
        self.cache.write_text(json.dumps(dict(cards=cards, images=[5, 4, 3, 2, 1], pictures=photos)))
        old = offline._cached(self.root)
        self.assertEqual(offline._index(old), {i: i for i in range(1, 6)})
        for uid in range(1, 6):
            self.assertEqual(offline.photo(old, uid)["data"], photos[str(uid)])
        updated = [dict(c, level=23, favorite=True, picture_update_time=c["picture_create_time"],
                        pose_play_time=5.5) for c in cards]
        device = dict(cards=updated, images=[], cardsRead=True)
        before = self.cache.read_bytes()
        with patch.object(offline, "_device", return_value=device):
            snapshot, live = offline._read_collection(self.root, "test", "test")
            self.assertTrue(live)
            self.assertEqual(offline.photo(snapshot, 2, "test", "test")["data"], photos["2"])
            self.assertEqual(before, self.cache.read_bytes())
        for _ in range(2):
            current = self.stop(device)
            self.assertNotIn("pictures", current)
            self.assertNotIn("cardPictures", current)
            for uid, data in photos.items():
                self.assertEqual(current["cardPhotos"][uid], sha256(base64.b64decode(data)).hexdigest())
                self.assertEqual(offline.photo(current, int(uid))["data"], data)

    def test_sale_retake_and_changes_in_camera_dont_inherit_old_jpegs(self):
        original = [dict(card(i), pose_play_time=44.5) for i in range(1, 6)]
        self.stop(dict(cards=original, images=list(range(1, 6))), {i: image(i) for i in range(1, 6)})
        updated = [dict(original[0], picture_update_time=2020),
                   dict(original[1], pose_play_time=45.0),
                   dict(original[2], costume_id=20023100),
                   dict(original[3], level=15, experience=50)]
        current = self.stop(dict(cards=updated, images=[]))
        self.assertEqual(offline.photo(current, 4)["data"], image(4))
        for uid in (1, 2, 3, 5):
            with self.assertRaises(ValueError):
                offline.photo(current, uid)
        self.assertEqual(len(list((self.root / "collection-photos").glob("*.jpg"))), 1)

    def test_known_native_links_override_order_and_uncertain_slots_stay_unassigned(self):
        cards = [dict(card(1), picture_id=2), dict(card(2), picture_id=1)]
        first = self.stop(dict(cards=cards, images=[1, 2]), {1: image(1), 2: image(2)})
        self.assertEqual(offline.photo(first, 1)["data"], image(2))
        self.assertEqual(offline.photo(first, 2)["data"], image(1))
        next_save = self.stop(dict(cards=[card(2), card(8)], images=[1, 2]), {1: image(1), 2: image(3)})
        self.assertEqual(offline.photo(next_save, 2)["data"], image(1))
        with self.assertRaises(ValueError):
            offline.photo(next_save, 8)
        self.assertEqual(offline._index(next_save), {-1: 1, -2: 2})

    def test_live_thumbnail_lost_during_stop_falls_back_only_for_matching_take(self):
        device = dict(cards=[card(1)], images=[1])
        self.stop(device, {1: image(1)})
        with patch.object(offline, "_device", return_value=device), \
                patch.object(offline, "_images", side_effect=RuntimeError("emulator closed")):
            snapshot, live = offline._read_collection(self.root, "test", "test")
            self.assertTrue(live)
            self.assertEqual(offline.photo(snapshot, 1, "test", "test")["data"], image(1))
            snapshot["cards"][0]["picture_update_time"] = 2211
            with self.assertRaises(ValueError):
                offline.photo(snapshot, 1, "test", "test")

    def test_failed_card_table_preserves_snapshot_and_real_empty_table_clears_it(self):
        self.stop(dict(cards=[card(1)], images=[1]), {1: image(1)})
        before = self.cache.read_bytes()
        missing = offline._parse(b"CARD_END\n")
        with self.assertRaisesRegex(ValueError, "database unavailable"):
            self.stop(missing)
        with patch.object(offline, "_device", return_value=missing):
            snapshot, live = offline._read_collection(self.root, "test", "test")
            self.assertFalse(live)
            self.assertEqual(offline.photo(snapshot, 1)["data"], image(1))
        with patch.object(offline, "_device", side_effect=RuntimeError("emulator closed")):
            snapshot, live = offline._read_collection(self.root, "test", "test")
            self.assertFalse(live)
            self.assertEqual(offline.photo(snapshot, 1)["data"], image(1))
        self.assertEqual(before, self.cache.read_bytes())
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            offline._parse(rows(card(1), card(2)).replace(b"CARD_COUNT|2", b"CARD_COUNT|3"))
        with self.assertRaisesRegex(ValueError, "Invalid"):
            offline._parse(rows(card(1), card(1)))
        cleared = self.stop(offline._parse(rows()))
        self.assertFalse(cleared["cards"])
        self.assertFalse(list((self.root / "collection-photos").glob("*.jpg")))

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_only_exact_skip_tutorial_starter_can_recover_legacy_camera(self):
        from local_profile import CARD_LIST
        from revival_catalog import RevivalDex
        from revival_profile_data import load_revival_profile_data

        with ZipFile(APK) as archive:
            dex = RevivalDex(archive.read("classes.dex"))
        starter = load_revival_profile_data(dex)[CARD_LIST]["data"]["data"][0]
        old = {k: starter[k] for k in offline._CARD_FIELDS if k not in ("picture_update_time", "mepati_trig")}
        other = dict(old, u_id=8)
        album = offline.offline_collection(self.root, APK, False, dict(cards=[old, other]))
        scenes = {row["id"]: row["scene"] for row in album["gallery"]}
        self.assertEqual(scenes[1]["pose_play_time"], starter["pose_play_time"])
        self.assertEqual(scenes[1]["camera_pos_x"], starter["camera_pos_x"])
        self.assertNotIn("pose_play_time", scenes[8])
        self.assertNotIn("camera_pos_x", scenes[8])

    def test_gallery_capture_is_independent_of_progress_read(self):
        with patch.object(sys, "argv", ["profile", "capture", "--directory", str(self.root)]), \
                patch.object(offline_profile, "capture", side_effect=ValueError("no quest table")), \
                patch.object(offline, "capture_collection") as album, redirect_stderr(StringIO()), \
                self.assertRaises(SystemExit) as failure:
            offline_profile.main()
        self.assertEqual(failure.exception.code, 1)
        album.assert_called_once_with(None, None, self.root)

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_missing_jpeg_still_returns_saved_pose_camera_and_master_models(self):
        native = dict(card(8), picture_update_time=2010, pose_play_time=73.25, pose_play_pos_x=-0.1,
                      pose_play_rot_y=16.5, camera_pos_y=12.52, camera_target_y=9.04,
                      face_target_z=24.26, eye_target_x=15.51, mepati_anim=0.25, mepati_trig=1,
                      camera_target_x=float("nan"), eye_target_y=float("inf"), unrelated="private")
        captured = self.stop(offline._parse(rows(native)))
        self.assertNotIn("unrelated", captured["cards"][0])
        result = offline.offline_collection(self.root, APK, True, captured)
        self.assertFalse(result["cachedPhotos"])
        for section in ("gallery", "cards"):
            row, = result[section]
            self.assertFalse(row["hasPhoto"])
            scene = row["scene"]
            for key in ("pose_play_time", "pose_play_pos_x", "pose_play_rot_y", "camera_pos_y",
                        "camera_target_y", "face_target_z", "eye_target_x", "mepati_anim", "mepati_trig",
                        "picture_update_time", "costume_id", "pose_id", "accessory_id", "background_id"):
                self.assertEqual(scene[key], native[key])
            self.assertFalse({"camera_target_x", "eye_target_y", "unrelated"} & scene.keys())
            self.assertEqual((scene["character_id"], scene["costume_model"], scene["costume_color"],
                              scene["motion"], scene["expression_motion"]), (4, 101, 0, 1001, 1))
        gear = {(row["kind"], row["id"]): row for row in result["equipment"]}
        self.assertEqual(gear[1, 40410100]["model"], 101)
        self.assertEqual(gear[1, 40710101]["color"], 1)
        self.assertEqual(gear[3, 4001]["motion"], 1001)
        self.assertEqual(gear[5, 7]["model"], scene["background_model"])
        self.assertEqual(gear[6, 3]["model"], scene["accessory_model"])
        self.assertEqual(gear[6, 3]["equipPoint"], scene["equip_point"])
        json.dumps(result, allow_nan=False)


if __name__ == "__main__":
    unittest.main()

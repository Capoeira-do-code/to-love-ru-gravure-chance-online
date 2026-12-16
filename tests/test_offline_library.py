"""Use the provided package and isolated save directories, never a device."""
from base64 import b64encode
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
APK = ROOT / "tologra-revival-v014.apk"
sys.path.insert(0, str(ROOT / "tools"))
import offline_collection as offline
from local_quest import quest_fixtures
from offline_library import _actors, _available, _backgrounds, _grants, _portraits, _saved_stages, _scenes, library
from revival_catalog import RevivalDex


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def test_silent_characters_and_two_positions_are_scripted_independently(self):
        fields = [b""] * 11
        fields[3:7] = [struct.pack("<i", 2005), struct.pack("<h", 0), struct.pack("<i", 3005), struct.pack("<h", 2)]
        self.assertEqual(_actors(fields, 0), [{"code": 2005, "slot": 0}, {"code": 3005, "slot": 2}])
        fields[3] = struct.pack("<i", -1)
        self.assertEqual(_actors(fields, 0), [{"code": 3005, "slot": 2}])
        fields[5] = struct.pack("<i", 0)
        self.assertEqual(_actors(fields, 0), [])

    def test_invalid_reader_files_are_never_overwritten(self):
        path = self.root / "story-unlocks.json"
        for raw in ('[true]', '["1100001"]', '{"unlocked":true}', '[9999999]', ' ' * 4097, 'not json'):
            path.write_text(raw)
            with self.assertRaises(ValueError):
                _grants(self.root, {1100001})
            self.assertEqual(path.read_text(), raw)

    def test_newest_successful_progress_read_wins(self):
        import os
        profile = self.root / "profile-snapshot.json"
        profile.write_text('{"clearedStages":[1100001]}')
        album = self.root / "collection-snapshot.json"
        album.write_text('{"stages":{"1100001":0,"1100100":1}}')
        os.utime(profile, (100, 100))
        self.assertEqual(_saved_stages(self.root), {"1100001":0,"1100100":1})
        os.utime(album, (90, 90))
        self.assertEqual(_saved_stages(self.root), [1100001])

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_starting_save_and_pending_unlock_only_offer_introduction(self):
        data = library(self.root, APK, True)
        self.assertEqual(data["totalScenes"], 91)
        self.assertEqual([s["id"] for s in data["scenes"]], [1100001])
        self.assertEqual(len(data["lockedScenes"]), 90)
        self.assertTrue(all(s["locked"] and "lines" not in s for s in data["lockedScenes"]))
        self.assertTrue(all(s["cover"] in data["backgrounds"] for s in data["scenes"] + data["lockedScenes"]))
        self.assertFalse(any(self.root.iterdir()))
        (self.root / "profile-settings.json").write_text('{"unlockAll":true}')
        data = library(self.root, APK, False)
        self.assertEqual([s["id"] for s in data["scenes"]], [1100001])

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_unlocked_stories_respect_stage_ids_and_zero_win_grants(self):
        (self.root / "collection-snapshot.json").write_text('{"stages":{"1100001":0,"1100100":0}}')
        data = library(self.root, APK, True)
        scenes = {s["id"]: s for s in data["scenes"]}
        self.assertTrue(scenes[1100001]["completed"])
        self.assertFalse(scenes[1101001]["completed"])
        self.assertNotIn(1101002, scenes)
        self.assertEqual(len([s for s in scenes.values() if s["category"] == 5]), 14)
        self.assertNotIn(5001002, scenes)
        (self.root / "profile-snapshot.json").write_text('{"clearedStages":[1107002,5001200]}')
        data = library(self.root, APK, True)
        self.assertEqual({s["id"] for s in data["scenes"]}, {1100001,1107002,1201001,2108001,5001002})
        live = library(self.root, APK, True, stages={"1101300":0,"1102002":False,"9999999":1})
        self.assertEqual([s["id"] for s in live["scenes"]], [1100001,1101002])

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_unlock_is_reader_only_and_survives_language_change(self):
        before = {"profile-settings.json": '{"level":10}', "profile-snapshot.json": '{"clearedStages":[]}',
                  "collection-snapshot.json": '{"stages":{}}'}
        for name, body in before.items():
            (self.root / name).write_text(body)
        with self.assertRaisesRegex(ValueError, "Unlock this episode"):
            library(self.root, APK, True, episode=1103001)
        with self.assertRaisesRegex(ValueError, "Unknown story"):
            library(self.root, APK, True, episode=9999999, unlock=True)
        path = self.root / "story-unlocks.json"
        self.assertFalse(path.exists())
        with patch("offline_library._portraits", side_effect=ValueError("Invalid portrait")):
            with self.assertRaisesRegex(ValueError, "Invalid portrait"):
                library(self.root, APK, True, episode=1103001, unlock=True)
        self.assertFalse(path.exists())
        opened = library(self.root, APK, True, episode=1103001, unlock=True)
        self.assertEqual(json.loads(path.read_bytes()), [1103001])
        self.assertFalse(opened["scenes"][0]["completed"])
        self.assertEqual(opened["scenes"][0]["lines"][5]["actors"], [{"code": 2005, "slot": 0}, {"code": 3005, "slot": 2}])
        self.assertTrue(opened["figures"][2005]["eye"]["src"].endswith("_e_eye.png"))
        self.assertTrue(opened["figures"][2005]["mouth"]["src"].endswith("_e_mouth.png"))
        reopened = library(self.root, APK, False, episode=1103001, stages={})
        self.assertEqual(reopened["figures"], opened["figures"])
        library(self.root, APK, True, episode=1103001, unlock=True)
        self.assertEqual(json.loads(path.read_bytes()), [1103001])
        shelf = library(self.root, APK, True)
        self.assertEqual([s["id"] for s in shelf["scenes"]], [1100001, 1103001])
        self.assertTrue(any(s["id"] == 1103002 for s in shelf["lockedScenes"]))
        for name, body in before.items():
            self.assertEqual((self.root / name).read_text(), body)

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_episode_13_epilogue_faces_use_portrait_pixels(self):
        data = library(self.root, APK, True, stages={"1206002": 0}, episode=1206002)
        line = data["scenes"][0]["lines"][2]
        self.assertEqual(line["actors"], [{"code": 5004, "slot": 0}, {"code": 4001, "slot": 2}])
        # These positions match the hair and cheek outlines in the original
        # 640 x 830 portraits. Applying the stage offset again shifts the
        # face up 59 pixels, exposing the eyes and mouth underneath.
        for code, top in ((5004, 205), (4001, 208)):
            frame = data["figures"][code]
            for name, y, h in (("eye", top, 104), ("mouth", top + 104, 44)):
                part = frame[name]
                self.assertEqual((part["left"], part["top"], part["width"], part["height"]),
                                 (246 / 640, y / 830, 144 / 640, h / 830))

    @unittest.skipUnless(APK.exists(), "requires Revival v014")
    def test_full_progress_and_localized_episodes(self):
        with ZipFile(APK) as package:
            stages = quest_fixtures(RevivalDex(package.read("classes.dex")))["plans"]
        self.assertEqual(len(stages), 304)
        cleared = {key:0 for key in stages}
        self.assertEqual(len(_available(stages, cleared)[0]), 91)
        for english in (False, True):
            data = library(self.root / "offline-device", APK, english, stages=cleared)
            self.assertEqual(len(data["scenes"]), 91)
            self.assertTrue(all(s["completed"] for s in data["scenes"]))
            self.assertEqual(data["lockedScenes"], [])
            self.assertEqual(sum(s["lineCount"] for s in data["scenes"]), 1695)
            self.assertFalse(data["portraits"])
            with ZipFile(APK) as package:
                scenes = list(_scenes(package, english, {}, _available(stages, cleared)[0]))
            self.assertEqual(sum(len(s["lines"]) for s in scenes), 1695)
            for scene in scenes:
                for line in scene["lines"]:
                    self.assertNotEqual(line["text"].strip(), "END")
                    if english:
                        self.assertNotRegex(line["text"], "[ぁ-ヿ一-龯]")
            self.assertEqual(scenes[1]["lines"][1]["speaker"], "Momo" if english else "モモ")
        # Inspect packaged references only. No character art is rendered.
        with ZipFile(APK) as package:
            required = {line["background"] for scene in scenes for line in scene["lines"]}
            self.assertEqual(set(_backgrounds(package, required)), required)
            for scene in scenes:
                portraits, figures = _portraits(package, scene)
                self.assertEqual(set(figures), {a["code"] for line in scene["lines"] for a in line["actors"]})
                for code, frame in figures.items():
                    self.assertTrue(portraits[frame["base"]].startswith("iVBOR"))
                    if code >= 100000:
                        continue
                    eye, mouth = frame["eye"], frame["mouth"]
                    self.assertEqual(eye["left"], mouth["left"])
                    self.assertAlmostEqual(eye["top"] + eye["height"], mouth["top"])
                    for part in (frame["eye"], frame["mouth"]):
                        self.assertTrue(portraits[part["src"]].startswith("iVBOR"))
                        for key, size in (("left", 640), ("top", 830)):
                            value = part[key] * size
                            self.assertAlmostEqual(value, round(value))
                        self.assertAlmostEqual(part["height"] * 830, part["crop"])
                        self.assertAlmostEqual(part["width"] * 640, 144)
                        self.assertGreater(part["width"], 0)
                        self.assertGreater(part["height"], 0)
                        self.assertLessEqual(part["left"] + part["width"], 1)
                        self.assertLessEqual(part["top"] + part["height"], 1)
                        self.assertLess(part["offset"] + part["crop"], part["sourceHeight"])
                if scene["id"] == 1100001:
                    self.assertEqual(figures[2017]["eye"]["offset"], 1)
                    self.assertEqual(figures[2018]["eye"]["offset"], 213)
                    self.assertEqual(figures[2017]["eye"]["src"], figures[2018]["eye"]["src"])
                    self.assertNotEqual(figures[2001]["base"], figures[2017]["base"])
        self.assertFalse(any(self.root.iterdir()))

    def test_batched_photos_recovery_and_reused_slot(self):
        photo = BytesIO()
        Image.new("RGB", (16,32), "navy").save(photo, "JPEG")
        raw = b64encode(photo.getvalue()).decode()
        cards = [dict(u_id=i+100, costume_id=20023100, picture_id=i, picture_create_time=55) for i in range(1,34)]
        def capture(*args):
            return dict(images=list(range(1,34)), cards=cards, leader=101)
        with patch.object(offline, "_device", side_effect=capture), patch.object(
            offline, "_images", side_effect=lambda a,s,slots,b: {str(i): raw for i in slots}
        ) as images:
            offline.capture_collection(None, None, self.root)
            self.assertEqual(images.call_count, 2)
            snapshot = offline._cached(self.root)
            self.assertEqual(offline.photo(snapshot, 101)["data"], raw)
            self.assertEqual(offline.photo(snapshot, 133)["data"], raw)
            file = next((self.root / "collection-photos").glob("*.jpg"))
            file.write_bytes(bytes(file.stat().st_size))
            with self.assertRaises(ValueError):
                offline.photo(snapshot, 101)
            offline.capture_collection(None, None, self.root)
            self.assertEqual(offline.photo(snapshot, 101)["data"], raw)
            cards[0]["picture_create_time"] += 1
            images.side_effect = RuntimeError("interrupted read")
            offline.capture_collection(None, None, self.root)
            newer = offline._cached(self.root)
            with self.assertRaises(ValueError):
                offline.photo(newer, 101)
            self.assertEqual(offline.photo(newer, 102)["data"], raw)
            self.assertNotIn(raw, json.dumps(newer))


if __name__ == "__main__":
    unittest.main()

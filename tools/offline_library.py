"""Read the offline visual novel from Revival v014.

No player database, network, model download or running emulator is required.
The Club receives only dialogue and existing, named art from the local package.
"""
import base64
import json
import re
import struct
from zipfile import ZipFile

import revival_english as en
from local_quest import quest_fixtures
from offline_profile import _load, _offline_shop_lock, MEASURED
from prepare_local_data import write_file
from revival_catalog import RevivalDex


_SPEAKERS = {name: key for key, name in enumerate(("ララ", "モモ", "ナナ", "ヤミ", "メア", "春菜", "古手川", "美柑"), 1)}
_NAMES = {name: en._CHARACTER_NAMES[key - 1] for name, key in _SPEAKERS.items()}
_NAMES.update({"御門": "Mikado", "ヤドリン神": "Yadorin God", "ヤドリン星人A": "Yadorin Alien A",
               "ヤドリン星人B": "Yadorin Alien B", "？？？": "???", **en._STORY_LABELS})
_ROOT = "assets/offline/dl/res/assets/"
_GRANTS = "story-unlocks.json"


def _archive(package, path):
    entry = package.getinfo(_ROOT + path + ".lzs")
    if not 4 <= entry.file_size <= 12 * 1024 * 1024:
        raise ValueError("Invalid story resource size.")
    raw = package.read(entry)
    if (struct.unpack_from("<I", raw)[0] & 0x7fffffff) > 16 * 1024 * 1024:
        raise ValueError("Invalid story resource size.")
    return {name: data for name, _, data in en._message_members(raw)}


def _reviewed():
    # Match the game's context-specific corrections even before first launch.
    return {**en.PLOT_LINE_TRANSLATIONS, **en.EARLY_STORY_TRANSLATIONS, **en.CHAPTER_TRANSLATIONS,
            **en.FOLLOWING_CHAPTER_TRANSLATIONS, **en.CHAPTER_TWO_TRANSLATIONS, **en.LATE_CHAPTER_TWO_TRANSLATIONS,
            **en.LATE_CHAPTER_THREE_TRANSLATIONS, **en.SIDE_STORY_TRANSLATIONS, **en.FIRST_EVENT_STORY_TRANSLATIONS,
            **en.LATER_EVENT_STORY_TRANSLATIONS, **en.FINAL_EVENT_STORY_TRANSLATIONS}


def _title(text):
    if match := en._STORY_EPISODE_TITLE.fullmatch(text):
        return "Episode %d %s" % (int(match[1]), "Prologue" if match[2] == "プロローグ" else "Epilogue")
    title, _, phase = text.replace("　", " ").replace("\n", " ").rpartition(" ")
    if title in ("ホワイトデー", "メイド・イン・美柑") and phase in en._STORY_EVENT_PHASES:
        return ("White Day" if title == "ホワイトデー" else "Maid in Mikan") + " · " + en._STORY_EVENT_PHASES[phase]
    if title in en._STORY_EPILOGUES and phase in en._STORY_EVENT_PHASES:
        return en._STORY_EPILOGUES[title] + " · " + en._STORY_EVENT_PHASES[phase]
    return _NAMES.get(text, text)


def _saved_stages(directory):
    # The profile capture is written even when the larger photo cache fails.
    # A pending editor choice is not a completed stage.
    from offline_collection import _cached, _CACHE
    profile, album = directory / MEASURED, directory / _CACHE
    measured = _load(profile, {})
    if "clearedStages" in measured and (not album.exists() or profile.stat().st_mtime_ns >= album.stat().st_mtime_ns):
        return measured["clearedStages"]
    return _cached(directory).get("stages", measured.get("clearedStages", {}))


def _available(plans, stages):
    # A skipped battle has zero victories but is still a cleared stage. Match
    # the native immediate prerequisite, including the target of an Open story
    # grant. Seasonal prologues have no stage dependency after the tutorial.
    if isinstance(stages, dict):
        cleared = {int(k) for k, n in stages.items() if isinstance(k, str) and k in plans and type(n) is int and n >= 0}
    elif isinstance(stages, list):
        cleared = {k for k in stages if type(k) is int and str(k) in plans}
    else:
        raise ValueError("Invalid offline story progress.")
    stories = {p["adv_id"]: p for p in plans.values() if p["kind"] == "story"}
    ready = {}
    for scene, plan in stories.items():
        complete = plan["stage_id"] in cleared
        required = plan["prerequisite"] or (1100100 if plan["category_id"] == 5 else 0)
        if complete or not required or required in cleared:
            ready[scene] = dict(category=plan["category_id"], completed=complete)
    return ready, len(stories)


def _grants(directory, stories):
    path = directory / _GRANTS
    if path.is_symlink() or (path.exists() and path.stat().st_size > 4096):
        raise ValueError("Invalid story unlocks file.")
    if not path.exists():
        return set()
    ids = json.loads(path.read_bytes())
    if not isinstance(ids, list) or len(ids) > len(stories) or any(type(i) is not int or i not in stories for i in ids):
        raise ValueError("Invalid story unlocks file.")
    return set(ids)


def _grant(directory, stories, episode):
    # Serialize read-modify-write with other local edits. No stage, inventory,
    # profile settings or game snapshot is written by the reader.
    with _offline_shop_lock(directory):
        ids = _grants(directory, stories)
        if episode not in ids:
            ids.add(episode)
            write_file(directory / _GRANTS, json.dumps(sorted(ids)).encode("ascii"), preserve=False)


def _actors(entries, i):
    # The two portrait codes and their screen slots belong to the line, not
    # the speaker. A silent listener can stay visible or change expression.
    result = []
    for offset in (3, 5):
        code = struct.unpack_from("<i", entries[i + offset])[0]
        slot = struct.unpack_from("<h", entries[i + offset + 1])[0]
        if code > 0 and slot in (0, 1, 2):
            result.append(dict(code=code, slot=slot))
    return result


def _scenes(package, english, translated, available):
    reviewed = _reviewed() if english else {}
    for name, data in sorted(_archive(package, "adv/Plot").items()):
        match = re.fullmatch(r"Plotmsg_([0-9]{7})\.bin", name)
        if not match or int(match[1]) not in available:
            continue
        entries = en._story_entries(data)
        local = en._story_entries(translated[name]) if name in translated else None
        title = en._story_display_text(entries[10])
        lines = []
        for i in range(0, len(entries), 11):
            text = en._story_display_text(entries[i]).strip()
            if text == "END" or text.startswith("ダミーメッセージ"):
                break
            speaker = en._story_display_text(entries[i + 1]).strip()
            character = _SPEAKERS.get(speaker, 0)
            # Background index is zero based. Keep the saved framing changes
            # for a conversation even when the visible speaker stays the same.
            background = struct.unpack_from("<H", entries[i + 8], 4)[0] + 1
            if local:
                speaker = en._story_display_text(local[i + 1]).strip()
                text = en._story_display_text(local[i]).strip()
            elif english:
                text = reviewed.get(name, {}).get(i, _NAMES.get(text, text))
                speaker = _NAMES.get(speaker, "??? " if speaker.startswith("？？？_") else speaker)
            if text and text != "-":
                lines.append(dict(text=text, speaker="" if speaker in ("_", "-") else speaker,
                                  character=character, background=background, actors=_actors(entries, i)))
        if lines:
            if local:
                title = en._story_display_text(local[10])
            elif english:
                title = _title(title)
            scene = int(match[1])
            yield dict(id=scene, title=" · ".join(title.splitlines()), lines=lines, **available[scene])


def _portrait_tables(package):
    # Revival v014 stores two read-only art tables in its x86 library. The
    # 24-byte records map script codes to portrait filenames, including
    # irregular expression variants which cannot be inferred by division.
    entry = package.getinfo("lib/x86/libspsys.so")
    if entry.file_size != 4_408_564:
        raise ValueError("Unsupported story portrait data.")
    data = package.read(entry)
    start = data.find(struct.pack("<4I", 1001, 4, 1, 1))
    layout = data.find(b"LalaBase\0")
    if start < 0 or layout < 0 or layout + 9 * 7 * 308 > len(data):
        raise ValueError("Missing story portrait data.")
    codes = {}
    for pos in range(start, len(data) - 23, 24):
        code, sprite, pose, outfit, letter, eyes = struct.unpack_from("<6I", data, pos)
        if not (1000 < code < 14000 and 1 <= pose <= 3 and 1 <= eyes <= 3):
            break
        if not re.fullmatch(rb"[a-g]\x00", data[letter:letter + 2]):
            raise ValueError("Invalid story expression.")
        codes[code] = (sprite, pose, outfit, chr(data[letter]), eyes)
    # Per sprite: a full portrait, three eye positions and three mouth
    # positions, one per pose. The rectangles use native scene coordinates.
    boxes = {}
    for base in range(layout, layout + 9 * 7 * 308, 7 * 308):
        sprite = int(data[base + 128:base + 131])
        boxes[sprite] = [struct.unpack_from("<4h", data, base + i * 308 + 258) for i in range(7)]
        if boxes[sprite][0][2:] != (1088, 1411):
            raise ValueError("Invalid story portrait size.")
    return codes, boxes


def _encoded(data):
    return base64.b64encode(data).decode("ascii")


def _portraits(package, scene):
    codes, boxes = _portrait_tables(package)
    images = _archive(package, f"adv/adv_{scene['id']}")
    needed, figures = set(), {}
    for code in sorted({a["code"] for line in scene["lines"] for a in line["actors"]}):
        if code >= 100000:
            name = f"adv_zako_{code}.png"
            needed.add(name)
            figures[code] = dict(base=name)
            continue
        sprite, pose, outfit, expression, eyes = codes[code]
        prefix = f"{sprite:03}_{pose:02}_{outfit:02}_"
        base = prefix + "a.png"
        if scene["id"] == 5014003 and code == 8016:
            # The event references a portrait packaged in the introduction.
            images.update({k: v for k, v in _archive(package, "adv/adv_2109001").items() if k.startswith(prefix)})
        needed.add(base)
        frame = dict(base=base)
        # The base's (-8, 100) offset positions the whole portrait on the
        # stage. Eye and mouth boxes are already relative to the portrait.
        # Snap to the PNG grid before scaling so both strips meet exactly.
        _, _, width, height = boxes[sprite][0]
        pixel_width, pixel_height = struct.unpack_from(">II", images[base], 16)
        if (pixel_width, pixel_height) != (640, 830):
            raise ValueError("Invalid story portrait dimensions.")
        for part, position, row, strip in (("eye", pose, eyes - 1, 106), ("mouth", pose + 3, 0, 46)):
            name = f"{prefix}{expression}_{part}.png"
            needed.add(name)
            x, y, w, h = boxes[sprite][position]
            # The original strips have three frames with a 1px gutter.
            # Use the scripted eyes and the resting mouth on a still line.
            frame[part] = dict(src=name, left=round(x * pixel_width / width) / pixel_width,
                               top=round(y * pixel_height / height) / pixel_height,
                               width=round(w * pixel_width / width) / pixel_width,
                               height=round(h * pixel_height / height) / pixel_height, offset=row * strip + 1,
                               crop=strip - 2, sourceHeight=strip * 3)
        figures[code] = frame
    return {name: _encoded(images[name]) for name in sorted(needed)}, figures


def _backgrounds(package, indices):
    results = {}
    for index in sorted(indices):
        path = f"bg_img/bg_img_{index:03}"
        if _ROOT + path + ".lzs" in package.NameToInfo:
            for name, image in _archive(package, path).items():
                if name.endswith(".jpg"):
                    results[index] = _encoded(image)
                    break
    return results


def library(directory, apk, english, *, stages=None, episode=None, unlock=False):
    translated = {}
    path = directory.parent / "localization" / "en" / f"v{en.ENGLISH_VERSION}" / "adv" / "Plot.lzs"
    if english and path.is_file() and not path.is_symlink() and path.stat().st_size <= 8 * 1024 * 1024:
        raw = path.read_bytes()
        if raw[:4] == struct.pack("<I", 0x80000000 | (len(raw) - 4)):
            translated = {k: v for k, _, v in en._message_members(raw)}

    with ZipFile(apk) as package:
        with package.open("classes.dex") as stream:
            plans = quest_fixtures(RevivalDex(stream.read(34_000_000)))["plans"]
        available, total = _available(plans, _saved_stages(directory) if stages is None else stages)
        stories = {p["adv_id"]: dict(category=p["category_id"], completed=False)
                   for p in plans.values() if p["kind"] == "story"}
        granted = _grants(directory, stories)
        if episode is not None or unlock:
            if type(episode) is not int or episode not in stories:
                raise ValueError("Unknown story episode.")
            if not unlock and episode not in available and episode not in granted:
                raise ValueError("Unlock this episode in Read story first.")
            selected = {episode: available.get(episode, stories[episode])}
        else:
            selected = {**stories, **available}
        scenes = list(_scenes(package, english, translated, selected))
        portraits, figures, locked = {}, {}, []
        if episode is not None:
            if len(scenes) != 1:
                raise ValueError("Missing story episode.")
            portraits, figures = _portraits(package, scenes[0])
            needed = {line["background"] for line in scenes[0]["lines"]}
        else:
            # The shelf needs only titles, counts and cover art. Fetch each
            # episode's own expressions when it is opened, never all at once.
            ready = []
            needed = set()
            for scene in scenes:
                lines = scene.pop("lines")
                scene["lineCount"] = len(lines)
                scene["cover"] = next((line["background"] for line in lines if line["background"] < 77),
                                      lines[0]["background"])
                needed.add(scene["cover"])
                if scene["id"] in available or scene["id"] in granted:
                    ready.append(scene)
                else:
                    locked.append(dict(scene, locked=True))
            scenes = ready
        backgrounds = _backgrounds(package, needed)
    if unlock:
        _grant(directory, stories, episode)
    return dict(scenes=scenes, lockedScenes=locked, totalScenes=total, portraits=portraits,
                figures=figures, backgrounds=backgrounds)

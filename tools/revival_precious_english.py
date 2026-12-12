"""English text for the pinned Revival v014 Precious Time and Contest fixtures."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import msgpack

from revival_catalog import RevivalCatalogError, RevivalDex, _base64, read_revival_dex


_PRECIOUS_CLASS = "Llib/smart/frame/game/EmbeddedPreciousFixtures;"
_SOURCE_TEXT_SHA256 = "12eb80504fff4db75b9afd1872e41eee159d5e4e9634dea8b212d52160fa85b8"
_DIALOGUE_FIELDS = ("message_00", "message_01", "message_02")
_NAMES = ("Lala", "Momo", "Nana", "Yami", "Mea", "Haruna", "Yui", "Mikan")
_STOCK_CONTEST_TITLE = "\u30c1\u30e5\u30fc\u30c8\u30ea\u30a2\u30eb\u30b3\u30f3\u30c6\u30b9\u30c8"

_DIALOGUE: dict[int, tuple[str, str, str]] = {
    101: (
        "Hehe. Having you point a camera at me\nwhen it's just us makes me a bit shy.",
        "You're looking at me and nobody else.\nIt's got me feeling all self-conscious.\nI'm not imagining it... am I?",
        "I'm your personal model today, Rito.\nTell me which pose you'd like.\nI'll try anything! ♪",
    ),
    102: (
        "Hey, Rito. I've loved you for ages.\nI always have, you know.\nAnd of course I always will.",
        "But what I feel now is different\nfrom how I felt back then.\nMaybe you haven't noticed, but...",
        "I love you waaaay more\nthan I used to! ♪ And I'll still\nhave eyes for you alone, Rito!",
    ),
    103: (
        "Rito, Rito! What are we shooting\nthis time? Huh? I get to choose\nthe pose? Hmm...",
        "Earthlings have it easy.\nWe have to figure out what to do\nwith our tails, too.",
        "How about this? Does it look right?\nMake me look cute, okay? ♪",
    ),
    104: (
        "Mew, mew ♪ Mew, mew ♪ I love cats too!",
        "Haruna comes to mind when I think\nof cats, but I love them too, meow!",
        "I'm making a beeline for my Rito, meow!\nJust kitten around! ♪",
    ),
    105: (
        "Getting the hang of taking pictures?\nYeah, yeah, that's it!",
        "I've been studying different poses.\nEarth has so many magazines and\nphoto books. They're great references!",
        "Next, the uniform... Huh? It stays on?\nBut the books I saw in your room\nalways... Oh, never mind! ♪",
    ),
    106: (
        "Hey, Rito, are you free after this?\nLet's go somewhere, just the two of us.",
        "I love it when everyone's together,\nof course. I also like spending time\nalone with you like this.",
        "I can ask for a little favor, right?\nCall it my modeling fee! ♪",
    ),
    201: (
        "I know you're looking through the lens,\nbut being watched like that...\nIt's making me a little shy.",
        "Go ahead and take the picture.\nMaybe your photos will show me\nhow you really see me, Rito.",
        "Hehe. Is that all you need?\nIf you want, I'd be happy\nto try all sorts of other poses...",
    ),
    202: (
        "My secret, you say? Hmm...\nWhat could it be?",
        "I'll come by your room later.\nYou can ask me all about it then.",
        "But instead of sharing my secrets,\nI'd rather make some that are just\nbetween the two of us... Hehe.",
    ),
    203: (
        "It's fun having my picture taken.\nIn this moment, Rito,\nI have your eyes all to myself...",
        "Well? How's this pose?\nWould you like me to show you\nsome other looks?",
        "Did I make your heart skip a beat?\nHehe. Make me look cute, okay?",
    ),
    204: (
        "Oh? A cat pose?\nAll right. Something like this?",
        "Meow, meow! ♪ I don't have cat ears,\nthough. Does that matter?",
        "Hehe. Good to know. Rito likes\nthe cat pose. That might come in handy\nfor my next plan! ♪",
    ),
    205: (
        "A more grown-up pose, you say?\nI knew you liked that sort of thing.",
        "Hehe. How about this?\nI may not keep up with my sister,\nbut I've grown up quite a bit, you know.",
        "You can see for yourself later\nwhen I come wash your back. ♪",
    ),
    206: (
        "You get so focused when you take\na picture, Rito. You look\npretty cool like that...",
        "I can tell that I matter to you, too.\nHehe. There's no need\nto get embarrassed about it.",
        "So that means I can be even bolder\nand try anything! ♪ Hold on.\nYou're not supposed to run away!",
    ),
    301: (
        "H-Hey... are you sure you want me?\nHuh? It has to be me?\nW-Well, if you insist...",
        "I-If you're taking a picture,\nhurry up and take it already.\nI've got other stuff to do, you know.",
        "If you really want, I guess I could\nstick around a little longer... So,\nwhat pose do you want next, Rito?",
    ),
    302: (
        "Just act like I always do?\nSo I can just sit here like this?\nThat's really all you want?",
        "You like it when I'm just being me?\nJeez, how am I supposed to say no\nwhen you put it that way? No fair, Rito.",
        "Just checking... You can't see\nanything, can you? See what? My...\nArgh! Don't make me say it!",
    ),
    303: (
        "A signature pose? I don't think\nthat sort of thing suits me.\nIt'd probably work for my sister...",
        "Fine, fine. Here goes. Get the shot.\nI'm only doing this once.",
        "W-Well? Even with me as the model,\ndid I... look cute in the picture?",
    ),
    304: (
        "What?! Why do I have to pose like that?!\nAre you serious?!",
        "Ugh... O-Okay... M-Meow!\nIs this what you wanted, meow? ♪",
        "Argh! Enough. I'm done with this!\nI can't take it anymore, meow!\n...Oh.",
    ),
    305: (
        "Any pose I want, huh? Hmm...\nNow I can't think of one at all.",
        "How about I do something that feels\nlike me, only more like\na grown woman?",
        "Hey! What's so funny?!\nYou'd better make me look good,\nor you'll hear about it later!",
    ),
    306: (
        "H-Hey... Could you, um, make me\nlook as cute as you can?",
        "Pick whichever one you think\nlooks best. I'd kind of like you\nto use it as your phone wallpaper...",
        "A-And once you've taken mine,\nit's my turn to get a picture of you!\nI won't be using it as my wallpaper!",
    ),
    401: (
        "Why do I have to go along with this?\nAn assassin should never be caught\non camera in the first place...",
        "Still, if Rito Yuuki insists,\nI suppose I'll allow it.\nJust get it over with quickly.",
        "And no indecent pictures. I will\ncheck what you've taken. If I find\nanything of that sort...",
    ),
    402: (
        "R-Really... you keep making me\ndo embarrassing poses, Rito Yuuki.\nYou may not take my picture.",
        "What? I look cute when I'm blushing?\nYou're a pervert, Rito Yuuki, making\nme do something I don't want to do.",
        "If you're going to take it, be quick.\nI will check to make certain\nyou haven't taken anything indecent.",
    ),
    403: (
        "Strike a cute signature pose?\nYou ask a great deal, Rito Yuuki.",
        "I-Is something like this all right?\nI tried to imitate Lala...",
        "Th-This really is embarrassing.\nRemember that this favor\nwill cost you, Rito Yuuki.",
    ),
    404: (
        "I have one question, Rito Yuuki.\nWhat exactly is the point of this pose?",
        "I see. Personal taste. Understood.\nI'll keep it in mind. M-Meow.",
        "Meow, meow, meow! ♪ How strange.\nI'm actually starting to enjoy\nthis a little... meow.",
    ),
    405: (
        "I don't know what to do when you say\nto pose however I like. I could imitate\nthe people Earth calls models.",
        "Still... is this right?\nDo you really enjoy taking my picture\nin the first place, Rito Yuuki?",
        "...I-Is that so?\nIf that's what you want, very well.\nNow, how would you like me to pose?",
    ),
    406: (
        "What pose do you have in mind\nthis time, Rito Yuuki? I don't mind\nas long as it's nothing too indecent...",
        "Though I suppose I could make\nan exception, if you were the only one\nwho ever saw the pictures...",
        "N-No, on second thought, no indecency!\nI don't know what came over me!\nHand those pictures over!",
    ),
    501: (
        "Having you all to myself like this\nmakes my heart race a little. ♪",
        "With the camera, Rito,\nyou're looking at me alone...\nAnd that makes me really happy.",
        "I'd be even happier if I look cute\nin the picture. Don't worry, Rito.\nI know you're good at this. ♪",
    ),
    502: (
        "Huh? Is anything bothering me?\nWell, let's see...",
        "I guess there is one thing.\nYou never give me a little\nlick, Rito. ♪",
        "Haha, you're all red! ☆ But\nI meant it. I'd like to give you one\nand get one back, too, you know.",
    ),
    503: (
        "Hmm, a regular high school pose?\nI'm not sure, but maybe like this.",
        "Here goes! Yay!\n...How was that?",
        "Great! ♪ Hey, next time,\nlet me take a picture of you, Rito!",
    ),
    504: (
        "A kitty pose? Okay.\nI'll get into character, then...",
        "I love you, Rito! Meow ♪\nMeow, meow! ♪",
        "How'd I do, meow? If I look like\na cute kitty in the picture,\nI'd like a little lick as a reward.",
    ),
    505: (
        "Rito, Rito! Look at this!\nI borrowed a magazine from class\nand studied all the poses. ♪",
        "It's full of photos of sexy idols.\nThere are so many cute women on Earth!\nBut I'll give them a run for it. ☆",
        "When you're behind the camera,\nI always look a little cuter, Rito. ♪",
    ),
    506: (
        "You look so serious with a camera\nin your hands. It's pretty cool! ♪",
        "It feels like there's a whole world\nthrough the lens where it's just\nyou and me. I really like that.",
        "They say a girl in love looks cutest,\nright? Then you're the only one\nwho can take my cutest photo, Rito. ♪",
    ),
    601: (
        "I'm still a little shy in front of\nthe camera. I'm not really used to it.",
        "It's a little late to ask, but...\nAre you sure I'm a good model?",
        "Oh, thank you... If you think so,\nYuuki, I'll give it my best shot.",
    ),
    602: (
        "Thanks for the photos, Yuuki.\nSome were a little embarrassing,\nbut I was happy so many looked cute.",
        "I feel like I got a little glimpse\nof how I look\nthrough your eyes...",
        "You look at me with such kind eyes.\nI-I like that about you...\nI hope you'll keep looking my way.",
    ),
    603: (
        "What? Be as lively as Lala?\nH-How would I do that?",
        "Um... H-Hey there, Yuuki...\nI mean, Rito...",
        "Oh! S-Sorry to call you by your\nfirst name out of nowhere...\nIt feels a little embarrassing...",
    ),
    604: (
        "Meow, meow! ♪ Look at me.\nI'm a cute little kitty now! ♪",
        "I-I can explain! Lala said\nit would be cute if\nI did it like that!",
        "Oh, no! Forget you ever saw that!\nAnd hand over the photo!",
    ),
    605: (
        "A model pose... Is this right?\nI am more used to having my picture\ntaken than I was at first...",
        "But that's because you're the one\nbehind the camera, Yuuki. With\nanyone else, I'd be a nervous wreck.",
        "Yuuki, you're my personal photographer.\nOh! What am I saying? Forget that.\nS-Sorry, that was odd of me.",
    ),
    606: (
        "You mean a sitting pose like this?\nHehe. I had a feeling\nyou'd crouch down too, Yuuki.",
        "You always look people in the eye\nwhen you talk to them...\nI think that's, um... lovely.",
        "But just to make sure... you can't\nsee anything, right? N-No, nothing!\nI was only checking.",
    ),
    701: (
        "It's been a while since we talked\nalone like this, Yuuki. Usually\nsomeone shows up and chaos breaks out.",
        "I-I don't mind it... really.\nHow about you, Yuuki?",
        "Good. Me too. I'm sorry\nI can never just say how I feel.\nAnyway... take a good shot today, okay?",
    ),
    702: (
        "Something's been bothering me\nabout this photo shoot, Yuuki...",
        "Are you only taking photos of my chest?",
        "Honestly! I catch on quickly\nwhen you do things like that.\nTake a cute full-body shot, please.",
    ),
    703: (
        "I did ask you to pick my pose,\nbut a signature pose?\nYou certainly don't make it easy.",
        "How about this? Um...\nDoes it look odd?",
        "Good. If you say so, I can relax.\nActually, I copied that from an anime\nI watched when I was a kid.",
    ),
    704: (
        "Master, what would you like\nfor dinner today, meow?",
        "Or would you like a bath first, meow?\nI'll wash your back, meow.",
        "You know what this means, Yuuki.\nAfter making me pose and say all that,\nyou'll have to take responsibility.",
    ),
    705: (
        "A normal pose? That's harder\nthan it sounds. Just standing\nthere would be pretty boring, right?",
        "Fine, I'll do a few poses.\nTake a shot when you see one you like.",
        "You know, I do trust your skills.\nWhen it counts,\nyou always get the shot.",
    ),
    706: (
        "A pose for a school prefect?\nAnother tough one...\nA-All right, how about this?",
        "Yuuki!\nStop that indecent behavior!",
        "Wait, you're not taking any indecent\npictures while I'm saying this, are you?\nMay I see what you just took?",
    ),
    801: (
        "It's kind of embarrassing to have\nyou take my picture now, Rito.",
        "We used to have our picture taken\ntogether all the time as kids, but...",
        "All right, all right. Take it already.\nI-It's not like I have\nall day, you know.",
    ),
    802: (
        "You really focus when you take\na photo, Rito. I can feel how\nserious you are through the lens.",
        "Maybe that's why I can be honest\nwith you, even about things\nI'd usually be too shy to say...",
        "Aah! It's still embarrassing!\nForget I said any of that!",
    ),
    803: (
        "I take pictures with school friends\nat the arcade and stuff, too.\nWe all do pretty much the same pose.",
        "What do you think? Is it trendy?\n...I still get a little embarrassed\nwhen I know you're watching, Rito.",
        "Make me look cute, okay?\nI'm going to send the photo\nto Mom and Dad later, too.",
    ),
    804: (
        "I said I'd do any pose you wanted.\nBut are you sure about this one?",
        "Fine, fine. Meow, meow. Happy now?",
        "Act even more like a real cat?\nHow am I supposed to do that, meow?!",
    ),
    805: (
        "Hmm, it's pretty hard\nto strike a grown-up pose...",
        "I wonder if I'll be as tall as Lala\nand the others when I grow up...",
        "Rito! Where are you looking?!\nI meant my height, dummy!",
    ),
    806: (
        "Hey, Rito... I'm glad I'm your\nlittle sister. You're kind to me\nand you always look out for me.",
        "Sometimes I wonder what it'd be like\nif we weren't siblings. Maybe I'd be\nlike Lala and the others... I'm kidding!",
        "Whatever our relationship was,\nI know you'd still care for me.\nAnd of course, I feel the same.",
    ),
}


def read_precious_rows(source: Path | str | RevivalDex) -> list[dict[str, Any]]:
    """Read the unwrapped row array from the exact donor APK or its verified DEX."""
    dex = source if isinstance(source, RevivalDex) else read_revival_dex(source)
    packed = dex.concatenated_string(_PRECIOUS_CLASS, "packed")
    return msgpack.unpackb(_base64(packed), raw=False, strict_map_key=False)


def english_precious_rows(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return new rows with only translated display fields changed."""
    text = [[row["id"], row["name"], *(row[field] for field in _DIALOGUE_FIELDS)] for row in rows]
    projection = json.dumps(text, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if hashlib.sha256(projection).hexdigest() != _SOURCE_TEXT_SHA256:
        raise RevivalCatalogError("Precious Time text does not match the pinned donor.")

    translated = []
    for row in rows:
        row_id = row["id"]
        character, scene = divmod(row_id, 100)
        dialogue = _DIALOGUE[row_id]
        localized = dict(row)
        localized["name"] = f"Precious Time: {_NAMES[character - 1]} {scene:02d}"
        for field, value in zip(_DIALOGUE_FIELDS, dialogue, strict=True):
            source_controls = [char for char in row[field] if char in "\n♪☆"]
            target_controls = [char for char in value if char in "\n♪☆"]
            if source_controls != target_controls:
                raise RevivalCatalogError(f"Precious Time row {row_id} changed controls in {field}.")
            localized[field] = value
        translated.append(localized)
    return translated


def english_contest_title(value: str) -> str:
    """Translate the tutorial season title without altering another contest."""
    if value != _STOCK_CONTEST_TITLE:
        raise RevivalCatalogError("Contest title does not match the pinned donor.")
    return "Tutorial Contest"

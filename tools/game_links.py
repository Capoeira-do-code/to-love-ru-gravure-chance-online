"""Handle game-launched links and card exports in the Windows client."""

from functools import lru_cache
from io import BytesIO
import re
import subprocess
from urllib.parse import urlsplit

from PIL import Image

import english_menu_pages as english
from english_menu_pages import PlainText  # Also used by callers inspecting the bundled HTML.
from local_purchase_notices import purchase_notice_text, PURCHASE_NOTICE_PATHS

PACKAGE = "jp.furyu.tologra"
_HISTORY = re.compile(r"(?m)^\s*\* Hist #\d+:")
DOCUMENTS = {
    "terms": ("Terms of Use", "利用規約", "content.html"),
    "privacypolicy": ("Privacy Policy", "プライバシーポリシー", "privacy_policy_android.html"),
    "appprivacypolicy": ("App Privacy Policy", "アプリケーション・プライバシーポリシー", "privacy_policy_android.html"),
    "legal": ("Commercial Transactions", "特定商取引法に基づく表示", "specific_trade_android.html"),
    "settlement": ("Payment Services", "資金決済法に基づく表示", "fund_settlement_android.html"),
    "contact": ("Contact", "お問い合わせ", "specific_trade_android.html"),
    "save_details": ("Save Your Details", "引き継ぎコード", ""),
    "copyright": ("Copyright and Credits", "著作権", "copyright_android.html"),
    "refund": ("Refunds", "払い戻し", "fund_settlement_android.html"),
    "store": ("Game Store", "ストア", ""),
    "site": ("Game Website", "公式サイト", ""),
}

_PAGE_FILES = {
    "content.html": "terms",
    "privacy_policy_android.html": "appprivacypolicy",
    "copyright_android.html": "copyright",
    "specific_trade_android.html": "legal",
    "fund_settlement_android.html": "settlement",
}

_ENGLISH_PAGES = {
    "terms": english.TERMS,
    "privacypolicy": english.WEBSITE_PRIVACY,
    "appprivacypolicy": english.APP_PRIVACY,
    "contact": english.CONTACT,
    "save_details": english.SAVE_DETAILS,
    "refund": english.REFUNDS,
    "store": english.STORE,
    "site": english.WEBSITE,
}


@lru_cache(maxsize=2)
def original_pages(state):
    from revival_english import _message_archive

    return {name: english.plain_text(raw) for name, _, raw in
            _message_archive(state / "data/recovered-assets/message/msg_System.lzs") if name.endswith(".html")}


def _english_document(state, key, member, address):
    if "/" + key in PURCHASE_NOTICE_PATHS:
        return purchase_notice_text("/" + key, "en")[1]
    if key == "copyright":
        try:
            return english.section_text(english.copyright_sections(original_pages(state)[member]))
        except (OSError, KeyError, ValueError):
            return "The game credits and license are missing or damaged. Check Game files in the launcher."
    if key == "site" and not (address.hostname == "www.cs.furyu.jp" and
                               address.path.lower().rstrip("/") in ("/toloveru-app", "/toloveru-app/index.html")):
        host = (address.hostname or "")[:255]
        return ("This link has no saved page. The game keeps external browsing disabled. "
                "Open Menu > Help for instructions or Menu > Contact for support.\n\n" + host).strip()
    return english.section_text(_ENGLISH_PAGES[key])


def document(state, url, locale):
    """No page fetches or arbitrary links. Never forward a query string to the UI."""
    address = urlsplit(url)
    parts = address.path.lower().strip("/").split("/")
    key = next((p for p in parts if p in DOCUMENTS), _PAGE_FILES.get(parts[-1], "site"))
    if address.scheme == "mailto":
        # Transfer Data can compose a message to the player's own address. Never echo the body or ID.
        key = "save_details" if not address.path and locale == "en" else "contact"
    elif address.scheme == "market" or address.hostname == "play.google.com" or "redirect_store" in parts:
        key = "store"
    elif address.hostname in ("henkin.furyu-otome.jp", "test-henkin.furyu-otome.jp"):
        key = "refund"
    title, jp, member = DOCUMENTS[key]
    if locale == "en":
        return {"title": title, "text": _english_document(state, key, member, address)}

    paragraphs = []
    if "/" + key in PURCHASE_NOTICE_PATHS:
        paragraphs.append(purchase_notice_text("/" + key, locale)[1])
    elif key in ("contact", "save_details"):
        paragraphs.append("現在のアカウントについては、サーバー管理者にお問い合わせください。")
    elif key == "store":
        paragraphs.append("アイテムはゲーム内のショップで入手できます。Google Play 決済は利用できません。")
    elif key == "refund":
        paragraphs.append("元の払い戻しページは含まれていません。このゲームはゲーム内通貨のみを使用します。")
    if member:
        try:
            content = original_pages(state)[member]
            if key == "contact":
                section = re.search("■お問い合わせ[^■]+", content)
                if section:
                    content = section[0].strip()
            paragraphs.extend(["オリジナル版の記録", content])
        except (OSError, KeyError, ValueError):
            paragraphs.append("元の文書が見つかりません。ゲームファイルを確認してください。")
    if key == "site":
        paragraphs.extend(["このページはゲームに保存されていません。外部ブラウザは使用できません。",
                           (address.hostname or "")[:255]])
    return {"title": jp, "text": "\n\n".join(paragraphs).strip()}


def _game_intent(dump):
    """Inspect only the top activity. Other apps and older tasks are out of scope."""
    top = _HISTORY.split(dump, maxsplit=2)
    if len(top) < 2:
        return ""
    activity = top[1]
    if not re.search(r"\blaunchedFromPackage=jp\.furyu\.tologra(?:\s|$)", activity):
        return ""
    intent = re.search(r"Intent \{ ([^}\n]+)", activity)
    return intent[1] if intent else ""


def game_url(dump):
    intent = _game_intent(dump)
    if not re.search(r"\bact=android\.intent\.action\.(?:VIEW|SENDTO)\b", intent):
        return None
    link = re.search(r"\bdat=((?:https?://|market://|mailto:)[^\s}]{1,2048})(?:\s|$)", intent)
    return link[1] if link else None


def _is_card_share(dump):
    intent = _game_intent(dump)
    return ("act=android.intent.action.SEND" in intent.split()
            and bool(re.search(r"\btyp=image/(?:jpeg|jpg|\*)(?:\s|$)", intent, re.I)))


def _card_jpeg(adb, serial):
    # CYShareDialog uses slot zero in both releases. Never read a path supplied
    # by an intent or return a previous session's card if the export failed.
    command = f"""
set -e
cd /data/data/{PACKAGE}
file=files/cache/shot/gshot_sh_000.jpg
for part in files files/cache files/cache/shot "$file" files/workshop-window; do
    test ! -L "$part"
done
test -f "$file" && test -f files/workshop-window || exit 1
test "$(stat -c %Y "$file")" -ge "$(stat -c %Y files/workshop-window)"
test "$(stat -c %s "$file")" -lt 4194304
cat "$file"
"""
    try:
        result = subprocess.run([adb, "-s", serial, "exec-out", command], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=4, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        data = result.stdout
        if result.returncode or not 0 < len(data) < 4194304 or not data.endswith(b"\xff\xd9"):
            return b""
        with Image.open(BytesIO(data), formats=["JPEG"]) as card:
            if not 0 < card.width <= card.height <= 4096:
                return b""
            card.load()
        return data
    except (OSError, ValueError, subprocess.SubprocessError, Image.DecompressionBombError):
        return b""


def recent_photo(adb, serial, marker):
    """Select one freshly written native photo after a confirmed CreateCard.

    The server event has no slot ID. Never guess when slots compete, and do
    not enumerate data outside this managed session's fixed shot directory.
    """
    if not re.fullmatch(r"[a-f0-9]{32}", marker or ""):
        return b""
    guard = f"""
set -e
cd /data/data/{PACKAGE}
for part in files files/cache files/cache/shot files/workshop-window; do
    test ! -L "$part"
done
test -f files/workshop-window
test "$(cat files/workshop-window)" = "{marker}"
"""
    def execute(command):
        result = subprocess.run([adb, "-s", serial, "exec-out", guard + command], stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=4, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.stdout if not result.returncode else b""

    try:
        # Use the device clock for all comparisons, including the session start.
        lines = execute("""
date +%s
stat -c %u .
stat -c %Y files/workshop-window
stat -c '%u %Y %s %n' files/cache/shot/gshot_fl_[0-9][0-9][0-9].jpg
""").decode("ascii").splitlines()
        if not 4 <= len(lines) <= 503:
            return b""
        now, owner, start = map(int, lines[:3])
        if owner < 10000 or start <= 0 or start >= now:
            return b""
        matches = []
        for line in lines[3:]:
            found = re.fullmatch(r"(\d+) (\d+) (\d+) files/cache/shot/gshot_fl_(\d{3})\.jpg", line)
            if not found:
                return b""
            uid, timestamp, size, slot = map(int, found.groups())
            if timestamp > start and now - 10 <= timestamp <= now:
                if uid != owner or not 1 <= slot <= 500 or not 0 < size < 4194304:
                    return b""
                matches.append((slot, timestamp, size))
        if len(matches) != 1:
            return b""
        slot, timestamp, size = matches[0]
        data = execute(f"""
file=files/cache/shot/gshot_fl_{slot:03}.jpg
test -f "$file"
test ! -L "$file"
test "$(stat -c '%u %Y %s' "$file")" = "{owner} {timestamp} {size}"
cat "$file"
""")
        if len(data) != size or not data.endswith(b"\xff\xd9"):
            return b""
        with Image.open(BytesIO(data), formats=["JPEG"]) as shot:
            if (not 64 <= shot.width < shot.height <= 4096 or shot.mode != "RGB"
                    or abs(16 * shot.width - 9 * shot.height) > 32):
                return b""
            shot.load()
        return data
    except (OSError, ValueError, subprocess.SubprocessError, Image.DecompressionBombError):
        return b""


def resume_game(adb, serial):
    """Bring the existing game activity back, without relaunching the offline bootstrap."""
    result = subprocess.run([adb, "-s", serial, "shell", "dumpsys", "activity", "activities"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode or not re.search(
            rb"(?m)^\s*\* Hist #\d+: [^\r\n]*\bjp\.furyu\.tologra/(?:jp\.furyu\.tologra)?\.MainActivity\b", result.stdout):
        return
    subprocess.run([adb, "-s", serial, "shell", "am", "start", "--activity-reorder-to-front",
                    "--activity-single-top", "-n", PACKAGE + "/.MainActivity"], timeout=3,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def take_link(adb, serial):
    """Return a local URL, an exported JPEG (empty on failure), or None."""
    def shell(*args):
        return subprocess.run([adb, "-s", serial, "shell", *args], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    result = shell("dumpsys", "activity", "activities")
    if not result.returncode:
        dump = result.stdout.decode("utf-8", "replace")
        if _is_card_share(dump):
            # The image is ready before Yes. Retrieve it before leaving the
            # chooser, even if returning to Card Details deletes the cache.
            try:
                return _card_jpeg(adb, serial)
            finally:
                shell("input", "keyevent", "KEYCODE_BACK")
        url = game_url(dump)
        if url:
            # The bundled AOSP browser keeps a singleTask activity on Back and its
            # first VIEW URI forever. Finish only this game-launched browser in the
            # dedicated AVD so the next tap is matched to its own document.
            top = _HISTORY.split(dump, maxsplit=2)[1]
            if "packageName=com.android.browser " in top:
                shell("am", "force-stop", "com.android.browser")
            else:
                shell("input", "keyevent", "KEYCODE_BACK")
            return url

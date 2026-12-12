"""Compile a small notice vocabulary to the native information WebView.

The original text remains available to plain-text clients. Never accept HTML,
styles or remote image addresses from a notice author.
"""

from base64 import b64decode, b64encode
from functools import lru_cache
from html import escape
from io import BytesIO
import re

_STYLE = {
    "b": "font-weight:700", "i": "font-style:italic", "u": "text-decoration:underline",
    "s": "text-decoration:line-through", "sans": "font-family:sans-serif", "serif": "font-family:serif",
    "mono": "font-family:monospace", "small": "font-size:13px", "large": "font-size:21px",
    "rose": "color:#ffb5cf", "gold": "color:#ffdb8d", "mint": "color:#96ebcf",
}
_TAG = re.compile(r"\[\[|\[image[12]\]|\[/?(?:" + "|".join(_STYLE) + r")\]")
_IMAGE_MAX = 18 * 1024
_MAX_MARKUP = 2400


def _image(encoded: str):
    if not isinstance(encoded, str) or not 1 <= len(encoded) <= _IMAGE_MAX * 4 // 3:
        raise ValueError("Notice pictures must fit in 18 KiB.")
    _check_jpeg(encoded)


@lru_cache(maxsize=24)
def _check_jpeg(encoded: str):
    from PIL import Image

    try:
        data = b64decode(encoded, validate=True)
        if (not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9")
                or b64encode(data).decode("ascii") != encoded):
            raise ValueError
        with Image.open(BytesIO(data), formats=["JPEG"]) as image:
            if max(image.size) > 560:
                raise ValueError
            image.load()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError("Use a JPEG notice picture up to 560 pixels per side.") from exc


def _safe(text: str) -> str:
    # Keep native template substitutions out of the user's message.
    return escape(text, quote=False).replace("{", "&#123;").replace("}", "&#125;")


def _compile(source: str, images: dict) -> tuple[str, str, set[str]]:
    if not isinstance(source, str) or len(source) > _MAX_MARKUP:
        raise ValueError("Notice markup must fit in 2400 characters.")
    stack, plain, html, seen = [], [], [], set()
    pos = 0
    for token in _TAG.finditer(source):
        fragment = source[pos:token.start()]
        plain.append(fragment)
        html.append(_safe(fragment).replace("\n", "<br>"))
        pos = token.end()
        key = token[0][1:-1]
        if token[0] == "[[":
            plain.append("[")
            html.append("[")
        elif key.startswith("image"):
            if not images.get(key) or key in seen:
                raise ValueError("Place each attached picture once in the notice.")
            seen.add(key)
            _image(images[key])
            html.append('<img alt="" style="display:block;width:100%;height:auto;margin:8px 0" '
                        f'src="data:image/jpeg;base64,{images[key]}">')
        elif key.startswith("/"):
            if not stack or stack.pop() != key[1:]:
                raise ValueError("Close the innermost notice formatting first.")
            html.append("</span>")
        else:
            if len(stack) >= 8:
                raise ValueError("Use up to eight nested notice styles.")
            stack.append(key)
            html.append(f'<span style="{_STYLE[key]}">')
    if stack:
        raise ValueError("Close each notice formatting tag.")
    plain.append(source[pos:])
    html.append(_safe(source[pos:]).replace("\n", "<br>"))
    return "".join(plain).strip(), "".join(html), seen


def compose(source: str, image1: str = "", image2: str = "") -> dict:
    """Create the canonical fields shared by both editors."""
    images = {"image1": image1, "image2": image2}
    body, _, seen = _compile(source, images)
    if body == source:
        return {"body": body}
    return {"body": body, "markup": source,
            **{key: images[key] for key in seen}}


def checked_format(notice: dict) -> dict:
    formatted = dict(notice)
    for key in ("markup", "image1", "image2"):
        if key in formatted:
            if not isinstance(formatted[key], str):
                raise ValueError("Invalid notice formatting.")
            if not formatted[key]:
                del formatted[key]
    source = formatted.get("markup")
    if source:
        fields = compose(source, formatted.get("image1", ""), formatted.get("image2", ""))
        if formatted["body"] != fields["body"]:
            raise ValueError("Notice text does not match the formatted message.")
    else:
        fields = {"body": formatted["body"]}
    if any(key in formatted and key not in fields for key in ("image1", "image2")):
        raise ValueError("Remove unused notice pictures.")
    return formatted


def description(notice: dict) -> str:
    """The native dialog inserts this fragment into its own {$body} template."""
    if not notice.get("markup"):
        return _safe(notice["body"])
    _, html, _ = _compile(notice["markup"], notice)
    return ('<div style="font-family:sans-serif;font-size:16px;font-weight:400;line-height:1.45;'
            'color:#f6f1f6;word-wrap:break-word">' + html + '</div>')

"""Draw original English controls for the native Gravure and One Chance cameras."""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from hashlib import sha256
import io
from pathlib import Path


@dataclass(frozen=True, slots=True)
class CameraControl:
    digest: str
    capacity: int
    label: str
    symbol: str


_QUIT = "btn_cancell_s.png"
_SHUTTER = "btn_sinkisatuei_02.png"
_CONTROLS = {
    _QUIT: CameraControl("a9bb4466e5fc75cbd3da0ff43bd2737d49772d6b8844aa5f6ddd208b0c61f4e6", 5632, "Quit", "x"),
    "btn_reset_s.png": CameraControl("8db2e836f5d774beadc575a26bedf7bd9e2abc8f149b85ce1c3da77bab4ea999", 5504, "Reset", "reset"),
    "btn_chuumoku.png": CameraControl("4f5245640ccb9be36e62ec01a070f9f796478e641097982bea9170b51ed264ba", 5760, "Look", "eye"),
    "btn_yobu.png": CameraControl("0b44ec35030fd14aefdd5e797e2233f4d0e44ec7fb97f5fd10e20aed687a132f", 5888, "Call", "call"),
    "btn_modosu.png": CameraControl("3d2563d4f89282871eeb2467fe865916920f1355922ca0f0b5f29c79e75eab0e", 5888, "Front", "front"),
    "btn_mesendome.png": CameraControl("a563c7fafa89b8a261b8f20a1dc8c5e50fb0e620768197b48ff03e38edcc75c0", 5632, "Hold", "lock"),
    _SHUTTER: CameraControl("6f6b88ad63f65e1d1d65aa2f700c0a568aecf364d42102a8ecc7cdd149ed7e3c", 7040, "", "camera"),
}

_INK = (35, 29, 55, 255)
_PAPER = (251, 249, 255, 255)
_LAVENDER = (226, 214, 255, 255)
_SHADOW = (22, 16, 36, 155)


def _draw_symbol(draw, symbol: str, color) -> None:
    match symbol:
        case "x":
            draw.line((106, 65, 150, 109), fill=color, width=9)
            draw.line((150, 65, 106, 109), fill=color, width=9)
        case "reset":
            draw.arc((98, 56, 156, 114), 210, 505, fill=color, width=9)
            draw.polygon(((99, 60), (118, 79), (91, 87)), fill=color)
        case "eye":
            draw.arc((91, 66, 165, 133), 218, 322, fill=color, width=7)
            draw.arc((91, 45, 165, 112), 38, 142, fill=color, width=7)
            draw.ellipse((117, 78, 139, 100), fill=color)
        case "call":
            draw.polygon(((97, 80), (111, 80), (128, 65), (128, 114), (111, 99), (97, 99)), fill=color)
            draw.arc((111, 69, 152, 110), -56, 56, fill=color, width=7)
            draw.arc((105, 57, 175, 122), -54, 54, fill=color, width=7)
        case "front":
            draw.ellipse((102, 62, 154, 114), outline=color, width=7)
            draw.line((128, 52, 128, 72), fill=color, width=7)
            draw.line((128, 104, 128, 124), fill=color, width=7)
            draw.line((92, 88, 112, 88), fill=color, width=7)
            draw.line((144, 88, 164, 88), fill=color, width=7)
        case "lock":
            draw.arc((110, 53, 146, 96), 180, 360, fill=color, width=7)
            draw.rounded_rectangle((101, 75, 155, 114), radius=7, fill=color)
            draw.ellipse((123, 86, 133, 96), fill=_LAVENDER)
            draw.line((128, 94, 128, 102), fill=_LAVENDER, width=5)
        case "camera":
            draw.rounded_rectangle((68, 87, 188, 168), radius=15, outline=color, width=8)
            draw.rounded_rectangle((91, 76, 126, 91), radius=5, fill=color)
            draw.ellipse((109, 106, 147, 144), outline=color, width=8)
            draw.ellipse((160, 101, 169, 110), fill=color)


def _face(control: CameraControl, font_path: Path):
    from PIL import Image, ImageDraw, ImageFont

    icon = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(icon)
    draw.ellipse((3, 10, 252, 255), fill=_SHADOW)
    if control.symbol == "camera":
        draw.ellipse((3, 2, 252, 247), fill=_INK)
        draw.ellipse((10, 9, 245, 240), fill=_PAPER)
        draw.ellipse((29, 28, 226, 221), outline=_LAVENDER, width=4)
        _draw_symbol(draw, control.symbol, _INK)
    else:
        highlighted = control.symbol == "lock"
        draw.ellipse((3, 2, 252, 247), fill=_LAVENDER if highlighted else _INK, outline=_PAPER, width=6)
        color = _INK if highlighted else _PAPER
        _draw_symbol(draw, control.symbol, color)
        font = ImageFont.truetype(str(font_path), 55)
        draw.text((128, 165), control.label, font=font, fill=color, anchor="mm")
    return icon


def _render(name: str, png: bytes, font: Path) -> bytes:
    from PIL import Image

    control = _CONTROLS[name]
    if sha256(png).hexdigest() != control.digest:
        raise ValueError(f"Unexpected stock camera control {name!r}.")
    size = (512, 256) if name == _SHUTTER else (256, 256)
    with Image.open(io.BytesIO(png)) as source:
        if source.format != "PNG" or source.mode != "P" or source.size != size:
            raise ValueError(f"Unexpected camera sprite geometry for {name!r}.")
        left, top, right, bottom = source.convert("RGBA").getbbox()

    sprite = Image.new("RGBA", size)
    art = _face(control, font)
    # Keep the stock crop and anchors used by the native layout and hitboxes.
    art = art.resize((right - left, bottom - top), Image.Resampling.LANCZOS)
    sprite.paste(art, (left, top))
    indexed = sprite.quantize(colors=80, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    output = io.BytesIO()
    indexed.save(output, format="PNG", bits=8, optimize=True)
    if len(output.getbuffer()) > control.capacity:
        raise ValueError(f"English camera control exceeds the native archive slot for {name!r}.")
    return output.getvalue()


_MAIN_CAMERA = {name: partial(_render, name) for name in _CONTROLS if name != _QUIT}
CAMERA_RENDERERS = {
    "cychara_data.lzs": _MAIN_CAMERA,
    "cycmn_data.lzs": {_QUIT: partial(_render, _QUIT)},
    "onechance_data.lzs": dict(_MAIN_CAMERA),
}

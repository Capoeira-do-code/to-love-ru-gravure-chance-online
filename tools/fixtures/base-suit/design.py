"""Rebuild the three original Base suit materials with Pillow 12.1.1.

Use a new empty directory and review the game preview before updating the
checked-in PNGs and the release pins in base_suit.py and start_local_android.ps1.
"""

from io import BytesIO
from pathlib import Path
import sys


def _fabric() -> bytes:
    """Author a matte, opaque navy uniform in the garment's 512-square UV layout."""
    from PIL import Image, ImageDraw

    cloth = Image.new("RGBA", (512, 512), "#273966")
    pen = ImageDraw.Draw(cloth)
    # The panels are mirrored on the two sides. The sleeve islands sit below
    # the body and the boot islands sit at the right. No alpha cutouts.
    pen.rectangle((0, 0, 272, 407), fill="#334f91")
    pen.polygon([(81, 0), (89, 160), (115, 273), (90, 407), (0, 407), (0, 0)], "#263b72")
    pen.polygon([(257, 0), (234, 151), (246, 297), (217, 408), (272, 408), (272, 0)], "#263b72")
    pen.polygon([(0, 286), (171, 246), (272, 291), (272, 409), (0, 409)], "#293f78")
    pen.polygon([(87, 0), (100, 105), (164, 121), (239, 97), (252, 0)], "#24355f")
    pen.line([(89, 103), (163, 123), (243, 98)], fill="#78e0e7", width=5, joint="curve")
    pen.line([(90, 111), (163, 131), (243, 106)], fill="#a5baff", width=2, joint="curve")
    pen.line([(83, 106), (94, 174), (107, 262), (78, 397)], fill="#6283c4", width=4)
    pen.line([(239, 106), (224, 172), (221, 280), (250, 374)], fill="#6283c4", width=4)
    pen.rectangle((0, 410, 511, 511), fill="#304880")
    for x in (296, 445):
        pen.rectangle((x, 410, x + 7, 511), fill="#73dfe5")
        pen.rectangle((x + 12, 410, x + 14, 511), fill="#b8cbff")
    pen.rectangle((465, 410, 511, 511), fill="#21335c")
    # Keep the gloves and shoes dark. A single narrow piping stripe continues
    # along the shin, away from the boot toe and the sole.
    pen.rectangle((341, 0, 511, 407), fill="#22325b")
    pen.polygon([(358, 210), (367, 210), (397, 368), (393, 368)], "#5072b0")
    output = BytesIO()
    cloth.save(output, format="PNG", compress_level=9)
    return output.getvalue()


def _collar() -> bytes:
    """Cover both neckline shapes and the connecting neck panel on the rig.

    The engine only changes the main material for an alternate colour. The
    sk_01, bs_sk_01 and bs_sk_02 panels use a separate, shared 512px map.
    Make it solid fabric for both colours, all the way up to the face.
    """
    from PIL import Image, ImageDraw

    cloth = Image.new("RGBA", (512, 512), "#24355f")
    pen = ImageDraw.Draw(cloth)
    pen.line([(0, 166), (140, 114)], width=5, fill="#70dfe4")
    pen.line([(0, 174), (140, 122)], width=2, fill="#b9d1ff")
    output = BytesIO()
    cloth.save(output, format="PNG", compress_level=9)
    return output.getvalue()


def _badge() -> bytes:
    """Draw the independent BASE tile at 3x, then sample into a game palette."""
    from PIL import Image, ImageDraw

    art = Image.new("RGBA", (288, 288))
    pen = ImageDraw.Draw(art)
    pen.rounded_rectangle((7, 6, 280, 282), radius=28, fill="#7a526f")
    pen.rounded_rectangle((11, 9, 276, 278), radius=25, fill="white")
    pen.rounded_rectangle((17, 15, 270, 272), radius=22, fill="#e2a8d7")
    for y in range(2, 14):
        for x in range(2, 15):
            if (x + y) % 2:
                cx, cy = x * 18, y * 18
                pen.polygon([(cx-8, cy), (cx, cy-8), (cx+8, cy), (cx, cy+8)], "#f4c3e6")
    # Sports jersey with a high collar and two armbands.
    outline = [(110, 30), (178, 30), (185, 60), (225, 72), (268, 125),
               (235, 169), (212, 137), (207, 240), (81, 240), (76, 137),
               (53, 169), (20, 125), (63, 72), (103, 60), (110, 30)]
    pen.line(outline, "white", width=17, joint="curve")
    pen.polygon(outline, "#344f91")
    pen.polygon([(80, 76), (108, 61), (112, 33), (178, 33), (183, 61),
                 (210, 76), (144, 105)], "#24355f")
    pen.line([(73, 82), (144, 111), (215, 82)], "#7ce8ec", width=9, joint="curve")
    pen.line([(80, 105), (144, 130), (208, 105)], "#b9d1ff", width=4)
    pen.line([(44, 99), (74, 129)], "#7ce8ec", width=10)
    pen.line([(244, 99), (214, 129)], "#7ce8ec", width=10)
    pen.line(outline, "#292951", width=5, joint="curve")
    # Reserve the lower left for the game's per-wearer portrait.
    pen.rounded_rectangle((85, 167, 269, 241), 15, fill="#27244f", outline="white", width=4)
    for i, glyph in enumerate(((6, 5, 6, 5, 6), (2, 5, 7, 5, 5),
                               (7, 4, 7, 1, 7), (7, 4, 6, 4, 7))):
        for row, bits in enumerate(glyph):
            for col in range(3):
                if bits & (4 >> col):
                    x, y = 101 + i * 41 + col * 10, 178 + row * 10
                    pen.rectangle((x, y, x + 9, y + 9), fill="#c6fffb")
    tile = art.resize((96, 96), Image.Resampling.LANCZOS).quantize(
        colors=256, method=Image.Quantize.FASTOCTREE)
    output = BytesIO()
    tile.save(output, format="PNG", bits=8, optimize=True)
    return output.getvalue()


if __name__ == "__main__":
    destination = Path(sys.argv[1])
    destination.mkdir()
    for name, draw in (("fabric", _fabric), ("collar", _collar), ("badge", _badge)):
        (destination / (name + ".png")).write_bytes(draw())

"""Cuts the foods, the auto feeder and the letters out of the bottle.

Run:  python tools/slice_letters.py      (needs Pillow and numpy, only to build)

- source/foods.jpg             stamina and buff food: a small picture for the water, and a larger one for the shop
- source/foods_2.jpg           the ones that came later
- source/feeder_letters.jpg    the auto feeder shut and open, a rolled letter, and three ink drawings
- source/parchment.jpg         an empty sheet of parchment and a treasure map
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_arena as arena  # noqa: E402
import slice_items as items  # noqa: E402
import slice_sheets as sheets  # noqa: E402

LETTERS = os.path.join(sheets.ROOT, "sprites", "letters")
FOODS = {"wafer": (30, 24), "krill": (30, 24), "caviar": (30, 26), "spirulina": (30, 24),
         "mosquito": (26, 27), "waxworm": (28, 22), "fireshrimp": (31, 22), "moonjelly": (24, 26)}      # in the water
FOODS_2 = {"tubifex": (26, 26), "beefheart": (26, 26), "glassworm": (32, 22), "clam": (30, 28),
           "plankton": (28, 28), "royaljelly": (24, 28), "eggyolk": (27, 25), "seagrape": (26, 28)}
SHOP = 104, 68                           # and on its card
FEEDER = 122                             # pixels high
SHEET = 440, 610                         # the letter's paper: slice of a window
DRAWING = 190, 130
INK = 74, 44, 30


def screen(img, soft=False):
    """What belongs to the magenta backdrop: only where it reaches in from the border, so glass that shows it stays."""
    a = np.array(img).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    pink = (np.minimum(r, b) - g > (40 if soft else 70)) & (np.minimum(r, b) > (60 if soft else 130)) & (abs(r - b) < 90)
    room = Image.fromarray(np.pad(pink, 1, constant_values=True).astype(np.uint8) * 255).copy()
    ImageDraw.floodfill(room, (0, 0), 128)
    return np.array(room)[1:-1, 1:-1] == 128


def cut(img, soft=False):
    """The picture without it, and without its shine on the edges."""
    out = screen(img, soft)
    a, near = np.array(img).astype(int), out
    for _ in range(4):
        near = sheets.neighbours(near)
    over = np.maximum(np.minimum(a[..., 0], a[..., 2]) - a[..., 1], 0) * (near & ~out)
    a[..., 0] -= over
    a[..., 2] -= over
    return Image.fromarray(np.dstack([a, ~out * 255]).astype(np.uint8), "RGBA")


def trimmed(img):
    return img.crop(img.getchannel("A").getbbox())


def foods(source, names):
    sheet = arena.source(source)
    for n, (name, fit) in enumerate(names.items()):
        a = np.array(cut(arena.cell(sheet, 4, 2, n)))
        pink = (np.minimum(a[..., 0], a[..., 2]).astype(int) - a[..., 1] > 60) & (a[..., 2] > 100)
        a[sheets.neighbours(sheets.neighbours(pink))] = 0        # what shows between its legs too
        img = trimmed(Image.fromarray(a))
        items.shrink(img, fit).save(os.path.join(items.ITEMS, name + ".png"))
        items.shrink(img, SHOP).save(os.path.join(items.ITEMS, name + "_shop.png"))


def feeder(sheet):
    """Both pictures of it from the same frame, so that only the flap and the lamp change."""
    pair = [cut(arena.cell(sheet, 3, 2, n)) for n in (0, 1)]
    boxes = [p.getchannel("A").getbbox() for p in pair]
    wide = max(b[2] - b[0] for b in boxes)
    for name, img, box in zip(("shut", "open"), pair, boxes):
        img = img.crop((box[0], box[1], box[0] + wide, box[1] + max(b[3] - b[1] for b in boxes)))
        a = np.array(img).astype(int)
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        glass = (np.minimum(r, b) - g > 18) & (b > 120) & (a[..., 3] > 0)       # it shows the backdrop: make that water
        light = (a[..., :3] @ (.3, .59, .11))[glass][:, None]
        a[glass, :3] = np.clip(np.array((96, 176, 206)) + (light - 165) * 1.1, 0, 255)
        img = Image.fromarray(a.astype(np.uint8), "RGBA")
        items.shrink(img, (999, FEEDER)).save(os.path.join(items.ITEMS, f"autofeeder_{name}.png"))
        if name == "shut":
            items.shrink(trimmed(img), SHOP).save(os.path.join(items.ITEMS, "autofeeder_shop.png"))


def drawings(sheet):
    """Only the ink: the darker, the more of it."""
    for n, name in ((3, "betta"), (4, "compass"), (5, "lighthouse")):
        a = np.array(arena.cell(sheet, 3, 2, n, 14)).astype(float)
        dark = np.clip((225 - a[..., 0]) / 130, 0, 1)
        img = Image.fromarray((dark * 255).astype(np.uint8))
        img = img.crop(img.point(lambda v: 255 * (v > 90)).getbbox())
        img.thumbnail(DRAWING, Image.LANCZOS)
        out = Image.new("RGBA", img.size, (*INK, 0))
        out.putalpha(img)
        out.save(os.path.join(LETTERS, name + ".png"), optimize=True)


def paper():
    """The two sheets: whole pixels at the edge, for a window can't show a soft one."""
    both = arena.source("parchment")
    for n, name in enumerate(("sheet", "map")):
        img = trimmed(cut(arena.cell(both, 2, 1, n), soft=True))
        img = img.resize(SHEET, Image.LANCZOS)
        a = np.array(img)
        a[..., 3] = (a[..., 3] > 127) * 255
        img = Image.fromarray(a)
        flat = img.convert("RGB").quantize(255, dither=Image.Dither.FLOYDSTEINBERG).convert("RGBA")
        flat.putalpha(img.getchannel("A"))
        flat.save(os.path.join(LETTERS, name + ".png"), optimize=True)


def main():
    os.makedirs(LETTERS, exist_ok=True)
    foods("foods", FOODS)
    foods("foods_2", FOODS_2)
    sheet = arena.source("feeder_letters")
    feeder(sheet)
    drawings(sheet)
    items.shrink(trimmed(cut(arena.cell(sheet, 3, 2, 2))), (92, 70)).save(os.path.join(LETTERS, "rolled.png"))
    paper()


if __name__ == "__main__":
    main()

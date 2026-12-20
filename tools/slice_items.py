"""Cuts the drawn pictures in source/ into the small sprites in sprites/items/.

Run:  python tools/slice_items.py      (needs Pillow and numpy, only to build)

- source/items_pests.webp   algae (two swaying pictures), daphnia, mealworm
- source/items_goods.webp   bloodworm, brine shrimp, castle, grass, red plant, rock (labels are ignored)
- source/crab.webp          the crab raider: a 4 x 4 green-screen sheet, cut to crab_0..15.png

Each picture is found on the sheet, then shrunk to fit its size in FIT (width, height) with its
bottom edge kept, so the decorations still stand on the floor.
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_sheets as sheets  # noqa: E402

ROOT = sheets.ROOT
ITEMS = os.path.join(ROOT, "sprites", "items")
SHEETS = {"items_pests": ["algae_0", "algae_1", "daphnia", "mealworm"],
          "items_goods": ["bloodworm", "brineshrimp", "castle", "grass", "redplant", "rock"]}
FIT = {"algae_0": (60, 56), "algae_1": (60, 56), "daphnia": (21, 24), "mealworm": (30, 12),
       "bloodworm": (27, 18), "brineshrimp": (21, 21), "castle": (114, 117), "grass": (63, 126),
       "redplant": (66, 114), "rock": (84, 51)}
CRAB = 0.5                  # of the crab sheet: about 75 pixels wide


def runs(flags):
    """(start, end) of each stretch of True."""
    out, start = [], None
    for i, on in enumerate(list(flags) + [False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append((start, i))
            start = None
    return out


def pieces(sheet, count):
    """The pictures on a sheet, left to right.  A label under them is a separate band of rows, so
    only the band with the most pixels is read."""
    solid = np.array(sheet.getchannel("A")) > 128
    top, bottom = max(runs(solid.any(axis=1)), key=lambda r: solid[r[0]:r[1]].sum())
    found = []
    for x0, x1 in runs(solid[top:bottom].any(axis=0)):
        rows = runs(solid[top:bottom, x0:x1].any(axis=1))
        found.append((x0, top + rows[0][0], x1, top + rows[-1][1]))
    assert len(found) == count, (len(found), count)
    return found


def shrink(img, fit):
    """Smaller without a halo: colours are averaged under their own weight, then the edge is cut hard."""
    w, h = img.size
    scale = min(fit[0] / w, fit[1] / h)
    size = max(1, round(w * scale)), max(1, round(h * scale))
    a = np.array(img).astype(float)
    alpha = a[..., 3:] / 255
    pre = Image.fromarray(np.dstack([a[..., :3] * alpha, a[..., 3]]).astype(np.uint8), "RGBA")
    s = np.array(pre.resize(size, Image.BOX)).astype(float)
    solid = s[..., 3] >= 128
    rgb = np.clip(s[..., :3] * 255 / np.maximum(s[..., 3:], 1), 0, 255)
    out = np.zeros((size[1], size[0], 4), np.uint8)
    out[solid, :3] = rgb[solid]
    out[solid, 3] = 255
    out[(out[..., :3] == (1, 2, 3)).all(-1) & solid, 2] = 4          # the window key colour
    return Image.fromarray(out)


def main():
    for sheet_name, names in SHEETS.items():
        sheet = Image.open(os.path.join(ROOT, "source", sheet_name + ".webp")).convert("RGBA")
        for name, box in zip(names, pieces(sheet, len(names))):
            img = shrink(sheet.crop(box), FIT[name])
            img.save(os.path.join(ITEMS, name + ".png"))
            print(name, img.size)
    for i, frame in enumerate(sheets.cut("crab", False, CRAB, steady=True)):
        frame.save(os.path.join(ITEMS, f"crab_{i}.png"))
    print("crab", frame.size)


if __name__ == "__main__":
    main()

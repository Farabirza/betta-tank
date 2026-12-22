"""Cuts the drawn pictures in source/ into the small sprites in sprites/items/.

Run:  python tools/slice_items.py      (needs Pillow and numpy, only to build)

- source/algae.webp         the algae: a 4 x 4 green-screen sheet, cut to algae_0..15.png
- source/items_pests.webp   daphnia, mealworm (its two algae pictures are no longer used)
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
SHEETS = {"items_pests": [None, None, "daphnia", "mealworm"],   # None: not used
          "items_goods": ["bloodworm", "brineshrimp", "castle", "grass", "redplant", "rock"]}
FIT = {"daphnia": (21, 24), "mealworm": (30, 12),
       "bloodworm": (27, 18), "brineshrimp": (21, 21), "castle": (114, 117), "grass": (63, 126),
       "redplant": (66, 114), "rock": (84, 51)}
ALGAE = (72, 56)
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


def algae():
    """The 16 algae pictures, without the bubbles drawn beside the plant.  The plant is green too, so
    only pixels close to the screen's own colour are cut, not everything greenish."""
    sheet = np.array(Image.open(os.path.join(ROOT, "source", "algae.webp")).convert("RGBA"))
    ch, cw = sheet.shape[0] // sheets.ROWS, sheet.shape[1] // sheets.COLS
    cells = []
    for row in range(sheets.ROWS):
        for col in range(sheets.COLS):
            cell = sheet[row * ch:(row + 1) * ch, col * cw:(col + 1) * cw].copy()
            screen = np.abs(cell[..., :3].astype(int) - cell[2, 2, :3].astype(int)).sum(-1) < 90
            r, g, b = (cell[..., i].astype(int) for i in range(3))
            blended = (g > 170) & (r < 70) & (b < 80)
            for _ in range(4):                               # which only counts right by the screen
                screen |= sheets.neighbours(screen) & blended
            solid = ~sheets.neighbours(screen)               # and the one-pixel rim it leaves
            solid &= largest(solid)                          # the plant; the bubbles float free of it
            cell[..., 3] = solid * 255
            cell[~solid] = 0
            cells.append(cell)
    ys, xs = np.nonzero(np.any([c[..., 3] > 0 for c in cells], axis=0))
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)    # one box for all, so the base stays put
    return [shrink(Image.fromarray(c).crop(box), ALGAE) for c in cells]


def largest(solid):
    """The biggest connected piece of a mask."""
    todo, best = set(zip(*np.nonzero(solid))), []
    while todo:
        blob = [todo.pop()]
        for y, x in blob:                                    # grows while we walk it
            for p in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if p in todo:
                    todo.remove(p)
                    blob.append(p)
        if len(blob) > len(best):
            best = blob
    out = np.zeros_like(solid)
    out[tuple(zip(*best))] = True
    return out


def main():
    for sheet_name, names in SHEETS.items():
        sheet = Image.open(os.path.join(ROOT, "source", sheet_name + ".webp")).convert("RGBA")
        for name, box in zip(names, pieces(sheet, len(names))):
            if not name:
                continue
            img = shrink(sheet.crop(box), FIT[name])
            img.save(os.path.join(ITEMS, name + ".png"))
            print(name, img.size)
    for i, frame in enumerate(algae()):
        frame.save(os.path.join(ITEMS, f"algae_{i}.png"))
    print("algae", frame.size)
    for i, frame in enumerate(sheets.cut("crab", False, CRAB, steady=True)):
        frame.save(os.path.join(ITEMS, f"crab_{i}.png"))
    print("crab", frame.size)


if __name__ == "__main__":
    main()

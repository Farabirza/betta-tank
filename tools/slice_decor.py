"""Cuts the four decorations in source/decor.jpg into sprites/items/, and makes the soft ones sway.

Run:  python tools/slice_decor.py      (needs Pillow and numpy, only to build)

<kind>.png is the decoration at rest; <kind>_0..15.png is one slow sway of it, for those in SWAY.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_arena as arena  # noqa: E402
import slice_items as items  # noqa: E402

KINDS = ("grass", "redplant", "rock", "castle")       # as they are on the sheet
SCALE = {"grass": .36, "redplant": .36, "rock": .45, "castle": .45}       # a fish fits behind each, or through it
SWAY = {"grass": 9, "redplant": 4}                    # how far the tips move, in pixels; coral is stiff
FRAMES = 16
FOOT = .30                                            # this much from the bottom stands still


def sway(img, reach, n):
    """The picture with each row pushed aside: more towards the top, and the tips a little behind."""
    a = np.array(img)
    out = np.zeros_like(a)
    still = a.shape[0] * (1 - FOOT)
    for y, row in enumerate(a):
        up = max(0.0, 1 - y / still)
        out[y] = np.roll(row, round(reach * up ** 1.3 * math.sin(math.tau * n / FRAMES - 1.4 * up)), axis=0)
    return Image.fromarray(out)


def main():
    sheet = arena.source("decor")
    for n, kind in enumerate(KINDS):
        img = arena.cut(arena.cell(sheet, 2, 2, n))
        img = img.crop(img.getchannel("A").getbbox())
        img = items.shrink(img, (img.width * SCALE[kind], img.height * SCALE[kind]))
        reach = SWAY.get(kind, 0)
        if not reach:                                 # no scraps floating beside it (the feathery plants are all scraps)
            a = np.array(img)
            a[~items.largest(a[..., 3] > 0)] = 0
            img = Image.fromarray(a)
        wide = Image.new("RGBA", (img.width + 2 * reach, img.height))        # room to sway in
        wide.paste(img, (reach, 0))
        arena.save(os.path.join(items.ITEMS, kind), wide)
        for i in range(FRAMES if reach else 0):
            arena.save(os.path.join(items.ITEMS, f"{kind}_{i}"), sway(wide, reach, i))
        print(kind, wide.size)


if __name__ == "__main__":
    main()

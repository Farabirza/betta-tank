"""Cuts the bottle and the treasure chest in source/surprise.jpg into sprites/items/, and brings them to life.

Run:  python tools/slice_surprise.py      (needs Pillow and numpy, only to build)

For each: <kind>.png is it closed, <kind>_open.png what you see when you click it, and <kind>_0..11.png the
bottle rocking in the current, or a glint running over the chest.
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_arena as arena  # noqa: E402
import slice_items as items  # noqa: E402

KINDS = ("bottle", "chest")            # a row each on the sheet: closed, open
TALL = {"bottle": 92, "chest": 84}     # the closed one, in pixels
FRAMES = 12
ROCK = 7                               # degrees each way


def trimmed(img, scale, box=None):
    img = img.crop(box or img.getchannel("A").getbbox())
    return items.shrink(img, (img.width * scale, img.height * scale))


def rocking(img, scale):
    """Turned while it is still large, so the pixels stay crisp."""
    turned = [img.rotate(ROCK * math.sin(math.tau * n / FRAMES), Image.BICUBIC) for n in range(FRAMES)]
    boxes = [t.getchannel("A").getbbox() for t in turned]
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    return [trimmed(t, scale, box) for t in turned]


def glinting(img):
    """A slanted band of light from left to right, brightest on the gold; the first and last are plain."""
    a = np.array(img).astype(float)
    y, x = np.mgrid[:img.height, :img.width]
    gold = np.clip((a[..., 0] - a[..., 2] - 90) / 90, .15, 1)
    out = []
    for n in range(FRAMES):
        at = (img.width + img.height * .5 + 24) * n / (FRAMES - 1) - 12
        light = np.clip(1 - np.abs(x + y * .5 - at) / 9, 0, 1) * gold * .75
        b = a.copy()
        b[..., :3] += (np.array((255, 250, 215)) - b[..., :3]) * light[..., None]
        out.append(Image.fromarray(b.clip(0, 255).astype(np.uint8), "RGBA"))
    return out


def main():
    sheet = arena.source("surprise")
    for row, kind in enumerate(KINDS):
        closed, opened = (arena.cut(arena.cell(sheet, 2, 2, row * 2 + n)) for n in range(2))
        box = closed.getchannel("A").getbbox()
        scale = TALL[kind] / (box[3] - box[1])
        still = trimmed(closed, scale)
        frames = rocking(closed, scale) if kind == "bottle" else glinting(still)
        for name, img in ((kind, still), (kind + "_open", trimmed(opened, scale)),
                          *((f"{kind}_{n}", f) for n, f in enumerate(frames))):
            arena.save(os.path.join(items.ITEMS, name), img)
        print(kind, still.size, frames[0].size)


if __name__ == "__main__":
    main()

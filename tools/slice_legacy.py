"""Cuts what a farewell and the aquarium's rank need, and makes their sounds.

Run:  python tools/slice_legacy.py      (needs Pillow and numpy, only to build)

- source/farewell.jpg         the rice paddy at sunset
- source/farewell_props.jpg   three decorations that come with a rank, the bag closed and open, and the rice
                              a fish disappears behind
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import buff_effects as effects  # noqa: E402
import slice_arena as arena  # noqa: E402
import slice_items as items  # noqa: E402
import slice_sheets as sheets  # noqa: E402

DECOR = {"stonelamp": (0, .235), "moongate": (1, .33), "goldbetta": (2, .27)}      # which on the sheet, and how large
BAG, RICE = .42, .36
COLUMNS = (0, .25, .668, 1)              # the gaps on the sheet, which are not at its thirds


def cells():
    sheet = arena.source("farewell_props")
    out = []
    for n in range(6):
        left, right = (round(COLUMNS[n % 3 + k] * sheet.width) for k in (0, 1))
        half = sheet.height // 2
        a = np.array(arena.cut(sheet.crop((left + 6, n // 3 * half + 6, right - 6, (n // 3 + 1) * half - 6))))
        a[~sheets.neighbours(items.largest(sheets.neighbours(a[..., 3] > 0)))] = 0
        img = Image.fromarray(a)
        out.append(img.crop(img.getchannel("A").getbbox()))
    return out


def small(img, scale):
    return items.shrink(img, (img.width * scale, img.height * scale))


def clear(img):
    """See-through where there is only bag and water; its edge, its shine and the ribbon stay."""
    a = np.array(img).astype(float)
    red, green, blue = a[..., 0], a[..., 1], a[..., 2]
    solid = a[..., 3] > 0
    inner = solid.copy()
    for _ in range(3):
        inner[1:-1, 1:-1] = inner[1:-1, 1:-1] & inner[:-2, 1:-1] & inner[2:, 1:-1] & inner[1:-1, :-2] & inner[1:-1, 2:]
    film = inner & (blue > red - 10) & (blue > 130)
    shine = film & (a[..., :3].min(-1) > 236)
    a[film, 3] = np.where(blue[film] - red[film] > 60, 118, 78)
    a[shine, 3] = 215
    a[film & ~shine, :3] = a[film & ~shine, :3] * .75 + 63
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def glints():
    """An elder's: small golden stars that open and close round it."""
    rng = np.random.default_rng(5)
    stars = [(rng.uniform(.08, .92), rng.uniform(.1, .9), rng.integers(0, 16)) for _ in range(7)]
    for n in range(24):
        img = np.zeros((40, 60, 4), np.uint8)
        for x, y, since in stars:
            age = n - since
            if not 0 <= age < 8:
                continue
            reach = (0, 1, 2, 2, 2, 1, 1, 0)[age]
            cx, cy = int(3 + x * 53), int(4 + y * 32 - age / 3)
            for d in range(-reach, reach + 1):
                img[cy + d, cx] = img[cy, cx + d] = (255, 210, 74, 255)
            img[cy, cx] = (255, 250, 214, 255)
        Image.fromarray(img).resize((180, 120), Image.NEAREST).save(os.path.join(items.ITEMS, f"elder_{n}.png"), optimize=True)


def sounds():
    """A farewell, a star, and the chord of a new rank."""
    bell = effects.bell
    effects.make("farewell", 3.4, .5, lambda t, n, s_: sum(bell(t, s, p, 1.5) for s, p in
                 ((0, 523.3), (.28, 659.3), (.56, 784), (.95, 1046.5), (1.4, 880), (1.75, 784), (2.1, 659.3), (2.1, 1046.5))))
    effects.make("star", .7, .45, lambda t, n, s_: bell(t, 0, 1318.5, 5) + bell(t, .07, 1975.5, 5))
    effects.make("rank", 2.4, .55, lambda t, n, s_: sum(bell(t, s, p, 1.9) for s, p in
                 ((0, 523.3), (.12, 659.3), (.24, 784), (.36, 1046.5), (.7, 784), (.7, 1046.5), (.7, 1318.5), (.7, 1568))))


def main():
    parts = cells()
    for kind, (n, scale) in DECOR.items():
        img = small(parts[n], scale)
        if kind == "stonelamp":                                  # its window has a back wall, lit by the flame
            a = np.array(img)
            hole = a[..., 3] == 0
            y0, y1, x0, x1 = (round(part * size) for part, size in ((.25, a.shape[0]), (.45, a.shape[0]), (.3, a.shape[1]), (.7, a.shape[1])))
            inside = np.zeros_like(hole)
            inside[y0:y1, x0:x1] = hole[y0:y1, x0:x1]
            a[inside] = (92, 44, 24, 255)
            img = Image.fromarray(a)
        arena.save(os.path.join(items.ITEMS, kind), img)
        print(kind, img.size)
    for name, n, scale in (("bag_shut", 3, BAG), ("bag_open", 4, BAG), ("rice", 5, RICE)):
        img = small(parts[n], scale)
        img = clear(img) if n < 5 else img
        img.save(os.path.join(arena.OUT, name + ".png"), optimize=True)
        print(name, img.size)
    arena.place("farewell", "farewell")
    glints()
    sounds()


if __name__ == "__main__":
    main()

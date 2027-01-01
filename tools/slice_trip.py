"""Cuts the painted places of the expeditions in source/ to size, into sprites/arena/.

Run:  python tools/slice_trip.py      (needs Pillow and numpy, only to build)

Each place has a number, from 1 in source/ and from 0 in sprites/:
- source/trip_far_N.jpg    the water behind them; trip_near_N.jpg the ground in front
- source/trip_boss_N.jpg   who rules there, facing left; it gets its swimming here
- source/trip_props.jpg    what they come across, and trip_props_2.jpg what only some places have
"""
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_arena as arena  # noqa: E402
import slice_sheets as sheets  # noqa: E402

H = 270                                   # as high as their window
PROPS = (("coins", 58), ("food", 54), ("jar", 62), ("chest", 62), ("net", 84), ("thorns", 78), ("rest", 50))      # and how high each is
MORE = (("trunk", 66), ("jelly", 88), ("clam", 66), ("statue", 84))
BOSSES, FRAMES = ((190, 0), (200, 0), (232, 4), (158, 0)), 8      # how long each is, how far its whole body waves (an eel), and pictures of it swimming


def cut(img):
    """Without its screen, also where that shows through a hole."""
    a = np.array(img.convert("RGB")).astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    solid = ~((np.minimum(r, b) - g > 60) & (np.abs(r - b) < 90))
    for _ in range(2):                                   # the pinkish rim
        rim = solid & sheets.neighbours(~solid) & (np.minimum(r, b) - g > 12)
        solid &= ~rim
    return Image.fromarray(np.dstack([a.astype(np.uint8), (solid * 255).astype(np.uint8)]), "RGBA")


def endless(img, blend):
    """Its right end fades into its left one, so it can be laid end to end."""
    a = np.array(img).astype(float)
    wide = a.shape[1] - blend
    share = np.linspace(0, 1, blend)[None, :, None]
    a[:, :blend] = a[:, wide:] * (1 - share) + a[:, :blend] * share
    return Image.fromarray(a[:, :wide].round().astype(np.uint8), img.mode)


def sway(img, n, eel=0):
    """Swimming: a wave runs down it, and only the tail goes far."""
    a, room = np.array(img), 8 + eel
    out = np.zeros((a.shape[0] + 2 * room, *a.shape[1:]), np.uint8)
    for x in range(a.shape[1]):
        tail = x / a.shape[1]
        y = room + round(6 * tail ** 2 * math.sin(math.tau * n / FRAMES - 3 * tail) + eel * tail * math.sin(math.tau * n / FRAMES - 8 * tail))
        out[y:y + a.shape[0], x] = a[:, x]
    return Image.fromarray(out)


def place(n):
    far = arena.source(f"trip_far_{n + 1}")
    arena.save(f"trip_far_{n}", endless(far.resize((round(far.width * H / far.height), H), Image.BOX), 60))
    near = cut(arena.source(f"trip_near_{n + 1}"))
    near = arena.shrink(near, H / near.height, (0, 0, near.width, near.height))
    a = np.array(near)
    near = Image.fromarray(np.hstack([a, a[:, ::-1]]))                    # and back again: no seam
    arena.save(f"trip_near_{n}", near.crop((0, near.getchannel("A").getbbox()[1], near.width, H)))
    boss, (long, eel) = cut(arena.source(f"trip_boss_{n + 1}")), BOSSES[n]
    box = boss.getchannel("A").getbbox()
    boss = arena.shrink(boss, long / (box[2] - box[0]))
    for k in range(FRAMES):
        arena.save(f"trip_boss_{n}_{k}", sway(boss, k, eel))


def props(name, cols, rows, things):
    sheet = arena.source(name)
    for n, (name, high) in enumerate(things):
        prop = cut(arena.cell(sheet, cols, rows, n))
        box = prop.getchannel("A").getbbox()
        arena.save("trip_" + name, arena.shrink(prop, high / (box[3] - box[1])))


def main():
    for n in range(len(BOSSES)):
        place(n)
    props("trip_props", 4, 2, PROPS)
    props("trip_props_2", 2, 2, MORE)


if __name__ == "__main__":
    main()

"""Cuts the pictures made later: six more decorations, the prawn, the wild crab and the feeding cursor.

Run:  python tools/slice_more.py      (needs Pillow and numpy, only to build)

- source/decor_2.jpg       three things that float and three that stand on the ground
- source/prawn.jpg         walking twice, crouching and leaping: every other pose is made from these
- source/ghostcrab.webp    your red crab, in the colours of a crab from the rice fields: the wild one
- source/feeder.jpg        the jar of food; it is on a grid of its own, which is found again here
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_arena as arena  # noqa: E402
import slice_items as items  # noqa: E402
import slice_sheets as sheets  # noqa: E402
from slice_decor import sway  # noqa: E402

ITEMS = items.ITEMS
DECOR = {"island": .36, "lantern": .28, "lily": .36, "wreck": .44, "driftwood": .44, "amphora": .42}     # as on the sheet
FLOATING = ("island", "lantern", "lily")
PRAWN = .092                             # of its sheet
MUD = ((14, 11, 16), (44, 34, 38), (84, 66, 54), (134, 110, 78), (196, 174, 130))        # the wild crab, dark to light
JAR = 32                                 # a Windows cursor


def dangle(img, reach, n, top):
    """What hangs below `top` (a part of its height) swings, the tips most and a little later."""
    a, still = np.array(img), img.height * top
    out = np.zeros_like(a)
    for y, row in enumerate(a):
        down = max(0.0, (y - still) / (img.height - still))
        out[y] = np.roll(row, round(reach * down ** 1.2 * math.sin(math.tau * n / 16 - 1.6 * down)), axis=0)
    return Image.fromarray(out)


def decorations():
    sheet = arena.source("decor_2")
    for n, (kind, scale) in enumerate(DECOR.items()):
        img = arena.cut(arena.cell(sheet, 3, 2, n))
        img = img.crop(img.getchannel("A").getbbox())
        img = items.shrink(img, (img.width * scale, img.height * scale))
        a = np.array(img)
        if kind != "lily":                                      # no scraps beside it (its roots are thin, and torn loose)
            a[~sheets.neighbours(items.largest(sheets.neighbours(a[..., 3] > 0)))] = 0
        img = Image.fromarray(a)
        if kind in FLOATING:                                    # room to swing in
            wide = Image.new("RGBA", (img.width + 12, img.height))
            wide.paste(img, (6, 0))
            img = wide
            for i in range(16):
                arena.save(os.path.join(ITEMS, f"{kind}_{i}"), dangle(img, 6, i, {"island": .62, "lantern": .74, "lily": .38}[kind]))
        arena.save(os.path.join(ITEMS, kind), img)
        print(kind, img.size)


def prawn():
    sheet = arena.source("prawn")
    poses = []
    for n in range(4):
        img = arena.cut(arena.cell(sheet, 2, 2, n))
        a = np.array(img)
        a[~sheets.drop_specks(a[::4, ::4, 3] > 0).repeat(4, 0).repeat(4, 1)[:a.shape[0], :a.shape[1]]] = 0
        poses.append(Image.fromarray(a))
    folder = os.path.join(sheets.ROOT, "sprites", "helpers", "prawn")
    os.makedirs(folder, exist_ok=True)
    boxes = [p.getchannel("A").getbbox() for p in poses]
    wide, high = max(b[2] - b[0] for b in boxes[:2]), max(b[3] - b[1] for b in boxes[:2])

    def small(img, size, floor=1):
        """In the middle of a picture this large, and standing at its bottom (floor 1) or not (.5)."""
        img = img.crop(img.getchannel("A").getbbox())
        img = items.shrink(img, (img.width * PRAWN, img.height * PRAWN))
        out = Image.new("RGBA", size)
        out.paste(img, ((size[0] - img.width) // 2, round((size[1] - img.height) * floor)))
        return out

    size = round(wide * PRAWN) + 8, round(high * PRAWN) + 3
    walk = [small(p, size) for p in poses[:2]]
    for i in range(16):
        a = np.array(walk[i // 2 % 2])
        up = i // 2 % 2                                         # it bobs a little, and its feelers wave
        out = np.zeros_like(a)
        out[:a.shape[0] - up] = a[up:]
        for y in range(16):
            out[y] = np.roll(out[y], round(2.4 * (1 - y / 16) * math.sin(math.tau * i / 16)), axis=0)
        arena.save(os.path.join(folder, f"swim_{i}"), Image.fromarray(out))
    square = (round(max(b[2] - b[0] for b in boxes) * PRAWN * 1.06) + 4,) * 2
    for i, img in enumerate((poses[2], poses[3], poses[3].rotate(-38, Image.BICUBIC, True), poses[3].rotate(-74, Image.BICUBIC, True))):
        a = np.array(img)
        a[..., 3] = np.where(a[..., 3] > 127, 255, 0)
        done = small(Image.fromarray(a), square if i else size, .5 if i else 1)
        arena.save(os.path.join(folder, f"leap_{i}"), done)
        print("leap", i, done.size)
    path = os.path.join(sheets.ROOT, "sprites", "helpers", "meta.json")
    with open(path, encoding="utf-8") as f:
        meta = json.load(f)
    meta["prawn"] = {"size": list(size)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print("prawn", size)


def wild_crab():
    for i, img in enumerate(sheets.cut("ghostcrab", False, items.CRAB, steady=True)):
        a = np.array(img).astype(float)
        light = (a[..., :3] @ (.45, .42, .13)) / 255
        light = np.clip((light - .06) * 1.25, 0, 1) ** 1.15
        out = np.dstack([np.interp(light, np.linspace(0, 1, 5), [c[k] for c in MUD]) for k in range(3)] + [a[..., 3]])
        pale = (a[..., :3].min(-1) > 200) & (a[..., 3] > 0)      # the glint in its eyes
        out[pale, :3] = 235
        solid = a[..., 3] > 0
        edge = solid & ~np.pad(solid, 1)[:-2, 1:-1]              # light from above, so it shows on a dark wallpaper
        out[edge, :3] = MUD[3]
        out[~solid] = 0
        Image.fromarray(out.astype(np.uint8)).save(os.path.join(ITEMS, f"crab_{i}.png"))
    print("crab", img.size)


def feeder():
    """The jar has large square pixels: one of each is all it takes."""
    img = np.array(arena.cut(arena.source("feeder")))
    ys, xs = np.nonzero(img[..., 3] > 0)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    edges = np.abs(np.diff(img[..., :3].astype(int), axis=1)).sum((0, 2))[x0:x1]
    step = max(np.arange(28, 36, .05), key=lambda s: sum(edges[int(k * s) - 2:int(k * s) + 2].max(initial=0) for k in range(1, int((x1 - x0) / s))) / ((x1 - x0) // s))
    across, down = round((x1 - x0) / step), round((y1 - y0) / step)
    print("feeder", across, down, step)
    out = Image.new("RGBA", (across, down))
    for y in range(down):
        for x in range(across):
            part = img[int(y0 + (y + .3) * (y1 - y0) / down):int(y0 + (y + .7) * (y1 - y0) / down),
                       int(x0 + (x + .3) * (x1 - x0) / across):int(x0 + (x + .7) * (x1 - x0) / across)].reshape(-1, 4)
            if (part[:, 3] > 0).mean() > .5:
                out.putpixel((x, y), (*(int(v) for v in np.median(part[part[:, 3] > 0], 0)[:3]), 255))
    return out


def cursor():
    jar = feeder()
    a = np.array(jar)
    left = next(x for x in range(jar.width) if (a[..., 3] > 0)[:, x].sum() > 5)           # the jar itself, not all that falls out
    jar = jar.crop((left, 0, left + JAR // 2, JAR // 2))
    pictures = [jar.resize((size, size), Image.NEAREST) for size in (JAR, JAR * 2)]      # the large one for a screen that is scaled up
    path = os.path.join(ITEMS, "feeder.cur")
    pictures[1].save(path, format="ICO", sizes=[(JAR, JAR), (JAR * 2, JAR * 2)], append_images=pictures[:1], bitmap_format="bmp")
    with open(path, "rb") as f:
        data = bytearray(f.read())
    data[2] = 2                                                  # not an icon but a cursor
    for k in range(data[4]):                                     # where the food falls, in each size
        at = 6 + 16 * k
        size = data[at]
        spot = round(size * .06), round(size * .9)
        data[at + 4:at + 8] = spot[0].to_bytes(2, "little") + spot[1].to_bytes(2, "little")
    with open(path, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    decorations()
    prawn()
    wild_crab()
    cursor()

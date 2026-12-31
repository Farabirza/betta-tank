"""Cuts the pictures made later: six more decorations, the prawn, the shells, the wild crab and the feeding cursor.

Run:  python tools/slice_more.py      (needs Pillow and numpy, only to build)

- source/decor_2.jpg       three things that float and three that stand on the ground
- source/prawn.webp        sixteen strokes of its swim; its leaps are made from them
- source/snail_shell.webp, hermit_shell.webp   pulled into the shell, when you pick one up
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
RIM = .45                                # of the island: no roots above it
FLOATING = ("island", "lantern", "lily")
PRAWN = .285                             # of its sheet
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


def hang(img, reach, n):
    """The island: the rock and its tree stay as they are, and only the thin roots under its rim swing, each from where it grows."""
    a = np.array(img)
    solid = a[..., 3] > 0
    core = solid
    for _ in range(3):                                          # what is thin is gone after this
        core = ~sheets.neighbours(~core)
    body = items.largest(core)
    for _ in range(4):
        body = sheets.neighbours(body)
    loose = solid & ~body
    loose[:round(img.height * RIM)] = False
    out = a.copy()
    out[loose] = 0
    columns = np.nonzero(loose.any(0))[0]
    for group in np.split(columns, np.nonzero(np.diff(columns) > 5)[0] + 1):     # one root, or a few side by side
        part = np.zeros_like(loose)
        part[:, group[0]:group[-1] + 1] = loose[:, group[0]:group[-1] + 1]
        rows = np.nonzero(part.any(1))[0]
        top, long = rows[0], max(rows[-1] - rows[0], 1)
        for y in rows:
            down = (y - top) / long
            push = round(reach * down * math.sin(math.tau * n / 16 - 1.2 * down + group[0] / 40))
            for x in np.nonzero(part[y])[0]:
                if 0 <= x + push < img.width and not out[y, x + push, 3]:        # behind the rock
                    out[y, x + push] = a[y, x]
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
                arena.save(os.path.join(ITEMS, f"{kind}_{i}"), hang(img, 4, i) if kind == "island" else dangle(img, 6, i, {"lantern": .74, "lily": .38}[kind]))
        arena.save(os.path.join(ITEMS, kind), img)
        print(kind, img.size)


def prawn():
    """Sixteen steps as drawn; the leaps are the same prawn, tipped up and down."""
    sheet = np.array(Image.open(os.path.join(sheets.ROOT, "source", "prawn.webp")).convert("RGB")).astype(int)
    high, wide = sheet.shape[0] // 4, sheet.shape[1] // 4
    steps = []
    for n in range(16):
        a = sheet[n // 4 * high:(n // 4 + 1) * high, n % 4 * wide:(n % 4 + 1) * wide].copy()
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        solid = ~((g - np.maximum(r, b) > 60) & (g > 110))
        a[..., 1] = np.minimum(g, np.maximum(r, b) + 24)         # it is a greenish animal, but not as green as the screen
        solid = sheets.drop_specks(solid)
        steps.append(np.dstack([a * solid[..., None], solid * 255]).astype(np.uint8))
    ys, xs = np.nonzero(np.any([s[..., 3] > 0 for s in steps], axis=0))
    box = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1         # one box for all, so it stays put

    def small(img):
        """Its feelers are thin: a pixel that is a third full counts."""
        size = round(img.width * PRAWN), round(img.height * PRAWN)
        a = np.array(img).astype(float)
        a[..., :3] *= a[..., 3:] / 255
        planes = [np.array(Image.fromarray(a[..., k].astype(np.float32), "F").resize(size, Image.BOX)) for k in range(4)]
        solid = planes[3] > 84
        rgb = [np.where(solid, p / np.maximum(planes[3], 1) * 255, 0) for p in planes[:3]]
        return Image.fromarray(np.dstack([*rgb, solid * 255]).clip(0, 255).astype(np.uint8), "RGBA")

    folder = os.path.join(sheets.ROOT, "sprites", "helpers", "prawn")
    os.makedirs(folder, exist_ok=True)
    for i, step in enumerate(steps):
        done = small(Image.fromarray(step).crop(box))
        arena.save(os.path.join(folder, f"swim_{i}"), done)
    size = done.size
    side = round(math.hypot(box[2] - box[0], box[3] - box[1]))
    for i, (step, angle) in enumerate(((8, -9), (0, 40), (4, 0), (12, -38))):       # crouching with its tail tucked in, up, level, down
        img = Image.fromarray(steps[step]).crop(box)
        room = Image.new("RGBA", (side, side))
        room.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
        done = small(room.rotate(angle, Image.NEAREST))
        if not i:                                                # that one still stands on the ground
            done = done.crop(done.getbbox())
            stood = Image.new("RGBA", (max(size[0], done.width), size[1]))
            stood.paste(done, ((stood.width - done.width) // 2, size[1] - done.height))
            done = stood
        arena.save(os.path.join(folder, f"leap_{i}"), done)
        print("leap", i, done.size)
    path = os.path.join(sheets.ROOT, "sprites", "helpers", "meta.json")
    with open(path, encoding="utf-8") as f:
        meta = json.load(f)
    meta["prawn"] = {"size": list(size)}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    print("prawn", size)


SHELLS = {"snail": 40, "hermit": 52}      # how wide each is in the tank, to match the one walking about


def shells():
    """sprites/helpers/<kind>/shell.png, facing right."""
    for kind, wide in SHELLS.items():
        cell = np.array(Image.open(os.path.join(sheets.ROOT, "source", f"{kind}_shell.webp")).convert("RGB"))
        rgb, solid = sheets.key_out(cell)
        solid = sheets.drop_specks(solid)
        rgb = rgb.astype(float)
        if kind == "snail":                    # painted warmer than the one that walks: give it those colours
            walking = np.array(Image.open(os.path.join(sheets.ROOT, "source", "snail.webp")).convert("RGB"))
            theirs, there = sheets.key_out(walking[:165, :245])
            want = theirs[there].astype(float)
            rgb = (rgb - rgb[solid].mean(0)) * want.std(0) / rgb[solid].std(0) + want.mean(0)
        img = Image.fromarray(np.dstack([np.clip(rgb, 0, 255) * solid[..., None], solid * 255]).astype(np.uint8), "RGBA")
        img = img.crop(img.getbbox())
        a = np.array(img.resize((wide, round(img.height * wide / img.width)), Image.BOX)).astype(float)
        keep = a[..., 3] >= 128
        colour = np.clip(a[..., :3] * 255 / np.maximum(a[..., 3:], 1), 0, 255).astype(np.uint8)
        flat = np.array(Image.fromarray(colour).quantize(64, method=Image.MEDIANCUT, dither=Image.NONE).convert("RGBA"))
        flat[~keep] = 0
        flat[keep, 3] = 255
        flat[(flat[..., :3] == (1, 2, 3)).all(-1) & keep, 2] = 4       # the window key colour
        Image.fromarray(np.pad(flat, ((1, 1), (1, 1), (0, 0)))).save(os.path.join(sheets.ROOT, "sprites", "helpers", kind, "shell.png"))
        print(kind, "shell", img.size)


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
    shells()
    wild_crab()
    cursor()

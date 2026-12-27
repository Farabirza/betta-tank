"""Cuts the painted places and props in source/ to size, into sprites/arena/.

Run:  python tools/slice_arena.py      (needs Pillow and numpy, only to build)

Everything you see in a show, a match, a race and training is painted, but for the finish line: that and the
sounds are made by tools/arena_art.py.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_sheets as sheets  # noqa: E402

OUT = os.path.join(sheets.ROOT, "sprites", "arena")
SOURCE = os.path.join(sheets.ROOT, "source")
W, H = 664, 384                          # a backdrop: a little larger than its window, so it can shake
MOONLIT = (.36, .44, .74)                # the last course is swum at night


def source(name):
    path = next(p for p in (os.path.join(SOURCE, name + end) for end in (".jpg", ".webp", ".png")) if os.path.exists(p))
    return Image.open(path).convert("RGB")


def save(name, img, colours=255):
    """With few colours, to keep the file small."""
    if img.mode == "RGBA":
        alpha = img.getchannel("A")
        flat = img.convert("RGB").quantize(colours, dither=Image.Dither.NONE).convert("RGB")
        img = Image.composite(flat, Image.new("RGB", img.size), alpha).convert("RGBA")
        img.putalpha(alpha)
        if img.getcolors(256):
            img = img.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    else:
        img = img.quantize(colours, dither=Image.Dither.NONE)
    img.save(os.path.join(OUT, name + ".png"), optimize=True)


def tinted(img, by):
    a = np.array(img).astype(float)
    a[..., :3] *= by
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), img.mode)


def place(name, to, side=.5):
    """A whole view, trimmed at the sides to fit.  side: how much of that comes off the left."""
    img = source(name)
    img = img.resize((round(img.width * H / img.height), H), Image.BOX)
    x = round((img.width - W) * side)
    save(to, img.crop((x, 0, x + W, H)))


def cut(img):
    """The picture without its screen."""
    rgb, solid = sheets.cut_out(np.dstack([np.array(img), np.full((img.height, img.width), 255, np.uint8)]))
    return Image.fromarray(np.dstack([rgb, (solid * 255).astype(np.uint8)]), "RGBA")


def shrink(img, scale, box=None):
    """Smaller, with hard edges.  box: keep this part of it, else only what is solid."""
    if box is None:
        box = img.getchannel("A").getbbox()
    img = img.crop(box)
    size = max(1, round(img.width * scale)), max(1, round(img.height * scale))
    a = np.array(img).astype(float)
    a[..., :3] *= a[..., 3:] / 255                    # so the screen does not leak into the edges
    planes = [np.array(Image.fromarray(a[..., k].astype(np.float32), "F").resize(size, Image.BOX)) for k in range(4)]
    solid = planes[3] >= 128
    rgb = [np.where(solid, p / np.maximum(planes[3], 1) * 255, 0) for p in planes[:3]]
    return Image.fromarray(np.dstack([*rgb, solid * 255]).clip(0, 255).astype(np.uint8), "RGBA")


def outlined(img, colour=(58, 30, 24, 255)):
    wide = Image.new("RGBA", (img.width + 4, img.height + 4))
    wide.paste(img, (2, 2))
    around = wide.getchannel("A").filter(ImageFilter.MaxFilter(3))
    out = Image.composite(Image.new("RGBA", wide.size, colour), Image.new("RGBA", wide.size), around)
    out.alpha_composite(wide)
    return out


def cell(sheet, cols, rows, n, inset=6):
    wide, tall = sheet.width / cols, sheet.height / rows
    x, y = n % cols * wide, n // cols * tall
    return sheet.crop((round(x) + inset, round(y) + inset, round(x + wide) - inset, round(y + tall) - inset))


def courses():
    for n in range(4):
        far, near = source(f"race_far_{n + 1}"), cut(source(f"race_near_{n + 1}"))
        size = round(far.width * H / far.height), H
        far = far.resize(size, Image.BOX)
        if n == 3:
            far, near = tinted(far, MOONLIT), tinted(near, (.62, .66, .95))
        else:                                         # hazier, so the fish stand out
            far = Image.blend(far, Image.new("RGB", far.size, far.resize((1, 1), Image.BOX).getpixel((0, 0))), (.28, .42, .42)[n])
        save(f"far_{n}", far)
        near = shrink(near, H / near.height, (0, 0, near.width, near.height))
        save(f"near_{n}", near.crop((0, near.getchannel("A").getbbox()[1], near.width, H)))


def show():
    place("show_stage", "theatre", 0)
    place("show_stage_dim", "theatre_dim", 0)
    faces = source("show_judges")
    for judge in range(3):
        cells = [cut(cell(faces, 4, 3, judge * 4 + n)) for n in range(4)]
        boxes = [c.getchannel("A").getbbox() for c in cells]
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        for mood, c in enumerate(cells):
            save(f"judge_{judge}_{mood}", shrink(c, 88 / (box[3] - box[1]), box))
    props = source("show_props")
    curtain, desk, rosette, paddle, podium, lamp = (cut(cell(props, 3, 2, n)) for n in range(6))
    box = curtain.getchannel("A").getbbox()
    half = curtain.crop((box[0] + 2, box[1] + 2, box[2] - 2, box[3])).resize((344, 376), Image.NEAREST)
    save("curtain_0", half)
    save("curtain_1", half.transpose(Image.FLIP_LEFT_RIGHT))
    save("desk", shrink(desk, 140 / 361))
    save("rosette", shrink(rosette, .2))
    paddle = shrink(paddle, .3)
    save("paddle_0", paddle)
    save("paddle_1", tinted(paddle, (1.03, .88, .52)))
    save("podium", shrink(podium, .96))
    save("lamp", shrink(lamp, .36))


def gym():
    place("gym", "gym")
    props = source("gym_props")
    for n, x in enumerate((168, 488, 790, 1130)):     # by where the chain hangs from
        save(f"bag_{n}", shrink(cut(props.crop((x - 60, 40, x + 150, 345))), .62, (0, 0, 210, 305)))
    ring = cut(props.crop((80, 425, 260, 660)))
    box = ring.getchannel("A").getbbox()
    for name, scale in (("hoop", .5), ("ring", .16)):
        small = shrink(ring, scale, box)
        if name == "ring":                            # tiny, and over busy corals: brighter, with a dark edge
            small = outlined(tinted(small, (1.5, 1.45, 1.1)))
        middle = small.width // 2
        save(name + "_back", small.crop((0, 0, middle, small.height)))
        save(name + "_front", small.crop((middle, 0, small.width, small.height)))
    save("boulder", shrink(cut(cell(props, 4, 2, 5)), .5))
    save("pearl", shrink(cut(cell(props, 4, 2, 6)), .8))


def trophies():
    sheet = source("trophies")
    for level in range(4):
        for row, kind in enumerate(("cup", "race", "medal")):
            img = cut(cell(sheet, 4, 3, row * 4 + level))
            for size, tall in (("", 84), ("_small", 40)):
                box = img.getchannel("A").getbbox()
                save(f"{kind}_{level}{size}", shrink(img, tall / (box[3] - box[1]), box))


def blows():
    sheet = source("hit_burst")
    for size, scale in enumerate((.42, .62, .9)):
        for n in range(8):
            img = cut(cell(sheet, 4, 2, n, 8))
            save(f"hit_{size}_{n}", shrink(img, scale, (0, 0, img.width, img.height)), 64)


def crowd():
    """The front row, from behind, each in the middle of a strip as wide as the next."""
    sheet = source("crowd")
    for n in range(8):
        img = shrink(cut(cell(sheet, 4, 2, n)), .13 if n == 1 else .115)       # the puffer is short
        strip = Image.new("RGBA", (72, img.height))
        strip.paste(img, ((72 - img.width) // 2, 0))
        save(f"fan_{n}", strip, 64)


def main():
    os.makedirs(OUT, exist_ok=True)
    for n in range(4):
        place(f"arena_{n + 1}", f"level_{n}")
    courses()
    show()
    gym()
    trophies()
    blows()
    crowd()
    img = source("fish_care")                          # a strip of it, with the bed
    save("care", img.crop((0, 270, 1344, 670)).resize((860, 256), Image.BOX))


if __name__ == "__main__":
    main()

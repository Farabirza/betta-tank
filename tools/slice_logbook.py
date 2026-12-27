"""Makes the logbook the main window looks like, in sprites/book/, from source/logbook.jpg and
source/logbook_pieces.jpg.

Run:  python tools/slice_logbook.py      (needs Pillow and numpy, only to build)

Whatever lies on the desktop has a hard edge (the window has one invisible colour, no half-transparent
pixels there); what lies on the book itself may have soft shadows.  The soft shadow round the whole book is
a window of its own: shadow.bin holds how dark each of its pixels is.
"""
import os
import sys
import zlib

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from paper import AT, BOOK, FLAT, MARGIN, PAPER, RIBBONS, WINDOW  # noqa: E402

OUT = os.path.join(HERE, "sprites", "book")
INK, CREAM = (34, 48, 74), (250, 243, 224)
COLOURS = {"My fish": (31, 138, 128), "Shop": (42, 116, 158), "Quests": (66, 98, 160), "Competition": (190, 84, 60),
           "Collection": (142, 88, 138), "Wallpapers": (80, 132, 88), "Tank": (78, 92, 122), "Film": (150, 58, 84),
           "Take a photo": (22, 84, 92), "Hide tank": (22, 84, 92)}
BIG = 8                                 # icons are drawn this much larger


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def cut(name, box=None):
    """A picture without its magenta: (r, g, b, a), with soft edges and no pink left in them."""
    img = Image.open(os.path.join(HERE, "source", name)).convert("RGB")
    a = np.asarray(img.crop(box) if box else img).astype(float)
    pink = np.clip((np.minimum(a[..., 0], a[..., 2]) - a[..., 1]) / 200, 0, 1)
    pink[pink < .12] = 0
    alpha = np.clip(1 - pink * 1.15, 0, 1)
    spill = np.maximum(0, np.minimum(a[..., 0], a[..., 2]) - a[..., 1] - 12) * (pink > 0)
    a[..., 0] -= spill
    a[..., 2] -= spill
    out = Image.fromarray(np.dstack([a.clip(0, 255), alpha * 255]).astype("uint8"), "RGBA")
    return out.crop(out.getchannel("A").point(lambda v: 255 * (v > 128)).getbbox())


def hard(img, at=150):
    """Every pixel there or not there."""
    img.putalpha(img.getchannel("A").point(lambda v: 255 * (v >= at)))
    return img


def save(img, name):
    img.save(os.path.join(OUT, name + ".png"), optimize=True)


def tinted(img, colour, strength=1.0):
    """The light and folds of a grey thing, in another colour."""
    a = np.asarray(img).astype(float)
    light = a[..., :3].mean(-1) / 186
    light = 1 + (light - 1) * strength
    body = np.array(colour) * np.minimum(light, 1)[..., None] + (255 - np.array(colour)) * np.clip(light - 1, 0, 1)[..., None] * .8
    return Image.fromarray(np.dstack([body.clip(0, 255), a[..., 3]]).astype("uint8"), "RGBA")


def shadowed(img, room, blur, dark, dx=0, dy=3):
    """The picture on a soft shadow of its own, with `room` pixels more on each side."""
    out = Image.new("RGBA", (img.width + 2 * room, img.height + 2 * room), (0, 0, 0, 0))
    shape = Image.new("L", out.size, 0)
    shape.paste(img.getchannel("A"), (room + dx, room + dy))
    out.putalpha(shape.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * dark)))
    top = Image.new("RGBA", out.size, (0, 0, 0, 0))
    top.paste(img, (room, room))
    return Image.alpha_composite(out, top)


def stretched(img, size, edges):
    """Resized without distorting its rim.  edges: left, top, right, bottom rim in the picture, and how
    large they are to become."""
    (l, t, r, b), (L, T, R, B) = edges
    w, h = img.size
    out = Image.new("RGBA", size)
    xs, ys = (0, l, w - r, w), (0, t, h - b, h)
    Xs, Ys = (0, L, size[0] - R, size[0]), (0, T, size[1] - B, size[1])
    for i in range(3):
        for j in range(3):
            part = img.crop((xs[i], ys[j], xs[i + 1], ys[j + 1]))
            out.paste(part.resize((Xs[i + 1] - Xs[i], Ys[j + 1] - Ys[j]), Image.LANCZOS), (Xs[i], Ys[j]))
    return out


# ------------------------------------------------------------ the book
def book():
    art = cut("logbook.jpg").resize(BOOK, Image.LANCZOS)
    alpha = art.getchannel("A")
    a = np.asarray(art.convert("RGB")).astype(float)
    # deeper light and shade than it was painted with: the pages bend up out of the middle
    x = np.arange(BOOK[0])
    off = np.abs(x - BOOK[0] / 2)
    top, bottom = FLAT[0][1] - 16, FLAT[0][3] + 12
    shade = 1 - .30 * np.exp(-(off / 13) ** 2) - .13 * np.exp(-(off / 34) ** 2)
    a[top:bottom] *= shade[None, :, None]
    # where the text goes, exactly one colour, so that everything on it can have it too
    m, y = np.zeros((BOOK[1], BOOK[0], 1)), np.arange(BOOK[1])
    for n, (x0, y0, x1, y1) in enumerate(FLAT):
        inner, outer = 48, 15                              # it blends into the painting slowly on the side of the fold
        left, right = (inner, outer) if n else (outer, inner)
        dx = np.maximum((x0 - x) / left, (x - x1) / right).clip(0)
        dy = np.maximum((y0 - y) / 13, (y - y1) / 13).clip(0)
        d = np.hypot(dx[None], dy[:, None]).clip(0, 1)
        m = np.maximum(m, (1 - d * d * (3 - 2 * d))[..., None])
    a = a * (1 - m) + np.array(rgb(PAPER)) * m
    out = Image.fromarray(a.clip(0, 255).round().astype("uint8"), "RGB").convert("RGBA")
    alpha = ImageOps.expand(alpha, 4).filter(ImageFilter.MinFilter(3))         # without its outermost pixel, which is a little pink
    out.putalpha(alpha.crop((4, 4, BOOK[0] + 4, BOOK[1] + 4)))
    whole = Image.new("RGBA", WINDOW, (0, 0, 0, 0))
    whole.paste(hard(out, 200), AT)
    return whole


# ------------------------------------------------------------ icons
def icon(name, colour):
    """A small line drawing, 20 pixels square."""
    img = Image.new("RGBA", (24 * BIG, 24 * BIG), colour + (0,))
    d, ink = ImageDraw.Draw(img), colour + (255,)

    def line(*points, closed=False):
        points = [(x * BIG, y * BIG) for x, y in points + (points[:1] if closed else ())]
        d.line(points, fill=ink, width=2 * BIG, joint="curve")
        for x, y in points:
            d.ellipse((x - BIG, y - BIG, x + BIG, y + BIG), fill=ink)

    def ring(x, y, r, full=False):
        d.ellipse([v * BIG for v in (x - r, y - r, x + r, y + r)], outline=ink, width=2 * BIG, fill=ink if full else None)

    if name == "My fish":
        d.ellipse([v * BIG for v in (8, 6, 22, 18)], outline=ink, width=2 * BIG)
        line((9, 11), (3, 6), (4, 12), (3, 18), (9, 13))
        ring(17.5, 11, 1, True)
    elif name == "Shop":
        line((5, 9), (19, 9), (18, 20), (6, 20), closed=True)
        d.arc([v * BIG for v in (8, 3, 16, 14)], 180, 360, fill=ink, width=2 * BIG)
    elif name == "Quests":
        line((4, 4), (20, 4), (20, 20), (4, 20), closed=True)
        line((8, 12), (11, 15), (16, 9))
    elif name == "Competition":
        line((7, 4), (17, 4), (16, 11), (12, 14), (8, 11), closed=True)
        line((7, 6), (3, 6), (5, 10), (8, 11))
        line((17, 6), (21, 6), (19, 10), (16, 11))
        line((12, 14), (12, 20))
        line((8, 20), (16, 20))
    elif name == "Collection":
        line((12, 6), (8, 4), (3, 4), (3, 18), (8, 18), (12, 20), (16, 18), (21, 18), (21, 4), (16, 4), closed=True)
        line((12, 6), (12, 20))
    elif name == "Wallpapers":
        line((3, 5), (21, 5), (21, 19), (3, 19), closed=True)
        line((4, 17), (9, 11), (13, 15), (16, 12), (20, 17))
        ring(16, 9, 1, True)
    elif name == "Tank":
        for y, x in ((6, 9), (12, 15), (18, 8)):
            line((4, y), (20, y))
            ring(x, y, 2.6, True)
    elif name == "Film":
        line((3, 7), (14, 7), (14, 18), (3, 18), closed=True)
        line((14, 12), (21, 8), (21, 17), (14, 13))
    elif name == "Take a photo":
        line((3, 8), (8, 8), (10, 5), (14, 5), (16, 8), (21, 8), (21, 19), (3, 19), closed=True)
        ring(12, 13, 3.6)
    else:
        line((3, 12), (8, 7), (12, 6), (16, 7), (21, 12), (16, 17), (12, 18), (8, 17), closed=True)
        line((5, 20), (19, 4))
    return img.resize((20, 20), Image.LANCZOS)


# ------------------------------------------------------------ ribbons
def ribbon(satin, colour, size, strength=1.0):
    """A swallowtail ribbon: its left end keeps its shape however long it is."""
    w, h = size
    tail = round(satin.height * .55)
    img = stretched(satin, (w, h), ((tail, 4, 60, 4), (round(tail * h / satin.height), 2, 16, 2)))
    img = tinted(img, colour, strength)
    a = np.asarray(img).astype(float)
    y = np.linspace(-1, 1, h)[:, None, None]
    a[..., :3] *= 1.05 - .16 * y - .08 * y ** 2                # round, lit from above
    img = Image.fromarray(a.clip(0, 255).astype("uint8"), "RGBA")
    return hard(img, 128)


def ribbons(satin, whole):
    on_w, off_w, h = RIBBONS["on"], RIBBONS["off"], RIBBONS["high"]
    for name, colour in COLOURS.items():
        plain = ribbon(satin, colour, (off_w, h))
        a = np.asarray(plain).astype(float)
        over = np.clip((np.arange(off_w) - (off_w - RIBBONS["under"] - 20)) / 20, 0, 1)      # the cover's shadow falls on it
        a[..., :3] *= (1 - .5 * over)[None, :, None]
        plain = Image.fromarray(a.clip(0, 255).astype("uint8"), "RGBA")
        art = icon(name, CREAM)
        depth = shadowed(art, 3, 1, .5, 1, 1)
        plain.alpha_composite(depth, (RIBBONS["icon"] - 3, (h - 20) // 2 - 3))
        key = name.lower().replace(" ", "_")
        save(plain, f"ribbon_{key}")
        light = np.asarray(plain).astype(float)
        light[..., :3] = light[..., :3] * 1.14 + 6
        save(Image.fromarray(light.clip(0, 255).astype("uint8"), "RGBA"), f"ribbon_{key}_over")
        grey = np.asarray(plain).astype(float)
        grey[..., :3] = grey[..., :3].mean(-1, keepdims=True) * .55 + 34
        save(Image.fromarray(grey.clip(0, 255).astype("uint8"), "RGBA"), f"ribbon_{key}_dim")
        if name in ("Take a photo", "Hide tank"):
            continue
        # the open one is paper, lies over the cover, and runs into the page
        paper = ribbon(satin, rgb(PAPER), (on_w, h), .6)
        a = np.asarray(paper).astype(float)
        into = np.clip((np.arange(on_w) - on_w + 90) / 70, 0, 1)[None, :, None]
        a[..., :3] = a[..., :3] * (1 - into) + np.array(rgb(PAPER)) * into
        paper = Image.fromarray(a.clip(0, 255).astype("uint8"), "RGBA")
        paper.alpha_composite(icon(name, COLOURS[name]), (RIBBONS["icon"], (h - 20) // 2))
        room = 10
        whole = shadowed(paper, room, 4, .6, 0, 4)
        b = np.array(whole)
        fade = 1 - np.clip((np.arange(b.shape[1]) - on_w + 60) / 50, 0, 1)      # the shadow ends where the page begins
        below = b[..., 3] < 250
        b[..., 3] = np.where(below, b[..., 3] * fade[None, :], b[..., 3])
        x, y = -room, RIBBONS["at"][name][1] - room
        book = np.asarray(whole.getchannel("A").crop((x, y, x + b.shape[1], y + b.shape[0])))
        b[..., 3] = np.where(book > 0, b[..., 3], np.where(b[..., 3] >= 250, 255, 0))       # beside the book is the desktop
        save(Image.fromarray(b, "RGBA").crop((0, 0, on_w + room, h + 2 * room)), f"ribbon_{key}_on")


# ------------------------------------------------------------ smaller things
def raised(size, colour, radius=6):
    """A button that stands up from the page: light on top, a dark lower edge."""
    k = 4
    w, h = size[0] * k, size[1] * k
    shape = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, w - 1, h - 1), radius * k, fill=255)
    face = Image.new("L", (w, h), 0)
    ImageDraw.Draw(face).rounded_rectangle((k, k, w - 1 - k, h - 1 - 4 * k), (radius - 1) * k, fill=255)
    y = np.linspace(0, 1, h)[:, None, None]
    c = np.array(colour, float)
    top = np.broadcast_to((c + (255 - c) * .30 * (1 - y) - c * .10 * y), (h, w, 3))
    rim = np.broadcast_to(c * .52, (h, w, 3))
    m = np.asarray(face)[..., None] / 255.0
    img = Image.fromarray((top * m + rim * (1 - m)).clip(0, 255).astype("uint8"), "RGB").convert("RGBA")
    shine = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shine).rounded_rectangle((2 * k, 2 * k, w - 1 - 2 * k, 3 * k), k // 2, fill=120)
    img.alpha_composite(Image.merge("RGBA", [Image.new("L", (w, h), 255)] * 3 + [shine]))
    img.putalpha(ImageChops.multiply(img.getchannel("A"), shape))
    return img.resize(size, Image.LANCZOS)


def buttons():
    for name, colour in (("gold", (238, 188, 70)), ("plain", (253, 247, 232)), ("sea", (70, 172, 158))):
        for high in (28, 46):
            save(raised((48, high), colour), f"press_{name}_{high}")


def photo(frame, tape):
    """An old print, taped in a little askew.  Its inside is left to the fish."""
    img = stretched(frame, (300, 206), ((64, 66, 66, 210), (17, 16, 17, 28)))
    img = shadowed(img, 24, 7, .5, 3, 7).rotate(1.6, Image.BICUBIC)
    strip = tape.resize((78, 24), Image.LANCZOS)
    strip.putalpha(strip.getchannel("A").point(lambda v: int(v * .86)))
    for angle, at in ((36, (0, 4)), (-36, (img.width - 80, 0))):
        piece = shadowed(strip, 4, 1.5, .35, 0, 1).rotate(angle, Image.BICUBIC, expand=True)
        img.alpha_composite(piece, (max(0, at[0]), at[1]))
    save(img, "photo")
    save(shadowed(strip, 4, 1.5, .35, 0, 1), "tape")


def sketch():
    """The castle and some plants, in pencil, for the foot of a page with room to spare."""
    out = Image.new("RGB", (330, 150), rgb(PAPER))
    for name, wide, x in (("grass", 104, 0), ("castle", 150, 104), ("redplant", 74, 254)):
        img = Image.open(os.path.join(HERE, "sprites", "items", name + ".png")).convert("RGBA")
        img = img.resize((wide, round(img.height * wide / img.width)), Image.LANCZOS)
        a = np.asarray(img).astype(float)
        light, strong = a[..., :3].mean(-1, keepdims=True) / 255, a[..., 3:] / 255 * .42
        spot = (x, 150 - img.height)
        under = np.asarray(out.crop((*spot, spot[0] + wide, 150))).astype(float)
        pencil = np.array((92, 82, 66)) * (1 - light) + np.array((236, 224, 196)) * light
        out.paste(Image.fromarray((under * (1 - strong) + pencil * strong).astype("uint8")), spot)
    return out


def shadow(whole):
    """How dark each pixel of the window under the book is."""
    shape = Image.new("L", (WINDOW[0] + 2 * MARGIN, WINDOW[1] + 2 * MARGIN), 0)
    shape.paste(whole.getchannel("A"), (MARGIN, MARGIN))
    wide, near = Image.new("L", shape.size, 0), Image.new("L", shape.size, 0)
    wide.paste(shape, (8, 18))
    near.paste(shape, (2, 5))
    a = np.asarray(wide.filter(ImageFilter.GaussianBlur(17))) * .50
    b = np.asarray(near.filter(ImageFilter.GaussianBlur(4))) * .42
    dark = (a + b - a * b / 255).clip(0, 255).astype("uint8")
    with open(os.path.join(OUT, "shadow.bin"), "wb") as f:
        f.write(zlib.compress(dark.tobytes(), 9))


def main():
    os.makedirs(OUT, exist_ok=True)
    sheet = "logbook_pieces.jpg"
    satin, tag, tape = cut(sheet, (100, 200, 1060, 520)), cut(sheet, (100, 590, 1060, 930)), cut(sheet, (100, 980, 1060, 1310))
    seal, enamel, frame = cut(sheet, (1100, 200, 1640, 740)), cut(sheet, (1100, 800, 1640, 1310)), cut(sheet, (1660, 200, 2620, 1310))
    whole = book()
    save(whole.crop((*AT, AT[0] + BOOK[0], AT[1] + BOOK[1])), "book")       # no larger: Tk takes clicks on see-through parts too
    ribbons(satin, whole)
    save(shadowed(seal.resize((24, 24), Image.LANCZOS), 3, 1.5, .6, 1, 2), "seal")
    save(hard(stretched(tag, (178, 38), ((190, 24, 40, 24), (30, 4, 8, 4)))), "tag")
    save(hard(raised((164, 34), (30, 100, 108), 8)), "plaque")
    knob = enamel.resize((36, 36), Image.LANCZOS)
    big = Image.new("RGBA", (36 * BIG, 36 * BIG), (250, 243, 224, 0))
    d = ImageDraw.Draw(big)
    for a, b in (((13, 13), (23, 23)), ((23, 13), (13, 23))):
        d.line([v * BIG for v in a + b], fill=(250, 243, 224, 255), width=int(2.6 * BIG))
    knob.alpha_composite(big.resize((36, 36), Image.LANCZOS))
    save(hard(knob), "close")
    buttons()
    photo(frame, tape)
    save(sketch(), "sketch")
    # what sticks out into the desktop throws its shadow too
    out = whole.copy()
    for (name, at) in RIBBONS["at"].items():
        out.alpha_composite(Image.open(os.path.join(OUT, f"ribbon_{name.lower().replace(' ', '_')}.png")), at)
    out.alpha_composite(Image.open(os.path.join(OUT, "tag.png")), RIBBONS["tag"])
    out.alpha_composite(Image.open(os.path.join(OUT, "plaque.png")), RIBBONS["plaque"])
    out.alpha_composite(Image.open(os.path.join(OUT, "close.png")), RIBBONS["close"])
    out.alpha_composite(whole)
    shadow(out)


if __name__ == "__main__":
    main()

"""Draws pellets, coins, bubbles, the snail, decorations, the feeder cursor and the tray icon.

Run:  python tools/make_items.py    (needs Pillow, only to build; run slice_sheets.py first)
"""
import math
import os
import random

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sprites", "items")
ZOOM = 3
LINE = (24, 14, 30, 255)


def grid(rows, colours):
    img = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
    for y, row in enumerate(rows):
        assert len(row) == img.width, (y, row)
        for x, c in enumerate(row):
            if c != ".":
                img.putpixel((x, y), LINE if c == "o" else colours[c])
    return img


def outline(img):
    px = img.load()
    w, h = img.size
    edge = [(x, y) for x in range(w) for y in range(h)
            if not px[x, y][3] and any(0 <= a < w and 0 <= b < h and px[a, b][3]
                                       for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))]
    for p in edge:
        px[p] = LINE
    return img


def save(name, img, zoom=ZOOM):
    img = img.resize((img.width * zoom, img.height * zoom), Image.NEAREST)
    assert {c for _, c in img.getchannel("A").getcolors()} <= {0, 255}, name
    assert all(c[:3] != (1, 2, 3) for _, c in img.getcolors(100000)), name
    img.save(os.path.join(OUT, name + ".png"))


def pellets():
    shape = [".oo.", "ohmo", "ommo", ".oo."]
    save("pellet", grid(shape, {"h": (222, 160, 96, 255), "m": (150, 86, 44, 255)}))
    save("pellet_premium", grid(shape, {"h": (255, 190, 170, 255), "m": (216, 62, 70, 255)}))


def coins():
    gold = {"h": (255, 244, 170, 255), "m": (255, 200, 50, 255), "d": (206, 134, 24, 255)}
    faces = [
        ["..oooo..", ".ohhmmo.", "ohmmmmdo", "ohmhdmdo", "ohmhdmdo", "ohmmmmdo", ".ommddo.", "..oooo.."],
        ["..oooo..", "..ohmo..", ".ohmmdo.", ".ohhdmo.", ".ohhdmo.", ".ohmmdo.", "..omdo..", "..oooo.."],
        ["...oo...", "...oho..", "...omo..", "...omo..", "...omo..", "...omo..", "...odo..", "...oo..."],
    ]
    for i, rows in enumerate((faces[0], faces[1], faces[2], faces[1])):
        save(f"coin_{i}", grid(rows, gold))


def bigcoin():
    """A larger coin with a star, spinning by squashing the face."""
    face = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(face)
    d.ellipse([1, 1, 14, 14], fill=(206, 134, 24, 255))
    d.ellipse([1, 1, 13, 13], fill=(255, 200, 50, 255))
    d.ellipse([3, 3, 11, 11], fill=(255, 226, 96, 255))
    d.polygon([(7, 3), (8, 6), (11, 7), (8, 8), (7, 11), (6, 8), (3, 7), (6, 6)], fill=(255, 250, 214, 255))
    outline(face)
    for i, width in enumerate((16, 11, 5, 11)):
        frame = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        frame.paste(face.resize((width, 16), Image.NEAREST), ((16 - width) // 2, 0))
        save(f"bigcoin_{i}", frame)


def bubbles():
    colours = {"r": (150, 214, 250, 255), "d": (62, 128, 196, 255), "w": (255, 255, 255, 255)}
    art = {
        "bubble_0": [".rr.", "rw.r", "r..d", ".dd."],
        "bubble_1": ["..rr..", ".rw.r.", "rw...r", "r....d", ".r..d.", "..dd.."],
        "bubble_2": ["..rrrr..", ".rww..r.", "rww....r", "rw.....r", "r......d", "r.....dd",
                     ".r...dd.", "..dddd.."],
        "bubble_pop": ["r..rr..r", ".r....r.", "........", "r......d", "r......d", "........",
                       ".r....d.", "r..dd..d"],
    }
    for name, rows in art.items():
        img = Image.new("RGBA", (len(rows[0]), len(rows)), (0, 0, 0, 0))
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c != ".":
                    img.putpixel((x, y), colours[c])
        save(name, img, zoom=2)


def snail():
    colours = {"s": (214, 122, 66, 255), "h": (250, 184, 110, 255), "d": (150, 74, 46, 255),
               "b": (178, 214, 150, 255), "g": (120, 160, 108, 255), "w": (255, 255, 255, 255)}
    body = [
        "................",
        "....oooo....o.o.",
        "..oohhhso..owowo",
        ".ohhssssso.obobo",
        ".ohsddddso..obo.",
        "ohssdhhsdso.obo.",
        "ohsdhsshdsoobbo.",
        "osssdhdsdsobbbo.",
        ".ossssddsobbbbo.",
        "obbbbbbbbbbbbgo.",
        "oggggggggggggoo.",
        ".ooooooooooooo..",
    ]
    save("snail_0", grid(body, colours))
    stretched = body[:9] + ["obbbbbbbbbbbbbgo", "oggggggggggggggo", ".oooooooooooooo."]
    save("snail_1", grid(stretched, colours))


def plant(name, seed, blades, height, shades, width=34):
    rnd = random.Random(seed)
    img = Image.new("RGBA", (width, height + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(blades):
        base = width / 2 + rnd.uniform(-7, 7)
        tall = height * rnd.uniform(0.55, 0.97)
        lean, phase = rnd.uniform(-7, 7), rnd.uniform(0, 6)
        pts = [(base + lean * (t / 20) + 2.2 * math.sin(phase + t / 3.2),
                height - tall * t / 20) for t in range(21)]
        colour = shades[i % len(shades)]
        for t, (a, b) in enumerate(zip(pts, pts[1:])):
            d.line([a, b], fill=colour, width=3 if t < 9 else 2 if t < 16 else 1)
    save(name, outline(img))


def rock():
    img = Image.new("RGBA", (30, 18), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(2, 16), (3, 9), (9, 3), (17, 2), (25, 7), (27, 16)], fill=(120, 118, 140, 255))
    d.polygon([(5, 9), (10, 4), (16, 3), (13, 9), (7, 11)], fill=(162, 162, 184, 255))
    d.polygon([(17, 9), (24, 9), (26, 16), (14, 16)], fill=(86, 82, 108, 255))
    save("rock", outline(img))


def castle():
    img = Image.new("RGBA", (38, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    stone, dark, light, roof = (176, 160, 150, 255), (128, 112, 112, 255), (214, 200, 184, 255), (190, 70, 84, 255)
    for x0, top in ((2, 16), (26, 12)):
        d.rectangle([x0, top, x0 + 9, 38], fill=stone)
        d.rectangle([x0 + 7, top, x0 + 9, 38], fill=dark)
        d.polygon([(x0 - 1, top), (x0 + 4.5, top - 10), (x0 + 10, top)], fill=roof)
    d.rectangle([11, 22, 26, 38], fill=light)
    for x in range(11, 27, 4):
        d.rectangle([x, 19, x + 1, 22], fill=light)
    d.rectangle([15, 30, 22, 38], fill=LINE)
    d.ellipse([15, 26, 22, 34], fill=LINE)
    for x, y in ((6, 22), (30, 18), (30, 28), (6, 31)):
        d.rectangle([x, y, x + 1, y + 3], fill=LINE)
    save("castle", outline(img))


def cursor():
    """Food shaker tipped toward the pointer; the hotspot is where the pellet appears."""
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(8, 15), (19, 4), (28, 13), (17, 24)], fill=(236, 190, 110, 255))
    d.polygon([(19, 4), (28, 13), (25, 16), (16, 7)], fill=(255, 222, 150, 255))
    d.polygon([(11, 12), (15, 8), (24, 17), (20, 21)], fill=(56, 130, 214, 255))
    d.polygon([(6, 15), (9, 12), (20, 23), (17, 26)], fill=(214, 70, 80, 255))
    for x, y in ((5, 22), (8, 26), (2, 28)):
        d.rectangle([x, y, x + 1, y + 1], fill=(168, 96, 48, 255))
    outline(img)
    path = os.path.join(OUT, "feeder.cur")
    img.save(path, format="ICO", sizes=[(32, 32)], bitmap_format="bmp")
    data = bytearray(open(path, "rb").read())
    data[2] = 2                                    # icon -> cursor
    data[10:14] = (3).to_bytes(2, "little") + (29).to_bytes(2, "little")   # hotspot
    open(path, "wb").write(data)


def tray():
    fish = Image.open(os.path.join(ROOT, "sprites", "blue", "adult", "swim_0.png"))
    square = Image.new("RGBA", (max(fish.size),) * 2, (0, 0, 0, 0))
    square.paste(fish, (0, (square.height - fish.height) // 2))
    square.save(os.path.join(OUT, "tray.ico"), sizes=[(16, 16), (24, 24), (32, 32)])


def app_icon():
    """The shortcut icon: the blue betta on a little tank, cut from the sheet at full size."""
    import numpy as np
    from slice_sheets import key_out

    cell = np.array(Image.open(os.path.join(ROOT, "source", "blue.webp")).convert("RGB"))[:256, :384]
    rgb, solid = key_out(cell)
    fish = Image.fromarray(np.dstack([rgb, solid * 255]).astype(np.uint8), "RGBA")
    fish = fish.crop(fish.getbbox())
    fish = fish.resize((236, round(fish.height * 236 / fish.width)), Image.LANCZOS)

    icon = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    d = ImageDraw.Draw(icon)
    d.rounded_rectangle([0, 0, 255, 255], 56, fill=(176, 232, 255, 255))
    d.rounded_rectangle([8, 8, 247, 247], 50, fill=(120, 206, 244, 255))
    d.rectangle([8, 196, 247, 214], fill=(232, 204, 140, 255))                 # sand
    d.rounded_rectangle([8, 204, 247, 247], 40, fill=(232, 204, 140, 255))
    for x, y, r in ((196, 36, 17), (222, 72, 9), (172, 58, 6)):                # bubbles
        d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255, 255), width=5)
    icon.alpha_composite(fish, (10, (256 - fish.height) // 2))
    icon.save(os.path.join(ROOT, "betta.ico"),
              sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


def main():
    os.makedirs(OUT, exist_ok=True)
    pellets()
    coins()
    bigcoin()
    bubbles()
    snail()
    plant("grass", 3, 11, 42, [(62, 176, 96, 255), (36, 128, 84, 255), (132, 210, 96, 255)])
    plant("redplant", 8, 9, 36, [(214, 72, 100, 255), (150, 40, 92, 255), (244, 128, 106, 255)])
    rock()
    castle()
    cursor()
    tray()
    app_icon()
    print("ok")


if __name__ == "__main__":
    main()

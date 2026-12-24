"""Draws pellets, coins (from source/coins.png) and their chimes, bubbles, decorations, the feeder cursor and the tray icon.

Run:  python tools/make_items.py    (needs Pillow, only to build; run slice_sheets.py first)
"""
import math
import os
import random
import wave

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
    save("pellet_protein", grid(shape, {"h": (190, 240, 170, 255), "m": (66, 150, 78, 255)}))
    save("pellet_gourmet", grid(shape, {"h": (255, 240, 160, 255), "m": (224, 164, 32, 255)}))
    save("pellet_royal", grid(shape, {"h": (222, 190, 255, 255), "m": (138, 78, 200, 255)}))


def treats():
    """The special foods, each with a shape of its own."""
    red = {"m": (214, 40, 54, 255), "h": (255, 116, 110, 255)}
    save("bloodworm", grid([".oo......", "ohmo...o.", "omomo.omo", "om.omomho", ".o..omho.", ".....oo.."], red))
    pink = {"m": (255, 128, 60, 255), "h": (255, 190, 120, 255)}
    save("brineshrimp", grid(["..ooo..", ".ohhho.", "ohmomoo", "omo.o..", "omo....", ".ommoo.", "..o.o.."], pink))
    green = {"m": (130, 190, 90, 255), "h": (210, 240, 160, 255)}
    save("daphnia", grid(["o.....o", ".o...o.", "..ooo..", ".ohhmo.", ".ohomo.", ".ommmo.", "..ooo..", "...o..."], green))
    tan = {"m": (196, 140, 58, 255), "h": (244, 204, 116, 255)}
    save("mealworm", grid([".oooooooo.", "ohohohohho", "omomomommo", ".oooooooo."], tan))


KINDS = ("bronze", "silver", "gold", "diamond")      # left to right on source/coins.png
WIDTH = {"bronze": 30, "silver": 30, "gold": 30, "diamond": 34}
SPIN = (1.0, 0.7, 0.25, 0.7)                        # how wide the face looks while turning
SPARK = {"bronze": (246, 176, 112), "silver": (222, 232, 250), "gold": (255, 222, 70),
         "diamond": (130, 224, 255)}


def cut_coins():
    """The four pictures on the transparent sheet, at game size."""
    sheet = Image.open(os.path.join(ROOT, "source", "coins.png")).convert("RGBA")
    solid = sheet.getchannel("A").point(lambda v: 255 if v >= 128 else 0)

    across = [bool(solid.crop((x, 0, x + 1, sheet.height)).getbbox()) for x in range(sheet.width)]
    runs, start = [], None
    for x, on in enumerate(across + [False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            runs.append((start, x))
            start = None
    runs = sorted(sorted(runs, key=lambda r: r[0] - r[1])[:4])
    art = sheet.copy()
    art.putalpha(solid)
    pictures = {}
    for kind, (x0, x1) in zip(KINDS, runs):
        item = art.crop((x0, 0, x1, sheet.height))
        item = item.crop(item.getchannel("A").getbbox())
        size = (WIDTH[kind], round(item.height * WIDTH[kind] / item.width))
        item = item.convert("RGBa").resize(size, Image.BOX).convert("RGBA")    # no edge bleed
        item.putalpha(item.getchannel("A").point(lambda v: 255 if v >= 128 else 0))
        pictures[kind] = item
    return pictures


def centred(picture, side, width=None, height=None):
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    w, h = width or picture.width, height or picture.height
    canvas.paste(picture.resize((w, h), Image.NEAREST), ((side - w) // 2, (side - h) // 2))
    return canvas


def star(draw, x, y, size, colour):
    """A chunky four-pointed twinkle."""
    draw.rectangle([x - size, y - 1, x + size, y + 1], fill=colour + (255,))
    draw.rectangle([x - 1, y - size, x + 1, y + size], fill=colour + (255,))
    draw.rectangle([x - 1, y - 1, x + 1, y + 1], fill=(255, 255, 255, 255))


def coins():
    pictures = cut_coins()
    for kind, picture in pictures.items():
        turns = [(max(2, round(picture.width * f))) for f in SPIN]
        if kind in ("bronze", "silver"):
            for i, width in enumerate(turns):
                save(f"coin_{kind}_{i}", centred(picture, picture.width + 2, width), zoom=1)
        else:                               # 0-3 turn while sinking, 4-7 lie still; all sparkle
            spots = [(7, 7), (36, 10), (33, 34), (6, 30)]
            for i, width in enumerate(turns + [picture.width] * 4):
                frame = centred(picture, 44, width)
                d = ImageDraw.Draw(frame)
                star(d, *spots[i % 4], 5, SPARK[kind])
                star(d, *spots[(i + 2) % 4], 2, SPARK[kind])
                save(f"coin_{kind}_{i}", frame, zoom=1)
        pop(kind, picture)


def pop(kind, picture):
    """Ten frames for picking one up: the coin swells and vanishes in a ring of sparks."""
    rare = kind in ("gold", "diamond")
    side, sparks, reach = (128, 12, 6.0) if rare else (96, 8, 4.4)
    for f in range(10):
        swell = (1.25, 1.45, 1.2, 0.8, 0.4)
        frame = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        if f < len(swell):
            frame = centred(picture, side, round(picture.width * swell[f]), round(picture.height * swell[f]))
        d = ImageDraw.Draw(frame)
        c = side // 2
        if rare and 1 <= f <= 5:            # a shock ring
            r = 12 + f * 9
            d.ellipse([c - r, c - r, c + r, c + r], outline=SPARK[kind] + (255,), width=max(1, 5 - f))
        if f:
            for n in range(sparks):
                angle = 2 * math.pi * n / sparks + 0.3
                far = 9 + f * reach * (1.0 if n % 2 else 0.72)
                size = max(1, (7 if rare else 6) - f * 2 // 3 - n % 2 * 2)
                star(d, round(c + far * math.cos(angle)), round(c + far * math.sin(angle) + f * f * 0.12),
                     size, SPARK[kind])
        save(f"pop_{kind}_{f}", frame, zoom=1)


def chime(name, notes, step=0.055, tail=0.16, volume=0.22):
    """A short bell-like run of notes, written as a small wav file."""
    rate = 22050
    wave_data = [0.0] * int(rate * (step * len(notes) + tail))
    for n, freq in enumerate(notes):
        start = int(rate * step * n)
        for i in range(start, len(wave_data)):
            t = (i - start) / rate
            ring = math.sin(2 * math.pi * freq * t) + 0.35 * math.sin(4 * math.pi * freq * t)
            wave_data[i] += ring * min(1, t * 400) * math.exp(-t * 22)
    peak = max(map(abs, wave_data))
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(b"".join(int(v / peak * volume * 32767).to_bytes(2, "little", signed=True)
                               for v in wave_data))


def sounds():
    for combo in range(6):                  # each quick pickup in a row rings a step higher
        high = 2 ** (combo * 2 / 12)
        chime(f"snd_coin_{combo}", (988 * high, 1319 * high))
    chime("snd_gold", (784, 988, 1175, 1568), step=0.06, tail=0.25)
    chime("snd_diamond", (1047, 1319, 1568, 2093, 2637, 2093, 2637), step=0.065, tail=0.4)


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
    fish = Image.open(os.path.join(ROOT, "sprites", "types", "halfmoon", "adult", "swim_0.png"))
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


def surprises():
    """The drifting bottle and the sunken chest."""
    save("bottle", grid([
        "........oooo....",
        "........occo....",
        ".......oooooo...",
        ".......ohggo....",
        "......ohgggo....",
        "....oohgggggoo..",
        "...ohgppppgggo..",
        "...ohgprrpgggo..",
        "...ohgppppgggo..",
        "...ohgprrpgggo..",
        "...ohgppppgggo..",
        "...ohggggggggo..",
        "....oooooooooo..",
    ], {"c": (176, 118, 66, 255), "h": (210, 250, 232, 255), "g": (96, 190, 160, 255),
        "p": (244, 232, 196, 255), "r": (170, 130, 90, 255)}))
    save("chest", grid([
        "....oooooooooo....",
        "..oohhhhhhhhhhoo..",
        ".ohwwwwwwwwwwwwho.",
        ".oywwwwwwwwwwwwyo.",
        "oyyyyyyyyyyyyyyyyo",
        "oooooooooooooooooo",
        "owwwwwwyyyywwwwwwo",
        "owwwwwwyooywwwwwwo",
        "oddddddyooyddddddo",
        "owwwwwwyyyywwwwwwo",
        "owwwwwwwwwwwwwwwwo",
        "oyyyyyyyyyyyyyyyyo",
        ".oooooooooooooooo.",
    ], {"w": (164, 94, 48, 255), "d": (120, 66, 38, 255), "h": (214, 140, 78, 255), "y": (242, 193, 78, 255)}))


def main():
    os.makedirs(OUT, exist_ok=True)
    pellets()
    treats()
    coins()
    sounds()
    bubbles()
    plant("grass", 3, 11, 42, [(62, 176, 96, 255), (36, 128, 84, 255), (132, 210, 96, 255)])
    plant("redplant", 8, 9, 36, [(214, 72, 100, 255), (150, 40, 92, 255), (244, 128, 106, 255)])
    rock()
    castle()
    surprises()
    cursor()
    tray()
    app_icon()
    print("ok")


if __name__ == "__main__":
    main()

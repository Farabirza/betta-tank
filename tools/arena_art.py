"""Draws what is not painted: the last arena, the front row, the finish line, and the sounds of a match and a show.

Run:  python tools/arena_art.py    (needs Pillow, only to build)

The painted places and props are cut by slice_arena.py.  A backdrop is a little larger than the window it fills,
so it can shake.
"""
import math
import os
import random
import wave

from PIL import Image, ImageDraw

import make_items

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sprites", "arena")
W, H = 332, 192                  # drawn at half size
FLOOR = 158
DITHER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def water(top, low, bands=9):
    """A dithered fade, so it looks drawn and not blurred."""
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        for x in range(W):
            t = y / H * bands + DITHER[y % 4][x % 4] / 16
            px[x, y] = mix(top, low, min(1, int(t) / bands))
    return img


def light(img, beams, colour, strength=.16):
    """Shafts from above: (x at the top, width, lean)."""
    for x, width, lean in beams:
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).polygon([(x, 0), (x + width, 0), (x + width * 2.2 + lean, FLOOR + 8), (x - width * .6 + lean, FLOOR + 8)],
                                     fill=round(255 * strength))
        img.paste(Image.new("RGB", img.size, colour), (0, 0), mask)


def ground(img, colours, rng, wave_size=3):
    d = ImageDraw.Draw(img)
    light_one, mid, dark = colours
    for x in range(W):
        y = FLOOR + round(wave_size * math.sin(x / 31) + wave_size * .5 * math.sin(x / 11))
        d.line([x, y, x, H], fill=mid)
        d.line([x, y, x, y + 1], fill=light_one)
    for _ in range(170):
        x, y = rng.randrange(W), rng.randrange(FLOOR + 8, H)
        d.line([x, y, x + rng.randrange(2, 7), y], fill=rng.choice((light_one, dark, dark)))


def stands(img, y, rows, colour, rng, crowd):
    """Tiers of onlookers, far off: a dot for each head."""
    d = ImageDraw.Draw(img)
    for row in range(rows):
        top = y + row * 9
        d.rectangle([0, top, W, top + 9], fill=mix(colour, (0, 0, 0), .10 + .10 * (row % 2)))
        d.line([0, top, W, top], fill=mix(colour, (255, 255, 255), .22))
        for x in range(rng.randrange(4), W, 5):
            if rng.random() < .85:
                h = rng.choice((0, 0, 1))
                c = mix(rng.choice(crowd), colour, .45 - row * .08)
                d.rectangle([x, top + 3 - h, x + 2, top + 6], fill=c)
                d.point([x - 1, top + 4], fill=c)


def column(img, x, top, width, colour):
    d = ImageDraw.Draw(img)
    for i in range(width):
        shade = math.sin(math.pi * (i + 1) / (width + 1))
        d.line([x + i, top + 6, x + i, FLOOR + 4], fill=mix(mix(colour, (0, 0, 0), .55), colour, shade if i % 4 else shade * .7))
    for y, more in ((top, 4), (top + 4, 2), (FLOOR + 2, 4)):
        d.rectangle([x - more, y, x + width + more, y + 3], fill=mix(colour, (255, 255, 255), .15))
        d.line([x - more, y + 3, x + width + more, y + 3], fill=mix(colour, (0, 0, 0), .5))


def crystal(img, x, tall, lean, colour):
    d = ImageDraw.Draw(img)
    y, w = FLOOR + 7, max(4, tall // 5)
    tip = (x + lean, y - tall)
    d.polygon([(x - w, y), (x - w + lean * .7, y - tall * .72), tip, (x + lean * .7, y - tall * .66), (x, y)], fill=mix(colour, (255, 255, 255), .28))
    d.polygon([(x, y), (x + lean * .7, y - tall * .66), tip, (x + w + lean * .7, y - tall * .74), (x + w, y)], fill=mix(colour, (0, 0, 30), .35))
    d.line([(x, y), (x + lean * .7, y - tall * .66), tip], fill=mix(colour, (255, 255, 255), .7))


def ring_floor(img, colour):
    """Where they face off: a worn ring on the ground."""
    d = ImageDraw.Draw(img)
    for grow, t in ((0, .75), (3, .35)):
        d.ellipse([W / 2 - 92 - grow, FLOOR + 5 - grow / 3, W / 2 + 92 + grow, FLOOR + 27 + grow / 3], outline=mix(img.getpixel((W // 2, H - 3)), colour, t))


FANS = [(255, 150, 90), (120, 210, 255), (255, 226, 120), (240, 120, 170), (150, 230, 150), (240, 240, 255)]


def grand(rng):
    img = water((26, 24, 78), (6, 8, 34), 12)
    d = ImageDraw.Draw(img)
    for _ in range(90):                                                # plankton like stars
        d.point([rng.randrange(W), rng.randrange(92)], fill=rng.choice(((140, 170, 255), (255, 240, 190), (90, 100, 190))))
    gold = (222, 172, 72)
    for r, c in ((100, (92, 66, 40)), (94, gold), (90, (120, 86, 44)), (84, (18, 16, 58))):       # the great arch
        d.ellipse([W / 2 - r, 98 - r, W / 2 + r, 98 + r], fill=c)
    for _ in range(50):
        a, r = rng.uniform(math.pi, math.tau), rng.uniform(0, 80)
        d.point([W / 2 + r * math.cos(a), 98 + r * math.sin(a)], fill=(170, 190, 255))
    light(img, [(20, 16, 110), (76, 14, 62), (240, 14, -58), (296, 16, -112)], (255, 236, 170), .2)
    stands(img, 90, 8, (48, 38, 88), rng, FANS + [(255, 214, 110)] * 3)
    ground(img, ((120, 112, 190), (62, 56, 122), (38, 34, 84)), rng, 1)
    for x in (62, 254):
        column(img, x, 30, 14, gold)
    for x, tall, lean, c in ((12, 86, 7, (110, 220, 255)), (32, 54, 11, (190, 130, 255)), (2, 48, -4, (120, 160, 255)), (320, 90, -8, (255, 130, 220)),
                             (300, 56, -12, (120, 210, 255)), (331, 46, 3, (190, 130, 255))):
        crystal(img, x, tall, lean, c)
    ring_floor(img, (255, 220, 130))
    return img


def line_post():
    """The start and finish line, from the surface to the ground."""
    img = Image.new("RGBA", (12, 172), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(0, 172, 6):
        for x in (0, 6):
            d.rectangle([x, y, x + 5, y + 5], fill=(246, 240, 226, 255) if (x + y) // 6 % 2 else (36, 26, 48, 255))
    save("line", img)


def noises():
    """A roll of the drums, and a house that claps."""
    rng, rate = random.Random(4), 22050
    roll, claps, soft = [0.0] * int(rate * 1.15), [0.0] * int(rate * 1.7), 0.0
    for i in range(len(roll)):
        t = i / rate
        beat = t * 24 % 1 / 24
        soft += (rng.uniform(-1, 1) - soft) * .4
        roll[i] = (math.sin(math.tau * 118 * beat) + 1.3 * soft) * math.exp(-beat * 70) * (.25 + .75 * t / 1.15)
    for _ in range(430):
        start, loud = int(rng.triangular(0, 1.55, .35) * rate), rng.uniform(.2, 1)
        for i in range(min(260, len(claps) - start)):
            claps[start + i] += rng.uniform(-1, 1) * loud * math.exp(-i / 55)
    for name, data, volume in (("drums", roll, .30), ("claps", claps, .28)):
        peak = max(map(abs, data))
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as f:
            f.setparams((1, 2, rate, 0, "NONE", ""))
            f.writeframes(b"".join(int(v / peak * volume * 32767).to_bytes(2, "little", signed=True) for v in data))


def fans():
    """The front row, seen from behind: dark, with a rim of light and one bright fin."""
    for n, colour in enumerate(FANS):
        img = Image.new("RGBA", (30, 26), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        body = mix(colour, (14, 14, 40), .62) + (255,)
        d.polygon([(15, 0), (8 + n % 3, 9), (22 - n % 2, 9)], fill=mix(colour, (14, 14, 40), .25) + (255,))
        d.ellipse([4, 5, 25, 34], fill=body)
        d.arc([4, 5, 25, 34], 195, 345, fill=colour + (255,))
        d.polygon([(4, 16), (0, 11 + n % 4), (1, 22)], fill=body)
        d.polygon([(25, 16), (29, 11 + n % 3), (28, 22)], fill=body)
        save(f"fan_{n}", img)


def save(name, img, zoom=2):
    img = img.resize((img.width * zoom, img.height * zoom), Image.NEAREST)
    img.save(os.path.join(OUT, name + ".png"), optimize=True)


def thump(name, low, seconds, hiss, volume):
    """A dull underwater knock: a note that drops, with a puff of noise."""
    rng, rate = random.Random(name), 22050
    count, turn, data, soft = int(rate * seconds), 0.0, [], 0.0
    for i in range(count):
        t = i / rate
        turn += 2 * math.pi * (low + low * 2.2 * math.exp(-t * 30)) / rate
        soft += (rng.uniform(-1, 1) - soft) * .25
        data.append((math.sin(turn) + hiss * soft * math.exp(-t * 18)) * min(1, t * 900) * math.exp(-t * 5 / seconds))
    peak = max(map(abs, data))
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as f:
        f.setparams((1, 2, rate, 0, "NONE", ""))
        f.writeframes(b"".join(int(v / peak * volume * 32767).to_bytes(2, "little", signed=True) for v in data))


def main():
    os.makedirs(OUT, exist_ok=True)
    save("level_3", grand(random.Random(6)))
    noises()
    line_post()
    fans()
    thump("hit", 92, .22, 1.6, .30)
    thump("big_hit", 70, .34, 2.2, .40)
    thump("last_hit", 48, .8, 2.6, .50)
    thump("slump", 58, .5, .4, .28)
    home, make_items.OUT = make_items.OUT, OUT           # the bell-like ones are made as the coins' are
    make_items.chime("start", (587, 587, 880), step=.16, tail=.35)
    make_items.chime("win", (784, 988, 1175, 1568, 1175, 1568, 1976), step=.10, tail=.5)
    make_items.chime("gain", (880, 1175, 1568), step=.07, tail=.3)
    make_items.OUT = home


if __name__ == "__main__":
    main()

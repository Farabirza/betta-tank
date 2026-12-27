"""Draws the special moments: two fish becoming a pair (or not), an opened treasure chest, a happy visitor.

Run:  python tools/moment_effects.py    (needs Pillow, only to build; run make_items.py first)

Every picture is whole pixels, no half-transparent ones: Tk shows these over the desktop.  The frame
counts are in betta_tank.py too.
"""
import math
import os
import random

from PIL import Image, ImageDraw

from food_effects import WHITE, blank, mote
from make_items import OUT, chime, save

FRAMES = {"heart": 20, "love": 36, "heartbreak": 26, "treasure": 42, "wonder": 42, "stardust": 28, "glimmer": 14}
ZOOM = 3
LINE = (92, 12, 44)
ROSE, PINK, SHINE = (238, 52, 96), (255, 132, 168), (255, 226, 236)
GOLD = [(255, 206, 60), (255, 244, 170), (255, 160, 50)]
STARS = [(120, 226, 255), (196, 130, 255), (255, 150, 226), (255, 232, 140)]


def heart(size, colour=ROSE, side=0):
    """A pixel heart about this wide, with a dark edge and a glint.  side -1 or 1: only that half, torn."""
    w = max(3, round(size)) | 1
    img = Image.new("RGBA", (w + 4, w + 4), (0, 0, 0, 0))
    px, c = img.load(), (w + 3) / 2
    inside = set()
    for y in range(w + 4):
        for x in range(w + 4):
            u, v = (x - c) / (w / 2) * 1.2, -(y - c) / (w / 2) * 1.2 + .1
            torn = c + (1.5 if y // 2 % 2 else -1.5) * (w > 8)
            if (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0 and (not side or (x - torn) * side >= 0):
                inside.add((x, y))
    for x, y in inside:
        u, v = (x - c) / w, (y - c) / w
        px[x, y] = (SHINE if w > 6 and (u + .24) ** 2 + (v + .2) ** 2 < .012 else
                    tuple(int(a * .78) for a in colour) if u + v > .3 else colour) + (255,)
    if w > 4:
        for x, y in {(x + i, y + j) for x, y in inside for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))} - inside:
            if 0 <= x < img.width and 0 <= y < img.height:
                px[x, y] = LINE + (255,)
    return img


def put(img, picture, x, y):
    """Centred there, as far as it is inside the picture."""
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(picture, (round(x - picture.width / 2), round(y - picture.height / 2)))
    img.alpha_composite(layer)


def hearts():
    for f in range(FRAMES["heart"]):                          # one that floats up and away
        img, _ = blank((14, 24))
        age = f / FRAMES["heart"]
        size = 6 * min(1, age * 5) * (1 if age < .6 else 1 - (age - .6) * 1.7)       # small: it is a detail, not a show
        put(img, heart(size, PINK), 7 + 1.5 * math.sin(age * 8), 19 - 13 * age)
        save(f"heart_{f}", img, zoom=2)

    rng, count = random.Random("love"), FRAMES["love"]
    side, c = 96, 48
    flying = [(math.tau * n / 14 + rng.uniform(-.15, .15), rng.uniform(.65, 1), rng.uniform(5, 10), rng.choice((ROSE, PINK))) for n in range(14)]
    sparks = [(rng.uniform(0, math.tau), rng.uniform(.4, 1.05), rng.choice(GOLD + [SHINE]), rng.randrange(3)) for _ in range(34)]
    for f in range(count):                                    # it swells, beats twice, and bursts into little ones
        img, d = blank((side, side))
        burst = max(0.0, (f - 14) / (count - 14))
        out = 1 - (1 - burst) ** 2.4
        if burst:
            for late, colour in ((0, PINK), (.18, SHINE)):
                r = 8 + 38 * (1 - (1 - min(1, max(0, burst * 1.6 - late))) ** 2)
                if late < burst * 1.6 < 1 + late:
                    d.ellipse([c - r, c - r, c + r, c + r], outline=colour + (255,), width=2 if burst < .3 else 1)
            for angle, reach, colour, beat in sparks:
                if burst < .5 or (f + beat) % 3:
                    mote(d, c + math.cos(angle) * 44 * reach * out, c + math.sin(angle) * 44 * reach * out + 6 * burst ** 2,
                         3.4 * (1 - burst) + .8, WHITE if (f + beat) % 4 == 0 else colour)
            for angle, reach, size, colour in flying:
                if burst < .93:
                    put(img, heart(size * (1 - burst * .65), colour), c + math.cos(angle) * 36 * reach * out,
                        c + math.sin(angle) * 34 * reach * out - 6 * burst)
        if burst < .55:
            swell = min(1, f / 5) * (1 + .22 * math.sin(min(f, 5) / 5 * math.pi)) if f < 6 else 1 + .16 * max(0, math.sin((f - 5) * .85))
            put(img, heart(34 * swell * (1 - burst * 1.7)), c, c)
        save(f"love_{f}", img, zoom=ZOOM)

    for f in range(FRAMES["heartbreak"]):                     # it appears, trembles, and falls in two
        img, _ = blank((56, 56))
        if f < 11:
            put(img, heart(24 * min(1, f / 4 + .2)), 28 + (f > 5) * (-1) ** f, 20)
        else:
            t = f - 11
            for way in (-1, 1):
                half = heart(24, side=way).rotate(-way * t * 4, Image.NEAREST)
                put(img, half, 28 + way * (1 + t * .7), 20 + t * t * .16)
        save(f"heartbreak_{f}", img, zoom=ZOOM)


def rays(d, x, y, f, strength, colours, reach):
    """Beams of light: slim wedges that sweep a little, long and short in turn, and grow thin as they go out."""
    for n in range(11):
        angle = -math.pi / 2 + (n - 5) * .27 + .09 * math.sin(f * .16 + n * 2)
        far = reach * min(1, strength * 1.4) * ((1 if n % 2 else .68) + .08 * math.sin(f * .5 + n * 3))
        wide = .055 * strength
        near, tip = 9, max(9, far)
        d.polygon([(x + math.cos(angle + a) * r, y + math.sin(angle + a) * r) for a, r in ((-wide, tip), (wide, tip), (wide, near), (-wide, near))],
                  fill=colours[n % len(colours)] + (255,))
        d.line([x + math.cos(angle) * near, y + math.sin(angle) * near, x + math.cos(angle) * tip * .8, y + math.sin(angle) * tip * .8],
               fill=WHITE + (255,))


def chest():
    """Light pours from the lid and a fountain of coins and gems goes up; or, with food inside, of stars."""
    w, h, count = 384, 330, FRAMES["treasure"]
    x0, y0 = w / 2, h - 62                                    # the open lid; the picture's lower edge is the floor
    coins = {k: [Image.open(os.path.join(OUT, f"coin_{k}_{n}.png")).convert("RGBA") for n in range(4)] for k in ("gold", "silver", "diamond")}
    for name, colours in (("treasure", GOLD), ("wonder", STARS[:3])):
        rng = random.Random(name)
        thrown = [(rng.uniform(0, 13), rng.uniform(-6.4, 6.4), rng.uniform(13, 21.5), rng.choice(("gold",) * 6 + ("silver", "diamond")),
                   rng.randrange(4)) for _ in range(24)]
        glints = [(rng.uniform(0, 16), rng.uniform(-7.5, 7.5), rng.uniform(7, 19), rng.choice(colours), rng.uniform(3, 9)) for _ in range(46)]
        for f in range(count):
            img, d = blank((w, h))
            strength = min(1, f / 5) * min(1, (count - f) / 26)
            small, sd = blank((w // ZOOM, h // ZOOM))
            rays(sd, x0 / ZOOM, y0 / ZOOM, f, strength, colours, 74)
            img.alpha_composite(small.resize((w, h), Image.NEAREST))
            if f < 4:
                mote(d, x0, y0, 34 - f * 7, WHITE)
            for start, vx, vy, colour, size in glints:
                t = f - start
                if 0 < t < 26 and (t < 14 or int(t) % 3):
                    mote(d, x0 + vx * t * .8, y0 - vy * t * .62 + .3 * t * t, size * (1 - t / 28) + .8, WHITE if int(t) % 5 == 0 else colour)
            if name == "treasure":
                for start, vx, vy, kind, spin in thrown:
                    t = f - start
                    y = y0 - vy * t + .72 * t * t
                    if t > 0 and y < h - 16:
                        put(img, coins[kind][(int(t) // 2 + spin) % 4], x0 + vx * t, y)
            save(f"{name}_{f}", img, zoom=1)


def visitor():
    rng, count, side = random.Random("stardust"), FRAMES["stardust"], 300
    c = side / 2
    dust = [(n * 2.4, rng.uniform(.3, 1), rng.choice(STARS), rng.uniform(4, 11), rng.randrange(3)) for n in range(58)]
    for f in range(count):                                    # stars whirl outward round the fish
        img, d = blank((side, side))
        age = f / count
        out = 1 - (1 - age) ** 2.2
        for late, colour in ((0, STARS[0]), (.2, STARS[2])):
            grown = age * 1.7 - late
            if 0 < grown < 1:
                r = 12 + 128 * (1 - (1 - grown) ** 2)
                d.ellipse([c - r, c - r, c + r, c + r], outline=colour + (255,), width=max(2, round(6 * (1 - grown))))
        for angle, reach, colour, size, beat in dust:
            if age > .5 and (f + beat) % 3 == 0:
                continue
            a = angle + out * 1.5
            mote(d, c + math.cos(a) * 136 * reach * out, c + math.sin(a) * 136 * reach * out, size * (1 - age) + 1, WHITE if (f + beat) % 4 == 0 else colour)
        save(f"stardust_{f}", img, zoom=1)
    motes = [(rng.uniform(-22, 22), rng.uniform(-24, 24), rng.choice(STARS), rng.uniform(4, 9), rng.uniform(0, .4)) for _ in range(9)]
    for f in range(FRAMES["glimmer"]):                        # what it leaves behind as it darts off
        img, d = blank((72, 84))
        for x, y, colour, size, start in motes:
            age = (f / FRAMES["glimmer"] - start) / .6
            if 0 <= age < 1:
                mote(d, 36 + x, 36 + y + age * 10, size * math.sin(math.pi * (.25 + .75 * age)) + .6, WHITE if .2 < age < .4 else colour)
        save(f"glimmer_{f}", img, zoom=1)


def main():
    hearts()
    chest()
    visitor()
    chime("snd_love", [523, 659, 784, 1047, 784, 1047, 1319], step=.1, tail=.6)
    chime("snd_treasure", [523, 659, 784, 1047, 1319, 1568, 1319, 1568, 2093], step=.075, tail=.6)
    chime("snd_visitor", [1047, 1319, 1175, 1568, 1397, 2093], step=.07, tail=.5)


if __name__ == "__main__":
    main()

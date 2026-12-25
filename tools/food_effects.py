"""Draws what the better pellets do: a trail while they sink, a burst when they are eaten, and for the
best two a cloud of glitter or stardust that stays round the fish for a moment.

Run:  python tools/food_effects.py    (needs Pillow, only to build)

Every picture is whole pixels, no half-transparent ones: Tk shows these over the desktop.
"""
import math
import os
import random

from PIL import Image, ImageDraw

from make_items import OUT, save, star

WHITE = (255, 255, 255)
# the richer the food, the more, the bigger and the longer.  The frame counts are in betta_tank.py too.
TIERS = {
    "premium": {"colours": [(255, 120, 90), (255, 196, 120)], "trail": 5, "reach": 24,
                "bite": 10, "side": 88, "sparks": 9, "rings": 0},
    "protein": {"colours": [(110, 226, 120), (206, 255, 130)], "trail": 8, "reach": 30,
                "bite": 12, "side": 116, "sparks": 14, "rings": 1},
    "gourmet": {"colours": [(255, 206, 60), (255, 244, 170), (255, 160, 50)], "trail": 13, "reach": 38,
                "bite": 15, "side": 156, "sparks": 24, "rings": 1, "cloud": 16},
    "royal": {"colours": [(196, 130, 255), (255, 150, 226), (120, 226, 255), (255, 232, 140)], "trail": 20, "reach": 46,
              "bite": 20, "side": 208, "sparks": 38, "rings": 2, "cloud": 30},
}
TRAIL, CLOUD = 12, 24
TRAIL_SIZE, CLOUD_SIZE = (56, 104), (210, 140)


def blank(size):
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def mote(d, x, y, size, colour):
    """A star when big, a square speck when small."""
    x, y = round(x), round(y)
    if size >= 3:
        star(d, x, y, round(size), colour)
    elif size >= 1:
        d.rectangle([x, y, x + round(size) - 1, y + round(size) - 1], fill=colour + (255,))


def trail(name, tier):
    """Motes rise from the pellet and fade; the last frame runs on into the first."""
    rng = random.Random(name)
    pellet = Image.open(os.path.join(OUT, f"pellet_{name}.png")).convert("RGBA")
    motes = [(n / tier["trail"], rng.uniform(-5, 5), rng.uniform(3, 9), rng.uniform(0, math.tau),
              rng.choice(tier["colours"]), rng.uniform(2.4, 5)) for n in range(tier["trail"])]
    cx, cy = TRAIL_SIZE[0] // 2, TRAIL_SIZE[1] // 2
    for f in range(TRAIL):
        img, d = blank(TRAIL_SIZE)
        for start, x, sway, turn, colour, size in motes:
            age = (f / TRAIL + start) % 1
            mote(d, cx + x + sway * age * math.sin(turn + age * 5), cy - 5 - age * tier["reach"],
                 size * (1 - age) + 0.8, WHITE if age < 0.12 else colour)
        img.alpha_composite(pellet, (cx - pellet.width // 2, cy - pellet.height // 2))
        save(f"trail_{name}_{f}", img, zoom=1)


def bite(name, tier):
    """A flash, rings, and sparks that fly out, slow down and sink."""
    rng = random.Random(name + "bite")
    side, count = tier["side"], tier["bite"]
    c, far = side / 2, side / 2 - 10
    sparks = [(math.tau * n / tier["sparks"] + rng.uniform(-.15, .15), rng.uniform(.4, 1), rng.choice(tier["colours"]),
               rng.uniform(3, 5 + tier["rings"] * 1.5), rng.randrange(3)) for n in range(tier["sparks"])]
    for f in range(count):
        img, d = blank((side, side))
        age = f / count
        for ring in range(tier["rings"]):
            grown = age * 1.7 - ring * .22
            if 0 < grown < 1:
                r = 6 + far * (1 - (1 - grown) ** 2)
                d.ellipse([c - r, c - r, c + r, c + r], outline=tier["colours"][ring] + (255,),
                          width=max(1, round(4 * (1 - grown))))
        if f < 3:
            mote(d, c, c, 6 + side / 16 - f * 3, WHITE)
        out = 1 - (1 - age) ** 2.4
        for angle, reach, colour, size, beat in sparks:
            if age > .45 and (f + beat) % 3 == 0:                # they twinkle as they go out
                continue
            mote(d, c + math.cos(angle) * far * reach * out, c + math.sin(angle) * far * reach * out + age * age * 8,
                 size * (1 - age) + .7, WHITE if (f + beat) % 4 == 0 else colour)
        save(f"bite_{name}_{f}", img, zoom=1)


def cloud(name, tier):
    """Glitter all round the fish: each mote swells, shines and goes out in its own time."""
    rng = random.Random(name + "cloud")
    w, h = CLOUD_SIZE
    motes = []
    for n in range(tier["cloud"]):
        angle, far = rng.uniform(0, math.tau), rng.uniform(.45, 1)
        motes.append((w / 2 + math.cos(angle) * far * (w / 2 - 12), h / 2 - 4 + math.sin(angle) * far * (h / 2 - 16),
                      rng.uniform(0, .6), rng.choice(tier["colours"]), rng.uniform(3, 7)))
    for f in range(CLOUD):
        img, d = blank(CLOUD_SIZE)
        for x, y, start, colour, size in motes:
            age = (f / CLOUD - start) / .38
            if 0 <= age < 1:
                shine = math.sin(age * math.pi)
                mote(d, x, y + age * 9, size * shine + .6, WHITE if shine > .9 else colour)
        save(f"cloud_{name}_{f}", img, zoom=1)


def main():
    for name, tier in TIERS.items():
        trail(name, tier)
        bite(name, tier)
        if "cloud" in tier:
            cloud(name, tier)


if __name__ == "__main__":
    main()

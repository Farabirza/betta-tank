"""Draws the finish line, and makes the sounds of a match and a show.

Run:  python tools/arena_art.py    (needs Pillow, only to build)

Everything else in sprites/arena is painted, and cut by slice_arena.py.
"""
import math
import os
import random
import wave

from PIL import Image, ImageDraw

import make_items

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sprites", "arena")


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
    noises()
    line_post()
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

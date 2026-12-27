"""Makes what is the same for every breakthrough: the dark room, the light and the rays behind the fish, and the sounds.

Run:  python tools/aura_art.py    (needs Pillow and numpy, only to build)

The flames themselves are drawn by aura.py, from the outline of the fish.  Half-transparent pictures are fine
here: they are only used inside the training window.
"""
import math
import os
import random
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "sprites", "arena")
sys.path.insert(0, ROOT)
from aura import LOOKS  # noqa: E402

WIDTH, HEIGHT, RATE = 640, 360, 22050


def picture(name, colour, alpha):
    a = np.zeros((*alpha.shape, 4), np.uint8)
    a[..., :3], a[..., 3] = colour, alpha.clip(0, 255)
    Image.fromarray(a, "RGBA").save(os.path.join(OUT, name + ".png"), optimize=True)


def light():
    y, x = np.mgrid[:HEIGHT, :WIDTH]
    dark = np.clip(.35 + np.hypot((x - 320) / 330, (y - 200) / 200) * .45, 0, .82) * 255
    for n in range(4):
        picture(f"aura_dim_{n}", (16, 8, 34), dark * (n + 1) / 4)
    for boost, look in LOOKS.items():
        y, x = np.mgrid[:320, :320]
        near = np.clip(1 - np.hypot(x - 160, y - 160) / 160, 0, 1) ** 1.6
        for n, bright in enumerate((110, 130, 150, 130)):
            picture(f"aura_halo_{boost}_{n}", look["glow"], near * bright)
        y, x = np.mgrid[-280:280, -280:280]
        near = np.clip(1 - np.hypot(x, y) / 280, 0, 1)
        for n in range(6):
            img = Image.new("L", (560, 560), 0)
            d = ImageDraw.Draw(img)
            for k in range(12):
                a, wide = math.tau * (k + n / 6) / 12, .055 if k % 2 else .085
                d.polygon([(280, 280)] + [(280 + 275 * math.cos(a + s), 280 + 275 * math.sin(a + s)) for s in (-wide, wide)], fill=70)
            picture(f"aura_rays_{boost}_{n}", look["bands"][1][1], np.asarray(img) * near)


def charge(boost):
    """It winds up for as long as the fish does (stage.CHARGE), and goes off with a whoosh."""
    rng, wind, long = random.Random(boost), .42, 1.5 if boost == 3 else 1.25
    turn, soft, softer, data = 0.0, 0.0, 0.0, []
    for i in range(int(RATE * long)):
        t = i / RATE
        noise = rng.uniform(-1, 1)
        if t < wind:
            p = t / wind
            turn += math.tau * (150 + (850 if boost == 3 else 620) * p ** 2) / RATE
            soft += (noise - soft) * (.03 + .3 * p)
            beat = .65 + .35 * math.sin(math.tau * (10 * t + 34 * t * t))
            data.append((math.sin(turn) + .4 * math.sin(turn * 1.5) + 1.2 * soft) * beat * (.12 + .6 * p * p) * min(1, (wind - t) * 200))
        else:
            t -= wind
            soft += (noise - soft) * (.05 + .5 * math.exp(-t * 5))
            softer += (noise - softer) * .02
            turn += math.tau * (52 + 120 * math.exp(-t * 22)) / RATE
            ring = sum(math.sin(math.tau * f * t) * math.exp(-max(0, t - k * .06) * 7) * (t > k * .06)
                       for k, f in enumerate((1047, 1319, 1568, 2093))) * .16 if boost == 3 else 0
            data.append((1.5 * soft * math.exp(-t * 4.5) + 2.2 * softer * math.exp(-t * 3) + 1.1 * math.sin(turn) * math.exp(-t * 6) + ring)
                        * min(1, t * 300) * min(1, (long - wind - t) * 12))
    peak = max(map(abs, data))
    with wave.open(os.path.join(OUT, f"charge_{boost}.wav"), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(b"".join(int(v / peak * .42 * 32767).to_bytes(2, "little", signed=True) for v in data))


def main():
    light()
    for boost in LOOKS:
        charge(boost)


if __name__ == "__main__":
    main()

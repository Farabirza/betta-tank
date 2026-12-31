"""Draws what buff food and stamina food do to the fish that eats it, and makes the sounds of the menu.

Run:  python tools/buff_effects.py    (needs Pillow, only to build)

Every picture is whole pixels, no half-transparent ones: Tk shows these over the desktop.  The frame count is in
betta_tank.py too.
"""
import math
import os
import random
import wave

from food_effects import WHITE, blank, mote
from make_items import OUT, save

FRAMES, SIZE = 34, (120, 90)                             # drawn at half size: a pixel is two on the screen
DARK = (30, 20, 44)
BUFFS = {"bloodworm": [(255, 92, 84), (255, 170, 60), (255, 226, 120)],
         "brineshrimp": [(255, 206, 60), (255, 244, 170), (255, 150, 40)],
         "daphnia": [(96, 226, 255), (170, 255, 214), (70, 150, 255)],
         "waxworm": [(255, 120, 160), (255, 206, 214), (255, 214, 140)],
         "mosquito": [(255, 150, 60), (255, 220, 120), (150, 230, 120)],
         "spirulina": [(60, 214, 170), (190, 255, 220), (40, 150, 170)],
         "moonjelly": [(110, 200, 255), (226, 246, 255), (150, 150, 255)],
         "fireshrimp": [(255, 84, 40), (255, 220, 90), (255, 150, 40)],
         "eggyolk": [(255, 190, 50), (255, 244, 200), (255, 226, 110)],
         "seagrape": [(130, 214, 60), (226, 255, 160), (70, 170, 60)],
         "beefheart": [(236, 70, 60), (255, 206, 180), (255, 130, 80)],
         "glassworm": [(150, 226, 246), (232, 250, 255), (90, 180, 230)],
         "clam": [(226, 178, 112), (255, 240, 206), (180, 130, 80)],
         "plankton": [(70, 236, 190), (200, 255, 236), (60, 190, 220)],
         "royaljelly": [(255, 196, 40), (255, 246, 170), (255, 150, 30)],
         "stamina": [(120, 236, 110), (210, 255, 140), (60, 200, 160)]}
COIN = [".ooo.", "oyyyo", "oywyo", "oyyyo", ".ooo."]
BOLT = ["..yy", ".yy.", "yyyy", "..yy", ".yy.", "yy.."]
DART = ["y...", "yy..", ".yy.", "..yy", ".yy.", "yy..", "y..."]
GEM = ["..y..", ".ywy.", "ywwwy", ".ywy.", "..y.."]
HEART = [".y.y.", "ywyyy", "yyyyy", ".yyy.", "..y.."]
BOOK = ["yy.yy", "ywywy", "ywywy", "yyyyy"]
MOON = [".yyy.", "yyy..", "yy...", "yyy..", ".yyy."]
FLAME = ["..y..", ".yy..", ".yyy.", "yywyy", "yywwy", ".yyy."]
UP = ["..y..", ".yyy.", "ywywy", "..w..", "..y.."]
LEAF = ["...yy", ".yywy", ".ywy.", "yyy..", "y...."]
FIST = [".yyyy", "ywyyy", "yyyyy", ".yyy.", ".yyy."]
SHIELD = ["yyyyy", "ywyyy", "ywyyy", ".yyy.", "..y.."]
EYE = [".yyy.", "ywowy", "ywowy", ".yyy."]
CROWN = ["y.y.y", "yyyyy", "ywywy", "yyyyy"]
SIGN = {"bloodworm": COIN, "brineshrimp": GEM, "daphnia": DART, "stamina": BOLT, "waxworm": HEART, "mosquito": BOLT,
        "spirulina": BOOK, "moonjelly": MOON, "fireshrimp": FLAME, "eggyolk": UP, "seagrape": LEAF,
        "beefheart": FIST, "glassworm": DART, "clam": SHIELD, "plankton": EYE, "royaljelly": CROWN}


def stamp(img, rows, x, y, colour):
    """A small sign with a dark edge, so it shows on every wallpaper."""
    x, y, key = round(x) - len(rows[0]) // 2, round(y) - len(rows) // 2, {"y": colour, "w": WHITE, "o": tuple(int(c * .7) for c in colour)}
    dots = {(x + i, y + j): key[c] for j, row in enumerate(rows) for i, c in enumerate(row) if c != "."}
    edge = {(i + a, j + b): DARK for i, j in dots for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))}
    for (i, j), c in {**edge, **dots}.items():
        if 0 <= i < img.width and 0 <= j < img.height:
            img.putpixel((i, j), c + (255,))


def buff(name, colours):
    """It draws in, flashes, and winds up round the fish; its signs pop out and rise."""
    rng, (w, h) = random.Random(name), SIZE
    cx, cy = w / 2, h / 2
    signs = [(-46 + 92 * (n + .5) / 6 + rng.uniform(-4, 4), rng.uniform(.2, .42), rng.uniform(20, 34)) for n in range(6)]
    dust = [(rng.uniform(0, math.tau), rng.uniform(.5, 1), rng.choice(colours), rng.uniform(2, 4.4), rng.randrange(3)) for _ in range(26)]
    for f in range(FRAMES):
        img, d = blank(SIZE)
        t = f / FRAMES
        if t < .16:                                              # drawn in
            for angle, far, colour, size, _ in dust:
                r = 1 - t / .16
                mote(d, cx + math.cos(angle) * 55 * far * r, cy + math.sin(angle) * 40 * far * r, 2.4, colour)
        else:
            u = (t - .16) / .84
            for late, colour in ((0, WHITE), (.1, colours[0]), (.2, colours[1])):        # rings
                q = (u - late) / .42
                if 0 < q < 1:
                    r = 1 - (1 - q) ** 2.4
                    d.ellipse([cx - 57 * r, cy - 42 * r, cx + 57 * r, cy + 42 * r], outline=colour + (255,), width=max(1, round(3 * (1 - q))))
            for turn in (0, .5):                                 # two ribbons of light wind upward round it
                for k in range(15):
                    at = u * 1.35 - k * .022
                    if 0 < at < 1:
                        a = math.tau * (turn + at * 1.6)
                        mote(d, cx + math.cos(a) * (44 - 10 * at), cy + 34 - 66 * at + math.sin(a) * 7,
                             (4.2 - k * .24) * (1 - max(0, u - .6) * 1.6), WHITE if k < 2 else colours[k // 5 % 3])
            out = 1 - (1 - u) ** 2.6
            for angle, far, colour, size, beat in dust:          # and dust flies off
                if u < .5 or (f + beat) % 3:
                    mote(d, cx + math.cos(angle) * 56 * far * out, cy + math.sin(angle) * 41 * far * out + 6 * u * u, size * (1 - u) + .4,
                         WHITE if (f + beat) % 5 == 0 else colour)
            for x, start, up in signs:
                q = (u - start) / .55
                if 0 < q < 1 and (q < .75 or f % 2):
                    stamp(img, SIGN[name], cx + x, cy + 16 - up * (1 - (1 - q) ** 2) - 8 * q, colours[0 if name == "stamina" else 1 if name == "bloodworm" else n_of(x)])
        save(f"buff_{name}_{f}", img, zoom=2)


def n_of(x):
    return 0 if x < 0 else 2


# ------------------------------------------------------------ sounds
RATE = 22050


def write(name, data, volume):
    peak = max(map(abs, data))
    with wave.open(os.path.join(OUT, f"snd_{name}.wav"), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(b"".join(int(v / peak * volume * 32767).to_bytes(2, "little", signed=True) for v in data))


def make(name, seconds, volume, at):
    """at(t, noise, soft noise): the sound at a moment."""
    rng, soft, data = random.Random(name), 0.0, []
    count = int(RATE * seconds)
    for i in range(count):
        noise = rng.uniform(-1, 1)
        soft += (noise - soft) * .22
        data.append(at(i / RATE, noise, soft) * min(1, i / 40) * min(1, (count - i) / 200))
    write(name, data, volume)


def bell(t, start, pitch, fade):
    t -= start
    return 0 if t < 0 else (math.sin(math.tau * pitch * t) + .4 * math.sin(math.tau * pitch * 2.76 * t) * math.exp(-t * 14)) * math.exp(-t * fade) * min(1, t * 500)


def sounds():
    tau = math.tau
    make("click", .06, .13, lambda t, n, s: (math.sin(tau * 620 * t) + .5 * math.sin(tau * 1330 * t) + 1.2 * s * math.exp(-t * 160)) * math.exp(-t * 85))
    make("page", .26, .15, lambda t, n, s: (n - s) * (math.exp(-((t - .07) / .035) ** 2) * .6 + math.exp(-((t - .16) / .045) ** 2)))
    make("buy", .75, .24, lambda t, n, s: (n - s) * .5 * (math.exp(-t * 90) + (t > .07) * math.exp(-max(0, t - .07) * 60))
         + bell(t, .1, 1976, 7) + bell(t, .1, 2637, 7) * .8 + bell(t, .2, 3136, 6) * .5)
    make("switch", .13, .14, lambda t, n, s: math.sin(tau * (740 if t < .05 else 1109) * t) * math.exp(-(t % .05 if t < .05 else t - .05) * 32))
    make("plop", .13, .16, lambda t, n, s: math.sin(tau * (360 * t + 3400 * t * t)) * math.exp(-t * 24) + .25 * s * math.exp(-t * 60))
    make("train", .85, .30, lambda t, n, s: sum((math.sin(tau * (88 * u + 5 * (1 - math.exp(-u * 30)))) + .5 * s * math.exp(-u * 40)) * math.exp(-u * 13)
                                                for u in (t, t - .16, t - .32) if u >= 0) + .35 * bell(t, .32, 1175, 5) + .3 * bell(t, .32, 1760, 6))
    make("buff", 1.05, .26, lambda t, n, s: sum(bell(t, k * .06, p, 5.5) for k, p in enumerate((523, 659, 784, 1047, 1319, 1568)))
         + .5 * s * math.exp(-((t - .12) / .09) ** 2) + .12 * bell(t, .42, 3136, 4) * (1 + math.sin(tau * 11 * t)))


def main():
    for name, colours in BUFFS.items():
        buff(name, colours)
    sounds()


if __name__ == "__main__":
    main()

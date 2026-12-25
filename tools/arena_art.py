"""Draws the places the tournament, the show and training happen in, the crowd, the gym's props, and the sounds of a match.

Run:  python tools/arena_art.py    (needs Pillow, only to build)

A backdrop is a little larger than the window it fills, so it can shake.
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


def bunting(img, y, sag, colours, step=14):
    d = ImageDraw.Draw(img)
    for x in range(W):
        d.point([x, y + sag * math.sin(math.pi * (x % 111) / 111)], fill=(40, 30, 50))
    for n, x in enumerate(range(5, W, step)):
        top = y + sag * math.sin(math.pi * ((x + 4) % 111) / 111) + 1
        d.polygon([(x, top), (x + 8, top), (x + 4, top + 9)], fill=colours[n % len(colours)])


def blades(img, x, count, height, colours, rng, spread=22):
    d = ImageDraw.Draw(img)
    for n in range(count):
        bx, tall, lean = x + rng.randint(-spread, spread), height * rng.uniform(.55, 1), rng.uniform(-9, 9)
        colour = colours[n % len(colours)]
        for i in range(round(tall)):
            t = i / tall
            cx = bx + lean * t * t + 2.2 * math.sin(t * 7 + n)
            wide = 2.4 * (1 - t) + .4
            d.line([cx - wide, FLOOR + 8 - i, cx + wide, FLOOR + 8 - i], fill=mix(colour, (255, 255, 255), .16 * t))


def coral(img, x, y, size, colour, rng):
    """Branches that fork until they are twigs."""
    d = ImageDraw.Draw(img)

    def grow(x, y, angle, length, thick):
        if length < 3:
            d.ellipse([x - 1, y - 1, x + 1, y + 1], fill=mix(colour, (255, 255, 255), .45))
            return
        nx, ny = x + math.cos(angle) * length, y - math.sin(angle) * length
        d.line([x, y, nx, ny], fill=mix((20, 16, 40), colour, .45 + .55 * min(1, 5 / length)), width=max(1, round(thick)))
        for turn in (-.5, .45):
            grow(nx, ny, angle + turn + rng.uniform(-.15, .15), length * rng.uniform(.62, .8), thick * .7)

    grow(x, y, math.pi / 2, size, size / 4)


def column(img, x, top, width, colour):
    d = ImageDraw.Draw(img)
    for i in range(width):
        shade = math.sin(math.pi * (i + 1) / (width + 1))
        d.line([x + i, top + 6, x + i, FLOOR + 4], fill=mix(mix(colour, (0, 0, 0), .55), colour, shade if i % 4 else shade * .7))
    for y, more in ((top, 4), (top + 4, 2), (FLOOR + 2, 4)):
        d.rectangle([x - more, y, x + width + more, y + 3], fill=mix(colour, (255, 255, 255), .15))
        d.line([x - more, y + 3, x + width + more, y + 3], fill=mix(colour, (0, 0, 0), .5))


def banner(img, x, top, tall, colour, trim):
    d = ImageDraw.Draw(img)
    d.polygon([(x, top), (x + 18, top), (x + 18, top + tall), (x + 9, top + tall - 7), (x, top + tall)], fill=colour)
    d.line([x + 1, top, x + 1, top + tall - 1], fill=mix(colour, (0, 0, 0), .35))
    d.line([x + 16, top, x + 16, top + tall - 1], fill=trim)
    d.rectangle([x - 1, top - 2, x + 19, top], fill=trim)
    make_items.star(d, x + 9, top + tall // 2 - 4, 4, trim)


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


def pond(rng):
    img = water((126, 196, 150), (30, 92, 98))
    light(img, [(40, 22, 40), (130, 30, 25), (240, 20, -10)], (240, 255, 190), .2)
    stands(img, 104, 5, (44, 104, 96), rng, FANS)
    d = ImageDraw.Draw(img)
    for x, w in ((14, 46), (88, 34), (196, 52), (282, 40)):          # lily pads, seen from under
        d.ellipse([x, -7, x + w, 5], fill=(42, 116, 62))
        d.arc([x, -7, x + w, 5], 10, 170, fill=(140, 200, 100))
    bunting(img, 20, 13, [(226, 92, 80), (250, 214, 110), (90, 150, 220)])
    ground(img, ((196, 176, 122), (150, 126, 84), (112, 92, 64)), rng)
    for x in (8, 38, 294, 324):
        blades(img, x, 9, 112, [(38, 120, 66), (64, 152, 78), (28, 96, 62)], rng, 15)
    ring_floor(img, (244, 232, 180))
    return img


def reef(rng):
    img = water((70, 176, 226), (18, 62, 128))
    light(img, [(20, 26, 50), (110, 18, 30), (170, 34, 10), (270, 20, -30)], (210, 246, 255), .17)
    stands(img, 98, 6, (30, 82, 142), rng, FANS)
    bunting(img, 14, 15, [(255, 122, 92), (255, 220, 120), (90, 224, 200)])
    ground(img, ((240, 216, 160), (206, 172, 118), (160, 126, 92)), rng)
    for x, size, colour in ((16, 27, (255, 104, 116)), (44, 19, (255, 176, 84)), (70, 13, (200, 110, 230)), (316, 28, (250, 120, 190)),
                            (288, 20, (100, 214, 190)), (262, 13, (255, 150, 90))):
        coral(img, x, FLOOR + 10, size, colour, rng)
    ring_floor(img, (255, 246, 214))
    return img


def coliseum(rng):
    img = water((108, 84, 172), (32, 34, 92))
    light(img, [(60, 24, 40), (150, 34, 0), (250, 24, -40)], (255, 214, 230), .17)
    d = ImageDraw.Draw(img)
    stone = (150, 134, 178)
    for x in range(-14, W, 45):                                        # an arcade behind the stands
        d.rectangle([x, 44, x + 45, 100], fill=(78, 66, 128))
        d.rectangle([x + 9, 62, x + 36, 100], fill=(38, 34, 88))
        d.ellipse([x + 9, 49, x + 36, 76], fill=(38, 34, 88))
        d.arc([x + 7, 47, x + 38, 78], 180, 360, fill=stone)
    d.rectangle([0, 38, W, 44], fill=mix(stone, (0, 0, 0), .2))
    d.line([0, 38, W, 38], fill=mix(stone, (255, 255, 255), .3))
    stands(img, 94, 7, (70, 56, 116), rng, FANS)
    ground(img, ((206, 180, 190), (156, 128, 156), (110, 88, 126)), rng, 1)
    for x in (10, 56, 260, 306):
        column(img, x, 26, 15, stone)
    for x in (31, 281):
        banner(img, x, 44, 54, (188, 48, 74), (246, 200, 96))
    ring_floor(img, (255, 226, 200))
    return img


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


def gym(rng):
    img = water((92, 190, 196), (24, 86, 116))
    light(img, [(50, 40, 20), (190, 44, -10)], (255, 246, 200), .2)
    d = ImageDraw.Draw(img)
    wood, dark = (134, 86, 58), (84, 50, 44)
    for x in range(0, W, 48):                                          # screens on the back wall
        d.rectangle([x + 4, 34, x + 44, 122], fill=mix((214, 226, 206), (60, 140, 150), .55))
        for i in (17, 31):
            d.line([x + i, 34, x + i, 122], fill=(64, 110, 116))
        for y in (56, 78, 100):
            d.line([x + 4, y, x + 44, y], fill=(64, 110, 116))
        d.rectangle([x, 28, x + 4, 150], fill=wood)
        d.line([x + 4, 28, x + 4, 150], fill=dark)
    for y, h in ((24, 8), (122, 5)):
        d.rectangle([0, y, W, y + h], fill=wood)
        d.line([0, y, W, y], fill=mix(wood, (255, 255, 255), .3))
        d.line([0, y + h, W, y + h], fill=dark)
    d.rectangle([0, 128, W, 156], fill=(52, 108, 116))
    ground(img, ((226, 206, 154), (188, 158, 108), (146, 116, 82)), rng, 1)
    for x in (22, 292):                                                # shell dumbbells on the floor
        d.rectangle([x, FLOOR + 9, x + 16, FLOOR + 11], fill=(90, 90, 110))
        for e in (x - 4, x + 15):
            d.ellipse([e, FLOOR + 4, e + 6, FLOOR + 16], fill=(196, 96, 92), outline=(96, 40, 54))
    for x in (4, 328):
        blades(img, x, 7, 74, [(34, 120, 96), (56, 158, 110)], rng, 10)
    return img


TILE = 320                       # a course repeats itself this often (at half size)


def wrapped(img, draw):
    """Draw on a tile so that what leaves one side comes in at the other."""
    wide = Image.new("RGBA", (TILE * 3, H), (0, 0, 0, 0))
    draw(wide)
    for n in range(3):
        img.alpha_composite(wide.crop((TILE * n, 0, TILE * (n + 1), H)))


def course(n, rng):
    """(the view behind a race, the ground it goes over), each a tile that repeats."""
    top, low, hill, sand, plants = (
        ((134, 206, 160), (44, 116, 112), (52, 124, 112), ((200, 180, 126), (152, 128, 86), (112, 92, 64)), [(38, 120, 66), (72, 160, 82)]),
        ((84, 188, 234), (26, 84, 156), (36, 104, 168), ((240, 216, 160), (206, 172, 118), (160, 126, 92)), [(255, 104, 116), (255, 176, 84), (200, 110, 230)]),
        ((130, 104, 190), (52, 48, 116), (74, 64, 134), ((206, 180, 190), (156, 128, 156), (110, 88, 126)), [(92, 78, 150), (120, 96, 170)]),
        ((30, 30, 92), (8, 10, 42), (24, 26, 78), ((120, 112, 190), (62, 56, 122), (38, 34, 84)), [(110, 220, 255), (190, 130, 255), (255, 130, 220)]))[n]
    far = water(top, low, 10).crop((0, 0, TILE, H)).convert("RGBA")
    d = ImageDraw.Draw(far)
    if n == 3:
        for _ in range(110):
            d.point([rng.randrange(TILE), rng.randrange(110)], fill=rng.choice(((140, 170, 255), (255, 240, 190), (90, 100, 190))))
        d.ellipse([214, 16, 254, 56], fill=(250, 240, 200))
        d.ellipse([206, 12, 244, 50], fill=mix(top, low, .15))
    for depth, height, fade in ((1, 46, .35), (2, 30, .7)):          # hills, the nearer the darker
        for x in range(TILE):
            a = math.tau * x / TILE
            y = 150 - height * (.6 + .3 * math.sin(a * depth + n) + .16 * math.sin(a * 5 + depth))
            d.line([x, y, x, H], fill=mix(mix(top, low, .7), hill, fade))
    if n == 2:                                                       # what is left of a city
        def ruins(wide):
            w = ImageDraw.Draw(wide)
            for x, tall in ((334, 62), (366, 80), (470, 48), (500, 74), (532, 74), (590, 56)):
                c = (112, 98, 160)
                w.rectangle([x, 150 - tall, x + 11, 160], fill=c)
                w.line([x + 3, 154 - tall, x + 3, 160], fill=(84, 72, 134))
                w.rectangle([x - 3, 146 - tall, x + 14, 150 - tall], fill=(142, 126, 186))
            w.rectangle([497, 68, 546, 73], fill=(142, 126, 186))
        wrapped(far, ruins)
    near = Image.new("RGBA", (TILE, H), (0, 0, 0, 0))

    def growth(wide):
        w = ImageDraw.Draw(wide)
        for _ in range(17):
            x, tall, c = rng.randrange(TILE, TILE * 2), rng.randrange(14, 44), rng.choice(plants)
            if n in (0, 2):
                for k in range(5):
                    lean = rng.uniform(-7, 7)
                    for i in range(tall):
                        t = i / tall
                        cx = x + k * 3 + lean * t * t
                        w.line([cx - 1.6 * (1 - t), 168 - i, cx + 1.6 * (1 - t), 168 - i], fill=mix(c, (0, 0, 0), .25 * (k % 2)))
            elif n == 1:
                coral(wide, x, 168, tall / 3.4, c, rng)
            else:
                crystal(wide, x, tall, rng.randint(-6, 6), c)

    wrapped(near, growth)
    d = ImageDraw.Draw(near)
    for x in range(TILE):
        a = math.tau * x / TILE
        y = 164 + round(2 * math.sin(a * 2) + 1.2 * math.sin(a * 5))
        d.line([x, y, x, H], fill=sand[1])
        d.line([x, y, x, y + 1], fill=sand[0])
    for _ in range(150):
        x, y = rng.randrange(TILE - 7), rng.randrange(170, H)
        d.line([x, y, x + rng.randrange(2, 7), y], fill=rng.choice((sand[0], sand[2], sand[2])))
    return far, near


def line_post():
    """The start and finish line, from the surface to the ground."""
    img = Image.new("RGBA", (12, 172), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for y in range(0, 172, 6):
        for x in (0, 6):
            d.rectangle([x, y, x + 5, y + 5], fill=(246, 240, 226, 255) if (x + y) // 6 % 2 else (36, 26, 48, 255))
    save("line", img)


def theatre(rng, dim):
    """The stage of the fish show.  dim: the lights go down for the last act."""
    mark = 131                             # where they perform: left of the middle, beside the table of points
    img = water((120, 52, 104), (52, 22, 74), 10)
    d = ImageDraw.Draw(img)
    gold = (226, 176, 82)
    for x in range(0, W, 14):                                          # the drapes at the back, fold by fold
        for i in range(14):
            fold = .5 + .5 * math.sin(math.tau * i / 14)
            d.line([x + i, 22, x + i, 150], fill=mix((74, 26, 82), (156, 58, 116), fold))
    for r, c in ((61, gold), (58, (122, 60, 40)), (55, (250, 226, 214))):   # a great shell to stand before
        d.pieslice([mark - r, 136 - r, mark + r, 136 + r], 180, 360, fill=c)
    for k in range(9):
        a = math.pi + math.pi * (k + .5) / 9
        d.line([mark, 136, mark + 54 * math.cos(a), 136 + 54 * math.sin(a)], fill=(236, 160, 170), width=2)
        x, y = mark + 58 * math.cos(a), 136 + 58 * math.sin(a)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 240, 230), outline=gold)
    for y, h, c in ((136, 12, (150, 92, 62)), (148, H - 148, (112, 64, 54))):    # the boards
        d.rectangle([0, y, W, y + h], fill=c)
    d.line([0, 136, W, 136], fill=(206, 146, 92))
    d.line([0, 148, W, 148], fill=gold)
    for x in range(-8, W, 26):
        d.line([x + 8, 137, x, 147], fill=(110, 64, 50))
    if dim:
        img = Image.blend(img, Image.new("RGB", img.size, (14, 8, 40)), .62)
        spot = Image.new("L", img.size, 0)
        s = ImageDraw.Draw(spot)
        s.polygon([(mark - 13, 0), (mark + 13, 0), (mark + 62, 142), (mark - 62, 142)], fill=66)
        s.ellipse([mark - 62, 132, mark + 62, 152], fill=110)
        img.paste(Image.new("RGB", img.size, (255, 236, 186)), (0, 0), spot)
    else:
        light(img, [(30, 14, 50), (208, 14, -50)], (255, 226, 170), .2)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 28):                                          # a valance with a gold fringe
        d.pieslice([x, 2, x + 28, 34], 0, 180, fill=(150, 30, 56), outline=gold)
    d.rectangle([0, 0, W, 17], fill=(128, 22, 50))
    d.line([0, 9, W, 9], fill=gold)
    for x in range(10, W, 20):
        d.ellipse([x - 2, 11, x + 2, 15], fill=(255, 238, 170))
    return img


def curtain():
    """The right half of the curtain; the left is its mirror image."""
    wide = 176
    img = Image.new("RGBA", (wide, 184), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for x in range(wide):
        fold = .5 + .5 * math.sin(math.tau * x / 22 + .6 * math.sin(x / 13))
        c = mix((104, 14, 42), (206, 46, 70), fold)
        d.line([x, 0, x, 183], fill=c + (255,))
        d.line([x, 166, x, 170], fill=mix((150, 104, 40), (250, 210, 110), fold) + (255,))
        if x % 3:
            d.line([x, 176, x, 183], fill=mix((150, 104, 40), (250, 210, 110), fold) + (255,))
    save("curtain_1", img)
    save("curtain_0", img.transpose(Image.FLIP_LEFT_RIGHT))


def judges():
    """Three who have seen it all: a lady pearl oyster, an old scholar of a fish and a musical puffer."""
    line, white = (36, 22, 50, 255), (255, 250, 240, 255)

    def eyes(d, y, gap=9, r=3):
        for x in (22 - gap, 22 + gap):
            d.ellipse([x - r, y - r, x + r, y + r], fill=white, outline=line)
            d.rectangle([x - 1, y - 1, x + 1, y + 1], fill=line)

    for n in range(3):
        img = Image.new("RGBA", (45, 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if n == 0:
            d.pieslice([1, 1, 43, 45], 180, 360, fill=(214, 130, 176, 255), outline=line)
            for k in range(1, 8):
                a = math.pi + math.pi * k / 8
                d.line([22, 24, 22 + 20 * math.cos(a), 23 + 21 * math.sin(a)], fill=(246, 188, 214, 255))
            d.ellipse([9, 9, 35, 35], fill=(246, 238, 250, 255), outline=(150, 130, 180, 255))
            d.ellipse([13, 12, 19, 17], fill=white)
            eyes(d, 21, 6)
            d.line([19, 28, 25, 28], fill=(206, 60, 90, 255))
            d.pieslice([2, 18, 42, 50], 0, 180, fill=(184, 96, 150, 255), outline=line)
        elif n == 1:
            d.polygon([(22, 0), (12, 12), (32, 12)], fill=(60, 110, 150, 255), outline=line)
            d.ellipse([5, 6, 39, 40], fill=(96, 158, 190, 255), outline=line)
            d.ellipse([12, 22, 32, 38], fill=(206, 226, 226, 255))
            eyes(d, 18, 7, 5)
            d.arc([8, 11, 22, 25], 0, 360, fill=(240, 200, 96, 255))
            d.arc([22, 11, 36, 25], 0, 360, fill=(240, 200, 96, 255))
            d.polygon([(22, 27), (12, 31), (13, 26)], fill=white)
            d.polygon([(22, 27), (32, 31), (31, 26)], fill=white)
        else:
            for k in range(14):
                a = math.tau * k / 14
                d.line([22 + 14 * math.cos(a), 22 + 14 * math.sin(a), 22 + 21 * math.cos(a), 22 + 21 * math.sin(a)],
                       fill=(196, 136, 50, 255), width=2)
            d.ellipse([5, 5, 39, 39], fill=(250, 200, 92, 255), outline=line)
            d.ellipse([11, 21, 33, 38], fill=(255, 240, 206, 255))
            eyes(d, 17, 8, 4)
            d.ellipse([18, 23, 26, 29], fill=(196, 70, 70, 255), outline=line)
            d.polygon([(22, 34), (14, 30), (14, 39)], fill=(180, 50, 90, 255), outline=line)
            d.polygon([(22, 34), (30, 30), (30, 39)], fill=(180, 50, 90, 255), outline=line)
        save(f"judge_{n}", img)
    desk = Image.new("RGBA", (190, 26), (0, 0, 0, 0))
    d = ImageDraw.Draw(desk)
    d.rectangle([0, 3, 189, 25], fill=(110, 28, 62, 255), outline=line)
    d.rectangle([0, 0, 189, 5], fill=(196, 130, 78, 255), outline=line)
    for x in range(6, 184, 12):
        d.arc([x, 0, x + 12, 13], 0, 180, fill=(236, 186, 92, 255))
    for x in (32, 95, 158):
        make_items.star(d, x, 18, 4, (240, 200, 96))
    save("desk", desk)
    rosette = Image.new("RGBA", (18, 26), (0, 0, 0, 0))
    d = ImageDraw.Draw(rosette)
    d.polygon([(4, 12), (2, 25), (6, 22), (9, 25), (9, 12)], fill=(40, 96, 190, 255), outline=line)
    d.polygon([(13, 12), (15, 25), (11, 22), (9, 25), (9, 12)], fill=(60, 124, 220, 255), outline=line)
    d.ellipse([0, 0, 17, 17], fill=(70, 136, 232, 255), outline=line)
    d.ellipse([4, 4, 13, 13], fill=(250, 214, 104, 255), outline=(170, 110, 40, 255))
    make_items.star(d, 8, 8, 2, (255, 244, 190))
    save("rosette", rosette)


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


def props():
    bag = Image.new("RGBA", (30, 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(bag)
    line = (40, 20, 40, 255)
    d.rounded_rectangle([1, 4, 28, 48], 8, fill=(186, 62, 70, 255), outline=line)
    d.rectangle([5, 9, 8, 42], fill=(232, 120, 110, 255))
    d.rectangle([22, 9, 26, 43], fill=(130, 38, 58, 255))
    d.rectangle([2, 15, 27, 18], fill=(244, 206, 120, 255))
    d.rectangle([2, 36, 27, 39], fill=(244, 206, 120, 255))
    d.rectangle([11, 0, 18, 4], fill=(90, 90, 110, 255), outline=line)
    save("bag", bag)
    pearl = Image.new("RGBA", (38, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(pearl)
    d.polygon([(1, 26), (37, 26), (30, 38), (8, 38)], fill=(214, 128, 150, 255), outline=line)
    for x in range(6, 35, 5):
        d.line([x, 27, 19 + (x - 19) * .6, 37], fill=(154, 74, 112, 255))
    d.ellipse([7, 4, 31, 28], fill=(240, 236, 255, 255), outline=(110, 100, 160, 255))
    d.ellipse([11, 8, 18, 14], fill=(255, 255, 255, 255))
    d.arc([10, 7, 28, 25], 10, 100, fill=(180, 170, 226, 255))
    save("pearl", pearl)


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
    for n, scene in enumerate((pond, reef, coliseum, grand)):
        save(f"level_{n}", scene(random.Random(n + 3)))
    save("gym", gym(random.Random(9)))
    for n in range(4):
        far, near = course(n, random.Random(n + 20))
        save(f"far_{n}", far.convert("RGB"))
        save(f"near_{n}", near)
    save("theatre", theatre(random.Random(1), False))
    save("theatre_dim", theatre(random.Random(1), True))
    curtain()
    judges()
    noises()
    line_post()
    fans()
    props()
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

"""Paints a fish's pictures: the template for its type, recoloured by its genes.

    python tools/bred_art.py '<genome as JSON>'
    python tools/bred_art.py --types        # the ready-made red ones in sprites/types/

Writes painted/<id>/{fry,baby,juvenile,adult}/{swim,turn,sick}_<n>.png and meta.json in the data folder.
The game runs this as its own process.  Needs Pillow and numpy.
"""
import colorsys
import copy
import json
import math
import os
import shutil
import sys

# numpy otherwise sets memory aside for every processor core, which painting never uses
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import genes  # noqa: E402
import paths  # noqa: E402
import slice_sheets as sheets  # noqa: E402

FLUTTER = .11          # how far the side fin swings each way, in radians
ADULT_SCALE = 0.7      # template pixels -> adult sprite, to match the shop fish (about 170 x 120)
JUVENILE = 0.75        # of the adult, as for the shop fish
CYAN = (60, 220, 230)


def ramp(c):
    """Five shades, dark to light, hue-shifted the way pixel artists do it."""
    if c not in _ramps:
        h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in c])
        _ramps[c] = [tuple(round(x * 255) for x in colorsys.hsv_to_rgb(
            (h + dh) % 1, min(1, max(0, s + ds)), min(1, max(.08, v + dv * max(v, .5)))))
            for dv, ds, dh in ((-.55, .18, -.05), (-.30, .10, -.025), (0, 0, 0),
                               (.14, -.04, .012), (.28, -.20, .025))]
    return _ramps[c]


_ramps = {}


def gradient(c, t):
    """Smooth dark->light gradient through the colour's ramp. t in 0..1."""
    r, t = ramp(c), max(0.0, min(1.0, t)) * 4
    i = min(3, int(t))
    return [r[i][k] + (r[i + 1][k] - r[i][k]) * (t - i) for k in range(3)]


def percentile(vals, q):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(len(vals) * q))]


def _hash(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535


def cells(x, y, size, seed):
    """Like a mosaic: (how far from the edge of its piece, a number of that piece)"""
    ix, iy = math.floor(x / size), math.floor(y / size)
    near = sorted((math.hypot(x - (i + .15 + .7 * _hash(i, j, seed)) * size, y - (j + .15 + .7 * _hash(i, j, seed + 1)) * size), _hash(i, j, seed + 2))
                  for i in range(ix - 1, ix + 2) for j in range(iy - 1, iy + 2))
    return near[1][0] - near[0][0], near[0][1]


def noise(x, y, scale, seed):
    x, y = x / scale, y / scale
    ix, iy = math.floor(x), math.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy

# Outlines traced on the 2000x1125 source art; all templates were drawn over this same body.
BODY = [(730, 490), (800, 455), (860, 450), (930, 440), (1000, 418), (1080, 390), (1180, 358), (1330, 353),
        (1390, 366), (1462, 402), (1532, 434), (1612, 474), (1704, 516), (1748, 545), (1750, 582),
        (1690, 610), (1640, 650), (1560, 690), (1500, 715), (1440, 728), (1380, 725), (1300, 730),
        (1200, 710), (1100, 695), (1000, 680), (900, 650), (830, 630), (770, 600), (730, 550)]
PECTORAL = [(1255, 610), (1280, 560), (1310, 545), (1355, 560), (1405, 605), (1425, 635), (1400, 665),
            (1350, 695), (1315, 712), (1280, 690), (1258, 650)]
EAR = [(1083, 625), (1085, 560), (1110, 505), (1150, 475), (1215, 468), (1262, 492), (1300, 540),
       (1365, 610), (1395, 640), (1350, 662), (1322, 720), (1272, 778), (1220, 792), (1150, 762),
       (1100, 700)]


# the gill and beard on the flaring drawing (veiltail_flare.webp), same coordinates as above
FLARE = [(1415, 560), (1450, 540), (1485, 600), (1530, 660), (1590, 675), (1645, 665), (1690, 630),
         (1710, 660), (1620, 790), (1515, 775), (1460, 735), (1415, 650)]


TEMPLATES = os.path.join(paths.BUNDLE, "tools", "templates")

with open(os.path.join(TEMPLATES, "box.json")) as f:
    BOX = json.load(f)


def at(x, y):
    """Template-art pixel (320x180) -> cropped template pixel."""
    return x - BOX[0], y - BOX[1]


def native(points):
    """Source-art coordinates -> template pixels (see betta_templates.py: /6.25, then cut)."""
    return [(x / 6.25 - BOX[0], y / 6.25 - BOX[1]) for x, y in points]


# where each template's eye was drawn (320x180 pixels); the painted eye must cover it exactly
EYES = {"plakat": (247, 90), "crowntail": (247, 90), "dumbo": (247, 90)}    # their heads sit further back
EYE = (258, 90)              # the rest


def set_roots():
    global TAIL_ROOT, DORSAL_ROOT, ANAL_ROOT, SIDE_ROOT, TAIL_X, DORSAL_Y, CENTRE, BELLY_X, HEAD_X
    TAIL_ROOT = at(129, 88)          # where the tail rays fan out from
    DORSAL_ROOT = at(192, 78)
    ANAL_ROOT = at(197, 47)          # virtual point the anal / ventral rays run away from
    SIDE_ROOT = at(224, 101)         # where the side fin joins, by the gill
    TAIL_X, DORSAL_Y = at(134, 88)
    CENTRE = at(197, 88)
    BELLY_X, HEAD_X = SIDE_ROOT[0] - 13, SIDE_ROOT[0] + 24     # the belly fins start here, and no fin is beyond this
AMP = {"plakat": 2.2, "halfmoon": 3.0, "double": 3.0, "dumbo": 3.0, "crowntail": 3.2, "veiltail": 4.0,
       "delta": 3.0, "spade": 3.2, "rosetail": 2.8,
       "halfsun": 3.0, "overhalfmoon": 2.8, "round": 2.2, "comb": 3.0, "feathertail": 2.8, "wild": 2.0}
OF_TAIL = {"veil": "veiltail", "halfmoon": "halfmoon", "plakat": "plakat",
           "crown": "crowntail", "double": "double", "delta": "delta", "spade": "spade", "rosetail": "rosetail",
           "halfsun": "halfsun", "overhalfmoon": "overhalfmoon", "round": "round", "comb": "comb", "feathertail": "feathertail", "wild": "wild"}


class Tpl:
    def __init__(self, name):
        self.name, self.amp = name, AMP[name]
        self.eye = at(*EYES.get(name, EYE))
        self.img = Image.open(os.path.join(TEMPLATES, name + ".png")).convert("RGBA")
        self.fin = "ear" if name == "dumbo" else "pectoral"
        mask = Image.new("L", self.img.size, 0)
        draw = ImageDraw.Draw(mask)
        draw.polygon(native(BODY), fill=255)
        self.still = mask.copy()                 # body + side fin never move
        side = native(EAR if name == "dumbo" else PECTORAL)
        ImageDraw.Draw(self.still).polygon(side, fill=255)
        self.side = Image.new("L", self.img.size, 0)
        ImageDraw.Draw(self.side).polygon(side, fill=255)
        self.under = mask.copy()                 # the whole body, also where the side fin lies over it
        self.hinge = SIDE_ROOT                   # the edge of the side fin that holds it
        draw.polygon(side, fill=0)               # side fin takes the fin colour
        self.body = mask.load()
        self.away = distances(self.still)

    def weight(self, x, y):
        """1 body, 0 fin, fading in over the tail stalk."""
        if not self.body[x, y]:
            return 0.0
        return min(1.0, max(0.0, (x - TAIL_X + 17) / 16))


def distances(mask):
    """Pixel distance from the mask, by growing it one ring at a time."""
    W, H = mask.size
    m = mask.load()
    d = {(x, y): 0 for y in range(H) for x in range(W) if m[x, y]}
    ring = list(d)
    while ring:
        nxt = []
        for x, y in ring:
            for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= p[0] < W and 0 <= p[1] < H and p not in d:
                    d[p] = d[(x, y)] + 1
                    nxt.append(p)
        ring = nxt
    return d


set_roots()
def template_for(genome):
    p = genes.phenotype(genome)
    return Tpl("dumbo" if p["ears"] else OF_TAIL[p["tail"]])


def fin_coords(x, y, side):
    """(which fin, angle along the fan, distance from its root) - follows the drawn rays."""
    if side:
        k, (rx, ry) = 3, SIDE_ROOT
    elif x < TAIL_X:
        k, (rx, ry) = 0, TAIL_ROOT
    elif y < DORSAL_Y:
        k, (rx, ry) = 1, DORSAL_ROOT
    else:
        k, (rx, ry) = 2, ANAL_ROOT
    return k, math.atan2(y - ry, x - rx) % (2 * math.pi), math.hypot(x - rx, y - ry)


def mix(a, b, m):
    return [a[i] + (b[i] - a[i]) * m for i in range(3)]


def clamp(v):
    return max(0.0, min(1.0, v))


# patterns whose scales are drawn (on the halfmoon's body) instead of worked out here
DRAWN = {"samurai": "samurai", "alien": "alien", "dragon scale": "dragon"}


def drawn(name):
    """{(x, y): (kind, shade)} of a pattern drawing: its white, near-black and red pixels."""
    im = Image.open(os.path.join(TEMPLATES, f"pattern_{name}.png")).convert("RGBA")
    px, found = im.load(), {}
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a < 8:
                continue
            _, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            kind = "white" if s < .25 and v > .45 else "dark" if v < .36 else "red"
            found[(x, y)] = (kind, (.3 * r + .59 * g + .11 * b) / 255)
    middle = {k: percentile([l for kind, l in found.values() if kind == k] or [.5], .5)
              for k in ("white", "dark", "red")}
    return {xy: (kind, clamp(.5 + (l - middle[kind]) * 1.6)) for xy, (kind, l) in found.items()}


def glow_of(p):
    """The most colourful of a fish's three colours, never too dark to glow."""
    h, s, v = max((colorsys.rgb_to_hsv(*[q / 255 for q in p[c]]) for c in ("fin", "accent", "body")),
                  key=lambda hsv: hsv[1] * hsv[2])
    return tuple(round(q * 255) for q in colorsys.hsv_to_rgb(h, s, max(v, .8)))


def nebula(p, glow, x, y, t, f, face, sheen):
    """A galaxy fish's colour here: night sky, glowing clouds and faint stars.
    f: how far out on a fin (0 on the body).  face: 0 on the body, 1 on the head.
    sheen: a shimmering fish's scales catch the light where the sky is dark, never over the clouds."""
    seed = p["seed"]
    sky = gradient((42, 34, 104), t * .8)
    if sheen:
        sky = mix(sky, gradient(CYAN, t), clamp((t - .4) * 2) * .45)
    n = .65 * noise(x + .5 * y, y * 1.3, 26, seed) + .35 * noise(x, y, 10, seed + 7)
    col = mix(sky, gradient(glow, t + .08), clamp((n - .5) * 4.5) * .85)
    col = mix(col, gradient(tuple(mix(glow, (255, 255, 255), .45)), t + .15), clamp((n - .64) * 6) * .8)   # bright hearts
    col = mix(col, gradient(glow, t + .15), clamp((f - .72) * 2.6) * .75)     # the fins' edges glow
    col = mix(col, gradient(tuple(mix(glow, p["body"], .3)), t + .06), face * .6)     # a face you can read
    cx, cy = x // 9, y // 9
    if face < .5 and _hash(cx, cy, seed + 21) < .42:
        sx, sy = (int((c + .1 + .8 * _hash(cx, cy, seed + s)) * 9) for c, s in ((cx, 22), (cy, 23)))
        if 0 <= x - sx <= 1 and 0 <= y - sy <= 1:
            col = mix(col, (225, 235, 255), .35 + .5 * _hash(cx, cy, seed + 24))
    return col


def big_stars(tpl, seed):
    """Where a galaxy fish's few big stars go: well apart, off the head, the side fin and the edges."""
    px, (W, H), found = tpl.img.load(), tpl.img.size, []
    for i in range(4000):
        x, y = int(_hash(i, 1, seed) * W), int(_hash(i, 2, seed) * H)
        inside = all(0 <= a < W and 0 <= b < H and px[a, b][3] and not tpl.side.getpixel((a, b))
                     for a, b in ((x, y), (x + 6, y), (x - 6, y), (x, y + 6), (x, y - 6)))
        if inside and x < tpl.eye[0] - 42 and all(math.hypot(x - a, y - b) > 30 for a, b in found):
            found.append((x, y))
            if len(found) == 7:
                break
    return found


def twinkle(img, stars, glow, frame):
    """A copy with the big stars on it, each brightening and fading in its own time."""
    out = img.copy()
    px = out.load()
    for n, (x, y) in enumerate(stars):
        light = .6 + .4 * math.sin(2 * math.pi * (frame / 16 + n * .38))
        for b in range(max(0, y - 6), min(out.height, y + 7)):
            for a in range(max(0, x - 6), min(out.width, x + 7)):
                if not px[a, b][3]:
                    continue
                dx, dy = abs(a - x), abs(b - y)
                col = mix(px[a, b][:3], gradient(glow, 1), clamp(1 - math.hypot(dx, dy) / 6) * .6 * light)
                if dx + dy <= 1:
                    col = mix(col, (255, 255, 255), .5 + .5 * light)
                elif min(dx, dy) == 0 and max(dx, dy) <= 5:                 # the four points
                    col = mix(col, (255, 255, 255), light * (1.15 - max(dx, dy) * .17))
                px[a, b] = (*[max(0, min(255, round(c))) for c in col], 255)
    return out


def recolor(genome, tpl):
    p = genes.phenotype(genome)
    W, H = tpl.img.size
    px = tpl.img.load()
    lum, bw, fins = {}, {}, {}
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a < 8:
                continue
            lum[(x, y)] = (.3 * r + .59 * g + .11 * b) / 255
            bw[(x, y)] = tpl.weight(x, y)
            if bw[(x, y)] < 1:
                fins[(x, y)] = fin_coords(x, y, tpl.side.getpixel((x, y)))
    tones = {}
    for part, pick in (("body", lambda w: w > .6), ("fin", lambda w: w < .4)):
        v = [lum[k] for k in lum if pick(bw[k])]
        tones[part] = (percentile(v, .5), max(.05, percentile(v, .97) - percentile(v, .03)))
    # how far out a pixel is, as smooth ovals around the body (no seams between fins)
    out_of = {k: math.hypot(k[0] - CENTRE[0], (k[1] - CENTRE[1]) * 1.9) for k in fins}
    longest = max(out_of.values())
    pat, seed, acc_c = p["pattern"], p["seed"], p["accent"]
    art = drawn(DRAWN[pat]) if pat in DRAWN else None
    glow = glow_of(p)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    po = out.load()
    for (x, y), L in lum.items():
        w = bw[(x, y)]
        res = {}
        for part in ("body", "fin"):
            if (part == "body" and w == 0) or (part == "fin" and w == 1):
                continue
            med, spread = tones[part]
            t = clamp(.5 + (L - med) / spread * 1.1)          # median shade = the gene colour
            col = gradient(p[part], t)
            acc = gradient(acc_c, clamp(.5 + (t - .5) * 1.35))  # accent keeps the ray shading
            f, ray, blot_x, blot_y = 0.0, .5, x, y
            if part == "fin":
                k, ang, r = fins[(x, y)]
                f = 0.0 if tpl.still.getpixel((x, y)) else out_of[(x, y)] / longest
                ray = noise(ang * 30, k * 7.0, 1, seed + 9)     # one value per ray
                blot_x, blot_y = ang * (16 if k == 0 else 34) + k * 40, r / 3.2
            else:
                blot_x, blot_y = x / 3.2, y / 3.2
            if part == "fin":                                    # streaked tips, hard edged
                start = {"ombre": .62, "solid": .8, "marble": .86, "butterfly": .84, "mustard gas": .45,
                         "samurai": .86, "dragon scale": .84}.get(pat, 2)
                if f > start + (.5 - ray) * (.12 if pat == "butterfly" else .3):
                    col = acc
            if pat == "cambodian" and part == "body":
                col = gradient((244, 208, 196), t)
            elif art and part == "body":
                kind, shade = art.get((x, y), ("red", t))
                if kind == "white":
                    col = gradient(acc_c, shade + .1)
                    if pat == "dragon scale":                         # metallic on any colour
                        col = mix(col, (236, 240, 250), .4 * clamp(shade * 1.5))
                elif kind == "dark":
                    col = [c * .7 for c in gradient(p["body"], shade * .7)]
                elif pat != "dragon scale":                      # flecks take the fin colour
                    col = gradient(p["fin"], shade * .6)
            elif pat == "galaxy":
                if part == "fin" and tpl.side.getpixel((x, y)):
                    col = gradient(glow, t + .1)                 # the side fin stands out
                else:
                    col = nebula(p, glow, x, y, t, f, clamp((x - tpl.eye[0] + 32) / 14) if part == "body" else 0,
                                 p["shimmer"] and part == "body")
            elif pat == "alien":                                 # dark fins, bright rays
                col = mix(gradient((28, 26, 44), t), gradient(acc_c, t), clamp((t - .4) * 2.2))
            elif pat == "reed tiger":                            # dark bars down the body, like reeds, and banded fins
                if part == "body":
                    bar = math.sin((x + 7 * noise(x, y, 14, seed)) * .36 + .05 * (y - CENTRE[1]))
                    if bar > .35 and x < tpl.eye[0] - 14:
                        col = mix(col, acc, clamp((bar - .35) * 5))
                elif math.sin(f * 21 + 3 * noise(ang * 9, 1, 2, seed)) > .45:
                    col = mix(col, acc, .8)
            elif pat == "forest leopard":                        # rings with a dark heart, smaller ones on the fins
                n = noise(x, y, 7, seed) if part == "body" else noise(blot_x, blot_y, 3.2, seed)
                if .58 < n < .72 or n < .1:
                    col = mix(col, acc, .92)
                elif n >= .72:
                    col = mix(col, acc, .4)
            elif pat == "coral mosaic":                          # little tiles in two colours, pale between them
                edge, piece = cells(x, y, 11 if part == "body" else 15, seed)
                col = acc if edge < 1.5 else gradient(p["body" if (piece < .6) == (part == "body") else "fin"], t + (piece * 7 % 1 - .5) * .22)
            elif pat == "deep lantern":                          # lights along a dark fish, and round its fins
                col = gradient(p[part], t * .8)
                if part == "body":
                    row = round((y - CENTRE[1]) / 17)
                    dx = (x + 7 * (row % 2) + 7) % 14 - 7
                    far = math.hypot(dx, y - CENTRE[1] - 17 * row - 2 * math.sin(x * .07))
                    if x < tpl.eye[0] - 12:
                        col = mix(col, gradient(acc_c, 1 if far < 1.6 else .7), 1 if far < 2.6 else .35 if far < 4.5 else 0)
                elif f > .8 + (.5 - ray) * .2:
                    col = acc
                elif ray > .72:
                    col = mix(col, acc, .45)
            elif pat == "marble":
                if noise(blot_x, blot_y, 5, seed) > .57:
                    col = acc
            elif pat == "koi":
                n = noise(blot_x, blot_y, 4.5, seed)
                if n > .64:
                    col = acc
                elif n < .2:
                    col = gradient((40, 34, 56), t)
            # cool shadows and glints follow the template's own shading, so no speckle
            if t < .3:
                col = mix(col, gradient(acc_c, .08), clamp((.3 - t) * 1.6) * .4)
            elif t > .8:
                col = mix(col, mix(gradient(acc_c, 1.0), (255, 255, 255), .3), clamp((t - .8) * 3) * .5)
            if p["shimmer"] and part == "body" and pat != "galaxy" and noise(x, y, 3, seed + 5) > .55:
                col = mix(col, gradient(CYAN, t + .1), .6)
            res[part] = col
        col = res["fin"] if w == 0 else res["body"] if w == 1 else mix(res["fin"], res["body"], w)
        if L < .12:
            col = [c * (L / .12) * .8 + 8 for c in col]
        eye = math.hypot(x - tpl.eye[0], y - tpl.eye[1])
        if eye <= 3.4:                            # a dark pupil whatever the body colour
            col = (238, 240, 246) if math.hypot(x - tpl.eye[0] - 1, y - tpl.eye[1] + 1.5) <= 1.2 else (10, 8, 14)
        elif eye <= 5.6:                          # pale iris ring, so it reads on dark fish too
            col = mix(col, (232, 214, 160), .55)
        elif eye <= 7:
            col = mix(col, (10, 8, 14), .6)
        po[x, y] = (*[max(0, min(255, round(c))) for c in col], px[x, y][3])
    return out


def bare(base, tpl):
    """The fish without its side fin: the scales just behind it, copied over the place, and below the body
    the fin that hangs there."""
    out = base.copy()
    src, po, side, body = base.load(), out.load(), tpl.side.load(), tpl.under.load()
    x0, y0, x1, y1 = tpl.side.getbbox()
    for y in range(y0, y1):
        for x in range(x0, x1):
            if side[x, y]:
                far = x
                while far > 0 and side[far, y]:
                    far -= 1
                far -= x - far                            # mirrored, so the pattern runs on without a seam
                if body[x, y] and far > 0 and body[far, y]:
                    po[x, y] = src[far, y]
                    continue
                low = y
                while low < y1 and side[x, low]:
                    low += 1
                low = min(low + low - y, base.height - 1)
                po[x, y] = src[x, low]
    return out


def flutter(out, base, frame, tpl):
    """The side fin over it, beating twice while the others wave once."""
    src, po, side = base.load(), out.load(), tpl.side.load()
    beat = 2 * math.pi * 2 * frame / 16
    x0, y0, x1, y1 = tpl.side.getbbox()
    rx, ry = tpl.hinge
    long = max(math.hypot(x - rx, y - ry) for x in (x0, x1) for y in (y0, y1))
    for y in range(max(0, y0 - 8), min(out.height, y1 + 8)):
        for x in range(max(0, x0 - 8), min(out.width, x1 + 8)):
            dx, dy = x - rx, y - ry
            tip = math.hypot(dx, dy) / long
            turn = -FLUTTER * math.sin(beat - tip * 1.1) * min(1.0, tip * 1.5) - FLUTTER * math.sin(tip * 1.1) * min(1.0, tip * 1.5)
            sx = round(rx + dx * math.cos(turn) - dy * math.sin(turn))
            sy = round(ry + dx * math.sin(turn) + dy * math.cos(turn))
            if 0 <= sx < out.width and 0 <= sy < out.height and side[sx, sy] and src[sx, sy][3]:
                po[x, y] = src[sx, sy]


def swim(base, frame, tpl, under=None):
    """Fake swim: one broad wave down all the fins, reaching further towards their tips.  The top, bottom and
    belly fins are shorter than the tail, so they give sooner, and a ripple runs along them from the front."""
    W, H = base.size
    side, base = base, under or base
    src = base.load()
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    po = out.load()
    t = 2 * math.pi * frame / 16
    for y in range(H):
        for x in range(W):
            d = tpl.away[(x, y)]
            if d == 0:
                po[x, y] = src[x, y]
                continue
            fin = min(1.0, max(0.0, (x - TAIL_X + 6) / 16))         # 0 in the tail, 1 in the other fins
            w = min(1.0, d / (40 - 10 * fin)) ** 1.35 * min(1.0, max(0.0, (HEAD_X - x) / 10))
            ripple = fin * w * tpl.amp * min(1.0, max(0.0, (BELLY_X - x) / 12))        # the thin belly fins only wave
            sx = round(x - tpl.amp * 1.7 * w * math.sin(t - y * .025 - x * .012) - ripple * .5 * math.sin(t + x * .09))
            sy = round(y - tpl.amp * 1.2 * w * math.sin(t + x * .028 + 1.2) - ripple * .8 * math.sin(t + x * .09 + .6))
            if 0 <= sx < W and 0 <= sy < H and tpl.away[(sx, sy)] > 0:
                po[x, y] = src[sx, sy]
    if under:
        flutter(out, side, frame, tpl)
    return out


def shrink(img, factor):
    """Smaller, with no half-transparent edge and never the window's invisible colour."""
    size = (round(img.width * factor), round(img.height * factor))
    small = img.convert("RGBa").resize(size, Image.BOX).convert("RGBA")
    small.putalpha(small.getchannel("A").point(lambda a: 255 if a >= 128 else 0))
    px = small.load()
    for y in range(small.height):
        for x in range(small.width):
            if not px[x, y][3]:
                px[x, y] = (0, 0, 0, 0)
            elif px[x, y][:3] == (1, 2, 3):
                px[x, y] = (1, 2, 4, 255)
    return small


def outline(img):
    """Darken the rim again: shrinking thins the drawn outline away."""
    px = img.load()
    W, H = img.size
    rim = [(x, y) for y in range(H) for x in range(W) if px[x, y][3] and any(
        not (0 <= a < W and 0 <= b < H) or not px[a, b][3]
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))]
    for x, y in rim:
        r, g, b, a = px[x, y]
        px[x, y] = (int(r * .4), int(g * .4), int(b * .4) + 4, a)
    return img


SET_BACK = -15         # template pixels, measured against the veiltail head


def flaring(genome, tpl):
    """The fish repainted with its gills open, and the area where that shows."""
    drawn = Image.open(os.path.join(TEMPLATES, "flare.png")).convert("RGBA")
    dx = SET_BACK if tpl.name in EYES else 0          # some types' heads sit further back
    shifted = Image.new("RGBA", tpl.img.size, (0, 0, 0, 0))
    shifted.paste(drawn, (dx, 0))
    area = Image.new("L", tpl.img.size, 0)
    ImageDraw.Draw(area).polygon([(x + dx, y) for x, y in native(FLARE)], fill=255)
    area.paste(0, mask=tpl.side)                      # a dumbo's ear stays on top
    area.paste(0, mask=shifted.getchannel("A").point(lambda a: 0 if a else 255))
    head = copy.copy(tpl)
    head.img = tpl.img.copy()
    head.img.paste(shifted, mask=area)
    body = Image.new("L", tpl.img.size, 0)
    ImageDraw.Draw(body).polygon(native(BODY), fill=255)
    body.paste(0, mask=tpl.side)
    body.paste(255, mask=area)                        # the beard takes the body colour
    head.body = body.load()
    head.still = tpl.still.copy()
    head.still.paste(255, mask=area)
    return recolor(genome, head), area


def save_flare(folder, normal, flared, area, factor):
    """flare.png: just the pixels that change, to lay over any swim frame.  Returns its corner."""
    big = outline(shrink(flared, factor))
    mask = area.resize(big.size, Image.BOX).point(lambda a: 255 if a >= 64 else 0).load()
    a, b = big.load(), normal.load()
    patch = Image.new("RGBA", big.size, (0, 0, 0, 0))
    po = patch.load()
    for y in range(big.height):
        for x in range(big.width):
            if mask[x, y] and a[x, y][3] and a[x, y] != b[x, y]:
                po[x, y] = a[x, y]
    x0, y0, x1, y1 = patch.getbbox()
    # corner and size in fours, so every "Fish size" setting drops the same pixels as the frames
    x0, y0 = x0 // 4 * 4, y0 // 4 * 4
    patch.crop((x0, y0, x0 + (x1 - x0 + 3) // 4 * 4, y0 + (y1 - y0 + 3) // 4 * 4)).save(
        os.path.join(folder, "flare.png"))
    return [x0, y0]


def paint(genome, out_name):
    """All three growth stages into sprites/<out_name>; returns what goes in its meta.json."""
    tpl = template_for(genome)
    base = recolor(genome, tpl)
    under = bare(base, tpl)
    p = genes.phenotype(genome)
    if p["pattern"] == "galaxy":
        stars, glow = big_stars(tpl, p["seed"]), glow_of(p)
        swim_big = [swim(twinkle(base, stars, glow, i), i, tpl, twinkle(under, stars, glow, i)) for i in range(16)]
    else:
        swim_big = [swim(base, i, tpl, under) for i in range(16)]
    stages = {"adult": [outline(shrink(f, ADULT_SCALE)) for f in swim_big]}
    stages["juvenile"] = [outline(shrink(f, ADULT_SCALE * JUVENILE)) for f in swim_big]
    fry = sheets.cut("baby", False, sheets.BABY_SIZE)          # the same fry as every other fish
    stages["baby"] = [sheets.tint(frame, stages["adult"][0]) for frame in fry]
    hatchling = sheets.cut("fry", False, sheets.FRY_SIZE)     # the stage before: just out of the egg
    stages["fry"] = [sheets.tint(frame, stages["adult"][0]) for frame in hatchling]
    meta = {stage: sheets.save_stage(out_name, stage, frames) for stage, frames in stages.items()}
    flared, area = flaring(genome, tpl)
    for stage, factor in (("adult", ADULT_SCALE), ("juvenile", ADULT_SCALE * JUVENILE)):
        folder = os.path.join(paths.art_dir(out_name), stage)
        meta[stage]["flare"] = save_flare(folder, stages[stage][0], flared, area, factor)
    return meta


def save(genome, name):
    folder = paths.art_dir(name)
    meta = paint(genome, name)
    with open(os.path.join(folder, "meta.tmp"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    os.replace(os.path.join(folder, "meta.tmp"), os.path.join(folder, "meta.json"))  # "it's ready"


def run(args):
    if args == ["--types"]:          # shown while a new fish is being painted
        # the drawings changed: your fish are painted again from save.json when the game starts
        shutil.rmtree(paths.art_dir("painted"), ignore_errors=True)
        for kind in genes.TYPES:
            save(genes.plain(kind), f"types/{kind}")
            print(kind, flush=True)
        # the grey fry of a mystery fish, which must not give its colours away
        save(genes._genome(genes.INK, genes.VIOLET, genes.INK, "solid", "veil"), "types/mystery")
        return
    genome = genes.clean(json.loads(args[0]))
    if not genome:
        sys.exit("not a genome")
    save(genome, f"painted/{genes.art_id(genome)}")


if __name__ == "__main__":
    run(sys.argv[1:])

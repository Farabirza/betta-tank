"""Cuts the decorations fish play on, turns the water wheel, and crumples the letter.

Run:  python tools/slice_play.py      (needs Pillow and numpy, only to build)

- source/decor_3.jpg            a hoop, the stand of a water wheel and its wheel; a mirror, a hot spring and a moss ball
- sprites/letters/sheet.png     the empty letter (tools/slice_letters.py), as a sheet of triangles that folds into a ball
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import slice_arena as arena  # noqa: E402
import slice_items as items  # noqa: E402
import slice_sheets as sheets  # noqa: E402
from slice_more import dangle  # noqa: E402

PLAIN = {0: ("hoop", .44), 3: ("mirror", .4), 4: ("vent", .36)}      # cell -> its name and scale
WHEEL, BALL, FRAMES = .38, .32, 16
LETTERS = os.path.join(sheets.ROOT, "sprites", "letters")
CRUMPLE, BALL_SIZE = 14, 64              # pictures, and the radius of the ball of paper


def piece(sheet, n):
    """What is in this cell, without scraps, trimmed."""
    a = np.array(arena.cut(arena.cell(sheet, 3, 2, n)))
    a[~sheets.neighbours(items.largest(sheets.neighbours(a[..., 3] > 0)))] = 0
    img = Image.fromarray(a)
    return img.crop(img.getchannel("A").getbbox())


def small(img, scale):
    return items.shrink(img, (img.width * scale, img.height * scale))


def hub(img):
    """The middle of the wheel: halfway between its tips."""
    return img.width / 2, img.height / 2


def wheel(sheet):
    """Eight spokes: an eighth of a turn, and it looks the same again."""
    stand, round_ = piece(sheet, 1), piece(sheet, 2)
    side = round(math.hypot(*round_.size)) + 4
    room = Image.new("RGBA", (side, side))
    room.paste(round_, tuple(round(side / 2 - c) for c in hub(round_)))
    axle = stand.width / 2, stand.width * .125                      # the bolt in its cap
    size = max(side, stand.width), round(side / 2 + stand.height - axle[1])
    frames = []
    for n in range(FRAMES):
        whole = Image.new("RGBA", size)
        turned = room.rotate(-45 * n / FRAMES, Image.NEAREST)
        whole.paste(turned, ((size[0] - side) // 2, 0), turned)
        whole.paste(stand, (round(size[0] / 2 - axle[0]), round(side / 2 - axle[1])), stand)
        frames.append(small(whole, WHEEL))
    boxes = [f.getchannel("A").getbbox() for f in frames]
    box = min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    for n, frame in enumerate(frames):
        arena.save(os.path.join(items.ITEMS, f"wheel_{n}"), frame.crop(box))
    arena.save(os.path.join(items.ITEMS, "wheel"), frames[0].crop(box))
    print("wheel", frames[0].crop(box).size)


def decorations():
    sheet = arena.source("decor_3")
    for n, (kind, scale) in PLAIN.items():
        img = small(piece(sheet, n), scale)
        arena.save(os.path.join(items.ITEMS, kind), img)
        print(kind, img.size)
    wheel(sheet)
    ball = small(piece(sheet, 5), BALL)
    wide = Image.new("RGBA", (ball.width + 20, ball.height))        # room to swing in
    wide.paste(ball, (10, 0))
    arena.save(os.path.join(items.ITEMS, "mossball"), wide)
    for i in range(FRAMES):
        arena.save(os.path.join(items.ITEMS, f"mossball_{i}"), dangle(wide, 10, i, .1))
    print("mossball", wide.size)


# ------------------------------------------------------------ the letter
def crumple():
    """A net of triangles over the sheet: its points are drawn into a ball, each its own way, and each triangle takes
    the light by how it lies."""
    sheet = Image.open(os.path.join(LETTERS, "sheet.png")).convert("RGBA")
    w, h = sheet.size
    rng = np.random.default_rng(7)
    cols, rows = 9, 12
    flat = np.array([[x * w / cols, y * h / rows] for y in range(rows + 1) for x in range(cols + 1)])
    inner = (flat[:, 0] > 0) & (flat[:, 0] < w) & (flat[:, 1] > 0) & (flat[:, 1] < h)
    flat[inner] += rng.uniform(-.32, .32, (inner.sum(), 2)) * (w / cols, h / rows)
    middle = np.array([w / 2, h / 2])
    out = flat - middle
    angle = np.arctan2(out[:, 1], out[:, 0]) + rng.normal(0, .55, len(flat))
    far = np.hypot(out[:, 0] / w, out[:, 1] / h) * 2
    reach = BALL_SIZE * np.clip(rng.uniform(.25, 1.1, len(flat)) + .25 * (far > .95), 0, 1)      # the edges end up outside
    ball = middle + np.stack([np.cos(angle), np.sin(angle)], 1) * reach[:, None]
    depth = rng.uniform(0, 1, len(flat)) * 70                       # how far each point comes forward
    late = rng.uniform(0, .25, len(flat)) + .15 * (1 - far)         # the edges are drawn in first
    faces = []
    for y in range(rows):
        for x in range(cols):
            a, b, c, d = (y * (cols + 1) + x + k for k in (0, 1, cols + 1, cols + 2))
            faces += [(a, b, d), (a, d, c)] if rng.random() < .5 else [(a, b, c), (b, d, c)]
    texture = np.array(sheet)
    for n in range(CRUMPLE):
        t = (n + 1) / CRUMPLE
        part = np.clip((t - late * (1 - t)) / (1 - late * (1 - t)), 0, 1) ** 1.25
        at = flat + (ball - flat) * part[:, None]
        high = depth * np.sin(part * math.pi / 2)
        canvas = np.zeros((h, w, 4), np.uint8)
        for face in sorted(faces, key=lambda f: high[list(f)].mean()):
            p, q = at[list(face)], flat[list(face)]
            u, v = np.append(p[1] - p[0], high[face[1]] - high[face[0]]), np.append(p[2] - p[0], high[face[2]] - high[face[0]])
            normal = np.cross(u, v)
            normal = normal / (np.linalg.norm(normal) or 1) * (1 if normal[2] >= 0 else -1)
            light = 1 + min(1, t * 2.2) * (float(normal @ (-.42, -.55, .72)) - .76) * .6
            x0, y0 = np.floor(p.min(0)).astype(int).clip(0)
            x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int) + 1, (w, h))
            if x1 <= x0 or y1 <= y0:
                continue
            mask = Image.new("1", (x1 - x0, y1 - y0))
            ImageDraw.Draw(mask).polygon([(px - x0, py - y0) for px, py in p], fill=1, outline=1)
            ys, xs = np.nonzero(np.array(mask))
            basis = np.stack([p[1] - p[0], p[2] - p[0]], 1)
            if abs(np.linalg.det(basis)) < 1e-6:
                continue
            st = np.linalg.inv(basis) @ (np.stack([xs + x0, ys + y0]) - p[0][:, None])
            src = (q[0][:, None] + np.stack([q[1] - q[0], q[2] - q[0]], 1) @ st).round().astype(int)
            took = texture[src[1].clip(0, h - 1), src[0].clip(0, w - 1)].astype(float)
            solid = took[:, 3] > 0
            took[:, :3] = (took[:, :3] * (light, light ** 1.15, light ** 1.45)).clip(0, 255)       # warm shadows
            canvas[(ys + y0)[solid], (xs + x0)[solid]] = took[solid].astype(np.uint8)
        solid = canvas[..., 3] > 0                                  # a dark line round it, once it is a thing and not a sheet
        if t > .5:
            edge = solid & ~(np.pad(solid, 1)[:-2, 1:-1] & np.pad(solid, 1)[2:, 1:-1] & np.pad(solid, 1)[1:-1, :-2] & np.pad(solid, 1)[1:-1, 2:])
            canvas[edge, :3] = (112, 78, 46)
        img = Image.fromarray(canvas)
        if n == CRUMPLE - 1:
            img = img.crop(img.getbbox())                           # the ball itself, to throw
        arena.save(os.path.join(LETTERS, f"crumple_{n}"), img, 96)
    print("crumple", img.size)


if __name__ == "__main__":
    decorations()
    crumple()

"""Cuts the sheets in source/ (green or magenta screen, transparent or white) into game sprites.

Run:  python tools/slice_sheets.py      (needs Pillow and numpy, only to build)

Cuts the coin collectors into sprites/helpers/.  Each sheet is 4 x 4 frames, read left to right,
top to bottom.  bred_art.py also uses the cutting, baby tinting and saving here for the fish.
"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import paths  # noqa: E402

ROOT = paths.BUNDLE
MIN_BLOB = 0.02             # loose specks smaller than this share of the fish are dropped
COLS, ROWS = 4, 4
SCALE = 0.5                 # sheet pixels -> sprite pixels, for cells CELL wide
CELL = 384                  # other sheet sizes are scaled to match, so all adults are alike
COLOURS = 64                # one shared palette per fish, so colours don't flicker
# Finely shaded art: more colours, each counted once, so small dark eyes don't wash out.
DETAILED = {"ember", "emerald", "dumbo", "platinum", "alien", "sunset", "baby", "fry", "crab", "snail", "hermit", "ghostcrab"}
HELPERS = {"snail": 0.43, "hermit": 0.45, "ghostcrab": 0.45}   # coin collectors facing right: name: size
FRAME_MS = 100
STAGES = {"juvenile": 0.75, "adult": 1.0}    # cut from each fish's own sheet
BABY_SIZE = 0.66            # of the baby sheet, which makes a baby a bit over half an adult
FRY_SIZE = 0.5              # of the fry sheet: the tiny, slim hatchling
STEADY = 110               # colour changes smaller than this are sheet noise, not motion


def neighbours(mask):
    """True where any pixel within one step is True."""
    m = np.pad(mask, 1)
    return (m[:-2, 1:-1] | m[2:, 1:-1] | m[1:-1, :-2] | m[1:-1, 2:] |
            m[:-2, :-2] | m[2:, 2:] | m[:-2, 2:] | m[2:, :-2])


def key_out(cell):
    """RGB cell -> (rgb, solid mask) with the green screen and its fringe removed."""
    rgb = cell.astype(np.int16)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    solid = ~((g - np.maximum(r, b) > 70) & (g > 130))
    edge = ~solid
    for _ in range(3):                      # green spill only happens near the screen
        edge = neighbours(edge)
    spill = solid & edge & (g > np.maximum(r, b))
    warm = r > b + 40                       # green on a red edge must go red, not olive
    g[spill] = np.where(warm, r // 4, np.maximum(r, b))[spill]
    return rgb.astype(np.uint8), solid


def key_out_magenta(cell):
    """The same for a magenta screen, for art with green in it."""
    rgb = cell.astype(np.int16)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    solid = ~((np.minimum(r, b) - g > 70) & (np.minimum(r, b) > 130))
    edge = ~solid
    for _ in range(3):
        edge = neighbours(edge)
    spill = np.where(solid & edge, np.maximum(np.minimum(r, b) - g, 0), 0)
    r -= spill
    b -= spill
    return rgb.astype(np.uint8), solid


def cut_out(cell):
    """RGBA cell -> (rgb, solid mask), whatever kind of background the sheet has."""
    rgb, alpha = cell[..., :3], cell[..., 3]
    if alpha.min() < 128:                   # already transparent
        return rgb.copy(), alpha >= 128
    r, g, b = (int(v) for v in rgb[2, 2])
    if g - max(r, b) > 70:
        return key_out(rgb)
    if min(r, b) - g > 70:
        return key_out_magenta(rgb)
    # white or a painted-on checkerboard: bright greys, plus the pale rim they leave
    backdrop = (rgb.min(-1) > 205) & (rgb.max(-1) - rgb.min(-1) < 20)
    return rgb.copy(), ~neighbours(backdrop)


def drop_specks(solid):
    """Remove stray fragments that aren't attached to the fish."""
    todo = set(zip(*np.nonzero(solid)))
    total = len(todo)
    keep = np.zeros_like(solid)
    while todo:
        blob = [todo.pop()]
        for y, x in blob:                                  # grows while we walk it
            for p in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1),
                      (y - 1, x - 1), (y + 1, x + 1), (y - 1, x + 1), (y + 1, x - 1)):
                if p in todo:
                    todo.remove(p)
                    blob.append(p)
        if len(blob) >= total * MIN_BLOB:
            keep[tuple(zip(*blob))] = True
    return keep


def snout(solid):
    x = np.nonzero(solid.any(axis=0))[0][-1]
    return int(x), int(np.median(np.nonzero(solid[:, x - 3:x + 1].any(axis=1))[0]))


def align(frames):
    """Offset of every frame's head, so the body stays still and only the fins move."""
    rgb0, solid0 = frames[0]
    ax, ay = snout(solid0)
    patch = rgb0[ay - 30:ay + 31, ax - 80:ax + 1].astype(np.int32)
    anchors = []
    for rgb, solid in frames:
        sx, sy = snout(solid)
        best = None
        for dx in range(-10, 11):
            for dy in range(-10, 11):
                x, y = sx + dx, sy + dy
                got = rgb[y - 30:y + 31, x - 80:x + 1]
                if got.shape == patch.shape:
                    err = np.abs(got - patch).sum()
                    if best is None or err < best[0]:
                        best = (err, x, y)
        anchors.append(best[1:])
    return anchors


def cut(name, mirrored, factor=1.0, steady=False):
    sheet = np.array(Image.open(os.path.join(ROOT, "source", name + ".webp")).convert("RGBA"))
    ch, cw = sheet.shape[0] // ROWS, sheet.shape[1] // COLS
    frames = []
    for row in range(ROWS):
        for col in range(COLS):
            cell = sheet[row * ch:(row + 1) * ch, col * cw:(col + 1) * cw]
            rgb, solid = cut_out(cell[:, ::-1] if mirrored else cell)
            frames.append((rgb, drop_specks(solid)))

    # put every head at the same spot on a roomy canvas
    anchors = [(0, 0)] * len(frames) if steady else align(frames)   # helpers' sheets are already steady
    pad = 40
    canvas = []
    for (rgb, solid), (x, y) in zip(frames, anchors):
        big = np.zeros((ch + pad * 2, cw + pad * 2, 4), np.uint8)
        ox, oy = pad + anchors[0][0] - x, pad + anchors[0][1] - y
        big[oy:oy + ch, ox:ox + cw, :3] = rgb
        big[oy:oy + ch, ox:ox + cw, 3] = solid * 255
        canvas.append(big)

    used = np.any([f[..., 3] > 0 for f in canvas], axis=0)
    ys, xs = np.nonzero(used)
    box = (xs.min() - 4, ys.min() - 4, xs.max() + 5, ys.max() + 5)
    scale = SCALE * factor * CELL / cw
    size = (round((box[2] - box[0]) * scale), round((box[3] - box[1]) * scale))

    small = []
    for big in canvas:
        a = big[..., 3:] / 255.0
        pre = np.dstack([big[..., :3] * a, big[..., 3]]).astype(np.uint8)   # no green bleed
        s = np.array(Image.fromarray(pre, "RGBA").crop(box).resize(size, Image.BOX)).astype(float)
        solid = s[..., 3] >= 128
        rgb = np.clip(s[..., :3] * 255 / np.maximum(s[..., 3:], 1), 0, 255).astype(np.uint8)
        small.append((rgb, solid))

    # Hold a pixel's colour when the next frame only differs slightly, so scales
    # and ruffles don't sparkle. Two passes so the last frame agrees with the first.
    for i in range(1, len(small) * 2):
        (rgb, solid), (prev, was) = small[i % len(small)], small[(i - 1) % len(small)]
        same = solid & was & (np.abs(rgb.astype(int) - prev.astype(int)).sum(-1) < STEADY)
        rgb[same] = prev[same]

    every = np.concatenate([rgb[solid] for rgb, solid in small])
    colours = COLOURS
    if name in DETAILED:
        every, colours = np.unique(every, axis=0), 255
    palette = Image.fromarray(every[None]).quantize(colours, method=Image.MEDIANCUT)
    out = []
    for rgb, solid in small:
        flat = Image.fromarray(rgb).quantize(palette=palette, dither=Image.NONE).convert("RGBA")
        flat.putalpha(Image.fromarray((solid * 255).astype(np.uint8)))
        clean = np.array(flat)
        clean[~solid] = 0
        clean[(clean[..., :3] == (1, 2, 3)).all(-1) & solid, 2] = 4     # the window key colour
        out.append(Image.fromarray(clean))
    return out


def soften(img, size, radius=3):
    """The adult's colours stretched over a `size` frame and blurred, ignoring its outlines."""
    fish = img.crop(img.getbbox()).resize(size, Image.BOX)
    a = np.array(fish).astype(float)
    weight = (a[..., 3] > 128) & (a[..., :3].max(-1) > 45)
    total = np.dstack([a[..., :3] * weight[..., None], weight * 255.0]).astype(np.uint8)
    spread = np.zeros((size[1], size[0], 3))
    found = np.zeros((size[1], size[0]), bool)
    for r in (radius, radius * 3, radius * 9):           # widen until every spot has a colour
        b = np.array(Image.fromarray(total, "RGBA").filter(ImageFilter.BoxBlur(r))).astype(float)
        use = ~found & (b[..., 3] > 8)
        spread[use] = np.clip(b[..., :3][use] * 255 / b[..., 3:][use], 0, 255)
        found |= use
    return spread


def tint(fry, adult):
    """A baby frame in its adult's colours: same shape, shading, markings and eye."""
    a = np.array(fry)
    rgb, solid = a[..., :3].astype(float), a[..., 3] > 0
    ys, xs = np.nonzero(solid)
    x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    colour = np.zeros_like(rgb)
    colour[y0:y1, x0:x1] = soften(adult, (x1 - x0, y1 - y0))

    light = rgb @ (0.30, 0.59, 0.11)
    marking = rgb[..., 0] - rgb[..., 1] > 30             # the maroon rays and belly
    shade = np.clip(light / 205, 0, 1.15)[..., None]
    mixed = np.where(marking[..., None], colour * 0.8, colour * shade * 0.82 + 255 * shade * 0.18)

    eye = np.zeros_like(solid)                           # the eye sits by the snout
    eye[y0:y1, x1 - (x1 - x0) // 5:x1] = True
    keep = (light < 70) | (eye & (light > 235))          # outline, pupil and its glint
    out = np.where(keep[..., None], rgb, np.clip(mixed, 0, 255)).astype(np.uint8)
    out[(out == (1, 2, 3)).all(-1) & solid, 2] = 4       # the window key colour
    a[..., :3] = out
    a[~solid] = 0
    return Image.fromarray(a)


def squash(img, factor):
    w, h = img.size
    thin = img.resize((round(w * factor), h), Image.NEAREST)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(thin, ((w - thin.width) // 2, 0))
    return out


def sicken(img):
    a = np.array(img).astype(np.int32)
    grey = (a[..., 0] * 30 + a[..., 1] * 59 + a[..., 2] * 11) // 100
    for i, tint in enumerate((95, 105, 95)):
        a[..., i] = np.minimum((a[..., i] + grey * 2) // 3 * tint // 100, 255)
    a[a[..., 3] == 0] = 0
    return Image.fromarray(a.astype(np.uint8))


def save_stage(name, stage, swim):
    """Write one growth stage's pictures; returns its entry for meta.json."""
    folder = os.path.join(paths.art_dir(name), stage)
    os.makedirs(folder, exist_ok=True)
    sets = {"swim": swim,
            "turn": [squash(swim[0], 0.66), squash(swim[0], 0.34)],
            "sick": [sicken(swim[0]), sicken(swim[8])]}
    for anim, frames in sets.items():
        for i, img in enumerate(frames):
            assert {c for _, c in img.getchannel("A").getcolors()} <= {0, 255}
            assert all(c[:3] != (1, 2, 3) for _, c in img.getcolors(100000)), "key colour"
            box = img.getbbox()
            assert box[0] > 0 and box[1] > 0 and box[2] < img.width and box[3] < img.height, \
                (name, anim, i, "clipped")
            img.save(os.path.join(folder, f"{anim}_{i}.png"))
    x, y = snout(np.array(swim[0])[..., 3] > 0)
    return {"size": list(swim[0].size), "mouth": [x, y]}


def helpers(meta):
    """The coin collectors: sprites/helpers/<name>/swim_0..15.png, facing right."""
    for name, size in HELPERS.items():
        frames = cut(name, False, size, steady=True)
        folder = os.path.join(ROOT, "sprites", "helpers", name)
        os.makedirs(folder, exist_ok=True)
        for i, img in enumerate(frames):
            assert all(c[:3] != (1, 2, 3) for _, c in img.getcolors(100000)), "key colour"
            img.save(os.path.join(folder, f"swim_{i}.png"))
        meta[name] = {"size": list(frames[0].size)}
        print(name, frames[0].size)


def main():
    meta = {}
    helpers(meta)
    with open(os.path.join(ROOT, "sprites", "helpers", "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)


if __name__ == "__main__":
    main()

"""The flames round a fish that has a breakthrough, grown from its own outline.

They are drawn a picture at a time while the first goes of a session are on, so nothing has to wait for them.
The light and the rays behind them are ready-made (tools/aura_art.py).
"""
import base64
import io
import math
import os
import tkinter as tk

PIXEL = 3                              # how large a pixel of the flames is
FRAMES = 16                            # one for every picture of a swimming fish
LEFT, TOP, RIGHT, BOTTOM = 48, 132, 48, 30     # room for them round the fish
# for a gain of two and three times: (how hot it must be, colour, how solid) from the inside out, the light
# round it, how tall the flames are, and the colours of the sparks and the caption
LOOKS = {2: {"bands": ((.93, (255, 240, 150), 240), (.56, (255, 204, 60), 225), (.27, (255, 142, 34), 200), (.07, (232, 62, 28), 150)),
             "glow": (255, 170, 50), "tall": 20, "sparks": ("#fff4c0", "#ffd24a", "#ff9a2e", "#f2503a"), "words": "#ffc23a",
             "caption": "FIRED UP!"},
         3: {"bands": ((.93, (236, 252, 255), 240), (.56, (140, 232, 255), 230), (.27, (92, 140, 255), 205), (.07, (150, 62, 240), 160)),
             "glow": (120, 150, 255), "tall": 29, "sparks": ("#ffffff", "#9cf0ff", "#7d9bff", "#c77dff", "#ffe08a"), "words": "#9ceaff",
             "caption": "SUPER FIRED UP!"}}
SIZES = {"full": 1.0, "low": .35, "high": 1.25}        # settled, just catching, and flaring up


def moved(np, cells, up=0, side=0):
    """The same cells, shifted; what leaves the picture is gone."""
    h, w = cells.shape
    out = np.zeros_like(cells)
    out[max(0, -up):min(h, h - up), max(0, side):min(w, w + side)] = cells[max(0, up):min(h, h + up), max(0, -side):min(w, w - side)]
    return out


def flames(picture, n, look, grow=1.0, hard=False):
    """The aura for the n-th picture of the fish.  The last runs on into the first.
    hard: solid or nothing, without the light round it, for a window in the tank."""
    import numpy as np
    from PIL import Image, ImageFilter
    solid = np.pad(np.asarray(picture)[..., 3] > 127, ((TOP, BOTTOM), (LEFT, RIGHT)))
    h, w = solid.shape[0] // PIXEL, solid.shape[1] // PIXEL
    fat = solid[:h * PIXEL, :w * PIXEL].reshape(h, PIXEL, w, PIXEL).max((1, 3))

    def wider(cells):
        return cells | moved(np, cells, 1) | moved(np, cells, -1) | moved(np, cells, 0, 1) | moved(np, cells, 0, -1)

    fat = wider(fat)
    turn, x, rng = math.tau * n / FRAMES, np.arange(w), np.random.default_rng(1)
    waves = [(rng.uniform(.25, 1.1), rng.integers(1, 4) * rng.choice((-1, 1)), rng.uniform(0, math.tau)) for _ in range(5)]
    tongues = sum(np.sin(x * wide + turn * pace + start) for wide, pace, start in waves) / 3.2
    most = max(3, int(look["tall"] * grow))
    tall = most * (.42 + .58 * np.clip(.5 + tongues, 0, 1.15))
    heat, around = fat.astype(float), fat
    for ring, warm in ((1, .66), (2, .42), (3, .18)):            # it hugs the fish all round
        around = wider(around)
        lick = .16 * np.sin(np.add.outer(np.arange(h) * .9, x * .6) + turn * 2 * (-1) ** ring)
        heat = np.maximum(heat, around * (warm + lick * (warm > .2)))
    for up in range(1, most + 6):                                # and licks upward, thinner as it goes
        sway = round(math.sin(up * .33 - turn * 2) * up * .13)
        heat = np.maximum(heat, moved(np, fat * np.clip(1 - up / np.maximum(tall, 1), 0, 1), up, sway) * 1.02)
    cells = np.zeros((h, w, 4), np.uint8)
    for hot, colour, alpha in reversed(look["bands"]):
        cells[heat > hot] = (*colour, 255 if hard else alpha)
    size = w * PIXEL, h * PIXEL
    if hard:
        return Image.fromarray(cells, "RGBA").resize(size, Image.NEAREST)
    soft = Image.fromarray((heat > .07).astype(np.uint8) * 107).resize(size, Image.NEAREST).filter(ImageFilter.BoxBlur(11)).filter(ImageFilter.BoxBlur(8))
    out = Image.new("RGBA", size, (*look["glow"], 0))
    out.putalpha(soft)
    out.alpha_composite(Image.fromarray(cells, "RGBA").resize(size, Image.NEAREST))
    return out


def lit(picture, look):
    """The fish itself in that light, with a hot edge."""
    import numpy as np
    from PIL import Image
    a = np.asarray(picture).astype(float)
    solid = a[..., 3] > 127
    inner = solid & moved(np, solid, 2) & moved(np, solid, -2) & moved(np, solid, 0, 2) & moved(np, solid, 0, -2)
    colour, edge = np.array(look["bands"][1][1]), solid & ~inner
    a[..., :3] += (colour - a[..., :3]) * .07
    a[edge, :3] = a[edge, :3] * .35 + colour * .65
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def white(picture):
    """Only its shape: what you see for a moment as the flames catch."""
    from PIL import Image
    out = Image.new("RGBA", picture.size, (255, 255, 255, 0))
    out.putalpha(picture.getchannel("A"))
    return out


class Aura:
    """The pictures for one fish, by name and number."""

    def __init__(self, master, folder, boost, size=None, hard=False):
        """size: of the pictures it goes round, if they are not as large as in the folder."""
        from PIL import Image
        import numpy                                  # noqa: F401  (without it there are no flames: say so now)
        self.master, self.look, self.made = master, LOOKS[boost], {}
        self.fish, self.grow, self.hard = [], 1.0, hard
        for n in range(FRAMES):
            with Image.open(os.path.join(folder, f"swim_{n}.png")) as f:
                fish = f.convert("RGBA")
            if size and size != fish.size:
                self.grow = max(.55, size[1] / fish.height)         # lower flames round a smaller fish
                fish = fish.resize(size, Image.NEAREST)
            self.fish.append(fish)
        self.todo = [("flash", 0)] + [(kind, n) for kind in ("low", "high", "full", "lit") for n in range(FRAMES)]

    def step(self):
        """Draw one more.  False when all are there."""
        if not self.todo:
            return False
        kind, n = self.todo.pop(0)
        fish = self.fish[n]
        out = white(fish) if kind == "flash" else lit(fish, self.look) if kind == "lit" else flames(fish, n, self.look, SIZES[kind] * self.grow, self.hard)
        data = io.BytesIO()
        out.save(data, "PNG", compress_level=1)
        self.made[kind, n] = tk.PhotoImage(master=self.master, data=base64.b64encode(data.getvalue()))
        return True

    def left(self, kind, n):
        """The same for a fish that swims to the left."""
        if ("left", kind, n) not in self.made:
            right = self.get(kind, n)
            image = tk.PhotoImage(master=self.master, width=right.width(), height=right.height())
            self.master.tk.call(image, "copy", right, "-subsample", -1, 1)
            self.made["left", kind, n] = image
        return self.made["left", kind, n]

    def get(self, kind, n):
        while (kind, n) not in self.made:             # a slow computer, or you skipped ahead: this one first
            self.todo.remove((kind, n))
            self.todo.insert(0, (kind, n))
            self.step()
        return self.made[kind, n]

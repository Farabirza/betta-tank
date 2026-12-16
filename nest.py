"""A bubble nest: one small window at the top of the screen, holding the game's bubble pictures."""
import random
import tkinter as tk

from sprite import KEY

ROWS = (12, 9, 6, 3)                       # bubbles per row, from the surface down
FULL = sum(ROWS)
STEP = 9                                   # pixels between bubbles
WIDTH, HEIGHT = ROWS[0] * STEP + 16, len(ROWS) * 6 + 14


def spots():
    """Where each bubble goes: row by row, middle first, a little uneven."""
    out = []
    for row, count in enumerate(ROWS):
        xs = [WIDTH / 2 + (i - (count - 1) / 2) * STEP for i in range(count)]
        out += [(x + random.uniform(-1.5, 1.5), 8 + row * 6 + random.uniform(-1.5, 1.5))
                for x in sorted(xs, key=lambda x: abs(x - WIDTH / 2))]
    return out


class Nest:
    def __init__(self, root, owner, x, top, pictures, on_click):
        self.owner, self.x, self.pictures = owner, x, pictures
        self.spots, self.count = spots(), 0
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", KEY)
        self.win.geometry("%dx%d+%d+%d" % (WIDTH, HEIGHT, int(x - WIDTH / 2), top))
        self.canvas = tk.Canvas(self.win, width=WIDTH, height=HEIGHT, bg=KEY, highlightthickness=0,
                                bd=0, cursor="hand2")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", lambda e: on_click())

    @property
    def full(self):
        return self.count >= FULL

    def add(self):
        if not self.full:
            picture = random.choice(self.pictures[:2])        # small and medium
            self.canvas.create_image(*self.spots[self.count], image=picture)
            self.count += 1

    def destroy(self):
        self.win.destroy()

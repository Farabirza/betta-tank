"""The window with a letter out of a bottle: a sheet of parchment that unrolls, and its ink appears.
What it says and what it pays is up to letters.py; what was attached is yours before this opens."""
import os
import time
import tkinter as tk

import game as g
import letters
import mytank
import paths
from sprite import KEY

FOLDER = os.path.join(paths.BUNDLE, "sprites", "letters")
ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")
WIDE, HIGH = 440, 610
LEFT, TOP, ROOM = 54, 62, 332            # the calm part of the paper
END = 548
CRUMPLE, CRUMPLES, FALL, LIE = .65, 14, 2600, .55      # how long the paper takes to crumple, in how many pictures; how fast the ball falls; its rest
UNROLL, WRITE = .55, .5                  # seconds: the sheet opens, then each part of the text comes up
PAPER, INK, RED = "#efe3c6", "#4a2c1e", "#9c2f24"
TITLE, TEXT, SMALL = ("Segoe Print", -21, "bold"), ("Segoe Print", -17), ("Segoe Print", -14)
FRAME_MS = 30


def between(a, b, share):
    """A colour from a to b."""
    share = min(max(share, 0.0), 1.0)
    return "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - share) + int(b[i:i + 2], 16) * share):02x}" for i in (1, 3, 5))


class Letter:
    def __init__(self, app, key, gift=None):
        """gift: what was attached just now (Game.open_bottle), or None when you read it again."""
        self.app, self.key, self.gift, self.one = app, key, gift, letters.every()[key]
        self.side, self.words, self.said, self.holes = "text", [], None, []
        self.win = mytank.box(app, self.one["title"])
        self.win.overrideredirect(True)
        self.win.configure(bg=KEY)
        self.win.attributes("-transparentcolor", KEY)
        self.canvas = tk.Canvas(self.win, width=WIDE, height=HIGH, bg=KEY, highlightthickness=0, bd=0)
        self.canvas.pack()
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.held, self.moved, self.begun = None, False, time.perf_counter()
        self.cover, self.awake, self.folding = [], True, None
        self.write()
        self.cover = [self.canvas.create_rectangle(0, 0, 0, 0, fill=c, outline="") for c in (KEY, "#c9b489", "#f3e8cc", "#a88f62")]
        self.unroll()
        mytank.centre(app, self.win)
        app.sfx("page")
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def close(self):
        """Crumple it up and drop it: the ball falls to the floor of the tank.  (What it said stays in your Collection.)"""
        if self.folding is None:
            self.app.sfx("page")
            self.canvas.delete("all")
            self.canvas.config(cursor="")
            self.canvas.unbind("<ButtonPress-1>")
            self.canvas.unbind("<B1-Motion>")
            self.words, self.cover = [], []
            self.folding = time.perf_counter()
            self.paper = self.canvas.create_image(0, 0, image=self.app.picture(FOLDER, "sheet.png"), anchor="nw")
            self.at, self.speed, self.landed = [self.win.winfo_x(), self.win.winfo_y()], -420.0, None
            self.last, self.shown = self.folding, -1
            if not self.awake:
                self.awake = True
                self.crumple()

    def crumple(self):
        now = time.perf_counter()
        dt, self.last = min(.1, now - self.last), now
        n = int((now - self.folding) / CRUMPLE * CRUMPLES)
        if n < CRUMPLES - 1:
            if n != self.shown:
                self.shown = n
                self.canvas.itemconfigure(self.paper, image=self.app.picture(FOLDER, f"crumple_{n}.png"))
        elif self.shown != CRUMPLES - 1:
            self.shown = CRUMPLES - 1
            ball = self.app.picture(FOLDER, f"crumple_{self.shown}.png")
            self.half = ball.height() // 2
            self.canvas.itemconfigure(self.paper, image=ball, anchor="center")
            self.canvas.coords(self.paper, WIDE / 2, HIGH / 2)
        elif self.landed is None:
            self.speed += FALL * dt
            self.at[1] += self.speed * dt
            floor = self.app.bottom - HIGH / 2 - self.half
            if self.at[1] >= floor:
                self.at[1] = floor
                self.speed *= -.32                       # it bounces a little
                if self.speed > -90:
                    self.landed = now
                    x = self.at[0] + WIDE / 2
                    self.app.bubbles.puff(lambda: (x, self.app.bottom - 40), 3, gap=2, limit=14)
            self.win.geometry("+%d+%d" % tuple(self.at))
        elif now - self.landed > LIE:
            self.win.destroy()
            return
        self.win.after(FRAME_MS, self.tick)

    # ------------------------------------------------------------ the paper itself
    def press(self, event):
        self.held, self.moved = (event.x_root - self.win.winfo_x(), event.y_root - self.win.winfo_y()), False
        self.start = event.x_root, event.y_root

    def drag(self, event):
        self.moved = self.moved or abs(event.x_root - self.start[0]) + abs(event.y_root - self.start[1]) > 6
        if self.held and self.moved:
            self.win.geometry("+%d+%d" % (event.x_root - self.held[0], event.y_root - self.held[1]))

    def tick(self):
        if not self.alive():
            return
        if self.folding is not None:
            self.crumple()
            return
        now = time.perf_counter() - self.begun
        self.unroll(now)
        for item, start, colour in self.words[:]:
            share = (now - start) / WRITE
            if share >= 0:
                self.canvas.itemconfigure(item, fill=between(PAPER, colour, share))
            if share >= 1:
                self.words.remove((item, start, colour))
        self.awake = bool(self.words or self.cover)
        if self.awake:
            self.win.after(FRAME_MS, self.tick)

    def wake(self):
        """There is new ink to bring up."""
        if not self.awake:
            self.awake = True
            self.win.after(FRAME_MS, self.tick)

    def unroll(self, now=0.0):
        """What is still rolled up: nothing below the roll shows."""
        if not self.cover:
            return
        share = min(1.0, now / UNROLL)
        y = 40 + (HIGH - 40) * (1 - (1 - share) ** 2.4)
        if share >= 1:
            for item in self.cover:
                self.canvas.delete(item)
            self.cover = []
            return
        for item, (a, b, inset) in zip(self.cover, ((0, 700, 0), (-13, 13, 2), (-9, -2, 2), (7, 13, 2))):
            self.canvas.coords(item, inset, y + a, WIDE - inset, y + b)
            self.canvas.tag_raise(item)

    # ------------------------------------------------------------ what is on it
    def put(self, y, text, font=TEXT, colour=INK, after=0.0, anchor="nw", x=LEFT, tag="ink"):
        """Write here; the ink comes up `after` seconds from now.  Returns where it ends."""
        justify = {"n": "center", "ne": "right"}.get(anchor, "left")
        item = self.canvas.create_text(x, y, text=text, font=font, fill=PAPER, width=ROOM, anchor=anchor, justify=justify, tags=tag)
        self.words.append((item, time.perf_counter() - self.begun + after, colour))
        return self.canvas.bbox(item)[3]

    def link(self, y, text, command, x=WIDE / 2, anchor="n", after=.6):
        """Words to click, with a line under them that goes red."""
        tag = f"link{len(self.canvas.find_all())}"
        end = self.put(y, text, ("Segoe Print", -15, "bold"), RED, after, anchor, x, ("ink", tag))
        x0, _, x1, _ = self.canvas.bbox(tag)
        line = self.canvas.create_line(x0, end - 3, x1, end - 3, fill="#c9b48c", tags=("ink", tag))
        self.canvas.tag_bind(tag, "<Enter>", lambda e: (self.canvas.itemconfigure(line, fill=RED), self.canvas.config(cursor="hand2")))
        self.canvas.tag_bind(tag, "<Leave>", lambda e: (self.canvas.itemconfigure(line, fill="#c9b48c"), self.canvas.config(cursor="")))
        self.canvas.tag_bind(tag, "<ButtonRelease-1>", lambda e: command())
        return end

    def image(self, folder, name, x, y, anchor="n"):
        picture = self.app.picture(folder, name + ".png")
        self.canvas.create_image(x, y, image=picture, anchor=anchor, tags="ink")
        return y + picture.height()

    def write(self):
        """The side with the writing."""
        one, c, first = self.one, self.canvas, .35 if self.side == "text" and not self.said else 0.0
        c.delete("all")
        c.config(cursor="")
        self.words, self.cover, self.side = [], [], "text"
        c.create_image(0, 0, image=self.app.picture(FOLDER, "sheet.png"), anchor="nw", tags="ink")
        y = self.put(TOP, one["title"], TITLE, after=first) + 6
        if one.get("drawing"):
            y = self.image(FOLDER, one["drawing"], WIDE / 2, y) + 8
        y = self.put(y, one["text"], after=first + .2)
        if one["sign"]:
            y = self.put(y + 2, "- " + one["sign"], SMALL, after=first + .5, anchor="ne", x=LEFT + ROOM)
        if one["kind"] == "riddle":
            y = self.ask(y + 10)
        elif one["kind"] == "map":
            self.link(y + 14, "Turn it over", self.turn)
        self.attachment()
        self.link(END - 24, "Crumple it up", self.close, LEFT + ROOM, "ne")
        self.wake()

    def attachment(self):
        """Tied to the bottom of the sheet: what came with it."""
        gift, y = self.gift, END - 22
        if not gift:
            return
        if gift["coins"]:
            self.canvas.create_image(LEFT + 14, y, image=self.app.picture(ITEMS, "coin_gold_0.png"), tags="ink")
            words = f"{gift['coins']} coins attached"
        else:
            food = gift["food"]
            name = (g.TREATS.get(food) or g.SNACKS[food])[0].lower()
            self.canvas.create_image(LEFT + 14, y, image=self.app.picture(ITEMS, food + ".png"), tags="ink")
            words = f"{gift['pieces']} x {name} attached" if gift["pieces"] > 1 else f"{name} attached"
        self.put(y, words, SMALL, after=.7, anchor="w", x=LEFT + 34)

    # ------------------------------------------------------------ a riddle
    def ask(self, y):
        one = self.one
        if self.said:
            return self.put(y, self.said, colour=RED, anchor="n", x=WIDE / 2)
        if not letters.tries(self.app.game, self.key):
            return self.put(y, one["told"], SMALL, anchor="n", x=WIDE / 2)
        for n, option in enumerate(one["options"]):
            y = self.link(y, option, lambda n=n: self.answer(n), after=.8 + .1 * n) + 3
        return y

    def answer(self, n):
        came = letters.answer(self.app.game, self.key, n)
        if not came:
            return
        self.told(came, f"Right! {self.one['told']}\n+{came[1]} coins", f"Not this time.\n{self.one['told']}")
        self.write()

    def told(self, came, good, bad):
        self.said = good if came[0] == "right" else bad
        self.app.persist()
        self.app.chime("treasure") if came[0] == "right" else self.app.sfx("switch")

    # ------------------------------------------------------------ a map
    def turn(self):
        self.app.sfx("page")
        self.side = "map"
        self.chart()

    def chart(self):
        c, left = self.canvas, letters.tries(self.app.game, self.key)
        c.delete("all")
        self.words, self.cover = [], []
        c.create_image(0, 0, image=self.app.picture(FOLDER, "map.png"), anchor="nw", tags="map")
        for x, y, found in self.holes:
            self.hole(x, y, found)
        if left:
            c.config(cursor="target")
            c.tag_bind("map", "<ButtonRelease-1>", self.dig)
            line = (self.said + " " if self.said else "") + f"Click where you want to dig: {left} {'try' if left == 1 else 'tries'} left."
        else:
            c.config(cursor="")
            line = self.said or "You have dug here already."
        self.banner(line)
        c.create_rectangle(WIDE / 2 - 62, END + 10, WIDE / 2 + 62, END + 40, fill="#f7eed6", outline="#a88f62")
        self.link(END + 9, "Turn it back", self.back, after=0)
        self.wake()

    def banner(self, line):
        """A strip of paper across the top, so the words can be read over the drawing."""
        item = self.canvas.create_text(WIDE / 2, 34, text=line, font=("Segoe Print", -14, "bold"), fill=RED, width=ROOM + 20, anchor="n", justify="center")
        x0, y0, x1, y1 = self.canvas.bbox(item)
        self.canvas.create_rectangle(x0 - 12, y0 - 2, x1 + 12, y1 + 3, fill="#f7eed6", outline="#a88f62")
        self.canvas.tag_raise(item)

    def hole(self, x, y, found):
        if found:
            chest = self.app.picture(ITEMS, "chest_open.png")
            self.canvas.create_image(x, y, image=chest)
            return
        self.canvas.create_oval(x - 13, y - 7, x + 13, y + 7, fill="#6b4a30", outline="#3e2718", width=2)
        self.canvas.create_oval(x - 8, y - 4, x + 8, y + 4, fill="#3e2718", outline="")

    def dig(self, event):
        if self.side != "map" or self.moved:          # you moved the sheet
            return
        came = letters.dig(self.app.game, self.key, event.x / WIDE, event.y / HIGH)
        if not came:
            return
        self.holes.append((event.x, event.y, came[0] == "right"))
        self.told(came, f"{self.one['told']}  +{came[1]} coins", "Only sand." if came[0] == "again" else "Only sand. The map crumbles in your hands.")
        self.chart()

    def back(self):
        self.app.sfx("page")
        self.side, self.said = "text", self.said if self.one["kind"] == "riddle" else None
        self.write()

"""The little windows you watch a match and a training session in.

Both only show what the rules (contest.py) have already settled, so skipping or closing loses nothing.
A Stage keeps a clock, a backdrop, sparks and a shaking camera; a Duel and a Workout say where everything
is at a given time.  Things on the canvas are made once and then moved, which is what keeps it smooth.
"""
import math
import os
import random
import time
import tkinter as tk
from tkinter import font as tkfont

import aura
import contest
import game as g
import genes
import mytank
import paths
from fish import load_frames
from pages import clear, ordinal
from theme import BAD, GOOD, LOW, BG, CREAM, EDGE, GOLD, TEAL, button

WIDTH, HEIGHT = 640, 360
EDGE_ROOM = 12                 # how much larger than the window a backdrop is, each side
FRAME_MS = 25
SPEED = 1.0                    # the tests run it faster
MOST_SPARKS = 90
LINGER = 9                     # seconds it goes on moving after the result
MEDALS = {"gold": "#f2c14e", "silver": "#c4c8d4", "bronze": "#cd8b55"}
ARENA = os.path.join(paths.BUNDLE, "sprites", "arena")
ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")
CHARGE = .42                   # seconds a fish powers up before a breakthrough: as long as in its sound
CONFETTI = ("#f2c14e", "#ff7a6a", "#6fd3ff", "#8fe388", "#d79bff", "#ffffff")


# ------------------------------------------------------------ easing: 0 to 1 in, 0 to 1 out
def clip(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def ease_out(t):
    return 1 - (1 - clip(t)) ** 3


def ease_in(t):
    return clip(t) ** 3


def smooth(t):
    t = clip(t)
    return t * t * (3 - 2 * t)


def spring(t):
    """Past the mark and back: for things that pop in."""
    t = clip(t) - 1
    return 1 + 2.7 * t ** 3 + 1.7 * t ** 2


class Stage:
    """A window with a clock.  Subclasses set `end` and draw(dt), and say outcome()."""

    SIZE = WIDTH, HEIGHT

    def __init__(self, app, title, scene):
        self.app, self.done, self.stopped = app, False, False
        self.win = mytank.box(app, title)
        self.win.configure(bg=BG)
        self.canvas = tk.Canvas(self.win, width=self.SIZE[0], height=self.SIZE[1], bg="#1c4a72", highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        self.row = tk.Frame(self.win, bg=BG)
        self.row.pack(pady=(0, 8))
        button(self.row, "Skip", self.skip, gold=False).pack()
        self.t, self.end, self.last = 0.0, 1.0, time.perf_counter()
        self.items, self.pictures, self.sparks, self.spare = {}, {}, [], []
        self.jolt, self.shake = 0.0, (0, 0)
        self.hold, self.clock = 0.0, 0.0         # time stands still as a blow lands; the camera's clock never does
        self.fonts, self.burst, self.awarded = {}, None, None
        self.backdrop = app.picture(ARENA, scene + ".png")
        self.win.protocol("WM_DELETE_WINDOW", self.close)        # closed early: still say how it went
        self.win.bind("<Escape>", lambda e: self.close())

    def open(self):
        """Called at the end of a subclass's __init__."""
        self.draw(0.0)
        mytank.centre(self.app, self.win)
        self.last = time.perf_counter()
        self.win.after(FRAME_MS, self.tick)

    def alive(self):
        return bool(self.win.winfo_exists())

    # ------------------------------------------------------------ the clock
    def tick(self):
        if not self.alive():
            return
        now = time.perf_counter()
        # by the clock, so a slow computer drops pictures and not speed; a hiccup is not jumped over
        dt, self.last = min(now - self.last, 0.1) * SPEED, now
        if not self.app.hidden:
            self.step(dt)
        if self.t < self.end + LINGER:
            spent = (time.perf_counter() - now) * 1000
            self.win.after(max(2, round(FRAME_MS - spent)), self.tick)

    def step(self, dt):
        held = min(self.hold, dt)
        self.hold -= held
        self.clock += dt
        self.t += dt - held
        self.draw(dt)
        self.move_sparks(dt)
        if self.t >= self.end and not self.done:
            self.finish()

    def skip(self):
        if not self.done:
            self.t = self.end
            self.quiet = True
            self.draw(0.0)
            self.quiet = False
            self.finish()

    quiet = False                  # skipping: no sounds or sparks for all that is jumped over

    def close(self):
        unseen = not self.done
        self.done = True
        self.win.destroy()
        if unseen:
            self.app.say(self.outcome()[0], 6)

    # ------------------------------------------------------------ things on the canvas
    def put(self, key, x, y, image):
        """A picture, by its top left corner."""
        item = self.items.get(key)
        x, y = round(x), round(y)
        if item is None:
            self.items[key] = item = self.canvas.create_image(x, y, image=image, anchor="nw")
        else:
            self.canvas.coords(item, x, y)
            if self.pictures.get(key) is not image:
                self.canvas.itemconfigure(item, image=image, state="normal")
        self.pictures[key] = image
        return item

    def hide(self, *keys):
        for key in keys:
            if self.pictures.pop(key, None) is not None:
                self.canvas.itemconfigure(self.items[key], state="hidden")

    def shape(self, key, kind, *coords, **look):
        """A rectangle, line, oval or arc: made once, then moved."""
        item = self.items.get(key)
        if item is None:
            self.items[key] = item = getattr(self.canvas, "create_" + kind)(*coords, **look)
        else:
            self.canvas.coords(item, *coords)
            if look:
                self.canvas.itemconfigure(item, **look)
        return item

    def words(self, key, x, y, text, size=16, fill=CREAM, anchor="center"):
        """Text with a dark edge, so it reads on any backdrop."""
        size = max(1, round(size))
        if size not in self.fonts:
            self.fonts[size] = tkfont.Font(self.win, family="Segoe UI", size=-size, weight="bold")
        for part, dx, dy, colour in (("edge", 2, 2, "#140c22"), ("", 0, 0, fill)):
            self.shape((key, part), "text", x + dx, y + dy, text=text, font=self.fonts[size], fill=colour, anchor=anchor)

    def lift(self, *keys):
        for key in keys:
            for k in (key, (key, "edge"), (key, "")):
                if k in self.items:
                    self.canvas.tag_raise(self.items[k])

    # ------------------------------------------------------------ scenery, camera and sparks
    def scenery(self, dt):
        self.jolt = max(0.0, self.jolt - dt * 26)
        size = min(self.jolt, EDGE_ROOM - 1)
        self.shake = size * math.sin(self.clock * 83), size * math.cos(self.clock * 71) * .8
        self.put("backdrop", self.shake[0] - EDGE_ROOM, self.shake[1] - EDGE_ROOM, self.backdrop)
        for n in range(9):                       # bubbles, always on their way up
            rise = (self.t * (.10 + n % 4 * .025) + n * .37) % 1
            x = (n * 83 + 31) % WIDTH + 7 * math.sin(self.t * 2 + n)
            y, r = HEIGHT - 40 - rise * (HEIGHT - 20), 2 + n % 3
            self.shape(("bubble", n), "oval", x - r, y - r, x + r, y + r, outline="#d6f2ff")

    def spray(self, x, y, count, colours, speed=170, life=.6, fall=160, aim=None, wide=math.pi, size=5):
        """Sparks from a point, all round or towards `aim` (radians)."""
        if self.quiet:
            return
        for _ in range(min(count, MOST_SPARKS - len(self.sparks))):
            angle = random.uniform(0, math.tau) if aim is None else aim + random.uniform(-wide, wide) / 2
            go = speed * random.uniform(.35, 1)
            item = self.spare.pop() if self.spare else self.canvas.create_rectangle(0, 0, 0, 0, outline="")
            self.canvas.itemconfigure(item, fill=random.choice(colours), state="normal")
            self.canvas.tag_raise(item)
            self.sparks.append([item, x, y, go * math.cos(angle), go * math.sin(angle), 0.0,
                                life * random.uniform(.6, 1.2), fall, size * random.uniform(.6, 1.2)])

    def move_sparks(self, dt):
        slow = .12 ** dt                         # water is thick
        still = []
        for s in self.sparks:
            s[5] += dt
            if s[5] >= s[6]:
                self.canvas.itemconfigure(s[0], state="hidden")
                self.spare.append(s[0])
                continue
            s[3], s[4] = s[3] * slow, s[4] * slow + s[7] * dt
            s[1], s[2] = s[1] + s[3] * dt, s[2] + s[4] * dt
            r = max(1, s[8] * (1 - s[5] / s[6]))
            self.canvas.coords(s[0], s[1] - r / 2, s[2] - r / 2, s[1] + r / 2, s[2] + r / 2)
            still.append(s)
        self.sparks = still

    def draw_burst(self):
        if self.burst:
            kind, since, x, y = self.burst
            blow = type(kind) is int             # a blow of this size, else a treat for the eyes
            count = 8 if blow else 15 if kind == "gourmet" else 20
            frame = 1 + int((self.t - since) * 22) if blow else int((self.t - since) * 26)
            if frame < count:
                image = self.app.picture(ARENA, f"hit_{kind}_{frame}.png") if blow else self.app.picture(ITEMS, f"bite_{kind}_{frame}.png")
                self.put("burst", x - image.width() / 2 + self.shake[0], y - image.height() / 2, image)
                self.lift("burst")
                return
            self.burst = None
        self.hide("burst")

    def rain(self, dt):
        """Confetti for a winner."""
        if random.random() < dt * 34:
            self.spray(random.uniform(0, WIDTH), -6, 1, CONFETTI, speed=50, life=3.2, fall=150, size=8)

    def award(self, kind, level, place, y):
        """What it won drops in: the cup itself for the winner, a medal for 2nd and 3rd."""
        if self.awarded is None:
            self.awarded = self.t
        image = self.app.picture(ARENA, f"{kind if place == 1 else 'medal'}_{level}.png")
        self.put("award", 76 - image.width() / 2, y - 90 * (1 - spring((self.t - self.awarded) / .5)), image)
        self.lift("award")

    def sound(self, name):
        if not self.quiet:
            self.app.play(ARENA, name)

    # ------------------------------------------------------------ an aura
    since, lit_up, aura, look, boost = None, False, None, None, 1       # since: when it began to power up, by self.clock
    under = ("bubble", 8)          # the lights go in front of this, behind everything else
    signs = ()                     # and these in front of the sparks

    def expect(self, folder, boost, size=None):
        """An aura will come over a fish with these pictures: begin to draw the flames."""
        self.boost, self.look = boost, aura.LOOKS[boost]
        try:
            self.aura = aura.Aura(self.win, folder, boost, size)
        except (ImportError, OSError):           # no Pillow: it glows, but without flames
            self.aura = None

    def ignite(self):
        """Time stands still while it powers up.  (Skipped ahead: it is alight already.)"""
        self.since = self.clock - (9 if self.quiet else 0)
        if not self.quiet:
            self.hold = CHARGE + .2
            self.sound(f"charge_{self.boost}")

    def quench(self):
        """It is over: the fish as it always was."""
        for key in ("dim", "rays", "halo", "aura"):
            self.hide(key)
        self.words("shout", -900, 0, "", 14)

    def arrange(self, behind, key):
        """Once: the lights just in front of the backdrop.  The flames always right behind the fish."""
        for new in behind:
            if (new, "placed") not in self.items:
                self.items[new, "placed"] = self.items[new]
                self.canvas.tag_raise(self.items[new], self.items[self.under])
                for lower in behind[:behind.index(new)]:
                    self.canvas.tag_lower(self.items[lower], self.items[new])
        if "aura" in self.items:
            self.canvas.tag_lower(self.items["aura"], self.items[key])

    def powered(self, key, x, y, image, n, way=1, dark=3):
        """The fish is in flames.  It is there already, under this key, with its upper left corner here, in its n-th picture."""
        age, look, wide = self.clock - self.since, self.look, image.width()
        cx, cy, n = x + wide / 2, y + image.height() / 2, int(n) % aura.FRAMES
        alight, beat = age - CHARGE, int(self.clock * 12)
        self.put("dim", 0, 0, self.app.picture(ARENA, f"aura_dim_{1 if self.t > self.end else min(dark, int(age / .3 * 4)) if alight < 1.2 else max(1, dark)}.png"))
        behind = ["dim"]
        if alight > 0:
            self.put("rays", cx - 280, cy - 280, self.app.picture(ARENA, f"aura_rays_{self.boost}_{beat % 6}.png"))
            self.put("halo", cx - 160, cy - 165, self.app.picture(ARENA, f"aura_halo_{self.boost}_{beat % 4}.png"))
            behind += ["rays", "halo"]
        if self.aura and age > .12:
            kind, get = "low" if alight < .05 else "high" if alight < .53 else "full", self.aura.get if way > 0 else self.aura.left
            flames = get(kind, n)
            self.put("aura", x - aura.LEFT if way > 0 else x + wide + aura.LEFT - flames.width(), y - aura.TOP, flames)
            flash = -.06 < alight < .02
            self.put(key, x, y, get("flash", 0) if flash else get("lit", n))
            if flash:
                self.hide((key, "flare"))
        self.arrange(behind, key)
        self.power_up(age, cx, cy)
        self.lift("burst")
        for s in self.sparks:
            self.canvas.tag_raise(s[0])
        self.lift(*self.signs)
        if alight > 0 and not self.lit_up:
            self.lit_up = True
            self.jolt = 11
            self.spray(cx, cy, 34, look["sparks"], 460, .8, size=9)
        if alight > 0:                               # embers
            for _ in range(self.boost - 1):
                if random.random() < .8:
                    self.spray(cx + random.uniform(-.55, .55) * wide, cy + random.uniform(-20, 34), 1, look["sparks"], 50, .85,
                               fall=-300, size=8)

    def cry(self, y=104):
        """In the middle of a contest: says what has just happened, for a moment."""
        since = self.clock - self.since - CHARGE
        if 0 < since < 1.3:
            self.words("shout", WIDTH / 2, y, self.look["caption"], 14 + 24 * spring(since / .3), self.look["words"])
            self.lift("shout")
        else:
            self.words("shout", -900, 0, "", 14)

    def power_up(self, age, cx, cy):
        """Sparks are drawn in, then rings go out; and small lightning round it for a triple."""
        look, away = self.look, (-9, -9, -8, -8)
        for k in range(18):
            q = (age / .4 + k * .055) % 1
            far, a = 30 + 170 * (1 - q) ** 1.4, k * 2.399
            x, y = cx + far * math.cos(a), cy + far * .7 * math.sin(a)
            self.shape(("drawn", k), "rectangle", *((x - 3, y - 3, x + 3, y + 3) if age < CHARGE - .04 else away), fill=look["sparks"][k % 3], outline="")
        for k, colour in enumerate(("#ffffff", *look["sparks"][1:3])):
            q = (age - CHARGE - .07 * k) / .5
            r = 20 + 330 * ease_out(q)
            self.shape(("shock", k), "oval", *((cx - r, cy - r * .72, cx + r, cy + r * .72) if 0 < q < 1 else away), outline=colour,
                       width=max(1, 11 * (1 - clip(q))))
        beat = int(self.clock * 13)
        for k in range(3 if self.boost == 3 else 0):
            points = away
            if age > CHARGE + .08 and (beat + k * 3) % 5 < 2:
                rng = random.Random(beat * 7 + k)
                a, points = rng.uniform(0, math.tau), []
                x, y = cx + 75 * math.cos(a), cy + 42 * math.sin(a)
                for _ in range(5):
                    points += [x, y]
                    x, y = x + math.cos(a) * 13 + rng.uniform(-12, 12), y + math.sin(a) * 13 + rng.uniform(-12, 12)
            self.shape(("bolt", k), "line", *points, fill="#ffffff" if k else "#ffe98a", width=3)
        self.lift(*((name, k) for name, count in (("drawn", 18), ("shock", 3), ("bolt", 3)) for k in range(count)))

    # ------------------------------------------------------------ fish
    def load(self, pet, stage="adult", size=1.0, ahead=False):
        """Its pictures; the plain fish of its type while its own colours are painted."""
        app = self.app
        art = app.art_for(pet)
        meta = app.meta[art][stage]
        frames, _, mouth = load_frames(app.root, os.path.join(paths.art_dir(art), stage), meta["mouth"], size,
                                       meta.get("flare"), ahead)
        return frames, mouth

    def folder(self, pet):
        """Where load() finds an adult's pictures."""
        return os.path.join(paths.art_dir(self.app.art_for(pet)), "adult")

    def fish(self, key, art, mouth_x, mouth_y, way, frame, anim="swim", flare=False):
        """Draw a fish with its mouth at this point."""
        frames, mouth = art
        image = frames[anim][way][int(frame) % len(frames[anim][way])]
        x = mouth_x - (mouth[0] if way > 0 else image.width() - mouth[0]) + self.shake[0]
        y = mouth_y - mouth[1] + self.shake[1]
        self.put(key, x, y, image)
        if flare and "flare" in frames:
            head, fx, fy = frames["flare"][way]
            new = (key, "flare") not in self.items
            item = self.put((key, "flare"), x + fx, y + fy, head)
            if new:
                self.canvas.tag_raise(item, self.items[key])
        else:
            self.hide((key, "flare"))
        return x, y, image


class Duel(Stage):
    """Two bettas facing off, blow by blow, until one has lost its nerve."""
    INTRO, LAST, LEAVE = 2.7, 1.9, 2.0           # seconds: the entrance, the deciding blow, the loser leaving
    HIT = .52                                    # how far into an exchange the blow lands
    LINE = 196                                   # the height they face each other at

    def __init__(self, app, result):
        level = result["level"]
        super().__init__(app, f"{contest.LEVELS[level][0]} {result['round'].lower()}", f"level_{level}")
        self.result, self.steps = result, result["steps"]
        self.who = [result["me"], result["them"]]
        self.art = [self.load(g.Pet(genes.type_of(w["genes"]), w["name"], genome=w["genes"])) for w in self.who]
        self.times, at = [], self.INTRO          # (when it starts, how long it takes): quicker as nerves fray
        for n, step in enumerate(self.steps):
            long = self.LAST if n == len(self.steps) - 1 else max(.66, 1.02 - .05 * n)
            self.times.append((at, long))
            at += long
        self.over, self.end = at, at + self.LEAVE
        self.landed, self.shown = 0, [float(contest.NERVE)] * 2      # blows shown, and the bars' slow part
        self.frames, self.pops, self.told = [0.0, 5.0], [], set()
        self.cheer, self.ahead = 0.0, None
        self.fans = [app.picture(ARENA, f"fan_{n}.png") for n in range(8)]
        self.fire = result.get("aura")           # {"boost", "at": the exchange it catches fire at}
        if self.fire:
            self.expect(self.folder(g.Pet(genes.type_of(self.who[0]["genes"]), "", genome=self.who[0]["genes"])), self.fire["boost"])
        self.open()

    # ------------------------------------------------------------ where everyone is
    def nerve(self):
        return self.steps[self.landed - 1][:2] if self.landed else (contest.NERVE, contest.NERVE)

    def place(self, side):
        """(x, y, way, how fast it beats its fins, flaring) of one fish's mouth right now."""
        t, way = self.t, 1 if side == 0 else -1
        middle = WIDTH / 2 + 10 * math.sin(t * .9)
        gap = 34 + 9 * math.sin(t * 2.3)
        x, y = middle - way * gap, self.LINE + way * 9 * math.sin(t * 2.7) + 4 * math.sin(t * 5 + side)
        if t < self.INTRO:                       # in from the side, and up to each other
            return x - way * 400 * (1 - ease_out(t / 1.5)), y, way, 20 if t < 1.1 else 9, t > 1.5
        if t >= self.over:
            return self.after(side, x, y, way)
        n = next(i for i in reversed(range(len(self.times))) if t >= self.times[i][0])
        begin, long = self.times[n]
        p, hitter = (t - begin) / long, self.steps[n][2]
        final = n == len(self.steps) - 1
        style = "arc" if final else ("dash", "clash", "arc", "dash", "feint")[(n * 3 + self.steps[n][0]) % 5]
        back, reach = (64, 1.0) if final else (38, 1.0)
        beat, flare = 11, True
        if side == hitter or style == "clash":
            if p < .34:                          # draws back...
                x -= way * back * ease_out(p / .34)
                if style == "feint" and .12 < p < .22:
                    x += way * 26 * math.sin(math.pi * (p - .12) / .10)
                beat = 7
            elif p < self.HIT:                   # ...and lunges
                q = (p - .34) / (self.HIT - .34)
                x += way * (-back + (back + gap * (reach if side == hitter else .5)) * ease_in(q))
                y -= (58 if final else 34) * math.sin(math.pi * q) if style == "arc" else 0
                beat = 30
            else:
                q = (p - self.HIT) / (1 - self.HIT)
                x += way * gap * (1 - smooth(q * 1.5)) * (reach if side == hitter else .5)
        if side != hitter:
            if p >= self.HIT:                    # knocked back, then it gathers itself
                q = (p - self.HIT) / (1 - self.HIT)
                far = 118 if final else 40 + 2.4 * self.damage(n)
                if final:
                    x -= way * far * ease_out(q * 1.4)
                else:
                    x -= way * far * ease_out(q / .3) * (1 - smooth((q - .3) / .7))
                x -= way * 8 * (1 - smooth(q * 3))
                y += 10 * math.sin(math.pi * clip(q)) * (1 if n % 2 else -1)
                beat, flare = 24, q > .55 and not final
            elif p > .3:                         # sees it coming
                x -= way * 8 * smooth((p - .3) / .2)
        if self.nerve()[side] <= 25:             # nearly beaten: it trembles
            x += 1.6 * math.sin(t * 55)
        return x, y, way, beat, flare

    def after(self, side, x, y, way):
        q = (self.t - self.over)
        if self.nerve()[side] <= 0:              # turns round and flees
            begin = x - way * 118
            if q < .3:
                return begin, y, way, 10, False
            frames, mouth = self.art[side]       # the same place, but its mouth is at the other end now
            across = 2 * mouth[0] - frames["swim"][1][0].width()
            return begin - way * (across + 700 * (q - .3) ** 1.8), y + 14 * math.sin((q - .3) * 6), -way, 30, False
        dance = smooth(q / .9)
        x = x + (WIDTH / 2 + way * 70 - x) * dance
        return x, y - 16 * dance * abs(math.sin(q * 3.2)), way, 14, True

    def damage(self, n):
        before = self.steps[n - 1][:2] if n else (contest.NERVE, contest.NERVE)
        loser = 1 - self.steps[n][2]
        return before[loser] - self.steps[n][loser]

    # ------------------------------------------------------------ what happens
    def once(self, name):
        """True the first time only."""
        if name in self.told:
            return False
        self.told.add(name)
        return True

    def impact(self, n):
        hitter, final = self.steps[n][2], n == len(self.steps) - 1
        harm = self.damage(n)
        big = final or harm >= 19 or (self.since is not None and hitter == 0)
        x, y = WIDTH / 2, self.LINE
        self.landed, self.cheer = n + 1, 1.0
        if self.quiet:
            return
        self.jolt = 11 if final else 8 if big else 5
        self.hold = .13 if final else .08 if big else .05
        self.burst = (2 if final else 1 if big else 0, self.t, x, y)
        way = 1 if hitter == 0 else -1
        aim = 0 if way > 0 else math.pi
        self.spray(x, y, 40 if final else 22 if big else 12, ("#ffffff", "#ffe08a", "#ffb04a"), 420 if final else 300, .55,
                   aim=aim, wide=2.0)
        if not final:                            # the last one is called out instead
            self.pops.append([self.t, x + way * 86, y - 62, f"-{harm}",
                              34 if big else 25, "#ffd257" if big else CREAM])
        self.sound("last_hit" if final else "big_hit" if big else "hit")

    def draw(self, dt):
        t = self.t
        while self.landed < len(self.steps) and t >= self.times[self.landed][0] + self.times[self.landed][1] * self.HIT:
            self.impact(self.landed)
        self.scenery(dt)
        if self.fire and self.since is None:
            if t >= self.times[self.fire["at"]][0]:
                self.pops.clear()
                self.ignite()
            elif self.aura:
                self.aura.step()                 # its flames, one picture at a time
        self.speed_lines()
        self.cheer = max(0.0, self.cheer - dt * 1.3)
        for side in (0, 1):
            x, y, way, beat, flare = self.place(side)
            if not self.hold:
                self.frames[side] += dt * beat
            turn = int((t - self.over - .2) / .05) if t >= self.over and self.nerve()[side] <= 0 else -1
            if 0 <= turn < 4:
                spot = self.fish(side, self.art[side], x, y, way, (0, 1, 1, 0)[turn], "turn")
            else:
                spot = self.fish(side, self.art[side], x, y, way, self.frames[side], flare=flare)
            if side == 0:
                mine = spot
        self.bring_forward()
        self.draw_burst()
        self.crowd(t)
        self.plates(dt)
        if self.since is not None:
            if self.nerve()[0] > 0:
                self.powered(0, *mine, self.frames[0], dark=2)
                self.cry(76)
            else:
                self.quench()
        self.captions()
        if self.done and self.result["won"]:
            self.rain(dt)
        if self.done and self.result["done"] and self.result["place"]:
            self.award("cup", self.result["level"], self.result["place"], 76)

    def bring_forward(self):
        """Whoever strikes next is in front."""
        n = max([0] + [i for i, (at, _) in enumerate(self.times) if self.t >= at])
        front = self.steps[n][2]
        if front != self.ahead:
            self.ahead = front
            top = max((k for k in (1 - front, (1 - front, "flare")) if k in self.items), key=lambda k: k != 1 - front)
            for key in ((front, "flare"), front):
                if key in self.items:
                    self.canvas.tag_raise(self.items[key], self.items[top])

    def speed_lines(self):
        """All eyes on the middle as the deciding blow is drawn back and struck."""
        begin, long = self.times[-1]
        p = (self.t - begin) / long
        pull = smooth(p / .25) * (1 - smooth((p - .6) / .2)) if 0 < p < .8 else 0
        for n in range(26):
            angle = n * math.tau / 26 + .09 * math.sin(n * 5 + int(self.t * 14) * 2.1)
            near, far = 420 - pull * (190 + 45 * math.sin(n * 3.7)), 430
            c, s = math.cos(angle), math.sin(angle)
            x, y = WIDTH / 2, self.LINE
            self.shape(("rush", n), "line", x + near * c, y + near * s * .8, x + far * c, y + far * s * .8,
                       fill="#fff4d6", width=1 + n % 4 if pull else 0, state="normal" if pull else "hidden")

    def crowd(self, t):
        """The front row jumps when a blow lands, and does not stop at the end."""
        wild = 1.0 if t >= self.over else self.cheer
        for n in range(11):
            hop = abs(math.sin(t * (5 + n % 3) + n * 1.7)) * (3 + 17 * wild)
            self.put(("fan", n), n * 62 - 20 + self.shake[0] * .4, HEIGHT - 34 - hop + 6 * (n % 2), self.fans[n * 5 % 8])

    def plates(self, dt):
        """Names and nerve: a white part shows what the last blow took."""
        nerve, drop = self.nerve(), 64 * (1 - ease_out((self.t - .5) / .7))
        for side, who in enumerate(self.who):
            left, way = (16, 1) if side == 0 else (WIDTH - 256, -1)
            x0, x1, y = left, left + 240, 34 - drop
            self.shown[side] = max(nerve[side], self.shown[side] - dt * max(18, (self.shown[side] - nerve[side]) * 2.6))
            now, slow = nerve[side] / contest.NERVE, self.shown[side] / contest.NERVE
            self.shape(("plate", side), "rectangle", x0 - 6, y - 32, x1 + 6, y + 20, fill="#17122a", outline="#4a3c66", width=2)
            self.shape(("groove", side), "rectangle", x0, y, x1, y + 13, fill=EDGE, outline="")
            for part, share, colour in (("slow", slow, "#fff4d6"),
                                        ("now", now, GOOD if now > .5 else LOW if now > .25 else
                                         "#ff8a7a" if math.sin(self.t * 14) > .3 else BAD)):
                a, b = (x1 - 240 * share, x1) if side == 0 else (x0, x0 + 240 * share)
                self.shape((part, side), "rectangle", a, y, b, y + 13, fill=colour, outline="")
            self.words(("name", side), x0 if side == 0 else x1, y - 15, who["name"], 17, CREAM, "w" if side == 0 else "e")
        self.words("round", WIDTH / 2, 26 - drop, ("RIVAL!" if self.result["said"] else "VS") if self.t < self.INTRO else self.result["round"], 17 if
                   self.t < self.INTRO else 13, GOLD)

    def speech(self, n):
        """What a rival has to say, before and after."""
        if self.result["said"]:
            self.shape("bubble", "rectangle", 90, 284, WIDTH - 90, 316, fill="#fff8e6", outline="#2a1a36", width=2)
            self.shape("line", "text", WIDTH / 2, 300, text=f"{self.who[1]['name']}: \u201c{self.result['said'][n]}\u201d",
                       font=("Segoe UI", 11, "bold"), fill="#2a1a36")
            self.lift("bubble", "line")

    def captions(self):
        t, text = self.t, ""
        if .5 < t < self.INTRO and self.once("greeting"):
            self.speech(0)
        elif t >= self.INTRO and self.once("quiet") and "bubble" in self.items:
            self.shape("bubble", "rectangle", -9, -9, -9, -9)
            self.shape("line", "text", -900, 0)
        if not self.quiet and t > 1.15 and self.once("start"):
            self.sound("start")
        if not self.quiet and t > 1.9 and self.once("flare"):
            self.jolt = 7
            for side in (0, 1):
                self.spray(WIDTH / 2 + (side * 2 - 1) * 60, self.LINE, 14, ("#ffb04a", "#ff7a6a", "#fff4d6"), 260, .6,
                           aim=0 if side else math.pi, wide=2.6)
        if 1.1 < t < 1.9:
            text, begin = "Ready...", 1.1
        elif 1.9 <= t < self.INTRO + .15:
            text, begin = "FLARE!", 1.9
        elif self.landed == len(self.steps) and t < self.over + .5:
            text, begin = "NERVE BROKEN!", self.times[-1][0] + self.times[-1][1] * self.HIT + .25
        if text and t >= begin:
            self.words("caption", WIDTH / 2, 118, text, 14 + 26 * spring((t - begin) / .28), GOLD if text != "Ready..." else CREAM)
            self.lift("caption")
        elif not self.done:
            self.words("caption", -900, 0, "", 14)
        for n in range(4):                       # what the last few blows took, floating up
            pop = self.pops[-1 - n] if n < len(self.pops) else None
            age = self.t - pop[0] if pop else 9
            if age < .9:
                _, x, y, what, size, colour = pop
                self.words(("pop", n), x, y - 34 * ease_out(age / .9), what, size * spring(age / .2) if age < .75 else size * (1 - (age - .75) / .2),
                           colour)
                self.lift(("pop", n))
            else:
                self.words(("pop", n), -900, 0, "", 14)

    # ------------------------------------------------------------ the end of it
    def outcome(self):
        """(how it went, the colour to say it in)"""
        result, place = self.result, self.result["place"]
        winner = self.who[0 if result["won"] else 1]["name"]
        if not result["done"]:
            return f"{winner} wins!", CREAM
        if not place:
            return f"{winner} wins. No trophy this time.", CREAM
        medal = contest.PLACES[place]
        return f"{ordinal(place)} place!  +{result['prize']} coins", MEDALS[medal]

    def finish(self):
        self.done = True
        self.shown = [float(v) for v in self.nerve()]
        self.plates(0)
        text, colour = self.outcome()
        self.shape("ribbon", "rectangle", 0, 92, WIDTH, 144, fill="#17122a", outline="")
        self.words("caption", WIDTH / 2, 118, text, 28, colour)
        self.lift("ribbon", "caption")
        self.speech(1)
        if self.result["won"]:
            self.sound("win")
            self.spray(WIDTH / 2, 118, 40, CONFETTI, 380, 1.3, size=8)
        clear(self.row)
        if not self.result["done"]:
            button(self.row, "Next match", self.next).pack(side="left", padx=4)
        button(self.row, "Close", self.win.destroy, gold=self.result["done"]).pack(side="left", padx=4)

    def next(self):
        self.win.destroy()
        self.app.play_match()


class Workout(Stage):
    """One training session: three goes at an exercise of its own for each stat, and what came of it."""
    ENTER, GO, GOES, LEAVE = .9, 1.25, 3, 1.5
    signs = ("plate", "groove", "full", "had", "task", "points", "ribbon", "caption")
    TASKS = {"strength": "Ramming the bag", "agility": "Through the hoops",
             "toughness": "Holding against the current", "focus": "Eyes on the pearl"}

    def __init__(self, app, pet, session):
        self.stat = session["stat"]
        super().__init__(app, f"{pet.name} trains {self.stat}", "gym")
        self.pet, self.session = pet, session
        self.name = pet.name
        self.art = self.load(pet, pet.stage)
        self.over = self.ENTER + self.GO * self.GOES
        self.end = self.over + self.LEAVE
        self.frame, self.hits, self.swing, self.hoops = 0.0, 0, (0.0, -9.0), {}
        self.bar = float(session["before"])
        if session["boost"] > 1:
            self.expect(os.path.join(paths.art_dir(app.art_for(pet)), pet.stage), session["boost"])
        self.open()

    def go(self):
        """(which go it is on, how far into it): the last one is where it goes wrong."""
        n = int((self.t - self.ENTER) / self.GO)
        return n, (self.t - self.ENTER) / self.GO - n

    def goes_wrong(self, n):
        return self.session["failed"] and n == self.GOES - 1

    def beat(self, n):
        """The moment that counts in each go."""
        wrong = self.goes_wrong(n)
        self.hits = n + 1
        if self.quiet:
            return
        x, y = {"strength": (438, 205), "agility": (330, self.HEIGHTS[n]), "toughness": (330, 200), "focus": (470, 205)}[self.stat]
        if self.stat == "strength":
            self.swing = (18 if wrong else 46, self.t)
        self.jolt = 6 if self.stat == "strength" and not wrong else 2.5
        if self.session["boost"] > 1 and n == self.GOES - 1:
            self.jolt, self.hold = 11, .13
            self.burst = ("royal" if self.session["boost"] == 3 else "gourmet", self.t, x, y)
            self.sound("last_hit")
            self.spray(x, y, 40, self.look["sparks"], 420, .8, size=8)
        elif wrong:
            self.sound("slump")
            self.spray(x - 40, y, 8, ("#9fb4c8", "#d6e4ee"), 120, .7)
        else:
            if self.stat == "strength":
                self.burst = (0, self.t, x, y)
            self.sound("hit" if self.stat == "strength" else f"coin_{n}")
            self.spray(x, y, 16, ("#ffffff", "#ffe08a", "#8ff0dc"), 260, .6)

    def sound(self, name):
        if name.startswith("coin_"):
            if not self.quiet:
                self.app.play(ITEMS, "snd_" + name)
        else:
            super().sound(name)

    def draw(self, dt):
        t = self.t
        while self.hits < self.GOES and t >= self.ENTER + self.GO * (self.hits + .55):
            self.beat(self.hits)
        self.scenery(dt)
        n, p = self.go()
        x, y, anim, beat, flare = getattr(self, self.stat)(n, p)
        failed = self.session["failed"]
        if t < self.ENTER:
            x -= 420 * (1 - ease_out(t / self.ENTER))
            beat = 18
        slump = self.ENTER + self.GO * (self.GOES - .45)
        if failed and t > slump:                 # worn out: it sinks to the floor
            anim, beat, flare = "sick" if self.session["unwell"] else "swim", 2, False
            y += (292 - y) * smooth((t - slump) / 1.3)
            x += 5 * math.sin((t - slump) * 5) * (1 - smooth((t - slump) / 1.3))
        elif t >= self.over:                     # pleased with itself
            y -= 20 * abs(math.sin((t - self.over) * 4.4))
            beat, flare = 16, True
        self.frame += dt * beat
        fired = self.session["boost"] > 1 and t >= self.ENTER + self.GO * (self.GOES - 1)
        if fired:
            if self.since is None:
                self.ignite()
            self.shout()
            self.frame += dt * 14
        elif self.aura:
            self.aura.step()                     # its flames, one picture at a time
        left, top, image = self.fish("fish", self.art, x, y, 1, self.frame, anim, flare or fired)
        self.front()
        if fired:
            self.powered("fish", left, top, image, self.frame)
        self.draw_burst()
        if self.session["unwell"] and t > slump + .5:
            for k in range(3):                   # seeing stars
                a = t * 4 + k * math.tau / 3
                self.words(("dizzy", k), x - 28 + 34 * math.cos(a), y - 48 + 9 * math.sin(a), "\u2605", 16, "#ffe08a")
        self.gauge(dt)
        if self.done and not failed:
            self.rain(dt * .5)

    # ------------------------------------------------------------ a breakthrough
    def arrange(self, behind, key):
        """What it works with stays in the light, and what tells you something in front of everything."""
        self.lift(*behind, *(("hoop", k) for k in range(self.GOES)), "pearl", *(("ring", k) for k in range(3)),
                  "aura", key, (key, "flare"), *(("rim", k) for k in range(self.GOES)))

    def shout(self):
        since = self.clock - self.since - CHARGE
        if self.t < self.over and since > 0:
            size = 14 + (24 if self.session["boost"] == 3 else 26) * spring(since / .3)
            self.words("caption", WIDTH / 2, 104, self.look["caption"], size, self.look["words"])
        elif not self.done:
            self.words("caption", -900, 0, "", 14)

    # ------------------------------------------------------------ the exercises: where its mouth is
    def strength(self, n, p):
        lean, since = self.swing
        age = self.t - since
        self.sway = lean * math.exp(-age * 2.2) * math.cos(age * 7 - .5) if age < 4 else 0.0
        look = 0 if age > 2.4 or lean < 30 else (3 if self.hits == self.GOES else 1) if age < .2 else 2 if self.sway > 9 else 0
        self.shape("chain", "line", 474 + self.shake[0], 0, 474 + self.shake[0], 90, fill="#4a4452", width=4)
        self.put("bag", 474 - 37 + self.sway * (.1 if look else .35) + self.shake[0], 86 + self.shake[1], self.app.picture(ARENA, f"bag_{look}.png"))
        x, y = 372, 206 + 5 * math.sin(self.t * 3)
        if 0 <= n < self.GOES:
            if p < .4:
                x -= 96 * ease_out(p / .4)
            elif p < .55:
                x += -96 + 168 * ease_in((p - .4) / .15)
            else:
                x += 72 * (1 - smooth((p - .55) / .4))
        return x, y, "swim", 26 if .4 < p < .6 else 10, True

    HEIGHTS = (150, 236, 176)

    def agility(self, n, p):
        x, y = 330, 196
        heights = [196, *self.HEIGHTS, 196]
        for k in range(self.GOES):               # the hoops come to it, and it threads them
            at = self.ENTER + self.GO * (k + .55)
            hx, hy = x - 24 + (at - self.t) * 300, self.HEIGHTS[k]
            if self.goes_wrong(k):
                hy += 58
            half = self.app.picture(ARENA, "hoop_back.png")
            self.hoops[k] = hx, hy - half.height() / 2
            self.put(("hoop", k), hx - half.width(), hy - half.height() / 2, half)
        q = clip((self.t - self.ENTER) / self.GO)
        go = min(self.GOES + 1, max(0.0, (self.t - self.ENTER) / self.GO + .45))
        k = int(go)
        y = heights[k] + (heights[min(k + 1, len(heights) - 1)] - heights[k]) * smooth(go - k)
        return x, y + 3 * math.sin(self.t * 6) * q, "swim", 20, False

    def toughness(self, n, p):
        push = math.sin(math.pi * clip(p)) if 0 <= n < self.GOES else 0
        self.put("boulder", 500 + self.shake[0], 226 + self.shake[1], self.app.picture(ARENA, "boulder.png"))
        for k in range(16):                      # the current, stronger in every go
            speed = 420 + 60 * (k % 5) + 220 * clip(n / 3)
            sx = WIDTH + 120 - (self.t * speed + k * 97) % (WIDTH + 260)
            sy, long = 92 + k * 13, 26 + 90 * push
            self.shape(("stream", k), "line", sx, sy, sx + long, sy, fill="#d9f6ff" if k % 3 else "#8fd8ee", width=2 + k % 2)
        x = 396 - 78 * push * (.7 + .2 * n) + (2.4 * push * math.sin(self.t * 60))
        if self.goes_wrong(n) and p > .55 or self.session["failed"] and n >= self.GOES:
            x -= 150 * smooth((self.t - self.ENTER - self.GO * (self.GOES - .45)) / 1.2)
        return x, 200 + 3 * math.sin(self.t * 4), "swim", 12 + 18 * push, push > .35

    def focus(self, n, p):
        pearl = self.app.picture(ARENA, "pearl.png")
        self.put("pearl", 478 - 66 + self.shake[0], 202 - 87 + self.shake[1], pearl)
        for k in range(3):                       # rings close in on the pearl as it concentrates
            q = (p * 1.8 - k * .22) if 0 <= n < self.GOES else -1
            r = 110 * (1 - ease_out(q)) + 22 if 0 <= q < 1 else 0
            wrong = self.goes_wrong(n) and p > .4
            self.shape(("ring", k), "oval", 478 - r, 202 - r, 478 + r, 202 + r, width=3 if r else 0,
                       outline="#d8504a" if wrong else ("#fff4d6", "#8ff0dc", "#ffe08a")[k])
        x = 372 + 6 * math.sin(self.t * 1.3)
        if self.goes_wrong(n) and p > .3:        # something else catches its eye
            x -= 50 * smooth((p - .3) / .5)
        elif self.session["failed"] and n >= self.GOES:
            x -= 50
        return x, 204 + 3 * math.sin(self.t * 1.7), "swim", 4, False

    def front(self):
        """The near half of each hoop goes over the fish, so it is really inside."""
        if self.stat == "agility":
            for k in range(self.GOES):
                self.put(("rim", k), *self.hoops[k], self.app.picture(ARENA, "hoop_front.png"))

    def gauge(self, dt):
        """The stat, filling a little with each go it gets right."""
        s = self.session
        done = min(self.hits, self.GOES)         # a breakthrough comes all in the last go
        goal = s["gain"] if done == self.GOES else s["gain"] / s["boost"] * done / self.GOES
        self.bar += (s["before"] + goal - self.bar) * (1 - .02 ** dt)
        x, y, wide = 170, 40, 300
        self.shape("plate", "rectangle", x - 14, 8, x + wide + 14, 62, fill="#17122a", outline="#4a3c66", width=2)
        self.shape("groove", "rectangle", x, y, x + wide, y + 12, fill=EDGE, outline="")
        self.shape("full", "rectangle", x, y, x + wide * self.bar / self.pet.caps[self.stat], y + 12, fill=GOLD, outline="")
        self.shape("had", "rectangle", x, y, x + wide * s["before"] / self.pet.caps[self.stat], y + 12, fill=TEAL, outline="")
        self.words("task", x, 23, self.TASKS[self.stat], 15, CREAM, "w")
        self.words("points", x + wide, 23, f"{self.stat.title()} {round(self.bar)}", 15, GOLD, "e")

    # ------------------------------------------------------------ the end of it
    def outcome(self):
        s = self.session
        if s["unwell"]:
            return f"{self.name} overdid it and is unwell. It needs fish care.", "#ff9a8a"
        if s["failed"]:
            return f"{self.name} wasn't up to it today. Nothing learned.", CREAM
        if s["boost"] > 1:
            return f"Breakthrough! {self.stat.title()} +{s['gain']}!", "#ffb04a"
        return f"{self.stat.title()} +{s['gain']}!", GOLD

    def finish(self):
        self.done = True
        self.bar = float(self.session["before"] + self.session["gain"])
        self.gauge(0)
        text, colour = self.outcome()
        self.shape("ribbon", "rectangle", 0, 84, WIDTH, 128, fill="#17122a", outline="")
        self.words("caption", WIDTH / 2, 106, text, 18 if self.session["failed"] else 30, colour)
        self.lift("ribbon", "caption")
        if not self.session["failed"]:
            self.sound("win" if self.session["boost"] > 1 else "gain")
            self.spray(WIDTH / 2, 106, 30, CONFETTI, 300, 1.0, size=7)
        clear(self.row)
        if self.session["unwell"]:
            button(self.row, "Fish care", self.care).pack(side="left", padx=4)
        else:
            why = contest.why_not_train(self.app.game, self.pet, time.time())
            price = contest.train_price(self.app.game, self.pet, self.stat)
            can = not why and self.pet.stats[self.stat] < self.pet.caps[self.stat] and self.app.game.coins >= price
            button(self.row, f"Again ({price} coins)", self.again, can).pack(side="left", padx=4)
        button(self.row, "Close", self.win.destroy, gold=False).pack(side="left", padx=4)

    def again(self):
        self.win.destroy()
        self.app.train(self.pet, self.stat)

    def care(self):
        self.win.destroy()
        self.app.show_game_menu("care")

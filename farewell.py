"""Two quiet windows: a fish goes back to nature, and your aquarium reaches a new rank.

Nothing is settled when a farewell opens.  You read what it was like together, and it is only when you open the bag
that the fish leaves (legacy.py); close the window before that and it stays."""
import math

import legacy
from pages import clear, plural
from stage import ARENA, CONFETTI, HEIGHT, ITEMS, WIDTH, Stage, clip, ease_out, smooth, spring
from theme import CREAM, GOLD, button

OUT, TURNS, GOES, GONE = .7, 3.0, 6.4, 9.6      # it swims out, looks back, turns to go, and has disappeared
SURFACE = 157                                  # where the water begins
INK, PAPER = "#3a2a22", "#fbf1d8"


def both(names):
    return " and ".join(names)


class Farewell(Stage):
    def __init__(self, app, pets):
        self.pets, self.names = pets, both([p.name for p in pets])
        super().__init__(app, f"Goodbye, {self.names}", "farewell")
        self.bag = [app.picture(ARENA, f"bag_{n}.png") for n in ("shut", "open")]
        self.rice = app.picture(ARENA, "rice.png")
        self.arts = [self.load(p, size=.75 if len(pets) == 1 else .5) for p in pets]
        self.opened, self.told, self.result = False, set(), None
        self.gift = sum(legacy.gift(app.game, p) for p in pets)
        self.end = GONE + .5
        self.story = self.tell()
        clear(self.row)
        self.go = button(self.row, "Open the bag", self.release)
        self.go.pack(side="left", padx=4)
        button(self.row, "Not yet", self.close, gold=False).pack(side="left", padx=4)
        self.open()

    def tell(self):
        """What it was like together: [(name, lines)], from before it goes."""
        game, out = self.app.game, []
        for pet in self.pets:
            children, firsts = len(legacy.children(game, pet.id)), game.first_places(pet)
            lines = [plural(pet.days, "day") + " together, " + plural(pet.earned, "coin") + " found"]
            lines.append(f"{plural(firsts, 'first place')}: a champion!" if firsts else f"best at {legacy.best(pet.stats)}")
            lines.append(f"{children} {'child' if children == 1 else 'children'} in the family" if children
                         else f"{pet.nature}, and one of a kind")
            out.append((f"{pet.name} {pet.sign}", lines, pet.hearts))
        return out

    # ------------------------------------------------------------ the clock
    def step(self, dt):
        """Time waits for you to open the bag."""
        if self.opened:
            super().step(dt)
        else:
            self.clock += dt
            self.draw(dt)


    def release(self):
        """The point of no return."""
        if self.opened:
            return
        self.result = self.app.farewell(self.pets)
        if not self.result:                       # it fell ill, or got an egg to guard, while you were reading
            self.win.destroy()
            return
        self.opened = True
        clear(self.row)
        button(self.row, "Skip", self.skip, gold=False).pack()
        self.app.play(ITEMS, "snd_farewell")
        for n in range(len(self.story)):
            self.drop(("name", n), *((("heart", n), k) for k in range(5)), *((("line", n), k) for k in range(3)))
        self.drop("ask")
        for key in ("paper", "shade", "pin"):
            self.canvas.itemconfigure(self.items[key], state="hidden")

    def drop(self, *keys):
        """Take these words off."""
        for key in keys:
            for part in ("edge", ""):
                if (key, part) in self.items:
                    self.canvas.itemconfigure(self.items[key, part], state="hidden")

    def skip(self):
        if self.opened:
            super().skip()

    def close(self):
        if self.opened:
            super().close()
        else:
            self.done = True
            self.win.destroy()

    # ------------------------------------------------------------ what you see
    def scenery(self, dt):
        self.put("backdrop", -12, -12, self.backdrop)
        for n in range(4):                       # light on the water
            x = (n * 171 + 60 + 9 * math.sin(self.clock * .7 + n)) % WIDTH
            wide = 22 + 9 * math.sin(self.clock * 1.3 + n * 2)
            self.shape(("glint", n), "line", x - wide, SURFACE - 8 - n % 3 * 7, x + wide, SURFACE - 8 - n % 3 * 7, fill="#ffe9b8", width=2)
        for n in range(5):
            rise = (self.clock * (.07 + n % 3 * .02) + n * .37) % 1
            x, y, r = (n * 131 + 45) % WIDTH + 5 * math.sin(self.clock * 2 + n), HEIGHT - 45 - rise * (HEIGHT - 55 - SURFACE), 1 + n % 3
            self.shape(("bubble", n), "oval", x - r, y - r, x + r, y + r, outline="#cfeee6")

    def once(self, name):
        if name in self.told or self.quiet:
            return False
        self.told.add(name)
        return True

    def path(self, n):
        """(x, y of its middle, which way, how fast it beats its fins) of the n-th fish."""
        c, t = self.clock, self.t - n * .45
        dx, dy = (0, 0) if len(self.pets) == 1 else ((24, -20), (-24, 26))[n]
        inside = 168 + dx + 9 * math.sin(c * .9 + n * 2), 252 + dy + 4 * math.sin(c * 1.7 + n)
        if not self.opened:
            return *inside, 1 if math.cos(c * .9 + n * 2) > 0 else -1, 9
        look = 352 - n * 40 + dx * .4, 236 + dy * 1.5 + 4 * math.sin(c * 2 + n)
        if t < OUT:
            return *inside, 1, 12
        if t < GOES:
            p = smooth((t - OUT) / (TURNS - OUT))
            back = TURNS < t < GOES - .5
            return inside[0] + (look[0] - inside[0]) * p, inside[1] + (look[1] - inside[1]) * p, -1 if back else 1, 8 if back else 18
        p = clip((t - GOES) / (GONE - GOES))
        return look[0] + (WIDTH + 130 - look[0]) * p ** 1.4, look[1] - 14 * math.sin(p * math.pi), 1, 20

    def draw(self, dt):
        self.scenery(dt)
        for n, art in enumerate(self.arts):
            x, y, way, beat = self.path(n)
            mouth, image = art[1], art[0]["swim"][1][0]
            gone = self.opened and self.t >= GONE
            if gone:
                self.hide(("fish", n), (("fish", n), "flare"))
                continue
            self.fish(("fish", n), art, x + way * (mouth[0] - image.width() / 2), y + mouth[1] - image.height() / 2, way,
                      self.clock * beat + n * 5)
            if self.opened and TURNS + .3 < self.t - n * .45 < GOES - .5 and self.once(("love", n)):
                self.since_love = self.t
        lying = self.opened and self.t > .35
        bob = 3 * math.sin(self.clock * 1.4)
        if lying:
            self.hide("shut")
            away = smooth((self.t - GOES) / 2) * 420         # it drifts off
            self.put("open", 18 - away, 158 + bob, self.bag[1])
            if self.once("splash"):
                self.spray(300, 235, 16, ("#d6f2ff", "#ffffff"), 150, .9, fall=-120)
        else:
            self.put("shut", 68, 58 + bob, self.bag[0])
        self.put("rice", 398, HEIGHT - 246, self.rice)
        self.hearts_up()
        if self.opened:
            self.captions()
        else:
            self.card()

    def card(self):
        """The page of its life, beside the bag."""
        x, y, w = 318, 26, 300
        h = 72 + 100 * len(self.story)
        self.shape("shade", "rectangle", x + 5, y + 6, x + w + 5, y + h + 6, fill="#6b3d33", outline="")
        self.shape("paper", "rectangle", x, y, x + w, y + h, fill=PAPER, outline="#b98d5c", width=2)
        self.shape("pin", "rectangle", x + w / 2 - 34, y - 9, x + w / 2 + 34, y + 9, fill="#e8b7a0", outline="")
        for key in ("shade", "paper", "pin"):
            self.canvas.tag_raise(self.items[key])
        for n, (name, lines, hearts) in enumerate(self.story):
            top = y + 34 + n * 100
            self.words(("name", n), x + 18, top, name, 22, INK, "w")
            for k in range(5):                    # gold ones first, then red, then empty
                self.words((("heart", n), k), x + w - 88 + 15 * k, top, "\u2665" if k < hearts else "\u2661", 16,
                           "#e39a12" if k < hearts - 5 else "#d3322d", "w")
            for k, line in enumerate(lines):
                self.words((("line", n), k), x + 18, top + 27 + k * 20, line, 14, "#6b5548", "w")
        self.words("ask", x + 18, y + h - 32, f"A farewell gift: {self.gift} coins", 15, "#8a5f0c", "w")
        for key in list(self.items):
            if isinstance(key, tuple) and key[1] in ("edge", "") and not isinstance(key[0], str):
                self.canvas.tag_raise(self.items[key])
        self.lift("ask")
        for key, item in self.items.items():      # dark on paper needs no dark edge
            if isinstance(key, tuple) and key[1] == "edge":
                self.canvas.itemconfigure(item, state="hidden")

    since_love = None

    def hearts_up(self):
        if self.since_love is None:
            return
        age = self.t - self.since_love
        for n in range(5):
            part = clip((age - n * .35) / 1.5)
            key = ("love", n)
            if 0 < part < 1 and self.t < GOES + .6:
                self.words(key, 318 + 16 * math.sin(n * 2.1 + part * 5) + n * 7 - 14, 196 - 62 * part, "\u2665", 11 + 9 * math.sin(part * math.pi), "#ff6b62")
                self.show(key)
                self.lift(key)
            else:
                self.drop(key)

    def show(self, *keys):
        for key in keys:
            for part in ("edge", ""):
                self.canvas.itemconfigure(self.items[key, part], state="normal")

    def captions(self):
        t, two = self.t, len(self.pets) > 1
        text = "" if self.done else (f"{self.names} {'look' if two else 'looks'} around..." if .9 < t < TURNS else
                                     "One last look at you." if TURNS + .3 < t < GOES - .3 else
                                     f"Goodbye, {self.names}!" if GOES + .3 < t < GONE else "")
        if text:
            self.words("caption", WIDTH / 2, 40, text, 24, CREAM)
            self.lift("caption")
        elif ("caption", "") in self.items and not self.done:
            self.words("caption", WIDTH / 2, 40, "", 24, CREAM)

    # ------------------------------------------------------------ the end of it
    def outcome(self):
        return f"{self.names} {'are' if len(self.pets) > 1 else 'is'} back in nature. +{self.result['gift']} coins", GOLD

    def finish(self):
        self.done = True
        self.words("caption", WIDTH / 2, 40, f"Goodbye, {self.names}!", 28, CREAM)
        champions = [r["name"] for r in self.result["who"] if r["hall"]]
        stars = sum(1 + r["hall"] for r in self.result["who"])
        lines = [f"A farewell gift of {self.result['gift']} coins", plural(stars, "star") + " for your aquarium"]
        if champions:
            lines.append(f"{both(champions)} {'join' if len(champions) > 1 else 'joins'} the Hall of Fame")
        if self.result["newcomer"]:
            lines.append(f"{self.result['newcomer'].name} is waiting for you at home")
        if legacy.reached(self.app.game) > self.app.game.rank:
            lines.append("Enough for a new rank! See Quests")
        self.photo()
        self.shape("board", "rectangle", 286, 88, 616, 98 + 30 * len(lines), fill="#3d2530", outline="#b98d5c", width=2)
        self.canvas.tag_raise(self.items["board"])
        for n, line in enumerate(lines):
            self.words(("end", n), 304, 108 + n * 30, line, 18, GOLD if n == 0 else CREAM, "w")
            self.lift(("end", n))
        self.lift("caption")
        self.app.sfx("star")
        self.spray(390, 120, 22, ("#fff4c0", "#ffd24a", "#ffffff"), 220, 1.0)
        clear(self.row)
        button(self.row, "Family tree", self.family).pack(side="left", padx=4)
        button(self.row, "Close", self.win.destroy, gold=False).pack(side="left", padx=4)

    def photo(self):
        """The one you keep."""
        x, y, w, h = 58, 74, 206, 172
        self.shape("photo shade", "rectangle", x + 5, y + 6, x + w + 5, y + h + 6, fill="#3d2530", outline="")
        self.shape("photo", "rectangle", x, y, x + w, y + h, fill=PAPER, outline="#b98d5c")
        self.shape("photo view", "rectangle", x + 10, y + 10, x + w - 10, y + h - 34, fill="#f0b071", outline="#b98d5c")
        self.shape("photo water", "rectangle", x + 11, y + 56, x + w - 10, y + h - 34, fill="#3f8f8a", outline="")
        for key in ("photo shade", "photo", "photo view", "photo water"):
            self.canvas.tag_raise(self.items[key])
        for n, art in enumerate(self.arts):
            image, spread = art[0]["swim"][1][2], 0 if len(self.arts) == 1 else (n * 2 - 1) * 40
            key = ("kept", n)
            self.put(key, x + w / 2 - image.width() / 2 + spread, y + 78 - image.height() / 2 + spread * .3, image)
            self.canvas.tag_raise(self.items[key])
        self.words("written", x + w / 2, y + h - 17, self.names, 16, INK)
        self.canvas.itemconfigure(self.items["written", "edge"], state="hidden")
        self.canvas.tag_raise(self.items["written", ""])

    def family(self):
        self.win.destroy()
        self.app.show_family(self.pets[0].id)


SHELL, GIFT = 230, 540                        # the middle of the shell on the stage, and where the gift stands


class Ceremony(Stage):
    """A new rank: its stars, its name, and what comes with it.  Settled before you see it."""

    def __init__(self, app, result):
        self.result = result
        super().__init__(app, "A new rank", "theatre")
        self.rank = legacy.RANKS[result["to"]][0]
        grown = [p for p in app.game.tank if p.stage == "adult" and not p.unfit]
        self.guest = max(grown, key=lambda p: (p.love, p.earned), default=None)
        self.art = self.guest and self.load(self.guest, size=.75)
        self.gifts = [(app.picture(ITEMS, kind + ".png"), self.gift_name(kind)) for kind in result["decor"]]
        if len(self.gifts) > 1 or any(image.width() > 200 for image, _ in self.gifts):
            self.gifts = [(image.subsample(2), name) for image, name in self.gifts]
        self.count, self.told = min(result["stars"], 12), 0
        self.reveal = 1.0 + self.count * .13
        self.end = self.reveal + 1.6
        self.open()

    @staticmethod
    def gift_name(kind):
        import game as g                          # it builds on legacy too
        return g.DECOR[kind][0]

    def draw(self, dt):
        self.scenery(dt)
        t = self.t
        for n in range(self.count):
            since = t - .6 - n * .13
            if since < 0:
                continue
            if n >= self.told:
                self.told = n + 1
                if not self.quiet and n % 3 == 0:
                    self.app.sfx("star")
            angle = math.pi * (n + .5) / self.count
            x, y = SHELL - 205 * math.cos(angle), 132 - 88 * math.sin(angle)
            self.words(("star", n), x, y, "\u2605", max(1, 30 * spring(since / .4)), GOLD)
        if t >= self.reveal:
            self.words("rank", SHELL, 124, self.rank, 40 * spring((t - self.reveal) / .45), CREAM)
            if self.guest is None:
                self.words("sub", SHELL, 160, "Well done!", 18, GOLD)
        if self.art:
            swing = self.clock * .9
            x, way = SHELL + 105 * math.sin(swing), 1 if math.cos(swing) > 0 else -1
            y = 222 + 7 * math.sin(swing * 2.3) + 260 * (1 - ease_out(t / 1.1))
            image, mouth = self.art[0]["swim"][1][0], self.art[1]
            self.fish("guest", self.art, x + way * (mouth[0] - image.width() / 2), y + mouth[1] - image.height() / 2, way, self.clock * 15)
        x = min(GIFT - sum(image.width() + 8 for image, _ in self.gifts) / 2, WIDTH - sum(image.width() + 8 for image, _ in self.gifts))
        for n, (image, _) in enumerate(self.gifts):          # they drop in beside it, side by side
            fall = clip((t - self.reveal - .5 - n * .3) / .5)
            if fall:
                self.put(("gift", n), x, 292 - image.height() - 320 * (1 - fall) ** 2, image)
            x += image.width() + 8
        if self.done:
            self.rain(dt)

    def outcome(self):
        return f"Your aquarium is a {self.rank} now!", GOLD

    def finish(self):
        self.done = True
        self.app.play(ITEMS, "snd_rank")
        words = [text for n, text in ((self.result["places"], plural(self.result["places"], "more place") + " in the tank"),
                                      (self.result["coins"], f"{self.result['coins']} coins")) if n] + [name for _, name in self.gifts]
        self.shape("ribbon", "rectangle", 0, 290, WIDTH, 346, fill="#17122a", outline="")
        waits = [f"{name}: {why}" for name, why in ((self.gift_name(k), self.app.game.decor_waits(k)) for k in self.result["decor"]) if why]
        self.words("yours", WIDTH / 2, 306, "Yours now" + (f"  ({', '.join(waits)}: see Shop > Decor)" if waits else ""), 14, "#c9bfe6")
        self.words("prizes", WIDTH / 2, 328, "   \u2022   ".join(words), 19 if len(words) < 4 else 15, GOLD)
        self.lift("ribbon", "yours", "prizes")
        self.spray(SHELL, 130, 40, CONFETTI, 330, 1.1, size=8)
        clear(self.row)
        button(self.row, "Close", self.win.destroy).pack()

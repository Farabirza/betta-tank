"""The window a betta race is watched in.  races.py has settled it already."""
import bisect
import math
import random

import contest
import game as g
import genes
import races
from pages import clear, ordinal
from stage import ARENA, CONFETTI, HEIGHT, ITEMS, MEDALS, WIDTH, Stage, clip, ease_out, spring
from theme import CREAM, EDGE, GOLD, TEAL, button

LEG = 900                      # how long each leg is, in pixels
GATE = .7                      # how far into a leg its hoop hangs
GUN = 3.0                      # seconds before they are off
AWAY = .25                     # and how long they take to get up to speed
TOP, LANE = 116, 35
LEG_COLOURS = {"sprint": TEAL, "hoops": GOLD, "current": "#5f9ae8"}
DOTS = ("#ffffff", "#ff7a6a", "#6fd3ff", "#8fe388", "#d79bff", "#ffb04a")


class Race(Stage):
    def __init__(self, app, result):
        level = result["level"]
        super().__init__(app, f"{races.LEVELS[level][0]} race", f"far_{level}")
        self.ground = app.picture(ARENA, f"near_{level}.png")
        self.post = app.picture(ARENA, "line.png")
        self.rings = [app.picture(ARENA, f"ring_{half}.png") for half in ("back", "front")]
        self.fans = [app.picture(ARENA, f"fan_{n}.png") for n in range(8)]
        self.result, self.swimmers, self.course = result, result["swimmers"], result["course"]
        self.length = LEG * len(self.course)
        self.art = [self.load(g.Pet(genes.type_of(s["genes"]), s["name"], genome=s["genes"]), size=.5, ahead=True) for s in self.swimmers]
        self.marks = []                          # for each: when it gets to the start of each leg, and to the finish
        for times in result["times"]:
            at = [0.0]
            for seconds in times:
                at.append(at[-1] + seconds)
            self.marks.append(at)
        self.home = [GUN + AWAY + at[-1] for at in self.marks]
        third = sorted(self.home)[2]
        self.end = max(self.home[0], third) + 1.5
        self.lanes = [2, 0, 4, 1, 5, 3]          # yours is in the middle, where you can see it
        self.beats, self.lean, self.place, self.placed = [n * 2.7 for n in range(len(self.swimmers))], 0.0, 0, -9.0
        self.told, self.said = set(), None
        self.fire, self.under = result.get("aura"), ("near", 1)      # {"boost", "at": the leg it catches fire on}
        if self.fire:
            first = self.art[0][0]["swim"][1][0]
            self.expect(self.folder(g.Pet(genes.type_of(self.swimmers[0]["genes"]), "", genome=self.swimmers[0]["genes"])), self.fire["boost"],
                        (first.width(), first.height()))
        self.open()

    # ------------------------------------------------------------ where everyone is
    def swum(self, n, t):
        """How far this one is along the course at this time, in pixels."""
        t -= GUN
        if t <= 0:
            return 0.0
        t -= AWAY * (1 - math.exp(-t / AWAY))    # they are not at full speed at once
        at, legs = self.marks[n], self.result["times"][n]
        if t >= at[-1]:                          # past the line it lets itself drift, and they stop in the order they came in
            stop = 330 - 52 * self.result["order"].index(n)
            return self.length + stop * (1 - math.exp(-(t - at[-1]) * LEG / legs[-1] / stop))
        leg = min(bisect.bisect_right(at, t) - 1, len(legs) - 1)
        spent, whole = t - at[leg], legs[leg]
        if not self.result["bumps"][n][leg]:
            return LEG * (leg + spent / whole)
        free = whole - races.BUMP_TIME           # it hits the hoop, bounces and goes on
        hit = GATE * free
        if spent < hit:
            part = spent / free
        elif spent < hit + races.BUMP_TIME:
            part = GATE - .035 * math.sin(math.pi * (spent - hit) / races.BUMP_TIME)
        else:
            part = (spent - races.BUMP_TIME) / free
        return LEG * (leg + part)

    def standing(self, far):
        """Your place right now, 1 for first."""
        if self.t >= self.home[0]:
            return self.result["place"]
        return 1 + sum(d > far[0] for d in far[1:])

    def once(self, name):
        if name in self.told:
            return False
        self.told.add(name)
        return True

    # ------------------------------------------------------------ the clock slows for a close finish
    def step(self, dt):
        if not self.done:
            left = self.length - self.swum(0, self.t)
            near = min(abs(self.swum(n, self.t) - self.swum(0, self.t)) for n in range(1, len(self.swimmers)))
            if 0 < left < 170 and near < 60:
                dt *= .4
        super().step(dt)

    # ------------------------------------------------------------ the picture
    def draw(self, dt):
        t = self.t
        far = [self.swum(n, t) for n in range(len(self.swimmers))]
        lead = max(far[1:]) - far[0]             # look ahead when behind, and back when in front
        want = -170 * clip(lead / 300) if lead > 0 else 130 * clip(-lead / 260)
        self.lean += (want - self.lean) * (1 - .15 ** dt)
        self.left = left = far[0] - 340 - self.lean
        self.jolt = max(0.0, self.jolt - dt * 26)
        size = min(self.jolt, 11)
        self.shake = size * math.sin(self.clock * 83), size * math.cos(self.clock * 71) * .8
        self.tile("far", self.backdrop, left * .22)
        self.tile("near", self.ground, left)
        self.markers(left)
        self.currents(left)
        if self.fire and self.since is None:
            if t >= GUN + AWAY + self.marks[0][self.fire["at"]]:
                self.ignite()
            elif self.aura:
                self.aura.step()                 # its flames, one picture at a time
        for n in sorted(range(len(far)), key=self.lanes.__getitem__):
            self.swimmer(n, far[n] - left, dt)
        self.hoop_fronts(left)
        self.crowd(left)
        self.chart(far)
        if self.since is not None:
            if t < self.home[0] + .5:
                self.powered(0, *self.mine, self.beats[0], dark=2)
                self.cry(88)
            else:
                self.quench()
        self.captions(far)
        if self.done and self.result["place"] <= 3:
            self.rain(dt)
            self.award("race", self.result["level"], self.result["place"], 62)

    def tile(self, key, image, at):
        wide = image.width()
        x = (self.shake[0] - at) % wide - wide
        for n in (0, 1):
            self.put((key, n), x + n * wide, HEIGHT + 12 - image.height() + self.shake[1], image)

    def markers(self, left):
        for name, at in (("start", 0), ("finish", self.length)):
            self.put(name, at - left + self.shake[0], 0, self.post)
        for leg, kind in enumerate(self.course):
            if kind != "hoops":
                continue
            x = LEG * (leg + GATE) - left
            seen = -40 < x < WIDTH + 40
            for lane in range(len(self.swimmers)):
                back = self.rings[0]
                self.put(("hoop", leg, lane), x - back.width() if seen else -99, TOP + lane * LANE - back.height() / 2, back)

    def hoop_fronts(self, left):
        for leg, kind in enumerate(self.course):
            if kind == "hoops":
                x, front = LEG * (leg + GATE) - left, self.rings[1]
                for lane in range(len(self.swimmers)):
                    self.put(("rim", leg, lane), x if -40 < x < WIDTH + 40 else -99, TOP + lane * LANE - front.height() / 2, front)

    def currents(self, left):
        """Streaks against them, only where that leg is."""
        k = 0
        for leg, kind in enumerate(self.course):
            if kind != "current":
                continue
            a, b = LEG * leg - left, LEG * (leg + 1) - left
            for n in range(18):
                x = WIDTH + 80 - (self.t * (300 + n % 5 * 70) + left + n * 131) % (WIDTH + 200)
                x0, x1, y = max(a, x), min(b, x + 60 + n % 3 * 22), 98 + n * 13
                on = x0 < x1 and x1 > 0 and x0 < WIDTH
                self.shape(("stream", k), "line", *((x0, y, x1, y) if on else (-9, -9, -8, -9)),
                           fill="#d9f6ff" if n % 3 else "#8fd8ee", width=2)
                k += 1

    def swimmer(self, n, x, dt):
        t, lane = self.t, self.lanes[n]
        y = TOP + lane * LANE + 3 * math.sin(t * 5 + n * 2)
        off = t > GUN
        if not off:                              # nervous on the line
            x += 3 * math.sin(t * (7 + n) + n)
        rest = t > self.home[n] + .4
        self.beats[n] += dt * (9 if not off or rest else 24)
        spot = self.fish(n, self.art[n], x, y, 1, self.beats[n])
        if n == 0:
            self.mine = spot
        if -60 < x < WIDTH + 90:
            if off and not rest and random.random() < dt * 9:
                self.spray(x - 80, y, 1, ("#d6f2ff", "#ffffff"), 40, .5, fall=-60, size=4)
        for leg, bump in enumerate(self.result["bumps"][n]):
            hit = GUN + AWAY + self.marks[n][leg] + GATE * (self.result["times"][n][leg] - races.BUMP_TIME * bump)
            if self.course[leg] == "hoops" and t >= hit and self.once((n, leg)) and not self.quiet:
                if bump:
                    self.spray(x, y, 12, ("#ffd257", "#ff8a7a"), 180, .6)
                    if n == 0:
                        self.jolt = 7
                        self.sound("hit")
                elif n == 0:
                    self.spray(x, y, 8, ("#ffffff", "#ffe08a"), 150, .4)
                    self.app.play(ITEMS, "snd_coin_2")
        me, who = n == 0, self.swimmers[n]
        if me or who.get("rival"):               # the others are only fish
            self.words(("tag", n), x - 46, y - 30, ("\u25bc " if me else "") + who["name"], 13, CREAM if me else "#ff9a8a")

    def crowd(self, left):
        wide, wild = 13 * 62, self.t > min(self.home) - 1.5
        for n in range(13):
            hop = abs(math.sin(self.t * (5 + n % 3) + n * 1.7)) * (15 if wild else 5)
            x = (n * 62 - left * 1.3) % wide - 70
            self.put(("fan", n), x, HEIGHT - 32 - hop + 6 * (n % 2), self.fans[n * 5 % 8])

    def chart(self, far):
        """The whole course at the top, with everyone on it."""
        x0, wide, y = 150, 470, 34
        self.shape("plate", "rectangle", 8, 8, WIDTH - 8, 58, fill="#17122a", outline="#4a3c66", width=2)
        for leg, kind in enumerate(self.course):
            part = wide / len(self.course)
            self.shape(("leg", leg), "rectangle", x0 + leg * part, y, x0 + (leg + 1) * part - 2, y + 6, fill=EDGE,
                       outline=LEG_COLOURS[kind])
            self.words(("legname", leg), x0 + (leg + .5) * part, 21, kind, 12, LEG_COLOURS[kind])
        for n in [*range(len(far) - 1, 0, -1), 0]:
            x, r = x0 + wide * min(1, far[n] / self.length), 6 if n == 0 else 4
            self.shape(("dot", n), "oval", x - r, y + 3 - r, x + r, y + 3 + r, fill=DOTS[n], outline="#17122a")
        now = self.standing(far)
        if now != self.place:
            self.place, self.placed = now, self.t
        text = ordinal(now) if self.t > GUN + .5 else "Ready"
        self.words("place", 78, 33, text, 26 + 10 * (1 - ease_out((self.t - self.placed) / .35)), MEDALS_AT.get(now, CREAM))

    def captions(self, far):
        t, text, size, colour, x, y = self.t, "", 40, GOLD, WIDTH / 2, 84
        if t < GUN and self.result["said"]:      # one of the rivals has something to say
            n = min(self.result["said"])
            if t > .3 and self.once("greeting"):
                self.speech(n, 0)
        elif self.once("quiet") and self.said:
            self.speech(None)
        if .9 < t < GUN:
            count = 3 - int((t - .9) / .7)
            text, since, colour = str(max(1, count)), .9 + .7 * (3 - max(1, count)), CREAM
            size, x, y = 74, 480, 176            # in the open water ahead of them
            if self.once(("count", count)) and not self.quiet:
                self.app.play(ITEMS, "snd_coin_0")
        elif GUN <= t < GUN + .8:
            text, since, size, x, y = "GO!", GUN, 74, 480, 176
            if self.once("go") and not self.quiet:
                self.sound("start")
        else:
            into = GUN + AWAY + self.marks[0][-2]
            if into <= t < into + 1.1 and (self.since is None or self.clock - self.since > 2):
                text, since, size = "Final stretch!", into, 30
        if text:
            self.words("caption", x, y, text, 12 + (size - 12) * spring((t - since) / .25), colour)
            self.lift("caption")
        elif not self.done:
            self.words("caption", -900, 0, "", 14)

    def speech(self, n, when=0):
        self.said = n
        if n is None:
            self.shape("bubble", "rectangle", -9, -9, -9, -9)
            self.shape("line", "text", -900, 0)
            return
        self.shape("bubble", "rectangle", 90, 294, WIDTH - 90, 324, fill="#fff8e6", outline="#2a1a36", width=2)
        self.shape("line", "text", WIDTH / 2, 309, text=f"{self.swimmers[n]['name']}: \u201c{self.result['said'][n][when]}\u201d",
                   font=("Segoe UI", 11, "bold"), fill="#2a1a36")
        self.lift("bubble", "line")

    # ------------------------------------------------------------ the end of it
    def outcome(self):
        """(how it went, the colour to say it in)"""
        place, name = self.result["place"], self.swimmers[0]["name"]
        if place > 3:
            return f"{name} came {ordinal(place)}.", CREAM
        medal = contest.PLACES[place]
        return f"{name} came {ordinal(place)}!  +{self.result['prize']} coins", MEDALS[medal]

    def finish(self):
        self.done = True
        text, colour = self.outcome()
        self.shape("ribbon", "rectangle", 0, 66, WIDTH, 110, fill="#17122a", outline="")
        self.words("caption", WIDTH / 2, 88, text, 26, colour)
        self.lift("ribbon", "caption")
        if self.result["said"]:                  # the one that finished closest to you
            order = self.result["order"]
            self.speech(min(self.result["said"], key=lambda n: abs(order.index(n) - order.index(0))), 1)
        if self.result["place"] <= 3:
            self.sound("win")
            self.spray(WIDTH / 2, 88, 36, CONFETTI, 360, 1.2, size=8)
        clear(self.row)
        button(self.row, "Close", self.win.destroy).pack()


MEDALS_AT = {place: MEDALS[medal] for place, medal in contest.PLACES.items()}

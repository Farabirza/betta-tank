"""The window a fish show is watched in: every fish takes its turn, yours last.  shows.py has judged it already."""
import math
import random

import contest
import game as g
import genes
import shows
from pages import clear, ordinal
from stage import ARENA, CONFETTI, HEIGHT, ITEMS, MEDALS, WIDTH, Stage, clip, ease_in, ease_out, smooth, spring
from theme import CREAM, GOLD, TEAL, button

OPENS = 2.2                    # the curtain is up
TURN = 2.6                     # seconds on stage for each of the others
ENTERS, ACTS, POSES = .7, 1.6, 5.0             # your fish's turn, in seconds from its start
CARDS = (6.2, 7.3, 9.3)                        # and when its cards go up: the last one keeps you waiting
ROLL = 8.1
CATCHES, FADES = .42, 6.1                      # an aura: how far into its routine, and when it has died down
PODIUM = 11.4                                  # the prize giving
RISES = {3: .8, 2: 1.8, 1: 3.4}                # when each place is called
CENTRE, SWIM = 225, 158                        # the middle of the stage
SEATS = (CENTRE - 140, CENTRE, CENTRE + 140)
STEPS = {1: (CENTRE, 14, 65), 2: (CENTRE - 122, 62, 101), 3: (CENTRE + 122, 62, 101)}     # on the podium: x, the top, its number
CALM, THINKING, DELIGHTED, SHOCKED = range(4)
SIZE = .75
LOOK = .5                      # seconds between looks for a picture that is still being painted


class Pageant(Stage):
    def __init__(self, app, show, result):
        super().__init__(app, "Fish show", "theatre")
        self.theme, self.result = g.Game.theme_name(show["theme"]), result
        self.dimmed, self.lit = app.picture(ARENA, "theatre_dim.png"), self.backdrop
        self.halves = [app.picture(ARENA, f"curtain_{n}.png") for n in range(2)]
        self.judges = [[app.picture(ARENA, f"judge_{n}_{mood}.png") for mood in range(4)] for n in range(3)]
        self.paddles = [app.picture(ARENA, f"paddle_{n}.png") for n in range(2)]
        self.block, self.lamp = app.picture(ARENA, "podium.png"), app.picture(ARENA, "lamp.png")
        self.desk, self.rosette = app.picture(ARENA, "desk.png"), app.picture(ARENA, "rosette.png")
        self.fans = [app.picture(ARENA, f"fan_{n}.png") for n in range(8)]
        mine = {"name": result["pet"], "genes": result["genes"], "cards": result["cards"], "score": result["score"],
                "routine": result["routine"], "mine": True}
        self.acts = [*show["rivals"], mine]      # in the order they come on
        self.me = len(self.acts) - 1
        self.pets = [g.Pet(genes.type_of(a["genes"]), a["name"], genome=a["genes"]) for a in self.acts]
        self.worn, self.art = [None] * len(self.acts), [None] * len(self.acts)
        self.fire, self.under = result.get("aura"), "lamp"
        for n in (0, self.me):                   # the others as they come on, or the tank would stand still for a while
            self.dress(n)
        self.order = sorted(range(len(self.acts)), key=lambda n: (-self.acts[n]["score"], n != self.me))
        self.mine = OPENS + TURN * self.me
        self.prizes = self.mine + PODIUM
        self.end = self.prizes + RISES[1] + 1.4
        self.told, self.board, self.look_again = set(), [], 0.0
        clear(self.row)
        self.wait = button(self.row, "Skip to your fish", self.skip, gold=False)
        self.wait.pack()
        self.open()

    def dress(self, n):
        """Load its pictures, or load them again if its own colours have been painted since."""
        art = self.app.art_for(self.pets[n])
        if art != self.worn[n]:
            self.worn[n], self.art[n] = art, self.load(self.pets[n], size=SIZE, ahead=n != self.me)
            if n == self.me and self.fire and self.since is None:
                first = self.art[n][0]["swim"][1][0]
                self.expect(self.folder(self.pets[n]), self.fire["boost"], (first.width(), first.height()))

    def once(self, name):
        if name in self.told:
            return False
        self.told.add(name)
        return True

    def skip(self):
        """First to your own fish, and then to the end."""
        if self.t < self.mine:
            self.t = self.mine
            self.draw(0.0)
        else:
            super().skip()

    # ------------------------------------------------------------ what is up at a time
    def begins(self, n):
        return OPENS + TURN * n

    def card_times(self, n):
        start = self.begins(n)
        return [start + c for c in (CARDS if n == self.me else (1.1, 1.3, 1.5))]

    def total(self, n, t):
        """The points it has been given so far."""
        return sum(c for c, at in zip(self.acts[n]["cards"], self.card_times(n)) if t >= at)

    def on(self, t):
        """Whose turn it is, or None."""
        n = int((t - OPENS) // TURN) if t >= OPENS else -1
        return None if n < 0 or t >= self.prizes else min(n, self.me)

    def needs(self):
        """What your fish's last card has to be, in words."""
        cards, others = self.acts[self.me]["cards"], sorted((a["score"] for a in self.acts[:-1]), reverse=True)
        so_far = sum(cards[:2])
        for score, prize in ((others[0], "to win"), (others[1], "for 2nd"), (others[2], "for 3rd")):
            if score - so_far <= shows.TOP:
                least = score - so_far
                return f"Needs {shows.told(least)} {prize}" if least > 10 else f"The last card can't stop it: {prize[-3:]}!"
        return "One card to come..."

    # ------------------------------------------------------------ the picture
    def draw(self, dt):
        t, now = self.t, self.on(self.t)
        self.backdrop = self.dimmed if now == self.me and t < self.mine + CARDS[2] else self.lit
        self.scenery(dt)
        self.put("lamp", 444 + self.shake[0], 284 + self.shake[1], self.lamp)
        if now is not None and self.once(("dress", now)):
            self.dress(now)
        elif t >= self.prizes and self.once("dress all"):
            for n in self.order[:3]:
                self.dress(n)
        elif self.clock >= self.look_again:      # has one that is up in plain colours been painted by now?
            self.look_again = self.clock + LOOK
            for n in self.order[:3] if t >= self.prizes else () if now is None else (now,):
                if not self.worn[n] or self.worn[n].startswith("types/"):
                    self.dress(n)
        if self.since is None and self.aura:
            self.aura.step()                     # its flames, one picture at a time
        for n in range(len(self.acts)):
            if n == now:
                self.act(n, t - self.begins(n), dt)
            elif t < self.prizes:
                self.hide(("fish", n), (("fish", n), "flare"))
        self.podium(dt)
        self.panel(now)
        self.crowd()
        self.scores()
        self.captions(now)
        if self.since is not None and self.mine <= t < self.prizes:
            if t < self.mine + FADES:
                spot, way, frame = self.star
                self.powered(("fish", self.me), *spot, frame, way, dark=1)
                self.cry(250)
            else:
                self.quench()
        self.curtain()
        if self.done and self.result["place"] <= 3:
            self.rain(dt)

    def swimmer(self, n, cx, cy, way=1, beat=10, flare=False):
        """A fish by its middle."""
        frames, mouth = self.art[n]
        if not frames["swim"][way]:
            way = 1
        image = frames["swim"][way][0]
        x = cx + way * (mouth[0] - image.width() / 2)
        return self.fish(("fish", n), self.art[n], x, cy - image.height() / 2 + mouth[1], way, self.t * beat, flare=flare)

    def act(self, n, s, dt):
        if n == self.me:
            return self.star_turn(s, dt)
        come, go = ease_out(s / .7), ease_in((s - 2.0) / .6)
        x = -90 + (CENTRE + 90) * come + (WIDTH - 60) * go
        y, a = SWIM, clip((s - .7) / 1.1)
        if self.acts[n]["routine"] == "flare":
            x += 34 * math.sin(math.pi * 2 * a)
        elif self.acts[n]["routine"] == "spin":
            x, y = x + 44 * math.sin(math.tau * a), y - 11 * (1 - math.cos(math.tau * a))
        else:
            y -= 20 * math.sin(math.pi * a)
        self.swimmer(n, x, y, beat=20 if come < 1 or go else 10)
        if 1.05 < s < 1.7 and random.random() < dt * 14:
            self.spray(x, y, 1, ("#ffffff", "#ffe08a"), 120, .5, size=5)
        return None

    def moves(self, p):
        """Where the routine has your fish at this point of it (0 to 1): x, y, way, flaring."""
        kind, slip = self.result["routine"], self.result["slip"]
        if kind == "glide":                      # a long, lazy figure of eight
            a = math.tau * smooth(p)
            return 118 * math.sin(a), -34 * math.sin(2 * a), 1 if math.cos(a) >= 0 else -1, False
        if kind == "flare":                      # three charges, each ending in a flare
            k = min(int(p * 3), 2)
            q, side = p * 3 - k, (1, -1, 1)[k]
            there, back = (62 if k < 2 else 0), (0 if k == 0 else -(1, -1, 1)[k] * 62)
            x = side * there if k < 2 else 0
            x = back + (x - back) * ease_out(q / .4)
            wobble = 7 * math.sin(self.t * 40) if slip and k == 2 and q > .4 else 0
            return x + wobble, -10 * math.sin(math.pi * clip(q / .4)), side, q > .4 and not (slip and k == 2)
        if slip and p > .7:                      # out of the last loop and into the boards
            q = clip((p - .7) / .12)
            return 40 * q, 46 * ease_in(q), 1, False
        a = math.tau * 3 * smooth(p / .97)       # three loops, each wider
        r = 15 + 14 * min(1, p * 1.4)
        fade = 1 - smooth((p - .9) / .1)
        return r * 2.8 * math.sin(a) * fade, -.75 * r * (1 - math.cos(a)) * fade, 1 if math.cos(a) >= 0 else -1, False

    def star_turn(self, s, dt):
        n, r = self.me, self.result
        x = -90 + (CENTRE + 90) * ease_out((s - ENTERS) / .9)
        dx, dy, way, flare = self.moves(clip((s - ACTS) / (POSES - ACTS))) if s >= ACTS else (0, 0, 1, False)
        y = SWIM + 4 * math.sin(self.t * 3)
        p = (s - ACTS) / (POSES - ACTS)
        if p >= 1:                               # the pose; from wherever it ended up
            home = smooth((s - POSES) / .4)
            dx, dy, way, flare = dx * (1 - home), dy * (1 - home), 1, not r["slip"] and s < CARDS[0]
        fast = 0 <= p < 1
        beat = 26 if fast and r["routine"] != "glide" else 12
        if self.fire and self.since is None and p >= CATCHES:
            self.ignite()
        self.star = self.swimmer(n, x + dx, y + dy, way, beat, flare or (self.since is not None and p < 1)), way, self.t * beat
        if fast and random.random() < dt * (30 if r["routine"] != "flare" else 8):
            self.spray(x + dx, y + dy, 1, ("#ffe08a", "#ffffff", "#ffb8e0"), 60, .8, fall=30, size=6)
        if self.quiet or s < ACTS:
            return
        if r["routine"] == "flare" and fast:
            k = min(int(p * 3), 2)
            if p * 3 - k > .4 and self.once(("charge", k)):
                if r["slip"] and k == 2:
                    self.spray(x + dx, y + dy - 20, 10, ("#d6f2ff", "#ffffff"), 90, .9, fall=-90)
                    self.sound("slump")
                else:
                    self.jolt = 6 + 2 * k
                    self.spray(x + dx, y + dy, 22, ("#ffe08a", "#ff8a5a", "#ffffff"), 260, .7)
                    self.sound("big_hit")
        if r["routine"] == "spin" and r["slip"] and p >= .82 and self.once("fall"):
            self.jolt = 10
            self.spray(x + dx, y + dy + 20, 24, ("#e8c08a", "#ffffff", "#ffd257"), 230, .8)
            self.sound("last_hit")
        if p >= 1 and self.once("pose") and not r["slip"]:
            self.spray(x, y, 30, CONFETTI, 300, 1.0, size=7)
            self.sound("claps")

    def panel(self, now):
        """The three judges, and the cards they hold up."""
        t = self.t
        down = 130 * smooth((t - self.prizes) / .5)          # they make room for the prizes
        for j, x in enumerate(SEATS):
            up = None
            if now is not None and t >= self.card_times(now)[j]:
                up = t - self.card_times(now)[j]
            hop = 8 * math.sin(math.pi * clip(up / .3)) if up is not None else 0
            points = self.acts[now]["cards"][j] if up is not None else 0
            image = self.judges[j][self.mood(now, points)]
            self.put(("judge", j), x - image.width() / 2, 312 - image.height() - hop + down + 1.5 * math.sin(t * 2 + j), image)
            paddle = self.paddles[points >= 90]
            x, y = x + 52, 288 - 56 * spring(up / .25) if up is not None else 900
            self.put(("paddle", j), x - paddle.width() / 2, y - 20, paddle)
            self.shape(("points", j), "text", x, y, text=shows.told(points), font=("Segoe UI", 16, "bold"), fill="#2a1a36")
            if up is None:
                continue
            if now == self.me and self.once(("up", j)) and not self.quiet:
                if j == 2:
                    self.jolt = 7
                    self.sound("last_hit" if points < 60 else "gain")
                    self.spray(x, y, 26, CONFETTI, 260, .9, size=7)
                else:
                    self.app.play(ITEMS, "snd_coin_1")
                    self.spray(x, y, 8, ("#ffffff", "#ffe08a"), 140, .4)
        for j, x in enumerate(SEATS):
            self.put(("desk", j), x - self.desk.width() / 2, 296 + down, self.desk)

    def mood(self, now, points):
        """A judge's face.  points: what is on its card, or 0 before it holds one up."""
        if self.t >= self.prizes:
            return DELIGHTED
        s = self.t - self.mine
        if now == self.me and self.result["slip"] and POSES - .6 < s < CARDS[0]:
            return SHOCKED
        if points:
            return DELIGHTED if points >= 75 else SHOCKED if points < 50 else CALM
        return THINKING if now == self.me and s > POSES or now is not None and .7 < self.t - self.begins(now) < 1.6 else CALM

    def crowd(self):
        wild = self.t > self.prizes or self.mine + POSES < self.t < self.mine + CARDS[0]
        for n in range(11):
            hop = abs(math.sin(self.t * (5 + n % 3) + n * 1.7)) * (13 if wild else 3)
            self.put(("fan", n), n * 62 - 30, HEIGHT - 20 - hop + 5 * (n % 2), self.fans[n * 5 % 8])

    def scores(self):
        """The table so far, best first."""
        x, y0, t = 502, 52, self.t
        self.shape("table", "rectangle", x, y0 - 8, WIDTH - 8, y0 + 24 * len(self.acts) + 6, fill="#17122a", outline="#4a3c66", width=2)
        have = [n for n in range(len(self.acts)) if t >= self.card_times(n)[2 if n == self.me else 0]]
        have.sort(key=lambda n: (-self.acts[n]["score"], n != self.me))
        for row in range(len(self.acts)):
            n = have[row] if row < len(have) else None
            colour = TEAL if n == self.me else "#ff9a8a" if n is not None and self.acts[n].get("rival") else CREAM
            for key, at, text, side in (("name", x + 8, f"{row + 1}  {self.acts[n]['name'][:11]}" if n is not None else f"{row + 1}", "w"),
                                        ("sum", WIDTH - 16, shows.told(self.acts[n]["score"]) if n is not None else "", "e")):
                self.words((key, row), at, y0 + 6 + row * 24, text, 13, colour, side)

    def podium(self, dt):
        t = self.t - self.prizes
        if t < 0:
            return
        for n in range(len(self.acts)):
            if self.order.index(n) > 2:
                self.hide(("fish", n), (("fish", n), "flare"))
        up = HEIGHT - 149 * ease_out(t / .6)
        self.put("podium", CENTRE - self.block.width() / 2, up, self.block)
        for place in (3, 2, 1):
            x, step, mark = STEPS[place]
            top = up + step
            self.words(("mark", place), x, up + mark, str(place), 24, MEDALS_AT[place] if place < 3 else "#f0b488")
            n, s = self.order[place - 1], t - RISES[place]
            if s < 0:
                self.hide(("fish", n), (("fish", n), "flare"))
                continue
            rest = top + 8 - self.art[n][0]["swim"][1][0].height() / 2         # above its step, fins and all
            self.swimmer(n, x, -70 + (rest + 70) * spring(s / .5), flare=place == 1 and s > .5)
            self.lift(("fish", n), (("fish", n), "flare"))
            who = self.acts[n]
            self.words(("winner", place), x, up + mark + (21 if place > 1 else 48), who["name"], 14, TEAL if n == self.me else CREAM)
            if place == 1:
                size = clip((s - .5) / .3)
                if size > 0:                     # pinned on the step, round the number, clear of the fish
                    drop = 40 * (1 - ease_out(size))
                    self.put("rosette", x - self.rosette.width() / 2, up + mark - 22 - drop, self.rosette)
                    self.lift("rosette", ("mark", 1))
            if self.once(("called", place)) and not self.quiet:
                self.spray(x, top - 40, 18 if place > 1 else 50, CONFETTI, 240 if place > 1 else 380, 1.1, size=7)
                self.jolt = 4 if place > 1 else 9
                self.sound("claps" if place == 1 else "gain")
        if RISES[2] + .6 < t < RISES[1] and self.once("last roll"):
            self.sound("drums")

    def captions(self, now):
        t, name = self.t, self.result["pet"]
        text, note, since, size, y = "", "", 0.0, 24, 46
        if t < OPENS:
            text, note, size, y = self.theme, "Today's show", 34, 150
        elif now is not None:
            who, since = self.acts[now], self.begins(now)
            routine = shows.ROUTINES[who["routine"]][0]
            text, note = who["name"], routine
            s = t - since
            if now == self.me:
                if self.once("intro"):
                    self.wait.configure(text="Skip")
                    self.sound("start")
                text = f"And now... {name}!" if s < ACTS else routine if s < POSES else name
                note = "" if s < POSES else shows.JUDGES[0][0] if s < CARDS[0] else ""
                size = 30 if s < POSES else 24
                if self.result["slip"] and POSES - .6 < s < CARDS[0]:
                    text = "Oh no!"
                    note = "A slip..."
                elif s >= CARDS[2]:
                    place = self.order.index(self.me) + 1
                    text, note, since = ordinal(place) + "!", f"{shows.told(self.result['score'])} points", since + CARDS[2]
                    size = 40 if place <= 3 else 28
                elif s >= CARDS[1] + .5:
                    text, note, since = self.needs(), shows.JUDGES[2][0] + " is thinking...", since + CARDS[1] + .5
                    if s >= ROLL and self.once("roll"):
                        self.sound("drums")
                elif s >= CARDS[0]:
                    j = 1 if s >= CARDS[1] else 0
                    text, note = shows.JUDGES[j][0], "judges " + shows.JUDGES[j][1]
        elif not self.done:
            text = "The winners!"
            since = self.prizes
        middle = CENTRE if t >= OPENS else WIDTH / 2
        if self.done:
            return
        if t >= OPENS:                           # the shell is bright: words need something dark behind them
            self.shape("band", "rectangle", CENTRE - 168, 22, CENTRE + 168, 84 if note else 68, fill="#17122a", outline="#4a3c66", width=2)
            self.lift("band")
        self.words("caption", middle, y, text, 10 + (size - 10) * spring((t - since) / .3), GOLD)
        self.words("note", middle, y + 26, note, 14, CREAM)
        self.lift("caption", "note")
        self.speech(now)

    def speech(self, now):
        """The rival you know, on its own turn and once it is all over."""
        text = ""
        said = self.result["said"]
        if said and self.done:
            text = f"{said[0]}: \u201c{said[2]}\u201d"
        elif said and now is not None and self.acts[now]["name"] == said[0] and now != self.me:
            text = f"{said[0]}: \u201c{said[1]}\u201d"
        if text:
            x0, x1 = (CENTRE - 170, CENTRE + 170) if not self.done else (CENTRE - 180, CENTRE + 180)
            y = 338 if not self.done else 100            # on the front of the desk, or above the winners
            self.shape("bubble", "rectangle", x0, y - 14, x1, y + 14, fill="#fff8e6", outline="#2a1a36", width=2)
            self.shape("line", "text", CENTRE, y, text=text, font=("Segoe UI", 11, "bold"), fill="#2a1a36")
            self.lift("bubble", "line")
        else:
            self.shape("bubble", "rectangle", -9, -9, -9, -9)
            self.shape("line", "text", -900, 0)

    def curtain(self):
        part = smooth((self.t - 1.3) / .9)
        for n, image in enumerate(self.halves):
            x = -image.width() + WIDTH / 2 + 4 - part * 330 if n == 0 else WIDTH / 2 - 4 + part * 330
            self.put(("curtain", n), x, -12, image)
            if part < 1:
                self.lift(("curtain", n))
        if part < 1:
            self.lift("caption", "note")

    # ------------------------------------------------------------ the end of it
    def outcome(self):
        """(how it went, the colour to say it in)"""
        place, name, prize = self.result["place"], self.result["pet"], self.result["prize"]
        if place > 3:
            return f"{name} came {ordinal(place)}.", CREAM
        return f"{name} came {ordinal(place)}!  +{prize} coins" + (" and a ribbon!" if place == 1 else ""), MEDALS_AT[place]

    def finish(self):
        self.done = True
        text, colour = self.outcome()
        self.shape("band", "rectangle", 0, 40, 494, 84)
        self.words("caption", CENTRE, 62, text, 21, colour)
        self.words("note", -900, 0, "", 14)
        self.lift("band", "caption")
        self.speech(None)
        if self.result["place"] <= 3:
            self.sound("win")
        clear(self.row)
        button(self.row, "Close", self.win.destroy).pack()


MEDALS_AT = {place: MEDALS[medal] for place, medal in contest.PLACES.items()}

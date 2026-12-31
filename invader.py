"""The invader in your tank: it swims in, looks for trouble, flares at one of yours, and leaves beaten or bored.

What happens is decided in invasion.py; this only shows it.  It all goes by the ticks of the tank on show, so nothing
goes on while the tank is hidden.
"""
import math
import os
import random
import time
import tkinter as tk

import aura
import decor
import game as g
import genes
import invasion
import paths
import social
import win
from fish import Fish
from sprite import Sprite

TICK = 0.04
GAP = (60 * 60, 120 * 60)       # seconds of tank you can see between invaders
RETRY = 20.0                    # when it is a bad moment
WARNING = 60.0                  # it only looks round for this long; then one of yours steps up by itself
STAY = 10 * 60.0                # nobody beat it: after this it is bored
BEAT, LINE_UP = 1.05, 5.0       # between two blows, and the longest they take to face each other
POWER_UP = 1.3                  # everything waits while a fish catches fire
GLOW = 2.5                      # and a winner goes on burning for a moment
SNATCH, SCARE = 40.0, 18.0      # between the pellets it steals, and between fish it scares off
ARENA = os.path.join(paths.BUNDLE, "sprites", "arena")
BUSY = ("woo", "court", "enter")            # what one of yours is not called away from
BAR = 96, 13                    # the nerve each has left


class Invader(Fish):
    """Swims, turns and flares like any fish, but it is not yours: it does what the band tells it."""
    def __init__(self, app, pet, band, x, y):
        self.band = band
        super().__init__(app, pet, x, y)
        self.sprite.canvas.bind("<Button-3>", lambda e: app.stop_feeding() if app.overlay else band.menu())

    def label(self):
        self.sprite.set_label(f"\u2620 {self.pet.name}")

    def choose_goal(self, now):
        return self.band.goal(self)

    def press(self, event):
        self.app.drop(event.x_root, event.y_root) if self.app.overlay else self.band.menu()

    def drag(self, event):
        pass

    release = drag


class Flames:
    """An aura in the tank: the flames in a window right behind the fish, and the fish itself in their light."""
    def __init__(self, app, fish, boost):
        self.app, self.fish, self.look, self.sprite, self.n = app, fish, fish.look, None, 0
        art, stage, _ = fish.look
        first = fish.frames["swim"][1][0]
        self.pictures = aura.Aura(app.root, os.path.join(paths.art_dir(art), stage), boost, (first.width(), first.height()), hard=True)
        self.size = first.width(), first.height()

    def prepare(self):
        self.pictures.step()

    def burn(self, age):
        """Once a tick, after the fish has moved."""
        fish = self.fish
        plain = not fish.turning and not fish.pet.unfit
        if plain:
            self.n = int(fish.phase) % aura.FRAMES
        get = self.pictures.get if fish.facing > 0 else self.pictures.left
        flames = get("low" if age < .4 else "high" if age < 1.0 else "full", self.n)
        if not self.sprite:
            self.sprite = Sprite(self.app.root, flames)
            for event, do in (("<ButtonPress-1>", fish.press), ("<B1-Motion>", fish.drag), ("<ButtonRelease-1>", fish.release),
                              ("<Button-3>", lambda e: self.app.stop_feeding() if self.app.overlay else self.app.menu(fish))):
                self.sprite.canvas.bind(event, do)
        self.sprite.set_image(flames)
        w, h = self.size
        self.sprite.move(fish.x + fish.facing * (flames.width() / 2 - aura.LEFT - w / 2), fish.y - h / 2 - aura.TOP + flames.height() / 2)
        if age < TICK * 1.5:
            win.put_behind(self.sprite.handle, fish.sprite.handle)
        if plain:
            fish.sprite.set_image(get("flash", 0) if .36 < age < .46 else get("lit", self.n))

    def destroy(self):
        if self.sprite:
            self.sprite.destroy()


class Band:
    """Everything about the invader that is here, or the wait for the next."""
    def __init__(self, app):
        self.app = app
        self.foe = self.fish = self.fight = self.flames = None
        self.bars, self.bar_art, self.burning = [], {}, None
        self.phase, self.clock, self.since = "", 0.0, 0.0
        self.again()

    def again(self):
        self.wait = random.uniform(*GAP) / 2

    # ------------------------------------------------------------ bookkeeping
    def under(self):
        """What goes behind your fish."""
        return [self.flames.sprite] if self.flames and self.flames.sprite else []

    def over(self):
        return ([self.fish.sprite] if self.fish else []) + self.bars

    def clear(self):
        """It is gone at once.  A face-off that was going on counts: closing the game saves nobody."""
        if self.fight:
            self.conclude(time.time(), quiet=True)
        self.douse()
        if self.fish:
            self.fish.destroy()
        self.foe = self.fish = None
        self.phase = ""

    def douse(self):
        if self.flames:
            self.flames.destroy()
        self.flames = self.burning = None

    def go(self, phase):
        self.phase, self.since = phase, self.clock

    @property
    def lasted(self):
        """How long this has been going on."""
        return self.clock - self.since

    def tick(self, now):
        """Once a tick while the tank is on show, after your own fish have moved."""
        app = self.app
        if app.game.sandbox or not app.game.invaders:
            if self.foe:
                self.clear()
            return
        if not self.foe:
            if not app.overlay and not app.focus:
                self.wait -= TICK
                if self.wait <= 0:
                    self.wait = RETRY
                    if self.good_moment() and invasion.may_come(app.game, now):
                        self.start(invasion.make(app.game, now, random))
            return
        if not self.fish:
            self.arrive()
            return
        self.clock += TICK
        if app.ticks % 25 == 0:
            self.fish.refresh()
        self.fish.step(now, 1)
        self.fish.breathe(now, len(app.fishes) + 1)
        getattr(self, "on_" + self.phase)(now)
        if self.flames:
            fish = self.flames.fish
            if fish not in app.fishes or fish.look != self.flames.look:      # gone, or you changed the size of the fish
                self.douse()
            elif self.burning is None:
                self.flames.prepare()
            elif self.fight or self.clock < self.burning_until or fish.dragging:      # its window must live to hear you let go
                self.flames.burn(self.clock - self.burning)
            else:
                self.douse()

    def good_moment(self):
        app = self.app
        watching = any(w and w.alive() for w in (app.match, app.workout, app.heat, app.pageant, app.parting, app.party, app.letter))
        return not (app.hostile.crab or app.wooing or app.court or watching or app.menu_open)

    # ------------------------------------------------------------ coming and going
    def start(self, foe):
        self.clear()
        self.foe, self.wait = foe, random.uniform(*GAP)
        self.pet = g.Pet(g.BRED, foe["name"], xp=g.STAGES[-1][1], hunger=0, genome=foe["genes"], nature="Feisty")
        self.arrive()

    def arrive(self):
        """It comes in once its colours are painted."""
        app = self.app
        art = app.art_for(self.pet)
        if not art.startswith("painted") and self.pet.painted not in app.unpainted:
            return
        self.side = random.choice((-1, 1))
        self.fish = Invader(app, self.pet, self, 0, 0)
        half = self.fish.half[0]
        self.fish.beyond = half * 2 + 60
        self.fish.sprite.move(app.left - half if self.side < 0 else app.right + half, app.top + (app.bottom - app.top) * random.uniform(.35, .6))
        self.fish.facing = -self.side
        self.clock, self.volunteered, self.snatch_at, self.scare_at = 0.0, False, SNATCH / 2, 6.0
        self.spot, self.beaten = None, False
        self.go("enter")
        foe = self.foe
        hello = (f"{foe['name']} is back, and it remembers you!" if foe["back"] else
                 f"A huge invader! {foe['name']} wants your tank!" if foe["boss"] else f"An invader! {foe['name']} wants your tank.")
        app.say(f"{hello}\nClick a fish to send it, or one will step up.", 8, self.fish)

    def on_enter(self, now):
        if self.app.left + self.fish.half[0] < self.fish.x < self.app.right - self.fish.half[0]:
            self.fish.beyond = 0
            self.go("prowl")

    def on_prowl(self, now):
        self.scare(now)
        if self.lasted > WARNING and not self.volunteered and not self.app.overlay:
            pet = invasion.volunteer(self.app.game, now)
            if pet and self.send(pet, now):
                self.app.say(f"{pet.name} won't stand for it!", 4, self.fight["fish"])
            elif not pet:
                self.volunteered = True
                self.go("stay")

    def on_gloat(self, now):
        if self.lasted > 3:
            self.go("stay")

    def on_stay(self, now):
        self.scare(now)
        self.snatch()
        if self.clock > STAY:
            self.go("leave")
            coins, food, n = invasion.toll(self.app.game, random)         # nobody beat it
            self.app.persist()
            taken = [f"{coins} coins"] if coins else []
            if food:
                taken.append(f"{n} {'pellets' if food == 'pellets' else {**g.TREATS, **g.SNACKS}[food][0].lower()}")
            self.app.say(f"{self.foe['name']} swims off unbeaten"
                         + (f"\nwith {' and '.join(taken)}!" if taken else ".")
                         + ("\nIt will remember this tank." if self.foe["won"] else ""), 8)

    def on_leave(self, now):
        fish, app = self.fish, self.app
        fish.beyond = fish.half[0] * 2 + 60
        if fish.x < app.left - fish.half[0] or fish.x > app.right + fish.half[0]:
            self.clear()

    def goal(self, fish):
        """Where the invader wants to be, and how fast."""
        return getattr(self, "to_" + self.phase, self.to_roam)(fish)

    def to_enter(self, fish):
        fish.mode = "act"
        return ((self.app.left + self.app.right) / 2, fish.y), 2.6

    def to_leave(self, fish):
        fish.mode = "act"
        way = 1 if fish.x > (self.app.left + self.app.right) / 2 else -1
        edge = self.app.right if way > 0 else self.app.left
        return (edge + way * fish.half[0] * 2, fish.y), 6.5 if self.beaten else 2.6

    def to_gloat(self, fish):
        fish.mode = "flare"
        return (fish.x, fish.y), 0.0

    def to_roam(self, fish):
        app = self.app
        prey = self.prey()
        if prey:
            fish.mode = "chase"
            fish.chase_way = 1 if prey.x > fish.x else -1
            mx, my = fish.mouth_offset(fish.chase_way)
            return (prey.x - mx, prey.y - my), 5.0
        if self.spot is None or math.dist(self.spot, (fish.x, fish.y)) < 40:
            self.spot = social.clamp(fish, random.uniform(app.left, app.right), random.uniform(app.top + 60, app.bottom - 80))
        near = min(app.fishes, key=lambda f: math.dist((f.x, f.y), (fish.x, fish.y)), default=None)
        if near and social.near(fish, near, 1.4) and self.clock % 9 < 2.5:          # it shows off its gills
            fish.mode = "flare"
            social.face(fish, near.x)
            return (fish.x, fish.y), 0.0
        fish.mode = "act"
        return self.spot, 2.4

    # ------------------------------------------------------------ making trouble
    def prey(self):
        """A plain pellet you dropped: it is no thief of buff food, or of the auto feeder's."""
        if self.phase != "stay" or self.clock < self.snatch_at:
            return None
        loose = [p for p in self.app.pellets if p.food == g.PELLET and not p.auto]
        return min(loose, key=lambda p: math.dist((p.x, p.y), (self.fish.x, self.fish.y)), default=None)

    def snatch(self):
        prey, fish = self.prey(), self.fish
        if prey and math.dist(fish.mouth_point(), (prey.x, prey.y)) < max(18, 16 * fish.scale):
            self.snatch_at = self.clock + SNATCH
            self.app.take_pellet(prey)
            self.app.bubbles.puff(fish.mouth_point, 3, gap=5)
            self.app.say("Mine!", 2, fish)

    def scare(self, now):
        """Now and then one of yours that it comes near to hides."""
        if self.clock < self.scare_at:
            return
        close = [f for f in self.app.fishes if social.free(f, now) and social.near(f, self.fish, 1.6)]
        if close:
            self.scare_at = self.clock + SCARE
            one = random.choice(close)
            if one.pet.nature == "Feisty":
                social.glare(one, self.fish, now)
            elif not decor.hide(one, now, 8, 4.0):
                social.flee(one, self.fish, now)

    # ------------------------------------------------------------ sending one of yours
    def open(self):
        """Could one more of yours face it now?"""
        return bool(self.fish and not self.fight and self.phase in ("prowl", "gloat", "stay") and self.foe["faced"] < invasion.TRIES)

    def swimmer(self, pet):
        return next((f for f in self.app.fishes if f.pet is pet), None)

    def why_not(self, pet, now):
        fish = self.swimmer(pet)
        return (invasion.why_not(self.app.game, pet, now) or ("not in the tank" if not fish else
                "busy" if fish.dragging or fish.errand and fish.errand[0] in BUSY or fish.mode == "enter" else ""))

    def chosen(self, fish, now):
        """You clicked one of yours while it is still looking for a fight.  True if that sent it."""
        return self.phase == "prowl" and not self.app.overlay and self.send(fish.pet, now)

    def send(self, pet, now):
        if not self.open() or self.why_not(pet, now):
            return False
        result = invasion.face(self.app.game, pet, self.foe, now)
        if not result:
            return False
        mine, foe, app = self.swimmer(pet), self.fish, self.app
        self.douse()
        self.volunteered = True
        way = 1 if mine.x <= foe.x else -1
        gap = abs(mine.mouth_offset(1)[0]) + abs(foe.mouth_offset(1)[0]) + 14 * min(mine.scale, foe.scale)
        room = gap / 2 + max(mine.half[0], foe.half[0])
        _, y = social.clamp(foe, foe.x, (mine.y + foe.y) / 2)
        _, y = social.clamp(mine, mine.x, y)
        x = min(max((mine.x + foe.x) / 2, app.left + room), app.right - room)
        self.fight = {"pet": pet, "fish": mine, "result": result, "way": way, "x": x, "y": y, "gap": gap, "n": -1, "next": None,
                      "nerve": [100, 100], "start": self.clock}
        mine.calm(now)
        mine.come_out()                                                 # not behind the castle
        self.hold(mine, now)
        self.go("fight")
        if result["aura"]:
            try:
                self.flames = Flames(app, mine, result["aura"]["boost"])
            except (ImportError, OSError, tk.TclError):         # no Pillow: it burns inside only
                self.flames = None
        self.bars = [Sprite(app.root, self.bar(side, 100)) for side in (0, 1)]
        for bar in self.bars:
            bar.canvas.bind("<Button-1>", lambda e: app.overlay and app.drop(e.x_root, e.y_root))
        self.place_bars()
        return True

    def holds(self, fish):
        """Is it in the middle of it?  Then you can't pull it out."""
        return bool(self.fight and self.fight["fish"] is fish)

    def hold(self, fish, now):
        fight = self.fight

        def run(fish, now):
            if self.fight is not fight:
                return None
            fish.mode, fish.chase_way = "flare", fight["way"]
            return self.place(0), 5.0

        fish.run_errand("invader", math.inf, run, urgent=True)
        fight["errand"] = fish.errand

    def place(self, side):
        """Where your fish (0) and the invader (1) belong: nose to nose, bobbing."""
        f = self.fight
        return f["x"] + f["way"] * f["gap"] / 2 * (1 if side else -1), f["y"] + 9 * math.sin(self.clock * 2.4 + side * 1.5)

    def to_fight(self, fish):
        if not self.fight:
            return (fish.x, fish.y), 0.0
        fish.mode, fish.chase_way = "flare", -self.fight["way"]
        return self.place(1), 5.0

    def on_fight(self, now):
        f, app = self.fight, self.app
        mine = f["fish"]
        if mine not in app.fishes:                                      # sold, or put away: it still counts
            self.conclude(now)
            return
        if mine.errand is not f["errand"]:
            self.hold(mine, now)
        self.place_bars()
        if f["next"] is None:                                           # still lining up
            there = all(math.dist(self.place(side), (fish.x, fish.y)) < 45 for side, fish in enumerate((mine, self.fish)))
            if there or self.clock - f["start"] > LINE_UP:
                f["next"] = self.clock + 1.2
                app.play(ARENA, "start")
            return
        if self.clock < f["next"]:
            return
        steps, fire = f["result"]["steps"], f["result"]["aura"]
        if f["n"] + 1 >= len(steps):
            self.conclude(now)
        elif fire and fire["at"] == f["n"] + 1 and "lit" not in f:
            f["lit"], self.burning, f["next"] = True, self.clock, self.clock + POWER_UP
            app.play(ARENA, f"charge_{fire['boost']}")
            app.say(aura.LOOKS[fire["boost"]]["caption"], 2.5, mine)
            app.moment("stardust", mine.x, mine.y)
        else:
            f["n"] += 1
            f["next"] = self.clock + BEAT * random.uniform(.85, 1.1)
            self.blow(*steps[f["n"]], last=f["n"] + 1 == len(steps))

    def blow(self, mine, theirs, who, last):
        f, app = self.fight, self.app
        harm = f["nerve"][1 - who] - (theirs if who == 0 else mine)
        f["nerve"] = [mine, theirs]
        way = f["way"] if who == 0 else -f["way"]
        attacker, other = (f["fish"], self.fish) if who == 0 else (self.fish, f["fish"])
        attacker.vx += 7 * way
        other.vx += (9 if last else 6) * way
        big = last or harm >= 18 or (who == 0 and "lit" in f)
        x, y = attacker.mouth_point()
        name = "royal" if last else "gourmet" if big else "protein"
        app.sparkle(f"bite_{name}", {"royal": 20, "gourmet": 15, "protein": 12}[name], x, y)
        app.bubbles.puff(lambda: (x, y), 3, gap=2, limit=14)
        app.play(ARENA, "last_hit" if last else "big_hit" if big else "hit")
        for side, bar in enumerate(self.bars):
            bar.set_image(self.bar(side, f["nerve"][side]))

    def conclude(self, now, quiet=False):
        """What came of it.  Only here, and only once."""
        f, app, foe = self.fight, self.app, self.foe
        self.fight = None
        for bar in self.bars:
            bar.destroy()
        self.bars = []
        pet, mine, won = f["pet"], f["fish"], f["result"]["won"]
        coins = invasion.settle(app.game, pet, foe, won, now)
        if mine.errand is f["errand"]:
            mine.end_errand(now)
        if quiet:
            return
        self.burning_until = self.clock + (GLOW if won else 0)
        here = mine if mine in app.fishes else None
        if won:
            self.beaten = True
            self.go("leave")
            app.burst("gold", coins, mine.x, mine.y - 30)
            app.moment("stardust", mine.x, mine.y)
            app.play(ARENA, "win")
            app.say(f"{pet.name} drove {foe['name']} away!\n+{coins} coins. It is proud of itself today.", 6, here)
        else:
            self.douse()
            self.go("gloat")
            self.scare_at = self.clock + SCARE
            app.play(ARENA, "slump")
            if here and not decor.hide(here, now, 12, 4.0):
                social.flee(here, self.fish, now, 5.0)
            more = foe["faced"] < invasion.TRIES and invasion.able(app.game, now)
            app.say(f"{pet.name} lost, and is unwell.\nTake it to fish care."
                    + (f"\nClick {foe['name']} to send another." if more else ""), 8, here)
            app.shell.notify(f"{pet.name} lost against an invader", "It is unwell. Right-click it to put it in fish care.")
        app.persist()
        app.refresh_my_fish()

    # ------------------------------------------------------------ what you see of it
    def bar(self, side, left):
        """The nerve one has left, as a picture (so that it is in films and photos)."""
        key = side, round(left)
        if key not in self.bar_art:
            w, h = BAR
            image = self.bar_art[key] = tk.PhotoImage(master=self.app.root, width=w, height=h)
            image.put("#1c1428", to=(0, 0, w, h))
            image.put("#5a4a6e", to=(2, 2, w - 2, h - 2))
            full = round((w - 4) * left / 100)
            if full:
                colour, light = (("#5cc46a", "#a8eda0") if left > 50 else ("#e8c040", "#ffe894") if left > 25 else ("#d8504a", "#ff9a8a")) if side == 0 \
                    else ("#b03060", "#f07a9a")
                image.put(colour, to=(2, 2, 2 + full, h - 2))
                image.put(light, to=(2, 2, 2 + full, 4))
        return self.bar_art[key]

    def place_bars(self):
        for bar, fish in zip(self.bars, (self.fight["fish"], self.fish)):
            bar.move(fish.x, max(self.app.top + 8, fish.y - fish.half[1] - fish.sprite.head - 12))

    def choices(self, now):
        """[(pet, what to expect, can it)], for the menus."""
        out = []
        for fish in self.app.fishes:
            if fish.pet.stage != "baby":
                why = self.why_not(fish.pet, now)
                out.append((fish.pet, why or invasion.in_words(invasion.chance(self.app.game, fish.pet, self.foe, now)), not why))
        return sorted(out, key=lambda row: not row[2])

    def menu(self):
        """Click the invader: who it is, and who could face it."""
        app, foe = self.app, self.foe
        if not foe or not self.fish:
            return
        m = tk.Menu(app.root, tearoff=0)
        look = genes.phenotype(foe["genes"])
        note = lambda text: m.add_command(label=text, state="disabled")
        note(f"{foe['name']}, {'a giant' if look['giant'] else 'an'} invader" + ("  -  it beat you before" if foe["back"] else ""))
        note(f"Drive it away for {invasion.prize(foe)} coins. A fish that loses is unwell.")
        m.add_separator()
        if self.open():
            for pet, words, can in self.choices(time.time()):
                m.add_command(label=f"Send {pet.name}  ({words})", state="normal" if can else "disabled", command=lambda p=pet: self.send(p, time.time()))
        else:
            note("It is on its way" if self.phase in ("enter", "leave") else "They are facing off!" if self.fight else "It has beaten enough of yours. It will get bored.")
        app.pop(m)

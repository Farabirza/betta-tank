"""Good things that drift by: a bottle, a sunken chest, a rare visitor.  Click one for what's inside.

Like trouble (hostile.py), they only happen while you can see the tank, and never in the sandbox.
Missing one costs nothing.
"""
import math
import os
import random

import game as g
import genes
import paths
from fish import load_frames
from sprite import Sprite

GAP = (10 * 60, 20 * 60)        # seconds of tank you can see between surprises
FIRST = (90, 150)               # but the very first, always a chest, is there soon
OPEN_FOR = 1.6                  # how long an opened one stays to be seen
CHEST_STAY = 90.0               # a chest sinks and waits; the others swim across and away
PACE = {"bottle": 1.0, "visitor": 2.2}       # pixels a tick across the screen
TICK = 0.04
HELLO = {"bottle": "A bottle is drifting by!\nClick it to open it.",
         "chest": "Something is sinking...\na treasure chest! Click it.",
         "visitor": "A rare visitor is passing through!\nClick it to say hello."}
FRAMES = 12
ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")


class Surprises:
    def __init__(self, app):
        self.app = app
        self.thing = None               # the sprite on screen
        self.guest = None               # a visitor whose pictures are still being painted
        self.opened = None              # the one just clicked, showing what was inside
        self.again()

    def again(self):
        """The first wait, in a new tank or after starting the game."""
        self.wait = random.uniform(*FIRST) if self.new_here() else random.uniform(*GAP) / 2

    def new_here(self):
        return not self.app.game.step_done("surprise")

    def sprites(self):
        return [s for s in (self.thing, self.opened) if s]

    def clear(self):
        if self.thing:
            self.thing.destroy()
        self.thing = self.guest = None
        self.put_away()

    def put_away(self):
        if self.opened:
            self.opened.destroy()
        self.opened = None

    def tick(self, now):
        """Once a tick, while the tank is on show."""
        app = self.app
        if not app.game.surprises or app.game.sandbox:
            self.clear()
            return
        if self.opened:
            self.opened.age += TICK
            if self.opened.age > OPEN_FOR:
                self.put_away()
        if self.thing:
            self.move()
            return
        if app.overlay:
            return
        if self.guest:
            self.arrive()
            return
        self.wait -= TICK * app.game.boon("surprise")
        if self.wait <= 0:
            self.start("chest" if self.new_here() else random.choice(list(g.SURPRISES)))

    def start(self, kind):
        self.clear()
        self.wait = random.uniform(*GAP)
        if kind == "visitor":
            self.guest = self.stranger()
            self.arrive()
            return
        app = self.app
        thing = Sprite(app.root, app.picture(ITEMS, kind + ".png"))
        if kind == "bottle":
            y = app.top + random.uniform(120, 260)
            self.show(thing, kind, y)
        else:
            thing.kind, thing.age, thing.base = kind, 0.0, 0.0
            thing.move(random.randint(app.left + 100, app.right - 100), app.top + 40)
            self.put(thing)

    def stranger(self):
        """A fish with a rare pattern."""
        while True:
            genome = genes.random_fish(random.choice(list(g.FISH)))
            if genes.RARITY[genes.phenotype(genome)["pattern"]] <= 5:
                return g.Pet(g.BRED, "", genome=genome, xp=g.STAGES[-1][1])

    def arrive(self):
        """The visitor comes in once its colours are painted."""
        app, pet = self.app, self.guest
        art = app.art_for(pet)
        if not art.startswith("painted") and pet.painted not in app.unpainted:
            return
        self.guest = None
        frames, _, _ = load_frames(app.root, os.path.join(paths.art_dir(art), "adult"),
                                   app.meta[art]["adult"]["mouth"], app.game.size)
        thing = Sprite(app.root, frames["swim"][1][0])
        thing.pet, thing.frames = pet, frames
        self.show(thing, "visitor", app.top + (app.bottom - app.top) * random.uniform(0.3, 0.6))

    def show(self, thing, kind, y):
        """Start just off one side of the screen, heading for the other."""
        app = self.app
        thing.kind, thing.age, thing.base = kind, 0.0, y
        thing.way = random.choice((1, -1))
        half = thing.size[0] / 2
        thing.move(app.left - half if thing.way > 0 else app.right + half, y)
        self.put(thing)

    def put(self, thing):
        app = self.app
        thing.canvas.bind("<Button-1>", self.click)
        thing.canvas.bind("<Button-3>", lambda e: app.right_click())
        self.thing = thing
        app.say(HELLO[thing.kind], 6)

    def move(self):
        app, thing = self.app, self.thing
        thing.age += TICK
        if thing.kind == "chest":
            thing.set_image(self.frame("chest", thing.age))
            floor = app.floor(thing)
            thing.move(thing.x, min(thing.y + 2.0, floor))
            if thing.age > CHEST_STAY:
                self.clear()
            return
        x = thing.x + thing.way * PACE[thing.kind]
        if thing.kind == "visitor":
            thing.set_image(thing.frames["swim"][thing.way][app.ticks // 3 % 16])
        else:
            thing.set_image(self.frame("bottle", thing.age))
        thing.move(x, thing.base + math.sin(thing.age * 2) * 10)
        gone = x > app.right + thing.size[0] if thing.way > 0 else x < app.left - thing.size[0]
        if gone:
            self.clear()

    def frame(self, kind, age):
        """A bottle rocks in the current; a glint runs over a chest now and then."""
        n = int(age * 8) % FRAMES if kind == "bottle" else min(int(age * 12) % 36, FRAMES - 1)
        return self.app.picture(ITEMS, f"{kind}_{n}.png")

    def show_open(self, kind, x, y):
        """Leave it there a moment, open, standing where it stood."""
        shown = Sprite(self.app.root, self.app.picture(ITEMS, kind + "_open.png"))
        shown.age = 0.0
        closed = self.app.picture(ITEMS, kind + ".png")
        shown.move(x, y + (closed.height() - shown.size[1]) / 2)
        self.opened = shown

    def click(self, event=None):
        app, thing = self.app, self.thing
        if not thing:
            return
        if event is not None and app.overlay:
            app.drop(event.x_root, event.y_root)
            return
        coins, treat = app.game.open_surprise(thing.kind)
        x, y, kind = thing.x, thing.y, thing.kind
        self.clear()
        if kind != "visitor":
            self.show_open(kind, x, y)
        app.bubbles.puff(lambda: (x + random.uniform(-20, 20), y), 4, gap=2, limit=14)
        if treat:
            text = f"{g.CHEST_PIECES} x {g.TREATS[treat][0].lower()} inside!\nPick it under Food."
        else:
            app.burst("gold", coins, x, y)
            app.chime("gold")
            text = {"bottle": f"A message in the bottle...\nand {coins} coins!",
                    "chest": f"Treasure! {coins} coins.",
                    "visitor": f"The visitor left you {coins} coins."}[kind]
        app.persist()
        app.say(text, 5)

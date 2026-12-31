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
OPEN_FOR = 1.9                  # how long an opened one stays to be seen
OUT_FOR = 1.3                   # and a bottle, until you see the letter
SHAKE = 0.6                     # a chest rattles before it springs open
TWIRL, DART = 1.1, 1.1          # a visitor loops for joy, and then darts off, faster and faster
FETCH_LAST = 40.0               # a collector with Fetcher sets out for a chest this long before it is gone
FETCH_EDGE = 0.15               # and catches a bottle this near the far side, as a share of the screen
CHEST_STAY = 90.0               # a chest sinks and waits; the others swim across and away
PACE = {"bottle": 1.0, "visitor": 2.2}       # pixels a tick across the screen
TICK = 0.04
HELLO = {"bottle": "A bottle is drifting by!\nClick it to open it.",
         "chest": "Something is sinking...\na treasure chest! Click it.",
         "visitor": "A rare visitor is passing through!\nClick it to say hello."}
FRAMES = 12
ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")
LETTERS = os.path.join(paths.BUNDLE, "sprites", "letters")


class Surprises:
    def __init__(self, app):
        self.app = app
        self.thing = None               # the sprite on screen
        self.guest = None               # a visitor whose pictures are still being painted
        self.opened = None              # the one just clicked, showing what was inside
        self.prize = None               # food that rises out of it
        self.again()

    def again(self):
        """The first wait, in a new tank or after starting the game."""
        self.wait = random.uniform(*FIRST) if self.new_here() else random.uniform(*GAP) / 2

    def new_here(self):
        return not self.app.game.step_done("surprise")

    def sprites(self):
        return [s for s in (self.thing, self.opened, self.prize) if s]

    def clear(self):
        if self.thing:
            self.thing.destroy()
        self.thing = self.guest = None
        self.put_away()

    def put_away(self):
        for shown in (self.opened, self.prize):
            if shown:
                shown.destroy()
        self.opened = self.prize = None

    def tick(self, now):
        """Once a tick, while the tank is on show."""
        app = self.app
        if not app.game.surprises or app.game.sandbox:
            self.clear()
            return
        if self.opened:
            self.opened.age += TICK
            self.opened.play(self.opened)
        if self.thing:
            self.move()
            return
        if app.overlay or app.focus:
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

    def fetcher(self):
        """The collector that gets what you are about to miss, or None.  The very first chest is yours."""
        app = self.app
        if "fetcher" not in app.game.owned or app.overlay or self.new_here():
            return None
        return next((h for h in app.helpers.values() if not h.held and not h.sinking), None)

    def job(self):
        """Where that one should run to: under a chest that will not wait much longer, or None."""
        thing = self.thing
        late = thing and thing.kind == "chest" and thing.age > CHEST_STAY - FETCH_LAST
        return thing.x if late and self.fetcher() else None

    def move(self):
        app, thing = self.app, self.thing
        thing.age += TICK
        if thing.kind == "chest":
            thing.set_image(self.frame("chest", thing.age))
            floor = app.floor(thing)
            thing.move(thing.x, min(thing.y + 2.0, floor))
            by = self.fetcher() if thing.age > CHEST_STAY - FETCH_LAST else None
            if by and (thing.age > CHEST_STAY or (abs(by.x - thing.x) < 40 and thing.y >= floor - 1)):
                self.click(by=by)
            elif thing.age > CHEST_STAY:
                self.clear()
            return
        x = thing.x + thing.way * PACE[thing.kind]
        if thing.kind == "visitor":
            thing.set_image(thing.frames["swim"][thing.way][app.ticks // 3 % 16])
        else:
            thing.set_image(self.frame("bottle", thing.age))
        thing.move(x, thing.base + math.sin(thing.age * 2) * 10)
        ahead = app.right - x if thing.way > 0 else x - app.left
        if thing.kind == "bottle" and ahead < (app.right - app.left) * FETCH_EDGE:
            by = self.fetcher()
            if by:
                self.click(by=by)
                return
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
        shown.age, shown.play, shown.letter = 0.0, self.stand_open, None
        closed = self.app.picture(ITEMS, kind + ".png")
        shown.move(x, y + (closed.height() - shown.size[1]) / 2)
        self.opened = shown

    def click(self, event=None, by=None):
        """You opened it, or `by`, your collector, got it for you."""
        app, thing = self.app, self.thing
        if not thing:
            return
        if event is not None and app.overlay:
            app.drop(event.x_root, event.y_root)
            return
        bottle = thing.kind == "bottle"                                # yours from now on, whatever you see of it
        gift = app.game.open_bottle(not by) if bottle else app.game.open_surprise(thing.kind, not by)
        thing.by = g.HELPERS[by.look].lower() if by else None
        if by:
            app.bubbles.puff(lambda: (by.x, by.y - 10), 3, gap=2, limit=14)
        app.persist()
        self.put_away()
        self.thing = None
        thing.gift = gift
        thing.age, thing.base = 0.0, (thing.x, thing.y)
        if bottle:
            thing.destroy()
            self.show_open("bottle", thing.x, thing.y)
            if by:                                  # no window pops up by itself: the letter waits in the book
                coins, food = gift["coins"], gift["food"]
                got = ([f"{coins} coins"] if coins else []) + (
                    [f"{gift['pieces']} x {({**g.TREATS, **g.SNACKS})[food][0].lower()}"] if food else [])
                app.chime("gold")
                app.say(f"Your {thing.by} caught a bottle!" + (f"\nIt held {' and '.join(got)}." if got else "")
                        + "\nThe letter is under Collection > Letters.", 6)
                return
            self.opened.letter = gift
            self.prize = Sprite(app.root, app.picture(LETTERS, "rolled.png"))          # it comes out, and then it unrolls
            self.prize.move(thing.x, thing.y)
            app.bubbles.puff(lambda: (thing.x + random.uniform(-20, 20), thing.y), 4, gap=2, limit=14)
            app.chime("gold")
            app.say("There is a letter in it!", 3)
            return
        thing.canvas.bind("<Button-1>", lambda e: app.overlay and app.drop(e.x_root, e.y_root))
        self.opened = thing
        if thing.kind == "chest":
            thing.play = self.rattle
            app.bubbles.puff(lambda: (thing.x, thing.y), 3, gap=4, limit=14)
        else:
            thing.play = self.twirl
            app.moment("stardust", thing.x, thing.y)
            self.reveal(thing)

    def stand_open(self, shown):
        if self.prize:                                  # up out of the chest, slower and slower
            rise = 1 - (1 - min(1.0, shown.age / 1.2)) ** 3
            self.prize.move(shown.x, shown.y - 20 - 85 * rise)
        if shown.age > (OUT_FOR if shown.letter else OPEN_FOR):
            self.put_away()
            if shown.letter:
                self.app.show_letter(shown.letter["key"], shown.letter)

    def rattle(self, chest):
        """It shakes harder and harder, and then the lid flies up."""
        x, y = chest.base
        if chest.age < SHAKE:
            hard = chest.age / SHAKE
            way = 1 if self.app.ticks % 2 else -1
            chest.move(x + way * (1 + 5 * hard), y - abs(math.sin(chest.age * 18)) * 7 * hard)
            return
        self.put_away()
        self.show_open("chest", x, y)
        treat = chest.gift[1]
        floor = y + self.app.picture(ITEMS, "chest.png").height() / 2
        name = "wonder" if treat else "treasure"
        self.app.moment(name, x, floor - self.app.picture(ITEMS, name + "_0.png").height() / 2)
        if treat:
            self.prize = Sprite(self.app.root, self.app.picture(ITEMS, treat + ".png").zoom(2))
            self.prize.move(x, y - 20)
        self.reveal(chest)

    def twirl(self, fish):
        """A loop for joy, and off it goes, leaving a trail of stars."""
        app, (x, y) = self.app, fish.base
        if fish.age < TWIRL:
            turn = math.tau * fish.age / TWIRL
            way = fish.way if math.cos(turn) >= 0 else -fish.way
            fish.move(x + fish.way * math.sin(turn) * 70, y - (1 - math.cos(turn)) * 38)
        else:
            way, gone = fish.way, fish.age - TWIRL
            fish.move(fish.x + way * (PACE["visitor"] + 26 * min(1.0, gone / DART)), fish.y - 1.2)
            if app.ticks % 3 == 0:
                app.moment("glimmer", fish.x - way * fish.size[0] * .4, fish.y)
        fish.set_image(fish.frames["swim"][way][app.ticks % 16])
        if fish.x > app.right + fish.size[0] or fish.x < app.left - fish.size[0]:
            self.put_away()

    def reveal(self, thing):
        """Tell what was inside, with a burst and a chime."""
        app, kind, (coins, treat), (x, y) = self.app, thing.kind, thing.gift, thing.base
        app.bubbles.puff(lambda: (x + random.uniform(-20, 20), y), 4, gap=2, limit=14)
        if treat:
            text = f"{g.CHEST_PIECES} x {g.TREATS[treat][0].lower()} inside!\n" + (f"{g.TREATS[treat][3]}.\n".capitalize() if treat in g.FOUND else "") + "Pick it under Food."
        else:
            app.burst("gold", coins, x, y)
            text = {"chest": f"Treasure! {coins} coins.",
                    "visitor": f"The visitor left you {coins} coins."}[kind]
        app.chime({"chest": "treasure", "visitor": "visitor"}[kind])
        if thing.by:
            text = f"Your {thing.by} opened a chest!\n{text}"
        app.say(text, 5)

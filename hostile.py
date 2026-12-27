"""Trouble in the tank: a crab that steals coins off the floor, and algae that makes the water murky.

The raid and the algae only run while you can see the tank, and never in the sandbox.  Nothing here
can hurt a fish for good: a raid costs the coins on the floor, and murk only makes fish hungry sooner.
"""
import math
import os
import random

import game as g
import paths
import social
from sprite import Sprite

CRAB_PACE, CRAB_RUN = 2.2, 6.5          # pixels a tick when raiding, and when running away
CRAB_STAY = 45.0                        # seconds it hangs about with nothing to steal
CRAB_GREED = 3                          # coins it takes before it heads home
BOUNTY = 5                              # for shooing it yourself
RAID_GAP = (15 * 60, 35 * 60)           # seconds of tank you can see between raids
ALGAE_GAP = (6 * 60, 12 * 60)           # and between new patches
MAX_ALGAE = 5
NIBBLE = 100                            # work a snail or hermit crab needs to clear a patch (about five seconds)
TICK = 0.04
ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")


class Hostile:
    def __init__(self, app):
        self.app = app
        self.crab = None
        self.algae = []
        self.raid_in = random.uniform(*RAID_GAP) / 2
        self.algae_in = random.uniform(*ALGAE_GAP) / 2
        self.stay = 0.0

    # ------------------------------------------------------------ bookkeeping
    def sprites(self):
        return ([self.crab] if self.crab else []) + self.algae

    def clear(self):
        """Everything goes away; a crab that was holding coins gives them back."""
        if self.crab:
            self.refund()
            self.crab.destroy()
            self.crab = None
        for patch in self.algae:
            patch.destroy()
        self.algae = []
        self.app.game.murk = 0

    def refund(self):
        if self.crab and self.crab.loot:
            self.app.game.coins += sum(self.crab.loot)
            self.crab.loot = []

    def tick(self, now):
        """Once a tick, while the tank is on show."""
        app = self.app
        if not app.game.hostile or app.game.sandbox:
            if self.crab or self.algae:
                self.clear()
            return
        if not app.overlay:
            self.raid_in -= TICK
            self.algae_in -= TICK * app.game.boon("algae")
        if self.crab:
            self.move_crab(now)
        elif self.raid_in <= 0 and app.fishes:
            self.start_raid()
        if self.algae_in <= 0 and len(self.algae) < MAX_ALGAE:
            self.grow_algae()
        for patch in self.algae:
            patch.set_image(self.app.picture(ITEMS, f"algae_{app.ticks // 4 % 16}.png"))
        app.game.murk = len(self.algae)

    # ------------------------------------------------------------ the crab
    def start_raid(self):
        app = self.app
        self.raid_in = random.uniform(*RAID_GAP)
        side = random.choice((-1, 1))
        crab = Sprite(app.root, app.picture(ITEMS, "crab_0.png"))
        crab.mode, crab.loot, crab.pause, crab.goal, crab.defender, crab.stride = "raid", [], 0, None, None, 0
        crab.move(app.left - 50 if side < 0 else app.right + 50, app.floor(crab))
        crab.canvas.bind("<Button-1>", self.click)
        crab.canvas.bind("<Button-3>", lambda e: app.right_click())
        self.crab, self.stay = crab, CRAB_STAY
        app.say("A crab is sneaking in!\nClick it to shoo it away.", 5)

    def click(self, event):
        if self.app.overlay:
            self.app.drop(event.x_root, event.y_root)
        else:
            self.scare(bounty=True)

    def scare(self, bounty=False):
        """It drops what it stole (you get it back) and runs for the nearest edge."""
        crab, app = self.crab, self.app
        if not crab or crab.mode == "flee":
            return
        back = sum(crab.loot)
        self.refund()
        got = back + (BOUNTY if bounty else 0)
        app.game.coins += BOUNTY if bounty else 0
        if bounty:                              # you shooed it yourself
            app.game.progress_quest("crab")
        crab.mode, crab.goal = "flee", self.edge()
        if got and not app.hidden:
            app.burst("silver" if got > 1 else "bronze", got, crab.x, crab.y - 20)
        app.say(f"Shooed! You got {got} coins." if got else "Shooed!", 3)
        app.bubbles.puff(lambda: (crab.x, crab.y - 10), 3, size=1, gap=2, limit=14)

    def edge(self):
        app, crab = self.app, self.crab
        return app.left - 90 if crab.x - app.left < app.right - crab.x else app.right + 90

    def move_crab(self, now):
        app, crab = self.app, self.crab
        if crab.pause:
            crab.pause -= 1
            return
        landed = [c for c in app.coins if c.y >= app.floor(c) - 1]
        if crab.mode == "raid":
            self.stay -= TICK
            if landed and len(crab.loot) < CRAB_GREED:
                crab.goal = min(landed, key=lambda c: abs(c.x - crab.x)).x
            elif len(crab.loot) >= CRAB_GREED or self.stay <= 0:
                crab.mode, crab.goal = "leave", self.edge()
            elif crab.goal is None or abs(crab.goal - crab.x) < 6:
                crab.goal = random.randint(app.left + 80, app.right - 80)     # scuttling about
            self.defend(now)
        speed = CRAB_RUN if crab.mode == "flee" else CRAB_PACE
        step = max(-speed, min(speed, crab.goal - crab.x))
        crab.facing = 1 if step > 0 else -1
        if step:
            crab.stride += 1                      # one of 16 pictures for every two ticks it walks
            crab.set_image(app.picture(ITEMS, f"crab_{crab.stride // 2 % 16}.png"))
        crab.move(crab.x + step, app.floor(crab))
        if crab.mode == "raid":
            for coin in landed:
                if abs(coin.x - crab.x) < 26 and len(crab.loot) < CRAB_GREED:
                    app.coins.remove(coin)
                    crab.loot.append(coin.value)
                    coin.destroy()
                    crab.pause = 12
                    app.bubbles.puff(lambda: (crab.x, crab.y - 15), 1, gap=1, limit=14)
        if abs(crab.goal - crab.x) < 4 and crab.mode in ("leave", "flee"):
            lost = sum(crab.loot)
            crab.destroy()
            self.crab = None
            if lost:
                app.say(f"The crab got away with {lost} coins!", 4)

    # ------------------------------------------------------------ fish that stand up to it
    def defend(self, now):
        """Now and then a healthy, bold fish charges at the crab, and a good scare sends it off."""
        app, crab = self.app, self.crab
        if app.ticks % 25 or (crab.defender and crab.defender in app.fishes and crab.defender.errand):
            return
        able = [f for f in app.fishes if f.pet.stage != "baby" and social.free(f, now)
                and social.trait(f, "flare") and f.pet.hunger < g.PECKISH]
        if not able:
            return
        fish = min(able, key=lambda f: abs(f.x - crab.x))
        if random.random() > 0.4 * social.trait(fish, "guard"):
            return
        crab.defender = fish
        hostile = self

        def run(f, now):
            c = hostile.crab
            if not c or c.mode == "flee" or not social.present(f):
                return None
            f.mode = "flare"
            social.face(f, c.x)
            if math.hypot(f.x - c.x, f.y - c.y) < f.half[0] + 40:
                hostile.scare()
                return None
            return (c.x, min(c.y - 10, app.bottom - f.half[1])), 4.0

        fish.run_errand("defend", now + 25, run)
        app.say("Get out of my tank!", 3, fish)

    # ------------------------------------------------------------ algae
    def grow_algae(self):
        app = self.app
        self.algae_in = random.uniform(*ALGAE_GAP)
        patch = Sprite(app.root, app.picture(ITEMS, "algae_0.png"))
        patch.bites = 0
        patch.canvas.bind("<Button-1>", lambda e, p=patch: self.wipe(p, e))
        patch.canvas.bind("<Button-3>", lambda e: app.right_click())
        taken = [p.x for p in self.algae]
        x = max(range(app.left + 60, app.right - 60, 40), key=lambda c: min([abs(c - t) for t in taken] or [999]) + random.random() * 80)
        patch.move(x, app.floor(patch))
        self.algae.append(patch)
        if len(self.algae) == 1:
            app.say("Algae is growing on the floor!\nClick it to wipe it off. Your coin collectors eat it too.", 5)
        elif len(self.algae) == 3:
            app.say("The water is getting murky:\nfish get hungry sooner.", 5)

    def wipe(self, patch, event=None):
        if event is not None and self.app.overlay:
            self.app.drop(event.x_root, event.y_root)
            return
        if patch in self.algae:
            if event is not None:               # wiped by you, not grazed by a collector
                self.app.game.progress_quest("algae")
            self.algae.remove(patch)
            x, y = patch.x, patch.y
            patch.destroy()
            self.app.bubbles.puff(lambda: (x + random.uniform(-15, 15), y - 20), 4, gap=2, limit=14)
            self.app.game.murk = len(self.algae)

    def graze(self, helper):
        """A snail or hermit crab beside a patch eats it, a little each time it is called."""
        for patch in self.algae:
            if abs(patch.x - helper.x) < 24:
                patch.bites += 3
                if patch.bites >= NIBBLE:
                    self.wipe(patch)
                return

"""Trouble in the tank: a crab that steals coins off the floor, and algae that makes the water murky.

The raid and the algae only run while you can see the tank, and never in the sandbox.  Nothing here
can hurt a fish for good: a crab only holds on to coins until it is chased off, and murk only makes fish hungry sooner.
"""
import math
import os
import random

import game as g
import paths
import social
from sprite import Sprite

CRAB_PACE, CRAB_RUN = 2.2, 6.5          # pixels a tick when raiding, and when running away
GUARD_WAIT, GUARD_PACE = 6.0, 4.5       # seconds before one goes for it, and pixels a tick when it does
FLINCH, STAND_REST = 50, 45.0           # ticks it cowers from a flaring fish, and seconds between those
CRAB_GREED = 3                          # coins it can carry
BOUNTY = 5                              # for shooing it yourself
RAID_GAP = (15 * 60, 35 * 60)           # seconds of tank you can see between raids
ALGAE_GAP = (6 * 60, 12 * 60)           # and between new patches
MAX_ALGAE = 5
NIBBLE = 100                            # work your collector needs to harvest a patch (about five seconds)
TICK = 0.04
ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")


class Hostile:
    def __init__(self, app):
        self.app = app
        self.crab = None
        self.algae = []
        self.raid_in = random.uniform(*RAID_GAP) / 2
        self.algae_in = random.uniform(*ALGAE_GAP) / 2
        self.stay = 0.0                 # how long the crab has been here
        self.stand_at = 0.0             # when a fish may stand up to it again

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
        if not app.overlay and not app.focus:
            if not self.crab:                       # it stays until it is chased off: no second one meanwhile
                self.raid_in -= TICK
            self.algae_in -= TICK * app.game.boon("algae")
        if self.crab:
            self.move_crab(now)
        elif self.raid_in <= 0 and not app.focus and app.fishes and not app.invasion.foe:       # one trouble at a time
            self.start_raid()
        if self.algae_in <= 0 and not app.focus and len(self.algae) < MAX_ALGAE:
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
        self.crab, self.stay, self.stand_at = crab, 0.0, 0.0
        app.say("A mud crab is sneaking in!\n" + ("Click it, or leave it to your collector." if self.guards()
                                               else "It won't leave until you click it."), 5)

    def click(self, event):
        if self.app.overlay:
            self.app.drop(event.x_root, event.y_root)
        else:
            self.scare(bounty=True)

    def guards(self):
        """Your collector, if it has learnt to chase the crab."""
        return list(self.app.helpers.values()) if "guard" in self.app.game.owned else []

    def chaser(self):
        """The one of them that goes for the wild crab now, or None."""
        if not self.crab or self.crab.mode != "raid" or self.stay < GUARD_WAIT:
            return None
        able = [h for h in self.guards() if not h.held and not h.sinking]
        return min(able, key=lambda h: abs(h.x - self.crab.x), default=None)

    def chase(self, helper):
        """Every tick for that one: it runs at the wild crab and sends it off."""
        if abs(helper.x - self.crab.x) < 45:
            self.scare(by=helper)

    def scare(self, bounty=False, by=None):
        """It drops what it stole (you get it back) and runs for the nearest edge."""
        crab, app = self.crab, self.app
        if not crab or crab.mode == "flee":
            return
        back = sum(crab.loot)
        self.refund()
        reward = BOUNTY if bounty or (by and "bounty" in app.game.owned) else 0
        got = back + reward
        app.game.coins += reward
        if bounty:                              # you shooed it yourself
            app.game.progress_quest("crab")
        crab.mode, crab.goal = "flee", self.edge()
        if got and not app.hidden:
            app.burst("silver" if got > 1 else "bronze", got, crab.x, crab.y - 20)
        who = f"Your {g.HELPERS[by.look].lower()} chased it off!" if by else "Shooed!"
        app.say(f"{who} You got {got} coins." if got else who, 3)
        app.bubbles.puff(lambda: (crab.x, crab.y - 10), 3, size=1, gap=2, limit=14)
        if not app.hidden:
            (app.helper_sound if by else app.play_item)("snd_shoo")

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
            self.stay += TICK
            if landed and len(crab.loot) < CRAB_GREED:
                crab.goal = min(landed, key=lambda c: abs(c.x - crab.x)).x
            elif crab.goal is None or abs(crab.goal - crab.x) < 6:
                crab.goal = random.randint(app.left + 80, app.right - 80)     # scuttling about
            self.defend(now)
        speed = CRAB_RUN if crab.mode == "flee" else CRAB_PACE
        step = max(-speed, min(speed, crab.goal - crab.x))
        crab.facing = 1 if step > 0 else -1
        if step:
            crab.stride += 1                      # one of 16 pictures for every two ticks it walks
            crab.set_image(app.picture_facing(crab.facing, ITEMS, f"crab_{crab.stride // 2 % 16}.png"))
        crab.move(crab.x + step, app.floor(crab))
        if crab.mode == "raid":
            for coin in landed:
                if abs(coin.x - crab.x) < 26 and len(crab.loot) < CRAB_GREED:
                    app.coins.remove(coin)
                    crab.loot.append(coin.value)
                    coin.destroy()
                    crab.pause = 12
                    app.bubbles.puff(lambda: (crab.x, crab.y - 15), 1, gap=1, limit=14)
        if abs(crab.goal - crab.x) < 4 and crab.mode == "flee":
            crab.destroy()
            self.crab = None

    # ------------------------------------------------------------ fish that stand up to it
    def defend(self, now):
        """Now and then a healthy, bold fish flares at the crab.  It cowers for a moment, but it stays."""
        app, crab = self.app, self.crab
        if app.ticks % 25 or now < self.stand_at or (crab.defender and crab.defender in app.fishes and crab.defender.errand):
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
                c.pause = FLINCH
                return None
            return (c.x, min(c.y - 10, app.bottom - f.half[1])), 4.0

        self.stand_at = now + STAND_REST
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
            app.say("Algae is growing on the floor!\nClick it to wipe it off."
                    + ("" if "harvest" in app.game.owned else "\nWith Algae harvesting (Shop) it becomes a wafer."), 5)
        elif len(self.algae) == 3:
            app.say("The water is getting murky:\nfish get hungry sooner.", 5)

    def wipe(self, patch, event=None):
        if event is not None and self.app.overlay:
            self.app.drop(event.x_root, event.y_root)
            return
        if patch in self.algae:
            game = self.app.game
            # wiped by you, or harvested by your collector
            wafers = game.wipe_algae() if event is not None else game.harvest_algae()
            if wafers:
                self.app.moment("glimmer", patch.x, patch.y - 10)
                found = "Two algae wafers" if wafers > 1 else "An algae wafer"
                self.app.say(f"{found}! You have {game.snacks['wafer']}.", 3)
                self.app.persist()
            self.algae.remove(patch)
            x, y = patch.x, patch.y
            patch.destroy()
            if not self.app.hidden:
                (self.app.helper_sound if event is None else self.app.play_item)("snd_wipe")
            self.app.bubbles.puff(lambda: (x + random.uniform(-15, 15), y - 20), 4, gap=2, limit=14)
            self.app.game.murk = len(self.algae)

    def graze(self, helper):
        """A collector that can harvest works at a patch beside it, a little each time it is called."""
        if "harvest" not in self.app.game.owned:
            return
        for patch in self.algae:
            if abs(patch.x - helper.x) < 24:
                patch.bites += 3
                if patch.bites >= NIBBLE:
                    self.wipe(patch)
                return

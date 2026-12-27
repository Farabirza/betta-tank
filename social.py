"""What fish do to each other, and how a new one arrives.  No stats change here (perks are in game.py).

Each behaviour is an errand: a short script a fish follows until it returns None or runs out of time.
A script gets (fish, now) and returns ((x, y), speed), after setting the fish's mode.
"""
import math
import random

import decor
import pairs

NEST_REACH, NEST_DEPTH = 170, 200      # this close to a nest is trespassing
GUARD_RANGE = 600                      # the owner only notices from this close
GUARD_REST, SNATCH_REST, TAG_REST, WAKE_REST = 60.0, 20.0, 20.0, 120.0
TAG_CHANCE, NUDGE_CHANCE = 0.35, 0.06  # share of new swims, for a baby and for anyone
VISIT_CHANCE = 0.2                     # share of new swims that go to a decoration
WIN_CHANCE = 0.5                       # share of face-offs that end with a winner
MEET_LIMIT, WOO_TIME, WOO_LIMIT = 5.0, 4.2, 12.0      # finding each other, dancing, and the longest a pairing may take
HEART_REST = 12.0                      # seconds between the little hearts of a pair that touches
SWIM_REST, SWIM_TIME, FOND = 25.0, 9.0, 0.4      # between a pair's swims together, how long one is, and the bond singles need
COURT_TIME, COURT_LIMIT = 4.0, 12.0    # dancing together, and the longest the baby is held back


# What each personality does differently.  Anything a nature leaves out is as in USUAL.
USUAL = {"speed": 1.0, "food": 1.0,          # swimming and food-chasing speed
         "idle": 1.0, "sleepy": 1.0,         # how long it rests, how often it sleeps
         "flare": True, "wait": 1.0, "calm": 1.0,   # flares at all; stare and cool-off times
         "seek": 0.05,                       # share of swims that go looking for a rival
         "cursor": 0.15,                     # share of swims that visit your cursor
         "nudge": 1.0, "win": 1.0,           # waking sleepers, winning face-offs
         "visit": 1.0,                       # how often it goes to a decoration
         "guard": 1.0, "avoid": False}       # how far it defends a nest; keeps away from others
NATURES = {
    "Feisty": {"wait": 0.3, "calm": 0.3, "seek": 0.3, "win": 3.0, "guard": 1.4},
    "Shy": {"visit": 2.0, "flare": False, "avoid": True, "cursor": 0.0, "speed": 0.9, "nudge": 0.0},
    "Zippy": {"speed": 1.6, "idle": 0.4, "sleepy": 0.5},
    "Lazy": {"speed": 0.65, "idle": 2.2, "sleepy": 3.0, "calm": 2.0, "seek": 0.0},
    "Curious": {"visit": 2.0, "cursor": 0.45, "nudge": 4.0, "idle": 0.7},
    "Greedy": {"food": 1.5, "wait": 1.5},
}
SHY_REACH, SHY_REST = 1.8, 5.0       # how near is too near (in fish widths), and between retreats


def trait(fish, key):
    return NATURES.get(fish.pet.nature, {}).get(key, USUAL[key])


def free(fish, now):
    """Not doing anything that matters more than being sociable."""
    return (not fish.pet.unfit and not fish.dragging and not fish.errand and not fish.rival
            and not fish.flare_until and not fish.app.overlay and fish.mode not in ("sleep", "chase"))


def clamp(fish, x, y):
    app, (hx, hy) = fish.app, fish.half
    return (min(max(x, app.left + hx), app.right - hx),
            min(max(y, app.top + hy + fish.sprite.head), app.bottom - hy))


def near(a, b, share=0.9):
    return math.hypot(a.x - b.x, a.y - b.y) < (a.half[0] + b.half[0]) * share


def face(fish, x):
    if abs(x - fish.x) > 20 * fish.scale:
        fish.chase_way = 1 if x > fish.x else -1


def present(fish):
    return fish in fish.app.fishes and not fish.dragging


# ------------------------------------------------------------ arriving
def enter(fish, now):
    """Dropped in from above the screen, like a fish put into a pond."""
    app, (hx, hy) = fish.app, fish.half
    fish.sprite.move(fish.x, app.top - hy)
    fish.vx, fish.vy = 0.0, 9.0
    depth = min(app.top + random.uniform(250, 420), app.bottom - hy)
    state = {"splashed": False, "trail": 0.0}

    def run(fish, now):
        fish.mode = "enter"
        if fish.y >= depth - 30:
            greet(fish, now)
            return None
        if fish.y > app.top:
            if not state["splashed"]:
                state["splashed"] = True
                app.splash(fish.x)
            if now >= state["trail"]:
                state["trail"] = now + 0.2
                app.bubbles.puff(lambda: (fish.x + random.uniform(-20, 20),
                                          max(fish.y - hy * 0.5, app.top + 24)), 1, limit=14)
        return (fish.x, depth), 4.0

    fish.run_errand("enter", now + 8, run, urgent=True)


def greet(newcomer, now):
    """Everyone who has nothing better to do swims over for a look."""
    newcomer.rival_ready = max(newcomer.rival_ready, now + 20)
    for other in newcomer.app.fishes:
        if other is not newcomer and free(other, now) and not trait(other, "avoid"):
            other.rival_ready = max(other.rival_ready, now + 15)
            inspect(other, newcomer, now)


def welcome_back(fish, now):
    """A bonded fish swims over to your cursor when the tank comes back into view."""
    def run(fish, now):
        px, py = fish.app.root.winfo_pointerxy()
        side = -1 if fish.x < px else 1
        spot = clamp(fish, px + side * 90 * fish.scale, py)
        if math.hypot(spot[0] - fish.x, spot[1] - fish.y) < 40:
            fish.mode = "look"
            face(fish, px)
        else:
            fish.mode = "act"
        return spot, 2.6

    fish.run_errand("welcome", now + 7, run)


def inspect(fish, other, now):
    side = -1 if fish.x < other.x else 1
    offset = random.uniform(-40, 40)

    def run(fish, now):
        if not present(other):
            return None
        gap = (fish.half[0] + other.half[0]) * 0.8
        spot = clamp(fish, other.x + side * gap, other.y + offset)
        if math.hypot(spot[0] - fish.x, spot[1] - fish.y) < 50:
            fish.mode = "look"
            face(fish, other.x)
        else:
            fish.mode = "act"
        return spot, 2.8

    fish.run_errand("inspect", now + 6, run)


# ------------------------------------------------------------ small quarrels
def flee(fish, other, now, seconds=3.0, name="flee"):
    way = 1 if fish.x >= other.x else -1
    rise = 1 if fish.y >= other.y else -1
    spot = clamp(fish, fish.x + way * random.uniform(300, 450), fish.y + rise * random.uniform(60, 200))

    def run(fish, now):
        fish.mode = "act"
        return spot, 3.5

    fish.run_errand(name, now + seconds, run)


def guard(owner, intruder, now):
    """Rush whoever came too close to the nest, and send them off."""
    owner.rest("guard", now, GUARD_REST)
    state = {"until": 0.0}

    def run(fish, now):
        if state["until"]:                         # sent them off: glare a moment longer
            if now >= state["until"]:
                return None
            spot, speed = (fish.x, fish.y), 0.0
        else:
            if not present(intruder):
                return None
            spot, speed = (intruder.x, intruder.y), 4.0
            if near(fish, intruder):
                state["until"] = now + 1.2
                intruder.calm(now)
                flee(intruder, fish, now)
        fish.mode = "flare"
        face(fish, intruder.x)
        return spot, speed

    owner.run_errand("guard", now + 9, run)


def glare(loser, winner, now):
    """It got my food.  A shy one backs away instead."""
    loser.rest("snatch", now, SNATCH_REST)
    if not trait(loser, "flare"):
        flee(loser, winner, now, 2.0, "shy")
        return

    def run(fish, now):
        fish.mode = "flare"
        face(fish, winner.x)
        return (fish.x, fish.y), 0.0

    loser.run_errand("glare", now + 1.2, run, urgent=True)


def settle(winner, loser, now):
    """A face-off with a winner: a short chase, and the loser goes to hide."""
    winner.calm(now)
    loser.calm(now)
    app = loser.app
    spot = clamp(loser, app.left if winner.x > loser.x else app.right, app.bottom)
    start = now

    def hide(fish, now):
        fish.mode = "act"
        return spot, 4.5 if now - start < 3 else 1.0

    def chase(fish, now):
        if not present(loser):
            return None
        fish.mode = "act"
        return (loser.x, loser.y), 4.0

    if not decor.hide(loser, now, 10, 4.5):
        loser.run_errand("hide", now + 10, hide)
    winner.run_errand("chase", now + 2.5, chase)


# ------------------------------------------------------------ ideas a fish gets
def idea(fish, now):
    """Called when a fish picks something new to do.  True if it chose one of these."""
    if not free_to_start(fish, now):
        return False
    app = fish.app
    others = [f for f in app.fishes if f is not fish]
    if fish.pet.stage == "baby" and not trait(fish, "avoid") and fish.ready_for("tag", now) and random.random() < TAG_CHANCE:
        adults = [f for f in others if f.pet.stage == "adult" and not f.pet.unfit]
        if adults:
            tag_along(fish, min(adults, key=lambda f: math.hypot(f.x - fish.x, f.y - fish.y)), now)
            return True
    if random.random() < NUDGE_CHANCE * trait(fish, "nudge"):
        sleepers = [f for f in others if f.mode == "sleep" and not f.errand and f.ready_for("wake", now)]
        if sleepers:
            nudge(fish, random.choice(sleepers), now)
            return True
    if fish.ready_for("visit", now) and random.random() < VISIT_CHANCE * trait(fish, "visit"):
        return decor.visit(fish, now)
    return False


def free_to_start(fish, now):
    """Like free(), for a fish that is just waking up or finishing something."""
    return not (fish.pet.unfit or fish.dragging or fish.errand or fish.rival or fish.app.overlay)


def tag_along(fish, leader, now):
    fish.rest("tag", now, TAG_REST)

    def run(fish, now):
        if not present(leader):
            return None
        fish.mode = "act"
        behind = leader.half[0] + fish.half[0] * 0.6
        return clamp(fish, leader.x - leader.facing * behind, leader.y + fish.half[1] * 0.5), 2.4

    fish.run_errand("tag", now + 12, run)


def nudge(fish, sleeper, now):
    def run(fish, now):
        if not present(sleeper) or sleeper.mode != "sleep":
            return None
        if near(fish, sleeper, 0.6):
            sleeper.rest("wake", now, WAKE_REST)
            fish.app.bubbles.puff(sleeper.mouth_point, 4, gap=3)
            sleeper.mode_until = 0
            flee(sleeper, fish, now)
            return None
        fish.mode = "act"
        return (sleeper.x, sleeper.y), 2.0

    fish.run_errand("nudge", now + 10, run)


def together(a, b):
    """Are these two a pair?"""
    game = a.app.game
    return not game.sandbox and pairs.look(game, a.pet, b.pet)["paired"]


def contacts(app, now):
    """A little heart when the two of a pair touch: one each time they come together."""
    if app.game.sandbox:
        return
    swimming = {f.pet: f for f in app.fishes}
    for pair in pairs.couples(app.game):
        a, b = (swimming.get(p) for p in pair)
        if not a or not b:
            continue
        near = max(abs(a.x - b.x) / (a.half[0] + b.half[0]), abs(a.y - b.y) / (a.half[1] + b.half[1]))
        if near > .95:
            a.touching = b.touching = False
        elif near < .7 and not a.touching:
            a.touching = b.touching = True
            if now >= a.heart_at:
                a.heart_at = b.heart_at = now + HEART_REST
                app.moment("heart", (a.x + b.x) / 2, min(a.y, b.y) - 12)


def swim_along(fish, other, now):
    """Keep to its side for a while, a little behind."""
    side = 1 if fish.y >= other.y else -1

    def run(fish, now):
        if not present(other) or other.mode in ("sleep", "enter", "chase") or other.pet.unfit:
            return None
        fish.mode = "act"
        return clamp(fish, other.x - other.facing * other.half[0] * 0.5, other.y + side * (fish.half[1] + other.half[1]) * 0.55), 2.2

    fish.run_errand("along", now + SWIM_TIME, run)


def seek_company(fish, now):
    """One of a pair joins the other; so do two that are close to becoming one."""
    game = fish.app.game
    if game.sandbox or not game.bonds or not fish.ready_for("along", now) or not free(fish, now) or fish.mode == "nest":
        return
    fish.rest("along", now, SWIM_REST * random.uniform(0.6, 1.4))
    mates = [(pairs.look(game, fish.pet, f.pet)["bond"], n, f) for n, f in enumerate(fish.app.fishes) if f is not fish]
    bond, _, other = max(mates, default=(0, 0, None))
    if bond >= FOND and free(other, now):
        swim_along(fish, other, now)


def mingle(app, now):
    """Things one fish can only notice by looking at the others."""
    for fish in app.fishes:
        seek_company(fish, now)
        if trait(fish, "avoid") and free(fish, now) and fish.ready_for("shy", now):
            other = next((f for f in app.fishes
                          if f is not fish and near(fish, f, SHY_REACH) and not together(fish, f)), None)
            if other:
                fish.rest("shy", now, SHY_REST)
                if not (fish.ready_for("visit", now) and decor.hide(fish, now, 9, 3.0)):
                    flee(fish, other, now, 2.5, "shy")
                fish.rest("visit", now, decor.VISIT_REST)
    nest = app.nest
    if not nest:
        return
    owner = next((f for f in app.fishes if f.pet is nest.owner), None)
    if (not owner or not free(owner, now) or not owner.ready_for("guard", now)
            or math.hypot(owner.x - nest.x, owner.y - app.top) > GUARD_RANGE):
        return
    if trait(owner, "avoid"):               # a shy one leaves its nest to fate
        return
    for other in app.fishes:
        if (other is not owner and not together(owner, other) and other.pet.stage != "baby" and free(other, now) and abs(other.x - nest.x) < NEST_REACH * trait(owner, "guard")
                and other.y - app.top < NEST_DEPTH + other.half[1]):
            guard(owner, other, now)
            return


# ------------------------------------------------------------ courtship
class Wooing:
    """Two fish find each other and dance, closer and closer, until a heart bursts between them, or breaks.
    It is only for show: what came of it is settled, and `then` is called once, whatever happens."""

    def __init__(self, app, fish, won, now, then):
        self.app, self.fish, self.won, self.then = app, fish, won, then
        a, b = fish
        reach = max(f.half[0] for f in fish) * 2
        self.x = min(max((a.x + b.x) / 2, app.left + reach), app.right - reach)
        self.y = min(max((a.y + b.y) / 2, app.top + 170), app.bottom - 170)
        self.start, self.danced, self.heart_at = now, 0.0, 0.0
        left = min(fish, key=lambda f: f.x)
        for one in fish:
            one.calm(now)
            one.run_errand("woo", now + WOO_LIMIT + 1, self.script(math.pi if one is left else 0.0, b if one is a else a), urgent=True)
        self.errands = [f.errand for f in fish]

    def script(self, phase, other):
        def run(fish, now):
            fish.mode = "woo"                                             # it only has eyes for the other
            face(fish, other.x)
            part = min(1.0, (now - self.danced) / (WOO_TIME * .8)) if self.danced else 0.0
            angle = phase + part * part * (3 - 2 * part) * math.tau       # once round each other, then nose to nose
            near = fish.half[0] * (1.5 - .45 * part)
            return clamp(fish, self.x + math.cos(angle) * near, self.y + math.sin(angle) * near * .7), 8.0
        return run

    def update(self, now):
        """True once it is over."""
        if (now - self.start > WOO_LIMIT or self.app.overlay
                or any(not present(f) or f.errand is not e for f, e in zip(self.fish, self.errands))):
            self.end(now)
            return True
        if not self.danced:
            if now - self.start > MEET_LIMIT or all(math.hypot(f.x - self.x, f.y - self.y) < f.half[0] * 1.9 for f in self.fish):
                self.danced = now
            return False
        if now >= self.heart_at:
            self.heart_at = now + .45
            one = random.choice(self.fish)
            self.app.moment("heart", one.x + random.uniform(-15, 15), one.y - one.half[1])
        if now - self.danced < WOO_TIME:
            return False
        self.app.moment("love" if self.won else "heartbreak", self.x, self.y - 45)
        self.end(now)
        return True

    def end(self, now):
        for fish, errand in zip(self.fish, self.errands):
            if fish.errand is errand:
                fish.end_errand(now)
        self.then()


class Courtship:
    """Two parents circle each other under a nest; the baby appears when they are done.
    With no baby, `then` is called instead (spawning in a nest: the eggs are laid)."""

    def __init__(self, app, parents, baby, now, then=None):
        self.app, self.fish, self.baby, self.then = app, parents, baby, then
        self.parents = [f.pet for f in parents]
        a, b = parents
        hy = max(a.half[1], b.half[1])
        if app.nest and app.nest.owner in self.parents:
            x = app.nest.x
        else:
            x = (a.x + b.x) / 2
        self.x = min(max(x, app.left + 200), app.right - 200)
        self.y = app.top + hy + 80
        self.start, self.danced, self.puff_at = now, 0.0, 0.0
        for fish, phase in zip(parents, (0.0, math.pi)):
            fish.calm(now)
            self.circle(fish, phase, now)
        self.errands = [f.errand for f in parents]

    def circle(self, fish, phase, now):
        def run(fish, now):
            angle = (now - self.start) * 2.2 + phase
            fish.mode = "act"
            return clamp(fish, self.x + math.cos(angle) * fish.half[0] * 1.2,
                         self.y + math.sin(angle) * 45), 3.5

        fish.run_errand("court", now + COURT_LIMIT + 1, run, urgent=True)

    def update(self, now):
        """True when it is time for the baby: the dance finished, or something broke it up."""
        if (now - self.start > COURT_LIMIT or self.app.overlay
                or any(f not in self.app.fishes or f.errand is not e
                       for f, e in zip(self.fish, self.errands))):
            return True
        arrived = all(math.hypot(f.x - self.x, f.y - self.y) < f.half[0] * 2 for f in self.fish)
        if not self.danced and (arrived or now - self.start > 6):
            self.danced = now
        if self.danced and now >= self.puff_at:
            self.puff_at = now + 0.7
            builder = next((f for f in self.fish if self.app.can_nest(f)), None)
            if builder:
                if not self.app.nest:                 # build it where they are dancing
                    self.app.nest_at[builder.pet] = self.x
                self.app.blow_nest(builder)
            for fish in self.fish:
                self.app.bubbles.puff(fish.mouth_point, 1, limit=14)
        return bool(self.danced) and now - self.danced >= COURT_TIME

    def end(self, now):
        for fish, errand in zip(self.fish, self.errands):
            fish.rest("guard", now, GUARD_REST)       # no chasing the family off
            if fish.errand is errand:
                fish.end_errand(now)

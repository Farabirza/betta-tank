"""How the living things in the tank use the decorations: fish swim through the arch, hide in the castle and the
plants and peck at the coral; coin collectors climb the stones.  Looks only: what a decoration does is in game.py.

A decoration stands on the desktop, behind every window, so all this only happens while it can be seen.
"""
import math
import random

LEVEL = {"grass": .38, "redplant": .55, "rock": .42, "castle": .36, "driftwood": .3, "amphora": .4, "wreck": .32,
         "lily": .3, "lantern": .5, "island": .4, "stonelamp": .55, "moongate": .42, "goldbetta": .6}      # how high up a fish is in it, of its height
STAY = {"grass": (3, 7), "rock": (0, 0), "castle": (3, 6),
        "driftwood": (0, 0), "amphora": (2, 5), "wreck": (3, 7), "moongate": (0, 0), "stonelamp": (2, 4)}               # seconds it stays behind it; else it stays in front
SOLID = {"grass": (.5, .1), "redplant": (.5, .15), "rock": (.5, .78), "castle": (.4, .36),
         "driftwood": (.5, .62), "amphora": (.4, .5), "wreck": (.45, .3), "lily": (.35, .82), "lantern": (.5, .6), "island": (.5, .45),
         "stonelamp": (.5, .8), "moongate": (.12, .5), "goldbetta": (.5, .85)}      # a place that is never see-through
# the way over the stones for a coin collector: (from the left, up from the ground), as parts of the picture
PATHS = {"rock": ((0, 0), (.065, .16), (.15, .42), (.24, .67), (.35, .815), (.5, .87), (.63, .84), (.745, .74),
                  (.82, .53), (.9, .24), (1, 0)),
         "castle": ((0, 0), (.12, .18), (.185, .4), (.28, .435), (.53, .435), (.64, .4), (.785, .41), (.87, .19), (1, 0))}
TOP = {"rock": (.36, .62), "castle": (.29, .52)}      # where it sits down up there
HANG = {"lily": 0, "lantern": .22, "island": .4}      # where the floating ones hang at first: from the top (0) to the bottom (1)
VISIT_REST = 45.0                      # seconds before the same fish goes again


def base(sprite):
    """Its bottom edge: the ground, for all that stand on it."""
    return sprite.y + sprite.size[1] / 2


def part(sprite, x):
    """How far along the picture x is, 0 to 1 from its left."""
    return (x - sprite.x) / sprite.size[0] + .5


def rise(kind, sprite, x):
    """How high above the ground a collector is at x."""
    at, path = part(sprite, x), PATHS[kind]
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        if x0 <= at < x1:
            return (y0 + (y1 - y0) * (at - x0) / (x1 - x0)) * sprite.size[1]
    return 0.0


def touching(fish, sprite):
    return (abs(fish.x - sprite.x) < (fish.half[0] + sprite.size[0] / 2) * .95
            and abs(fish.y - sprite.y) < (fish.half[1] + sprite.size[1] / 2) * .95)


# ------------------------------------------------------------ fish
def spot(fish, kind, sprite, x):
    """Beside or in a decoration, at the height a fish visits it, inside the tank."""
    app, (hx, hy) = fish.app, fish.half
    return (min(max(x, app.left + hx), app.right - hx),
            min(max(base(sprite) - sprite.size[1] * LEVEL[kind], app.top + hy + fish.sprite.head), app.bottom - hy))


def sides(fish, sprite):
    """(where to go in, where to come out): beside it, on the screen, the near side first; or None."""
    app, reach = fish.app, sprite.size[0] / 2 + fish.half[0]
    found = [x for x in (sprite.x - reach, sprite.x + reach) if app.left + fish.half[0] <= x <= app.right - fish.half[0]]
    found.sort(key=lambda x: abs(x - fish.x))
    return (found[0], found[-1]) if found else None


def visit(fish, now, kind=None):
    """Go and use a decoration.  True if there was one to go to."""
    seen = fish.app.decor_seen()
    if not seen or (kind and kind not in seen):
        return False
    kind = kind or random.choice(list(seen))
    sprite, way = seen[kind], sides(fish, seen[kind])
    if not way:
        return False
    fish.rest("visit", now, VISIT_REST)
    if kind in STAY:
        fish.run_errand("visit", now + 100, through(fish, kind, sprite, *way))
    else:
        fish.run_errand("visit", now + 80, peck(fish, kind, sprite))         # a slow fish needs up to a minute to get there
    return True


def through(fish, kind, sprite, start, end):
    """In at one side, a rest behind it, out at the other."""
    app, stood = fish.app, sprite.x
    todo = {"leg": 0, "until": 0.0}

    def run(fish, now):
        if app.decor.get(kind) is not sprite or sprite.x != stood:       # put away, or moved
            return None
        leg = todo["leg"]
        goal = spot(fish, kind, sprite, (start, stood, stood, end)[leg])
        there = math.hypot(goal[0] - fish.x, goal[1] - fish.y) < 26
        fish.mode = "act"
        if leg:
            fish.go_behind(sprite)
        if leg == 2:
            fish.mode = "look"
            if now >= todo["until"]:
                todo["leg"] = 3
        elif there:
            if leg == 3:
                return None
            todo["leg"] = leg + 1
            if leg == 1:
                todo["until"] = now + random.uniform(*STAY[kind])
                app.stir(kind, 3)
        return goal, (2.6, 2.2, .6, 2.6)[leg]

    return run


def peck(fish, kind, sprite):
    """Nibbles at it from the front, here and there."""
    app, stood = fish.app, sprite.x
    todo = {"x": stood + random.uniform(-.25, .25) * sprite.size[0], "pecks": random.randint(2, 4), "until": 0.0}

    def run(fish, now):
        if app.decor.get(kind) is not sprite or sprite.x != stood or not todo["pecks"]:
            return None
        side = -1 if fish.x < todo["x"] else 1
        goal = spot(fish, kind, sprite, todo["x"] + side * fish.half[0] * .8)
        fish.mode = "act"
        if math.hypot(goal[0] - fish.x, goal[1] - fish.y) < 30:
            fish.mode = "look"
            if abs(todo["x"] - fish.x) > 20 * fish.scale:
                fish.chase_way = 1 if todo["x"] > fish.x else -1
            if not todo["until"]:
                todo["until"] = now + 1.6
                app.stir(kind, 2)
            elif now >= todo["until"]:
                todo.update(x=stood + random.uniform(-.25, .25) * sprite.size[0], pecks=todo["pecks"] - 1, until=0.0)
        return goal, 2.4

    return run


def hide(fish, now, seconds, speed):
    """Flee into the nearest decoration that can hide a fish.  True if there is one."""
    seen = {k: s for k, s in fish.app.decor_seen().items() if STAY.get(k, (0, 0))[1]}
    if not seen:
        return False
    kind = min(seen, key=lambda k: abs(seen[k].x - fish.x))
    sprite, state, start = seen[kind], {"in": False}, now

    def run(fish, now):
        if fish.app.decor.get(kind) is not sprite:
            return None
        fish.mode = "act"
        if state["in"] or touching(fish, sprite):
            if not state["in"]:
                state["in"] = True
                fish.app.stir(kind, 2)
            fish.go_behind(sprite)
        return spot(fish, kind, sprite, sprite.x), speed if now - start < 4 else 1.0

    fish.run_errand("hide", now + seconds, run)
    return True


# ------------------------------------------------------------ coin collectors
def climb(app, helper):
    """Now and then a collector with nothing to do goes up on the stones: sets its way there.  True if so."""
    taken = [h.climb[0] for h in app.helpers.values() if h.climb]
    free = {k: s for k, s in app.decor_seen().items()
            if k in PATHS and k not in taken and not 0 < part(s, helper.x) < 1}
    if not free or random.random() > .5:
        return False
    kind = random.choice(list(free))
    sprite = free[kind]
    helper.climb = kind, sprite, sprite.x
    helper.goal = sprite.x + (random.uniform(*TOP[kind]) - .5) * sprite.size[0]
    return True


def holds(app, helper):
    """Is what it climbs still there, and in sight?"""
    kind, sprite, x = helper.climb
    return app.decor.get(kind) is sprite and sprite.x == x and (app.ticks % 25 != 0 or kind in app.decor_seen())


def crawl(helper, step):
    """(how far it gets sideways, its height above the ground there): slower where it is steep."""
    if not helper.climb:
        return step, 0.0
    kind, sprite, _ = helper.climb
    way = 1 if step > 0 else -1
    slope = abs(rise(kind, sprite, helper.x + 4 * way) - rise(kind, sprite, helper.x)) / 4
    step /= math.hypot(1, slope)
    return step, rise(kind, sprite, helper.x + step)

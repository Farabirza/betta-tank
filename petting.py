"""How a fish answers when you click it, or keep your cursor by it: from a scare to a dance, by how fond it is
of you and by its mood today.  Looks only: what a click earns is in game.py.

Each answer is an errand (see social.py): a script that says where the fish goes until it returns None.
"""
import math
import random

import contest
import game as g

PEACE = 40.0                  # seconds after a click in which it does not flare at your cursor
GLOOMY, CHEERFUL, FIRED = 0, 2, 3      # moods, as in contest.MOODS
# how often it comes to say hello instead of flaring at your cursor, by its hearts (10: all gold)
FRIENDLY = (0, .1, .3, .5, .7, .85, .9, .9, .95, .95, 1)


def state(fish):
    """(its hearts, its mood today); a fish in the sandbox is simply fond of you."""
    game, pet = fish.app.game, fish.pet
    if game.sandbox:
        return g.HEARTS, CHEERFUL
    return pet.hearts, contest.form(game, pet, game.last)[1]


def answer(hearts, mood, hungry=False, feisty=False):
    """The name of what it does: one of ANSWERS."""
    if hungry:
        return "beg"
    if mood == GLOOMY:
        return "nuzzle" if hearts > g.HEARTS else "sulk"      # a best friend can still cheer it up
    if hearts < 2:
        return "bluff" if feisty else "dart"
    if hearts < 4:
        return "nod"
    if hearts <= g.HEARTS:
        return "loop" if mood == FIRED else "nuzzle"
    return "dance" if hearts == 2 * g.HEARTS or mood == FIRED else "loop"


def react(fish, now):
    """You clicked it."""
    if fish.pet.unfit or fish.app.overlay:
        return None
    hearts, mood = state(fish)
    name = answer(hearts, mood, not fish.app.game.sandbox and fish.pet.hunger >= g.HUNGRY, fish.pet.nature == "Feisty")
    perform(fish, name, now)
    return name


def perform(fish, name, now):
    fish.calm(now)
    fish.flare_ready = max(fish.flare_ready, now + PEACE)
    limit, script = ANSWERS[name]
    fish.run_errand("petted", now + limit, script(fish, now, fish.app.root.winfo_pointerxy()))


def greets(fish, now):
    """Your cursor has been beside it for a while: does it say hello, not flare?  True if so."""
    hearts, mood = state(fish)
    odds = FRIENDLY[hearts] - (.3 if mood == GLOOMY else 0) - (.2 if fish.pet.nature == "Feisty" else 0)
    if hearts < 2 * g.HEARTS and random.random() >= odds:
        return False
    perform(fish, "nod" if hearts < 4 else "nuzzle", now)
    return True


# ------------------------------------------------------------ the answers
def place(fish, x, y):
    app, (hx, hy) = fish.app, fish.half
    return (min(max(x, app.left + hx), app.right - hx), min(max(y, app.top + hy + fish.sprite.head), app.bottom - hy))


def beside(fish, at):
    """Where its mouth is just at your cursor, from the side it is on."""
    way = 1 if at[0] >= fish.x else -1
    mx, my = fish.mouth_offset(way)
    return place(fish, at[0] - mx - way * 14 * fish.scale, at[1] - my), way


def hearts_up(fish, name="heart"):
    fish.app.moment(name, fish.x + random.uniform(-12, 12), fish.y - fish.half[1])


def dart(fish, now, at):
    """Startled: off it goes, and looks back from a safe distance."""
    way = -1 if at[0] >= fish.x else 1
    if not fish.app.left + 200 < fish.x + way * 260 < fish.app.right - 200:
        way = -way
    spot = place(fish, fish.x + way * 260, fish.y + random.uniform(-60, 60))
    fish.app.bubbles.puff(fish.tail_point, 3, gap=2)

    def run(fish, t):
        if t - now < 1.3:
            fish.mode = "act"
            return spot, 7.0
        fish.mode, fish.chase_way = "look", 1 if at[0] > fish.x else -1
        return spot, 1.0
    return run


def bluff(fish, now, at):
    """A feisty stranger is not impressed: a very short flare."""
    here = fish.x, fish.y

    def run(fish, t):
        fish.mode = "flare" if t - now < 1.6 else "look"
        fish.face_cursor(at[0])
        return here, .5
    return run


def sulk(fish, now, at):
    """Not in the mood: turns its tail to you and sinks a little."""
    way = -1 if at[0] >= fish.x else 1
    spot = place(fish, fish.x + way * 40, fish.y + 45)

    def run(fish, t):
        fish.mode, fish.chase_way = "look", way
        return spot, .7
    return run


def beg(fish, now, at):
    """Hungry: up and down in front of you, mouth first."""
    def run(fish, t):
        spot, way = beside(fish, at)
        fish.mode, fish.chase_way = "look", way
        return (spot[0], spot[1] + 22 * math.sin((t - now) * 7)), 3.5
    return run


def nod(fish, now, at):
    """Comes for a look, and nods."""
    todo = {"puffed": False}

    def run(fish, t):
        spot, way = beside(fish, at)
        fish.mode, fish.chase_way = "look", way
        if t - now > 1.2 and not todo["puffed"]:
            todo["puffed"] = True
            fish.app.bubbles.puff(fish.mouth_point, 2)
        return (spot[0], spot[1] + (9 * math.sin((t - now) * 6) if t - now > .8 else 0)), 3.0
    return run


def nuzzle(fish, now, at):
    """Rubs along your cursor, there and back, with a little heart."""
    todo = {"leg": 0, "until": now + 1.4}

    def run(fish, t):
        if t >= todo["until"]:
            todo["leg"] += 1
            todo["until"] = t + .9
            if todo["leg"] == 1:
                hearts_up(fish)
        if todo["leg"] > 3:
            return None
        if not todo["leg"]:
            spot, fish.chase_way = beside(fish, at)
            fish.mode = "look"
            return spot, 4.0
        fish.mode = "act"
        way = 1 if todo["leg"] % 2 else -1
        return place(fish, at[0] + way * fish.half[0] * .7, at[1] + fish.half[1] * .5), 4.5
    return run


def rounds(fish, now, at, turns, lap, last):
    """Round and round your cursor; `last` bursts out at the end."""
    start = math.atan2(fish.y - at[1], fish.x - at[0])
    wide, high = fish.half[0] + 34, fish.half[1] + 26
    todo = {"hearts": 0}

    def run(fish, t):
        part = (t - now) / lap
        fish.mode = "act"
        if part >= turns:
            hearts_up(fish, last)
            return None
        if part * 2 >= todo["hearts"] + 1:           # one every half round
            todo["hearts"] += 1
            hearts_up(fish)
        angle = start + math.tau * part + .7         # it always lags a little
        return place(fish, at[0] + wide * math.cos(angle), at[1] + high * math.sin(angle)), 8.0
    return run


def loop(fish, now, at):
    return rounds(fish, now, at, 1, 2.8, "glimmer")


def dance(fish, now, at):
    return rounds(fish, now, at, 2, 2.4, "love")


ANSWERS = {"dart": (2.6, dart), "bluff": (2.6, bluff), "sulk": (3.5, sulk), "beg": (3.0, beg), "nod": (3.0, nod),
           "nuzzle": (6.0, nuzzle), "loop": (4.0, loop), "dance": (6.0, dance)}       # the longest each may take

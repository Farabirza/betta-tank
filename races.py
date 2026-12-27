"""Betta races: six fish, five legs, and agility counts most.  Rules only; raceway.py shows them.

A race is settled and paid at once.  Who swims in the next one at each level is known beforehand, so you
can see what you are in for.
"""
import random

import contest
import genes
import rivals

# (name, stamina to enter, coins for the first three, the rivals' usual stat, the legs of the course)
LEVELS = (("Creek", 25, (60, 35, 20), 19, ("sprint", "hoops", "sprint", "current", "sprint")),
          ("Reef", 30, (160, 90, 45), 40, ("sprint", "current", "hoops", "current", "sprint")),
          ("Ruins", 35, (320, 180, 90), 62, ("hoops", "sprint", "current", "hoops", "sprint")),
          ("Moonlight", 40, (500, 270, 130), 80, ("current", "hoops", "sprint", "hoops", "sprint")))
SWIMMERS = 6
RIVALS_IN = 2
# what each kind of leg asks for
LEGS = {"sprint": {"agility": .8, "strength": .2},
        "hoops": {"agility": .5, "focus": .5},
        "current": {"toughness": .45, "strength": .3, "agility": .25}}
ZIPPY_EDGE, GIANT_DRAG = 4, 3
LEG_TIME = 3.3             # seconds for a fish with nothing to show, less for a good one
LUCK = .06                 # how much a leg varies
BUMP_ODDS, BUMP_TIME = .34, .55      # of hitting a hoop with no focus at all, and the seconds it costs


def shares(level):
    """How much each stat matters over the whole course."""
    course = LEVELS[level][4]
    total = {s: sum(LEGS[leg].get(s, 0) for leg in course) / len(course) for s in contest.STATS}
    return dict(sorted(total.items(), key=lambda kv: -kv[1]))


def swim(entrant, course, rng):
    """(seconds for each leg, whether it hit a hoop there)"""
    form = 1 + contest.CONDITIONS[entrant["condition"]][1] + contest.MOODS[entrant["mood"]][1]
    edge = ZIPPY_EDGE * (entrant["nature"] == "Zippy") - GIANT_DRAG * bool(genes.phenotype(entrant["genes"])["giant"])
    times, bumps = [], []
    for leg in course:
        skill = sum(entrant["stats"][s] * w for s, w in LEGS[leg].items()) + edge
        bump = leg == "hoops" and rng.random() < BUMP_ODDS * (1 - entrant["stats"]["focus"] / 125)
        pace = (1 + skill * form / 250) * (1 + rng.uniform(-LUCK, LUCK))
        times.append(LEG_TIME / pace + BUMP_TIME * bump)
        bumps.append(bump)
    return times, bumps


def field(game, level, kinds, names):
    """Who you would swim against next at this level: the same until that race is run
    (or you meet a new rival elsewhere)."""
    rng = random.Random(f"race {level} {game.races}")
    who = [contest.known_rival(game, key, LEVELS[level][3], rng) for key in rivals.pick(game, rng, RIVALS_IN)]
    rest = SWIMMERS - 1 - len(who)
    return who + [contest.stranger(LEVELS[level][3], name, kinds, rng) for name in rng.sample(names, rest)]


def why_not_race(game, pet, level, now):
    why = contest.why_not_compete(game, pet)
    if why:
        return why
    if level > pet.race_rank:
        return f"place top 3 at {LEVELS[level - 1][0]} first"
    if contest.entered(pet, f"race:{level}", now):
        return f"swam the {LEVELS[level][0]} race today: again tomorrow"
    if contest.stamina(pet, now) < LEVELS[level][1]:
        return f"too tired: needs {LEVELS[level][1]} stamina"
    return ""


def race(game, pet, level, kinds, names):
    """Swim it.  Returns everything there is to watch, or None if it could not enter."""
    now = game.last
    if not 0 <= level < len(LEVELS) or why_not_race(game, pet, level, now):
        return None
    name, cost, prizes, _, course = LEVELS[level]
    swimmers = [contest.entrant(game, pet, now)] + field(game, level, kinds, names)
    contest.spend(pet, cost, now)
    contest.note_entry(pet, f"race:{level}", now)
    game.races += 1
    runs = [swim(s, course, game.rng) for s in swimmers]
    boost, aura = contest.spark(pet, game.rng), None
    if boost:                              # it catches fire as one of the later legs begins, and nothing stops it there
        leg = game.rng.randrange(1, len(course))
        times, bumps = runs[0]
        times[leg] = (times[leg] - BUMP_TIME * bumps[leg]) * contest.SWIMMING[boost]
        bumps[leg], aura = False, {"boost": boost, "at": leg}
    order = sorted(range(len(swimmers)), key=lambda n: sum(runs[n][0]))
    place = order.index(0) + 1
    said = {}
    for n, s in enumerate(swimmers):
        if s.get("rival"):
            before = rivals.greeting(game, s["rival"])
            said[n] = before, rivals.met(game, s["rival"], order.index(n) >= place)
    prize = game.prize(prizes[place - 1]) if place <= 3 else 0
    if prize:
        game.coins += prize
        key = f"{level}:{place}"
        pet.race_trophies[key] = pet.race_trophies.get(key, 0) + 1
        pet.race_rank = max(pet.race_rank, min(level + 1, len(LEVELS) - 1))
    return {"level": level, "course": course, "swimmers": swimmers, "times": [r[0] for r in runs],
            "bumps": [r[1] for r in runs], "order": order, "place": place, "prize": prize, "said": said, "aura": aura}

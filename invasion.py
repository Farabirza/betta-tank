"""Fish from outside that want your tank: who comes, who may face it, and what a face-off does.
Rules only; invader.py brings one into the tank.

An invader is a dict: {"name", "genes", "nature", "stats", "level", "boss"}, and while it is here also
"back" (it beat you before), "faced" (how many of yours it has had to face) and "won".
"""
import random
import time

import contest
import genes

READY = 25                      # how strong your best adult must be before anyone comes
LEVEL_MARGIN = 4                # your best adult must be this much stronger than a level before that level comes
SPREAD, BOSS_ODDS, BOSS_EDGE = 6, 0.12, 14
TIRED = 0.93                    # what is left of its strength after each fish it has faced
TRIES = 3                       # fish that may face the same one
PRIZES, BOSS_PRIZE, BACK_PRIZE = (40, 70, 110, 160), 2, 1.5     # coins by level, and times this for a boss, and for an old enemy
RETURN_ODDS, RETURN_EDGE = 0.5, 16         # does one that beat you come back?  Not if it is this much too strong by now
VOLUNTEERS = {"Feisty": 8, "Shy": -15}     # who steps up by itself: this counts like strength
NAMES = ("Rustfin", "Gnash", "Morgra", "Black Tide", "Scar", "Thornback", "Vex", "Grimjaw", "Riptide", "Hook", "Bramble", "Snarl",
         "Lady Venom", "Old Fang", "Murk", "Razor")
KINDS = ("plakat", "halfmoon", "crowntail", "comb", "overhalfmoon", "spade")
# near-black bodies with fins like poison: no fish in the shop looks like that
COLOURS = (((44, 34, 48), (150, 18, 34), (255, 92, 40)), ((30, 40, 46), (24, 122, 72), (182, 255, 70)),
           ((38, 28, 58), (104, 34, 156), (240, 90, 220)), ((48, 40, 32), (178, 92, 14), (255, 214, 60)))


def strength(stats):
    return sum(stats[s] * w for s, w in contest.FLARE_WEIGHTS.items())


def why_not(game, pet, now):
    """"" if it can face an invader, else the reason."""
    if contest.unfit(pet):
        return contest.unfit(pet)
    if pet.stage != "adult":
        return "too young"
    if pet.leaving:
        return "ready to go back to nature"
    if not pet.shown:
        return "put away"
    if pet is game.cup_pet:                    # losing makes it unwell, and it could not go on
        return "in a tournament"
    if game.clutch and pet is game.keeper:
        return "guarding eggs"
    if pet.mood != "Full":
        return "feed it first"
    return ""


def able(game, now):
    return [p for p in game.tank if not why_not(game, p, now)]


def may_come(game, now):
    """Never in the sandbox, to beginners, or while one of yours is not well."""
    return (game.invaders and not game.sandbox and not any(p.ill or p.care_until for p in game.own)
            and max((strength(p.stats) for p in able(game, now)), default=0) >= READY)


def make(game, now, rng):
    """Who comes now."""
    best = max((strength(p.stats) for p in able(game, now)), default=0)
    old = game.grudge
    if old and strength(old["stats"]) <= best + RETURN_EDGE and rng.random() < RETURN_ODDS:
        return {**old, "back": True, "faced": 0, "won": 0}
    level = max([n for n, row in enumerate(contest.LEVELS) if row[3] <= best - LEVEL_MARGIN] or [0])
    boss = rng.random() < BOSS_ODDS
    usual = contest.LEVELS[level][3] + BOSS_EDGE * boss
    genome = genes.random_fish(rng.choice(KINDS), rng, rng.choice(("solid", "butterfly", "marble")))
    for part, colour in zip(genes.COLOURS, rng.choice(COLOURS)):
        genome[part] = [list(colour), list(colour)]
    genome["giant"] = [boss, boss]
    names = [n for n in NAMES if not old or n != old["name"]]
    return {"name": rng.choice(names), "genes": genome, "nature": "Feisty", "level": level, "boss": boss,
            "stats": {s: contest.clamp(usual + rng.randint(-SPREAD, SPREAD), contest.RIVAL_CAP) for s in contest.STATS},
            "back": False, "faced": 0, "won": 0}


def fighter(foe):
    """It as contest.duel wants it: a little more tired after each fish."""
    left = TIRED ** foe["faced"]
    return {"name": foe["name"], "genes": foe["genes"], "nature": foe["nature"], "condition": 2, "mood": 1,
            "stats": {s: v * left for s, v in foe["stats"].items()}}


def prize(foe):
    return round(PRIZES[foe["level"]] * (BOSS_PRIZE if foe["boss"] else 1) * (BACK_PRIZE if foe["back"] else 1))


def chance(game, pet, foe, now):
    """How often it would win, without counting on an aura."""
    me, it, rng = contest.entrant(game, pet, now), fighter(foe), random.Random(1)
    return sum(contest.duel(me, it, rng)[0] == 0 for _ in range(200)) / 200


def in_words(odds):
    return "should win" if odds >= .7 else "an even fight" if odds >= .45 else "risky" if odds >= .2 else "hopeless"


def volunteer(game, now):
    """Who steps up when you don't choose, or None."""
    return max(able(game, now), key=lambda p: strength(contest.fit(p)) + VOLUNTEERS.get(p.nature, 0), default=None)


def face(game, pet, foe, now):
    """The face-off, decided here; settle() is what comes of it, once it has been seen.  None if it can't."""
    if foe["faced"] >= TRIES or why_not(game, pet, now):
        return None
    boost = contest.spark(pet, game.rng)
    aura = {"boost": boost} if boost else None
    won, steps = contest.duel(contest.entrant(game, pet, now), fighter(foe), game.rng, aura)
    foe["faced"] += 1
    pet.fighting = True
    return {"won": won == 0, "steps": steps, "aura": aura if aura and "at" in aura else None}


def settle(game, pet, foe, won, now):
    """Winning pays and cheers it up for the day; every loss makes it unwell.  Returns the coins."""
    pet.fighting = False
    if not won:
        pet.ill = True
        foe["won"] += 1
        game.grudge = {k: foe[k] for k in ("name", "genes", "nature", "stats", "level", "boss")}
        return 0
    pet.defended += 1
    pet.proud = today(now)
    if game.grudge and game.grudge["name"] == foe["name"]:
        game.grudge = None
    game.coins += prize(foe)
    return prize(foe)


TOLL = 0.10, 0.30             # of your coins, taken by one that leaves unbeaten
TOLL_FOOD = 0.5               # and up to this share of one kind of food you have


def toll(game, rng):
    """It helps itself on the way out.  Returns (coins, what food or None, how many of it)."""
    coins = round(game.coins * rng.uniform(*TOLL))
    game.coins -= coins
    larder = [("pellets", game.pellets)] if game.pellets else []
    larder += [("food", k) for k in game.food] + [("snacks", k) for k in game.snacks]
    if not larder:
        return coins, None, 0
    where, what = rng.choice(larder)
    have = what if where == "pellets" else getattr(game, where)[what]
    taken = rng.randint(1, max(1, int(have * TOLL_FOOD)))
    if where == "pellets":
        game.pellets -= taken
        game.ran_out = not game.pellets
        return coins, "pellets", taken
    stock = getattr(game, where)
    stock[what] -= taken
    if not stock[what]:
        del stock[what]
        if game.feed == what:
            game.feed = "pellet"
    return coins, what, taken


def today(now):
    return time.strftime("%Y-%m-%d", time.localtime(now))


def read(data):
    """The one that beat you, from the save; a damaged one is forgotten."""
    try:
        genome, stats = genes.clean(data["genes"]), contest.read_stats(data["stats"])
        if genome and stats and data["name"] in NAMES and type(data["level"]) is int and 0 <= data["level"] < len(PRIZES):
            return {"name": data["name"], "genes": genome, "nature": "Feisty", "stats": stats, "level": data["level"], "boss": data["boss"] is True}
    except (KeyError, TypeError):
        pass
    return None

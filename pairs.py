"""Pairs: fish that bond, stay together and breed.  Rules only.

What two of your fish are to each other is kept in game.bonds: {the two of them: a record}.  There is none in
the sandbox, where any two adults can have a baby.
"""
import random

import contest
import genes

BOND_TIME = 2 * 60 * 60    # seconds of swimming in the same tank until two fish pair up, on average
LIKING = (0.75, 1.25)      # and how much faster or slower, for some
BOND_STEP = 10             # seconds between looking who bonds
MATCH_COST = 30            # coins for trying to pair two fish at once
MATCH_LOW, MATCH_HIGH = 0.35, 0.90     # the chance that it works: as strangers, and just before they pair up anyway
MATCH_REST = 30 * 60       # after it failed, before the same two can try again
SEPARATE_REST = 2 * 60 * 60     # after you separated them, before either takes a new partner
SQUABBLE = 0.1             # and the bond it costs them
BREED_REST = 6 * 60 * 60   # after laying eggs, before a pair breeds by itself again
FAIR_FORM = 2              # they breed by themselves in this condition or a better one ("Good")


def record(game, a, b):
    """What these two are to each other, to read or change."""
    both = frozenset((a, b))
    if both not in game.bonds:
        game.bonds[both] = {"bond": 0.0, "paired": False, "apart": False, "retry": 0.0, "bred": 0.0}
    return game.bonds[both]


def look(game, a, b):
    """The same, to read only: strangers get no record."""
    return game.bonds.get(frozenset((a, b))) or {"bond": 0.0, "paired": False, "apart": False, "retry": 0.0, "bred": 0.0}


def mate(game, pet):
    """The fish it is paired with, or None."""
    for both, row in game.bonds.items():
        if row["paired"] and pet in both:
            return next(p for p in both if p is not pet)
    return None


def couples(game):
    """Every pair, the male first."""
    return [sorted(both, key=lambda p: p.sex != "male") for both, row in game.bonds.items() if row["paired"]]


def suitors(game, pet):
    """Single adults of the other gender in your tank, for a single adult that is there itself."""
    if game.sandbox or pet not in game.tank or pet.stage != "adult" or mate(game, pet):
        return []
    return [p for p in game.tank if p.sex != pet.sex and p.stage == "adult" and not mate(game, p)]


def liking(a, b):
    """How well these two get on: always the same for the same two."""
    ids = "".join(sorted(genes.art_id(p.genome) for p in (a, b)))
    return random.Random("liking" + ids).uniform(*LIKING)


def swim(game, seconds):
    """Healthy singles in the tank grow closer.  Returns the males of the pairs that came of it."""
    males = [p for p in game.tank if p.sex == "male" and not p.unfit and p.single_until <= game.last]
    done = []
    for a in males:
        for b in suitors(game, a):
            if b.unfit or b.single_until > game.last or look(game, a, b)["apart"]:   # separated: they stay friends
                continue
            row = record(game, a, b)
            row["bond"] = min(1.0, row["bond"] + seconds / BOND_TIME * liking(a, b) * game.boon("bond"))
            if row["bond"] >= 1:
                done.append((liking(a, b), a, b))
    paired = []
    for _, a, b in sorted(done, key=lambda d: -d[0]):
        if not mate(game, a) and not mate(game, b):
            join(game, a, b)
            paired.append(a)
    return paired


def join(game, a, b):
    """They are a pair now, and have eyes for no one else."""
    for both, row in game.bonds.items():
        if a in both or b in both:
            row["bond"] = 0.0
    record(game, a, b).update(bond=1.0, paired=True, apart=False)


def separate(game, a, b):
    """They will not pair up by themselves again, only if you match them."""
    row = look(game, a, b)
    if not row["paired"]:
        return False
    row.update(bond=0.0, paired=False, apart=True)
    a.single_until = b.single_until = game.last + SEPARATE_REST
    return True


def forget(game, pet):
    """It is gone for good."""
    game.bonds = {both: row for both, row in game.bonds.items() if pet not in both}


# ------------------------------------------------------------ matchmaking
def chance(game, a, b):
    return MATCH_LOW + (MATCH_HIGH - MATCH_LOW) * look(game, a, b)["bond"]


def why_not_match(game, a, b, now):
    """What keeps you from pairing these two now, or ""."""
    if b not in suitors(game, a):
        return "both must be single adults in the tank"
    for pet in (a, b):
        if pet.unfit:
            return f"{pet.name} is {contest.unfit(pet)}"
        if pet.single_until > now:
            return f"{pet.name} needs {contest.clock(pet.single_until - now)} after separating"
    left = look(game, a, b)["retry"] - now
    if left > 0:
        return f"they need {contest.clock(left)} to calm down"
    return ""


def match(game, a, b, now):
    """Try to pair two fish.  True or False for how it went, or None if you can't (or can't pay)."""
    if why_not_match(game, a, b, now) or game.coins < MATCH_COST:
        return None
    game.coins -= MATCH_COST
    if game.rng.random() < chance(game, a, b):
        join(game, a, b)
        return True
    row = record(game, a, b)
    row["bond"], row["retry"] = max(0.0, row["bond"] - SQUABBLE), now + MATCH_REST
    return False


# ------------------------------------------------------------ breeding by themselves
def why_not_breed(game, a, b, now):
    """What a pair is waiting for before it breeds by itself, or ""."""
    for pet in (a, b):
        if pet not in game.tank:
            return f"{pet.name} is not in the tank"
        if pet.unfit:
            return f"{pet.name} is {contest.unfit(pet)}"
        if pet.leaving:
            return f"{pet.name} is ready to go back to nature"
        if pet.mood != "Full":
            return f"{pet.name} needs to eat"
    left = look(game, a, b)["bred"] - now
    if left > 0:
        return f"resting for {contest.clock(left)}"
    if game.clutch:
        return "there are eggs already"
    if len(game.housed) >= game.capacity:
        return "the tank is full"
    for pet in (a, b):
        condition = contest.form(game, pet, now)[0]
        if condition < FAIR_FORM:
            return f"{pet.name} is only in {contest.CONDITIONS[condition][0].lower()} condition"
    return ""


def ready(game, now):
    """A pair that breeds by itself now, the male first, or None."""
    if game.sandbox or not game.auto_breed:
        return None
    able = [two for two in couples(game) if not why_not_breed(game, *two, now)]
    return game.rng.choice(able) if able else None


# ------------------------------------------------------------ saving
def write(game, now):
    """For the save file: fish by their place in the list, and only what matters."""
    return [{"fish": [game.own.index(p) for p in both], **row} for both, row in game.bonds.items()
            if all(p in game.own for p in both)
            and (row["bond"] or row["paired"] or row["apart"] or max(row["retry"], row["bred"]) > now)]


def read(game, rows, now):
    """From the save file.  A damaged row is just forgotten."""
    game.bonds = {}
    for row in rows if isinstance(rows, list) else []:
        try:
            i, j = row["fish"]
            if type(i) is not int or type(j) is not int or min(i, j) < 0:
                continue
            a, b, bond = game.own[i], game.own[j], float(row["bond"])
            retry, bred = float(row["retry"]), float(row["bred"])
            if a.sex == b.sex or not 0 <= bond <= 1 or retry != retry or bred != bred:
                continue
            # never longer than from now: the clock may have been changed
            paired = bool(row["paired"]) and not mate(game, a) and not mate(game, b)
            record(game, a, b).update(bond=1.0 if paired else bond, paired=paired, apart=bool(row["apart"]) and not paired,
                                      retry=min(retry, now + MATCH_REST), bred=min(bred, now + BREED_REST))
        except (KeyError, TypeError, ValueError, IndexError, OverflowError):
            continue

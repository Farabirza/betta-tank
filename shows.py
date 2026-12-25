"""How a fish show is judged: three judges, each with a card of up to 10.0, and the routine a fish performs.

Points are whole tenths (87 is a card of 8.7), so nothing is ever rounded twice.  Rules only; the show itself is
in game.py, and pageant.py puts it on stage.
"""
import random

import contest
import genes
import rivals

JUDGES = (("Madame Pearl", "colour and pattern"), ("Professor Finley", "fins and shape"),
          ("Maestro Bubbles", "the performance"))
THEME, SHIMMER, GIANT = 8, 6, 6      # what the first two judges add for each
TASTE = 4                            # and up to this either way, fixed for a fish and a show
TOP = 100
# (name, the stat it leans on, points with nothing learned, points a stat of 100 adds, how much it varies,
#  the chance of a slip, how much of that a stat of 100 takes away, what a slip costs, in words)
ROUTINES = {
    "glide": ("Elegant glide", "focus", 51, 34, 3, 0.0, 0.0, 0, "Safe: it never goes wrong"),
    "flare": ("Power flare", "strength", 47, 43, 5, 0.12, 0.08, 14, "Bold: a good score, a small risk"),
    "spin": ("Daring spin", "agility", 42, 55, 5, 0.34, 0.24, 26, "Daring: the best score, or a tumble")}
RIVAL_ACTS = (54, 80)                # a stranger's card for its performance
# what a named rival's is before it learns from you.  Cordelia lives for this; the prettier ones trust their looks
NAMED_ACT = {"cordelia": 97, "zip": 72, "barnacle": 72, "kage": 62, "brutus": 54, "vesper": 48}


def card(points):
    return min(max(round(points), 10), TOP)


def looks(genome, fits, price, taste=(0, 0)):
    """The cards of the first two judges.  price: what its type costs, for the fins."""
    look = genes.phenotype(genome)
    colour = 40 + 56 / genes.RARITY[look["pattern"]] ** .5 + SHIMMER * look["shimmer"]
    fins = 49 + 26 * price / 600 + GIANT * look["giant"]
    return [card(points + THEME * fits + t) for points, t in zip((colour, fins), taste)]


def tastes(seed):
    rng = random.Random(seed)
    return rng.randint(-TASTE, TASTE), rng.randint(-TASTE, TASTE)


def skill(stats, form, routine):
    """How good it is at this today, about 0 to 120."""
    condition, mood = form
    return stats[ROUTINES[routine][1]] * (1 + contest.CONDITIONS[condition][1] + contest.MOODS[mood][1])


def risk(stats, form, routine):
    _, _, _, _, _, chance, saves, _, _ = ROUTINES[routine]
    return max(0.0, chance - saves * skill(stats, form, routine) / 100)


def promise(stats, form, routine, perk=0):
    """The third judge's card if all goes well, before luck."""
    _, _, base, most, *_ = ROUTINES[routine]
    return card(base + most * skill(stats, form, routine) / 100 + perk)


def perform(stats, form, routine, perk, rng):
    """(the third judge's card, whether it slipped)"""
    _, _, base, most, varies, _, _, cost, _ = ROUTINES[routine]
    slipped = rng.random() < risk(stats, form, routine)
    points = base + most * skill(stats, form, routine) / 100 + perk + rng.randint(-varies, varies) - cost * slipped
    return card(points), slipped


def rival(genome, name, fits, price, rng, key=None):
    """Someone else in the show, judged already."""
    cards = looks(genome, fits, price, (rng.randint(-TASTE, TASTE), rng.randint(-TASTE, TASTE)))
    cards.append(card(NAMED_ACT[key] + rng.randint(-3, 3) if key else rng.randint(*RIVAL_ACTS)))
    made = {"title": f"{name} ({genes.title(genome)})", "score": sum(cards), "cards": cards, "name": name,
            "genes": genome, "routine": rng.choice(list(ROUTINES))}
    return {**made, "rival": key} if key else made


def learned(entry, game):
    """A named rival shows what it has learned since you met."""
    if not entry.get("rival"):
        return entry
    cards = [*entry["cards"][:2], card(entry["cards"][2] + rivals.record(game, entry["rival"])["grow"])]
    return {**entry, "cards": cards, "score": sum(cards)}


def read_rival(r):
    """From the save.  Raises if it is damaged; one from before there were judges has only a title and a score."""
    kept = {"title": str(r["title"]), "score": int(r["score"])}
    if "cards" in r:
        genome = genes.clean(r["genes"])
        if not genome or len(r["cards"]) != 3 or r["routine"] not in ROUTINES:
            raise ValueError("rival")
        kept.update(cards=[card(int(c)) for c in r["cards"]], name=str(r["name"]), genes=genome, routine=r["routine"])
        if r.get("rival") in rivals.RIVALS:
            kept["rival"] = r["rival"]
    return kept


def told(points):
    """87 as "8.7"."""
    return f"{points / 10:.1f}"

"""A fish's whole life with you: its days, its farewell, its family, the Hall of Fame, and the aquarium's rank.
Rules only; farewell.py and heritage.py show them.

Nobody dies.  After RETIRE_AT days as an adult a fish is ready to go back to nature, and waits until you open
the bag.  Fish that have left are remembered in game.past; those in the tank are always looked at as they are now.
"""
import time

import contest
import genes
import races

DAY_SWIM = 30 * 60         # seconds in the water before a date counts as a day of its life
ELDER_AT, RETIRE_AT = 25, 30               # days as an adult
ELDER_PACE, LESSON = .6, 1                 # an elder learns less itself; the others learn this much more beside one
HERITAGE = 1               # and a child of a champion this much more, at what that parent did best
GIFT_LEAST, GIFT_HEART = .5, .2            # the farewell gift, in times its sell value: this, and more for every heart (gold or not)
WILD = "wild"              # how it left: "wild" is a farewell, the others are quicker ways out
FATES = {WILD: "back in nature", "sold": "sold", "customer": "with a customer", "released": "released"}
CARD_FIRST, CARD_EVERY = 24 * 3600, (2 * 24 * 3600, 4 * 24 * 3600)     # seconds to the first postcard, and between them
CARDS = ("found a quiet pond full of lotus leaves.", "made friends with an old water snail.",
         "sleeps under a big round leaf now.", "saw its first firefly.", "says the rain sounds lovely from below.",
         "built the best bubble nest in the whole paddy.", "races the tadpoles every morning. It lets them win.",
         "still comes up to look whenever someone walks by.", "taught the little ones how to flare.",
         "watched the full moon from between the rice.")

# what earns a star, once: (key, where it is listed, in words, how many it takes)
GOALS = (
    ("adults3", "Fish", "3 adults in the tank", 3), ("adults6", "Fish", "6 adults in the tank", 6),
    ("adults10", "Fish", "10 adults in the tank", 10),
    ("friends1", "Fish", "A fish with all 5 hearts", 1), ("friends3", "Fish", "3 fish with all 5 hearts", 3),
    ("born1", "Fish", "A baby born here", 1), ("born10", "Fish", "10 babies born here", 10),
    ("born25", "Fish", "25 babies born here", 25), ("line", "Fish", "A grandchild in the family", 1),
    *((f"cup{n}", "Competition", f"Win the {row[0]} cup", 1) for n, row in enumerate(contest.LEVELS)),
    *((f"race{n}", "Competition", f"Win the {row[0]} race", 1) for n, row in enumerate(races.LEVELS)),
    ("shows1", "Competition", "Win a fish show", 1), ("shows5", "Competition", "Win 5 fish shows", 5),
    ("shows15", "Competition", "Win 15 fish shows", 15),
    ("decor2", "Tank", "2 decorations", 2), ("decor5", "Tank", "5 decorations", 5), ("decor10", "Tank", "10 decorations", 10),
    ("walls3", "Tank", "3 wallpapers", 3), ("walls8", "Tank", "8 wallpapers", 8), ("walls15", "Tank", "15 wallpapers", 15),
    ("helpers4", "Tank", "All 4 coin collectors", 4),
    ("places8", "Tank", "Room for 8 fish", 8), ("places12", "Tank", "Room for 12 fish", 12),
    ("types5", "Collection", "5 types", 5), ("types10", "Collection", "10 types", 10), ("types15", "Collection", "15 types", 15),
    ("patterns4", "Collection", "4 patterns", 4), ("patterns8", "Collection", "8 patterns", 8),
    ("patterns11", "Collection", "11 patterns", 11),
    ("combos10", "Collection", "10 combinations", 10), ("combos25", "Collection", "25 combinations", 25),
    ("combos50", "Collection", "50 combinations", 50), ("combos100", "Collection", "100 combinations", 100))
# (name, stars it takes, what you get)
RANKS = (("Little bowl", 0, {}),
         ("Home tank", 4, {"places": 1}),
         ("Planted tank", 9, {"decor": "stonelamp"}),
         ("Show tank", 15, {"places": 1, "coins": 500}),
         ("Betta house", 22, {"decor": "moongate"}),
         ("Grand aquarium", 30, {"places": 1, "coins": 1500}),
         ("Living legend", 40, {"decor": "goldbetta"}))


# ------------------------------------------------------------ its days
def swim(pet, seconds, day):
    """An adult was in the water for this long, on this date.  "elder" or "leaving" on the day it becomes one."""
    if pet.stage != "adult" or pet.leaving:
        return None
    if pet.swum_day != day:
        pet.swum_day, pet.swum = day, 0.0
    if pet.swum >= DAY_SWIM:                    # today counts already
        return None
    pet.swum += seconds
    if pet.swum < DAY_SWIM:
        return None
    pet.days += 1
    return {ELDER_AT: "elder", RETIRE_AT: "leaving"}.get(pet.days)


def age(pet):
    """In words, for its details."""
    if pet.stage != "adult":
        return "still growing up"
    if pet.leaving:
        return "ready to go back to nature"
    left = RETIRE_AT - pet.days
    return f"day {pet.days} of {RETIRE_AT}" + (f": an elder, {left} more day{'s' * (left > 1)} with you" if pet.elder else "")


def lesson(game, pet, stat):
    """[(points more it learns from a good session, why)]"""
    found = []
    teacher = next((p for p in game.tank if p is not pet and p.elder and not p.leaving and not p.unfit), None)
    if teacher and not pet.elder:
        found.append((LESSON, f"{teacher.name}, an elder, shows it how"))
    for parent in parents(game, pet):
        past = parent.get("past")
        if past and past["hall"] and best(past["stats"]) == stat:
            found.append((HERITAGE, f"the child of a champion, {past['name']}"))
    return found


def best(stats):
    """What it was best at."""
    return max(contest.STATS, key=lambda s: stats[s])


# ------------------------------------------------------------ the family
def person(game, number):
    """{"id", "name", "sex", "genes", "pet" or "past"} for any fish that is known, or None."""
    pet = next((p for p in game.own if p.id == number), None) if number else None
    if pet:
        return {"id": pet.id, "name": pet.name, "sex": pet.sex, "genes": pet.genome, "pet": pet}
    past = game.past.get(number)
    return past and {"id": number, "name": past["name"], "sex": past["sex"], "genes": past["genes"], "past": past}


def parents(game, who):
    """Of a fish (or a person): up to two people, the father first.  One from before fish were remembered
    has only its name."""
    if isinstance(who, dict):
        who = who.get("pet") or who.get("past") or {}
    ids = who.get("parents", []) if isinstance(who, dict) else who.parent_ids
    names = who.get("parent_names", []) if isinstance(who, dict) else who.parents
    found = [person(game, i) or {"id": 0, "name": name, "sex": None, "genes": None} for i, name in
             zip([*ids, 0, 0][:len(names)], names)]
    return sorted(found, key=lambda p: p["sex"] == "female")


def find_parents(pets):
    """An older save has only the names of the parents.  Those that can be nobody else are found again: the one fish
    of that name, older than the baby, and the two of them a male and a female."""
    for n, pet in enumerate(pets):
        found = [[p for p in pets if p.name == name] for name in pet.parents]
        if len(found) == 2 and all(len(f) == 1 and f[0] in pets[:n] and f[0].stage == "adult" for f in found) and found[0][0].sex != found[1][0].sex:
            pet.parent_ids = [f[0].id for f in found]


def children(game, number):
    ids = [p.id for p in game.own if number in p.parent_ids] + [i for i, r in game.past.items() if number in r["parents"]]
    return [person(game, i) for i in sorted(ids)] if number else []


def remember(game, pet, fate):
    """Write down a fish that is leaving."""
    game.past[pet.id] = {
        "name": pet.name, "sex": pet.sex, "genes": pet.genome, "parents": list(pet.parent_ids), "parent_names": list(pet.parents),
        "fate": fate, "day": time.strftime("%Y-%m-%d", time.localtime(game.last)), "days": pet.days, "earned": pet.earned,
        "firsts": game.first_places(pet), "trophies": dict(pet.trophies), "race_trophies": dict(pet.race_trophies),
        "ribbons": pet.ribbons, "hearts": pet.hearts, "stats": dict(pet.stats),
        "hall": fate == WILD and game.first_places(pet) > 0, "card": ""}
    while True:                                 # sold without a child: no one will look for it
        needed = {i for p in game.own if p is not pet for i in p.parent_ids}
        needed |= {i for r in game.past.values() for i in r["parents"]} | set((game.clutch or {}).get("parent_ids", ()))
        gone = [i for i, r in game.past.items() if r["fate"] != WILD and i not in needed]
        if not gone:
            return
        for i in gone:
            del game.past[i]


def farewells(game):
    return [r for r in game.past.values() if r["fate"] == WILD]


def hall(game):
    """The champions that have left, the greatest first."""
    return sorted((i for i, r in game.past.items() if r["hall"]), key=lambda i: (-game.past[i]["firsts"], i))


# ------------------------------------------------------------ saying goodbye
def why_not_leave(game, pet):
    """What keeps it here for now, or ""."""
    if game.sandbox or pet not in game.own or not pet.leaving:
        return "not ready to leave yet"
    if pet.unfit:
        return contest.unfit(pet)
    if pet is game.cup_pet:
        return "in a tournament: finish that first"
    if game.clutch and pet is game.keeper:
        return "guarding eggs"
    return ""


def gift(game, pet):
    return round(game.sell_value(pet) * (GIFT_LEAST + GIFT_HEART * min(5, pet.hearts)))


def farewell(game, pets):
    """Open the bag.  None if they can't go, else {"who": [records], "gift", "newcomer"}: a tank is never left empty,
    so then one of the fish that were put away comes out, or a young wild one swims in."""
    if not pets or any(why_not_leave(game, p) for p in pets):
        return None
    coins = sum(gift(game, p) for p in pets)
    for pet in pets:
        remember(game, pet, WILD)
    for pet in pets:
        game.drop_out(pet)
    game.coins += coins
    if not game.card_at:
        game.card_at = game.last + CARD_FIRST
    newcomer = None
    if not game.housed:
        if game.own:
            newcomer = game.own[0]
            newcomer.shown = True
        else:
            newcomer = game.new_fish("wild")
            newcomer.xp = 15
    return {"who": [game.past[p.id] for p in pets], "gift": coins, "newcomer": newcomer}


def postcard(game):
    """Now and then one of those that left writes.  Its record, or None."""
    gone = farewells(game)
    if game.sandbox or not gone or not game.card_at or game.last < game.card_at:
        return None
    who = game.rng.choice(gone)
    who["card"] = game.rng.choice([c for c in CARDS if c != who["card"]])
    game.card_at = game.last + game.rng.uniform(*CARD_EVERY)
    return who


# ------------------------------------------------------------ stars and rank
def progress(game):
    """{goal: how many you have}"""
    everyone = [(p.trophies, p.race_trophies) for p in game.own] + [(r["trophies"], r["race_trophies"]) for r in game.past.values()]
    have = {"adults": sum(p.shown and p.stage == "adult" for p in game.own),
            "friends": sum(p.hearts >= 5 for p in game.own) + sum(r["hearts"] >= 5 for r in farewells(game)),
            "born": game.tally["born"], "shows": game.tally["shows"],
            "decor": sum(1 for k in game.owned if k in game.decor_sold), "walls": len(game.backgrounds),
            "helpers": sum(1 for k in game.owned if k in game.collectors), "places": game.capacity,
            **{part: len(game.book[part]) for part in ("types", "patterns", "combos")}}
    out = {}
    for key, _, _, need in GOALS:
        kind = key.rstrip("0123456789")
        if key == "line":
            out[key] = int(any(parents(game, q) for p in game.own for q in parents(game, p)))
        elif kind in ("cup", "race"):
            out[key] = int(any(f"{key[len(kind):]}:1" in won[kind == "race"] for won in everyone))
        else:
            out[key] = min(have[kind], need)
    return out


def new_stars(game):
    """Look for goals reached since the last time.  They stay yours, whatever happens to the fish.  Their names."""
    if game.sandbox:
        return []
    have = progress(game)
    found = [(key, text) for key, _, text, need in GOALS if key not in game.stars and have[key] >= need]
    game.stars |= {key for key, _ in found}
    return [text for _, text in found]


def stars(game):
    """All of them: the goals, one for every farewell, and another if it was a champion."""
    return len(game.stars) + sum(1 + r["hall"] for r in farewells(game))


def reached(game):
    """The rank your stars are enough for."""
    have = stars(game)
    return max(n for n, (_, need, _) in enumerate(RANKS) if have >= need)


def places(game):
    """In the tank, given with the ranks: they don't make the next one you buy dearer."""
    return sum(row[2].get("places", 0) for row in RANKS[1:game.rank + 1])


def promote(game):
    """Hold the ceremony, for as many ranks as you have reached.  None if there is nothing to celebrate."""
    to = reached(game)
    if game.sandbox or to <= game.rank:
        return None
    before, got = game.rank, [row[2] for row in RANKS[game.rank + 1:to + 1]]
    game.rank = to
    result = {"from": before, "to": to, "stars": stars(game), "coins": sum(r.get("coins", 0) for r in got),
              "places": sum(r.get("places", 0) for r in got), "decor": [r["decor"] for r in got if "decor" in r]}
    game.coins += result["coins"]
    game.owned |= set(result["decor"])
    game.trim_decor(*result["decor"])
    return result


# ------------------------------------------------------------ saving
def read_past(data):
    """From the save file.  A damaged record is just forgotten."""
    past = {}
    for number, r in data.items() if isinstance(data, dict) else ():
        try:
            genome, stats = genes.clean(r["genes"]), contest.read_stats(r["stats"])
            if not genome or not stats or r["fate"] not in FATES or int(number) < 1 or r["sex"] not in ("male", "female"):
                continue
            past[int(number)] = {
                "name": str(r["name"]), "sex": r["sex"], "genes": genome, "parents": read_ids(r["parents"]),
                "parent_names": [str(n) for n in r["parent_names"]][:2], "fate": r["fate"], "day": str(r["day"]),
                **{k: max(0, int(r[k])) for k in ("days", "earned", "firsts", "ribbons", "hearts")},
                "trophies": contest.read_trophies(r["trophies"]), "race_trophies": contest.read_trophies(r["race_trophies"]),
                "stats": stats, "hall": bool(r["hall"]), "card": str(r["card"])}
        except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
            continue
    return past


def read_ids(data):
    return [i if type(i) is int and i > 0 else 0 for i in data][:2] if isinstance(data, list) else []

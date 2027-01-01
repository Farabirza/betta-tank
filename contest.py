"""Stats, stamina, today's condition and mood, training and the tournament ladder.  Rules only.

Functions take the game and its fish, so this module needs nothing from game.py and a later
kind of contest (a race) can use the same stats, stamina and form.
"""
import math
import random
import time

import genes
import rivals

STATS = ("strength", "agility", "toughness", "focus")
STAT_CAP = 150             # no fish ever gets past this; each has a cap of its own below it for every stat (Pet.caps)
CAP_FRESH = 75, 100        # those caps, for a fish with no known parents
CAP_SPREAD = 7             # an older save had one cap for all four: each of its new ones is this far from it at most
CAP_STEP = -2, 10          # and for a baby: this much from its parents' cap, so more often up than down
CAP_STEP_TOP = -7, 3       # the same where nothing goes higher; it slides from the one to the other above CAP_FRESH
CAP_GAP = 250              # a baby starts this far below its better parent: the gap to the other one, squared, over this
# how good a fish can become, by the average of its four caps: (grade, from).  Fresh ones are E to B, the rest is bred
GRADES = (("E", 0), ("D", 82), ("C", 86), ("B", 91), ("A", 100), ("S", 115), ("SS", 130), ("SSS", 145))
FINE = ("S", "SS", "SSS")  # worth a word when one is about to go
RIVAL_CAP = 100            # as far as the others go
BIRTH_CAP = 50             # and as far as anyone is born with
# food that lifts a stat while it works, on top of the real one and past any limit (Pet.buffs holds the time left)
STAT_FOOD = {"beefheart": {"strength": 15}, "glassworm": {"agility": 15}, "clam": {"toughness": 15}, "plankton": {"focus": 15},
             "royaljelly": dict.fromkeys(STATS, 10)}
STAT_TOP = STAT_CAP + 25   # as high as all of it together can take one
INHERIT = 0.35             # share of the parents' average a baby starts with, on top of its own luck
STAMINA = 100
WIN_STAMINA = 10           # and this much more for each cup and race it has come first in (see max_stamina)
RECOVER = 8 * 60 * 60      # seconds to recover STAMINA points, game open or not
TRAIN_COST = 20
TRAIN_GAIN = 5             # points at the bottom, fewer near the cap
TRAIN_COINS = 10           # and coins: this, plus half the stat it has reached
# the chance that a session that goes well turns into a breakthrough, and what it multiplies the gain by
BREAKTHROUGHS = ((0.02, 3), (0.08, 2))
# the chance that a session fails, by today's condition and mood: none for a fish in good shape
CONDITION_RISK, MOOD_RISK = (0.35, 0.15, 0.0, -0.05, -0.10), (0.10, 0.0, -0.04, -0.08)
# a fish may also catch fire in the middle of a contest: how likely that is, how often it is the triple one, and for each
# what it does: times its power in a flare-off, times as long for a leg of a race, tenths of a point more in a show
AURA, AURA_TRIPLE = 0.06, 0.2
FLARING, SWIMMING, SHOWING = {2: 1.35, 3: 1.75}, {2: .86, 3: .78}, {2: 8, 3: 14}
CORNERED = 60              # in a flare-off it happens when its nerve is down to this
UNFIT = 1                  # failing in this condition (Fair) or worse makes it unwell; else it just learns nothing

# (name, what it adds to a fish's performance): rolled anew each day
CONDITIONS = (("Poor", -0.12), ("Fair", -0.05), ("Good", 0.0), ("Great", 0.06), ("Peak", 0.12))
MOODS = (("Gloomy", -0.08), ("Calm", 0.0), ("Cheerful", 0.04), ("Fired up", 0.09))
CONDITION_ODDS, MOOD_ODDS = (1, 2, 4, 2, 1), (2, 4, 3, 1)

# (name, stamina to enter, coins for gold, silver, bronze, the rivals' usual stat)
LEVELS = (("Local", 50, (150, 80, 40), 19),
          ("Regional", 60, (400, 200, 100), 40),
          ("National", 70, (800, 400, 200), 62),
          ("International", 80, (1500, 700, 350), 80))
RIVAL_SPREAD = 8
RIVALS_IN = 2              # named ones in every tournament (rivals.py)
ENTRANTS = 8
ROUNDS = ("Quarter-final", "Semi-final", "Final")
BRONZE_MATCH = "Third-place match"
PLACES = {1: "gold", 2: "silver", 3: "bronze"}

# a flare-off leans on these; agility matters more in the races to come
FLARE_WEIGHTS = {"strength": 0.35, "toughness": 0.25, "focus": 0.25, "agility": 0.15}
FEISTY_EDGE, GIANT_EDGE = 4, 3
EDGE = 2.2                 # how strongly the better fish is favoured in each exchange
NERVE = 100


# ------------------------------------------------------------ stats
def clamp(value, top=STAT_CAP):
    return min(max(int(round(value)), 1), top)


def fresh(rng=random):
    """The stats of a fish with no known parents."""
    return {s: rng.randint(10, 30) for s in STATS}


def inherit(mum, dad, rng=random):
    """A baby's: its own luck, plus part of what its parents have become."""
    return {s: clamp(rng.randint(5, 25) + INHERIT * (mum[s] + dad[s]) / 2 + rng.randint(-3, 3), BIRTH_CAP)
            for s in STATS}


def fresh_cap(rng=random):
    """How far training can ever take one stat of a fish with no known parents."""
    return rng.randint(*CAP_FRESH)


def fresh_caps(rng=random):
    """The same for all four, each rolled by itself."""
    return {s: fresh_cap(rng) for s in STATS}


def inherit_cap(mum, dad, rng=random):
    """A baby's, for one stat: close to the better parent's, and more often above it than below.  A much weaker
    parent costs a lot, and near the top it is as often below."""
    best, other = max(mum, dad), min(mum, dad)
    start = best - (best - other) ** 2 / CAP_GAP
    high = min(max((start - CAP_FRESH[1]) / (STAT_CAP - CAP_FRESH[1]), 0), 1)
    low, up = (round(a + high * (b - a)) for a, b in zip(CAP_STEP, CAP_STEP_TOP))
    return min(max(round(start) + rng.randint(low, up), CAP_FRESH[0]), STAT_CAP)


def inherit_caps(mum, dad, rng=random):
    return {s: inherit_cap(mum[s], dad[s], rng) for s in STATS}


def grade(caps):
    """How good a fish with these caps can become, "E" to "SSS"."""
    total = sum(caps.values())
    return [name for name, least in GRADES if total >= least * len(STATS)][-1]


def read_caps(value, single, stats, rng):
    """Saved caps.  An older save had a `single` one for all four: they are spread around it.  New ones for what is
    missing or damaged, and never below what the fish has reached already."""
    value = value if isinstance(value, dict) else {}
    if type(single) is int:      # the spread stays inside what a fish can have, or a low one would end up flat
        single = min(max(single, CAP_FRESH[0]), STAT_CAP)
        low, high = max(CAP_FRESH[0], single - CAP_SPREAD), min(STAT_CAP, single + CAP_SPREAD)
    caps = {}
    for s in STATS:
        cap = value.get(s)
        if type(cap) is not int:
            cap = rng.randint(low, high) if type(single) is int else fresh_cap(rng)
        caps[s] = max(min(max(cap, CAP_FRESH[0]), STAT_CAP), stats.get(s, 1))
    return caps


def lift(pet, stat):
    """What food adds to this stat right now."""
    return sum(STAT_FOOD[food].get(stat, 0) for food in pet.buffs if food in STAT_FOOD)


def fit(pet):
    """Its stats as it competes with them now.  What it has learnt, and what a baby gets of it, is pet.stats."""
    return {s: pet.stats[s] + lift(pet, s) for s in STATS}


def read_stats(data, top=STAT_CAP):
    """Saved stats, or None if they are missing or damaged."""
    try:
        return {s: clamp(data[s], top) for s in STATS}
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


# ------------------------------------------------------------ stamina and form
def max_stamina(pet):
    """A first place at a level, in a tournament or a race, raises it once: winning it again adds nothing."""
    return STAMINA + WIN_STAMINA * sum(key.endswith(":1") for won in (pet.trophies, pet.race_trophies) for key in won)


def stamina(pet, now):
    """What it has now: it recovers by itself, whether the game is open or not."""
    since = max(0.0, now - pet.stamina_at)
    return min(max_stamina(pet), pet.stamina + since * STAMINA / RECOVER)


def spend(pet, cost, now):
    left = stamina(pet, now)
    if left < cost:
        return False
    pet.stamina, pet.stamina_at = left - cost, now
    return True


def rest(pet, seconds, now):
    """As if it had recovered for this much longer."""
    if stamina(pet, now) < max_stamina(pet):
        pet.stamina = min(max_stamina(pet), pet.stamina + seconds * STAMINA / RECOVER)


def full_in(pet, now, pace=1):
    """Seconds until it is rested."""
    return max(0.0, (max_stamina(pet) - stamina(pet, now)) * RECOVER / STAMINA / pace)


def form(game, pet, now):
    """(condition, mood) today, as indexes.  The day's luck belongs to the fish, so renaming it or
    asking again changes nothing; care nudges it."""
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    rng = random.Random(f"form{day}{genes.art_id(pet.genome)}")
    condition = rng.choices(range(len(CONDITIONS)), CONDITION_ODDS)[0]
    mood = rng.choices(range(len(MOODS)), MOOD_ODDS)[0]
    if game.murk >= 3:                     # dirty water
        condition -= 1
    mood += pet.bonded + (pet.proud == day)      # it drove an invader away today
    if pet.mood != "Full":                 # peckish, hungry or sick
        mood -= 1
    return (min(max(condition, 0), len(CONDITIONS) - 1), min(max(mood, 0), len(MOODS) - 1))


# ------------------------------------------------------------ training
def unfit(pet):
    """Why a fish can't take part in anything, or ""."""
    return ("in fish care" if pet.care_until else "unwell: take it to fish care" if pet.ill
            else "sick: give it medicine" if pet.sick else "facing an invader" if pet.fighting else "on an expedition" if pet.away else "")


def train_price(game, pet, stat):
    return round((TRAIN_COINS + pet.stats[stat] // 2) * game.boon("training"))


def train_risk(condition, mood, pet=None):
    """The chance (0 to 1) that a session fails today."""
    return 0.0 if pet and "seagrape" in pet.buffs else max(0.0, CONDITION_RISK[condition] + MOOD_RISK[mood])


def why_not_train(game, pet, now):
    """"" if it can train now, else the reason."""
    if game.sandbox or pet not in game.own:
        return "not in the sandbox"
    if unfit(pet):
        return unfit(pet)
    if pet.leaving:
        return "ready to go back to nature: say goodbye"
    if pet is game.cup_pet:                # it might fall ill, and could not go on
        return "in a tournament: finish that first"
    if game.clutch and pet is game.keeper:
        return "guarding eggs"
    if pet.stage == "baby":
        return "too young"
    if not pet.shown:                      # put away it never gets hungry: no training for free
        return "put away: show it in the tank first"
    if pet.mood != "Full":
        return "feed it first"
    if stamina(pet, now) < TRAIN_COST:
        return "too tired"
    return ""


def luck_of(pet):
    """How many times the usual chance it has of a breakthrough or an aura."""
    return 2 if "fireshrimp" in pet.buffs else 1


def spark(pet, rng):
    """Will an aura come over it in this contest?  0, or which: 2 or 3."""
    if rng.random() >= AURA * luck_of(pet):
        return 0
    return 3 if rng.random() < AURA_TRIPLE else 2


def train(game, pet, stat, now):
    """One session, settled and paid for here; the window only shows it.  None if it could not train."""
    if stat not in STATS or why_not_train(game, pet, now) or pet.stats[stat] >= pet.caps[stat]:
        return None
    before, cost = pet.stats[stat], train_price(game, pet, stat)
    if game.coins < cost:
        return None
    game.coins -= cost
    game.progress_quest("train")
    spend(pet, TRAIN_COST, now)
    condition, mood = form(game, pet, now)
    failed = game.rng.random() < train_risk(condition, mood, pet)
    gain, boost, taught = 0, 1, 0
    cap = pet.caps[stat]
    if not failed:                         # a fish in form learns more
        shape = 1 + 2 * (CONDITIONS[condition][1] + MOODS[mood][1])
        import legacy                      # it builds on this module
        shape *= legacy.ELDER_PACE if pet.elder else 1
        usual, room = max(1, round(TRAIN_GAIN * (1 - before / (1.2 * cap)) * shape)), cap - before
        taught = sum(points for points, _ in legacy.lesson(game, pet, stat))
        luck = game.rng.random() / luck_of(pet)
        for chance, times in BREAKTHROUGHS:
            if luck < chance and usual < room:         # not when it is all but at its best anyway
                boost = times
                break
            luck -= chance
        gain = min(usual * boost + game.boon(stat, 0) + taught + ("spirulina" in pet.buffs), room)      # and what the wallpaper, its teacher and its blood add
        pet.stats[stat] += gain
    elif condition <= UNFIT:
        pet.ill = True
    return {"stat": stat, "before": before, "gain": gain, "cost": cost, "failed": failed, "boost": boost,
            "unwell": pet.ill}


# ------------------------------------------------------------ a match
def power(entrant):
    """How hard a fish flares on the day."""
    base = sum(entrant["stats"][s] * w for s, w in FLARE_WEIGHTS.items())
    base += FEISTY_EDGE * (entrant["nature"] == "Feisty")
    base += GIANT_EDGE * genes.phenotype(entrant["genes"])["giant"]
    return (base + 20) * (1 + CONDITIONS[entrant["condition"]][1] + MOODS[entrant["mood"]][1])


def duel(a, b, rng, aura=None):
    """(0 if a wins else 1, the exchanges as (a's nerve, b's nerve, who landed it)).
    aura: {"boost": 2 or 3} if one may come over a.  "at" is added when it does: the exchange it begins with, a's own."""
    strong, weak = power(a) ** EDGE, power(b) ** EDGE
    nerve, steps = [NERVE, NERVE], []
    while min(nerve) > 0:
        if aura and "at" not in aura and nerve[0] <= CORNERED:       # it has had enough
            aura["at"] = len(steps)
            strong, who = (power(a) * FLARING[aura["boost"]]) ** EDGE, 0
        else:
            who = 0 if rng.random() < strong / (strong + weak) else 1
        nerve[1 - who] = max(0, nerve[1 - who] - rng.randint(12, 22))
        steps.append((nerve[0], nerve[1], who))
    return (0 if nerve[0] > 0 else 1), steps


# ------------------------------------------------------------ the tournament
def entrant(game, pet, now):
    """Your fish as it goes in: fixed for the whole run."""
    condition, mood = form(game, pet, now)
    return {"name": pet.name, "genes": pet.genome, "stats": fit(pet), "nature": pet.nature,
            "condition": condition, "mood": mood}


def stranger(usual, name, kinds, rng):
    """Someone to compete with, whose stats are about `usual`."""
    genome = genes.random_fish(rng.choice(kinds), rng)
    return {"name": name, "genes": genome,
            "stats": {s: clamp(usual + rng.randint(-RIVAL_SPREAD, RIVAL_SPREAD), RIVAL_CAP) for s in STATS},
            "nature": rng.choice(("Feisty", "Shy", "Zippy", "Lazy", "Curious", "Greedy")),
            "condition": rng.choices(range(len(CONDITIONS)), CONDITION_ODDS)[0],
            "mood": rng.choices(range(len(MOODS)), MOOD_ODDS)[0]}


def known_rival(game, key, usual, rng):
    """One of the named ones."""
    who = rivals.RIVALS[key]
    return {**stranger(usual, who["name"], ["veiltail"], rng), "genes": rivals.genome(key), "rival": key,
            "stats": rivals.stats(game, key, usual, rng), "nature": who["nature"]}


def today(now):
    """Your PC's date: what counts as a day for quests too."""
    return time.strftime("%Y-%m-%d", time.localtime(now))


def entered(pet, what, now):
    """Has it been in this one today?  what: "cup:0", "race:2"."""
    day, done = pet.entries
    return day == today(now) and what in done


def note_entry(pet, what, now):
    day, done = pet.entries
    pet.entries = today(now), (done if day == today(now) else frozenset()) | {what}


def read_entries(data):
    """From the save file; anything odd is nothing entered."""
    try:
        day, done = data
        return str(day), frozenset(str(what) for what in done)
    except (TypeError, ValueError):
        return "", frozenset()


def why_not_compete(game, pet):
    """What keeps a fish out of tournaments and races alike, or ""."""
    if game.sandbox or pet not in game.own:
        return "not in the sandbox"
    if unfit(pet):
        return unfit(pet)
    if pet.leaving:
        return "ready to go back to nature: say goodbye"
    if pet.stage != "adult":
        return "not grown up yet"
    if not pet.shown:
        return "put away: show it in the tank first"
    if pet.mood != "Full":
        return "feed it first"
    return ""


def why_not_enter(game, pet, level, now):
    why = why_not_compete(game, pet)
    if why:
        return why
    if game.cup:
        return "a tournament is under way"
    if level > pet.rank:
        return f"place top 3 at {LEVELS[level - 1][0]} first"
    if entered(pet, f"cup:{level}", now):
        return f"was in the {LEVELS[level][0]} cup today: again tomorrow"
    if stamina(pet, now) < LEVELS[level][1]:
        return f"too tired: needs {LEVELS[level][1]} stamina"
    return ""


def enter(game, pet, level, kinds, names):
    """Sign up.  The stamina is spent now.  True if it got in."""
    now = game.last
    if not 0 <= level < len(LEVELS) or why_not_enter(game, pet, level, now):
        return False
    spend(pet, LEVELS[level][1], now)
    note_entry(pet, f"cup:{level}", now)
    pool, usual = [n for n in names if n != pet.name], LEVELS[level][3]
    others = [known_rival(game, key, usual, game.rng) for key in rivals.pick(game, game.rng, RIVALS_IN)]
    others += [stranger(usual, name, kinds, game.rng) for name in game.rng.sample(pool, ENTRANTS - 1 - len(others))]
    order = list(range(ENTRANTS))
    game.rng.shuffle(order)
    game.cup = {"level": level, "round": 0, "order": order, "bronze": [], "results": [],
                "entrants": [entrant(game, pet, now)] + others}
    game.cup_pet = pet
    return True


def pairs(cup):
    """The matches of this round, as pairs of entrant numbers."""
    order = cup["order"]
    matches = [(order[i], order[i + 1]) for i in range(0, len(order), 2)]
    return matches + ([tuple(cup["bronze"])] if cup["round"] == 2 and cup["bronze"] else [])


def next_match(cup):
    """(round name, your rival's entrant number): what you play next."""
    for a, b in pairs(cup):
        if 0 in (a, b):
            name = BRONZE_MATCH if (a, b) == tuple(cup["bronze"]) else ROUNDS[cup["round"]]
            return name, b if a == 0 else a
    return None


def play(game):
    """Decide your next match, and everyone else's in that round.  The result is settled and paid
    here; what is returned is only for watching it.  None if there is no run."""
    cup = game.cup
    if not cup:
        return None
    level, number = cup["level"], cup["round"]
    name, foe = next_match(cup)
    me, them = cup["entrants"][0], cup["entrants"][foe]
    mine, winners, losers, said = None, [], [], None
    boost = spark(game.cup_pet, game.rng)
    aura = {"boost": boost} if boost else None
    for a, b in pairs(cup):
        if 0 in (a, b):
            a, b = 0, b if a == 0 else a
        won, steps = duel(cup["entrants"][a], cup["entrants"][b], game.rng, aura if a == 0 else None)
        winner, loser = (a, b) if won == 0 else (b, a)
        if a == 0:
            if them.get("rival"):
                said = rivals.greeting(game, them["rival"]), rivals.met(game, them["rival"], won == 0)
            mine = {"said": said, "round": name, "level": level, "me": me, "them": them, "steps": steps, "won": won == 0,
                    "aura": aura if aura and "at" in aura else None}
        cup["results"].append([number, a, b, winner])
        if (a, b) != tuple(cup["bronze"]) and tuple(sorted((a, b))) != tuple(sorted(cup["bronze"])):
            winners.append(winner)
            losers.append(loser)
    place = None
    if number == 0:
        cup["order"], done = winners, 0 not in winners
    elif number == 1:
        cup["order"], cup["bronze"], done = winners, losers, False
    else:
        done = True
        if name == BRONZE_MATCH:
            place = 3 if mine["won"] else None
        else:
            place = 1 if mine["won"] else 2
    cup["round"] += 1
    mine.update(done=done, place=place, prize=finish(game, place) if done else 0)
    return mine


def finish(game, place):
    """End the run.  A top-three finish pays, gives a trophy and opens the next level."""
    cup, pet = game.cup, game.cup_pet
    game.cup = game.cup_pet = None
    if not place:
        return 0
    level = cup["level"]
    prize = game.prize(LEVELS[level][2][place - 1])
    game.coins += prize
    key = f"{level}:{place}"
    pet.trophies[key] = pet.trophies.get(key, 0) + 1
    pet.rank = max(pet.rank, min(level + 1, len(LEVELS) - 1))
    return prize


def read_cup(data):
    """A saved run.  Raises if it is damaged."""
    number, level = int(data["round"]), int(data["level"])
    entrants = []
    for e in data["entrants"]:
        genome, stats = genes.clean(e["genes"]), read_stats(e["stats"], STAT_TOP)
        condition, mood = int(e["condition"]), int(e["mood"])
        if not genome or not stats or not 0 <= condition < len(CONDITIONS) or not 0 <= mood < len(MOODS):
            raise ValueError("entrant")
        entrants.append({"name": str(e["name"]), "genes": genome, "stats": stats, "nature": str(e["nature"]),
                         "condition": condition, "mood": mood})
        if e.get("rival") in rivals.RIVALS:
            entrants[-1]["rival"] = e["rival"]
    order, bronze = [int(i) for i in data["order"]], [int(i) for i in data["bronze"]]
    seeds = order + bronze
    if (len(entrants) != ENTRANTS or not 0 <= level < len(LEVELS) or not 0 <= number < len(ROUNDS)
            or len(order) != ENTRANTS >> number or len(bronze) != (2 if number == 2 else 0)
            or len(set(seeds)) != len(seeds) or not all(0 <= i < ENTRANTS for i in seeds) or 0 not in seeds):
        raise ValueError("bracket")
    results = [[int(v) for v in r] for r in data["results"]]
    return {"level": level, "round": number, "order": order, "bronze": bronze, "results": results,
            "entrants": entrants}


def read_trophies(data):
    """{"level:place": how many} from the save."""
    keys = {f"{level}:{place}" for level in range(len(LEVELS)) for place in PLACES}
    if not isinstance(data, dict):
        return {}
    return {k: min(v, 9999) for k, v in data.items() if k in keys and type(v) is int and v > 0}


def clock(seconds):
    """"2h 5m" """
    minutes = math.ceil(seconds / 60)
    return f"{minutes // 60}h {minutes % 60}m" if minutes >= 60 else f"{minutes}m"

"""Expeditions: up to three fish swim off together, find things, fight one by one and sometimes bring a friend home.
Rules only; outing.py shows one.

A trip under way is a dict, game.trip, and its fish are game.team.  It has no clock of its own: advance() moves it on.
What each event brings follows from the trip's seed and how the fish are, so a game closed half-way through one
begins that one again and it goes the same way.  What they find is only yours once they are home.
"""
import random

import contest
import genes
import invasion

# usual: the stat of whoever lives there, as in the tournaments, and edge how far the boss is above it
# coins: what the finds and the boss are worth there; harm: how much worse a thorn is; own: what only happens there
# foes: their colours, easy to see in that water; wild: the pattern you only find there
LEVELS = (
    {"name": "Reed Shallows", "usual": 19, "edge": 12, "coins": 1.1, "harm": 1, "boss": "Old Pike", "wild": "reed tiger", "own": (),
     "any": ("coins", "food", "jar", "chest", "net", "thorns"), "foes": invasion.COLOURS},
    {"name": "Sunken Forest", "usual": 40, "edge": 18, "coins": 1.9, "harm": 1.2, "boss": "Grandpa Whiskers", "wild": "forest leopard", "own": ("trunk",),
     "any": ("coins", "food", "jar", "chest", "trunk", "trunk", "thorns"),
     "foes": (((206, 168, 84), (196, 62, 24), (255, 214, 96)), ((178, 196, 120), (232, 150, 30), (255, 240, 160)), ((214, 120, 60), (120, 36, 24), (255, 190, 80)))},
    {"name": "Coral Ruins", "usual": 62, "edge": 22, "coins": 2.8, "harm": 1.45, "boss": "Queen Moray", "wild": "coral mosaic", "own": ("jelly", "statue"),
     "any": ("coins", "food", "jar", "statue", "statue", "jelly", "jelly", "net"), "foes": invasion.COLOURS},
    {"name": "The Deep", "usual": 80, "edge": 24, "coins": 3.9, "harm": 1.7, "boss": "The Lantern", "wild": "deep lantern", "own": ("clam", "jelly"),
     "any": ("coins", "food", "chest", "statue", "clam", "clam", "jelly", "jelly", "net"),
     "foes": (((206, 222, 236), (96, 200, 226), (244, 255, 255)), ((236, 196, 176), (226, 84, 60), (255, 232, 150)), ((200, 236, 190), (80, 190, 120), (240, 255, 180)))},
)
TEAM, STAMINA, TIRED = 3, 30, 20       # fish at most, what it costs each, and what it costs one that gave up on the way
PACK = 3                               # pieces of food to take along
SWIM = 28.0                            # seconds from one event to the next
ENERGY = 100
FOE_NERVE, BOSS_NERVE = 60, 120
BREATH, NAP = 4, 20                    # energy back after each event, and from a good rest
HUNGRY_AT, SNACK = 45, 2               # a fish with less than this eats packed stamina food, worth this many times its stamina
ASK, QUIET_ASK, GOODBYE = 60.0, 4.0, 3.5      # seconds a friendly fish waits; in focus mode; and what follows the answer
FRIEND, WILD = 1 / 3, 1 / 12           # the chance to meet one on a trip, and that it looks like nothing in the shop
DRIFT = 2                              # coins in each thing they pick up as they swim, in the first place
PLAN = ("find", "any", "foe", "any", "find", "foe", "any", "rest", "any", "foe", "find", "boss")
FINDS = ("coins", "food", "jar", "chest")
KINDS = {*FINDS, "net", "thorns", "trunk", "jelly", "clam", "statue", "rest", "foe", "boss", "friend"}
ARRIVE, BLOW, AFTER = 2.6, .85, 2.0    # seconds: a foe swims up, each exchange, and what comes after
RULES = {"": "Let it go", "free": "Take it if it is free"}       # when you don't answer
GOOD = ("A", "S", "SS", "SSS")         # never for nothing
TRAINED = 40                           # a friend from a deeper place has learnt no more than about this


# ------------------------------------------------------------ who may go
def why_not(game, pet, now):
    """"" if it can go, else the reason."""
    if contest.unfit(pet):
        return contest.unfit(pet)
    if pet.stage != "adult":
        return "too young"
    if pet.leaving:
        return "ready to go back to nature"
    if not pet.shown:
        return "put away: show it in the tank first"
    if pet is game.cup_pet:
        return "in a tournament: finish that first"
    if game.clutch and pet is game.keeper:
        return "guarding eggs"
    if pet.mood != "Full":
        return "feed it first"
    if contest.stamina(pet, now) < STAMINA:
        return f"too tired: needs {STAMINA} stamina"
    return ""


def the(place):
    return place if place.startswith("The ") else "the " + place


def explored(game, level, now):
    """Each place once a day (your PC's date), however it went."""
    return game.trip_days.get(level) == contest.today(now)


def open_to(game):
    """The last place they know the way to."""
    return min(game.trip_rank, len(LEVELS) - 1)


def why_not_start(game, team, level, now):
    if game.sandbox:
        return "not in the sandbox"
    if game.trip:
        return "a team is out already"
    if explored(game, level, now):
        return "explored today: come back tomorrow"
    if not team:
        return "pick at least one fish"
    if not 0 <= level <= open_to(game) or len(team) > TEAM or len({id(p) for p in team}) < len(team):
        return "that can't be done"
    for pet in team:
        if pet not in game.own or why_not(game, pet, now):
            return f"{pet.name}: {why_not(game, pet, now) or 'not yours'}"
    if all(p in team for p in game.tank):
        return "one fish has to stay in the tank"
    return ""


# how much stronger than the fish there they have to be, for one or two to do what three would
ALONE = {1: .53, 2: .77, 3: 1.0}
CHANCES = (1.35, "Your team looks strong enough."), (1.12, "Your team has a good chance."), (.95, "It could go either way."), (0, "This will be hard for them.")


def chances(team, level):
    """(0 good to 3 bad, what to expect of them there, in words): they win about 90, 70 and 45% of the time from each step up."""
    mean = sum(sum(contest.fit(p).values()) / len(contest.STATS) for p in team) / len(team) * ALONE[len(team)]
    return next((n, text) for n, (least, text) in enumerate(CHANCES) if mean >= least * LEVELS[level]["usual"])


def start(game, team, level, pack, now):
    """They leave.  pack: food -> pieces, out of your stock.  False if they can't."""
    from game import SNACKS, TREATS
    pack = {k: n for k, n in pack.items() if n > 0}
    stock = lambda k: game.snacks if k in SNACKS else game.food
    if (why_not_start(game, team, level, now) or sum(pack.values()) > PACK
            or any((k not in SNACKS and k not in TREATS) or stock(k).get(k, 0) < n for k, n in pack.items())):
        return False
    for kind, n in pack.items():
        give(stock(kind), kind, -n)
    game.trip_days[level] = contest.today(now)
    form = [list(contest.form(game, p, now)) for p in team]
    for pet in team:
        contest.spend(pet, STAMINA, now)
        pet.away = True
    game.team = list(team)
    game.trip = {"level": level, "seed": game.rng.randrange(1 << 30), "n": 0, "clock": 0.0, "nerve": [ENERGY] * len(team), "plan": [],
                 "form": form, "coins": 0, "food": {}, "pack": pack, "met": False, "joined": None, "event": None, "news": []}
    game.trip["plan"] = plan(game.trip, max(contest.fit(p)["focus"] for p in team))
    return True


def plan(trip, focus):
    """What they will come across, in order.  Good eyes meet more friends."""
    rng, place = random.Random(f"{trip['seed']} plan"), LEVELS[trip["level"]]
    found = [rng.choice(FINDS) if k == "find" else rng.choice(place["any"]) if k == "any" else k for k in PLAN]
    if rng.random() < FRIEND + focus / 1000:
        found[rng.choice([n for n, k in enumerate(PLAN) if k == "any"])] = "friend"
    if place["own"] and not set(found) & set(place["own"]):            # you always see what the place is known for
        found[rng.choice([n for n, k in enumerate(PLAN) if k == "any" and found[n] != "friend"])] = rng.choice(place["own"])
    return found


def give(stock, kind, n=1):
    stock[kind] = stock.get(kind, 0) + n
    if stock[kind] <= 0:
        del stock[kind]


# ------------------------------------------------------------ who they meet
def meets(trip, n):
    """The stranger at this event, the same each time you ask, or None."""
    kind, place, rng = trip["plan"][n], LEVELS[trip["level"]], random.Random(f"{trip['seed']} who {n}")
    usual = place["usual"]
    if kind in ("foe", "boss"):
        genome = genes.random_fish(rng.choice(invasion.KINDS), rng, rng.choice(("solid", "butterfly", "marble")))
        for part, colour in zip(genes.COLOURS, rng.choice(place["foes"])):
            genome[part] = [list(colour), list(colour)]
        genome["giant"] = [False, False]
        level = usual + place["edge"] if kind == "boss" else usual
        return {"name": place["boss"] if kind == "boss" else rng.choice(invasion.NAMES), "genes": genome, "nature": "Lazy", "condition": 2, "mood": 1,
                "stats": {s: max(1, level + rng.randint(-4, 4)) for s in contest.STATS}}
    if kind != "friend":
        return None
    wild = rng.random() < WILD
    genome = genes.random_fish(rng.choice(list(genes.TYPES)), rng, place["wild"] if wild else None)
    deep = trip["level"]                                    # finer ones further down
    better = rng.choices((0, 8, 18), (70 - 10 * deep, 22 + 6 * deep, 8 + 4 * deep))[0] + 12 * wild
    caps = {s: min(contest.fresh_cap(rng) + better, 125) for s in contest.STATS}
    from game import NAMES, NATURES, SEXES
    who = {"name": rng.choice(NAMES), "genes": genome, "nature": rng.choice(NATURES), "sex": rng.choice(SEXES), "wild": wild, "caps": caps,
           "stats": {s: max(1, min(usual, TRAINED) + rng.randint(-6, 6)) for s in contest.STATS}}
    who["asks"] = "coins" if wild or contest.grade(caps) in GOOD else rng.choice(("", "coins", "food"))
    who["grown"] = who["asks"] == "coins"
    return who


def cast(trip):
    """Everyone with colours of their own that is still to come."""
    found = [meets(trip, n) for n in range(trip["n"], len(trip["plan"])) if trip["plan"][n] in ("foe", "friend")]
    return found + ([trip["joined"]] if trip["joined"] else [])


def as_pet(who):
    """That stranger as a fish of yours."""
    from game import BRED, STAGES, Pet
    pet = Pet(BRED, who["name"], dict(STAGES)["adult" if who["grown"] else "juvenile"], 0, genome=who["genes"], nature=who["nature"], sex=who["sex"])
    pet.stats, pet.caps = dict(who["stats"]), dict(who["caps"])
    return pet


def price(game, who):
    """Coins it asks: a bit more than you could sell it for, but one you can't buy anywhere is a bargain."""
    return 5 * round(max(40, (.5 if who["wild"] else 1.1) * game.sell_value(as_pet(who))) / 5 + .5) if who["asks"] == "coins" else 0


def treat(game):
    """The piece of food you would offer: the cheapest they have with them, or None."""
    from game import TREATS
    return min((k for stock in (game.trip["pack"], game.trip["food"]) for k in stock if k in TREATS), key=lambda k: TREATS[k][1] / TREATS[k][2], default=None)


def can_pay(game, who):
    if who["asks"] == "food":
        return treat(game) is not None
    return game.coins + game.trip["coins"] >= price(game, who)


# ------------------------------------------------------------ the events
def standing(trip):
    return [i for i, nerve in enumerate(trip["nerve"]) if nerve > 0]


def best(game, stat):
    """Who is best at this, of those still going."""
    return max(standing(game.trip), key=lambda i: contest.fit(game.team[i])[stat])


def odds(game, i, stat):
    """How likely this one is to manage something with this stat, here."""
    return min(max(.5 + (contest.fit(game.team[i])[stat] - LEVELS[game.trip["level"]]["usual"]) / 60, .15), .95)


def brawl(game, foe, nerve, rng):
    """One after the other until someone has had enough.  Returns (their energy after it, the exchanges as
    (who of yours, its energy, the foe's, whether yours landed it)).  Nobody gets back what it lost to the one before."""
    trip = game.trip
    steps, left = [], list(trip["nerve"])
    theirs = contest.power(foe) ** contest.EDGE
    for i in standing(trip):
        pet, (condition, mood) = game.team[i], trip["form"][i]
        mine = contest.power({"stats": contest.fit(pet), "nature": pet.nature, "genes": pet.genome, "condition": condition, "mood": mood}) ** contest.EDGE
        while left[i] > 0 and nerve > 0:
            hit = rng.random() < mine / (mine + theirs)
            if hit:
                nerve = max(0, nerve - rng.randint(12, 22))
            else:
                left[i] = max(0, left[i] - rng.randint(12, 22))
            steps.append((i, left[i], nerve, hit))
    return left, steps


def settle(game):
    """What happens at the event they have reached.  It counts once it is over: finish()."""
    from game import FOUND, SNACKS, TREATS
    trip = game.trip
    kind, place, rng = trip["plan"][trip["n"]], LEVELS[trip["level"]], random.Random(f"{trip['seed']} {trip['n']}")
    event = {"kind": kind, "t": 0.0, "long": 7.0, "coins": 0, "food": None, "nerve": list(trip["nerve"]), "text": "", "after": "", "who": None}
    coins = lambda low, high: round(rng.randint(low, high) * place["coins"])
    name = lambda i: game.team[i].name
    called = lambda k: (TREATS.get(k) or SNACKS.get(k))[0].lower()
    if kind == "coins":
        i = event["by"] = rng.choice(standing(trip))
        event["coins"] = coins(7, 13)
        event["text"], event["after"] = "Something lies in the sand...", f"{name(i)} found a pouch: {event['coins']} coins!"
    elif kind == "food":
        i = event["by"] = rng.choice(standing(trip))
        sold = [k for k in TREATS if k not in FOUND]
        event["food"] = rng.choice(FOUND) if rng.random() < .04 + .02 * trip["level"] else rng.choice(("wafer", "wafer", "tubifex")) if rng.random() < .45 else rng.choice(sold)
        event["text"], event["after"] = "A basket, and it smells good...", f"{name(i)} found food: {called(event['food'])}!"
    elif kind == "trunk":
        i = event["by"] = best(game, "strength")
        event["text"] = "A fallen trunk blocks the way!"
        if rng.random() < odds(game, i, "strength") + .1 * (game.team[i].nature == "Feisty"):
            event["coins"] = coins(14, 22)
            event["after"] = f"{name(i)} pushed it aside: {event['coins']} coins under it!"
        else:
            for k in standing(trip):
                event["nerve"][k] = max(1, event["nerve"][k] - hurt(game, k, rng.randint(6, 12)))
            event["after"] = f"Too heavy for {name(i)}. They squeezed past."
    elif kind == "jelly":
        stung = [i for i in standing(trip) if rng.random() > odds(game, i, "focus")]
        for i in stung:
            event["nerve"][i] = max(1, event["nerve"][i] - hurt(game, i, rng.randint(10, 20)))
        event["text"] = "Jellyfish! Look where you swim..."
        event["after"] = "Ouch! " + " and ".join(name(i) for i in stung) + " got stung." if stung else "They slipped between them, one by one."
    elif kind == "clam":
        i = event["by"] = best(game, "agility")
        event["text"] = "A giant clam, and a pearl in it..."
        if rng.random() < odds(game, i, "agility") + .1 * (game.team[i].nature == "Zippy"):
            event["coins"] = coins(20, 30)
            event["after"] = f"{name(i)} snatched the pearl: {event['coins']} coins!"
        else:
            lost = hurt(game, i, rng.randint(12, 22))
            event["nerve"][i] = max(1, event["nerve"][i] - lost)
            event["after"] = f"Snap! It got {name(i)}: -{lost} energy."
    elif kind == "statue":
        i = event["by"] = best(game, "focus")
        event["text"] = "An old stone fish. Is it pointing at something?"
        if rng.random() < odds(game, i, "focus") + .1 * (game.team[i].nature == "Curious"):
            event["coins"] = coins(16, 24)
            event["after"] = f"{name(i)} found a hidden hoard: {event['coins']} coins!"
        else:
            event["after"] = f"It only stared back at {name(i)}."
    elif kind in ("jar", "chest"):
        stat = "focus" if kind == "jar" else "agility"
        i = event["by"] = best(game, stat)
        edge = .15 * (game.team[i].nature == ("Curious" if kind == "jar" else "Zippy"))
        won = rng.random() < odds(game, i, stat) + edge
        event["text"] = "An old jar. Is there something in it?" if kind == "jar" else "A chest is drifting off!"
        if won and kind == "jar" and rng.random() < .2:
            event["food"] = rng.choice(FOUND)
            event["after"] = f"{name(i)} looked closely: {called(event['food'])}!"
        elif won:
            event["coins"] = coins(14, 24)
            event["after"] = f"{name(i)} {'looked closely' if kind == 'jar' else 'was fast enough'}: {event['coins']} coins!"
        else:
            event["after"] = f"{name(i)} saw nothing in it." if kind == "jar" else f"{name(i)} was too slow."
    elif kind == "net":
        i = event["by"] = rng.choice(standing(trip))
        event["text"] = "Careful, a net!"
        if rng.random() < odds(game, i, "agility"):
            event["after"] = f"{name(i)} slipped through."
        else:
            lost = hurt(game, i, rng.randint(14, 26))
            event["nerve"][i] = max(1, event["nerve"][i] - lost)            # nobody gives up over a net
            event["after"] = f"{name(i)} got tangled up: -{lost} energy."
    elif kind == "thorns":
        for i in standing(trip):
            event["nerve"][i] = max(1, event["nerve"][i] - hurt(game, i, rng.randint(6, 14)))
        event["text"], event["after"] = "Thorns, and no way round!", "Ouch. They are through."
    elif kind == "rest":
        for i in standing(trip):
            event["nerve"][i] = min(ENERGY, event["nerve"][i] + NAP)
        event["text"], event["after"] = "A soft place to rest.", f"That did them good: +{NAP} energy."
    elif kind in ("foe", "boss"):
        foe = event["who"] = meets(trip, trip["n"])
        shy = [i for i in standing(trip) if game.team[i].nature == "Shy"] if kind == "foe" else []
        if shy and rng.random() < .25:
            event["by"], event["steps"], event["long"] = shy[0], [], ARRIVE + AFTER + 1
            event["text"], event["after"] = f"{foe['name']} blocks the way!", f"{name(shy[0])} knew a way round it."
        else:
            event["nerve"], event["steps"] = brawl(game, foe, BOSS_NERVE if kind == "boss" else FOE_NERVE, rng)
            event["long"] = ARRIVE + BLOW * len(event["steps"]) + AFTER + 1.5 * (kind == "boss")
            event["text"] = f"{foe['name']} {'rules these waters!' if kind == 'boss' else 'blocks the way!'}"
            if any(event["nerve"]):
                event["coins"] = coins(28, 36) if kind == "boss" else coins(6, 10)
                event["after"] = f"{foe['name']} {'is beaten' if kind == 'boss' else 'swims off'}! +{event['coins']} coins."
            else:
                event["after"] = f"{foe['name']} was too strong."
    elif trip["met"]:                          # the game was closed just after your answer
        event.update(kind="calm", long=3.0, text="On they swim.", after="On they swim.")
    else:
        who = event["who"] = meets(trip, trip["n"])
        event.update(long=ASK, answer=None, text=f"{who['name']} wants to come along!")
    return event


def hurt(game, i, harm):
    """More in a deeper place, less for a tough one."""
    return max(1, round(harm * LEVELS[game.trip["level"]]["harm"] * (1 - min(contest.fit(game.team[i])["toughness"], 150) / 200)))


def answer(game, yes):
    """Take the friendly fish along, and pay it, or let it go.  False if that can't be done."""
    trip = game.trip
    event = trip and trip["event"]
    if game.sandbox or not event or event["kind"] != "friend" or event["answer"] is not None:
        return False
    who = event["who"]
    if yes:
        if not can_pay(game, who):
            return False
        if who["asks"] == "food":
            kind = treat(game)
            give(trip["pack"] if kind in trip["pack"] else trip["food"], kind, -1)
        else:
            due = price(game, who)
            own = min(due, trip["coins"])
            trip["coins"] -= own
            game.coins -= due - own
        trip["joined"] = who
    trip["met"], event["answer"] = True, bool(yes)
    event["after"] = f"{who['name']} comes home with you!" if yes else f"{who['name']} swam on."
    event["long"] = event["t"] + GOODBYE
    return True


# ------------------------------------------------------------ time
def drift(trip):
    """Coins in each of them."""
    return round(DRIFT * LEVELS[trip["level"]]["coins"])


def drifts(trip):
    """When, on this stretch, something small drifts by."""
    rng = random.Random(f"{trip['seed']} drift {trip['n']}")
    return sorted(round(rng.uniform(5, SWIM - 2), 2) for _ in range(rng.randint(0, 2)))


def advance(game, dt, now, quiet=False):
    """Move the trip on.  Returns what happened: ("coin", None), ("event", it), ("over", it), ("home", the result).
    quiet: nobody is to be asked anything."""
    trip = game.trip
    if not trip or game.sandbox:
        return []
    for pet in game.team:
        pet.buffs = {k: left - dt for k, left in pet.buffs.items() if left > dt}
    event = trip["event"]
    if not event:
        before = trip["clock"]
        trip["clock"] = min(before + dt, SWIM)
        found = [("coin", None) for t in drifts(trip) if before < t <= trip["clock"]]
        trip["coins"] += drift(trip) * len(found)
        if trip["clock"] >= SWIM:
            trip["event"] = settle(game)
            found.append(("event", trip["event"]))
        return found
    event["t"] += dt
    if event["kind"] == "friend" and event["answer"] is None:
        if event["t"] >= (QUIET_ASK if quiet else ASK):
            answer(game, game.trip_rule == "free" and not event["who"]["asks"])
        return []
    return finish(game, now) if event["t"] >= event["long"] else []


def finish(game, now):
    """The event is over: now it counts."""
    trip = game.trip
    event, trip["event"] = trip["event"], None
    trip["coins"] += event["coins"]
    if event["food"]:
        give(trip["food"], event["food"])
    trip["nerve"] = list(event["nerve"])
    trip["news"] = (trip["news"] + [event["after"]])[-6:]
    found = [("over", event)]
    if event["kind"] == "boss" or not any(trip["nerve"]):
        return found + [("home", home(game, now))]
    trip["n"], trip["clock"] = trip["n"] + 1, 0.0
    for i in standing(trip):
        trip["nerve"][i] = min(ENERGY, trip["nerve"][i] + BREATH)
        snack(game, i)
    return found


def snack(game, i):
    """A tired fish eats packed stamina food: the smallest that will do."""
    from game import SNACKS
    trip = game.trip
    for kind in [k for k in SNACKS if k in trip["pack"]]:
        if trip["nerve"][i] >= HUNGRY_AT:
            return
        give(trip["pack"], kind, -1)
        trip["nerve"][i] = min(ENERGY, trip["nerve"][i] + SNACK * SNACKS[kind][2])
        trip["news"] = (trip["news"] + [f"{game.team[i].name} ate the {SNACKS[kind][0].lower()}."])[-6:]


def home(game, now):
    """They are back, with all they found.  A team that gave up goes into fish care."""
    from game import SNACKS
    trip, team = game.trip, game.team
    won = any(trip["nerve"])
    game.trip, game.team = None, []
    game.coins += trip["coins"]
    for stock in (trip["pack"], trip["food"]):
        for kind, n in stock.items():
            give(game.snacks if kind in SNACKS else game.food, kind, n)
    cost = 0
    for pet, nerve in zip(team, trip["nerve"]):
        pet.away = False
        if not won:
            pet.ill, before = True, game.coins
            game.put_in_care(pet, now)
            cost += before - game.coins
        elif not nerve:
            contest.spend(pet, min(TIRED, contest.stamina(pet, now)), now)
    first = won and game.trip_rank <= trip["level"]                     # the way to the next one is open
    if won:
        game.trip_rank = max(game.trip_rank, trip["level"] + 1)
    newcomer = None
    if trip["joined"]:
        who = trip["joined"]
        like = as_pet(who)
        newcomer = game.new_fish(like.kind, like.genome)
        if who["name"] not in [p.name for p in game.own]:
            newcomer.name = who["name"]
        newcomer.xp, newcomer.hunger, newcomer.sex, newcomer.nature, newcomer.stats, newcomer.caps = like.xp, like.hunger, like.sex, like.nature, like.stats, like.caps
    return {"won": won, "first": first, "level": trip["level"], "coins": trip["coins"], "food": trip["food"], "team": team, "care": cost,
            "fallen": [p for p, nerve in zip(team, trip["nerve"]) if not nerve], "newcomer": newcomer}


# ------------------------------------------------------------ saving
def write(game):
    """The trip for the save: an event half-way is begun again."""
    return game.trip and {**game.trip, "event": None, "team": [game.own.index(p) for p in game.team]}


def read_days(data):
    """When each place was explored last; what makes no sense is left out."""
    return {n: data[str(n)] for n in range(len(LEVELS)) if isinstance(data.get(str(n)), str)} if isinstance(data, dict) else {}


def read(game, data):
    """Puts a saved trip back.  A damaged one is just forgotten: its fish are home."""
    from game import NATURES, SEXES, SNACKS, TREATS, clean_name
    if not data:
        return
    try:
        whole = lambda v, top: v if type(v) is int and 0 <= v <= top else 1 // 0
        food = lambda d: {k: whole(n, 999) for k, n in d.items() if (k in SNACKS or k in TREATS) and n}
        team = [game.own[whole(i, len(game.own) - 1)] for i in data["team"]]
        level, steps = whole(data["level"], len(LEVELS) - 1), list(data["plan"])
        who = data.get("joined")
        if who:
            stats, caps = contest.read_stats(who["stats"]), contest.read_stats(who["caps"])
            genome = genes.clean(who["genes"])
            if not (stats and caps and genome) or who["nature"] not in NATURES or who["sex"] not in SEXES:
                raise ValueError("joined")
            who = {"name": clean_name(who["name"]) or "Betta", "genes": genome, "nature": who["nature"], "sex": who["sex"], "wild": bool(who["wild"]),
                   "caps": caps, "stats": stats, "asks": str(who["asks"]), "grown": bool(who["grown"])}
        trip = {"level": level, "seed": whole(data["seed"], 1 << 30), "n": whole(data["n"], len(PLAN) - 1), "plan": steps,
                "clock": min(max(float(data["clock"]), 0.0), SWIM), "nerve": [whole(v, ENERGY) for v in data["nerve"]],
                "form": [[whole(c, len(contest.CONDITIONS) - 1), whole(m, len(contest.MOODS) - 1)] for c, m in data["form"]],
                "coins": whole(data["coins"], 10 ** 7), "food": food(data["food"]), "pack": food(data["pack"]), "met": bool(data["met"]),
                "joined": who or None, "event": None, "news": [str(t) for t in data["news"]][-6:]}
        if (not 1 <= len(team) <= TEAM or len({id(p) for p in team}) < len(team) or not len(team) == len(trip["nerve"]) == len(trip["form"])
                or not any(trip["nerve"]) or len(steps) != len(PLAN) or not set(steps) <= KINDS or steps[-1] != "boss"):
            raise ValueError("trip")
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, ZeroDivisionError, OverflowError):
        return
    game.trip, game.team = trip, team
    for pet in team:
        pet.away = True

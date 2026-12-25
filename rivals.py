"""The rivals: a few named fish you keep meeting in tournaments and races.

They look the same every time, come to whatever level you compete at, get better the more often you meet,
and remember how it went.  Rules only.
"""
import random

import genes

GROW_MOST = 10             # points above the level's usual stats, at the most
GROW_BEATEN, GROW_WON = 2, 1         # what they add after losing to you, and after beating you

# lean: what they are better and worse at than the usual rival.
# lines: at the first meeting; when you beat them last time; when they beat you; then after losing and after winning
RIVALS = {
    "brutus": {"name": "Brutus", "title": "the Dock Boss", "kind": "plakat", "pattern": "dragon scale", "giant": True,
               "nature": "Feisty", "lean": {"strength": 9, "agility": -7, "toughness": 5, "focus": -3},
               "lines": ("New here? This is my dock.", "You got lucky. I've been lifting anchors.",
                         "Back for more, shrimp?", "Hmph! The current was against me.", "My dock. My rules.")},
    "zip": {"name": "Zip", "title": "the Quick", "kind": "comb", "pattern": "mustard gas",
            "nature": "Zippy", "lean": {"strength": -5, "agility": 10, "toughness": -4, "focus": 0},
            "lines": ("Hi! Bye! That's how fast I am.", "I've done nine hundred laps since last time!",
                      "Did you even see me last time?", "Whoa! I did not see that coming!", "Blink and you miss me! See you around!")},
    "cordelia": {"name": "Cordelia", "title": "Duchess of the Reef", "kind": "halfmoon", "pattern": "butterfly",
                 "nature": "Curious", "lean": {"strength": -4, "agility": 1, "toughness": -2, "focus": 9},
                 "lines": ("Charmed. Do try to keep up.", "I have forgiven you. Nearly.",
                           "Oh, it is you again. How sweet.", "Well! I shall speak to the judges.",
                           "Grace always wins, darling.")},
    "barnacle": {"name": "Old Barnacle", "title": "the Veteran", "kind": "veiltail", "pattern": "marble",
                 "nature": "Lazy", "lean": {"strength": 1, "agility": -5, "toughness": 10, "focus": 2},
                 "lines": ("I was competing before you were an egg.", "You taught this old fish a trick.",
                           "Slow and steady, young one.", "Ha! Well swum. Well swum indeed.",
                           "Patience, young one. Your day will come.")},
    "kage": {"name": "Kage", "title": "the Silent", "kind": "crowntail", "pattern": "samurai",
             "nature": "Shy", "lean": {"strength": 2, "agility": 5, "toughness": -5, "focus": 6},
             "lines": ("...", "I have studied you.", "You have not changed.", "...Impressive.", "As I foresaw.")},
    "vesper": {"name": "Vesper", "title": "the Prodigy", "kind": "rosetail", "pattern": "galaxy",
               "nature": "Greedy", "lean": {"strength": 3, "agility": 3, "toughness": 3, "focus": 3},
               "lines": ("They say I'm the future. Watch.", "Nobody beats me twice.",
                         "I'd nearly forgotten you.", "How? I never lose!", "Remember my name.")},
}
FIRST, REMATCH, AGAIN, BEATEN, WON = range(5)


def genome(key):
    """Always the same fish."""
    who = RIVALS[key]
    made = genes.random_fish(who["kind"], random.Random(f"rival {key}"), who["pattern"])
    made["giant"] = [bool(who.get("giant"))] * 2
    return made


def record(game, key):
    """How it stands between you: met before, and what they have learned from it."""
    return game.rivals.get(key) or {"grow": 0, "beaten": 0, "lost": 0, "last": ""}


def pick(game, rng, count):
    """Who turns up.  The ones you have met come more often: that is what makes them rivals."""
    left, chosen = list(RIVALS), []
    for _ in range(count):
        weights = [2 if key in game.rivals else 1 for key in left]
        chosen.append(rng.choices(left, weights)[0])
        left.remove(chosen[-1])
    return chosen


def stats(game, key, usual, rng):
    """What it can do at a level whose fish usually have this much.  It holds back among beginners."""
    grow = min(record(game, key)["grow"], 2 + usual // 8)
    return {s: min(max(usual + grow + lean + rng.randint(-2, 2), 1), 100) for s, lean in RIVALS[key]["lean"].items()}


def greeting(game, key):
    last = record(game, key)["last"]
    return RIVALS[key]["lines"][{"beaten": REMATCH, "lost": AGAIN}.get(last, FIRST)]


def met(game, key, you_won):
    """Remember it, and train for next time.  Returns what it has to say."""
    now = dict(record(game, key))
    now["beaten" if you_won else "lost"] += 1
    now["last"] = "beaten" if you_won else "lost"
    now["grow"] = min(GROW_MOST, now["grow"] + (GROW_BEATEN if you_won else GROW_WON))
    game.rivals[key] = now
    return RIVALS[key]["lines"][BEATEN if you_won else WON]


def read(data):
    """The records from the save; a damaged one is a rival you have not met."""
    kept = {}
    for key, r in data.items() if isinstance(data, dict) else ():
        try:
            if key in RIVALS and r["last"] in ("beaten", "lost") and all(type(r[k]) is int and r[k] >= 0 for k in ("grow", "beaten", "lost")):
                kept[key] = {"grow": min(r["grow"], GROW_MOST), "beaten": r["beaten"], "lost": r["lost"], "last": r["last"]}
        except (KeyError, TypeError):
            pass
    return kept

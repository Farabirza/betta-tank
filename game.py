"""Game rules only: no windows, no clock of its own (every call takes `now` in seconds)."""
import json
import os
import random

PECKISH = 30 * 60          # seconds since full
HUNGRY = 60 * 60
SICK = 4 * 60 * 60
SATED = 5 * 60             # below this the fish ignores food
GAP = 60                   # a longer silence means the PC slept or the app was closed
COIN_EVERY = 60            # one coin a minute while well fed
FOOD = {"basic": 20 * 60, "premium": 40 * 60}
STAGES = (("baby", 0), ("juvenile", 15), ("adult", 50))    # (name, meals needed)
COIN_VALUE = {"baby": 1, "juvenile": 2, "adult": 3}
MEDICINE = 20
BIG_CHANCE = 0.06          # share of dropped coins that are big ones
BIG_WORTH = 5              # a big coin is worth this many normal ones

FISH = {"blue": ("Blue betta", 0), "rainbow": ("Rainbow betta", 150),
        "redblue": ("Red-blue betta", 150), "scarlet": ("Scarlet betta", 180),
        "mustard": ("Mustard gas betta", 220), "nemo": ("Nemo koi betta", 260),
        "violet": ("Violet betta", 300), "crowntail": ("Black crowntail", 400),
        "wild": ("Wild betta", 500)}
DECOR = {"grass": ("Green plant", 30), "redplant": ("Red plant", 40),
         "rock": ("Rock", 25), "castle": ("Castle", 80)}
UPGRADES = {"premium": ("Premium food (twice as filling)", 60),
            "snail": ("Snail (collects coins)", 100)}
CATALOG = {**FISH, **UPGRADES, **DECOR}


class Game:
    def __init__(self, now):
        self.coins = 0
        self.xp = 0
        self.hunger = float(PECKISH)     # a new fish is ready for its first meal
        self.sick = False
        self.fish = "blue"
        self.owned = {"blue"}
        self.decor = {}                  # kind -> x position
        self.hotkey = "ctrl+alt+f"
        self.last = now
        self.coin_clock = 0.0
        self.told_hungry = False
        self.rng = random.Random()

    # ------------------------------------------------------------ state
    @property
    def stage(self):
        return [name for name, need in STAGES if self.xp >= need][-1]

    @property
    def mood(self):
        if self.sick:
            return "Sick"
        if self.hunger >= HUNGRY:
            return "Hungry"
        return "Peckish" if self.hunger >= PECKISH else "Full"

    def progress(self):
        for name, need in STAGES:
            if self.xp < need:
                return f"{self.stage.title()} ({self.xp}/{need} meals to {name})"
        return "Adult"

    # ------------------------------------------------------------ time
    def tick(self, now, away=False):
        """Advance to `now`; returns events: "coin", "bigcoin", "hungry", "sick".
        away: the player can't see the tank (fullscreen), so it can't get sick."""
        dt = max(0.0, now - self.last)
        self.last = now
        events = []
        if away or dt > GAP:                            # away: hunger stops at "hungry"
            self.hunger = max(self.hunger, min(self.hunger + dt, HUNGRY))
        else:
            self.hunger += dt
            if not self.sick and self.hunger >= SICK:
                self.sick = True
                events.append("sick")
            if not self.sick and self.hunger < PECKISH:
                self.coin_clock += dt
                while self.coin_clock >= COIN_EVERY:
                    self.coin_clock -= COIN_EVERY
                    events.append("bigcoin" if self.rng.random() < BIG_CHANCE else "coin")
        if self.hunger >= HUNGRY and not self.sick and not self.told_hungry:
            self.told_hungry = True
            events.append("hungry")
        return events

    # ------------------------------------------------------------ actions
    def wants_food(self):
        return not self.sick and self.hunger > SATED

    def eat(self):
        """One pellet. Returns True if the fish grew."""
        if not self.wants_food():
            return False
        before = self.stage
        self.hunger = max(0.0, self.hunger - FOOD["premium" if "premium" in self.owned else "basic"])
        self.xp += 1
        if self.hunger < HUNGRY:
            self.told_hungry = False
        return self.stage != before

    def collect(self, big=False):
        value = COIN_VALUE[self.stage] * (BIG_WORTH if big else 1)
        self.coins += value
        return value

    def cure(self):
        """Medicine costs what you can afford, so a sick fish is never stuck."""
        if not self.sick:
            return False
        self.coins -= min(MEDICINE, self.coins)
        self.sick = False
        self.hunger = float(HUNGRY)
        self.told_hungry = True
        return True

    def buy(self, item):
        price = CATALOG[item][1]
        if item in self.owned or self.coins < price:
            return False
        self.coins -= price
        self.owned.add(item)
        if item in FISH:
            self.fish = item
        return True

    def choose(self, fish):
        if fish in FISH and fish in self.owned:
            self.fish = fish

    # ------------------------------------------------------------ saving
    def save(self, path):
        data = {"coins": self.coins, "xp": self.xp, "hunger": self.hunger, "sick": self.sick,
                "fish": self.fish, "owned": sorted(self.owned), "decor": self.decor,
                "hotkey": self.hotkey, "last": self.last}
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(path + ".tmp", path)

    @classmethod
    def load(cls, path, now):
        game = cls(now)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            game.coins = max(0, int(data["coins"]))
            game.xp = max(0, int(data["xp"]))
            game.hunger = max(0.0, float(data["hunger"]))
            game.sick = bool(data["sick"])
            game.owned = {i for i in data["owned"] if i in CATALOG} | {"blue"}
            game.choose(data["fish"])
            game.decor = {k: int(v) for k, v in data["decor"].items() if k in DECOR}
            game.hotkey = str(data["hotkey"])
            game.last = float(data["last"])
        except FileNotFoundError:
            return cls(now)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            os.replace(path, path + ".bak")           # keep the damaged file for rescue
            return cls(now)
        away = max(0.0, now - game.last)               # closing the app never makes it sick
        game.hunger = max(game.hunger, min(game.hunger + away, HUNGRY))
        game.last = now
        return game

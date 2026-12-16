"""Game rules only: no windows, no clock of its own (every call takes `now` in seconds)."""
import json
import os
import random

import genes

PECKISH = 30 * 60          # seconds since full
HUNGRY = 60 * 60
SICK = 4 * 60 * 60
SATED = 5 * 60             # below this the fish ignores food
GAP = 60                   # a longer silence means the PC slept or the app was closed
COIN_EVERY = 60            # each well-fed fish drops one coin a minute
FOOD = {"basic": 20 * 60, "premium": 40 * 60}
STAGES = (("baby", 0), ("juvenile", 15), ("adult", 50))    # (name, meals needed)
COIN_VALUE = {"bronze": 1, "silver": 2, "gold": 10, "diamond": 100}
STAGE_COIN = {"juvenile": "bronze", "adult": "silver"}     # babies drop nothing
MEDICINE = 20
GOLD_CHANCE = 0.06         # share of drops that are gold instead
DIAMOND_CHANCE = 0.005     # and that are diamonds, for an adult that has earned enough
DIAMOND_AFTER = 1000       # coins a fish must have produced before it can drop one
BREED_COST = 50
BRED = "bred"              # the kind of a fish born here; its looks come from its genes
MAX_FISH = 5               # swimming at once; any number can be owned
NAME_LIMIT = 16
SIZES = (0.5, 0.75, 1.0, 1.25, 1.5)

# variety: (real-world tail / colour name, price), cheapest first.  The keys name the art folders.
FISH = {"blue": ("Royal Blue Halfmoon", 100), "scarlet": ("Super Red Halfmoon", 120),
        "crowntail": ("Black-Red Crowntail", 160), "ember": ("Red Dragon Halfmoon", 180),
        "wild": ("Wild-type Betta", 200), "platinum": ("Platinum White Crowntail", 220),
        "redblue": ("Red-Blue Marble Halfmoon", 250), "mustard": ("Mustard Gas Halfmoon", 300),
        "emerald": ("Green-Gold Halfmoon", 350), "violet": ("Purple Butterfly Rosetail", 400),
        "nemo": ("Koi Halfmoon", 500), "rainbow": ("Candy Rosetail", 600),
        "alien": ("Turquoise Alien Betta", 700), "dumbo": ("Cotton Candy Dumbo", 800),
        "sunset": ("Sunset Fire Halfmoon", 900)}
DECOR = {"grass": ("Green plant", 30), "redplant": ("Red plant", 40),
         "rock": ("Rock", 25), "castle": ("Castle", 80)}
UPGRADES = {"premium": ("Premium food (twice as filling)", 60),
            "snail": ("Snail (collects coins)", 100),
            "hermit": ("Hermit crab (a new look for the snail)", 150)}
HELPERS = {"snail": "Snail", "hermit": "Hermit crab"}      # the coin collector's looks
CATALOG = {**UPGRADES, **DECOR}     # bought once; fish can be bought again and again


def clean_name(text):
    """A typed name made safe to show: one line, short, no emoji (old Tk can't draw them)."""
    kept = "".join(c for c in str(text) if c.isprintable() and ord(c) <= 0xFFFF)
    return " ".join(kept.split())[:NAME_LIMIT].strip()


class Pet:
    """One fish you own.  Only fish that are `shown` swim, get hungry and drop coins."""

    def __init__(self, kind, name, xp=0, hunger=PECKISH, sick=False, shown=True, earned=0,
                 genome=None):
        self.kind = kind
        self.genome = genome             # None for a shop fish
        self.name = name
        self.xp = xp
        self.hunger = float(hunger)      # a new fish is ready for its first meal
        self.sick = sick
        self.shown = shown
        self.earned = earned             # worth of everything this fish has dropped
        self.coin_clock = 0.0
        self.told_hungry = False

    @property
    def type_name(self):
        return genes.title(self.genome) if self.genome else FISH[self.kind][0]

    @property
    def art(self):
        """The folder under sprites/ with this fish's pictures."""
        return f"{BRED}/{genes.art_id(self.genome)}" if self.genome else self.kind

    @property
    def genes(self):
        """What it passes on."""
        return self.genome or genes.FOUNDERS[self.kind]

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
                return f"{self.stage.title()}"
        return "Adult"

    def wants_food(self):
        return not self.sick and self.hunger > SATED


class Game:
    def __init__(self, now):
        self.coins = 0
        self.own, self.play = [], []     # your fish, and the free ones in sandbox mode
        self.sandbox = False
        self.new_fish("blue")            # you start with one
        self.owned = set()               # upgrades and decorations
        self.decor = {}                  # kind -> x position
        self.hotkey = "ctrl+alt+f"
        self.size = 1.0
        self.show_names = True
        self.sound = True                # chimes when you pick up coins
        self.helper = "snail"            # which look the coin collector wears
        self.helper_shown = True
        self.last = now
        self.rng = random.Random()

    @property
    def fish(self):
        """The fish of the mode you are in."""
        return self.play if self.sandbox else self.own

    @property
    def tank(self):
        return [p for p in self.fish if p.shown]

    def default_name(self):
        taken = {p.name for p in self.fish}
        n = 1
        while f"Betta {n}" in taken:
            n += 1
        return f"Betta {n}"

    # ------------------------------------------------------------ time
    def tick(self, now, away=False):
        """Advance to `now`; returns (event, pet) pairs: "hungry", "sick", or the coin dropped
        ("bronze", "silver", "gold", "diamond").
        away: the player can't see the tank (fullscreen), so no fish can get sick."""
        dt = max(0.0, now - self.last)
        self.last = now
        away = away or self.sandbox          # play fish never get sick or drop coins
        events = []
        for pet in self.tank:
            if away or dt > GAP:                        # away: hunger stops at "hungry"
                pet.hunger = max(pet.hunger, min(pet.hunger + dt, HUNGRY))
            else:
                pet.hunger += dt
                if not pet.sick and pet.hunger >= SICK:
                    pet.sick = True
                    events.append(("sick", pet))
                if not pet.sick and pet.hunger < PECKISH and pet.stage in STAGE_COIN:
                    pet.coin_clock += dt
                    while pet.coin_clock >= COIN_EVERY:
                        pet.coin_clock -= COIN_EVERY
                        events.append((self.drop(pet), pet))
            if pet.hunger >= HUNGRY and not pet.sick and not pet.told_hungry:
                pet.told_hungry = True
                events.append(("hungry", pet))
        return events

    def drop(self, pet):
        """Which coin a well-fed juvenile or adult produces now."""
        roll = self.rng.random()
        rich = pet.stage == "adult" and pet.earned > DIAMOND_AFTER
        if rich and roll < DIAMOND_CHANCE:
            coin = "diamond"
        elif roll > 1 - GOLD_CHANCE:
            coin = "gold"
        else:
            coin = STAGE_COIN[pet.stage]
        pet.earned += COIN_VALUE[coin]
        return coin

    # ------------------------------------------------------------ feeding and care
    def eat(self, pet):
        """One pellet. Returns True if the fish grew."""
        if not pet.wants_food():
            return False
        before = pet.stage
        pet.hunger = max(0.0, pet.hunger - FOOD["premium" if "premium" in self.owned else "basic"])
        pet.xp += 1
        if pet.hunger < HUNGRY:
            pet.told_hungry = False
        return pet.stage != before

    def cure(self, pet):
        """Medicine costs what you can afford, so a sick fish is never stuck."""
        if not pet.sick:
            return False
        self.coins -= min(MEDICINE, self.coins)
        pet.sick = False
        pet.hunger = float(HUNGRY)
        pet.told_hungry = True
        return True

    # ------------------------------------------------------------ your fish
    def new_fish(self, kind, genome=None):
        """A fish with its own stats; it waits in storage if the tank is full."""
        pet = Pet(kind, self.default_name(), shown=len(self.tank) < MAX_FISH, genome=genome)
        self.fish.append(pet)
        return pet

    def buy_fish(self, kind):
        """Returns the new fish, or None if you can't afford it."""
        price = FISH[kind][1]
        if self.sandbox or self.coins < price:
            return None
        self.coins -= price
        return self.new_fish(kind)

    # ------------------------------------------------------------ breeding
    @property
    def breed_cost(self):
        return 0 if self.sandbox else BREED_COST

    def can_parent(self, pet):
        return pet in self.fish and pet.stage == "adult" and not pet.sick

    def partners(self, pet):
        """Who this fish can have a baby with."""
        if not self.can_parent(pet):
            return []
        return [p for p in self.fish if p is not pet and self.can_parent(p)]

    def breed(self, mum, dad):
        """Returns the baby, or None if they can't or you can't afford it."""
        if dad not in self.partners(mum) or self.coins < self.breed_cost:
            return None
        self.coins -= self.breed_cost
        return self.new_fish(BRED, genes.breed(mum.genes, dad.genes, self.rng))

    # ------------------------------------------------------------ sandbox
    def set_sandbox(self, on):
        """Your own fish are paused while you play.  The first visit starts with copies of
        the fish in your tank; later visits find the sandbox as you left it."""
        if on and not self.play:
            self.play = [Pet(p.kind, p.name, p.xp, genome=p.genome) for p in self.tank]
        self.sandbox = bool(on)

    def add_free(self, kind):
        """A grown fish for the sandbox; None outside it or when its tank is full."""
        if not self.sandbox or len(self.tank) >= MAX_FISH:
            return None
        pet = self.new_fish(kind)
        pet.xp = STAGES[-1][1]
        return pet

    def can_toggle(self, pet):
        """At least one fish stays in the tank, and no more than MAX_FISH."""
        return len(self.tank) > 1 if pet.shown else len(self.tank) < MAX_FISH

    def set_shown(self, pet, shown):
        if pet.shown != shown and self.can_toggle(pet):
            pet.shown = shown
        return pet.shown == shown

    def rename(self, pet, text):
        pet.name = clean_name(text) or pet.name

    def release(self, pet):
        """Give a fish away for good. The last one in the tank stays."""
        if pet not in self.fish or (pet.shown and len(self.tank) <= 1):
            return False
        self.fish.remove(pet)
        return True

    def buy(self, item):
        """An upgrade or decoration."""
        price = CATALOG[item][1]
        if self.sandbox or item in self.owned or self.coins < price:
            return False
        if item == "hermit" and "snail" not in self.owned:      # it is a look for the snail
            return False
        self.coins -= price
        self.owned.add(item)
        if item == "hermit":
            self.helper = item                                   # and you'll want to see it
        return True

    def set_helper(self, look):
        """Choose the coin collector's look; only what you own."""
        if look == "snail" or look in HELPERS and look in self.owned:
            self.helper = look

    # ------------------------------------------------------------ saving
    def save(self, path):
        def entries(pets):
            return [{"kind": p.kind, "name": p.name, "xp": p.xp, "hunger": p.hunger,
                     "sick": p.sick, "shown": p.shown, "earned": p.earned,
                     **({"genes": p.genome} if p.genome else {})} for p in pets]

        data = {"version": 3, "coins": self.coins, "owned": sorted(self.owned), "decor": self.decor,
                "hotkey": self.hotkey, "size": self.size, "show_names": self.show_names, "sound": self.sound,
                "helper": self.helper, "helper_shown": self.helper_shown,
                "last": self.last, "fish": entries(self.own), "sandbox": entries(self.play)}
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
            game.owned = {i for i in data["owned"] if i in CATALOG}
            if data.get("version") == 3:
                entries = data["fish"]
            elif "tank" in data:                      # version 2: the fish that were swimming
                entries = data["tank"]
            else:                                     # version 1: one fish at the top level
                entries = [{**data, "kind": data["fish"]}]
            def read(entries, pets):
                for p in entries:
                    swimming = sum(q.shown for q in pets)
                    genome = genes.clean(p.get("genes")) if p["kind"] == BRED else None
                    pets.append(Pet(BRED if genome else p["kind"] if p["kind"] in FISH else "blue",
                                    clean_name(p.get("name", "")) or f"Betta {len(pets) + 1}",
                                    max(0, int(p["xp"])), max(0.0, float(p["hunger"])), bool(p["sick"]),
                                    bool(p.get("shown", True)) and swimming < MAX_FISH,
                                    max(0, int(p.get("earned", 0))), genome))
                if pets and not any(q.shown for q in pets):
                    pets[0].shown = True

            game.own = []
            read(entries, game.own)
            read(data.get("sandbox", []), game.play)
            if not game.own:
                game.new_fish("blue")
            game.decor = {k: int(v) for k, v in data["decor"].items() if k in DECOR}
            game.hotkey = str(data["hotkey"])
            game.size = data.get("size") if data.get("size") in SIZES else 1.0
            game.show_names = bool(data.get("show_names", True))
            game.sound = bool(data.get("sound", True))
            look = data.get("helper", "snail")
            game.helper = look if look == "snail" or look in HELPERS and look in game.owned else "snail"
            game.helper_shown = bool(data.get("helper_shown", True))
            game.last = float(data["last"])
        except FileNotFoundError:
            return cls(now)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            os.replace(path, path + ".bak")           # keep the damaged file for rescue
            return cls(now)
        away = max(0.0, now - game.last)               # closing the app never makes fish sick
        for pet in game.tank:
            pet.hunger = max(pet.hunger, min(pet.hunger + away, HUNGRY))
        game.last = now
        return game

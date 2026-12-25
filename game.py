"""Game rules only: no windows, no clock of its own (every call takes `now` in seconds)."""
import json
import math
import os
import random
import shutil
import time

import contest
import genes
import rivals
import shows

PECKISH = 30 * 60          # seconds since full
HUNGRY = 60 * 60
SICK = 4 * 60 * 60
SATED = 5 * 60             # below this the fish ignores food
GAP = 60                   # a longer silence means the PC slept or the app was closed
COIN_EVERY = {"juvenile": 70, "adult": 60}   # seconds between coins for a well-fed fish, by stage
COIN_JITTER = 0.25         # each wait is this much shorter or longer, so fish do not drop in step
COIN_SLOWEST = 0.6         # a fish about to turn peckish works at this share of full speed
# the pellets, each stage bought after the one before: (key, name, price, meals one counts as)
PELLETS = (("pellet", "Plain pellets", 0, 1),
           ("premium", "Premium pellets", 60, 2),
           ("protein", "Protein pellets", 300, 3),
           ("gourmet", "Gourmet pellets", 800, 4),
           ("royal", "Royal pellets", 2000, 5))
FILLS = 20 * 60            # seconds of hunger one pellet takes away, at every stage
AUTO_FEED = 20 * 60        # the auto feeder drops a pellet for a fish this long after it was full
AUTO_LATE = 28 * 60        # and if that one never reaches it, feeds it directly, before it is peckish
STAGES = (("baby", 0), ("juvenile", 15), ("adult", 50))    # (name, meals needed)
COIN_VALUE = {"bronze": 1, "silver": 2, "gold": 10, "diamond": 100}
STAGE_COIN = {"juvenile": "bronze", "adult": "silver"}     # babies drop nothing
MEDICINE = 20
# "under the weather": only rest in fish care helps
CARE_COST, CARE_TIME = 25, 30 * 60         # coins, and seconds by the clock, game open or not
ILL_EVERY = 40 * 60 * 60   # seconds in a tank you can see before a fish falls ill, on average
ILL_ROLL = 60              # how often that is decided
WELL_FOR = 12 * 60 * 60    # after fish care it stays well at least this long
GOLD_CHANCE = {"juvenile": 0.02, "adult": 0.06}            # share of drops that are gold instead
DIAMOND_CHANCE = 0.005     # and that are diamonds, for an adult that has earned enough
DIAMOND_AFTER = 1000       # coins a fish must have produced before it can drop one
BREED_COST = 50
BRED = "bred"              # the kind of a fish born here; its looks come from its genes
MYSTERY = "mystery"        # a baby that shows what it is when it grows up
MYSTERY_PRICE = 250        # never goes up
WISH_PATTERN = 8000        # a fish made to order: its type's first price, and this over the pattern's chance in 100
PRICE_RISE = 0.25          # each one bought adds this share of the first price to its type
SELL = {"juvenile": 0.25, "adult": 0.6}    # share of the type's first price
SELL_BABY = 10             # flat, so breeding and selling babies loses money
SELL_BONUS = {"marble": 1.3, "koi": 1.5, "samurai": 1.6, "dragon scale": 1.6, "galaxy": 1.8, "alien": 1.8}
SELL_GIANT = 1.3
SELL_RIBBON, SELL_RIBBONS = 0.1, 5        # each first place adds this much to a fish's value, up to 5 times
SHOW_PRIZES = {1: 250, 2: 120, 3: 60}      # coins for the top three places
SHOW_RIVALS = 5
SHOWS = 3                                  # fish shows a day, each with its own theme and rivals
EGG_TIME = 10 * 60                         # seconds from laying to hatching
FRY_TIME = 3 * 60                          # then the hatchling is a tiny fry before it is a baby
THEME_MODES = {"off": "Off", "daily": "A different wallpaper every day", "daynight": "Day and night"}
DAY_HOURS = (7, 19)                        # daytime, for "day and night"
THEME_DEFAULTS = {"day": "sunlit", "night": "moonlit"}
SELL_SHIMMER = 1.3
DAILY_COUNT = (2, 5)       # fish in today's section of the shop
DAILY_STAGES = {"baby": 1.0, "juvenile": 1.4, "adult": 2.0}     # price, as a share of the type's first
DAILY_HAGGLE = 0.15        # and then up to this much cheaper or dearer
# desktop wallpapers: (name, price, picture in background/).  One is for sale each day.
BACKGROUNDS = {
    "sunlit": ("Sunlit Seascape", 100, "Sunlit Pixel Art Underwater Seascape.png"),
    "reef": ("Tranquil Reef", 150, "Tranquil Pixel-Art Underwater Reef.png"),
    "ruins": ("Sunken Ruins", 200, "Sunken Ruins Beneath Caustic Light.png"),
    "treasure": ("Treasure Chest Ruins", 250, "Sunken Ruins and Treasure Chest.png"),
    "sunset": ("Sunset Seabed", 300, "Dreamy Pixel-Art Sunset Seabed.png"),
    "blossom": ("Cherry Blossom Garden", 400, "Serene Cherry Blossom Underwater Garden.png"),
    "moonlit": ("Moonlit Depths", 500, "Moonlit Pixel Ocean Depths.png"),
    "frozen": ("Frozen Pond", 600, "Frozen Underwater Pixel Landscape.png"),
    "crystal": ("Crystal Cavern", 700, "Mystical Crystal Cavern Underwater.png")}
START = "veiltail"         # your first fish, already a juvenile
MAX_FISH = 5               # places in a new tank; more can be bought, without limit
ROOM_PRICE = 300           # one more place in the tank
ROOM_RISE = 200            # added to the price for every place bought before
SEXES = ("male", "female")
SIGNS = {"male": "\u2642", "female": "\u2640"}
NAME_LIMIT = 16
NATURES = ("Feisty", "Shy", "Zippy", "Lazy", "Curious", "Greedy")    # personalities
# the small edge each personality has, on top of how it behaves (social.py)
PERKS = {"Feisty": {"show": 6},              # tenths of a point more for its performance in a fish show
         "Shy": {"gift": 2.0},               # once bonded, brings presents twice as often
         "Zippy": {"coins": 1.1},            # coins come a little faster
         "Lazy": {"hunger": 0.8},            # gets hungry more slowly
         "Curious": {"find": 20 * 60},       # now and then turns up a coin of its own
         "Greedy": {"bonus_meal": 4}}        # every fourth pellet counts as one meal more
LOVE_MAX, HEART = 100, 20   # affection, and how much of it makes one heart
BONDED = 3 * HEART         # from here it follows your cursor more and brings presents
LOVE_FED, LOVE_PET = 3, 2  # for a pellet you dropped, and for a click
PET_REST = 10 * 60         # seconds before another click counts
GIFT_EVERY = 45 * 60       # seconds of being well fed, between a bonded fish's presents
ORDERS = 2                 # customer orders open at once; a filled one is replaced the next day
ORDER_TYPE = 1.0           # bonus for the asked tail: this share of the type's first price
ORDER_PATTERN = 1500       # bonus for the asked pattern: this over its chance in 100
ORDER_BOTH = 1.5           # and both together are worth this much more
# daily quests, things you do yourself: (what it asks, how many, coins)
QUESTS = {"feed": ("Feed your fish {n} pellets by hand", 5, 60),
          "algae": ("Wipe off {n} patches of algae", 2, 60),
          "crab": ("Shoo the crab away", 1, 80),
          "coins": ("Pick up {n} coins yourself", 15, 50),
          "surprise": ("Open {n} surprises", 2, 80),
          "pet": ("Pet your fish {n} times", 3, 40),
          "bubbles": ("Pop {n} bubbles", 15, 30),
          "show": ("Enter a fish show", 1, 50)}
QUESTS_A_DAY = 3
ALL_QUESTS_BONUS = 100     # for finishing all of the day's
QUEST_SCALE = 10           # quests pay this many times as much at most: once for each adult in the tank
# collection rewards: (part of the book, how many, coins)
MILESTONES = (("types", 5, 100), ("types", 10, 300), ("types", 15, 1000),
              ("patterns", 4, 100), ("patterns", 8, 400), ("patterns", 11, 1000),
              ("combos", 10, 150), ("combos", 25, 400), ("combos", 50, 1000),
              ("combos", 100, 2500), ("combos", 165, 10000))
SET_REWARD = 500           # for every type in one pattern, or every pattern on one type
SURPRISES = {"bottle": (10, 40), "chest": (30, 80), "visitor": (40, 100)}     # coins inside
CHEST_TREATS, CHEST_PIECES = 0.4, 3        # a chest may hold buff food instead
SIZES = (0.5, 0.75, 1.0, 1.25, 1.5)

# type: (name, price), cheapest first.  Colours and pattern are a surprise.
FISH = {"veiltail": ("Veiltail", 100), "wild": ("Wild Type", 125), "round": ("Round Tail", 125),
        "plakat": ("Plakat", 150), "delta": ("Delta", 175), "halfmoon": ("Halfmoon", 200),
        "comb": ("Comb Tail", 225), "spade": ("Spade Tail", 250), "crowntail": ("Crowntail", 300),
        "halfsun": ("Half-sun", 350), "overhalfmoon": ("Over-halfmoon", 400), "double": ("Double Tail", 450),
        "rosetail": ("Rosetail", 500), "feathertail": ("Feathertail", 550), "dumbo": ("Dumbo", 600)}
DECOR = {"grass": ("Green plant", 30), "redplant": ("Red plant", 40),
         "rock": ("Rock", 25), "castle": ("Castle", 80)}
UPGRADES = {**{key: (name, price) for key, name, price, _ in PELLETS[1:]},
            "snail": ("Snail (collects coins)", 100),
            "hermit": ("Hermit crab (collects coins, a bit faster)", 250),
            "ghostcrab": ("Ghost crab (collects coins, the fastest)", 600),
            "autofeeder": ("Auto feeder (feeds every fish in the tank)", 1000)}
HELPERS = {"snail": "Snail", "hermit": "Hermit crab", "ghostcrab": "Ghost crab"}      # the coin collectors
PELLET = "pellet"          # the free, endless food, at whatever stage you have bought
# buff food: (name, price of a pack, pieces in it, what it does).  Bought again and again.
TREATS = {"bloodworm": ("Bloodworm", 120, 10, "coins twice as fast"),
          "brineshrimp": ("Brine shrimp", 100, 10, "far more gold coins"),
          "daphnia": ("Daphnia", 40, 10, "lively: swims fast, stays awake")}
TREAT_LIMIT = {"bloodworm": 3, "brineshrimp": 3}     # packs a day of the ones that earn coins
BUFF_TIME = 10 * 60        # seconds one piece lasts; more of the same adds to it
BUFF_MAX = 24 * 60 * 60    # no save can claim more than this
MEALWORM_REFUND = 12       # coins back for each piece of the old mealworm packs
BLOODWORM_RATE = 2.0       # coin clock speed
MURK_RATE = 0.2            # hunger speeds up this much for each patch of algae
SHRIMP_GOLD = 5            # times the usual chance of gold
CATALOG = {**UPGRADES, **DECOR}     # bought once; fish can be bought again and again


NAMES = ['Ember', 'Coral', 'Pearl', 'Misty', 'Ripple', 'Azure', 'Sunny', 'Indigo', 'Saffron', 'Nimbus', 'Tango', 'Marlin', 'Juniper', 'Opal', 'Cobalt', 'Zephyr', 'Bubbles', 'Pepper', 'Mango', 'Sapphire', 'Ruby', 'Jade', 'Onyx', 'Mochi', 'Biscuit', 'Pudding', 'Noodle', 'Sushi', 'Tofu', 'Wasabi', 'Ginger', 'Maple', 'Clover', 'Sprout', 'Pebble', 'Dusty', 'Comet', 'Nova', 'Orion', 'Luna', 'Sol', 'Aurora', 'Cinder', 'Flare', 'Blaze', 'Scarlet', 'Crimson', 'Velvet', 'Satin', 'Silk', 'Lotus', 'Marigold', 'Poppy', 'Dahlia', 'Iris', 'Willow', 'Fern', 'Basil', 'Sage', 'Mint', 'Cocoa', 'Truffle', 'Waffle', 'Pancake', 'Cricket', 'Pip', 'Finn', 'Fin', 'Flick', 'Splash', 'Gill', 'Neptune', 'Triton', 'Ariel', 'Coraline', 'Sandy', 'Skipper', 'Captain', 'Admiral', 'Duke', 'Baron', 'Pixel', 'Sparky', 'Twinkle', 'Shimmer', 'Glimmer', 'Dazzle', 'Tinsel', 'Rosie', 'Daisy', 'Penny', 'Nugget', 'Peanut', 'Cashew', 'Olive', 'Pickle', 'Bean', 'Mocha', 'Latte']      # for fish that arrive without a name


def clean_name(text):
    """A typed name made safe to show: one line, short, no emoji (old Tk can't draw them)."""
    kept = "".join(c for c in str(text) if c.isprintable() and ord(c) <= 0xFFFF)
    return " ".join(kept.split())[:NAME_LIMIT].strip()


class Pet:
    """One fish you own.  Only fish that are `shown` swim, get hungry and drop coins."""

    def __init__(self, kind, name, xp=0, hunger=PECKISH, sick=False, shown=True, earned=0,
                 genome=None, nature=None, sex=None, ribbons=0):
        self.kind = kind                 # the type it was bought as, or BRED
        self.genome = genome or genes.random_fish(kind)     # its looks and what it passes on
        self.name = name
        self.xp = xp
        self.hunger = float(hunger)      # a new fish is ready for its first meal
        self.sick = sick
        self.shown = shown
        self.earned = earned             # worth of everything this fish has dropped
        self.coin_clock = 0.0
        self.coin_need = 0.0             # seconds until its next coin (0: not chosen yet)
        self.told_hungry = False
        self.nature = nature if nature in NATURES else random.choice(NATURES)
        self.buffs = {}                  # treat -> seconds it still works
        self.sex = sex if sex in SEXES else random.choice(SEXES)
        self.ribbons = ribbons           # fish shows it has won
        self.parents = []                # their names, if it was bred here
        self.fry = 0.0                   # seconds left as a tiny fry, just hatched
        self.love = 0                    # affection for you, 0 to LOVE_MAX
        self.petted = None               # when a click last counted
        self.gift_clock = 0.0            # towards its next present, once bonded
        self.find_clock = 0.0            # towards the next coin a curious one turns up
        self.nibbles = 0                 # pellets towards a greedy one's extra meal
        self.stats = contest.fresh()     # strength, agility and so on (contest.py)
        self.stamina, self.stamina_at = float(contest.STAMINA), 0.0     # as of then; it recovers
        self.rank = 0                    # the highest tournament level it may enter
        self.trophies = {}               # "level:place" -> how many
        self.race_rank, self.race_trophies = 0, {}      # the same, for races
        self.ill = False                 # under the weather, until it has been in fish care
        self.care_until, self.well_until = 0.0, 0.0     # when that ends (0: not in care), and it can fall ill again

    def perk(self, key, usual):
        return PERKS.get(self.nature, {}).get(key, usual)

    @property
    def hearts(self):
        return self.love // HEART

    @property
    def bonded(self):
        return self.love >= BONDED

    @property
    def sign(self):
        return SIGNS[self.sex]

    @property
    def hidden(self):
        """A mystery fish that has not shown what it is yet."""
        return self.kind == MYSTERY and self.stage == "baby"

    def reveal(self):
        """A grown mystery fish is just a fish of its type."""
        if self.kind == MYSTERY and not self.hidden:
            self.kind = genes.type_of(self.genome)

    @property
    def type_name(self):
        return "Mystery Fish" if self.hidden else genes.title(self.genome)

    @property
    def painted(self):
        """The folder under sprites/ for this fish's own pictures."""
        return f"painted/{genes.art_id(self.genome)}"

    @property
    def art(self):
        """The folder it is drawn from: a mystery fish keeps its secret."""
        return "types/mystery" if self.hidden else self.painted

    @property
    def stage(self):
        return [name for name, need in STAGES if self.xp >= need][-1]

    @property
    def unfit(self):
        """Not up to anything: hungry too long, under the weather, or in fish care."""
        return self.sick or self.ill or bool(self.care_until)

    @property
    def mood(self):
        if self.care_until:
            return "In care"
        if self.sick:
            return "Sick"
        if self.ill:
            return "Unwell"
        if self.hunger >= HUNGRY:
            return "Hungry"
        return "Peckish" if self.hunger >= PECKISH else "Full"

    def progress(self):
        if self.fry > 0:
            return "Fry"
        for name, need in STAGES:
            if self.xp < need:
                return f"{self.stage.title()}"
        return "Adult"

    def growth(self):
        """(next stage, meals eaten in this one, meals it takes), or None for a grown fish."""
        for (_, start), (name, need) in zip(STAGES, STAGES[1:]):
            if self.xp < need:
                return name, self.xp - start, need - start
        return None

    def wants_food(self):
        return not self.sick and not self.care_until and self.hunger > SATED

    def gains(self, food):
        """Would this buff food do anything for it?"""
        if food in ("bloodworm", "brineshrimp"):
            return self.stage != "baby"              # babies drop no coins
        return True

    def wants(self, food):
        """Would it eat this?  Pellets when it has room; buff food whenever it helps, full or not."""
        if food == PELLET:
            return self.wants_food()
        return not self.sick and not self.care_until and self.gains(food)

    def boosts(self, between=", "):
        """"Bloodworm 8:42, Daphnia 1:05": the time each boost has left, or ""."""
        return between.join("%s %d:%02d" % (TREATS[k][0], *divmod(math.ceil(left), 60))
                            for k, left in self.buffs.items())


class SaveLocked(OSError):
    """The save file is there but can't be read now.  Starting anyway would overwrite it."""


def number(data, key, default, kind=int):
    """A number of 0 or more from the save.  A missing or damaged one costs only itself."""
    try:
        value = kind(data[key])
        return max(kind(0), value) if math.isfinite(value) else default
    except (KeyError, TypeError, ValueError, OverflowError):
        return default


def spare_name(path):
    """Where to keep a damaged save, without writing over one kept earlier."""
    name, n = path + ".bak", 2
    while os.path.exists(name):
        name, n = f"{path}.{n}.bak", n + 1
    return name


def read_save(path):
    """The text of the save.  Another program may hold it for a moment, so try a few times."""
    for wait in (0.1, 0.3, 0.6, None):
        try:
            with open(path, "rb") as f:
                return f.read()
        except FileNotFoundError:
            raise
        except OSError as error:
            if wait is None:
                raise SaveLocked(f"can't read {path}: {error}") from error
            time.sleep(wait)


def read_show(show):
    """A saved fish show.  Raises if it is damaged."""
    (what, value), result = show["theme"], show.get("result")
    saved = result
    if what not in ("pattern", "type", "trait", "colour"):
        raise ValueError(what)
    if result:
        result = {"pet": str(result["pet"]), "score": int(result["score"]), "place": int(result["place"]),
                  "prize": int(result["prize"]),
                  "board": [{"title": str(b["title"]), "score": int(b["score"]), "mine": bool(b["mine"])}
                            for b in result["board"]],
                  **({"cards": [int(c) for c in saved["cards"]], "routine": str(saved["routine"]), "slip": bool(saved["slip"])}
                     if "cards" in saved else {})}
    return {"day": str(show["day"]), "theme": [what, str(value)], "result": result or None,
            "rivals": [shows.read_rival(r) for r in show["rivals"]]}


def read_order(order):
    """A saved customer order, or None if it is damaged."""
    try:
        kind, pattern, bonus = order["type"], order["pattern"], int(order["bonus"])
        if (kind is None and pattern is None) or (kind is not None and kind not in FISH) \
                or (pattern is not None and pattern not in genes.PATTERNS) or bonus < 0:
            return None
        return {"type": kind, "pattern": pattern, "bonus": bonus}
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def read_quest(quest):
    """A saved daily quest, or None if it is damaged."""
    try:
        kind, have = quest["kind"], int(quest["have"])
        if kind not in QUESTS:
            return None
        return {"kind": kind, "have": min(max(have, 0), QUESTS[kind][1])}
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def read_fish(entry, number):
    """(kind, genome) of a saved fish.  A damaged or old entry still gets a fish."""
    kind, genome = str(entry.get("kind")), genes.clean(entry.get("genes"))
    if not genome and kind in genes.LEGACY:                  # a hand-drawn fish of old
        genome = genes.clean(genes.LEGACY[kind])
    if genome:
        return (kind if kind in (BRED, MYSTERY) else genes.type_of(genome)), genome
    kind = kind if kind in FISH else START
    return kind, genes.random_fish(kind, random.Random(f"{number}{entry.get('name')}"))


class Game:
    def __init__(self, now):
        self.coins = 0
        self.own, self.play = [], []     # your fish, and the free ones in sandbox mode
        self.sandbox = False
        self.rooms = 0                   # places bought on top of MAX_FISH
        self.rng = random.Random()
        self.starter()                   # you start with one
        self.bought = {}                 # type -> how many you ever bought, for its price
        self.owned = set()               # upgrades and decorations
        self.decor = {}                  # kind -> x position
        self.hotkey = "ctrl+alt+f"
        self.size = 1.0
        self.show_names = True
        self.sound = True                # chimes when you pick up coins
        self.hostile = True              # a crab raids the floor now and then, and algae grows
        self.murk = 0                    # patches of algae in the tank now: they make fish hungry sooner
        self.helpers_hidden = set()      # coin collectors you own but put away
        self.daily_day, self.daily = "", []      # today's fish for sale
        self.daily_background = None     # today's wallpaper for sale: {"key", "price"}, or None
        self.backgrounds = set()         # wallpapers you own
        self.wallpaper = ""              # the one on your desktop; "" is your own, from before
        self.original_wallpaper = ""     # where to find your own, to put it back
        self.food = {}                   # treat -> pieces in stock
        self.feed = PELLET               # what the feeder drops
        self.packs = {}                  # buff food -> packs bought today
        self.book = {"types": set(), "patterns": set(), "extras": set(), "combos": set()}
        self.shows = []                  # today's fish shows: {"day", "theme", "rivals", "result"}
        self.orders = []                 # customers' wishes: {"type", "pattern", "bonus"}
        self.orders_day = self.skip_day = ""      # when orders were last filled, and one last turned down
        self.quests, self.quests_day = [], ""     # today's: {"kind", "have"}
        self.finished = []               # quests just done, for the app to announce: (what, coins)
        self.rivals = {}                 # how it stands with each rival you have met (rivals.py)
        self.races = 0                   # how many you have entered: it decides who swims in the next
        self.cup = self.cup_pet = None   # the tournament under way, and your fish in it
        self.claimed = set()             # collection rewards already paid
        self.surprises = True            # bottles, chests and visitors turn up now and then
        self.theme_mode = "off"          # how wallpapers change by themselves
        self.theme_picks = {}            # "day" / "night" -> wallpaper key
        self.theme_done = ""             # the day, or time of day, the theme last chose for
        self.clutch = None               # eggs in the bubble nest: {"owner", "genes", "ready", "x"}
        self.keeper = None               # the fish that guards those eggs
        self.ill_clock = 0.0             # towards the next roll for a fish falling ill
        self.rescued = None              # where a damaged save was kept, if this one was
        self.last = now

    @property
    def fish(self):
        """The fish of the mode you are in."""
        return self.play if self.sandbox else self.own

    @property
    def tank(self):
        return [p for p in self.fish if p.shown]

    def default_name(self, rng=random):
        """A name from the library that no fish of yours wears (a number is added once they all do)."""
        taken = {p.name for p in self.fish}
        free = [n for n in NAMES if n not in taken]
        if free:
            return rng.choice(free)
        n = 2
        while True:
            for base in rng.sample(NAMES, len(NAMES)):
                if f"{base} {n}" not in taken:
                    return f"{base} {n}"
            n += 1

    def fresh_start(self, now):
        """A new game with the same settings: nothing earned, bought or raised is kept."""
        new = Game(now)
        for setting in ("hotkey", "size", "show_names", "sound", "hostile", "surprises", "original_wallpaper"):
            setattr(new, setting, getattr(self, setting))
        return new

    # ------------------------------------------------------------ tank themes
    @staticmethod
    def period(now):
        return "day" if DAY_HOURS[0] <= time.localtime(now).tm_hour < DAY_HOURS[1] else "night"

    def scheduled_wallpaper(self, now):
        """The wallpaper the theme wants now, or None for no change."""
        if self.theme_mode == "daily":
            owned = [k for k in BACKGROUNDS if k in self.backgrounds]
            when = time.localtime(now)
            return owned[(when.tm_year * 366 + when.tm_yday) % len(owned)] if owned else None
        if self.theme_mode == "daynight":
            period = self.period(now)
            key = self.theme_picks.get(period) or THEME_DEFAULTS[period]
            return key if key in self.backgrounds else None
        return None

    def theme_due(self, now):
        """The wallpaper to change to, once a day or time of day: until the next one, whatever you
        buy or pick stays, also after a restart.  None for no change."""
        key = self.scheduled_wallpaper(now)
        turn = self.period(now) if self.theme_mode == "daynight" else time.strftime("%Y-%m-%d", time.localtime(now))
        if not key or turn == self.theme_done:
            return None
        self.theme_done = turn
        return key

    def set_theme_mode(self, mode):
        if mode in THEME_MODES:
            self.theme_mode, self.theme_done = mode, ""

    def pick_for_period(self, key, now):
        """Day and night: the wallpaper you choose is the one for this time of day from now on."""
        if self.theme_mode == "daynight" and key in self.backgrounds:
            self.theme_picks[self.period(now)] = key

    # ------------------------------------------------------------ fish show
    @staticmethod
    def beauty(genome, theme=None):
        """What its looks alone are worth to the judges, before their taste (in tenths)."""
        return sum(shows.looks(genome, Game.fits(theme, genome), FISH[genes.type_of(genome)][1]))

    def standing(self, pet, theme=None, routine="glide"):
        """About what it would score with this routine today, if all goes well."""
        form = contest.form(self, pet, self.last)
        return self.beauty(pet.genome, theme) + shows.promise(pet.stats, form, routine, pet.perk("show", 0))

    @staticmethod
    def fits(theme, genome):
        """Does this fish suit today's theme, such as ("pattern", "koi")?"""
        if not theme:
            return False
        look, (what, value) = genes.phenotype(genome), theme
        return (look["pattern"] == value if what == "pattern" else genes.type_of(genome) == value if what == "type"
                else bool(look[value]) if what == "trait" else genes.colour_name(look["body"]) == value)

    @staticmethod
    def theme_name(theme):
        what, value = theme
        return {"pattern": f"Best {value.title()} pattern", "type": f"Best {genes.TYPE_NAMES.get(value, value)}",
                "trait": f"Best {value.title()}", "colour": f"Best {value} fish"}[what]

    @staticmethod
    def make_show(day, n):
        """Show number n (from 0) of a day, the same for everyone.  A day's themes all differ."""
        themes = ([("pattern", p) for p in genes.PATTERNS if p != "solid"] + [("type", k) for k in genes.TYPES] +
                  [("trait", "giant"), ("trait", "shimmer")] +
                  [("colour", c) for c in ("Red", "Blue", "Black", "White", "Yellow", "Green", "Orange")])
        for i in range(n + 1):
            rng = random.Random(f"show{day}" + (f"#{i}" if i else ""))
            theme = rng.choice(themes)
            themes.remove(theme)
        others = []
        for name in rng.sample(NAMES, SHOW_RIVALS - 1):
            genome = genes.random_fish(rng.choice(list(FISH)), rng)
            others.append(shows.rival(genome, name, Game.fits(theme, genome), FISH[genes.type_of(genome)][1], rng))
        keys = list(rivals.RIVALS)                    # and one you know
        key = rng.choices(keys, [3 if k == "cordelia" else 1 for k in keys])[0]
        genome = rivals.genome(key)
        others.insert(rng.randrange(SHOW_RIVALS), shows.rival(genome, rivals.RIVALS[key]["name"], Game.fits(theme, genome),
                                                              FISH[genes.type_of(genome)][1], rng, key))
        return {"day": day, "theme": list(theme), "rivals": others, "result": None}

    def refresh_shows(self, now):
        """New shows each day (your PC's date).  True if they changed."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        for n, s in enumerate(self.shows):                      # still open from before there were judges
            if s["day"] == day and not s["result"] and not all("cards" in r for r in s["rivals"]):
                self.shows[n] = self.make_show(day, n)
        if self.shows and self.shows[0]["day"] == day and len(self.shows) == SHOWS:
            return False
        kept = [s for s in self.shows if s["day"] == day]       # a save from when there was one a day
        self.shows = kept + [self.make_show(day, n) for n in range(len(kept), SHOWS)]
        return True

    def can_enter(self, pet, n=0):
        """Each show takes one fish of yours; the same fish may go to all of them."""
        return (not self.sandbox and pet in self.own and pet.shown and pet.stage == "adult" and not pet.unfit
                and pet.hunger < PECKISH and n < len(self.shows) and not self.shows[n]["result"])

    def look_cards(self, pet, n=0):
        """What the first two judges give it.  Their taste is fixed by the show and the fish."""
        show, genome = self.shows[n], pet.genome
        return shows.looks(genome, self.fits(show["theme"], genome), FISH[genes.type_of(genome)][1],
                           shows.tastes(f"{show['day']}{genes.art_id(genome)}#{n}"))

    def enter_show(self, pet, n=0, routine="glide"):
        """Judge this fish against a show's rivals; pays the prize.  None if it can't enter."""
        if not self.can_enter(pet, n) or routine not in shows.ROUTINES:
            return None
        show = self.shows[n]
        show["rivals"] = [shows.learned(r, self) for r in show["rivals"]]
        act, slipped = shows.perform(pet.stats, contest.form(self, pet, self.last), routine, pet.perk("show", 0), self.rng)
        cards = [*self.look_cards(pet, n), act]
        score = sum(cards)
        place = 1 + sum(r["score"] > score for r in show["rivals"])
        prize = SHOW_PRIZES.get(place, 0)
        self.coins += prize
        self.progress_quest("show")
        if place == 1:
            pet.ribbons += 1
        board = sorted([{"title": r["title"], "score": r["score"], "mine": False} for r in show["rivals"]] +
                       [{"title": f"{pet.name} ({genes.title(pet.genome)})", "score": score, "mine": True}],
                       key=lambda b: (-b["score"], not b["mine"]))
        show["result"] = {"pet": pet.name, "score": score, "place": place, "prize": prize, "board": board,
                          "cards": cards, "routine": routine, "slip": slipped}
        said = None
        for r in show["rivals"]:
            if r.get("rival"):
                said = r["name"], rivals.greeting(self, r["rival"]), rivals.met(self, r["rival"], score >= r["score"])
        return {**show["result"], "said": said, "genes": pet.genome}

    # ------------------------------------------------------------ collection book
    def discover(self):
        """Write every look your fish have into the book (sandbox fish never count).
        Returns what is new: names of types, patterns and special traits, not combinations."""
        found = []
        for pet in self.own:
            if pet.hidden:                       # a mystery fish keeps its secret
                continue
            look, kind = genes.phenotype(pet.genome), genes.type_of(pet.genome)
            for part, key, name in (("types", kind, genes.TYPE_NAMES[kind]),
                                    ("patterns", look["pattern"], look["pattern"].title() + " pattern"),
                                    ("extras", "shimmer" if look["shimmer"] else None, "Shimmer"),
                                    ("extras", "giant" if look["giant"] else None, "Giant")):
                if key and key not in self.book[part]:
                    self.book[part].add(key)
                    found.append(name)
            self.book["combos"].add(f"{kind}|{look['pattern']}")
        return found

    @staticmethod
    def book_size():
        """How many combinations of type and pattern there are to find."""
        return len(genes.TYPES) * len(genes.PATTERNS)

    def rewards(self):
        """[(key, what, how many you have, how many it takes, coins)]: the collection's milestones."""
        rows = [(f"{part}{need}", f"{need} {'combinations' if part == 'combos' else part}",
                 len(self.book[part]), need, coins) for part, need, coins in MILESTONES]
        for pattern in genes.PATTERNS:
            have = sum(f"{kind}|{pattern}" in self.book["combos"] for kind in genes.TYPES)
            rows.append((f"pattern:{pattern}", f"Every type in {pattern.title()}", have, len(genes.TYPES), SET_REWARD))
        for kind in genes.TYPES:
            have = sum(f"{kind}|{pattern}" in self.book["combos"] for pattern in genes.PATTERNS)
            rows.append((f"type:{kind}", f"Every pattern on a {genes.TYPE_NAMES[kind]}", have,
                         len(genes.PATTERNS), SET_REWARD))
        return rows

    def claim_rewards(self):
        """Pay for every milestone reached and not yet paid.  Returns [(what, coins)]."""
        if self.sandbox:
            return []
        paid = []
        for key, what, have, need, coins in self.rewards():
            if have >= need and key not in self.claimed:
                self.claimed.add(key)
                self.coins += coins
                paid.append((what, coins))
        return paid

    # ------------------------------------------------------------ daily quests
    def possible(self, kind):
        """Could you do this today?"""
        if kind in ("algae", "crab"):
            return self.hostile
        if kind == "surprise":
            return self.surprises
        if kind == "coins":
            return any(p.shown and p.stage in STAGE_COIN for p in self.own)
        if kind == "show":
            day = self.quests_day
            entered = len(self.shows) == SHOWS and all(s["day"] == day and s["result"] for s in self.shows)
            return not entered and any(p.stage == "adult" for p in self.own)
        return True

    def refresh_quests(self, now):
        """New quests each day (your PC's date); one you have switched off is swapped for another.
        True on a new day."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        new = day != self.quests_day
        if new:
            self.quests, self.quests_day = [], day
        else:           # unfinished ones that a setting now rules out
            self.quests = [q for q in self.quests if self.quest_done(q) or self.possible(q["kind"])]
        taken = {q["kind"] for q in self.quests}
        free = [k for k in QUESTS if k not in taken and self.possible(k)]
        count = max(0, min(QUESTS_A_DAY - len(self.quests), len(free)))
        self.quests += [{"kind": k, "have": 0} for k in self.rng.sample(free, count)]
        return new

    @staticmethod
    def quest_name(quest):
        text, need, _ = QUESTS[quest["kind"]]
        return text.format(n=need)

    @staticmethod
    def quest_done(quest):
        return quest["have"] >= QUESTS[quest["kind"]][1]

    @property
    def quest_scale(self):
        """How many times their first pay quests are worth now, so they keep up with what your fish earn."""
        return min(max(1, sum(p.shown and p.stage == "adult" for p in self.own)), QUEST_SCALE)

    def progress_quest(self, kind):
        """You did one of these.  Pays as soon as a quest is done."""
        if self.sandbox:
            return
        for quest in self.quests:
            if quest["kind"] == kind and not self.quest_done(quest):
                quest["have"] += 1
                if self.quest_done(quest):
                    coins = QUESTS[kind][2] * self.quest_scale
                    self.coins += coins
                    self.finished.append((self.quest_name(quest), coins))
                    if len(self.quests) == QUESTS_A_DAY and all(map(self.quest_done, self.quests)):
                        bonus = ALL_QUESTS_BONUS * self.quest_scale
                        self.coins += bonus
                        self.finished.append(("all of today's quests", bonus))

    # ------------------------------------------------------------ customer orders
    def new_order(self, plain):
        """A wish some fish could grant.  plain: ask for one thing only, else for tail and pattern."""
        while True:
            genome = genes.random_fish(self.rng.choice(list(FISH)), self.rng)
            kind, pattern = genes.type_of(genome), genes.phenotype(genome)["pattern"]
            if plain:
                kind, pattern = (None, pattern) if pattern != "solid" and self.rng.random() < 0.5 else (kind, None)
            elif pattern == "solid":
                continue
            bonus = FISH[kind][1] * ORDER_TYPE if kind else 0
            bonus += ORDER_PATTERN / genes.RARITY[pattern] if pattern else 0
            bonus *= ORDER_BOTH if kind and pattern else 1
            order = {"type": kind, "pattern": pattern, "bonus": 5 * round(bonus / 5)}
            if all((o["type"], o["pattern"]) != (kind, pattern) for o in self.orders):
                return order

    def refresh_orders(self, now):
        """Fill empty places once a day (your PC's date).  True if a new order came in."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if day == self.orders_day:
            return False
        self.orders_day, before = day, len(self.orders)
        while len(self.orders) < ORDERS:
            easy = not any(None in (o["type"], o["pattern"]) for o in self.orders)
            self.orders.append(self.new_order(easy))
        return len(self.orders) > before

    def can_skip(self, now):
        return self.skip_day != time.strftime("%Y-%m-%d", time.localtime(now))

    def skip_order(self, order, now):
        """Turn one down for another, once a day.  True if it was replaced."""
        if self.sandbox or order not in self.orders or not self.can_skip(now):
            return False
        at = self.orders.index(order)
        self.orders[at] = self.new_order(None in (order["type"], order["pattern"]))
        self.skip_day = time.strftime("%Y-%m-%d", time.localtime(now))
        return True

    @staticmethod
    def order_name(order):
        words = [order["pattern"].title()] if order["pattern"] else []
        words.append(genes.TYPE_NAMES[order["type"]] if order["type"] else "fish")
        return " ".join(words)

    def matches(self, pet, order):
        """Would the customer take this fish?  A healthy adult of your own that is what they asked for."""
        if self.sandbox or pet not in self.own or pet.stage != "adult" or pet.unfit:
            return False
        return (order["type"] in (None, genes.type_of(pet.genome))
                and order["pattern"] in (None, genes.phenotype(pet.genome)["pattern"]))

    def order_pay(self, pet, order):
        return self.sell_value(pet) + order["bonus"]       # always better than selling

    def fill_order(self, pet, order):
        """Hand the fish over.  Returns the coins paid, or 0 if it can't go."""
        if order not in self.orders or not self.matches(pet, order):
            return 0
        pay = self.order_pay(pet, order)
        if not self.release(pet):
            return 0
        self.orders.remove(order)
        self.coins += pay
        return pay

    # ------------------------------------------------------------ affection and surprises
    def fed_by_hand(self, pet):
        """A pellet you dropped.  True if that earned a new heart."""
        self.progress_quest("feed")
        return self._love(pet, LOVE_FED)

    def pet_fish(self, pet, now):
        """A click on the fish, which counts now and then.  True if that earned a new heart."""
        if pet.petted is not None and now - pet.petted < PET_REST:
            return False
        pet.petted = now
        self.progress_quest("pet")
        return self._love(pet, LOVE_PET)

    def _love(self, pet, amount):
        if self.sandbox:
            return False
        before = pet.hearts
        pet.love = min(LOVE_MAX, pet.love + amount)
        return pet.hearts > before

    def open_surprise(self, kind):
        """(coins, buff food or None): what was inside."""
        if self.sandbox or kind not in SURPRISES:
            return 0, None
        self.progress_quest("surprise")
        if kind == "chest" and self.rng.random() < CHEST_TREATS:
            treat = self.rng.choice(list(TREATS))
            self.food[treat] = self.food.get(treat, 0) + CHEST_PIECES
            return 0, treat
        coins = self.rng.randint(*SURPRISES[kind])
        self.coins += coins
        return coins, None

    # ------------------------------------------------------------ time
    def tick(self, now, away=False, watched=False):
        """Advance to `now`; returns (event, pet) pairs: "hungry", "sick", or the coin dropped
        ("bronze", "silver", "gold", "diamond"), "grown" out of the fry stage, or "grew" a stage or
        "surprise" (a mystery fish did) on a meal from the auto feeder.
        away: the player can't see the tank (fullscreen), so no fish can get sick.
        watched: the tank is on screen, so the auto feeder asks for a real pellet ("feed")."""
        dt = max(0.0, now - self.last)
        self.last = now
        events = []
        if self.sandbox:                     # play fish are never hungry and drop nothing
            for pet in self.fish:
                pet.hunger, pet.sick = 0.0, False
            return events
        for pet in self.own:
            if pet.care_until and now >= pet.care_until:
                self.recover(pet, now)
                events.append(("well", pet))
        if watched and not away and dt <= GAP:
            events += self.weather(now, dt)
        for pet in self.tank:
            if pet.care_until:                          # looked after: everything else waits
                continue
            gone = away or dt > GAP
            if gone:                                    # hunger stops at "hungry"
                pet.hunger = max(pet.hunger, min(pet.hunger + dt * pet.perk("hunger", 1), HUNGRY))
            else:
                pet.hunger += dt * (1 + MURK_RATE * self.murk) * pet.perk("hunger", 1)
            if "autofeeder" in self.owned and pet.wants_food() and pet.hunger >= AUTO_FEED:
                if watched and not gone and pet.hunger < AUTO_LATE:
                    events.append(("feed", pet))
                else:
                    events += self.auto_feed(pet)
            if not gone:
                if not pet.sick and pet.hunger >= SICK:
                    pet.sick = True
                    events.append(("sick", pet))
                if not pet.unfit and pet.hunger < PECKISH and pet.stage in STAGE_COIN:
                    if not pet.coin_need:                   # first time: start part-way through
                        pet.coin_need = self.coin_wait(pet)
                        pet.coin_clock += self.rng.uniform(0, pet.coin_need * 0.6)
                    fed = 1 - pet.hunger / PECKISH          # a fuller fish works faster
                    pet.coin_clock += dt * (COIN_SLOWEST + (1 - COIN_SLOWEST) * fed) * (
                        BLOODWORM_RATE if "bloodworm" in pet.buffs else 1) * pet.perk("coins", 1)
                    while pet.coin_clock >= pet.coin_need:
                        pet.coin_clock -= pet.coin_need
                        pet.coin_need = self.coin_wait(pet)
                        events.append((self.drop(pet), pet))
                if not pet.unfit and pet.hunger < PECKISH:
                    events += self.extras(pet, dt)
                pet.buffs = {k: left - dt for k, left in pet.buffs.items() if left > dt}
                if pet.fry > 0:
                    pet.fry = max(0.0, pet.fry - dt)
                    if not pet.fry:
                        events.append(("grown", pet))
            if pet.hunger >= HUNGRY and not pet.sick and not pet.told_hungry:
                pet.told_hungry = True
                events.append(("hungry", pet))
        return events

    # ------------------------------------------------------------ under the weather
    def weather(self, now, dt):
        """Now and then a fish falls ill, sooner in dirty water or when it is run down.  Never two at once,
        and never one that guards eggs or is in a tournament.  Returns events."""
        self.ill_clock += dt
        if self.ill_clock < ILL_ROLL:
            return []
        self.ill_clock = 0.0
        if any(p.ill or p.care_until for p in self.own):
            return []
        for pet in self.tank:
            if (pet.unfit or pet.stage == "baby" or now < pet.well_until or pet is self.cup_pet
                    or (self.clutch and pet is self.keeper)):
                continue
            condition, _ = contest.form(self, pet, now)
            odds = (2 if self.murk >= 3 else 1) * (2 if pet.mood != "Full" else 1) * (2, 1.3, 1, .8, .5)[condition]
            if self.rng.random() < odds * ILL_ROLL / ILL_EVERY:
                pet.ill = True
                return [("ill", pet)]
        return []

    def care_price(self):
        """Fish care costs what you can afford, like medicine."""
        return min(CARE_COST, self.coins)

    def put_in_care(self, pet, now):
        """It rests in its place in the tank until it is well."""
        if self.sandbox or pet not in self.own or not pet.ill or pet.care_until:
            return False
        self.coins -= self.care_price()
        pet.care_until = now + CARE_TIME
        return True

    def recover(self, pet, now):
        """Rested and fed (it may have been done for a while when you come back)."""
        pet.hunger = min(max(0.0, now - pet.care_until), float(HUNGRY))
        pet.sick = pet.ill = pet.told_hungry = False
        pet.care_until, pet.well_until = 0.0, now + WELL_FOR

    def extras(self, pet, dt):
        """A well-fed fish's presents and lucky finds."""
        events = []
        if pet.bonded:
            pet.gift_clock += dt * pet.perk("gift", 1)
            if pet.gift_clock >= GIFT_EVERY:
                pet.gift_clock = 0.0
                pet.earned += COIN_VALUE["gold"]
                events.append(("gift", pet))
        every = pet.perk("find", 0)
        if every and pet.stage in STAGE_COIN:             # babies never bring coins of their own
            pet.find_clock += dt
            if pet.find_clock >= every:
                pet.find_clock = 0.0
                pet.earned += COIN_VALUE["silver"]
                events.append(("find", pet))
        return events

    def auto_feed(self, pet):
        """Feed it directly, when no pellet can fall to it.  Returns events."""
        events = []
        while pet.wants_food() and pet.hunger >= AUTO_FEED:
            secret = pet.hidden
            if self.eat(pet):
                events.append(("surprise" if secret else "grew", pet))
        return events

    def coin_wait(self, pet):
        """How long this fish's next coin takes: its stage, give or take a little."""
        return COIN_EVERY[pet.stage] * self.rng.uniform(1 - COIN_JITTER, 1 + COIN_JITTER)

    def drop(self, pet):
        """Which coin a well-fed juvenile or adult produces now."""
        roll = self.rng.random()
        rich = pet.stage == "adult" and pet.earned > DIAMOND_AFTER
        if rich and roll < DIAMOND_CHANCE:
            coin = "diamond"
        elif roll > 1 - GOLD_CHANCE[pet.stage] * (SHRIMP_GOLD if "brineshrimp" in pet.buffs else 1):
            coin = "gold"
        else:
            coin = STAGE_COIN[pet.stage]
        pet.earned += COIN_VALUE[coin]
        return coin

    # ------------------------------------------------------------ feeding and care
    def eat(self, pet, food=PELLET):
        """One piece of food. Returns True if the fish grew.
        Buff food only adds to its boost: it is no meal."""
        if not pet.wants(food):
            return False
        if food != PELLET:
            pet.buffs[food] = min(pet.buffs.get(food, 0) + BUFF_TIME, BUFF_MAX)
            return False
        before = pet.stage
        meals = self.pellet[3]
        every = pet.perk("bonus_meal", 0)
        if every:
            pet.nibbles = (pet.nibbles + 1) % every
            meals += not pet.nibbles
        pet.hunger = max(0.0, pet.hunger - FILLS)
        pet.xp += meals
        pet.reveal()
        if pet.hunger < HUNGRY:
            pet.told_hungry = False
        return pet.stage != before

    @property
    def pellet(self):
        """The row of PELLETS you feed with now: the best one you bought."""
        return [row for row in PELLETS if row[0] == PELLET or row[0] in self.owned][-1]

    @staticmethod
    def needs(item):
        """The upgrade to buy before this one, or None."""
        if item in ("hermit", "ghostcrab"):
            return "snail" if item == "hermit" else "hermit"
        keys = [row[0] for row in PELLETS]
        return keys[keys.index(item) - 1] if item in keys[2:] else None

    def packs_left(self, kind):
        """Packs of this you may still buy today, or None for no limit."""
        return max(0, TREAT_LIMIT[kind] - self.packs.get(kind, 0)) if kind in TREAT_LIMIT else None

    def buy_food(self, kind):
        price, pieces = TREATS[kind][1:3]
        if self.sandbox or self.coins < price or self.packs_left(kind) == 0:
            return False
        self.coins -= price
        if kind in TREAT_LIMIT:
            self.packs[kind] = self.packs.get(kind, 0) + 1
        self.food[kind] = self.food.get(kind, 0) + pieces
        self.feed = kind                                 # you bought it to use it
        return True

    def take_food(self):
        """What the feeder drops now, taken out of stock if it is a treat."""
        if self.sandbox or self.feed == PELLET:
            return PELLET
        kind = self.feed
        if self.food.get(kind, 0) < 1:
            self.feed = PELLET
            return PELLET
        self.food[kind] -= 1
        if not self.food[kind]:
            del self.food[kind]
            self.feed = PELLET
        return kind

    def return_food(self, kind):
        """A treat nobody ate goes back in the tin."""
        if kind in TREATS:
            self.food[kind] = self.food.get(kind, 0) + 1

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
        genome = genome or genes.random_fish(kind, self.rng)
        pet = Pet(kind, self.default_name(), shown=len(self.tank) < self.capacity, genome=genome,
                  nature=self.pick_nature(self.fish))
        self.fish.append(pet)
        return pet

    def pick_nature(self, pets):
        """A personality the fewest of these fish have, so a tank is a mixed bunch."""
        have = [p.nature for p in pets]
        fewest = min(have.count(n) for n in NATURES)
        return self.rng.choice([n for n in NATURES if have.count(n) == fewest])

    def starter(self):
        self.new_fish(START).xp = dict(STAGES)["juvenile"]

    def price(self, kind):
        if kind == MYSTERY:
            return MYSTERY_PRICE
        first = FISH[kind][1]
        return first + round(first * PRICE_RISE * self.bought.get(kind, 0))

    def buy_fish(self, kind):
        """Returns the new fish, or None if you can't afford it."""
        price = self.price(kind)
        if self.sandbox or self.coins < price:
            return None
        self.coins -= price
        if kind == MYSTERY:                               # stays a baby: its colours are the surprise
            return self.new_fish(MYSTERY, genes.random_fish(self.rng.choice(list(FISH)), self.rng))
        self.bought[kind] = self.bought.get(kind, 0) + 1
        pet = self.new_fish(kind)
        pet.xp = dict(STAGES)["juvenile"]                 # shop fish arrive half grown
        return pet

    # ------------------------------------------------------------ fish made to order
    @staticmethod
    def wish_price(kind, pattern):
        """Rare ones cost more than any customer pays for them: they are for keeping."""
        return 5 * round((FISH[kind][1] + WISH_PATTERN / genes.RARITY[pattern]) / 5)

    def next_wish(self):
        """The cheapest (type, pattern) your Collection book still misses, or None if it is full."""
        missing = [(k, p) for k in FISH for p in genes.PATTERNS if f"{k}|{p}" not in self.book["combos"]]
        return min(missing, key=lambda wish: self.wish_price(*wish), default=None)

    def buy_wish(self, kind, pattern):
        """A juvenile of exactly this type and pattern.  None if you can't afford it."""
        price = self.wish_price(kind, pattern)
        if self.sandbox or self.coins < price:
            return None
        self.coins -= price
        pet = self.new_fish(kind, genes.random_fish(kind, self.rng, pattern))
        pet.xp = dict(STAGES)["juvenile"]
        return pet

    @staticmethod
    def worth(genome):
        """What a fish with these looks is worth: its type's first price, and more for rare traits."""
        look = genes.phenotype(genome)
        value = FISH[genes.type_of(genome)][1] * SELL_BONUS.get(look["pattern"], 1)
        return value * (SELL_SHIMMER if look["shimmer"] else 1) * (SELL_GIANT if look["giant"] else 1)

    def sell_value(self, pet):
        if pet.stage == "baby":                # also keeps a mystery fish's secret
            return SELL_BABY
        value = self.worth(pet.genome) * SELL[pet.stage]
        value *= 1 + SELL_RIBBON * min(pet.ribbons, SELL_RIBBONS)
        return round(value)

    def sell(self, pet):
        """Returns the coins paid, or 0 if it can't be sold."""
        if self.sandbox:
            return 0
        value = self.sell_value(pet)
        if not self.release(pet):
            return 0
        self.coins += value
        return value

    # ------------------------------------------------------------ room in the tank
    @property
    def capacity(self):
        return MAX_FISH + self.rooms

    @property
    def room_price(self):
        return ROOM_PRICE + ROOM_RISE * self.rooms

    def buy_room(self):
        if self.sandbox or self.coins < self.room_price:
            return False
        self.coins -= self.room_price
        self.rooms += 1
        return True

    # ------------------------------------------------------------ breeding
    @property
    def breed_cost(self):
        return 0 if self.sandbox else BREED_COST

    def can_parent(self, pet):
        return pet in self.fish and pet.stage == "adult" and not pet.unfit

    def partners(self, pet):
        """Who this fish can have a baby with."""
        if not self.can_parent(pet):
            return []
        return [p for p in self.fish if p.sex != pet.sex and self.can_parent(p)]

    def breed(self, mum, dad):
        """Returns the baby, or None if they can't or you can't afford it."""
        if dad not in self.partners(mum) or self.coins < self.breed_cost:
            return None
        self.coins -= self.breed_cost
        baby = self.new_fish(BRED, genes.breed(mum.genome, dad.genome, self.rng))
        baby.stats = contest.inherit(mum.stats, dad.stats, self.rng)
        baby.parents = [mum.name, dad.name]
        return baby

    def code_price(self, genome):
        """A fish from a code costs what it is worth, so copies can't be sold on at a profit."""
        return 0 if self.sandbox else 5 * round(self.worth(genome) / 5)

    def adopt(self, genome):
        """A fish from a shared code, as a baby.  None if you can't afford it (free in the sandbox)."""
        if not genome or self.coins < self.code_price(genome):
            return None
        self.coins -= self.code_price(genome)
        return self.new_fish(BRED, genome)

    def lay(self, owner, partner, now, x, cost=0):
        """A pair spawn in the owner's nest, and the eggs take a while.  Free in a nest the
        pair built; `cost` is for breeding on request.  None if they can't (or can't pay)."""
        if (self.sandbox or self.clutch or not owner.shown or not partner.shown
                or partner not in self.partners(owner) or self.coins < cost):
            return None
        self.coins -= cost
        self.keeper = owner
        self.clutch = {"owner": owner.name, "genes": genes.breed(owner.genome, partner.genome, self.rng),
                       "ready": now + EGG_TIME, "x": int(x), "parents": [owner.name, partner.name],
                       "stats": contest.inherit(owner.stats, partner.stats, self.rng)}
        return self.clutch

    def hatch(self, now):
        """The baby, once the eggs are ready (they wait while you are in the sandbox)."""
        if self.sandbox or not self.clutch or now < self.clutch["ready"]:
            return None
        baby = self.new_fish(BRED, self.clutch["genes"])
        baby.fry, baby.parents = FRY_TIME, self.clutch["parents"]
        baby.stats = self.clutch.get("stats") or baby.stats
        self.clutch = self.keeper = None
        return baby

    def egg_progress(self, now):
        return 0.0 if not self.clutch else max(0.0, min(1.0, 1 - (self.clutch["ready"] - now) / EGG_TIME))

    # ------------------------------------------------------------ sandbox
    def set_sandbox(self, on):
        """Your own fish are paused while you play.  The first visit starts with copies of
        the fish in your tank; later visits find the sandbox as you left it."""
        if on and not self.play:
            # a copy of a mystery fish gets other genes, or it would give the secret away
            self.play = [Pet(p.kind, p.name, p.xp, nature=p.nature, sex=p.sex, genome=genes.random_fish(
                             self.rng.choice(list(FISH)), self.rng) if p.hidden else p.genome)
                         for p in self.tank]
        self.sandbox = bool(on)
        if on:
            for pet in self.play:
                pet.hunger, pet.sick = 0.0, False

    def add_free(self, kind):
        """A grown fish for the sandbox; None outside it or when its tank is full."""
        if not self.sandbox or len(self.tank) >= self.capacity:
            return None
        pet = self.new_fish(kind)
        pet.xp, pet.hunger = STAGES[-1][1], 0.0
        return pet

    def set_stage(self, pet, stage):
        """Sandbox only: make a fish a baby, juvenile or adult."""
        if not self.sandbox or pet not in self.play:
            return False
        pet.xp = dict(STAGES)[stage]
        pet.reveal()
        return True

    def set_giant(self, pet, on):
        """Sandbox only: make a fish a giant, or not."""
        if not self.sandbox or pet not in self.play:
            return False
        pet.genome = {**pet.genome, "giant": [bool(on)] * 2}
        return True

    def set_look(self, pet, body, fin, accent, pattern):
        """Sandbox only: choose a fish's colours and pattern."""
        if not self.sandbox or pet not in self.play or pet.hidden:
            return False
        genome = genes.clean(genes.repaint(pet.genome, body, fin, accent, pattern))
        if genome:
            pet.genome = genome            # a new dict: copies of your fish share the old one
        return bool(genome)

    def can_toggle(self, pet):
        """At least one fish stays in the tank, and no more than it has places for."""
        return len(self.tank) > 1 if pet.shown else len(self.tank) < self.capacity

    def set_shown(self, pet, shown):
        if pet.shown != shown and self.can_toggle(pet):
            pet.shown = shown
        return pet.shown == shown

    def randomize_look(self, pet, rng=random):
        """Sandbox only: new random colours and pattern, keeping the fish's shape."""
        if not self.sandbox or pet not in self.play or pet.hidden:
            return False
        look = genes.phenotype(genes.random_fish(genes.type_of(pet.genome), rng))
        return self.set_look(pet, look["body"], look["fin"], look["accent"], look["pattern"])

    def rename(self, pet, text):
        pet.name = clean_name(text) or pet.name
        if self.clutch and pet is self.keeper:
            self.clutch["owner"] = pet.name

    def release(self, pet):
        """Give a fish away for good. The last one in the tank stays."""
        if pet not in self.fish or (pet.shown and len(self.tank) <= 1):
            return False
        self.fish.remove(pet)
        if pet is self.cup_pet:                       # gone: it can't finish its tournament
            self.cup = self.cup_pet = None
        return True

    def buy(self, item):
        """An upgrade or decoration."""
        price = CATALOG[item][1]
        if self.sandbox or item in self.owned or self.coins < price:
            return False
        if self.needs(item) and self.needs(item) not in self.owned:
            return False
        self.coins -= price
        self.owned.add(item)
        self.helpers_hidden.discard(item)
        return True

    @property
    def helpers(self):
        """The coin collectors that are out."""
        return [k for k in HELPERS if k in self.owned and k not in self.helpers_hidden]

    def show_helper(self, kind, on):
        if on:
            self.helpers_hidden.discard(kind)
        elif kind in HELPERS:
            self.helpers_hidden.add(kind)

    # ------------------------------------------------------------ today's fish
    def refresh_daily(self, now):
        """New fish for sale once a day (your PC's date), and the pack limits start over.  True if they changed."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if day == self.daily_day:
            return False
        self.daily_day, self.daily = day, [self.offer() for _ in range(self.rng.randint(*DAILY_COUNT))]
        self.daily_background = self.offer_background()
        self.packs = {}
        return True

    def offer(self):
        genome = genes.random_fish(self.rng.choice(list(FISH)), self.rng)
        stage = self.rng.choice(list(DAILY_STAGES))
        price = self.worth(genome) * DAILY_STAGES[stage] * self.rng.uniform(1 - DAILY_HAGGLE, 1 + DAILY_HAGGLE)
        return {"genes": genome, "stage": stage, "price": 5 * round(price / 5),
                "sex": self.rng.choice(SEXES)}

    def buy_daily(self, offer):
        """Returns the new fish, or None if it has gone or you can't afford it."""
        if self.sandbox or offer not in self.daily or self.coins < offer["price"]:
            return None
        self.coins -= offer["price"]
        self.daily.remove(offer)
        pet = self.new_fish(genes.type_of(offer["genes"]), offer["genes"])
        pet.xp, pet.sex = dict(STAGES)[offer["stage"]], offer["sex"]
        return pet

    # ------------------------------------------------------------ wallpapers
    def offer_background(self):
        """Today's wallpaper: one you don't own yet, at a price that moves a little from day to day."""
        left = [k for k in BACKGROUNDS if k not in self.backgrounds]
        if not left:
            return None
        key = self.rng.choice(left)
        price = BACKGROUNDS[key][1] * self.rng.uniform(1 - DAILY_HAGGLE, 1 + DAILY_HAGGLE)
        return {"key": key, "price": 5 * round(price / 5)}

    def buy_background(self):
        """Buys today's wallpaper and puts it on.  Returns its key, or None.  Only one is sold a day."""
        offer = self.daily_background
        if self.sandbox or not offer or self.coins < offer["price"]:
            return None
        self.coins -= offer["price"]
        self.backgrounds.add(offer["key"])
        self.daily_background = None
        self.wallpaper = offer["key"]
        return offer["key"]

    def use_wallpaper(self, key):
        """Choose one you own, or "" for your own.  False if you don't have it."""
        if key and key not in self.backgrounds:
            return False
        self.wallpaper = key
        return True

    # ------------------------------------------------------------ saving
    def save(self, path):
        def entries(pets):
            return [{"kind": p.kind, "name": p.name, "xp": p.xp, "hunger": p.hunger,
                     "sick": p.sick, "shown": p.shown, "earned": p.earned,
                     "genes": p.genome, "nature": p.nature, "buffs": p.buffs,
                     "sex": p.sex, "ribbons": p.ribbons, "parents": p.parents, "fry": p.fry, "love": p.love,
                     "gift": p.gift_clock, "find": p.find_clock, "nibbles": p.nibbles, "stats": p.stats,
                     "ill": p.ill, "care_until": p.care_until, "well_until": p.well_until,
                     "stamina": p.stamina, "stamina_at": p.stamina_at, "rank": p.rank, "trophies": p.trophies,
                     "race_rank": p.race_rank, "race_trophies": p.race_trophies} for p in pets]

        clutch = self.clutch and {**self.clutch, "keeper": self.own.index(self.keeper)
                                  if self.keeper in self.own else None}
        cup = self.cup and self.cup_pet in self.own and {**self.cup, "pet": self.own.index(self.cup_pet)}
        data = {"version": 3, "cup": cup or None, "rivals": self.rivals, "races": self.races, "coins": self.coins, "owned": sorted(self.owned), "decor": self.decor,
                "hotkey": self.hotkey, "size": self.size, "show_names": self.show_names, "sound": self.sound,
                "hostile": self.hostile,
                "helpers_hidden": sorted(self.helpers_hidden),
                "daily": {"day": self.daily_day, "offers": self.daily, "background": self.daily_background},
                "backgrounds": sorted(self.backgrounds), "wallpaper": self.wallpaper,
                "original_wallpaper": self.original_wallpaper,
                "food": self.food, "feed": self.feed, "packs": self.packs, "rooms": self.rooms,
                "bought": self.bought, "book": {k: sorted(v) for k, v in self.book.items()}, "shows": self.shows, "clutch": clutch,
                "theme": {"mode": self.theme_mode, "done": self.theme_done, **self.theme_picks},
                "orders": self.orders, "orders_day": self.orders_day, "skip_day": self.skip_day,
                "quests": self.quests, "quests_day": self.quests_day,
                "claimed": sorted(self.claimed), "surprises": self.surprises,
                "last": self.last, "fish": entries(self.own), "sandbox": entries(self.play)}
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(path + ".tmp", path)

    @classmethod
    def load(cls, path, now):
        game = cls(now)
        try:
            data = json.loads(read_save(path).decode("utf-8"))
            game.coins = number(data, "coins", 0)
            game.owned = {"royal" if i == "mealworm" else i for i in data.get("owned") or []} & set(CATALOG)
            if data.get("version") == 3:
                entries = data["fish"]
            elif "tank" in data:                      # version 2: the fish that were swimming
                entries = data["tank"]
            else:                                     # version 1: one fish at the top level
                entries = [{**data, "kind": data["fish"]}]
            game.rooms = number(data, "rooms", 0)              # before the fish: they need places

            def balance(sexes):
                """An older save: hand out the rarer sex, so there are pairs to breed."""
                males, females = sexes.count("male"), sexes.count("female")
                return "male" if males < females else "female" if females < males else game.rng.choice(SEXES)

            def read(entries, pets):
                for p in entries:
                    if not isinstance(p, dict):        # nothing left of this one: keep the file for rescue
                        if not game.rescued:
                            game.rescued = spare_name(path)
                            shutil.copyfile(path, game.rescued)
                        continue
                    swimming = sum(q.shown for q in pets)
                    kind, genome = read_fish(p, len(pets))
                    nature = p.get("nature")           # an older save: give it one now
                    if nature not in NATURES:
                        nature = game.pick_nature(pets)
                    pets.append(Pet(kind,
                                    clean_name(p.get("name", "")) or f"Betta {len(pets) + 1}",
                                    number(p, "xp", 0), number(p, "hunger", float(PECKISH), float), bool(p.get("sick")),
                                    bool(p.get("shown", True)) and swimming < game.capacity,
                                    number(p, "earned", 0), genome, nature))
                    pets[-1].ribbons = min(number(p, "ribbons", 0), 999)
                    pets[-1].parents = [clean_name(n) for n in p.get("parents") or []][:2]
                    pets[-1].fry = min(number(p, "fry", 0.0, float), FRY_TIME)
                    pets[-1].love = min(number(p, "love", 0), LOVE_MAX)
                    pets[-1].gift_clock = min(number(p, "gift", 0.0, float), GIFT_EVERY)
                    pets[-1].find_clock = min(number(p, "find", 0.0, float), 24 * 60 * 60)
                    pets[-1].nibbles = number(p, "nibbles", 0) % PERKS.get("Greedy", {}).get("bonus_meal", 4)
                    pets[-1].sex = (p["sex"] if p.get("sex") in SEXES
                                    else balance([q.sex for q in pets[:-1]]))
                    pet = pets[-1]                    # an older save: give it stats that stay put
                    pet.stats = (contest.read_stats(p.get("stats"))
                                 or contest.fresh(random.Random(f"stats{genes.art_id(genome)}{len(pets)}")))
                    pet.stamina = min(number(p, "stamina", float(contest.STAMINA), float), contest.STAMINA)
                    pet.stamina_at = number(p, "stamina_at", 0.0, float)
                    pet.rank = min(number(p, "rank", 0), len(contest.LEVELS) - 1)
                    pet.trophies = contest.read_trophies(p.get("trophies"))
                    pet.race_rank = min(number(p, "race_rank", 0), len(contest.LEVELS) - 1)
                    pet.race_trophies = contest.read_trophies(p.get("race_trophies"))
                    # never longer than from now: the clock may have been changed
                    pet.care_until = min(number(p, "care_until", 0.0, float), now + CARE_TIME)
                    pet.well_until = min(number(p, "well_until", 0.0, float), now + WELL_FOR)
                    pet.ill = bool(p.get("ill")) or bool(pet.care_until)
                    pets[-1].buffs = {k: min(number(p["buffs"], k, 0.0, float), BUFF_MAX) for k in p.get("buffs") or {}
                                      if k in TREATS and number(p["buffs"], k, 0.0, float) > 0}
                if pets and not any(q.shown for q in pets):
                    pets[0].shown = True

            game.own = []
            read(entries, game.own)
            read(data.get("sandbox") or [], game.play)
            if not game.own:
                game.starter()
            game.bought = {k: number(data["bought"], k, 0) for k in data.get("bought") or {} if k in FISH}
            game.decor = {k: number(data["decor"], k, 0) for k in data.get("decor") or {} if k in DECOR}
            game.hotkey = str(data.get("hotkey") or game.hotkey)
            game.size = data.get("size") if data.get("size") in SIZES else 1.0
            game.show_names = bool(data.get("show_names", True))
            game.sound = bool(data.get("sound", True))
            game.hostile = bool(data.get("hostile", True))
            hidden = data.get("helpers_hidden",       # an older save had one collector, shown or not
                              [] if data.get("helper_shown", True) else list(HELPERS))
            game.helpers_hidden = {k for k in hidden if k in HELPERS}
            game.food = {k: number(data["food"], k, 0) for k in data.get("food") or {}
                         if k in TREATS and number(data["food"], k, 0) > 0}
            game.feed = data.get("feed") if data.get("feed") in game.food else PELLET
            packs = data.get("packs") or {}
            game.packs = {k: number(packs, k, 0) for k in packs if k in TREAT_LIMIT}
            if "mealworm" in (data.get("food") or {}):    # mealworm packs are no longer sold: pay them back
                game.coins += MEALWORM_REFUND * max(0, number(data["food"], "mealworm", 0))
            book = data.get("book", {})
            valid = {"types": set(genes.TYPES), "patterns": set(genes.PATTERNS), "extras": {"shimmer", "giant"},
                     "combos": {f"{t}|{p}" for t in genes.TYPES for p in genes.PATTERNS}}
            game.book = {k: {i for i in book.get(k, []) if i in valid[k]} for k in valid}
            game.discover()                               # an older save: your fish are the start of it
            claimed, orders = data.get("claimed"), data.get("orders")     # damaged ones are just forgotten
            known = {row[0] for row in game.rewards()}
            game.claimed = {k for k in claimed if isinstance(k, str) and k in known} \
                if isinstance(claimed, list) else set()
            if isinstance(orders, list):
                game.orders = [o for o in map(read_order, orders[:ORDERS]) if o]
            game.orders_day = str(data.get("orders_day") or "")
            game.skip_day = str(data.get("skip_day") or "")
            quests = data.get("quests")
            if isinstance(quests, list):
                game.quests = [q for q in map(read_quest, quests[:QUESTS_A_DAY]) if q]
                game.quests_day = str(data.get("quests_day") or "")
            game.surprises = bool(data.get("surprises", True))
            theme = data.get("theme", {})
            game.theme_mode = theme.get("mode") if theme.get("mode") in THEME_MODES else "off"
            game.theme_done = str(theme.get("done") or "")
            game.theme_picks = {p: theme[p] for p in ("day", "night") if theme.get(p) in BACKGROUNDS}
            clutch = data.get("clutch")
            if isinstance(clutch, dict):                  # damaged eggs are just forgotten
                try:
                    egg = genes.clean(clutch["genes"])
                    if egg:
                        game.clutch = {"owner": str(clutch["owner"]), "genes": egg,
                                       "ready": float(clutch["ready"]), "x": int(clutch["x"]),
                                       "parents": [clean_name(n) for n in clutch.get("parents") or []][:2],
                                       "stats": contest.read_stats(clutch.get("stats"))}
                        at, named = clutch.get("keeper"), [p for p in game.own if p.name == game.clutch["owner"]]
                        if type(at) is int and 0 <= at < len(game.own) and game.own[at] in named:
                            game.keeper = game.own[at]         # two fish may share a name
                        else:
                            game.keeper = named[0] if named else None
                except (KeyError, TypeError, ValueError):
                    pass
            game.rivals, game.races = rivals.read(data.get("rivals")), number(data, "races", 0)
            try:                                          # a damaged tournament is just forgotten
                cup = data.get("cup")
                if cup and type(cup["pet"]) is int and 0 <= cup["pet"] < len(game.own):
                    game.cup, game.cup_pet = contest.read_cup(cup), game.own[cup["pet"]]
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                game.cup = game.cup_pet = None
            try:                                          # damaged shows are just forgotten
                saved = data["shows"] if "shows" in data else [data["show"]] if "show" in data else []
                game.shows = [read_show(s) for s in saved if s["theme"]][:SHOWS]
            except (KeyError, TypeError, ValueError, AttributeError):
                game.shows = []
            daily = data.get("daily", {})
            game.daily_day = str(daily.get("day", ""))
            game.daily = [{"genes": genome, "stage": o["stage"], "price": max(1, int(o["price"])),
                           "sex": o["sex"] if o.get("sex") in SEXES else game.rng.choice(SEXES)}
                          for o in daily.get("offers", [])[:DAILY_COUNT[1]]
                          for genome in [genes.clean(o.get("genes"))]
                          if genome and o.get("stage") in DAILY_STAGES]
            game.backgrounds = {k for k in data.get("backgrounds", []) if k in BACKGROUNDS}
            game.wallpaper = data.get("wallpaper") if data.get("wallpaper") in game.backgrounds else ""
            game.original_wallpaper = str(data.get("original_wallpaper") or "")
            sale = daily.get("background")
            if "background" not in daily:             # a save from before wallpapers
                game.daily_background = game.offer_background()
            elif isinstance(sale, dict) and sale.get("key") in BACKGROUNDS and sale["key"] not in game.backgrounds:
                game.daily_background = {"key": sale["key"], "price": max(1, int(sale["price"]))}
            game.last = number(data, "last", now, float)
        except FileNotFoundError:
            return cls(now)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            fresh, kept = cls(now), spare_name(path)
            try:
                os.replace(path, kept)                # keep the damaged file for rescue
            except OSError as error:
                raise SaveLocked(f"can't set the damaged {path} aside: {error}") from error
            fresh.rescued = kept
            return fresh
        away = max(0.0, now - game.last)               # closing the app never makes fish sick
        for pet in game.tank:
            if pet.care_until:                         # fed there; the first tick sees whether it is done
                continue
            pet.hunger = max(pet.hunger, min(pet.hunger + away * pet.perk("hunger", 1), HUNGRY))
        game.last = now
        return game

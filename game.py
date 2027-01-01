"""Game rules only: no windows, no clock of its own (every call takes `now` in seconds)."""
import json
import math
import os
import random
import shutil
import time

import contest
import expedition
import genes
import invasion
import legacy
import letters
import pairs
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
PELLETS_LOW = 20           # from here on a fish reminds you to buy more
PELLET_PACK, PELLET_PRICE = 100, 200    # pellets are sold by the pack, at one price whatever their stage; no limit
AUTO_FEED = 20 * 60        # the auto feeder drops a pellet for a fish this long after it was full
AUTO_LATE = 28 * 60        # and if that one never reaches it, feeds it directly, before it is peckish
STAGES = (("baby", 0), ("juvenile", 15), ("adult", 50))    # (name, meals needed)
COIN_VALUE = {"bronze": 2, "silver": 3, "gold": 15, "diamond": 150}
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
PRICE_RISE = 0.25          # each one bought adds this share of the first price to its type
SELL = {"juvenile": 0.3, "adult": 0.8}     # share of the type's first price
SELL_TRAINED, SELL_BORN = 3, 120           # coins for each stat point above what a shop fish can have (all four together)
# and for its grade, a share of the type's first price more (or less): rare looks don't multiply it, or breeding the
# best ones for money would beat everything else
SELL_GRADE = {"E": -0.1, "D": -0.05, "C": 0, "B": 0.1, "A": 0.25, "S": 0.5, "SS": 1.0, "SSS": 2.0}
SELL_BABY = 10             # flat, so breeding and selling babies loses money
SELL_BONUS = {"marble": 1.3, "koi": 1.5, "samurai": 1.6, "dragon scale": 1.6, "galaxy": 1.8, "alien": 1.8, "reed tiger": 2.0, "forest leopard": 2.2,
              "coral mosaic": 2.4, "deep lantern": 2.6}
SELL_GIANT = 1.3
SELL_RIBBON, SELL_RIBBONS = 0.1, 10       # each first place adds this much to a fish's value, up to 10 times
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
RESTOCK = (50, 100, 200)   # coins for new fish and another wallpaper the same day: the first time, the second...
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
    "crystal": ("Crystal Cavern", 700, "Mystical Crystal Cavern Underwater.png"),
    "kelp": ("Kelp Forest", 350, "Kelp Forest.png"),
    "mangrove": ("Mangrove Roots", 450, "Mangrove Roots.png"),
    "lotus": ("Lotus Pond", 550, "Lotus Pond.png"),
    "jellyfish": ("Glowing Jellyfish Bay", 650, "Glowing Jellyfish Bay.png"),
    "volcano": ("Volcano Vents", 750, "Volcano Vents.png"),
    "atlantis": ("Lost City of Atlantis", 900, "Lost City of Atlantis.png")}
WALL_REST = 30 * 60        # seconds before you can switch to another one by hand
# what each does while it is on your desktop: (what it changes, how much, in words)
WALL_EFFECTS = {
    "sunlit": ("coins", 1.1, "Coins come 10% faster"),
    "reef": ("agility", 1, "+1 agility from good training"),
    "ruins": ("strength", 1, "+1 strength from good training"),
    "treasure": ("surprise", 1.5, "50% more surprises"),
    "sunset": ("rest", 1.5, "Stamina comes back 50% faster"),
    "blossom": ("illness", 0.5, "Fish fall ill half as often"),
    "moonlit": ("focus", 1, "+1 focus from good training"),
    "frozen": ("toughness", 1, "+1 toughness from good training"),
    "crystal": ("gold", 1.5, "Gold coins 50% more often"),
    "kelp": ("hunger", 0.9, "Fish get hungry 10% more slowly"),
    "mangrove": ("eggs", 0.75, "Eggs hatch 25% sooner"),
    "lotus": ("bond", 1.5, "Pairs bond 50% faster"),
    "jellyfish": ("love", 1.5, "Fish grow fond of you 50% faster"),
    "volcano": ("training", 0.9, "Training is 10% cheaper"),
    "atlantis": ("prize", 1.1, "10% bigger prizes in every contest")}
START = "veiltail"         # your first fish, a few meals from being an adult
START_MATE = "plakat"      # and its companion of the other gender, a juvenile
START_MEALS, START_COINS = 45, 100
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
HEART, GOLD_HEART = 20, 40  # affection: how much of it makes one heart, and how much then turns one gold
HEARTS = 5
LOVE_MAX = HEARTS * (HEART + GOLD_HEART)
GOLD_GIFT = 0.1            # its presents come this much sooner for each gold heart, and with all of them it brings two
BONDED = 3 * HEART         # from here it follows your cursor more and brings presents
LOVE_FED, LOVE_PET = 3, 2  # for a pellet you dropped, and for a click
PET_REST = 10 * 60         # seconds before another click counts
GIFT_EVERY = 45 * 60       # seconds of being well fed, between a bonded fish's presents
ORDERS = 2                 # customer orders open at once; there are new ones every day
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
          "train": ("Train your fish {n} times", 2, 60),
          "show": ("Enter a fish show", 1, 50)}
QUESTS_A_DAY = 3
ALL_QUESTS_BONUS = 100     # for finishing all of the day's
REWARD_MAX = 1000          # what one in an older save may be worth: they were multiplied by your adults
OLD_QUESTS = {"bubbles": ("Pop {n} bubbles", 15)}      # no longer given, but its coins may still wait for you
# collection rewards: (part of the book, how many, coins)
MILESTONES = (("types", 5, 100), ("types", 10, 300), ("types", 15, 1000),
              ("patterns", 4, 100), ("patterns", 8, 400), ("patterns", 11, 1000),
              ("combos", 10, 150), ("combos", 25, 400), ("combos", 50, 1000),
              ("combos", 100, 2500), ("combos", 165, 10000))
# "First steps": done once, in any order, each paid as it is done: (what it asks, how many, coins, how)
STEPS = {"feed": ("Feed a fish", 1, 20, "Right-click the water and start the feeder, then click to drop a pellet."),
         "coins": ("Pick up {n} coins yourself", 5, 30, "A well-fed fish drops one about every minute. Click them."),
         "pet": ("Pet a fish", 1, 20, "Click it. Fish that are fond of you bring presents."),
         "surprise": ("Open a surprise", 1, 30, "The first treasure chest sinks into the tank within a few minutes."),
         "buy": ("Buy a fish", 1, 50, "In the Shop. A Veiltail costs 100 coins."),
         "train": ("Train a fish", 1, 50, "Under Competition > Training, with a fish that has just eaten."),
         "adult": ("Raise a fish to adult", 1, 100, "Every meal makes it grow. It can eat again 5 minutes after it was full."),
         "show": ("Enter a fish show", 1, 100, "Under Competition > Fish show, with an adult.")}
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
DECOR = {"grass": ("Green plant", 300), "redplant": ("Coral garden", 400),
         "rock": ("Stone arch", 500), "castle": ("Castle", 1000),
         "driftwood": ("Driftwood arch", 800), "amphora": ("Old jars", 600), "wreck": ("Shipwreck", 1500),
         "lily": ("Water lilies", 450), "lantern": ("Glass float", 550), "island": ("Floating island", 1200),
         "hoop": ("Swimming hoop", 900), "wheel": ("Water wheel", 1400), "mirror": ("Old mirror", 1100),
         "vent": ("Hot spring", 1300), "mossball": ("Moss ball", 1600),
         "stonelamp": ("Stone lantern", 0), "moongate": ("Moon gate", 0), "goldbetta": ("Golden betta", 0)}
GIFTS = ("stonelamp", "moongate", "goldbetta")       # never for sale: they come with the aquarium's rank
# fish play on these by themselves, which now and then teaches them something: (the stat, or None for any; in words)
GYM = {"hoop": ("agility", "Fish swim through it, and may gain agility"),
       "wheel": ("strength", "Fish push it round, and may gain strength"),
       "mirror": ("focus", "Fish stare themselves down in it, and may gain focus"),
       "vent": ("toughness", "Fish brave its bubbles, and may gain toughness"),
       "mossball": (None, "Fish bump it about, and may gain any stat")}
GYM_ODDS, GYM_DAY = 0.5, 5      # how often it does, and the most points one fish can gain so in a day
# these are only for sale once a fish of yours has won something: the star it takes (legacy.GOALS)
TROPHY_DECOR = {"hoop": "race0", "wheel": "cup0", "mirror": "shows1", "vent": "cup1", "mossball": "race1"}
MAX_DECOR = 6              # decorations in the tank at once; any number of their effects can be on
FLOATING = ("lily", "lantern", "island", "mossball")      # these hang in the water, wherever you put them
# what each does while its effect is on, on top of the wallpaper, also when it is put away: (what it changes, how much, in words)
DECOR_EFFECTS = {
    "grass": ("hunger", 0.85, "Fish get hungry 15% more slowly"),
    "redplant": ("love", 2, "Fish grow fond of you twice as fast"),
    "rock": ("algae", 1.5, "Algae grows 50% faster"),
    "castle": ("rest", 1.25, "Stamina comes back 25% faster"),
    "driftwood": ("agility", 1, "+1 agility from good training"),
    "amphora": ("toughness", 1, "+1 toughness from good training"),
    "wreck": ("surprise", 1.25, "25% more surprises"),
    "lily": ("illness", 0.75, "Fish fall ill 25% less often"),
    "lantern": ("bond", 1.25, "Pairs bond 25% faster"),
    "island": ("focus", 1, "+1 focus from good training"),
    "stonelamp": ("strength", 1, "+1 strength from good training"),
    "moongate": ("eggs", 0.85, "Eggs hatch 15% sooner"),
    "goldbetta": ("prize", 1.1, "10% bigger prizes in every contest")}
UPGRADES = {**{key: (name, price) for key, name, price, _ in PELLETS[1:]},
            "snail": ("Snail (collects coins)", 100),
            "hermit": ("Hermit crab (collects coins, a bit faster)", 250),
            "ghostcrab": ("Red crab (collects coins, very fast)", 600),
            "prawn": ("Prawn (the fastest, leaps to catch falling coins)", 1200),
            "autofeeder": ("Auto feeder (feeds every fish from your pellets)", 1000),
            # what your coin collector can learn; without these it only picks up coins
            "harvest": ("Algae harvesting (algae you or your collector take becomes wafers)", 300),
            "composter": ("Composter (now and then a patch of algae gives two wafers)", 350),
            "guard": ("Crab guard (your collector chases the mud crab off)", 400),
            "bounty": ("Bounty hunter (a crab your collector chases off pays the bounty)", 250),
            "treasure": ("Treasure sense (your collector now and then digs something up)", 800),
            "fetcher": ("Fetcher (your collector gets a chest or a bottle you are about to miss)", 600),
            "lucky": ("Lucky shell (now and then your collector doubles a coin it picks up)", 900)}
COMPOST_ODDS = 0.25        # that a patch gives a second wafer
LUCKY_ODDS = 0.1           # that a coin your collector picks up counts twice
HELPERS = {"snail": "Snail", "hermit": "Hermit crab", "ghostcrab": "Red crab", "prawn": "Prawn"}      # the coin collectors
PELLET = "pellet"          # the everyday food, bought by the pack, at whatever stage you have bought
# buff food: (name, price of a pack, pieces in it, what it does).  Bought again and again.
TREATS = {"bloodworm": ("Bloodworm", 120, 10, "coins twice as fast"),
          "brineshrimp": ("Brine shrimp", 100, 10, "far more gold coins"),
          "daphnia": ("Daphnia", 40, 10, "lively, but hungry twice as fast"),
          "waxworm": ("Waxworm", 60, 10, "grows fond of you three times as fast"),
          "mosquito": ("Mosquito larvae", 60, 10, "stamina comes back six times as fast, for an hour"),
          "spirulina": ("Spirulina", 80, 10, "+1 more point from good training"),
          "moonjelly": ("Moon jelly", 90, 10, "never falls ill, gets hungry half as fast"),
          "fireshrimp": ("Fire shrimp", 150, 10, "breakthroughs and auras twice as likely"),
          "eggyolk": ("Egg yolk", 80, 10, "a young fish grows twice as fast"),
          "seagrape": ("Sea grapes", 90, 10, "training never fails"),
          "beefheart": ("Beef heart", 100, 5, "+15 strength for 30 minutes, even past its limit"),
          "glassworm": ("Glassworm", 100, 5, "+15 agility for 30 minutes, even past its limit"),
          "clam": ("Clam", 100, 5, "+15 toughness for 30 minutes, even past its limit"),
          "plankton": ("Glowing plankton", 100, 5, "+15 focus for 30 minutes, even past its limit"),
          "royaljelly": ("Royal jelly", 250, 5, "+10 to every stat for 30 minutes, even past its limit")}
FOND, LARVAE_REST, JELLY_HUNGER, FLEA_HUNGER = 3, 6, 0.5, 2.0      # what the waxworm, the larvae, the jelly and the daphnia do
TREAT_LIMIT = {"bloodworm": 3, "brineshrimp": 3, "daphnia": 3, "waxworm": 3, "moonjelly": 3, "eggyolk": 3, "seagrape": 3,
               **{food: 2 for food in contest.STAT_FOOD if food != "royaljelly"}}     # packs a day
FOUND = ("mosquito", "spirulina", "fireshrimp", "royaljelly")      # never for sale: only in chests and bottles, and there twice as often as the others
FINDS = [*TREATS, *FOUND]                # what a chest or a bottle picks from
# stamina food, given straight to one fish: (name, price, stamina it brings back, how many are sold a day)
SNACKS = {"wafer": ("Algae wafer", 15, 10, 3), "tubifex": ("Tubifex cube", 40, 25, 3), "krill": ("Krill", 90, 50, 2), "caviar": ("Caviar", 200, 100, 1)}
BUFF_TIME = 10 * 60        # seconds one piece lasts; more of the same adds to it
BUFF_TIMES = {"mosquito": 60 * 60, **dict.fromkeys(contest.STAT_FOOD, 30 * 60)}      # but these last longer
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
        self.id, self.parent_ids = 0, []      # who it is, and they are, in the family (legacy.py); 0: nobody
        self.days = 0                    # as an adult
        self.swum, self.swum_day = 0.0, ""    # seconds in the water on this date
        self.fry = 0.0                   # seconds left as a tiny fry, just hatched
        self.love = 0                    # affection for you, 0 to LOVE_MAX
        self.petted = None               # when a click last counted
        self.gift_clock = 0.0            # towards its next present, once bonded
        self.find_clock = 0.0            # towards the next coin a curious one turns up
        self.nibbles = 0                 # pellets towards a greedy one's extra meal
        self.stats = contest.fresh()     # strength, agility and so on (contest.py)
        self.caps = contest.fresh_caps() # as far as each of them can ever go
        self.stamina, self.stamina_at = float(contest.STAMINA), 0.0     # as of then; it recovers
        self.single_until = 0.0          # separated: no new partner before this
        self.rank = 0                    # the highest tournament level it may enter
        self.trophies = {}               # "level:place" -> how many
        self.race_rank, self.race_trophies = 0, {}      # the same, for races
        self.entries = "", frozenset()    # the day, and the cups and races it was in then
        self.defended, self.proud = 0, ""     # invaders it drove away, and the last day it did (invasion.py)
        self.fighting = False            # facing one right now
        self.away = False                # on an expedition (expedition.py)
        self.played = "", 0              # the day, and the points decorations taught it then
        self.ill = False                 # under the weather, until it has been in fish care
        self.care_until, self.well_until = 0.0, 0.0     # when that ends (0: not in care), and it can fall ill again

    def perk(self, key, usual):
        return PERKS.get(self.nature, {}).get(key, usual)

    @property
    def hearts(self):
        """5 are red; from there on they turn gold one by one, up to 10."""
        red = HEARTS * HEART
        return self.love // HEART if self.love < red else HEARTS + (self.love - red) // GOLD_HEART

    @property
    def gold(self):
        """How many of its hearts are gold."""
        return max(0, self.hearts - HEARTS)

    @property
    def bonded(self):
        return self.love >= BONDED

    @property
    def elder(self):
        return self.days >= legacy.ELDER_AT

    @property
    def leaving(self):
        """Ready to go back to nature: it only waits for you to say goodbye."""
        return self.days >= legacy.RETIRE_AT

    @property
    def sign(self):
        return SIGNS[self.sex]

    @property
    def hidden(self):
        """A mystery fish that has not shown what it is yet."""
        return self.kind == MYSTERY and self.stage == "baby"

    @property
    def grade(self):
        """How good it can become (contest.GRADES).  Ask `hidden` before you show it."""
        return contest.grade(self.caps)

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
        """Not up to anything: hungry too long, under the weather, in fish care, or not here."""
        return self.sick or self.ill or bool(self.care_until) or self.away

    @property
    def mood(self):
        if self.care_until:
            return "In care"
        if self.away:
            return "Exploring"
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
        if food == "eggyolk":
            return self.stage != "adult"
        if food in ("mosquito", "spirulina", "fireshrimp", "seagrape", *contest.STAT_FOOD):
            return self.stage != "baby" and not self.leaving         # and neither train nor compete
        if food == "waxworm":
            return self.love < LOVE_MAX
        return True

    def wants(self, food):
        """Would it eat this?  Pellets when it has room; buff food whenever it helps, full or not."""
        if food == PELLET:
            return self.wants_food()
        return not self.sick and not self.care_until and self.gains(food)

    def boosts(self, between=", "):
        """"Bloodworm 8:42, Mosquito larvae 1:59:05": the time each boost has left, or ""."""
        def clock(left):
            minutes, seconds = divmod(math.ceil(left), 60)
            return "%d:%02d" % (minutes, seconds) if minutes < 60 else "%d:%02d:%02d" % (*divmod(minutes, 60), seconds)
        return between.join(f"{TREATS[k][0]} {clock(left)}" for k, left in self.buffs.items())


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


def read_reward(reward):
    """Saved coins to claim, or None if they are damaged."""
    try:
        of, kind, coins = reward["of"], reward["kind"], int(reward["coins"])
        if kind not in {"step": STEPS, "quest": {**QUESTS, **OLD_QUESTS}, "all": ("all",)}[of] or not 0 < coins <= REWARD_MAX:
            return None
        return {"of": of, "kind": kind, "day": str(reward["day"]), "coins": coins}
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
        self.coins = START_COINS
        self.steps = {}                  # first steps -> how far along you are
        self.gifted = False              # were you just given what new players start with?
        self.own, self.play = [], []     # your fish, and the free ones in sandbox mode
        self.sandbox = False
        self.rooms = 0                   # places bought on top of MAX_FISH
        self.rng = random.Random()
        self.next_id, self.past = 1, {}  # the family: fish that have left, by their number (legacy.py)
        self.tally = {"born": 0, "shows": 0}      # babies, and fish shows won, ever
        self.stars, self.rank = set(), 0      # goals reached, and the rank you have celebrated
        self.card_at = 0.0               # when the next postcard comes
        self.starter()                   # you start with a pair
        self.bought = {}                 # type -> how many you ever bought, for its price
        self.owned = set()               # upgrades and decorations
        self.decor = {}                  # kind -> x position
        self.decor_y = {}                # and how high, for those that float
        self.decor_hidden = set()        # decorations you own but put away
        self.decor_off = set()           # and those you want no effect of
        self.trimmed = False             # did this save have more of them out than there is room for?
        self.feeder_at, self.feeder_shown = None, True      # the auto feeder's machine: (x, y), and do you want to see it?
        self.hotkey = "ctrl+alt+f"
        self.food_key = "ctrl+alt+g"     # changes what you feed with
        self.size = 1.0
        self.show_names = True
        self.sound = True                # chimes when you pick up coins
        self.sfx = True                  # and all other sounds: the menu, food, training, contests
        self.hostile = True              # a crab raids the floor now and then, and algae grows
        self.invaders = True             # strange fish come to take your tank now and then
        self.grudge = None               # the last one that beat a fish of yours, until you beat it
        self.murk = 0                    # patches of algae in the tank now: they make fish hungry sooner
        self.helpers_hidden = set()      # coin collectors you own but put away
        self.daily_day, self.daily = "", []      # today's fish for sale
        self.restocked = 0               # how many times you paid for new ones today
        self.daily_background = None     # today's wallpaper for sale: {"key", "price"}, or None
        self.backgrounds = set()         # wallpapers you own
        self.wallpaper = ""              # the one on your desktop; "" is your own, from before
        self.original_wallpaper = ""     # where to find your own, to put it back
        self.wall_until = 0.0            # when you can switch again
        self.food = {}                   # treat -> pieces in stock
        self.pellets = PELLET_PACK       # everyday pellets in stock: a new tank starts with a pack
        self.ran_out = False             # the last one has just gone, for the app to announce
        self.feed = PELLET               # what the feeder drops
        self.snacks = {}                 # stamina food -> how many you have
        self.packs = {}                  # buff and stamina food -> packs bought today
        self.book = {"types": set(), "patterns": set(), "extras": set(), "combos": set(), "wild": set()}
        self.shows = []                  # today's fish shows: {"day", "theme", "rivals", "result"}
        self.orders = []                 # customers' wishes: {"type", "pattern", "bonus"}
        self.orders_day = self.swap_day = ""      # when they last came, and when you last asked for new ones
        self.quests, self.quests_day = [], ""     # today's: {"kind", "have"}
        self.finished = []               # quests just done, for the app to announce: (what, coins)
        self.unpaid = []                # their coins, until you claim them: {"of", "kind", "day", "coins"}
        self.rivals = {}                 # how it stands with each rival you have met (rivals.py)
        self.races = 0                   # how many you have entered: it decides who swims in the next
        self.cup = self.cup_pet = None   # the tournament under way, and your fish in it
        self.trip, self.team = None, []  # the expedition under way, and who is on it
        self.trip_days = {}              # the date each place was explored last
        self.trip_rank, self.trip_rule = 0, ""      # levels cleared, and what to do with a friendly fish when you don't answer
        self.claimed = set()             # collection rewards you have claimed
        self.letters = {}                # the letters you have read -> tries left to solve them (letters.py)
        self.surprises = True            # bottles, chests and visitors turn up now and then
        self.theme_mode = "off"          # how wallpapers change by themselves
        self.theme_picks = {}            # "day" / "night" -> wallpaper key
        self.theme_done = ""             # the day, or time of day, the theme last chose for
        self.clutch = None               # eggs in the bubble nest: {"owner", "genes", "ready", "x"}
        self.keeper = None               # the fish that guards those eggs
        self.bonds = {}                  # what your fish are to each other (pairs.py)
        self.bond_clock = 0.0            # towards the next look at who bonds
        self.auto_breed = False          # do pairs breed by themselves?
        self.ill_clock = 0.0             # towards the next roll for a fish falling ill
        self.rescued = None              # where a damaged save was kept, if this one was
        self.last = now

    @property
    def fish(self):
        """The fish of the mode you are in."""
        return self.play if self.sandbox else self.own

    @property
    def housed(self):
        """The fish that have a place in the tank, also while one is in fish care or on an expedition."""
        return [p for p in self.fish if p.shown]

    @property
    def tank(self):
        """The fish swimming in it now."""
        return [p for p in self.fish if p.shown and not p.care_until and not p.away]

    def boon(self, what, usual=1):
        """What the wallpaper on your desktop and the decorations in the tank do for this, or the usual."""
        found = [amount for kind, amount, _ in self.effects if kind == what]
        if not found:
            return usual
        return sum(found) if what in contest.STATS else math.prod(found)

    @property
    def effects(self):
        """The wallpaper's and the decorations': (what, how much, in words)."""
        wall = [WALL_EFFECTS[self.wallpaper]] if self.wallpaper in WALL_EFFECTS else []
        return wall + [DECOR_EFFECTS[k] for k in self.decor_working]

    def decor_works(self, kind):
        """A decoration does its good also when you put it away, unless you switched that off."""
        return kind in self.owned and kind in DECOR_EFFECTS and kind not in self.decor_off

    @property
    def decor_working(self):
        """The decorations whose effect is on."""
        return [k for k in DECOR_EFFECTS if self.decor_works(k)]

    def prize(self, coins):
        """What a prize in a contest comes to."""
        return round(coins * self.boon("prize"))

    def hunger_pace(self, pet):
        """How fast it gets hungry, before the murk."""
        return pet.perk("hunger", 1) * self.boon("hunger") * (
            JELLY_HUNGER if "moonjelly" in pet.buffs else 1) * (FLEA_HUNGER if "daphnia" in pet.buffs else 1)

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
        for setting in ("hotkey", "food_key", "size", "show_names", "sound", "sfx", "hostile", "invaders", "surprises", "original_wallpaper", "auto_breed", "trip_rule"):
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
        return self.beauty(pet.genome, theme) + shows.promise(contest.fit(pet), form, routine, pet.perk("show", 0))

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
        return (not self.sandbox and pet in self.own and pet.shown and pet.stage == "adult" and not pet.unfit and not pet.leaving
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
        act, slipped = shows.perform(contest.fit(pet), contest.form(self, pet, self.last), routine, pet.perk("show", 0), self.rng)
        boost = 0 if slipped else contest.spark(pet, self.rng)       # carried away by its own routine
        act = shows.card(act + contest.SHOWING[boost]) if boost else act
        cards = [*self.look_cards(pet, n), act]
        score = sum(cards)
        place = 1 + sum(r["score"] > score for r in show["rivals"])
        prize = self.prize(SHOW_PRIZES.get(place, 0))
        self.coins += prize
        self.progress_quest("show")
        if place == 1:
            pet.ribbons += 1
            self.tally["shows"] += 1
        board = sorted([{"title": r["title"], "score": r["score"], "mine": False} for r in show["rivals"]] +
                       [{"title": f"{pet.name} ({genes.title(pet.genome)})", "score": score, "mine": True}],
                       key=lambda b: (-b["score"], not b["mine"]))
        show["result"] = {"pet": pet.name, "score": score, "place": place, "prize": prize, "board": board,
                          "cards": cards, "routine": routine, "slip": slipped}
        said = None
        for r in show["rivals"]:
            if r.get("rival"):
                said = r["name"], rivals.greeting(self, r["rival"]), rivals.met(self, r["rival"], score >= r["score"])
        return {**show["result"], "said": said, "genes": pet.genome, "aura": {"boost": boost} if boost else None}

    # ------------------------------------------------------------ collection book
    def discover(self):
        """Write every look your fish have into the book (sandbox fish never count).
        Returns what is new: names of types, patterns and special traits, not combinations."""
        found = []
        for pet in self.own:
            if pet.hidden:                       # a mystery fish keeps its secret
                continue
            look, kind = genes.phenotype(pet.genome), genes.type_of(pet.genome)
            wild = look["pattern"] in genes.WILD_PATTERNS      # these have a place of their own, and count for no reward
            for part, key, name in (("types", kind, genes.TYPE_NAMES[kind]),
                                    ("wild" if wild else "patterns", look["pattern"], look["pattern"].title() + " pattern"),
                                    ("extras", "shimmer" if look["shimmer"] else None, "Shimmer"),
                                    ("extras", "giant" if look["giant"] else None, "Giant")):
                if key and key not in self.book[part]:
                    self.book[part].add(key)
                    found.append(name)
            if not wild:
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

    def ready_rewards(self):
        """[(key, what, coins)]: the milestones you have reached and not claimed yet."""
        return [] if self.sandbox else [(key, what, coins) for key, what, have, need, coins in self.rewards()
                                        if have >= need and key not in self.claimed]

    def claim_rewards(self, only=None):
        """Pay for the milestones that are ready, or only the one with this key.  Returns [(what, coins)]."""
        paid = []
        for key, what, coins in self.ready_rewards():
            if only in (None, key):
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
        if kind == "train":
            return any(p.stage != "baby" and not p.leaving for p in self.own)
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
        day = contest.today(now)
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

    def step_done(self, kind):
        return self.steps.get(kind, 0) >= STEPS[kind][1]

    def progress_step(self, kind):
        """You did one of the first steps.  Each has a reward once, ever."""
        if self.sandbox or self.step_done(kind):
            return
        self.steps[kind] = self.steps.get(kind, 0) + 1
        if self.step_done(kind):
            self.reward("step", kind, STEPS[kind][2])

    def reward(self, of, kind, coins):
        """Coins to claim, on the Quests page.  They wait as long as it takes."""
        self.unpaid.append({"of": of, "kind": kind, "day": self.quests_day, "coins": coins})
        self.finished.append((self.reward_name(self.unpaid[-1]), coins))

    @staticmethod
    def reward_name(reward):
        if reward["of"] == "all":
            return "Finish all of the day's quests"
        text, need, *_ = (STEPS if reward["of"] == "step" else {**QUESTS, **OLD_QUESTS})[reward["kind"]]
        return text.format(n=need)

    def claim(self, rewards):
        """Put these in your purse.  Returns the coins."""
        if self.sandbox:
            return 0
        mine = [r for r in self.unpaid if any(r is x for x in rewards)]
        self.unpaid = [r for r in self.unpaid if not any(r is x for x in mine)]
        coins = sum(r["coins"] for r in mine)
        self.coins += coins
        return coins

    def unclaimed(self, of, kind):
        """The reward for this first step, or for this quest of today's, or None."""
        return next((r for r in self.unpaid if (r["of"], r["kind"]) == (of, kind)
                     and (of == "step" or r["day"] == self.quests_day)), None)

    def progress_quest(self, kind):
        """You did one of these.  Its reward is settled as soon as it is done."""
        if self.sandbox:
            return
        if kind in STEPS:
            self.progress_step(kind)
        for quest in self.quests:
            if quest["kind"] == kind and not self.quest_done(quest):
                quest["have"] += 1
                if self.quest_done(quest):
                    self.reward("quest", kind, QUESTS[kind][2])
                    if len(self.quests) == QUESTS_A_DAY and all(map(self.quest_done, self.quests)):
                        self.reward("all", "all", ALL_QUESTS_BONUS)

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
        """New customers every day (your PC's date), also for the orders you did not fill.  True if they came."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if day == self.orders_day:
            return False
        self.orders_day = day
        self.fill_orders()
        return True

    def fill_orders(self):
        """All new orders, none the same as one there was: an easy one first."""
        old = len(self.orders)
        for n in range(ORDERS):
            self.orders.append(self.new_order(n == 0))
        del self.orders[:old]

    def can_swap(self, now):
        return not self.sandbox and self.swap_day != time.strftime("%Y-%m-%d", time.localtime(now))

    def swap_orders(self, now):
        """All new orders because you asked, once a day.  True if they came."""
        if not self.can_swap(now):
            return False
        self.fill_orders()
        self.swap_day = time.strftime("%Y-%m-%d", time.localtime(now))
        return True

    @staticmethod
    def order_name(order):
        words = [order["pattern"].title()] if order["pattern"] else []
        words.append(genes.TYPE_NAMES[order["type"]] if order["type"] else "fish")
        return " ".join(words)

    def matches(self, pet, order):
        """Would the customer take this fish?  A healthy adult of your own that is what they asked for."""
        if self.sandbox or pet not in self.own or pet.stage != "adult" or pet.unfit or pet.leaving:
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
        if not self.release(pet, "customer"):
            return 0
        self.orders.remove(order)
        self.coins += pay
        return pay

    # ------------------------------------------------------------ affection and surprises
    def wipe_algae(self):
        """You wiped off a patch.  Returns the wafers it became."""
        self.progress_quest("algae")
        return self.harvest_algae()

    def harvest_algae(self):
        """A patch is taken up: a wafer, if you have the upgrade for that, and with a composter now and then two.
        Returns how many."""
        if self.sandbox or "harvest" not in self.owned:
            return 0
        wafers = 2 if "composter" in self.owned and self.rng.random() < COMPOST_ODDS else 1
        self.snacks["wafer"] = self.snacks.get("wafer", 0) + wafers
        return wafers

    def collector_takes(self, value):
        """What a coin your collector picked up is worth."""
        lucky = not self.sandbox and "lucky" in self.owned and self.rng.random() < LUCKY_ODDS
        return value * 2 if lucky else value

    def dig_treasure(self):
        """(coins, buff food or None): what your collector dug up.  Like a chest, but no quest counts it."""
        if self.rng.random() < CHEST_TREATS:
            treat = self.rng.choice(FINDS)
            self.food[treat] = self.food.get(treat, 0) + CHEST_PIECES
            return 0, treat
        coins = self.rng.randint(*SURPRISES["chest"])
        self.coins += coins
        return coins, None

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
        pet.love = min(LOVE_MAX, pet.love + int(amount * self.boon("love") * (FOND if "waxworm" in pet.buffs else 1) + 0.5))
        return pet.hearts > before

    def open_surprise(self, kind, by_hand=True):
        """(coins, buff food or None): what was inside.  One your collector got for you counts for no quest."""
        if self.sandbox or kind not in SURPRISES or kind == "bottle":        # that one holds a letter
            return 0, None
        first = not self.step_done("surprise")            # always coins: they are needed most then
        if by_hand:
            self.progress_quest("surprise")
        if kind == "chest" and not first and self.rng.random() < CHEST_TREATS:
            treat = self.rng.choice(FINDS)
            self.food[treat] = self.food.get(treat, 0) + CHEST_PIECES
            return 0, treat
        coins = self.rng.randint(*SURPRISES[kind])
        self.coins += coins
        return coins, None

    def open_bottle(self, by_hand=True):
        """{"key": the letter in it (letters.py), "coins", "food", "pieces": what is attached}, or None."""
        if self.sandbox:
            return None
        if by_hand:
            self.progress_quest("surprise")
        key = letters.next_key(self)
        one = letters.every()[key]
        coins, food, pieces = letters.attach(self, one, SURPRISES["bottle"], FINDS, list(SNACKS))
        self.letters.setdefault(key, letters.TRIES.get(one["kind"], 0))
        self.coins += coins
        if food:
            stock = self.food if food in TREATS else self.snacks
            stock[food] = stock.get(food, 0) + pieces
        return {"key": key, "coins": coins, "food": food, "pieces": pieces}

    # ------------------------------------------------------------ time
    def tick(self, now, away=False, watched=False):
        """Advance to `now`; returns (event, pet) pairs: "hungry", "sick", or the coin dropped
        ("bronze", "silver", "gold", "diamond"), "elder" and "leaving" (legacy.py), "grown" out of the fry stage, or "grew" a stage or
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
        if dt <= GAP:
            self.bond_clock += dt
            if self.bond_clock >= pairs.BOND_STEP:
                events += [("paired", pet) for pet in pairs.swim(self, self.bond_clock)]
                self.bond_clock = 0.0
        if self.boon("rest") > 1:                       # on top of what comes back by itself
            for pet in self.own:
                contest.rest(pet, dt * (self.boon("rest") - 1), now)
        day = contest.today(now)
        for pet in self.tank:                           # one in fish care is looked after: everything waits
            gone = away or dt > GAP
            if gone:                                    # hunger stops at "hungry"
                pet.hunger = max(pet.hunger, min(pet.hunger + dt * self.hunger_pace(pet), HUNGRY))
            else:
                pet.hunger += dt * (1 + MURK_RATE * self.murk) * self.hunger_pace(pet)
            if "autofeeder" in self.owned and pet.wants_food() and pet.hunger >= AUTO_FEED:
                if watched and not gone and pet.hunger < AUTO_LATE:
                    events.append(("feed", pet))
                else:
                    events += self.auto_feed(pet, free=gone)      # it earns nothing meanwhile, so it costs nothing
            if not gone:
                came = legacy.swim(pet, dt, day)
                if came:
                    events.append((came, pet))
                if not pet.sick and pet.hunger >= SICK:
                    pet.sick = True
                    events.append(("sick", pet))
                if not pet.unfit and not pet.leaving and pet.hunger < PECKISH and pet.stage in STAGE_COIN:
                    if not pet.coin_need:                   # first time: start part-way through
                        pet.coin_need = self.coin_wait(pet)
                        pet.coin_clock += self.rng.uniform(0, pet.coin_need * 0.6)
                    fed = 1 - pet.hunger / PECKISH          # a fuller fish works faster
                    pet.coin_clock += dt * (COIN_SLOWEST + (1 - COIN_SLOWEST) * fed) * (
                        BLOODWORM_RATE if "bloodworm" in pet.buffs else 1) * pet.perk("coins", 1) * self.boon("coins")
                    while pet.coin_clock >= pet.coin_need:
                        pet.coin_clock -= pet.coin_need
                        pet.coin_need = self.coin_wait(pet)
                        events.append((self.drop(pet), pet))
                if not pet.unfit and not pet.leaving and pet.hunger < PECKISH:
                    events += self.extras(pet, dt)
                if "mosquito" in pet.buffs:
                    contest.rest(pet, min(dt, pet.buffs["mosquito"]) * (LARVAE_REST - 1), now)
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
            if (pet.unfit or pet.stage == "baby" or "moonjelly" in pet.buffs or now < pet.well_until or pet is self.cup_pet or pet.fighting
                    or (self.clutch and pet is self.keeper)):
                continue
            condition, _ = contest.form(self, pet, now)
            odds = (2 if self.murk >= 3 else 1) * (2 if pet.mood != "Full" else 1) * (2, 1.3, 1, .8, .5)[condition]
            odds *= self.boon("illness")
            if self.rng.random() < odds * ILL_ROLL / ILL_EVERY:
                pet.ill = True
                return [("ill", pet)]
        return []

    def care_price(self):
        """Fish care costs what you can afford, like medicine."""
        return min(CARE_COST, self.coins)

    def put_in_care(self, pet, now):
        """It leaves the tank until it is well; its place is kept."""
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
            pet.gift_clock += dt * pet.perk("gift", 1) * (1 + GOLD_GIFT * pet.gold)
            if pet.gift_clock >= GIFT_EVERY:
                pet.gift_clock = 0.0
                for _ in range(2 if pet.gold == HEARTS else 1):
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

    def auto_feed(self, pet, free=False):
        """Feed it directly, when no pellet can fall to it.  Returns events."""
        events = []
        while pet.wants_food() and pet.hunger >= AUTO_FEED:
            if not free and not self.use_pellet():
                break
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
        elif roll > 1 - GOLD_CHANCE[pet.stage] * (SHRIMP_GOLD if "brineshrimp" in pet.buffs else 1) * self.boon("gold"):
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
            pet.buffs[food] = min(pet.buffs.get(food, 0) + BUFF_TIMES.get(food, BUFF_TIME), BUFF_MAX)
            return False
        before = pet.stage
        meals = self.pellet[3]
        every = pet.perk("bonus_meal", 0)
        if every:
            pet.nibbles = (pet.nibbles + 1) % every
            meals += not pet.nibbles
        if "eggyolk" in pet.buffs:
            meals *= 2
        pet.hunger = max(0.0, pet.hunger - FILLS)
        pet.xp += meals
        pet.reveal()
        if pet.hunger < HUNGRY:
            pet.told_hungry = False
        if pet.stage != before and pet.stage == "adult":
            self.progress_step("adult")
        return pet.stage != before

    @property
    def pellet(self):
        """The row of PELLETS you feed with now: the best one you bought."""
        return [row for row in PELLETS if row[0] == PELLET or row[0] in self.owned][-1]

    @staticmethod
    def needs(item):
        """The upgrade to buy before this one, or None."""
        if item in ("guard", "treasure", "fetcher", "lucky"):     # there has to be someone to teach
            return next(iter(HELPERS))
        if item in ("bounty", "composter"):          # these build on a skill
            return {"bounty": "guard", "composter": "harvest"}[item]
        if item in list(HELPERS)[1:]:
            return list(HELPERS)[list(HELPERS).index(item) - 1]
        keys = [row[0] for row in PELLETS]
        return keys[keys.index(item) - 1] if item in keys[2:] else None

    def packs_left(self, kind):
        """Packs of this you may still buy today: none of what is never for sale."""
        limit = SNACKS[kind][3] if kind in SNACKS else TREAT_LIMIT.get(kind, 0)
        return max(0, limit - self.packs.get(kind, 0))

    def buy_snack(self, kind):
        price = SNACKS[kind][1]
        if self.sandbox or self.coins < price or not self.packs_left(kind):
            return False
        self.coins -= price
        self.packs[kind] = self.packs.get(kind, 0) + 1
        self.snacks[kind] = self.snacks.get(kind, 0) + 1
        return True

    def can_snack(self, pet, now):
        """Is there any use in stamina food for this fish?"""
        return (not self.sandbox and pet in self.own and pet.stage != "baby" and not pet.unfit
                and contest.stamina(pet, now) < contest.max_stamina(pet))

    def give_snack(self, pet, kind, now):
        """Returns the stamina it brought back, or 0 if it was not given."""
        if not self.snacks.get(kind) or not self.can_snack(pet, now):
            return 0
        self.snacks[kind] -= 1
        if not self.snacks[kind]:
            del self.snacks[kind]
        before = contest.stamina(pet, now)
        pet.stamina, pet.stamina_at = min(before + SNACKS[kind][2], float(contest.max_stamina(pet))), now
        return max(1, round(pet.stamina - before))

    def buy_food(self, kind):
        price, pieces = TREATS[kind][1:3]
        if self.sandbox or self.coins < price or not self.packs_left(kind):
            return False
        self.coins -= price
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

    def use_pellet(self):
        """Take one out of stock.  False if there is none; the sandbox never runs out."""
        if self.sandbox:
            return True
        if self.pellets < 1:
            return False
        self.pellets -= 1
        self.ran_out = not self.pellets
        return True

    def buy_pellets(self):
        if self.sandbox or self.coins < PELLET_PRICE:
            return False
        self.coins -= PELLET_PRICE
        self.pellets += PELLET_PACK
        self.ran_out = False
        return True

    @property
    def foods(self):
        """What you can feed with now: pellets, and the buff food you have."""
        return [PELLET] + ([] if self.sandbox else [k for k in TREATS if self.food.get(k)])

    def next_food(self, by=1):
        """The next of them, round and round."""
        foods = self.foods
        self.feed = foods[(foods.index(self.feed) + by) % len(foods) if self.feed in foods else 0]
        return self.feed

    def return_food(self, kind, stocked=0):
        """A treat nobody ate goes back in the tin, and a pellet that came out of stock back in the box."""
        self.pellets += stocked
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
        pet = Pet(kind, self.default_name(), shown=len(self.housed) < self.capacity, genome=genome,
                  nature=self.pick_nature(self.fish))
        self.enrol(pet)
        self.fish.append(pet)
        return pet

    def enrol(self, pet):
        """Its own number in the family (play fish have none)."""
        if not self.sandbox:
            pet.id, self.next_id = self.next_id, self.next_id + 1

    def pick_nature(self, pets):
        """A personality the fewest of these fish have, so a tank is a mixed bunch."""
        have = [p.nature for p in pets]
        fewest = min(have.count(n) for n in NATURES)
        return self.rng.choice([n for n in NATURES if have.count(n) == fewest])

    def starter(self):
        """A pair: one nearly grown, so the first adult is not far off."""
        first = self.new_fish(START)
        first.xp = START_MEALS
        self.companion(first, START_MATE, dict(STAGES)["juvenile"])

    def companion(self, pet, kind, meals):
        mate = self.new_fish(kind)
        mate.xp, mate.sex = meals, "female" if pet.sex == "male" else "male"

    def catch_up(self):
        """A save from before the first steps.  A tank that has only just begun gets what new ones start
        with now; an older one has long taken them."""
        begun = (len(self.own) > 1 or self.owned or self.bought or self.rooms or self.claimed
                 or any(p.stage == "adult" for p in self.own))
        if begun:
            self.steps = {kind: row[1] for kind, row in STEPS.items()}
            return
        self.coins += START_COINS
        self.companion(self.own[0], START_MATE, START_MEALS)
        self.gifted = True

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
        self.progress_step("buy")
        if kind == MYSTERY:                               # stays a baby: its colours are the surprise
            return self.new_fish(MYSTERY, genes.random_fish(self.rng.choice(list(FISH)), self.rng))
        self.bought[kind] = self.bought.get(kind, 0) + 1
        pet = self.new_fish(kind)
        pet.xp = dict(STAGES)["juvenile"]                 # shop fish arrive half grown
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
        value *= 1 + SELL_RIBBON * min(self.first_places(pet), SELL_RIBBONS)
        value += FISH[genes.type_of(pet.genome)][1] * SELL[pet.stage] * SELL_GRADE[pet.grade]
        return round(value + SELL_TRAINED * max(0, sum(pet.stats.values()) - SELL_BORN))

    @staticmethod
    def first_places(pet):
        """In shows, tournaments and races together."""
        return pet.ribbons + sum(n for won in (pet.trophies, pet.race_trophies)
                                 for key, n in won.items() if key.endswith(":1"))

    def sell(self, pet):
        """Returns the coins paid, or 0 if it can't be sold."""
        if self.sandbox:
            return 0
        value = self.sell_value(pet)
        if not self.release(pet, "sold"):
            return 0
        self.coins += value
        return value

    # ------------------------------------------------------------ room in the tank
    @property
    def capacity(self):
        return MAX_FISH + self.rooms + legacy.places(self)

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
        return pet in self.fish and pet.stage == "adult" and not pet.unfit and not pet.leaving

    def partners(self, pet):
        """Who this fish can have a baby with: the one it is paired with, or anyone in the sandbox."""
        if not self.can_parent(pet):
            return []
        if not self.sandbox:
            mate = pairs.mate(self, pet)
            return [mate] if mate and mate.sex != pet.sex and self.can_parent(mate) else []
        return [p for p in self.fish if p.sex != pet.sex and self.can_parent(p)]

    def breed(self, mum, dad):
        """Returns the baby, or None if they can't or you can't afford it."""
        if dad not in self.partners(mum) or self.coins < self.breed_cost:
            return None
        self.coins -= self.breed_cost
        baby = self.new_fish(BRED, genes.breed(mum.genome, dad.genome, self.rng))
        baby.stats = contest.inherit(mum.stats, dad.stats, self.rng)
        baby.caps = contest.inherit_caps(mum.caps, dad.caps, self.rng)
        baby.parents, baby.parent_ids = [mum.name, dad.name], [mum.id, dad.id]
        self.tally["born"] += not self.sandbox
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
        wait = round(EGG_TIME * self.boon("eggs"))
        pairs.record(self, owner, partner)["bred"] = now + pairs.BREED_REST
        self.clutch = {"owner": owner.name, "genes": genes.breed(owner.genome, partner.genome, self.rng),
                       "ready": now + wait, "wait": wait, "x": int(x), "parents": [owner.name, partner.name],
                       "parent_ids": [owner.id, partner.id],
                       "stats": contest.inherit(owner.stats, partner.stats, self.rng),
                       "caps": contest.inherit_caps(owner.caps, partner.caps, self.rng)}
        return self.clutch

    def hatch(self, now):
        """The baby, once the eggs are ready (they wait while you are in the sandbox)."""
        if self.sandbox or not self.clutch or now < self.clutch["ready"]:
            return None
        baby = self.new_fish(BRED, self.clutch["genes"])
        baby.fry, baby.parents = FRY_TIME, self.clutch["parents"]
        baby.parent_ids = self.clutch.get("parent_ids", [])
        self.tally["born"] += 1
        baby.stats = self.clutch.get("stats") or baby.stats
        baby.caps = self.clutch.get("caps") or baby.caps
        self.clutch = self.keeper = None
        return baby

    def egg_progress(self, now):
        return 0.0 if not self.clutch else max(0.0, min(1.0, 1 - (self.clutch["ready"] - now) / self.clutch["wait"]))

    # ------------------------------------------------------------ sandbox
    def set_sandbox(self, on):
        """Your own fish are paused while you play.  The first visit starts with copies of
        the fish in your tank; later visits find the sandbox as you left it."""
        if on and not self.play:
            # a copy of a mystery fish gets other genes, or it would give the secret away
            self.play = [Pet(p.kind, p.name, p.xp, nature=p.nature, sex=p.sex, genome=genes.random_fish(
                             self.rng.choice(list(FISH)), self.rng) if p.hidden else p.genome)
                         for p in self.housed]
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
        """At least one fish stays in the tank, and no more than it has places for.  One that is ready to
        leave can't be put away for later."""
        if pet.away:                          # its place is kept
            return False
        return self.can_spare(pet) and not pet.leaving if pet.shown else len(self.housed) < self.capacity

    def can_spare(self, pet):
        """Would another fish still swim in the tank without this one?"""
        return not pet.away and (not pet.shown or any(p is not pet for p in self.tank))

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

    def release(self, pet, fate="released"):
        """Give a fish away for good. The last one in the tank stays, and one that is ready to leave has a
        farewell instead (legacy.py)."""
        if pet not in self.fish or not self.can_spare(pet) or pet.leaving or pet.away:
            return False
        if not self.sandbox:
            legacy.remember(self, pet, fate)
        self.drop_out(pet)
        return True

    def drop_out(self, pet):
        """It is gone, and from all it was part of."""
        self.fish.remove(pet)
        pairs.forget(self, pet)
        if pet is self.cup_pet:                       # gone: it can't finish its tournament
            self.cup = self.cup_pet = None

    def buy(self, item):
        """An upgrade or decoration."""
        price = CATALOG[item][1]
        if self.sandbox or item in self.owned or item in GIFTS or self.coins < price:
            return False
        if (self.needs(item) and self.needs(item) not in self.owned) or self.decor_lock(item):
            return False
        self.coins -= price
        self.owned.add(item)
        self.trim_decor(item)
        if item in HELPERS:
            self.show_helper(item, True)
        return True

    decor_sold, collectors = tuple(k for k in DECOR if k not in GIFTS), tuple(HELPERS)      # what counts for a star

    @property
    def helpers(self):
        """The coin collector that is out, as a list: there is room for only one."""
        return [k for k in HELPERS if k in self.owned and k not in self.helpers_hidden][-1:]

    @property
    def decor_out(self):
        """The decorations standing in the tank."""
        return [k for k in DECOR if k in self.owned and k not in self.decor_hidden]

    def decor_lock(self, kind):
        """What a fish of yours has to win before this is for sale, in words, or None.  A win counts for good,
        whatever becomes of the fish."""
        goal = TROPHY_DECOR.get(kind)
        if not goal or kind in self.owned or goal in self.stars:
            return None
        text, need = next((row[2], row[3]) for row in legacy.GOALS if row[0] == goal)
        return None if legacy.progress(self)[goal] >= need else text

    def trim_decor(self, *new):
        """No more in the tank than there is room for: the new ones wait first.  Nothing is lost.
        True if any had to."""
        out = sorted(self.decor_out, key=lambda k: k in new)[MAX_DECOR:]
        self.decor_hidden |= set(out)
        return bool(out)

    def decor_waits(self, kind):
        """What a new one has to wait with because there is no room for it, in words, or ""."""
        return "put away" if kind in self.decor_hidden else ""

    def works_out(self, pet, kind, now):
        """A fish has played on one of the GYM decorations.  Returns the stat it gained a point of, or None."""
        if (self.sandbox or pet not in self.own or kind not in self.decor_out or kind not in GYM
                or pet.stage == "baby" or pet.unfit or pet.leaving):
            return None
        day = contest.today(now)
        done = pet.played[1] if pet.played[0] == day else 0
        room = [s for s in contest.STATS if pet.stats[s] < pet.caps[s] and GYM[kind][0] in (s, None)]
        if done >= GYM_DAY or not room or self.rng.random() >= GYM_ODDS:
            return None
        stat = self.rng.choice(room)
        pet.stats[stat] += 1
        pet.played = day, done + 1
        return stat

    def decor_words(self, kind):
        """What it does, in words."""
        return GYM[kind][1] if kind in GYM else DECOR_EFFECTS[kind][2]

    def set_decor_effect(self, kind, on):
        if on:
            self.decor_off.discard(kind)
        elif kind in DECOR_EFFECTS:
            self.decor_off.add(kind)

    def show_decor(self, kind, on):
        """False if the tank is full of them already."""
        if on and kind not in self.decor_out and len(self.decor_out) >= MAX_DECOR:
            return False
        if on:
            self.decor_hidden.discard(kind)
        elif kind in DECOR:
            self.decor_hidden.add(kind)
        return True

    @property
    def feeder_out(self):
        """Does the auto feeder hang in the tank?  It feeds the fish just the same when it does not."""
        return "autofeeder" in self.owned and self.feeder_shown

    def show_helper(self, kind, on):
        if on:
            self.helpers_hidden = set(HELPERS) - {kind}      # the others make room
        elif kind in HELPERS:
            self.helpers_hidden.add(kind)

    # ------------------------------------------------------------ today's fish
    def refresh_daily(self, now):
        """New fish for sale once a day (your PC's date), and the pack limits start over.  True if they changed."""
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        if day == self.daily_day:
            return False
        self.daily_day, self.restocked, self.packs = day, 0, {}
        self.stock()
        return True

    def stock(self):
        self.daily = [self.offer() for _ in range(self.rng.randint(*DAILY_COUNT))]
        self.daily_background = self.offer_background()

    @property
    def restock_price(self):
        """What the next refresh of today's shop costs, or None: no more until tomorrow."""
        return RESTOCK[self.restocked] if self.restocked < len(RESTOCK) else None

    def restock(self):
        """Other fish and another wallpaper, today.  The pack limits stay as they are.  True if it was done."""
        price = self.restock_price
        if self.sandbox or price is None or self.coins < price:
            return False
        self.coins -= price
        self.restocked += 1
        self.stock()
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
        self.progress_step("buy")
        pet = self.new_fish(genes.type_of(offer["genes"]), offer["genes"])
        pet.xp, pet.sex = dict(STAGES)[offer["stage"]], offer["sex"]
        return pet

    # ------------------------------------------------------------ wallpapers
    def offer_background(self):
        """Today's wallpaper: one you don't own yet, at a price that moves a little from day to day."""
        left = [k for k in BACKGROUNDS if k not in self.backgrounds]
        if not left:
            return None
        if self.daily_background and len(left) > 1:              # not the same one again
            left = [k for k in left if k != self.daily_background["key"]]
        key = self.rng.choice(left)
        price = BACKGROUNDS[key][1] * self.rng.uniform(1 - DAILY_HAGGLE, 1 + DAILY_HAGGLE)
        return {"key": key, "price": 5 * round(price / 5)}

    def buy_background(self):
        """Buys today's wallpaper and puts it on, whenever you last switched.  Returns its key, or None.
        Then there is no other until tomorrow, or until you pay for one (restock)."""
        offer = self.daily_background
        if self.sandbox or not offer or self.coins < offer["price"]:
            return None
        self.coins -= offer["price"]
        self.backgrounds.add(offer["key"])
        self.daily_background = None
        self.wallpaper = offer["key"]
        self.wall_until = self.last + WALL_REST
        return offer["key"]

    def use_wallpaper(self, key):
        """Choose one you own, or "" for your own.  False if you don't have it."""
        if key and key not in self.backgrounds:
            return False
        self.wallpaper = key
        return True

    def switch_wallpaper(self, key, now):
        """The same by hand: then it stays on for a while.  Back to your own is always possible."""
        if key and (key == self.wallpaper or now < self.wall_until) or not self.use_wallpaper(key):
            return False
        if key:
            self.wall_until = now + WALL_REST
        return True

    # ------------------------------------------------------------ saving
    def save(self, path):
        def entries(pets):
            return [{"kind": p.kind, "name": p.name, "xp": p.xp, "hunger": p.hunger,
                     "sick": p.sick, "shown": p.shown, "earned": p.earned,
                     "genes": p.genome, "nature": p.nature, "buffs": p.buffs,
                     "sex": p.sex, "ribbons": p.ribbons, "parents": p.parents, "fry": p.fry, "love": p.love,
                     "gift": p.gift_clock, "played": list(p.played), "find": p.find_clock, "nibbles": p.nibbles, "stats": p.stats, "caps": p.caps,
                     "ill": p.ill, "care_until": p.care_until, "well_until": p.well_until,
                     "single_until": p.single_until, "stamina": p.stamina, "stamina_at": p.stamina_at, "rank": p.rank, "trophies": p.trophies,
                     "race_rank": p.race_rank, "race_trophies": p.race_trophies,
                     "entries": [p.entries[0], sorted(p.entries[1])], "id": p.id, "parent_ids": p.parent_ids,
                     "days": p.days, "swum": p.swum, "swum_day": p.swum_day,
                     "defended": p.defended, "proud": p.proud} for p in pets]

        clutch = self.clutch and {**self.clutch, "keeper": self.own.index(self.keeper)
                                  if self.keeper in self.own else None}
        cup = self.cup and self.cup_pet in self.own and {**self.cup, "pet": self.own.index(self.cup_pet)}
        data = {"version": 3, "cup": cup or None, "trip": expedition.write(self), "trip_rank": self.trip_rank, "trip_rule": self.trip_rule, "trip_days": {str(k): day for k, day in self.trip_days.items()}, "rivals": self.rivals, "races": self.races, "coins": self.coins, "owned": sorted(self.owned), "decor": self.decor, "decor_y": self.decor_y,
                "hotkey": self.hotkey, "size": self.size, "show_names": self.show_names, "sound": self.sound,
                "food_key": self.food_key, "sfx": self.sfx,
                "hostile": self.hostile, "invaders": self.invaders, "grudge": self.grudge,
                "helpers_hidden": sorted(self.helpers_hidden), "decor_hidden": sorted(self.decor_hidden), "decor_off": sorted(self.decor_off),
                "feeder_at": self.feeder_at, "feeder_shown": self.feeder_shown,
                "daily": {"day": self.daily_day, "offers": self.daily, "background": self.daily_background, "restocked": self.restocked},
                "backgrounds": sorted(self.backgrounds), "wallpaper": self.wallpaper, "wall_until": self.wall_until,
                "bonds": pairs.write(self, self.last), "auto_breed": self.auto_breed,
                "original_wallpaper": self.original_wallpaper,
                "pellets": self.pellets, "food": self.food, "feed": self.feed, "packs": self.packs, "snacks": self.snacks, "rooms": self.rooms,
                "bought": self.bought, "book": {k: sorted(v) for k, v in self.book.items()}, "shows": self.shows, "clutch": clutch,
                "theme": {"mode": self.theme_mode, "done": self.theme_done, **self.theme_picks},
                "orders": self.orders, "orders_day": self.orders_day, "swap_day": self.swap_day,
                "steps": self.steps, "quests": self.quests, "quests_day": self.quests_day, "rewards": self.unpaid,
                "past": self.past, "tally": self.tally, "stars": sorted(self.stars), "rank": self.rank, "card_at": self.card_at,
                "claimed": sorted(self.claimed), "surprises": self.surprises, "letters": self.letters,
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
            game.rank = min(number(data, "rank", 0), len(legacy.RANKS) - 1)      # and these come with some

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
                    pets[-1].id, pets[-1].parent_ids = number(p, "id", 0), legacy.read_ids(p.get("parent_ids"))
                    pets[-1].days = min(number(p, "days", 0), legacy.RETIRE_AT)
                    pets[-1].swum, pets[-1].swum_day = number(p, "swum", 0.0, float), str(p.get("swum_day") or "")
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
                    pet.caps = contest.read_caps(p.get("caps"), p.get("cap"), pet.stats, random.Random(f"cap{genes.art_id(genome)}{len(pets)}"))
                    pet.stamina_at = number(p, "stamina_at", 0.0, float)
                    pet.defended, pet.proud = min(number(p, "defended", 0), 9999), str(p.get("proud") or "")
                    played = p.get("played")
                    if isinstance(played, list) and len(played) == 2 and type(played[1]) is int:
                        pet.played = str(played[0]), max(0, played[1])
                    pet.rank = min(number(p, "rank", 0), len(contest.LEVELS) - 1)
                    pet.trophies = contest.read_trophies(p.get("trophies"))
                    pet.race_rank = min(number(p, "race_rank", 0), len(contest.LEVELS) - 1)
                    pet.race_trophies = contest.read_trophies(p.get("race_trophies"))
                    most = float(contest.max_stamina(pet))          # after the trophies: they raise it
                    pet.stamina = min(number(p, "stamina", most, float), most)
                    pet.single_until = min(number(p, "single_until", 0.0, float), now + pairs.SEPARATE_REST)
                    pet.entries = contest.read_entries(p.get("entries"))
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
            game.past = legacy.read_past(data.get("past"))
            taken = set(game.past)
            for pet in game.own:                       # an older save, or a damaged one: a new number for those without
                pet.id = 0 if pet.id in taken else pet.id
                taken.add(pet.id)
            eggs = data.get("clutch") if isinstance(data.get("clutch"), dict) else {}
            named = [i for p in game.own for i in p.parent_ids] + [i for r in game.past.values() for i in r["parents"]]
            game.next_id = max([0, *taken, *named, *legacy.read_ids(eggs.get("parent_ids"))]) + 1
            for pet in game.own:
                if not pet.id:
                    game.enrol(pet)
            if entries and not any(isinstance(p, dict) and "parent_ids" in p for p in entries):
                legacy.find_parents(game.own)          # from before there was a family tree
            if not game.own:
                game.starter()
            seen = data.get("tally") if isinstance(data.get("tally"), dict) else {}
            game.tally = {"born": number(seen, "born", sum(bool(p.parents) for p in game.own)),
                          "shows": number(seen, "shows", sum(p.ribbons for p in game.own))}
            known_goals, starred = {row[0] for row in legacy.GOALS}, data.get("stars")
            game.stars = {k for k in starred if isinstance(k, str) and k in known_goals} if isinstance(starred, list) else set()
            game.card_at = min(number(data, "card_at", 0.0, float), now + legacy.CARD_EVERY[1])
            game.bought = {k: number(data["bought"], k, 0) for k in data.get("bought") or {} if k in FISH}
            game.decor = {k: number(data["decor"], k, 0) for k in data.get("decor") or {} if k in DECOR}
            heights = data.get("decor_y")
            game.decor_y = {k: number(heights, k, 0) for k in heights if k in FLOATING} if isinstance(heights, dict) else {}
            game.hotkey = str(data.get("hotkey") or game.hotkey)
            game.food_key = str(data.get("food_key") or game.food_key)
            if game.food_key == game.hotkey:             # you had already given that one to the feeder
                game.food_key = "ctrl+alt+f"
            game.size = data.get("size") if data.get("size") in SIZES else 1.0
            game.show_names = bool(data.get("show_names", True))
            game.sound = bool(data.get("sound", True))
            game.sfx = bool(data.get("sfx", game.sound))      # an older save had one switch for all
            game.hostile = bool(data.get("hostile", True))
            game.invaders, game.grudge = bool(data.get("invaders", True)), invasion.read(data.get("grudge"))
            hidden = data.get("helpers_hidden",       # an older save had one collector, shown or not
                              [] if data.get("helper_shown", True) else list(HELPERS))
            game.helpers_hidden = {k for k in hidden if k in HELPERS}
            for kind in game.helpers:                  # an older save may have had several out
                game.show_helper(kind, True)
            game.pellets = number(data, "pellets", PELLET_PACK)
            game.letters = letters.read(data.get("letters"))
            game.decor_hidden = {k for k in data.get("decor_hidden") or [] if k in DECOR}
            game.decor_off = {k for k in data.get("decor_off") or [] if k in DECOR_EFFECTS}
            game.trimmed = game.trim_decor()              # an older save may have more than there is room for now
            at = data.get("feeder_at")
            if isinstance(at, list) and len(at) == 2 and all(type(v) in (int, float) and math.isfinite(v) for v in at):
                game.feeder_at = at
            game.feeder_shown = bool(data.get("feeder_shown", True))
            game.food = {k: number(data["food"], k, 0) for k in data.get("food") or {}
                         if k in TREATS and number(data["food"], k, 0) > 0}
            game.feed = data.get("feed") if data.get("feed") in game.food else PELLET
            packs = data.get("packs") or {}
            game.packs = {k: number(packs, k, 0) for k in packs if k in TREAT_LIMIT or k in SNACKS}
            snacks = data.get("snacks") or {}
            game.snacks = {k: number(snacks, k, 0) for k in snacks if k in SNACKS and number(snacks, k, 0) > 0}
            if "mealworm" in (data.get("food") or {}):    # mealworm packs are no longer sold: pay them back
                game.coins += MEALWORM_REFUND * max(0, number(data["food"], "mealworm", 0))
            book = data.get("book", {})
            valid = {"types": set(genes.TYPES), "patterns": set(genes.PATTERNS), "extras": {"shimmer", "giant"}, "wild": set(genes.WILD_PATTERNS),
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
            game.swap_day = str(data.get("swap_day") or "")
            quests = data.get("quests")
            if isinstance(quests, list):
                game.quests = [q for q in map(read_quest, quests[:QUESTS_A_DAY]) if q]
                game.quests_day = str(data.get("quests_day") or "")
            rewards = data.get("rewards")
            if isinstance(rewards, list):
                game.unpaid = [r for r in map(read_reward, rewards) if r]
            game.surprises = bool(data.get("surprises", True))
            game.auto_breed = bool(data.get("auto_breed"))
            pairs.read(game, data.get("bonds"), now)
            steps = data.get("steps")
            if isinstance(steps, dict):
                game.steps = {k: min(number(steps, k, 0), row[1]) for k, row in STEPS.items() if number(steps, k, 0) > 0}
            else:
                game.catch_up()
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
                                       "ready": float(clutch["ready"]),
                                       "wait": number(clutch, "wait", EGG_TIME) or EGG_TIME, "x": int(clutch["x"]),
                                       "parents": [clean_name(n) for n in clutch.get("parents") or []][:2],
                                       "parent_ids": legacy.read_ids(clutch.get("parent_ids")),
                                       "stats": contest.read_stats(clutch.get("stats"))}
                        game.clutch["caps"] = contest.read_caps(clutch.get("caps"), clutch.get("cap"), game.clutch["stats"] or {}, game.rng)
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
            game.trip_rank, game.trip_rule = min(number(data, "trip_rank", 0), 99), "free" if data.get("trip_rule") == "free" else ""
            game.trip_days = expedition.read_days(data.get("trip_days"))
            expedition.read(game, data.get("trip"))
            try:                                          # damaged shows are just forgotten
                saved = data["shows"] if "shows" in data else [data["show"]] if "show" in data else []
                game.shows = [read_show(s) for s in saved if s["theme"]][:SHOWS]
            except (KeyError, TypeError, ValueError, AttributeError):
                game.shows = []
            daily = data.get("daily", {})
            game.daily_day = str(daily.get("day", ""))
            game.restocked = min(number(daily, "restocked", 0), len(RESTOCK))
            game.daily = [{"genes": genome, "stage": o["stage"], "price": max(1, int(o["price"])),
                           "sex": o["sex"] if o.get("sex") in SEXES else game.rng.choice(SEXES)}
                          for o in daily.get("offers", [])[:DAILY_COUNT[1]]
                          for genome in [genes.clean(o.get("genes"))]
                          if genome and o.get("stage") in DAILY_STAGES]
            game.backgrounds = {k for k in data.get("backgrounds", []) if k in BACKGROUNDS}
            game.wallpaper = data.get("wallpaper") if data.get("wallpaper") in game.backgrounds else ""
            game.original_wallpaper = str(data.get("original_wallpaper") or "")
            game.wall_until = min(number(data, "wall_until", 0.0, float), now + WALL_REST)     # the clock may have changed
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
        for pet in game.tank:                          # one in care is fed there; the first tick sees whether it is done
            pet.hunger = max(pet.hunger, min(pet.hunger + away * game.hunger_pace(pet), HUNGRY))
        game.last = now
        return game

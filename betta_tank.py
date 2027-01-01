"""Betta Tank: a betta that lives on your desktop.

Run:   pythonw betta_tank.py        (python betta_tank.py shows errors in a console)
       python betta_tank.py --demo  (scripted try-out, uses its own save file)

Feeder shortcut (Ctrl+Alt+F by default): click to drop pellets, Esc / right-click to stop.
Right-click a fish or the tray icon for the menu.
"""
import json
import math
import os
import queue
import random
import shutil
import subprocess
import sys
import time
import tkinter as tk
from tkinter import colorchooser, messagebox
import traceback
import winsound

import autofeeder
import arena
import contest
import decor
import expedition
import farewell
import paper
import prawn
import film
import filming
import game as g
import gamemenu
import genes
import invader
import legacy
import mytank
import outing
import pages
import pairs
import parchment
import paths
import races
import pageant
import raceway
import rivals
import social
import stage
import surprise
import theme
import win
from bubbles import Bubbles
from fish import Fish, load_frames
from hostile import GUARD_PACE, Hostile
from nest import Nest
from sprite import Sprite

SPRITES = os.path.join(paths.BUNDLE, "sprites")
ITEMS = os.path.join(SPRITES, "items")
DEMO = "--demo" in sys.argv
SAVE = os.path.join(paths.DATA, "save_demo.json" if DEMO else "save.json")
LOG = os.path.join(paths.DATA, "error.log")
TICK_MS = 40
HELPER_PACE = {"snail": 3.0, "hermit": 4.0, "ghostcrab": 7.0, "prawn": 11.0}      # how far each coin collector steps
SHELL_TICKS = 4 * 1000 // TICK_MS        # how long a snail or hermit crab stays in its shell once you let go
SHELLED = ("snail", "hermit")            # the ones with a shell to hide in
SWIM_HIGH, SWIM_BOB = 26, 5              # the prawn swims this far above the floor, rising and falling this much
DIG_GAP = (20 * 60, 40 * 60)             # seconds of tank you can see between treasures (with the upgrade)
MAX_PELLETS, MAX_COINS = 10, 20       # a fuller tank raises both
MAX_PAINTING = 2           # fish painted at once; the rest wait their turn
MAX_EFFECTS = 8            # pickup bursts on screen at once
# what the better pellets do (drawn by tools/food_effects.py): pictures in the burst when one is eaten,
# and in the cloud that then stays round the fish, if it leaves one
TREAT_BITES = {"premium": 10, "protein": 12, "gourmet": 15, "royal": 20}
TREAT_CLOUDS = {"gourmet": 24, "royal": 24}
# buff and stamina food (drawn by tools/buff_effects.py): pictures, and what is said over the fish
BUFF_FRAMES, BUFF_WORDS = 34, {"bloodworm": "Coins twice as fast!", "brineshrimp": "Golden touch!", "daphnia": "Full of energy!",
                               "waxworm": "Feeling loved!", "mosquito": "Second wind!", "spirulina": "Quick to learn!",
                               "moonjelly": "Cool and healthy!", "fireshrimp": "Burning with spirit!",
                               "eggyolk": "Growing fast!", "seagrape": "Can't go wrong!", "beefheart": "+15 strength!", "glassworm": "+15 agility!",
                               "clam": "+15 toughness!", "plankton": "+15 focus!", "royaljelly": "+10 to everything!"}
# the special moments (drawn by tools/moment_effects.py) and how many pictures each has
MOMENTS = {"heart": 20, "love": 36, "heartbreak": 26, "treasure": 42, "wonder": 42, "stardust": 28, "glimmer": 14}
ELDER_FRAMES, ELDER_ODDS = 24, .11      # the glints round an elder, and how likely they are in any second
BACKDROPS = ("treasure", "wonder")      # light that belongs behind what comes out of the chest
CHIMES = ("gold", "diamond", "love", "treasure", "visitor")      # sounds of their own; the rest ring like coins
TRAIL_FRAMES = 12
SWAYING, SWAY_FRAMES = ("grass", "redplant", *g.FLOATING), 16   # decorations that move with the water
GATES = {"vent": (0, -.46), "castle": (-.10, .29), "wreck": (.03, .19)}      # where their bubbles come from: from the middle, as a part of the size
BOB = 5                    # pixels the floating ones go up and down
SIGN_TICKS = 45            # how long you see which food you changed to
MAX_SPARKLES = 14          # of those bursts and clouds on screen at once
FEEDER_TIMEOUT = 30
LOW_EVERY = 30 * 60        # seconds between two reminders that the pellets run low
CORNERS = {"right": "Bottom right corner", "left": "Bottom left corner"}      # where the fish keep to while you work
CORNER = .22, .28          # how much of the tank that is: across, and up from the floor
CORNER_LEAST = 340, 240    # and at least this many pixels


def log(text):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200_000:
            os.remove(LOG)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text.rstrip() + "\n")
    except OSError:
        pass


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def names(pets):
    """"Coral", "Coral and Pip", "Coral, Pip and 2 more"."""
    if len(pets) > 2:
        return f"{pets[0].name}, {pets[1].name} and {len(pets) - 2} more"
    return " and ".join(p.name for p in pets)


class App:
    def __init__(self, root):
        self.root = root
        theme.install(root)
        self.left, self.top, self.right, self.bottom = win.work_area()
        self.game = g.Game.load(SAVE, time.time())
        self.meta = {}                           # art folder -> sizes and mouth positions
        self.cache = {}
        self.painting = {}                       # art -> the process painting a bred fish
        self.unpainted = set()                   # arts that failed, so we don't retry them
        self.waiting = {}                        # art -> genome, next in line
        self.later = {}                          # the same, for when nobody else is waiting
        self.reached = {key for key, *_ in self.game.ready_rewards()}      # the collection rewards you know of: the seal shows the old ones
        self.drop_unused_art()
        self.pellets, self.coins, self.decor = [], [], {}
        self.letter = None                       # the letter you are reading
        self.machine = None                      # the auto feeder, if you own it and want to see it
        self.effects = []                        # pickup bursts in flight
        self.sparkles = []                       # bursts and clouds of the better pellets
        self.combo, self.picked_at = 0, 0.0      # quick pickups ring higher and higher
        self.hidden = self.user_hidden = False
        self.focus = ""                               # focus mode: the corner the fish keep to (CORNERS), or ""
        self.unasked = False                          # the tank does something by itself: focus mode keeps that quiet
        self.low_at = 0.0                             # when a fish may next remind you of the pellets
        self.pile = None                              # how the windows lay when the decorations were last put back
        self.picking = False                     # a colour chooser is open
        self.overlay = None
        self.food_sign, self.food_until = None, 0     # the food you changed to, beside the cursor
        self.feeder_clock = 0
        self.helpers = {}                        # kind -> the coin collector crawling about
        self.dig_in = random.uniform(*DIG_GAP) / 2      # until it next turns up treasure
        self.helper_cache = {}
        self.bubble = None
        self.bubble_place = None
        self.bubble_until = self.nag_at = 0
        self.ticks = 0
        self.speaker = None
        self.frame_cache = {}
        self.fishes = []
        self.arriving = {}                       # new pet -> where it appears (None: from the top)
        self.court = None                        # the courtship going on, if any
        self.wooing = None                       # two fish dancing: will they be a pair?
        self.match = None                        # the tournament match being watched
        self.pageant = None                      # the fish show being watched
        self.heat, self.raced = None, ""         # the race being watched, and how the last one went
        self.workout, self.trained = None, ""    # the training session being watched, and how the last one went
        self.outing, self.outing_at, self.tripped, self.trip_last = None, None, "", 0.0      # the expedition's window, where it was, how the last one went, and its clock
        self.last_team = []                     # who went on it
        self.parting = self.party = None         # a farewell, and the ceremony for a new rank
        self.nest, self.nest_at = None, {}       # the bubble nest; where each fish likes to build

        self.bubbles = Bubbles(lambda image: Sprite(root, image),
                               [self.picture(ITEMS, f"bubble_{i}.png") for i in range(3)],
                               self.picture(ITEMS, "bubble_pop.png"), self.bubble_click)
        self.size_choice = tk.DoubleVar(value=self.game.size)
        self.names_choice = tk.BooleanVar(value=self.game.show_names)
        self.sound_choice = tk.BooleanVar(value=self.game.sound)
        self.sfx_choice = tk.BooleanVar(value=self.game.sfx)
        paper.Press.click = lambda: self.sfx("click")
        self.hostile_choice = tk.BooleanVar(value=self.game.hostile)
        self.hostile = Hostile(self)
        self.invader_choice = tk.BooleanVar(value=self.game.invaders)
        self.invasion = invader.Band(self)
        self.surprise_choice = tk.BooleanVar(value=self.game.surprises)
        self.surprises = surprise.Surprises(self)
        self.auto_choice, self.auto_at = tk.BooleanVar(value=self.game.auto_breed), 0.0      # when it next looks for a pair
        self.dialogs = []
        self.studio = filming.Studio(self, log)
        self.eyed_told = None                    # the clutch whose "eyes" we have said so about
        self.fish_window = None                           # the details of one fish
        Sprite.tuck = self.tuck
        self.snip = None                         # Windows' screenshot screen, while it is up
        self.game_menu, self.menu_open = None, False      # the main window; is a right-click menu up?
        self.game.refresh_daily(time.time())
        ordered = self.game.refresh_orders(time.time())
        quested = self.game.refresh_quests(time.time())
        self.sync_fish()
        self.sync_shop()
        self.paint_daily()

        self.shell = win.Shell(os.path.join(ITEMS, "tray.ico"), {"hotkey": self.game.hotkey, "food_key": self.game.food_key}, log)
        self.shell.start()
        self.shell.ready.wait(3)
        hungry = any(f.pet.wants_food() for f in self.fishes)
        hello = f"Hello! Press {self.hotkey_label()} to feed me." if hungry else "Hello! I'm full for now."
        news = (ordered or quested) and not self.game.sandbox
        if self.game.gifted:                     # a tank begun before new players got a pair
            hello = f"A gift for your new tank:\na friend, and {g.START_COINS} coins!\nSee Open menu > Quests."
            self.persist()
        elif news:
            hello += "\nThere are new quests!\n(Open menu > Quests)"
        if self.game.trimmed:
            hello += (f"\nThe tank now holds {g.MAX_DECOR} decorations.\n"
                      "Choose yours in the shop, under Decor.")
            self.persist()
        self.say(hello, 10 if self.game.trimmed else 8 if news or self.game.gifted else 5)
        if self.game.rescued:
            log(f"damaged save kept as {self.game.rescued}")
            self.say("Your save file was damaged.\nI kept a copy of it:\n" + os.path.basename(self.game.rescued), 20)
        self.welcome_back()
        root.after(TICK_MS, self.loop)

    # ------------------------------------------------------------ pictures
    def picture(self, *path):
        if path not in self.cache:
            self.cache[path] = tk.PhotoImage(file=os.path.join(*path))
        return self.cache[path]

    def picture_facing(self, way, *path):
        """The picture, or for something going left (-1) its mirror image."""
        if way > 0:
            return self.picture(*path)
        if ("left", path) not in self.cache:
            self.cache["left", path] = self.mirrored(self.picture(*path))
        return self.cache["left", path]

    def mirrored(self, image):
        flipped = tk.PhotoImage(width=image.width(), height=image.height())
        self.root.tk.call(flipped, "copy", image, "-subsample", -1, 1)
        return flipped

    def frames(self, look):
        """Fish pictures for (art folder, stage, size), shared by fish that look the same."""
        if look not in self.frame_cache:
            art, stage, size = look
            self.frame_cache[look] = load_frames(self.root, os.path.join(paths.art_dir(art), stage),
                                                 self.meta[art][stage]["mouth"], size,
                                                 self.meta[art][stage].get("flare"))
        return self.frame_cache[look]

    # ------------------------------------------------------------ pictures of bred fish
    def load_meta(self, art):
        """True if the pictures in this folder are ready (meta.json is written last)."""
        if art not in self.meta:
            try:
                with open(os.path.join(paths.art_dir(art), "meta.json"), encoding="utf-8") as f:
                    self.meta[art] = json.load(f)
            except (OSError, ValueError):
                return False
        return True

    def art_for(self, pet, worn=None):
        """The folder to draw this fish from.  While its own pictures are painted it keeps
        the ones it is wearing, or shows the plain fish of its type."""
        ready = self.load_meta(pet.painted)
        if not ready:
            self.paint(pet)                   # a mystery fish is painted early, ready to show
        if pet.hidden or ready:
            self.load_meta(pet.art)
            return pet.art
        if worn and worn.startswith("painted/"):
            return worn
        art = genes.stand_in(pet.genome)
        self.load_meta(art)
        return art

    def paint(self, pet):
        """Paint a bred fish in its own process, so the tank keeps swimming."""
        art = pet.painted
        if art not in self.painting and art not in self.unpainted:
            self.later.pop(art, None)
            self.waiting[art] = pet.genome
            self.start_painting()

    def paint_daily(self):
        """Today's fish for sale, painted ahead so the shop has their pictures when you look."""
        for offer in self.game.daily:
            self.art_for(g.Pet(genes.type_of(offer["genes"]), "", genome=offer["genes"]))
        self.paint_shows()

    def paint_shows(self):
        """And everyone in today's shows, once there is nothing more urgent to paint: it takes a while,
        and one that isn't ready when it comes on is seen in the plain colours of its type."""
        self.game.refresh_shows(time.time())
        self.later = {}
        for show in self.game.shows:
            for r in show["rivals"] if not show["result"] else ():
                art = "genes" in r and "painted/" + genes.art_id(r["genes"])
                if art and not self.load_meta(art) and not any(art in known for known in (self.painting, self.unpainted, self.waiting)):
                    self.later[art] = r["genes"]
        self.start_painting()

    def start_painting(self):
        while (self.waiting or self.later) and len(self.painting) < MAX_PAINTING:
            line = self.waiting or self.later
            art = next(iter(line))
            self.start_one(art, line.pop(art))

    def start_one(self, art, genome):
        # a built .exe has no Python beside it, so it runs itself as the painter
        painter = ["--paint"] if paths.FROZEN else [os.path.join(paths.BUNDLE, "tools", "bred_art.py")]
        try:
            with open(LOG, "a", encoding="utf-8") as errors:
                self.painting[art] = subprocess.Popen(
                    [sys.executable, *painter, json.dumps(genome)],
                    stdout=subprocess.DEVNULL, stderr=errors, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            self.unpainted.add(art)
            log(traceback.format_exc())

    def check_painting(self):
        done = [art for art, job in self.painting.items() if job.poll() is not None]
        for art in done:
            if self.painting.pop(art).returncode:
                self.unpainted.add(art)
                self.say("I couldn't paint a fish's colours.\nIt needs Pillow and numpy - see error.log.", 8)
        if done:
            self.start_painting()
            self.sync_fish()

    def drop_unused_art(self):
        """Delete the pictures of fish nobody owns any more."""
        folder = paths.art_dir("painted")
        used = {os.path.basename(p.painted) for p in self.game.own + self.game.play}
        used |= {genes.art_id(o["genes"]) for o in self.game.daily}
        if self.game.clutch:
            used.add(genes.art_id(self.game.clutch["genes"]))
        if self.game.cup:
            used |= {genes.art_id(e["genes"]) for e in self.game.cup["entrants"]}
        if self.game.trip:
            used |= {genes.art_id(w["genes"]) for w in expedition.cast(self.game.trip)}
        if self.game.grudge:
            used.add(genes.art_id(self.game.grudge["genes"]))
        used |= {genes.art_id(rivals.genome(key)) for key in rivals.RIVALS}
        for level in range(len(races.LEVELS)):        # who swims in the next races
            used |= {genes.art_id(s["genes"]) for s in races.field(self.game, level, list(g.FISH), g.NAMES)}
        used |= {genes.art_id(r["genes"]) for s in self.game.shows for r in s["rivals"] if "genes" in r}
        for name in os.listdir(folder) if os.path.isdir(folder) else []:
            if name not in used:
                shutil.rmtree(os.path.join(folder, name), ignore_errors=True)

    # ------------------------------------------------------------ the fish
    def sync_fish(self):
        """Make the swimming fish match the tank in the rules."""
        for fish in self.fishes[:]:
            if fish.pet not in self.game.tank:
                self.fishes.remove(fish)
                fish.destroy()
        swimming = [f.pet for f in self.fishes]
        for pet in self.game.tank:
            if self.court and pet is self.court.baby and all(p in self.game.tank for p in self.court.parents):
                continue                          # not born yet
            if pet not in swimming:
                first = not self.fishes
                x = (self.left + self.right) / 2 if first else random.randint(self.left + 150, self.right - 150)
                y = (self.top + self.bottom) / 2 if first else random.randint(self.top + 100, self.bottom - 100)
                if pet not in self.arriving:
                    self.fishes.append(Fish(self, pet, x, y))
                    continue
                spot = self.arriving.pop(pet)
                fish = Fish(self, pet, *(spot or (x, self.top - 200)))
                self.fishes.append(fish)
                if spot:
                    self.bubbles.puff(fish.mouth_point, 5, gap=3, limit=14)
                else:
                    social.enter(fish, time.time())
        for fish in self.fishes:
            fish.refresh()
            fish.label()
        used = {f.look for f in self.fishes}
        for look in [k for k in self.frame_cache if k not in used]:
            del self.frame_cache[look]                # free pictures nobody wears

    def splash(self, x):
        """Bubbles just under the surface where a fish dropped in."""
        for i in range(9):
            at = x + random.uniform(-70, 70), self.top + random.uniform(30, 90)
            self.bubbles.puff(lambda at=at: at, 1, size=i % 3, gap=0, limit=16)

    # ------------------------------------------------------------ courtship and birth
    def born(self):
        """End the courtship: the baby appears."""
        court, self.court = self.court, None
        court.end(time.time())
        if court.then:                                # a dance before laying eggs
            court.then()
            return
        baby = court.baby
        if baby not in self.game.fish:
            return
        if baby in self.arriving:
            self.arriving[baby] = (court.x, court.y)
        self.announce(baby)

    def announce(self, baby, text="A baby is born!"):
        self.sync_fish()
        self.refresh_my_fish()
        fish = next((f for f in self.fishes if f.pet is baby), None)
        if fish:
            self.say(text, 4, fish)
        else:
            self.say(text + " The tank is full,\nso it is waiting in My fish.\n(Shop > Bigger tank)", 5)

    # ------------------------------------------------------------ the bubble nest
    def can_nest(self, fish):
        """A fed, healthy adult may build; there is one nest at a time."""
        pet = fish.pet
        if pet.stage != "adult" or pet.unfit or pet.hunger >= g.PECKISH:
            return False
        return not self.nest or (self.nest.owner is pet and not self.nest.full)

    def nest_x(self, fish):
        if self.nest:
            return self.nest.x
        return self.nest_at.setdefault(fish.pet, random.randint(self.left + 200, self.right - 200))

    def blow_nest(self, fish):
        if not self.nest:
            self.nest = Nest(self.root, fish.pet, self.nest_x(fish), self.top,
                             [self.picture(ITEMS, f"bubble_{i}.png") for i in range(3)], self.nest_click)
        self.nest.add()
        self.bubbles.puff(fish.mouth_point)

    def pop_nest(self):
        if self.nest:
            x, top = self.nest.x, self.top
            self.nest.destroy()
            self.nest = None
            self.nest_at.clear()
            self.bubbles.puff(lambda: (x + random.uniform(-40, 40), top + 40), 4, gap=1)

    def tend_nest(self):
        """A nest breaks up when its builder goes hungry, falls sick or leaves the tank.
        Eggs in it are lost then, but only wait while you are in the sandbox."""
        game, now = self.game, time.time()
        if game.sandbox:
            if self.nest and self.nest.eggs:
                self.pop_nest()                       # out of sight; the eggs are kept
            return
        if game.clutch and not self.nest:
            self.restore_nest()
        pet = self.nest and self.nest.owner
        if pet and (pet not in game.tank or pet.unfit or pet.hunger >= g.HUNGRY):
            lost = self.nest.eggs
            self.pop_nest()
            if lost:
                game.clutch = None
                self.persist()
                self.say("The nest broke up, and the eggs\nwere lost. Keep the builder fed!", 5)
        elif self.nest and self.nest.eggs:
            progress = game.egg_progress(now)
            self.nest.set_eggs(progress)
            if progress > .75 and self.eyed_told != game.clutch["ready"]:
                self.eyed_told = game.clutch["ready"]
                self.say("The eggs have little eyes now:\nthey will hatch soon!", 5)

    def nest_click(self, event=None):
        if event is not None and self.overlay:        # feeding: the click is for the water
            self.drop(event.x_root, event.y_root)
            return
        game = self.game
        if game.clutch and self.nest and self.nest.eggs:
            left = max(0, game.clutch["ready"] - time.time())
            stage = "Eyed eggs" if game.egg_progress(time.time()) > .75 else "Eggs"
            owner = next((f for f in self.fishes if f.pet is self.nest.owner), None)
            self.say(f"{stage}: hatching in {int(left // 60)}:{int(left % 60):02d}\n"
                     f"{self.nest.owner.name} is guarding them.", 4, owner)
        else:
            self.pop_nest()

    def restore_nest(self):
        """Eggs from before you closed the game or visited the sandbox: build their nest again."""
        egg = self.game.clutch
        owner = self.game.keeper
        if owner not in self.game.tank or owner.sick:
            self.game.clutch = None                   # nobody left to look after them
            self.persist()
            self.say("The eggs were lost: the fish\nguarding them is gone or sick.", 5)
            return
        if time.time() >= egg["ready"]:
            return                                    # hatching now: no nest needed
        self.nest = Nest(self.root, owner, min(max(egg["x"], self.left + 200), self.right - 200), self.top,
                         [self.picture(ITEMS, f"bubble_{i}.png") for i in range(3)], self.nest_click)
        self.nest.fill()
        self.nest.set_eggs(self.game.egg_progress(time.time()))
        self.art_for(g.Pet(g.BRED, "", genome=egg["genes"]))       # painted by the time they hatch

    def spawn(self, owner, partner):
        """The pair dance under the nest, then lay eggs: a free baby in ten minutes."""
        game = self.game
        if not (self.nest and self.nest.full and self.nest.owner is owner and not game.clutch
                and partner in game.partners(owner) and owner.shown and partner.shown):
            return
        self.court_then_lay(owner, partner)

    def court_then_lay(self, owner, partner, cost=0):
        """The pair dance under the nest, and then the eggs are laid."""
        self.stop_courting()                          # you changed your mind: nothing was laid or paid yet
        parents = [f for pet in (owner, partner) for f in self.fishes if f.pet is pet and not f.dragging]
        if len(parents) == 2:
            self.court = social.Courtship(self, parents, None, time.time(),
                                          then=lambda: self.lay_eggs(owner, partner, cost))
            self.say(f"{owner.name} and {partner.name} are courting...", 4, parents[0])
        else:
            self.lay_eggs(owner, partner, cost)

    def stop_courting(self):
        """Break off a dance.  A sandbox baby already exists, so that one still appears."""
        if self.court and self.court.then:
            self.court.end(time.time())
            self.court = None
        elif self.court:
            self.born()

    def lay_eggs(self, owner, partner, cost=0):
        if not (self.nest and self.nest.full and self.nest.owner is owner):
            return                                    # the nest broke up during the dance
        if not self.game.lay(owner, partner, time.time(), self.nest.x, cost):
            return
        self.art_for(g.Pet(g.BRED, "", genome=self.game.clutch["genes"]))   # painted by the time they hatch
        self.nest.set_eggs(0.0)
        self.persist()
        for pet in (owner, partner):
            fish = next((f for f in self.fishes if f.pet is pet), None)
            if fish:
                self.bubbles.puff(fish.mouth_point, 3, gap=2, limit=14)
        self.say(f"Eggs in the nest! They hatch in {contest.clock(self.game.clutch['wait']).replace('m', ' minutes')}.\nKeep {owner.name} fed.", 6)

    def hatched(self, baby):
        x = self.nest.x if self.nest else None
        self.pop_nest()
        self.art_for(baby)
        self.arriving[baby] = (x, self.top + 60) if x else None
        self.persist()
        self.announce(baby, f"The eggs hatched into tiny fry of grade {baby.grade}!\nRight-click one to name it.")

    def bubble_click(self, event, sprite):
        if self.overlay:
            self.drop(event.x_root, event.y_root)
        else:
            self.bubbles.pop(sprite)

    def describe(self, fish):
        pet = fish.pet
        condition, mood = contest.form(self.game, pet, time.time())
        form = "Sandbox mode" if self.game.sandbox else (f"Mood: {contest.MOODS[mood][0].lower()}\n"
                                                         f"Condition: {contest.CONDITIONS[condition][0].lower()}")
        boosts = f"\n{pet.boosts()}" if pet.boosts() else ""
        full = 1.0 if self.game.sandbox else 0.0 if pet.sick else max(0.0, 1 - pet.hunger / g.HUNGRY)
        fry = f" ({int(pet.fry // 60) + 1} min)" if pet.fry > 0 else ""
        life = "Ready to go back to nature" if pet.leaving else f"{'Elder' if pet.elder else pet.progress()}{fry}, {pet.nature.lower()}"
        rested = None if self.game.sandbox else contest.stamina(pet, time.time()) / contest.max_stamina(pet)
        self.say(f"{pet.name} {pet.sign}: {pet.mood}\n{life}{boosts}",
                 5, fish, bar=full, hearts=None if self.game.sandbox else pet.hearts, below=form, stamina=rested)

    def welcome_back(self):
        """Bonded fish come to say hello."""
        if self.game.sandbox or self.focus:
            return
        for fish in self.fishes:
            if fish.pet.bonded and social.free(fish, time.time()):
                social.welcome_back(fish, time.time())

    # ------------------------------------------------------------ speech bubble
    def say(self, text, seconds=3, fish=None, bar=None, hearts=None, below="", stamina=None):
        """The speech bubble.  Under the text: `hearts` (how many are full), then the text `below`, then
        `bar` (0 to 1), how full the fish is, and `stamina` (0 to 1), how rested."""
        if self.focus and self.unasked and not self.invasion.foe:       # an invader that was here already takes coins: you should know
            return
        if not self.bubble:
            self.bubble = tk.Toplevel(self.root)
            self.bubble.withdraw()
            self.bubble.overrideredirect(True)
            self.bubble.attributes("-topmost", True)
            self.bubble.config(bg="#2a1a36")                   # the outline
            inner = tk.Frame(self.bubble, bg="#fff8e6")
            inner.pack(padx=2, pady=2)
            self.bubble_label = tk.Label(inner, bg="#fff8e6", fg="#2a1a36", padx=10, pady=5,
                                         font=("Segoe UI", 10, "bold"))
            self.bubble_hearts = paper.Hearts(inner, 18)
            self.bubble_below = tk.Label(inner, bg="#fff8e6", fg="#2a1a36", padx=10, font=("Segoe UI", 10, "bold"))
            self.bubble_bar, self.bubble_stamina = (tk.Canvas(inner, width=150, height=16, bg="#fff8e6", highlightthickness=0) for _ in range(2))
        self.speaker = fish or next(iter(self.fishes), None)      # none: they may all be in fish care
        for part, words in ((self.bubble_label, text), (self.bubble_below, below)):
            part.config(text=words)
        for part in (self.bubble_label, self.bubble_below, self.bubble_hearts, self.bubble_bar, self.bubble_stamina):
            part.pack_forget()
        self.bubble_label.pack()
        if hearts is not None:
            self.bubble_hearts.show(hearts)
            self.bubble_hearts.pack()
        if below:
            self.bubble_below.pack(pady=(0, 5))
        if bar is not None:
            self.meter(self.bubble_bar, bar, f"{round(bar * 100)}% full", "#5cc46a" if bar > .5 else "#e8c040" if bar > .2 else "#d8504a")
        if stamina is not None:
            self.bubble_bar.pack_configure(pady=(0, 3))
            self.meter(self.bubble_stamina, stamina, f"{int(stamina * 100)}% stamina", "#58b4e8")
        self.bubble_until = time.time() + seconds
        self.bubble.update_idletasks()
        self.place_bubble()
        if not self.hidden:
            self.bubble.deiconify()

    @staticmethod
    def meter(c, share, words, fill):
        c.pack(pady=(0, 8))
        c.delete("all")
        c.create_rectangle(1, 1, 149, 15, outline="#2a1a36", fill="#e8dcc4")
        if share > 0:
            c.create_rectangle(2, 2, 2 + 147 * share, 14, outline="", fill=fill)
        c.create_text(75, 8, text=words, font=("Segoe UI", 8, "bold"), fill="#2a1a36")

    def place_bubble(self):
        fish = self.speaker if self.speaker in self.fishes or self.speaker and self.speaker is self.invasion.fish else next(iter(self.fishes), None)
        w, h = self.bubble.winfo_reqwidth(), self.bubble.winfo_reqheight()
        if fish:
            x = min(max(fish.x - w / 2, self.left), self.right - w)
            y = fish.y - fish.half[1] - fish.sprite.head - h
            if y < self.top:
                y = max(fish.y + fish.half[1], self.top)
        else:                                         # an empty tank speaks from the middle
            x, y = (self.left + self.right - w) / 2, (self.top + self.bottom - h) / 2
        place = "+%d+%d" % (x, y)
        if place != self.bubble_place:
            self.bubble_place = place
            self.bubble.geometry(place)

    # ------------------------------------------------------------ feeder
    def hotkey_label(self, which="hotkey"):
        return "+".join(p.title() for p in getattr(self.game, which).split("+"))

    def next_food(self, by=1):
        """The shortcut, or the mouse wheel while you feed: the next food you have."""
        if self.hidden:
            return
        self.game.next_food(by)
        self.feeder_clock = time.time()
        self.persist()
        self.sfx("switch")
        self.show_food()

    def food_picture(self, food):
        stage = self.game.pellet[0]
        return self.picture(ITEMS, (food if food != g.PELLET else "pellet" if stage == g.PELLET else "pellet_" + stage) + ".png")

    def show_food(self):
        """What you feed with now, beside the cursor for a moment."""
        food, key = self.game.feed, ("food_sign", self.game.feed, self.game.pellet[0])
        if key not in self.cache:
            small = self.food_picture(food)
            self.cache[key] = small.zoom(3 if small.height() < 14 else 2)
        if not self.food_sign:
            self.food_sign = Sprite(self.root, self.cache[key])
            self.food_sign.canvas.bind("<Button-1>", lambda e: self.overlay and self.drop(e.x_root, e.y_root))
            self.food_sign.canvas.bind("<Button-3>", lambda e: self.right_click())
        self.food_sign.set_image(self.cache[key])
        self.food_sign.set_label((self.game.pellet[1] if self.game.sandbox else f"{self.game.pellet[1]}  x{self.game.pellets}") if food == g.PELLET else f"{g.TREATS[food][0]}  x{self.game.food[food]}")
        self.food_until = self.ticks + SIGN_TICKS
        self.move_food_sign()
        self.food_sign.win.lift()

    def move_food_sign(self):
        s = self.food_sign
        if s and self.ticks >= self.food_until:
            self.food_sign = None
            s.destroy()
        elif s:
            wide, high = max(s.size[0], s.text_width) / 2, s.size[1] / 2
            x, y = self.root.winfo_pointerxy()
            right = x + 34 + 2 * wide < self.right                     # on the side with room, never under the cursor
            s.move(x + (34 + wide if right else -34 - wide), min(max(y - 20, self.top + high + s.head), self.bottom - high))

    def toggle_feeder(self):
        if self.overlay:
            self.stop_feeding()
            return
        if self.hidden:
            return
        o = tk.Toplevel(self.root)
        o.overrideredirect(True)
        o.attributes("-topmost", True)
        o.attributes("-alpha", 0.01)                 # invisible, but still catches clicks
        # A window covering the whole screen counts as a fullscreen app to Windows (the tank
        # would hide and close the feeder), which happens when the taskbar auto-hides.
        o.geometry("%dx%d+%d+%d" % (self.right - self.left, self.bottom - self.top - 2,
                                    self.left, self.top))
        o.config(bg="black")
        try:
            o.config(cursor=("@" + os.path.join(ITEMS, "feeder.cur").replace("\\", "/"),))
        except tk.TclError:
            log("feeder cursor: " + traceback.format_exc())
            o.config(cursor="crosshair")
        o.bind("<Button-1>", lambda e: self.drop(e.x_root, e.y_root))
        o.bind("<Button-3>", lambda e: self.stop_feeding())
        o.bind("<MouseWheel>", lambda e: self.next_food(-1 if e.delta > 0 else 1))
        o.bind("<Escape>", lambda e: self.stop_feeding())
        self.overlay = o
        self.feeder_clock = time.time()
        o.focus_force()
        self.raise_all()
        self.show_food()
        more = f"\n{self.hotkey_label('food_key')} or the mouse wheel: other food" if len(self.game.foods) > 1 else ""
        price = "" if self.game.sandbox or self.game.feed != g.PELLET else f"\n{self.game.pellets} pellets left"
        self.say("Feeder on - click to drop food, Esc to stop" + price + more, 3)

    def stop_feeding(self):
        if self.overlay:
            self.overlay.destroy()
            self.overlay = None

    def drop(self, x, y):
        self.feeder_clock = time.time()
        if sum(not p.auto for p in self.pellets) >= max(MAX_PELLETS, len(self.fishes)):
            return
        food = self.game.take_food()
        if food == g.PELLET and not self.game.use_pellet():
            self.say("No pellets left!\nBuy a pack in the Shop, under Food.", 5)
            return
        self.spawn_pellet(x, y, food, stocked=self.stocked(food))
        if food == g.PELLET and self.food_sign:
            self.show_food()                               # one fewer
        self.sfx("plop")
        if food != g.PELLET:
            if food not in self.game.food:
                self.say(f"That was the last {g.TREATS[food][0].lower()}.\nBack to pellets.", 3)
            elif not any(f.pet.wants(food) for f in self.fishes):
                self.say("Nobody wants that right now.", 3)
        elif not self.fishes:
            self.say("Nobody is home:\nyour fish are in care.", 3)
        elif not any(f.pet.wants_food() for f in self.fishes):
            sick = any(f.pet.sick for f in self.fishes)
            self.say("I'm sick... I need medicine" if sick else "We're all full!"
                     if len(self.fishes) > 1 else "I'm full!", 3)

    def stocked(self, food):
        """How many pellets came out of your stock for one piece of this: none of a treat, or in the sandbox."""
        return int(food == g.PELLET and not self.game.sandbox)

    def spawn_pellet(self, x, y, food, auto=None, stocked=0):
        """One piece in the water.  auto: the fish the auto feeder dropped it for; stocked: see stocked()."""
        stage = self.game.pellet[0]
        image = self.food_picture(food)
        p = Sprite(self.root, image)
        p.food, p.auto, p.stocked, p.goal = food, auto, stocked, None     # goal: the fish the machine threw it to
        p.body = image.height()                       # its trail is a taller picture, but it still lies on the floor
        p.tier = stage if food == g.PELLET and stage in TREAT_BITES else None
        p.phase, p.landed = random.uniform(0, 6), 0
        p.move(x, y)
        p.canvas.bind("<Button-1>", lambda e: self.overlay and self.drop(e.x_root, e.y_root))
        self.pellets.append(p)

    def auto_drop(self, fish):
        """The auto feeder: a pellet from the top of the tank, one at a time for each fish."""
        if any(p.auto is fish.pet for p in self.pellets) or not self.game.use_pellet():
            return
        if self.machine:
            self.spawn_pellet(*self.machine.dispense(), g.PELLET, fish.pet, self.stocked(g.PELLET))
            self.pellets[-1].goal = fish
            return
        x = min(max(fish.x + random.uniform(-80, 80), self.left + 20), self.right - 20)
        self.spawn_pellet(x, self.top + 10, g.PELLET, fish.pet, self.stocked(g.PELLET))

    def take_pellet(self, pellet):
        self.pellets.remove(pellet)
        pellet.destroy()

    def savour(self, pellet, fish):
        """A fish ate this: the better the pellet, the bigger the show."""
        if pellet.food in BUFF_WORDS:
            self.power_up(fish, pellet.food, BUFF_WORDS[pellet.food])
        if not pellet.tier or self.hidden:
            return
        self.sparkle(f"bite_{pellet.tier}", TREAT_BITES[pellet.tier], pellet.x, pellet.y)
        if pellet.tier in TREAT_CLOUDS:
            for old in [s for s in self.sparkles if s.fish is fish and not self.held(s)]:      # a second helping starts it again
                self.end_sparkle(old)
            self.sparkle(f"cloud_{pellet.tier}", TREAT_CLOUDS[pellet.tier], fish.x, fish.y, fish)

    def power_up(self, fish, kind, words):
        """Buff food or stamina food goes to work: light winds up round the fish."""
        if self.hidden:
            return
        for old in [s for s in self.sparkles if s.fish is fish and not self.held(s)]:
            self.end_sparkle(old)
        self.sparkle(f"buff_{kind}", BUFF_FRAMES, fish.x, fish.y, fish)
        self.sparkles[-1].set_label(words)
        self.bubbles.puff(fish.mouth_point, 4, size=1, gap=2, limit=14)
        self.studio.hear("snd_buff")
        self.sfx("buff")

    def sparkle(self, name, frames, x, y, fish=None):
        """Play these pictures once, here or (slower) wherever this fish goes."""
        if len(self.sparkles) >= MAX_SPARKLES:
            self.end_sparkle(next((s for s in self.sparkles if not self.held(s)), self.sparkles[0]))
        s = Sprite(self.root, self.picture(ITEMS, f"{name}_0.png"))
        s.name, s.frames, s.age, s.fish = name, frames, 0, fish
        s.canvas.bind("<Button-1>", lambda e: self.overlay and self.drop(e.x_root, e.y_root))
        s.canvas.bind("<Button-3>", lambda e: self.stop_feeding() if self.overlay else self.menu(fish))
        if fish:                                      # in front of the fish, so clicks go through to it
            s.canvas.bind("<Button-1>", fish.press)
            s.canvas.bind("<B1-Motion>", fish.drag)
            s.canvas.bind("<ButtonRelease-1>", fish.release)
        s.move(x, y)
        self.sparkles.append(s)

    def moment(self, name, x, y):
        """One of the special moments, if you can see the tank."""
        if not self.hidden:
            self.sparkle(name, MOMENTS[name], x, y)

    def lights(self, behind):
        """The sparkles that go behind the coins and the fish, or those in front of everything."""
        return [s for s in self.sparkles if (s.name in BACKDROPS) == behind]

    @staticmethod
    def held(s):
        """You may be dragging the fish by this cloud: it must live to hear you let go."""
        return bool(s.fish and s.fish.dragging)

    def end_sparkle(self, s):
        self.sparkles.remove(s)
        s.destroy()

    def shine(self):
        """Now and then golden glints round an elder."""
        for fish in self.fishes:
            if (fish.pet.elder and not self.focus and not self.game.sandbox and not self.hidden and len(self.sparkles) < MAX_SPARKLES // 2
                    and random.random() < ELDER_ODDS and not any(s.fish is fish for s in self.sparkles)):
                self.sparkle("elder", ELDER_FRAMES, fish.x, fish.y, fish)

    def move_sparkles(self):
        for s in self.sparkles[:]:
            s.age += 1
            frame = s.age // 2 if s.name.startswith(("cloud", "elder")) else s.age
            if (frame >= s.frames and not self.held(s)) or (s.fish and s.fish not in self.fishes):
                self.end_sparkle(s)
                continue
            s.set_image(self.picture(ITEMS, f"{s.name}_{min(frame, s.frames - 1)}.png"))
            if s.fish:
                s.move(s.fish.x, s.fish.y)

    def clear_food(self):
        """Take uneaten food out of the water; you get it back."""
        for pellet in self.pellets[:]:
            self.game.return_food(pellet.food, pellet.stocked)
            self.take_pellet(pellet)

    # ------------------------------------------------------------ coins, helper, decorations
    def floor(self, sprite):
        return self.bottom - (getattr(sprite, "body", 0) or sprite.image.height()) / 2

    def drop_coin(self, fish, kind, text=None):
        rare = kind in ("gold", "diamond")
        if len(self.coins) >= max(MAX_COINS, 4 * len(self.fishes)) and not rare:  # never lose a rare one to the limit
            return
        c = Sprite(self.root, self.picture(ITEMS, f"coin_{kind}_0.png"))
        c.kind, c.value, c.rare = kind, g.COIN_VALUE[kind], rare
        if rare:
            self.bubbles.puff(lambda: (c.x, c.y), 3, size=1, gap=3)
            self.say(text or ("A DIAMOND!" if kind == "diamond" else "Ooh, a gold coin!"), 4, fish)
        elif text:
            self.say(text, 4, fish)
        c.move(fish.x, fish.y + 10)
        c.canvas.bind("<Button-1>", lambda e, c=c: self.pick_up(c))
        self.coins.append(c)

    def pick_up(self, coin):
        """You clicked a coin."""
        if coin in self.coins:
            self.game.progress_quest("coins")
            self.collect(coin)

    def collect(self, coin, show=True, ring=True):
        """Bank a coin, with a burst and a chime.  One a collector picked up (`ring` False) sounds softer."""
        if coin not in self.coins:
            return
        self.coins.remove(coin)
        value = coin.value if ring else self.game.collector_takes(coin.value)
        self.game.coins += value
        x, y = coin.x, coin.y
        coin.destroy()
        if show and not self.hidden:
            self.burst(coin.kind, value, x, y)
            if value > coin.value:
                self.moment("glimmer", x, y)
            if ring:
                self.chime(coin.kind)
            else:
                self.helper_sound("snd_coin_helper")

    def burst(self, kind, value, x, y):
        if len(self.effects) >= MAX_EFFECTS:
            self.effects.pop(0).destroy()
        e = Sprite(self.root, self.picture(ITEMS, f"pop_{kind}_0.png"))
        e.set_label(f"+{value}")
        e.kind, e.age = kind, 0
        e.move(x, min(y, self.bottom - e.image.height() / 4))
        self.effects.append(e)

    def move_effects(self):
        """Each burst opens out and floats upward, then goes away."""
        for e in self.effects[:]:
            e.age += 1
            if e.age >= (20 if e.kind in ("gold", "diamond") else 14):
                self.effects.remove(e)
                e.destroy()
                continue
            e.set_image(self.picture(ITEMS, f"pop_{e.kind}_{min(e.age, 9)}.png"))
            e.move(e.x, e.y - max(1.0, 7 - e.age / 2))

    polite = False             # while true, a sound does not cut off the one playing

    def chime(self, kind):
        now = time.time()
        self.combo = min(self.combo + 1, 5) if now - self.picked_at < 1.5 else 0
        self.picked_at = now
        name = f"snd_{kind}" if kind in CHIMES else f"snd_coin_{self.combo}"
        self.studio.hear(name)                    # it is in the film even when you play without sounds
        self.play(ITEMS, name)

    def sfx(self, name):
        """A sound of the menu or the feeder."""
        self.play(ITEMS, "snd_" + name)

    def play_item(self, name):
        """Something you did in the water: it is in the film too."""
        self.studio.hear(name)
        self.play(ITEMS, name)

    def helper_sound(self, name):
        """A sound of the collector at work.  It never cuts off another one."""
        self.studio.hear(name)
        self.polite = True
        try:
            self.play(ITEMS, name)
        finally:
            self.polite = False

    def play(self, folder, name):
        if self.focus and self.unasked:
            return
        coin = name.startswith("snd_coin") or name in ("snd_gold", "snd_diamond")
        if not (self.game.sound if coin else self.game.sfx):
            return
        try:
            winsound.PlaySound(os.path.join(folder, name + ".wav"),
                               winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                               | (winsound.SND_NOSTOP if self.polite else 0))
        except RuntimeError:                      # no sound device
            pass

    def show_decor(self, kind, on):
        if not self.game.show_decor(kind, on):
            self.say(f"The tank holds {g.MAX_DECOR} decorations.\nPut another one away first.", 5)
            return
        self.sync_shop()
        self.persist()
        self.refresh_my_fish()

    def set_decor_effect(self, kind, on):
        self.game.set_decor_effect(kind, on)
        self.sfx("switch")
        self.persist()
        self.refresh_my_fish()

    def played(self, fish, kind, now):
        """A fish is done playing on a decoration."""
        stat = self.game.works_out(fish.pet, kind, now)
        if stat:
            self.moment("glimmer", fish.x, fish.y - fish.half[1])
            self.say(f"+1 {stat}!", 3, fish)
            self.persist()

    def show_feeder(self, on):
        self.game.feeder_shown = on
        self.sync_shop()
        self.persist()
        self.refresh_my_fish()

    def standing(self):
        """Everything that belongs to the desktop, behind the windows you use."""
        return [*self.decor.values(), *([self.machine] if self.machine else [])]

    def show_helper(self, kind, on):
        self.game.show_helper(kind, on)
        self.sync_helpers()
        self.persist()

    def set_sound(self):
        self.game.sound = self.sound_choice.get()
        if self.game.sound:
            self.chime("bronze")                  # so you hear what you switched on
        self.persist()

    def set_sfx(self):
        self.game.sfx = self.sfx_choice.get()
        self.sfx("switch")
        self.persist()

    def sync_shop(self):
        """Create the windows for whatever has been bought, unless you put it away."""
        for kind in [k for k in self.decor if k not in self.game.decor_out]:
            self.decor.pop(kind).destroy()
        for kind in self.game.decor_out:
            if kind not in self.decor:
                s = Sprite(self.root, self.picture(ITEMS, kind + ".png"), topmost=False)
                x = self.game.decor.get(kind) or self.free_spot(kind in g.FLOATING)
                self.game.decor[kind] = x = self.on_screen(s, x)
                s.sway, s.stirred, s.grip, s.way = random.randrange(SWAY_FRAMES), 0, None, 1       # not all in step
                s.base = self.stand(kind, s)
                s.move(x, s.base)
                s.canvas.bind("<ButtonPress-1>", lambda e, s=s: setattr(s, "grip", (e.x_root - s.x, e.y_root - s.base)))
                s.canvas.config(cursor="sb_h_double_arrow")
                s.canvas.bind("<B1-Motion>", lambda e, s=s, k=kind: self.drag_decor(e, s, k))
                s.canvas.bind("<ButtonRelease-1>", lambda e, s=s: (setattr(s, "grip", None), self.settle_decor()))       # a click lifts a window
                s.canvas.bind("<Button-3>", lambda e, k=kind:
                              self.stop_feeding() if self.overlay else self.menu(decor=k))
                self.decor[kind] = s
        if self.machine and not self.game.feeder_out:
            self.machine.destroy()
            self.machine = None
        elif self.game.feeder_out and not self.machine:
            self.machine = autofeeder.Machine(self)
        self.settle_decor()
        self.sync_helpers()

    def stand(self, kind, sprite, y=None):
        """How high its middle belongs: on the ground, or where you hung it (y, or else the saved place)."""
        if kind not in g.FLOATING:
            return self.floor(sprite)
        half = sprite.size[1] / 2 + BOB
        high, low = self.top + half, max(self.top + half, self.bottom - half - 30)
        if y is None:
            y = self.game.decor_y.setdefault(kind, high + (low - high) * decor.HANG[kind])
        return min(max(y, high), low)

    @staticmethod
    def helper_folder(look):
        return os.path.join(SPRITES, "helpers", look)

    def helper_shell(self, h):
        """It pulled into its shell, facing the way it was, or None if it has none."""
        path = os.path.join(self.helper_folder(h.look), "shell.png")
        if h.look not in SHELLED or not os.path.exists(path):
            return None
        image = self.picture(self.helper_folder(h.look), "shell.png")
        return image if h.facing > 0 else self.picture_facing(-1, self.helper_folder(h.look), "shell.png")

    def helper_floor(self, h):
        """How high it goes about: on the ground, but the prawn swims a little above it."""
        return self.floor(h) - (SWIM_HIGH if h.look == "prawn" else 0)

    def helper_frames(self, look):
        """The collector's 16 crawling pictures, facing right (1) and left (-1)."""
        if look not in self.helper_cache:
            folder = self.helper_folder(look)
            right = [tk.PhotoImage(file=os.path.join(folder, f"swim_{i}.png")) for i in range(16)]
            self.helper_cache[look] = {1: right, -1: [self.mirrored(f) for f in right]}
        return self.helper_cache[look][1], self.helper_cache[look][-1]

    def sync_helpers(self):
        """Put out every coin collector you own, unless you hid it."""
        want = self.game.helpers
        for kind in [k for k in self.helpers if k not in want]:
            self.helpers.pop(kind).destroy()
            self.helper_cache.pop(kind, None)
        for kind in want:
            if kind not in self.helpers:
                right, _ = self.helper_frames(kind)
                h = self.helpers[kind] = Sprite(self.root, right[0])
                h.look, h.facing, h.stride = kind, 1, 0
                h.goal = random.randint(self.left, self.right)
                h.canvas.bind("<Button-3>", lambda e, k=kind:
                              self.stop_feeding() if self.overlay else self.menu(helper=k))
                h.held, h.sinking, h.fall, h.trail = None, False, 0.0, 0
                h.shell_until = 0                  # in its shell until this tick
                h.jump = None                      # a leap going on (see prawn.py)
                h.climb = None                     # what it is up on: (kind, its sprite, where that stood)
                h.canvas.bind("<ButtonPress-1>", lambda e, h=h: self.grab_helper(e, h))
                h.canvas.bind("<B1-Motion>", lambda e, h=h: self.drag_helper(e, h))
                h.canvas.bind("<ButtonRelease-1>", lambda e, h=h: self.drop_helper(h))
                h.move(random.randint(self.left + 60, self.right - 60), self.helper_floor(h))

    def dig(self):
        """Once a tick while the tank is on show: a collector that has the knack turns something up now and then."""
        game = self.game
        h = next(iter(self.helpers.values()), None)
        if self.focus or game.sandbox or "treasure" not in game.owned or not h or self.overlay or h.held or h.sinking:
            return
        self.dig_in -= TICK_MS / 1000
        if self.dig_in > 0:
            return
        self.dig_in = random.uniform(*DIG_GAP)
        coins, treat = game.dig_treasure()
        who = f"Your {g.HELPERS[h.look].lower()} dug up"
        self.moment("glimmer", h.x, h.y - 10)
        self.bubbles.puff(lambda: (h.x, h.y - 10), 4, gap=2, limit=14)
        if treat:
            self.say(f"{who} {g.CHEST_PIECES} x {g.TREATS[treat][0].lower()}!\nPick it under Food.", 5)
        else:
            self.burst("gold", coins, h.x, h.y - 20)
            self.say(f"{who} {coins} coins!", 5)
        self.chime("treasure")
        self.persist()

    def grab_helper(self, event, h):
        if self.overlay:
            self.drop(event.x_root, event.y_root)
        else:
            h.held, h.sinking, h.fall = (event.x_root - h.x, event.y_root - h.y), False, 0.0
            h.climb = None
            h.jump = None
            shell = self.helper_shell(h)
            h.shell_until = self.ticks + SHELL_TICKS if shell else 0
            tall = h.size[1]
            h.set_image(shell or self.helper_frames(h.look)[h.facing < 0][0])
            h.move(h.x, h.y + (tall - h.size[1]) / 2)      # the bottom stays where it was

    def drag_helper(self, event, h):
        if h.held:
            x = min(max(event.x_root - h.held[0], self.left + 20), self.right - 20)
            y = min(max(event.y_root - h.held[1], self.top + 20), self.helper_floor(h))
            h.move(x, y)

    def drop_helper(self, h):
        h.held = None
        h.sinking = h.y < self.helper_floor(h) - 1
        h.goal = h.x
        if h.shell_until:
            h.shell_until = self.ticks + SHELL_TICKS       # it waits a while before it dares come out

    def sink_helper(self, s):
        """Let go up high: it drifts down slowly, trailing bubbles."""
        floor = self.helper_floor(s)
        s.fall = min(s.fall + 0.08, 3.0)
        y = min(s.y + s.fall, floor)
        s.move(s.x + math.sin(self.ticks / 9) * 0.5, y)
        s.goal = s.x
        s.trail += 1
        if y >= floor:
            s.fall, s.sinking = 0.0, False
            self.bubbles.puff(lambda: (s.x, floor - 10), 3, gap=2, limit=14)
        elif s.trail % 8 == 0:
            self.bubbles.puff(lambda: (s.x + random.uniform(-12, 12), s.y - s.size[1] / 2), limit=14)

    def settle_decor(self):
        """Decorations stand on the desktop: they never cover a window you're using.  Fish behind them
        go along, but come out when the decoration is covered: you should not lose them."""
        self.root.update_idletasks()                 # a new window only gets its place in the pile now
        front, (desk, _) = win.in_front(), win.desktop()
        if not self.hidden:
            for s in self.standing():
                win.put_on_desktop(s.handle, desk)
            seen = self.decor_seen().values() if any(f.cover for f in self.fishes) else ()
            for fish in self.fishes:
                if fish.cover in seen:
                    win.put_behind(fish.sprite.handle, fish.cover.handle)
                else:
                    fish.come_out()
        self.pile = front, *win.desktop()

    def decor_seen(self):
        """The decorations no other window covers: {kind: its sprite}."""
        return {} if self.hidden else {
            k: s for k, s in self.decor.items()
            if win.ours_at(s.x + (decor.SOLID[k][0] - .5) * s.size[0], decor.base(s) - decor.SOLID[k][1] * s.size[1])}

    def stir(self, kind, seconds):
        """Something moved in it: the leaves wave faster for a while, and bubbles come up."""
        s = self.decor.get(kind)
        if s:
            s.stirred = self.ticks + round(seconds * 1000 / TICK_MS)
            self.bubbles.puff(lambda: (s.x + random.uniform(-.2, .2) * s.size[0], s.y), 2, gap=6, limit=14)

    def on_screen(self, sprite, x):
        """x, or as near to it as leaves the whole picture on the screen."""
        half = sprite.image.width() / 2
        return min(max(x, self.left + half), self.right - half)

    def free_spot(self, floating=False):
        """Somewhere along the floor, or in the water, away from the decorations already there."""
        others = [s.x for k, s in self.decor.items() if (k in g.FLOATING) == floating]
        spots = [random.randint(self.left + 80, self.right - 80) for _ in range(12)]
        return max(spots, key=lambda x: min((abs(x - o) for o in others), default=0))

    def drag_decor(self, event, sprite, kind):
        if not self.overlay:
            grip = sprite.grip or (0, 0)
            x = self.on_screen(sprite, event.x_root - grip[0])
            self.game.decor[kind] = x
            if kind in g.FLOATING:
                self.game.decor_y[kind] = sprite.base = self.stand(kind, sprite, event.y_root - grip[1])
            sprite.move(x, sprite.base)

    def move_helper(self, s):
        if s.held:
            return
        if s.sinking:
            self.sink_helper(s)
            return
        if s.shell_until:
            if self.ticks < s.shell_until:
                return
            s.shell_until = 0
            s.set_image(self.helper_frames(s.look)[s.facing < 0][s.stride % 16])
            s.move(s.x, self.helper_floor(s))              # taller again: back up onto its feet
        leaper = s.look == "prawn"
        if leaper and prawn.leaps(self, s):
            return
        if leaper:                                      # it paddles even when it goes nowhere
            s.set_image(self.helper_frames(s.look)[s.facing < 0][self.ticks // 3 % 16])
            s.move(s.x, self.helper_floor(s) + math.sin(self.ticks / 11) * SWIM_BOB)
        chasing = self.hostile.chaser() is s                             # off to the wild crab, at a run
        landed = [c for c in self.coins if c.y >= self.floor(c) - 1]
        weeds = self.hostile.algae if "harvest" in self.game.owned else []
        jobs = [self.hostile.crab.x] if chasing else [thing.x for thing in (*landed, *weeds)]     # coins to pick up, algae to harvest
        if leaper and not landed:
            jobs = prawn.jobs(self, s) or jobs
        if s.climb and (jobs or not decor.holds(self, s)):
            s.climb = None
            if s.y < self.floor(s) - 4:                 # it lets go and drifts down
                s.sinking = True
                return
        chest = None if chasing else self.surprises.job()                # one you are about to miss comes first
        if chest is not None:
            jobs = [chest]
        if jobs:                                        # the nearest, leaving the other one its own
            taken = [o.goal for o in self.helpers.values() if o is not s]
            s.goal = min([x for x in jobs if x not in taken] or jobs, key=lambda x: abs(x - s.x))
        elif abs(s.goal - s.x) < 2:
            if random.random() > 0.003:               # mostly rests, sometimes wanders
                return
            if self.focus:                              # and stays out of your way
                low, _, high, _ = self.corner()
                s.goal = random.randint(round(low) + 20, round(high) - 20)
                return
            if s.climb:                                 # enough of the view: down again, on either side
                s.goal = s.climb[2] + random.choice((-1, 1)) * (s.climb[1].size[0] / 2 + 30)
                s.goal = min(max(s.goal, self.left + 20), self.right - 20)
            elif leaper or not decor.climb(self, s):          # a swimmer has no use for climbing
                s.goal = random.randint(self.left + 40, self.right - 40)
        if self.ticks % 3 and not chasing:
            return
        pace = GUARD_PACE if chasing else HELPER_PACE[s.look]
        step = max(-pace, min(pace, s.goal - s.x))
        if abs(step) > 0.5:
            s.facing = 1 if step > 0 else -1
            s.stride += 1                          # one picture for each step it takes
            for kind in ("grass", "redplant"):     # it rummages through the plants
                if kind in self.decor and abs(self.decor[kind].x - s.x) < self.decor[kind].size[0] / 3:
                    self.decor[kind].stirred = self.ticks + 10
        if not leaper:
            s.set_image(self.helper_frames(s.look)[s.facing < 0][s.stride % 16])
        step, up = decor.crawl(s, step)
        s.move(s.x + step, self.helper_floor(s) - up + (math.sin(self.ticks / 11) * SWIM_BOB if leaper else 0))
        if s.climb and abs(s.goal - s.x) < 2 and not up:                 # down on the ground again
            s.climb = None
        for c in landed:
            if abs(c.x - s.x) < max(20, s.size[0] / 3):
                self.collect(c, ring=False)
        self.hostile.graze(s)
        if chasing:
            self.hostile.chase(s)

    def move_items(self):
        for p in self.pellets[:]:
            if p.tier:
                p.set_image(self.picture(ITEMS, f"trail_{p.tier}_{self.ticks // 2 % TRAIL_FRAMES}.png"))
            floor = self.floor(p)
            if p.y < floor:
                p.move(p.x + math.sin(self.ticks / 7 + p.phase) * 0.6 + autofeeder.thrown(p), min(p.y + 1.6, floor))
            else:
                p.landed += 1
                if p.landed > 8000 / TICK_MS:          # uneaten food dissolves
                    self.game.return_food(p.food, p.stocked)
                    self.take_pellet(p)
        if self.machine:
            self.machine.tick()
        for kind, s in self.decor.items():
            if kind in SWAYING and self.ticks % 2 == 0:
                s.sway += 1 if self.ticks < s.stirred else 1 / 3
                s.set_image(self.picture(ITEMS, f"{kind}_{int(s.sway) % SWAY_FRAMES}.png"))
            elif kind == "wheel" and self.ticks % 2 == 0:                # the water turns it slowly, a fish faster
                s.sway += s.way * (1 if self.ticks < s.stirred else .12)
                s.set_image(self.picture(ITEMS, f"wheel_{int(s.sway) % SWAY_FRAMES}.png"))
            elif kind in GATES and self.ticks % 25 == 0 and random.random() < (.5 if kind == "vent" else .12):       # every 8 seconds or so
                self.bubbles.puff(lambda s=s, at=GATES[kind]: (s.x + at[0] * s.size[0], s.y + at[1] * s.size[1]), 3, gap=9)
            if kind in g.FLOATING and not s.grip:                    # up and down with the water
                s.move(s.x, s.base + BOB * math.sin(self.ticks / 40 + s.x))
        for c in self.coins:
            falling = c.y < self.floor(c)
            frame = self.ticks // 4 % 4 if falling else 0
            if c.rare and not falling:                      # treasure keeps sparkling
                frame = 4 + self.ticks // 6 % 4
            c.set_image(self.picture(ITEMS, f"coin_{c.kind}_{frame}.png"))
            c.move(c.x, min(c.y + 2.0, self.floor(c)))
        for helper in self.helpers.values():
            self.move_helper(helper)

    # ------------------------------------------------------------ menu and shop
    def right_click(self):
        """On something in the water: with the feeder on it stops that, like anywhere else."""
        self.stop_feeding() if self.overlay else self.menu()

    def menu(self, fish=None, helper=None, decor=None, feeder=False):
        """The right-click menu: short.  Everything else is in the main window ("Open menu...")."""
        m = tk.Menu(self.root, tearoff=0)
        game = self.game

        def note(text):
            m.add_command(label=text, state="disabled")

        if fish:
            pet = fish.pet
            note(f"{pet.name} {pet.sign}  -  {pet.sex.title()}, {pet.mood.lower()}")
            full = 100 if game.sandbox else 0 if pet.sick else max(0, round(100 * (1 - pet.hunger / g.HUNGRY)))
            note(f"{pet.type_name}  -  {pet.progress()}  -  {full}% full")
            if pet.boosts():
                note(f"Boosted: {pet.boosts()}")
        note("SANDBOX - free fish, no coins" if game.sandbox else f"{game.coins} coins")
        m.add_separator()
        if helper:
            m.add_command(label=f"Put {g.HELPERS[helper].lower()} away",
                          command=lambda: self.show_helper(helper, False))
            m.add_separator()
        if decor:
            m.add_command(label=f"Put {g.DECOR[decor][0].lower()} away", command=lambda: self.show_decor(decor, False))
            if decor in g.DECOR_EFFECTS:
                on = game.decor_works(decor)
                m.add_command(label=f"{g.DECOR_EFFECTS[decor][2]}: {'switch off' if on else 'switch on'}", command=lambda: self.set_decor_effect(decor, not on))
            m.add_separator()
        corners = tk.Menu(m, tearoff=0)
        self.focus_choice = tk.StringVar(value=self.focus)
        for key, called in {"": "Off", **CORNERS}.items():
            corners.add_radiobutton(label=called, value=key, variable=self.focus_choice, command=lambda k=key: self.set_focus(k))
        if fish and self.invasion.open():
            row = next((r for r in self.invasion.choices(time.time()) if r[0] is fish.pet), None)
            if row:
                m.add_command(label=f"Send against {self.invasion.foe['name']}  ({row[1]})", state="normal" if row[2] else "disabled",
                              command=lambda: self.invasion.send(fish.pet, time.time()))
                m.add_separator()
        if feeder:
            m.add_command(label="Put auto feeder away  (it keeps feeding)", command=lambda: self.show_feeder(False))
            m.add_separator()
        m.add_command(label=f"Feeder  ({self.hotkey_label()})", command=self.toggle_feeder)
        if game.food and not game.sandbox:
            foods = tk.Menu(m, tearoff=0)
            self.feed_choice = tk.StringVar(value=game.feed)
            for kind in [g.PELLET, *game.food]:
                label = f"{game.pellet[1]}  ({game.pellets} left)" if kind == g.PELLET else f"{g.TREATS[kind][0]}  ({game.food[kind]} left)" + (f":  {g.TREATS[kind][3]}" if kind in g.FOUND else "")      # no shop to read it in
                foods.add_radiobutton(label=label, value=kind, variable=self.feed_choice,
                                      command=lambda k=kind: self.set_feed(k))
            now = game.pellet[1] if game.feed == g.PELLET else g.TREATS[game.feed][0]
            m.add_cascade(label=f"Food: {now}", menu=foods)
        sick = [f for f in self.fishes if f.pet.sick]
        if fish and fish.pet.sick:
            m.add_command(label=f"Give medicine  ({min(g.MEDICINE, game.coins)} coins)",
                          command=lambda: self.cure([fish]))
        elif sick:
            m.add_command(label=f"Give medicine to all sick fish ({len(sick)})",
                          command=lambda: self.cure(sick))
        if fish and fish.pet.ill and not game.sandbox:
            m.add_command(label=f"Put in fish care  ({game.care_price()} coins, {contest.clock(g.CARE_TIME)})",
                          command=lambda: self.put_in_care(fish.pet))
        if fish and game.snacks and game.can_snack(fish.pet, time.time()):
            snacks = tk.Menu(m, tearoff=0)
            for kind in [k for k in g.SNACKS if k in game.snacks]:
                snacks.add_command(label=f"{g.SNACKS[kind][0]}  (+{g.SNACKS[kind][2]}, {game.snacks[kind]} left)",
                                   command=lambda k=kind: self.give_snack(fish.pet, k))
            m.add_cascade(label=f"Restore stamina  ({int(contest.stamina(fish.pet, time.time()))}/{contest.max_stamina(fish.pet)})",
                          menu=snacks)
        if fish and fish.pet.leaving and not game.sandbox:
            why, mate = legacy.why_not_leave(game, fish.pet), pairs.mate(game, fish.pet)
            m.add_command(label="Say goodbye..." + (f"  ({why})" if why else ""), state="disabled" if why else "normal",
                          command=lambda: self.say_goodbye(fish.pet))
            if mate and not why and not legacy.why_not_leave(game, mate):
                m.add_command(label=f"Say goodbye to {fish.pet.name} and {mate.name} together...", command=lambda: self.say_goodbye(fish.pet, True))
        if fish:
            if fish.pet.stage == "adult":
                self.breed_menu(m, fish.pet)
                if not game.sandbox:
                    self.pair_menu(m, fish.pet)
            m.add_command(label="Fish details...", command=lambda: self.show_fish(fish.pet))
            if self.studio.state != "recording":
                m.add_command(label="Film this fish", command=lambda: self.studio.film_fish(fish.pet), state="disabled" if self.studio.why_not() else "normal")
            m.add_command(label="Rename...", command=lambda: mytank.ask_name(self, fish.pet))
            more = tk.Menu(m, tearoff=0)
            more.add_command(label="Share fish (card and code)...", state="disabled" if fish.pet.hidden or game.sandbox else "normal",
                             command=lambda: self.share_fish(fish.pet))
            alone = "normal" if len(self.fishes) > 1 and not (fish.pet.leaving and not game.sandbox) else "disabled"
            more.add_command(label="Put this fish away", state=alone,
                             command=lambda: self.set_shown(fish.pet, False))
            if game.sandbox:
                more.add_command(label="Remove this fish", state=alone, command=lambda: self.release(fish.pet))
            else:
                more.add_command(label=f"Sell this fish...  ({game.sell_value(fish.pet)} coins)", state=alone,
                                 command=lambda: mytank.confirm_sell(self, fish.pet))
                more.add_command(label="Release this fish...", state=alone,
                                 command=lambda: mytank.confirm_release(self, fish.pet))
            m.add_cascade(label="More", menu=more)
            if game.sandbox:
                box = tk.Menu(m, tearoff=0)
                self.sandbox_menu(box, fish.pet)
                m.add_cascade(label="Sandbox: this fish", menu=box)
        if game.sandbox:
            add = tk.Menu(m, tearoff=0)
            for key, (label, _) in g.FISH.items():
                add.add_command(label=label, command=lambda k=key: self.add_free(k))
            m.add_cascade(label=f"Add a fish  ({len(self.fishes)}/{game.capacity})", menu=add,
                          state="normal" if len(self.fishes) < game.capacity else "disabled")
        m.add_command(label="Add a fish from a code...", command=self.ask_code)
        m.add_separator()
        if self.studio.state == "recording":
            m.add_command(label="Stop filming", command=self.studio.stop)
        m.add_command(label="Take a photo", command=self.take_photo,
                      state="disabled" if self.user_hidden else "normal")     # a hidden tank would come out empty
        m.add_command(label="Open menu...", command=self.show_game_menu)
        m.add_command(label="Back to my tank" if game.sandbox else "Try the sandbox  (free fish, no coins)",
                      command=lambda: self.set_sandbox(not game.sandbox))
        m.add_cascade(label="Focus mode" + (": on" if self.focus else "  (fish keep to a corner)"), menu=corners)
        m.add_command(label="Show tank" if self.user_hidden else "Hide tank", command=self.toggle_hidden)
        m.add_command(label="Quit", command=self.quit)
        self.pop(m)

    def pop(self, m):
        """Open a right-click menu where the pointer is."""
        self.open_menu = m
        self.root.focus_force()                       # so clicking elsewhere closes the menu
        self.menu_open = True                         # see raise_all
        try:
            m.tk_popup(*self.root.winfo_pointerxy())
        finally:
            self.menu_open = False

    def show_fish(self, pet):
        """The small window with everything about one fish."""
        self.stop_feeding()
        if self.fish_window and self.fish_window.alive():
            self.fish_window.close()
        self.fish_window = pages.FishWindow(self, pet)

    def show_letter(self, key, gift=None):
        """A letter out of a bottle.  gift: what was attached; None when you read it again."""
        if self.letter and self.letter.alive():
            self.letter.win.destroy()
        self.letter = parchment.Letter(self, key, gift)

    def show_game_menu(self, page="shop", pet=None):
        """The main window, on this page.  With a fish: on My fish, showing its details."""
        self.stop_feeding()
        if self.game_menu and self.game_menu.alive():
            if self.game_menu.win.state() != "normal":    # minimised, or put away with the tank
                self.game_menu.win.deiconify()
                self.game_menu.refresh()
            self.game_menu.show(page, pet)
            self.game_menu.win.lift()
            self.game_menu.win.focus_force()
        else:
            self.game_menu = gamemenu.GameMenu(self, page, pet)

    def sandbox_menu(self, menu, pet):
        stages = tk.Menu(menu, tearoff=0)
        self.stage_choice = tk.StringVar(value=pet.stage)
        for stage, _ in g.STAGES:
            stages.add_radiobutton(label=stage.title(), value=stage, variable=self.stage_choice,
                                   command=lambda s=stage: self.set_stage(pet, s))
        menu.add_cascade(label="Stage", menu=stages)
        self.giant_choice = tk.BooleanVar(value=genes.phenotype(pet.genome)["giant"])
        menu.add_checkbutton(label="Giant (adults)", variable=self.giant_choice,
                             command=lambda: self.set_giant(pet, self.giant_choice.get()),
                             state="disabled" if pet.hidden else "normal")
        menu.add_command(label="Colours...", command=lambda: self.ask_look(pet),
                         state="disabled" if pet.hidden else "normal")
        menu.add_command(label="Random colours and pattern", command=lambda: self.randomize_look(pet),
                         state="disabled" if pet.hidden else "normal")

    def set_stage(self, pet, stage):
        if self.game.set_stage(pet, stage):
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()

    def set_giant(self, pet, on):
        if self.game.set_giant(pet, on):
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()

    def set_look(self, pet, body, fin, accent, pattern):
        if self.game.set_look(pet, body, fin, accent, pattern):
            self.art_for(pet)
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()
            self.say("Painting my new colours...", 4)

    def randomize_look(self, pet):
        if self.game.randomize_look(pet):
            self.art_for(pet)
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()
            self.say("Painting my new colours...", 4)

    def ask_look(self, pet):
        self.stop_feeding()
        mytank.ask_look(self, pet)

    def pick_colour(self, parent, start):
        """The Windows colour chooser; returns (r, g, b) or None if cancelled."""
        self.picking = True
        try:
            chosen, _ = colorchooser.askcolor("#%02x%02x%02x" % tuple(start), parent=parent)
        finally:
            self.picking = False
        return tuple(int(c) for c in chosen) if chosen else None

    # ------------------------------------------------------------ pairs
    def pair_menu(self, menu, pet):
        """Matching a single with another, or separating a pair."""
        game, now = self.game, time.time()
        mate = pairs.mate(game, pet)
        if mate:
            menu.add_command(label=f"Separate from {mate.name}...", command=lambda: mytank.confirm_separate(self, pet, mate))
            return
        others = pairs.suitors(game, pet)
        if not others:
            menu.add_command(label=f"Pair with...  (needs a single adult {'female' if pet.sex == 'male' else 'male'} in the tank)", state="disabled")
            return
        sub = tk.Menu(menu, tearoff=0)
        for other in others:
            why = pairs.why_not_match(game, pet, other, now)
            sub.add_command(label=f"{other.name} {other.sign}  -  " + (why or f"{pairs.chance(game, pet, other):.0%} chance"),
                            command=lambda o=other: self.matchmake(pet, o),
                            state="disabled" if why or game.coins < pairs.MATCH_COST else "normal")
        menu.add_cascade(label=f"Pair with...  ({pairs.MATCH_COST} coins)", menu=sub)

    def matchmake(self, a, b):
        won = pairs.match(self.game, a, b, time.time())
        if won is None:
            return
        self.persist()
        if won:
            self.now_a_pair(a)
        else:
            self.woo(a, b, False, lambda: self.squabbled(a, b))
        self.refresh_my_fish()

    def swimming(self, *pets):
        """The fish in the water for these pets, or None for one that is not there."""
        return [next((f for f in self.fishes if f.pet is p), None) for p in pets]

    def woo(self, a, b, won, then):
        """Let them dance for it, if you can see them and they have time; and then tell how it went."""
        fish = self.swimming(a, b)
        busy = self.hidden or self.overlay or self.wooing or (self.court and {a, b} & set(self.court.parents))
        if busy or not all(fish) or any(f.dragging or f.mode == "enter" for f in fish):
            then()
        else:
            self.wooing = social.Wooing(self, fish, won, time.time(), then)

    def squabbled(self, a, b):
        fish, now = self.swimming(a, b), time.time()
        if all(fish):
            for one, other in (fish, fish[::-1]):
                one.calm(now)
                social.flee(one, other, now)
            self.say(f"{a.name} and {b.name} squabbled!\nGive them {pairs.MATCH_REST // 60} minutes.", 5, fish[0])

    def now_a_pair(self, pet):
        """They are one already; now show it."""
        mate = pairs.mate(self.game, pet)
        if mate:
            self.persist()
            self.woo(pet, mate, True, lambda: self.tell_pair(pet))

    def tell_pair(self, pet):
        """A heart by their names, and a swim together."""
        mate, now = pairs.mate(self.game, pet), time.time()
        if not mate:
            return
        fish = self.swimming(pet, mate)
        for one in filter(None, fish):
            one.label()
            self.bubbles.puff(one.mouth_point, 4, gap=2, limit=14)
        if all(fish) and social.free(fish[1], now):
            social.swim_along(fish[1], fish[0], now)
        self.chime("love")
        self.say(f"{pet.name} and {mate.name} are a pair now!", 5, fish[0], hearts=None)
        self.persist()
        self.refresh_my_fish()

    def separate(self, a, b):
        if self.court and self.court.then and {a, b} == set(self.court.parents):
            self.stop_courting()
        if pairs.separate(self.game, a, b):
            for fish in self.fishes:
                if fish.pet in (a, b):
                    fish.label()
            self.persist()
            self.refresh_my_fish()

    def why_not_breed(self, a, b):
        """What keeps you from breeding this pair now, or ""."""
        game, male = self.game, a if a.sex == "male" else b
        if self.court:
            return "a pair is courting"
        if game.clutch:
            return "there are eggs already"
        for pet in (a, b):
            if pet.unfit:
                return f"{pet.name} is {contest.unfit(pet)}"
            if not pet.shown:
                return f"{pet.name} is put away"
        return f"{male.name} needs to eat first: he keeps the eggs" if male.hunger >= g.PECKISH else ""

    def breed_alone(self, now):
        """Automatic breeding: now and then a pair that is ready starts by itself."""
        if (now < self.auto_at or not self.game.auto_breed or self.hidden or self.court or self.overlay):
            return
        self.auto_at = now + 60
        two = pairs.ready(self.game, now)
        if two:
            self.breed(*two, free=True)

    def breed_menu(self, menu, pet):
        game = self.game
        partners = game.partners(pet)
        price = f"{game.breed_cost} coins" if game.breed_cost else "free"
        if not partners and not game.sandbox and not contest.unfit(pet):
            mate = pairs.mate(game, pet)
            why = f"{mate.name} is {contest.unfit(mate)}" if mate else "needs a partner: pair it first"
            menu.add_command(label=f"Breed  ({why})", state="disabled")
            return
        if not partners:
            mate = "female" if pet.sex == "male" else "male"
            why = contest.unfit(pet) or f"needs a healthy adult {mate}"
            menu.add_command(label=f"Breed  ({why})", state="disabled")
            return
        if not game.sandbox:
            partners = [p for p in partners if p.shown]
            if game.clutch or not partners:
                why = "there are eggs already" if game.clutch else "its partner is put away"
                menu.add_command(label=f"Breed  ({why})", state="disabled")
                self.nest_menu(menu, pet)
                return
        sub = tk.Menu(menu, tearoff=0)
        for other in partners:
            sub.add_command(label=f"{other.name} {other.sign}  -  {other.type_name}",
                            command=lambda o=other: self.breed(pet, o),
                            state="normal" if game.coins >= game.breed_cost else "disabled")
        menu.add_cascade(label=f"Breed with...  ({price}{'' if game.sandbox else ', eggs hatch later'})", menu=sub)
        self.nest_menu(menu, pet)

    def nest_menu(self, menu, pet):
        """Free breeding in a full nest, for the builder and a partner."""
        game, nest = self.game, self.nest
        if not nest or game.sandbox:
            return
        if game.clutch:
            menu.add_command(label="Spawn in the nest  (there are eggs already)", state="disabled")
        elif not nest.full:
            menu.add_command(label="Spawn in the nest  (the nest is not full yet)", state="disabled")
        else:
            owner = nest.owner
            mates = ([p for p in game.partners(pet) if p.shown] if pet is owner
                     else [owner] if owner in game.partners(pet) and owner.shown else [])
            if not mates:
                menu.add_command(label="Spawn in the nest  (needs the builder and a partner)", state="disabled")
                return
            sub = tk.Menu(menu, tearoff=0)
            for other in mates:
                sub.add_command(label=f"{other.name} {other.sign}  -  {other.type_name}",
                                command=lambda o=other: self.spawn(owner, pet if pet is not owner else o))
            menu.add_cascade(label="Spawn in the nest...  (free, hatches later)", menu=sub)

    def breed(self, mum, dad, free=False):
        """free: they do it by themselves."""
        game = self.game
        if not game.sandbox:                          # courtship, eggs, fry, baby: it takes a while
            owner, partner = (mum, dad) if mum.sex == "male" else (dad, mum)
            if (game.clutch or not (owner.shown and partner.shown) or partner not in game.partners(owner)
                    or (not free and game.coins < game.breed_cost)):
                return
            if owner.hunger >= g.PECKISH:             # the nest would break up round the eggs
                self.say(f"{owner.name} needs to eat first:\nhe keeps the eggs.", 4)
                return
            fish = [f for f in self.fishes if f.pet in (owner, partner)]
            x = min(max(sum(f.x for f in fish) / len(fish), self.left + 200), self.right - 200)
            if self.nest:
                self.pop_nest()
            self.nest_at[owner] = x
            self.nest = Nest(self.root, owner, x, self.top,
                             [self.picture(ITEMS, f"bubble_{i}.png") for i in range(3)], self.nest_click)
            self.nest.fill()
            self.court_then_lay(owner, partner, 0 if free else game.breed_cost)
            return
        if self.court:
            self.born()                               # one courtship at a time
        baby = self.game.breed(mum, dad)
        if not baby:
            return
        self.art_for(baby)                            # start painting even if it is put away
        self.arriving[baby] = None
        parents = [f for pet in (mum, dad) for f in self.fishes if f.pet is pet and not f.dragging]
        if len(parents) == 2:                         # they dance first, then the baby appears
            self.court = social.Courtship(self, parents, baby, time.time())
            self.persist()
            self.refresh_my_fish()
        else:
            self.persist()
            self.announce(baby)
        mytank.ask_name(self, baby, "Name the baby")   # now, while you are still looking

    def cure(self, fishes):
        cured = [f for f in fishes if self.game.cure(f.pet)]
        if cured:
            self.say("Much better. Now I'm hungry!", 4, cured[0])
            self.persist()

    def buy_room(self):
        if self.game.buy_room():
            self.sfx("buy")
            self.persist()
            self.refresh_my_fish()
            self.say(f"More room! The tank now holds {self.game.capacity} fish.", 4)

    def set_feed(self, kind):
        self.game.feed = kind
        self.persist()

    def buy_food(self, kind):
        if self.game.buy_food(kind):
            name, _, pieces, _ = g.TREATS[kind]
            self.persist()
            self.sfx("buy")
            self.say(f"{pieces} x {name.lower()}!\nPress {self.hotkey_label()} to feed it.", 4)

    def buy_pellets(self):
        if self.game.buy_pellets():
            self.persist()
            self.sfx("buy")
            self.say(f"{g.PELLET_PACK} pellets!\nYou have {self.game.pellets}.", 4)

    def buy_snack(self, kind):
        if self.game.buy_snack(kind):
            self.persist()
            self.sfx("buy")
            self.say(f"{g.SNACKS[kind][0]}!\nRight-click a tired fish to give it,\nor use Competition > Training.", 5)

    def give_snack(self, pet, kind):
        gain = self.game.give_snack(pet, kind, time.time())
        if not gain:
            return
        self.persist()
        fish = next((f for f in self.fishes if f.pet is pet), None)
        if fish and not self.hidden:
            self.power_up(fish, "stamina", f"+{gain} stamina")
        else:
            self.sfx("buff")
        self.say(f"Yum, {g.SNACKS[kind][0].lower()}! +{gain} stamina.", 4, fish)
        self.refresh_my_fish()

    def buy(self, key):
        if self.game.buy(key):
            self.sfx("buy")
            self.sync_shop()
            waits = key in g.DECOR and self.game.decor_waits(key)
            if waits:
                self.say(f"{g.DECOR[key][0]}: {waits}.\nSwap it in the shop, under Decor.", 6)
            elif key in g.FLOATING:
                self.say(f"{g.DECOR[key][0]}!\nDrag it anywhere in the water.", 5)
            elif key == "autofeeder":
                self.say("Auto feeder!\nDrag it where you like. Put away,\nit still feeds your fish.", 6)
            self.persist()

    def buy_fish(self, kind):
        pet = self.game.buy_fish(kind)
        if pet:
            self.sfx("buy")
            self.welcome(pet)

    def restock(self):
        """Pay for other fish and another wallpaper in today's shop."""
        if self.game.restock():
            self.paint_daily()
            self.persist()
            self.sfx("buy")
            self.refresh_my_fish()

    def buy_daily(self, offer):
        pet = self.game.buy_daily(offer)
        if pet:
            self.sfx("buy")
            self.welcome(pet)

    def welcome(self, pet):
        """A fish just bought: drop it in and ask its name."""
        self.art_for(pet)                             # start painting even if it is put away
        self.arriving[pet] = None
        self.sync_fish()
        self.persist()
        if pet.shown:
            self.say("Hi, I'm new here!", 3, self.fishes[-1])
        else:
            self.say("The tank is full, so your new fish\nis waiting in My fish.\n(Shop > Bigger tank)", 5)
        mytank.ask_name(self, pet, "Name your new fish")

    def copy_code(self, pet):
        """Put a fish's code on the clipboard, to send to a friend."""
        if pet.hidden:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(genes.to_code(pet.genome))
        self.root.update()                            # keeps it on the clipboard after we close
        self.say(f"{pet.name}'s code is copied.\nPaste it to a friend!", 4)

    def make_card(self, pet):
        """The fish's card as (PIL image, file), or None when Pillow is missing."""
        try:
            try:
                import card
            except ImportError:
                sys.path.insert(0, os.path.join(paths.BUNDLE, "tools"))
                import card
        except ImportError:
            self.say("Cards need the Pillow package.", 4)
            return None
        file = os.path.join(paths.art_dir(self.art_for(pet, None)), pet.stage, "swim_0.png")
        if not os.path.exists(file):
            file = os.path.join(paths.art_dir(genes.stand_in(pet.genome)), pet.stage, "swim_0.png")
        info = {"name": pet.name, "title": genes.title(pet.genome), "sex": pet.sex, "stage": pet.stage,
                "nature": pet.nature, "earned": pet.earned, "ribbons": pet.ribbons}
        image = card.render(info, file, os.path.join(ITEMS, "card_frame.png"))
        path = os.path.join(paths.DATA, "card.png")
        image.save(path)
        return image, path

    def share_fish(self, pet):
        if pet.hidden or self.game.sandbox:           # a made-up fish would come cheap to your real tank
            return
        self.stop_feeding()
        made = self.make_card(pet)
        if made:
            mytank.Share(self, pet, *made)

    def copy_card(self, image):
        import card
        if card.copy_image(image):
            self.say("The card is copied.\nPaste it into a chat!", 4)
        else:
            self.say("I couldn't copy the card.", 4)

    def save_card(self, pet, path):
        folder = os.path.join(win.pictures_folder(), "Betta Tank")
        try:
            os.makedirs(folder, exist_ok=True)
            safe = "".join(c for c in pet.name if c.isalnum() or c in " -_") or "fish"
            shutil.copyfile(path, os.path.join(folder, f"{safe} card.png"))
        except OSError:
            log("card: " + traceback.format_exc())
            self.say("I couldn't save the card.", 4)
            return
        self.say("Card saved in\nPictures\\Betta Tank", 4)

    def ask_code(self):
        self.stop_feeding()
        return mytank.ask_code(self)

    def adopt(self, genome):
        pet = self.game.adopt(genome)
        if pet:
            self.welcome(pet)
        return pet

    def add_free(self, kind):
        pet = self.game.add_free(kind)
        if pet:
            self.arriving[pet] = None
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()

    def set_sandbox(self, on):
        if on == self.game.sandbox:
            return
        self.stop_feeding()
        self.wooing = None
        if self.court:
            self.court.end(time.time())
            self.court = None
        self.arriving.clear()
        self.invasion.clear()
        for coin in self.coins[:]:               # bank what is on screen before leaving
            self.collect(coin, show=False)
        self.clear_food()
        self.bubbles.clear()
        self.surprises.clear()
        for d in self.dialogs:                   # they are about the other mode's fish
            if d.winfo_exists() and not (self.game_menu and d is self.game_menu.win):
                d.destroy()
        self.game.set_sandbox(on)
        self.sync_fish()
        self.persist()
        self.refresh_my_fish()
        self.say("Sandbox mode: add any fish, free.\nYour own fish are resting." if on
                 else "Back to your own fish!", 5)

    def rename(self, pet, text):
        self.game.rename(pet, text)
        self.sync_fish()
        self.persist()
        self.refresh_my_fish()

    def set_shown(self, pet, shown):
        added = shown and not pet.shown
        if self.game.set_shown(pet, shown):
            if added:
                self.arriving[pet] = None
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()

    def release(self, pet):
        if self.game.release(pet):
            self.portrait(pet.genome)
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()

    def sell(self, pet):
        value = self.game.sell(pet)
        if value:
            self.portrait(pet.genome)
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()
            self.chime("gold")
            self.say(f"Sold {pet.name} for {value} coins.", 4)

    def set_hostile(self):
        self.game.hostile = self.hostile_choice.get()
        if not self.game.hostile:
            self.hostile.clear()
        self.persist()

    def set_show_names(self):
        self.game.show_names = self.names_choice.get()
        self.sync_fish()
        self.persist()

    def buy_wallpaper(self):
        key = self.game.buy_background()
        if key:
            self.sfx("buy")
            self.apply_wallpaper()
            self.persist()
            self.say(f"New wallpaper: {g.BACKGROUNDS[key][0]}!\n{g.WALL_EFFECTS[key][2]}.", 5)

    def use_wallpaper(self, key):
        if self.game.switch_wallpaper(key, time.time()):
            self.game.pick_for_period(key, time.time())
            self.apply_wallpaper()
            self.persist()

    def apply_wallpaper(self):
        """Put the chosen wallpaper on the desktop, keeping the player's own to put back."""
        game = self.game
        try:
            if not game.original_wallpaper:               # remember it before the first change
                now = win.get_wallpaper()
                if now and not now.startswith(os.path.join(paths.DATA, "wallpaper")):
                    game.original_wallpaper = now
            if game.wallpaper:
                path = paths.wallpaper_copy(game.wallpaper, g.BACKGROUNDS[game.wallpaper][2])
            else:
                path = game.original_wallpaper
            if not path or not win.set_wallpaper(path):
                raise OSError(f"could not set the wallpaper {path!r}")
        except (OSError, KeyError):
            log("wallpaper: " + traceback.format_exc())
            self.say("I couldn't change your wallpaper.", 4)

    def check_theme(self, now):
        """Day and night, or a new wallpaper each day: change it when its time comes, so a
        wallpaper you pick yourself stays until then."""
        if now < self.game.wall_until:                # you just switched by hand: it waits its turn too
            return
        key = self.game.theme_due(now)
        if key:
            if key != self.game.wallpaper and self.game.use_wallpaper(key):
                self.apply_wallpaper()
            self.persist()

    def set_theme(self, mode):
        self.game.set_theme_mode(mode)
        if mode == "daynight":                        # what is on now becomes this time of day's
            self.game.pick_for_period(self.game.wallpaper, time.time())
        self.check_theme(time.time())
        self.persist()
        if mode != "off":
            self.say(f"Tank theme: {g.THEME_MODES[mode].lower()}.", 4)

    # ------------------------------------------------------------ photo mode
    def wallpaper_file(self):
        """The picture behind the tank."""
        game = self.game
        return (paths.background_file(g.BACKGROUNDS[game.wallpaper][2]) if game.wallpaper
                else game.original_wallpaper or win.get_wallpaper())

    def photo_background(self, Image, width, height):
        """The wallpaper behind the tank, scaled to fill the picture; plain water if there is none."""
        return film.cover(Image, self.wallpaper_file(), width, height)

    def take_photo(self):
        """Save the tank as a picture: the wallpaper, the fish and everything else you see."""
        try:
            from PIL import Image, ImageDraw
        except ImportError:
            self.say("Photos need the Pillow package.", 4)
            return
        width, height = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        photo = self.photo_background(Image, width, height).convert("RGBA")
        temp, cache = os.path.join(paths.DATA, "photo_temp.png"), {}

        def pil(image):
            if id(image) not in cache:
                image.write(temp, format="png")
                cache[id(image)] = Image.open(temp).convert("RGBA")
            return cache[id(image)]

        def put(image, x, y):
            photo.paste(image, (round(x), round(y)), image)

        def sprite(s):
            if s.place and s.win.winfo_viewable():
                w, h, x, y = s.place
                put(pil(s.image), x + (w - s.image.width()) // 2, y + s.head)

        try:
            for s in self.standing() + list(self.helpers.values()):
                sprite(s)
            if self.nest:
                import nest as nest_module
                x0, y0 = self.nest.x - nest_module.WIDTH / 2, self.top
                for x, y, picture in self.nest.placed:
                    put(pil(picture), x0 + x - picture.width() / 2, y0 + y - picture.height() / 2)
                if self.nest.eggs:
                    draw = ImageDraw.Draw(photo)
                    for x, y in self.nest.egg_spots():
                        draw.ellipse((x0 + x - 3, y0 + y - 4, x0 + x + 3, y0 + y + 4), fill="#f6ecd2", outline="#b9a878")
            for s in [*self.bubbles.sprites, *self.lights(True), *self.pellets, *self.coins, *self.surprises.sprites(), *self.effects,
                      *self.invasion.under(), *[f.sprite for f in self.fishes], *self.invasion.over(), *self.lights(False)]:
                sprite(s)
            folder = os.path.join(win.pictures_folder(), "Betta Tank")
            os.makedirs(folder, exist_ok=True)
            file = os.path.join(folder, time.strftime("Betta Tank %Y-%m-%d %H-%M-%S.png"))
            photo.convert("RGB").save(file)
        except (OSError, tk.TclError):
            log("photo: " + traceback.format_exc())
            self.say("I couldn't save the photo.", 4)
            return
        finally:
            try:
                os.remove(temp)
            except OSError:
                pass
        self.say("Photo saved in\nPictures\\Betta Tank", 4)
        self.last_photo = file

    def fill_order(self, pet, order):
        value = self.game.fill_order(pet, order)
        if value:
            self.portrait(pet.genome)
            self.sync_fish()
            self.persist()
            self.refresh_my_fish()
            self.chime("gold")
            self.say(f"{pet.name} has a new home.\nThe customer paid {value} coins!", 5)

    def swap_orders(self):
        if self.game.swap_orders(time.time()):
            self.persist()
            self.refresh_my_fish()

    def claim(self, rewards):
        """The reward of a quest, or of several at once."""
        if self.game.claim(rewards):
            self.chime("gold")
            self.persist()
            self.refresh_my_fish()

    def claim_milestones(self, key=None):
        """The reward for one milestone of the Collection, or for all that are ready."""
        if self.game.claim_rewards(key):
            self.chime("gold")
            self.persist()
            self.refresh_my_fish()

    def set_auto_breed(self):
        self.game.auto_breed = self.auto_choice.get()
        self.auto_at = 0.0
        self.persist()

    def set_invaders(self):
        self.game.invaders = self.invader_choice.get()
        if not self.game.invaders:
            self.invasion.clear()
        self.persist()

    def set_surprises(self):
        self.game.surprises = self.surprise_choice.get()
        if not self.game.surprises:
            self.surprises.clear()
        self.persist()

    # ------------------------------------------------------------ training and tournaments
    def train(self, pet, stat):
        """One session: settled and paid for first, then watched in its own window (one at a time)."""
        if self.workout and self.workout.alive():
            if not self.workout.done:
                self.workout.win.lift()
                return
            self.workout.win.destroy()
        session = contest.train(self.game, pet, stat, time.time())
        if not session:
            return
        self.persist()
        self.trained = (("Breakthrough! " if session["boost"] > 1 else "") + f"{pet.name}: {stat} +{session['gain']}"
                        if session["gain"] else
                        f"{pet.name} failed and is unwell: take it to fish care" if session["unwell"] else
                        f"{pet.name} learned nothing this time") + f"  ({session['cost']} coins)"
        if self.hidden:                               # nowhere to show it: the page says how it went
            self.workout = None
        else:
            self.workout = stage.Workout(self, pet, session)
            self.sfx("train")
        self.refresh_my_fish()

    def training(self):
        return bool(self.workout and self.workout.alive() and not self.workout.done)

    # ------------------------------------------------------------ farewells and the aquarium's rank
    def portrait(self, genome):
        """The file with a picture of a fish that has left, or None while there is none.  Its own pictures go
        the next time the game starts, so one is kept."""
        art = genes.art_id(genome)
        kept = paths.portrait(art)
        if os.path.exists(kept):
            return kept
        ghost = g.Pet(genes.type_of(genome), "", genome=genome)
        if not self.load_meta(ghost.painted):
            self.paint(ghost)
            return None
        try:
            os.makedirs(os.path.dirname(kept), exist_ok=True)
            shutil.copyfile(os.path.join(paths.art_dir(ghost.painted), "adult", "swim_0.png"), kept)
        except OSError:
            log(traceback.format_exc())
            return None
        return kept

    def say_goodbye(self, pet, together=False):
        """Open the window for it.  Nothing is settled until you open the bag there."""
        if self.parting and self.parting.alive():
            if not self.parting.opened or not self.parting.done:
                self.parting.win.lift()
                return
            self.parting.win.destroy()
        why = legacy.why_not_leave(self.game, pet)
        if why:
            self.say(f"{pet.name} can't go yet:\n{why}.", 5)
            return
        self.stop_feeding()
        if self.user_hidden:                          # it would stand still
            self.toggle_hidden()
        mate = pairs.mate(self.game, pet)
        self.parting = farewell.Farewell(self, [pet, mate] if together and mate and not legacy.why_not_leave(self.game, mate) else [pet])

    def farewell(self, leaving):
        """The bag is open."""
        why = next(filter(None, (legacy.why_not_leave(self.game, p) for p in leaving)), "")
        result = legacy.farewell(self.game, leaving)
        if not result:
            self.say(f"The bag stays shut:\n{why}.", 5)
            return None
        for pet in leaving:
            self.portrait(pet.genome)
        if result["newcomer"]:
            self.arriving[result["newcomer"]] = None
        self.sync_fish()
        self.persist()
        self.refresh_my_fish()
        return result

    def show_family(self, number):
        self.show_game_menu("family")
        if hasattr(self.game_menu.content, "pick") and self.game_menu.page == "family":
            self.game_menu.content.pick(number)

    def busy(self):
        """Something is on that you don't know the end of."""
        return bool(self.watching() or self.racing() or self.showing() or self.training())

    def count_stars(self, now):
        """Goals you have just reached, and mail from those that left.  They wait until what is said has been read."""
        if self.game.sandbox or self.busy() or now < self.bubble_until:
            return
        shut = [k for k, goal in g.TROPHY_DECOR.items() if goal not in self.game.stars and k not in self.game.owned]
        found = legacy.new_stars(self.game)
        if found:
            due, have = legacy.reached(self.game), legacy.stars(self.game)
            text = f"\u2605 A star for your aquarium:\n{found[0]}" if len(found) == 1 else f"\u2605 {len(found)} stars for your aquarium!"
            if due > self.game.rank:
                text += f"\nIt is a {legacy.RANKS[due][0]} now!\n(Open menu > Quests > Aquarium rank)"
            elif due + 1 < len(legacy.RANKS):
                text += f"\n{have} of {legacy.RANKS[due + 1][1]} for a {legacy.RANKS[due + 1][0]}"
            opened = [g.DECOR[k][0] for k in shut if g.TROPHY_DECOR[k] in self.game.stars]
            if opened:
                text += f"\nNew in the shop: {', '.join(opened)}"
            self.persist()
            self.sfx("star")
            self.say(text, 7)
            self.refresh_my_fish()
            return
        card = legacy.postcard(self.game)
        if card:
            self.persist()
            self.say(f"A postcard!\n{card['name']} {card['card']}", 8)

    def celebrate(self):
        """Hold the ceremony for a new rank."""
        if self.party and self.party.alive():
            if not self.party.done:
                self.party.win.lift()
                return
            self.party.win.destroy()
        result = legacy.promote(self.game)
        if not result:
            return
        self.persist()
        self.sync_shop()
        if self.user_hidden:
            self.toggle_hidden()
        self.party = farewell.Ceremony(self, result)
        self.refresh_my_fish()

    # ------------------------------------------------------------ fish care
    def care_left(self, pet):
        """"12m": how long it still has to rest."""
        return contest.clock(max(0.0, pet.care_until - time.time())) + " of care left"

    def put_in_care(self, pet):
        if not self.game.put_in_care(pet, time.time()):
            return
        self.sfx("buy")
        self.persist()
        fish = next((f for f in self.fishes if f.pet is pet), None)
        if fish:                                      # off it goes, in a cloud of bubbles
            x, y = fish.x, fish.y
            self.bubbles.puff(lambda: (x + random.uniform(-30, 30), y + random.uniform(-15, 15)), 8, gap=1, limit=20)
        self.sync_fish()
        self.say(f"{pet.name} is off to fish care.\nBack in {contest.clock(g.CARE_TIME)}.", 4)
        self.refresh_my_fish()

    def enter_tournament(self, pet, level):
        if contest.enter(self.game, pet, level, list(g.FISH), g.NAMES):
            self.persist()
            self.paint_rival()

    def paint_rival(self):
        """Paint the next opponent ahead of the match."""
        if self.game.cup:
            who = self.game.cup["entrants"][contest.next_match(self.game.cup)[1]]
            self.art_for(g.Pet(genes.type_of(who["genes"]), "", genome=who["genes"]))

    def watching(self):
        return bool(self.match and self.match.alive() and not self.match.done)

    def play_match(self):
        """Settle the next match and open the window to watch it (one at a time)."""
        if self.match and self.match.alive():
            if not self.match.done:                   # still on: show that one
                self.match.win.lift()
                return
            self.match.win.destroy()
        result = contest.play(self.game)
        if result:
            self.persist()
            self.match = stage.Duel(self, result)
            self.paint_rival()

    def unseen_prize(self):
        """Coins already yours, from what you are still watching: showing them would tell you how it ends."""
        return (self.racing() and self.heat.result["prize"]) + (self.watching() and self.match.result["prize"]) + (
            self.showing() and self.pageant.result["prize"])

    def paint_field(self, swimmers):
        for s in swimmers:
            self.art_for(g.Pet(genes.type_of(s["genes"]), "", genome=s["genes"]))

    def paint_first(self, swimmers):
        """They are about to be seen, in this order: everything else can wait."""
        self.paint_field(swimmers)
        arts = ["painted/" + genes.art_id(s["genes"]) for s in swimmers]
        self.waiting = {**{art: self.waiting[art] for art in arts if art in self.waiting}, **self.waiting}

    def racing(self):
        return bool(self.heat and self.heat.alive() and not self.heat.done)

    def race(self, pet, level):
        """Settle a race and open the window to watch it (one at a time)."""
        if self.heat and self.heat.alive():
            if not self.heat.done:
                self.heat.win.lift()
                return
            self.heat.win.destroy()
        result = races.race(self.game, pet, level, list(g.FISH), g.NAMES)
        if not result:
            return
        self.persist()
        self.raced = (f"Last race: {pet.name} came {ordinal(result['place'])}"
                      + (f" and won {result['prize']} coins" if result["prize"] else "") + ".")
        self.heat = None if self.hidden else raceway.Race(self, result)       # hidden: the page says how it went
        self.refresh_my_fish()

    # ------------------------------------------------------------ expeditions
    def set_off(self, team, level, pack):
        """Send them out, and open the window to watch them."""
        for pet in team:
            fish = next((f for f in self.fishes if f.pet is pet), None)
            if fish and (self.invasion.holds(fish) or (self.court and pet in self.court.parents) or (self.wooing and fish.errand)):
                self.say(f"{pet.name} is busy. Try again in a moment.", 4, fish)
                return False
        if not expedition.start(self.game, team, level, pack, time.time()):
            return False
        self.tripped, self.trip_last, self.last_team = "", time.time(), list(team)
        self.paint_first(expedition.cast(self.game.trip))
        self.stop_feeding()
        self.sync_fish()
        self.persist()
        self.watch_trip()
        self.sfx("plop")
        return True

    def watching_trip(self):
        return bool(self.outing and self.outing.alive())

    def watch_trip(self):
        if self.watching_trip():
            if not self.outing.result:
                self.outing.win.lift()
                return
            self.outing.close()
        if self.game.trip and not self.hidden:
            self.outing = outing.Outing(self)
            self.refresh_my_fish()

    def answer_trip(self, yes):
        """You said whether the friendly fish may come along."""
        if expedition.answer(self.game, yes):
            self.persist()
            self.refresh_my_fish()

    def journey(self, now):
        """Move the expedition on.  It waits while the tank is hidden, and never catches up."""
        if self.game.trip and not self.trip_last:              # it was under way when the game was closed
            self.paint_first(expedition.cast(self.game.trip))
        dt, self.trip_last = min(max(0.0, now - self.trip_last), 1.0), now
        if self.hidden or not self.game.trip:
            return
        for what, it in expedition.advance(self.game, dt, now, quiet=bool(self.focus)):
            watched = self.watching_trip()
            if what == "coin" and watched:
                self.outing.caught()
            elif what == "event" and it["kind"] == "friend" and not watched:
                self.say(f"{it['who']['name']} wants to come along\nwith your team! See Open menu >\nCompetition > Expedition.", 10)
            elif what == "over":
                self.persist()
            elif what == "home":
                self.tripped = outing.told(it)
                for pet in [*it["team"], it["newcomer"]]:
                    if pet and pet in self.game.tank:
                        self.arriving[pet] = None             # from the top
                self.sync_fish()
                self.persist()
                self.refresh_my_fish()
                if watched:
                    self.outing.home(it)
                else:
                    self.say("Your team is back!\n" + self.tripped.replace(". ", ".\n").replace(", and", ",\nand"), 8)
                if not (self.focus or watched):
                    self.shell.notify("Your expedition is back", self.tripped)

    def ribbons(self, pet):
        """Shows it has won, as far as you have seen."""
        return pet.ribbons - (self.showing() and self.pageant.result["genes"] is pet.genome and self.pageant.result["place"] == 1)

    def showing(self):
        return bool(self.pageant and self.pageant.alive() and not self.pageant.done)

    def enter_show(self, pet, n=0, routine="glide"):
        """Judge this fish and open the window to watch it (one at a time)."""
        if self.showing():
            self.pageant.win.lift()
            return None
        if self.pageant and self.pageant.alive():
            self.pageant.win.destroy()
        result = self.game.enter_show(pet, n, routine)
        if result:
            self.persist()
            if not self.hidden and all("cards" in r for r in self.game.shows[n]["rivals"]):
                self.paint_first(self.game.shows[n]["rivals"])
                self.pageant = pageant.Pageant(self, self.game.shows[n], result)
                self.refresh_my_fish()
                return result
            self.refresh_my_fish()
            self.say(f"{pet.name} came {ordinal(result['place'])}!" +
                     (f"\n+{result['prize']} coins" if result["prize"] else "\nBetter luck next time."), 5)
        return result

    def refresh_my_fish(self):
        if self.game_menu and self.game_menu.alive():
            self.game_menu.refresh()

    def set_size(self, value):
        self.game.size = value
        self.sync_fish()
        self.persist()

    def ask_shortcut(self, which="hotkey"):
        self.stop_feeding()
        d = tk.Toplevel(self.root)
        d.title("Feeder shortcut" if which == "hotkey" else "Shortcut to change food")
        self.dialogs.append(d)                        # above the fish, and hidden with the tank
        d.attributes("-topmost", True)
        d.resizable(False, False)
        tk.Label(d, padx=30, pady=20, text="Press the new shortcut\n"
                 "(Ctrl, Alt or Win + a letter, number, F-key or Space)\n\nEsc to cancel").pack()

        def pressed(event):
            if event.keycode == 0x1B:
                d.destroy()
                return
            mods = [name for name, vks in win.MOD_VKS.items() if any(win.key_down(v) for v in vks)]
            names = [n for n, vk in win.KEYS.items() if vk == event.keycode]
            if names:
                text = "+".join(mods + names)
                if win.parse_hotkey(text):
                    d.destroy()
                    if text == getattr(self.game, "food_key" if which == "hotkey" else "hotkey"):
                        self.say(f"{text.title()} is already your other shortcut.", 5)
                    else:
                        self.shell.rebind(which, text)

        d.bind("<KeyPress>", pressed)
        d.geometry("+%d+%d" % ((self.left + self.right) / 2 - 180, (self.top + self.bottom) / 2 - 80))
        d.focus_force()

    # ------------------------------------------------------------ showing and hiding
    def windows(self):
        items = self.standing() + list(self.helpers.values()) + self.bubbles.sprites + self.hostile.sprites()
        items += self.lights(True) + self.pellets + self.coins + self.surprises.sprites() + self.effects
        sign = [self.food_sign.win] if self.food_sign else []
        nest = [self.nest] if self.nest else []
        return [s.win for s in nest + items + self.invasion.under() + [f.sprite for f in self.fishes] + self.invasion.over() + self.lights(False)] + sign

    def tuck(self, handle):
        """Something new in the tank goes behind the menus you have open, from the first moment."""
        over = [d for d in [*self.dialogs, self.bubble] if d and d.winfo_exists() and d.state() == "normal"]
        lowest = win.lowest({int(d.frame(), 16) for d in over}) if over or self.menu_open else None
        if lowest:
            win.put_behind(handle, lowest)

    def raise_all(self):
        if self.menu_open or self.snip:               # fish must not swim over a right-click menu, nor a screenshot being taken
            return
        if self.overlay:
            self.overlay.lift()
        behind = [s.win for s in self.standing()] + [f.sprite.win for f in self.fishes if f.cover]
        for w in self.windows():
            if w not in behind:
                w.lift()
        if self.bubble:
            self.bubble.lift()
        self.dialogs = [d for d in self.dialogs if d.winfo_exists()]
        for d in self.dialogs:                        # fish must not cover a window you're using
            d.lift()

    def corner(self):
        """(left, top, right, bottom) of the part of the tank the fish keep to in focus mode."""
        wide, high = (max(share * size, least) for share, size, least in
                      zip(CORNER, (self.right - self.left, self.bottom - self.top), CORNER_LEAST))
        left = self.left if self.focus == "left" else self.right - wide
        return left, self.bottom - high, left + wide, self.bottom

    def set_focus(self, corner):
        """Focus mode: the fish swim quietly in one corner, and nothing new turns up, until you switch it off."""
        self.stop_feeding()
        self.focus, now = corner, time.time()
        for fish in self.fishes:
            busy = fish.errand and (fish.errand[2] or self.court or self.wooing)       # arriving, or dancing
            if not busy and not self.invasion.holds(fish):
                fish.calm(now)
                fish.mode_until = 0.0
        if corner:
            self.hostile.scare()                      # the crab would never leave by itself
            low, _, high, _ = self.corner()
            for h in self.helpers.values():
                if not h.climb:
                    h.goal = random.randint(round(low) + 20, round(high) - 20)
        self.say("Focus mode: we'll be quiet over there.\nRight-click a fish to switch it off." if corner else "Focus mode is off.\nLet's play!", 4)

    def remind_pellets(self, now):
        """A fish speaks up while there are still some left."""
        if self.game.pellets > g.PELLETS_LOW:
            self.low_at = 0.0
        elif (self.game.pellets and now >= self.low_at and now >= self.bubble_until and self.fishes
              and not (self.game.sandbox or self.hidden or self.overlay or self.focus)):
            self.low_at = now + LOW_EVERY
            left = f"{self.game.pellets} pellets" if self.game.pellets > 1 else "one pellet"
            self.say(f"We only have {left} left!\nBuy a pack in the Shop, under Food.", 7, random.choice(self.fishes))

    def toggle_hidden(self):
        self.user_hidden = not self.user_hidden
        if self.game_menu and self.game_menu.alive():
            self.game_menu.allow_photo()
        self.update_visibility()

    def update_visibility(self):
        state = win.notification_state()
        hide = self.user_hidden or win.fullscreen_busy(state)
        if hide == self.hidden:
            return
        self.hidden = Sprite.hidden = hide
        why = "from the menu" if self.user_hidden else f"Windows state {state}"
        log(f"tank {'hidden' if hide else 'shown'}: {why}, in front: {win.foreground_app()}")
        if hide:
            self.stop_feeding()
            self.bubbles.clear()
            if self.bubble:
                self.bubble.withdraw()
        for w in self.windows() + [d for d in self.dialogs if d.winfo_exists()]:
            w.withdraw() if hide else w.deiconify()
        if not hide:
            self.settle_decor()
            self.welcome_back()

    def fit_screen(self):
        """The screen or taskbar changed (another resolution, a docked laptop): move everything inside."""
        area = win.work_area()
        if area == (self.left, self.top, self.right, self.bottom) or area[2] - area[0] < 400 or area[3] - area[1] < 300:
            return
        self.left, self.top, self.right, self.bottom = area
        self.stop_feeding()                           # its window has the old size
        inside = lambda x, edge=40: min(max(x, self.left + edge), self.right - edge)
        for kind, s in self.decor.items():            # the saved place stays, for when the old screen is back
            s.base = self.stand(kind, s)
            s.move(self.on_screen(s, self.game.decor[kind]), s.base)
        if self.machine:
            self.machine.settle()
        for s in self.hostile.algae:
            s.move(inside(s.x), self.floor(s))
        for s in self.helpers.values():
            s.move(inside(s.x), self.helper_floor(s))
        for h in self.helpers.values():
            if h.jump:
                prawn.stand(self, h)
            h.goal, h.held, h.sinking = h.x, None, False
        for s in self.coins + self.pellets:
            s.move(inside(s.x, 20), min(s.y, self.floor(s)))
        if self.nest:
            self.nest.place(inside(self.nest.x, 200), self.top)
        self.nest_at.clear()
        self.surprises.clear()
        for fish in self.fishes:                      # they swim in from the old edge by themselves
            fish.target, fish.mode_until = (fish.x, fish.y), 0
            if fish.pet.sick:
                fish.mode = "idle"                    # so it picks a new spot on the new floor

    # ------------------------------------------------------------ main loop
    def handle_shell(self):
        try:
            while True:
                event = self.shell.events.get_nowait()
                if event[0] == "hotkey":
                    self.next_food() if event[1] == "food_key" else self.toggle_feeder()
                elif event[0] == "hello":              # launched a second time
                    if self.user_hidden:
                        self.toggle_hidden()
                    self.raise_all()
                    self.say("I'm already here!", 3)
                elif event[0] == "menu":
                    self.root.after(1, self.menu)     # the menu blocks, keep the loop running
                elif event[0] == "bound":
                    _, ok, text, which = event
                    if ok:
                        setattr(self.game, which, text)
                        self.persist()
                    else:
                        self.say(f"Another app uses {text}.\nRight-click me to change the shortcut.", 8)
        except queue.Empty:
            pass

    def rules(self, now):
        hungry, sick = [], []
        swimming = {f.pet: f for f in self.fishes}
        for event, pet in self.game.tick(now, away=self.hidden and not self.user_hidden,
                                         watched=not self.hidden):
            if event == "feed":
                if self.focus:                        # without a pellet that they all chase
                    for what, _ in self.game.auto_feed(pet):
                        if pet in swimming:
                            swimming[pet].grew(what == "surprise")
                elif pet in swimming:
                    self.auto_drop(swimming[pet])
            elif event in g.COIN_VALUE:
                self.drop_coin(swimming[pet], event)
            elif event == "gift":
                self.drop_coin(swimming[pet], "gold", f"{pet.name} brought you {'two presents' if pet.gold == g.HEARTS else 'a present'}!")
            elif event == "find":
                self.drop_coin(swimming[pet], "silver", f"{pet.name} found a coin!")
            elif event in ("grew", "surprise"):
                if pet in swimming:
                    swimming[pet].grew(event == "surprise")
            elif event == "grown":
                fish = swimming.get(pet)
                if fish:
                    fish.refresh()
                    self.say(f"{pet.name} has grown out of the fry stage!", 4, fish)
            elif event == "paired":
                self.now_a_pair(pet)
            elif event == "elder":
                self.persist()
                self.refresh_my_fish()
                left = legacy.RETIRE_AT - legacy.ELDER_AT
                self.say(f"{pet.name} is an elder now.\nIn {left} more days it is ready for the wild.\nThe others learn more beside it.", 9, swimming.get(pet))
                self.shell.notify(f"{pet.name} is an elder now", f"In {left} more days it is ready to go back to nature. A good time for one more baby.")
            elif event == "leaving":
                self.persist()
                self.refresh_my_fish()
                self.say(f"{pet.name} is ready to go back to nature.\nRight-click it to say goodbye.\nIt waits for you.", 9, swimming.get(pet))
                self.shell.notify(f"{pet.name} is ready to go back to nature", "Right-click it to say goodbye. There is no hurry.")
            elif event == "ill":
                self.persist()
                self.say(f"{pet.name} is under the weather.\nTake it to fish care.", 6, swimming.get(pet))
                self.shell.notify(f"{pet.name} is under the weather", "Right-click it to put it in fish care.")
            elif event == "well":
                self.persist()
                if pet.shown and not self.game.sandbox:
                    self.arriving[pet] = None         # it swims back in
                self.sync_fish()
                swimming = {f.pet: f for f in self.fishes}
                self.refresh_my_fish()
                self.say(f"{pet.name} is well again!", 5, swimming.get(pet))
                self.shell.notify(f"{pet.name} is well again", "It is back from fish care.")
            else:
                (hungry if event == "hungry" else sick).append(pet)
        if self.game.ran_out and not self.focus:      # then it waits until you are done
            self.game.ran_out = False
            self.persist()
            self.say("That was the last pellet!\nBuy a pack in the Shop, under Food.", 8)
            self.shell.notify("Out of fish pellets", "Buy a pack in the Shop, under Food.")
        self.remind_pellets(now)
        baby = self.game.hatch(now)
        if baby:
            self.hatched(baby)
        self.check_theme(now)
        if not self.focus:
            self.breed_alone(now)
        if not self.game.sandbox:
            new = self.game.discover()
            ready = self.game.ready_rewards()
            fresh = [(what, coins) for key, what, coins in ready if key not in self.reached]
            self.reached = {key for key, *_ in ready}
            lines = ["New in your Collection book:\n" + ", ".join(new)] if new else []
            if fresh:
                what = fresh[0][0] if len(fresh) == 1 else f"{len(fresh)} milestones"
                lines.append(f"Reward for {what}: {sum(coins for _, coins in fresh)} coins to claim!\n(Open menu > Collection > Rewards)")
                self.refresh_my_fish()
            if lines:
                self.say("\n".join(lines), 6)
        if self.game.finished and now >= self.bubble_until and not self.focus:       # let what you just did be read first
            done, self.game.finished = self.game.finished, []
            self.persist()
            self.chime("gold")
            self.say("\n".join(f"Quest done: {what}" for what, _ in done)
                     + f"\n{sum(coins for _, coins in done)} coins to claim! (Open menu > Quests)", 6)
            self.refresh_my_fish()
        if self.game.sandbox:                         # just for fun: no reminders
            return
        if hungry:                                    # one notification, however many fish
            self.shell.notify(f"{names(hungry)} {'is' if len(hungry) == 1 else 'are'} hungry",
                              f"Press {self.hotkey_label()} to feed them.")
        if sick:
            self.shell.notify(f"{names(sick)} {'is' if len(sick) == 1 else 'are'} sick",
                              "Right-click a sick fish to give it medicine.")
        if hungry or sick:
            self.nag_at = 0
        if now >= self.nag_at:
            needy = [f for f in self.fishes if f.pet.sick or f.pet.ill or f.pet.hunger >= g.HUNGRY]
            if needy:
                self.nag_at = now + 60
                fish = random.choice(needy)
                self.say("I need medicine..." if fish.pet.sick else "I'm hungry!" if fish.pet.hunger >= g.HUNGRY
                         else "I don't feel well...", 5, fish)

    def move_fishes(self, now):
        # every fish, every frame: skipping frames for a crowd made them visibly stutter
        for i, fish in enumerate(self.fishes):
            for other in self.fishes[i + 1:] if not self.focus else ():
                fish.meet(other, now)
            fish.step(now, 1)
            if not self.focus:
                fish.breathe(now, len(self.fishes))
        if not self.focus:
            social.mingle(self, now)
        if self.wooing and self.wooing.update(now):
            self.wooing = None
        if self.court and self.court.update(now):
            self.born()

    def loop(self):
        try:
            self.ticks += 1
            now = time.time()
            self.handle_shell()
            self.unasked = True
            if self.ticks % 25 == 0:
                self.update_visibility()
                self.fit_screen()
                self.check_painting()
                self.tend_nest()
                self.count_stars(now)
                self.shine()
                if self.game.refresh_daily(now):
                    self.paint_daily()
                    self.persist()
                if not self.game.sandbox:
                    ordered, quested = self.game.refresh_orders(now), self.game.refresh_quests(now)
                    if ordered or quested:
                        self.persist()
                        self.say("There are new quests!\n(Open menu > Quests)", 5)
            self.rules(now)
            self.journey(now)
            if self.overlay and (win.key_down(0x1B) or now - self.feeder_clock > FEEDER_TIMEOUT):
                self.stop_feeding()
            if not self.hidden:
                self.hostile.tick(now)
                self.dig()
                self.surprises.tick(now)
                self.move_items()
                if self.ticks % 2 == 0 and (win.in_front(), *win.desktop()) != self.pile:      # also when only the desktop moved
                    self.settle_decor()
                self.move_effects()
                self.move_sparkles()
                self.move_food_sign()
                self.move_fishes(now)
                self.invasion.tick(now)
                if not self.focus:
                    social.contacts(self, now)
                self.bubbles.update(self.top)
                self.studio.note()
                if self.ticks % 50 == 0 and not self.picking:
                    self.raise_all()
                if self.bubble and self.bubble.state() == "normal":
                    if now > self.bubble_until:
                        self.bubble.withdraw()
                    else:
                        self.place_bubble()
            self.studio.work()
            self.make_way()
            if self.ticks % 250 == 0:
                self.persist()
        except Exception:
            log(traceback.format_exc())
        self.unasked = False
        self.root.after(TICK_MS, self.loop)

    def make_way(self):
        """While you mark a screenshot everything of ours stays under that screen, also what is new; then it comes back up."""
        before, self.snip = self.snip, win.snipping()
        if self.snip:
            win.stay_under(self.snip)
        elif before and not self.hidden:
            self.raise_all()

    def persist(self):
        try:
            self.game.save(SAVE)
        except OSError:
            log(traceback.format_exc())

    def bank(self):
        """Everything still loose in the water goes back to you."""
        self.invasion.clear()
        self.hostile.clear()                      # a crab holding coins gives them back
        self.clear_food()
        for coin in self.coins[:]:                # so do the ones still on the floor
            self.collect(coin, show=False)

    def reset(self):
        """Start all over, sandbox too.  Settings stay, and the old save is kept beside the new one."""
        self.stop_feeding()
        self.studio.discard()
        self.bank()
        try:
            self.game.save(SAVE)
            kept = g.spare_name(SAVE)
            shutil.copyfile(SAVE, kept)
        except OSError:                           # no copy, no reset
            log("reset: " + traceback.format_exc())
            self.say("I couldn't keep a copy of your save,\nso nothing was reset.", 6)
            return False
        self.outing, self.tripped, self.last_team = None, "", []
        self.wooing = self.court = self.match = self.workout = self.heat = self.pageant = self.parting = self.party = None
        self.trained = self.raced = ""
        self.arriving.clear()
        self.surprises.clear()
        self.bubbles.clear()
        self.pop_nest()
        self.nest_at.clear()
        for s in [*self.effects, *self.sparkles, *self.standing()]:
            s.destroy()
        self.effects, self.sparkles, self.decor, self.machine = [], [], {}, None
        menu = self.game_menu if self.game_menu and self.game_menu.alive() else None
        for d in self.dialogs:                    # they are about fish that are gone
            if d.winfo_exists() and not (menu and d is menu.win):
                d.destroy()
        now, ours = time.time(), self.game.wallpaper  # is one of the game's on your desktop?
        self.game = self.game.fresh_start(now)
        self.eyed_told, self.nag_at = None, 0
        if ours and self.game.original_wallpaper:
            self.apply_wallpaper()                # yours, from before the game's
        self.game.refresh_daily(now)
        self.game.refresh_orders(now)
        self.game.refresh_quests(now)
        self.surprises.again()
        self.invasion.again()
        self.sync_fish()
        self.sync_shop()
        self.paint_daily()
        self.persist()
        if menu:
            menu.refresh(force=True)
        log(f"progress reset; the old save is {kept}")
        self.say(f"A brand new tank!\nYour old save is kept as\n{os.path.basename(kept)}", 8)
        return True

    def quit(self):
        self.studio.quit()
        self.bank()
        self.persist()
        self.shell.stop()
        self.root.destroy()


def demo(app):
    """Scripted try-out for testing: everything bought, five hungry fish, pellets and coins."""
    game = app.game
    game.owned |= set(g.CATALOG) - {"autofeeder"}     # it would feed them before you see them eat
    game.trim_decor()
    game.coins = 999
    del game.fish[1:]
    game.fish[0].shown = True
    for kind in ("plakat", "halfmoon", "crowntail", "dumbo"):
        game.new_fish(kind)
    for pet, name in zip(game.fish, ("Sapphire", "Sunny", "Plum", "Shadow", "Mochi")):
        pet.name, pet.xp, pet.hunger, pet.sick = name, 60, float(g.HUNGRY), False
    app.sync_shop()
    app.sync_fish()
    cx, cy = (app.left + app.right) // 2, (app.top + app.bottom) // 2
    app.root.after(2000, app.toggle_feeder)
    for i, x in enumerate((cx - 300, cx + 300, cx)):
        app.root.after(3000 + i * 400, app.drop, x, cy - 200)
    for i in range(3):
        kind = ("bronze", "silver", "silver")[i]
        app.root.after(5000 + i * 300, lambda i=i, kind=kind: app.drop_coin(app.fishes[i], kind))
    app.root.after(6000, lambda: app.drop_coin(app.fishes[3], "gold"))
    app.root.after(6300, lambda: app.drop_coin(app.fishes[4], "diamond"))
    app.root.after(9000, app.stop_feeding)


def paint_one(genome):
    """The built .exe run as `--paint <genome>`: paint one fish and leave."""
    try:
        sys.path.insert(0, os.path.join(paths.BUNDLE, "tools"))
        import bred_art
        bred_art.run([genome])
    except Exception:
        log(traceback.format_exc())
        sys.exit(1)


def film_one(job):
    """The built .exe run as `--film <job>`: make one video and leave."""
    try:
        film.make(job)
    except Exception:
        log(traceback.format_exc())
        sys.exit(1)


def main():
    if sys.argv[1:2] == ["--film"]:
        return film_one(sys.argv[2])
    if sys.argv[1:2] == ["--paint"]:
        return paint_one(sys.argv[2])
    sys.excepthook = lambda *e: log("".join(traceback.format_exception(*e)))
    if not win.single_instance("BettaTankDemo" if DEMO else "BettaTank"):
        if not DEMO:
            win.wake_running()                        # only one betta at a time
        return
    try:
        paths.prepare()
    except OSError:
        log(traceback.format_exc())
    win.dpi_aware()
    root = tk.Tk()
    root.withdraw()
    root.report_callback_exception = lambda *e: log("".join(traceback.format_exception(*e)))
    try:
        app = App(root)
    except g.SaveLocked as error:                     # starting over would write over your real tank
        log(str(error))
        messagebox.showerror("Betta Tank", "Your save file can't be opened right now, so your tank was not started.\n"
                             "Nothing was changed. Close whatever is using it and try again.\n\n" + SAVE)
        root.destroy()
        return
    if DEMO:
        demo(app)
    root.mainloop()


if __name__ == "__main__":
    main()

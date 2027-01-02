"""The small window an expedition is watched in, and its page in the main window.  expedition.py decides what happens;
the app moves it on, whether this window is open or not."""
import math
import random
import time
import tkinter as tk

import arena
import contest
import expedition
import game as g
import genes
import paper
from pages import clear, label, plural, snapshot
from paper import AMBER, BOLD, CARD, HEAD, INK, LOW, PAPER, SEA, SMALL, SOFT, Press, button, scroller
from paper import BAD as BAD_INK
from paper import EDGE as EDGES
from paper import GOOD as FINE
from paper import LINE as LINES
from stage import ARENA, CONFETTI, ITEMS, Stage, clip, ease_in, ease_out, smooth, spring
from theme import BAD, BG, CREAM, EDGE, GOLD, GOOD
from theme import LOW as FADING

WIDTH, HEIGHT = 480, 270
SPEED = 110                    # pixels a second they swim
ARRIVE, STOP, REVEAL = 2.3, 265, 3.7       # when a thing has come up to them, where that is, and when you see what it was
LEADER, ROW = (205, 128), ((0, 0), (-66, 34), (-128, -4), (-180, 40))      # the first fish's mouth, and the others from there
MINE, THEIRS, LINE = 226, 268, 132         # where two face each other
SWIM_ON = 1.0                  # seconds before the end of an event that they go on
LAST = 25                      # seconds it goes on moving once they are home
TALK = 3.4
ART = {"coins": "coins", "food": "food", "jar": "jar", "chest": "chest", "net": "net", "thorns": "thorns", "rest": "rest",
       "trunk": "trunk", "jelly": "jelly", "clam": "clam", "statue": "statue"}
AFLOAT = ("net", "jelly")      # the others lie on the ground
SAYS = {None: ("Are we there yet?", "What was that?", "I like it here.", "Stay close!", "This way!"),
        "Feisty": ("Let them come!", "I go first!"), "Shy": ("It is so big out here...", "Wait for me!"),
        "Zippy": ("Faster, faster!", "Race you!"), "Lazy": ("Can we rest soon?", "Five more minutes..."),
        "Curious": ("Ooh, what is that?", "Did you see that?"), "Greedy": ("I smell food!", "Is it lunch yet?")}

HERE = (("So many reeds...", "The sun is so warm here."), ("These trees are so old...", "Did that root just move?", "It smells of moss."),
        ("Who lived here?", "Look at those pillars!", "Somebody lost a whole temple."), ("It is so dark...", "Stay near the lights!", "I can't see the surface any more."))
REACH = 0, 12, 0, 26           # how far a boss sticks out in front of its mouth: whiskers, a lantern
# what drifts in the water there: colours, the largest size, how fast it sinks (or rises)
MOTES = (("#e9f5cf", "#cfe8c0"), 2, -4), (("#c9963f", "#8f6a2c", "#6d8a3a"), 4, 9), (("#e6fbff", "#bfeef5"), 4, -16), (("#7af0ea", "#3fb8c8", "#b6ffd0"), 3, -3)
MANY = 16


def called(kind):
    return (g.SNACKS.get(kind) or g.TREATS[kind])[0]


def foods(found):
    """What is in there, by name."""
    return ", ".join(f"{n} {called(k).lower()}" for k, n in found.items())


def opened(result):
    """The place they have found the way to."""
    return expedition.LEVELS[result["level"] + 1]["name"] if result["first"] and result["level"] + 1 < len(expedition.LEVELS) else ""


def loot(trip):
    found = sum(trip["food"].values())
    return f"{trip['coins']} coins" + (f", {plural(found, 'piece')} of food" if found else "")


def offer(game, who):
    """What a friendly fish is, and what it asks."""
    asks = ("It asks for nothing." if not who["asks"] else f"It asks {expedition.price(game, who)} coins." if who["asks"] == "coins" else
            f"It asks for a treat ({g.TREATS[expedition.treat(game)][0].lower()})." if expedition.treat(game) else "It asks for a treat, and they have none.")
    return f"{who['name']}, {genes.title(who['genes'])}, grade {contest.grade(who['caps'])}. {asks}"


def told(result):
    """How it went, in a line or two."""
    place = expedition.LEVELS[result["level"]]
    text = f"{'Cleared ' + place['name'] + '!' if result['won'] else 'They had to turn back.'} +{result['coins']} coins" + (", " + foods(result["food"]) if result["food"] else "")
    if result["newcomer"]:
        text += f", and {result['newcomer'].name} came along"
        text += " (the tank is full: it is put away)" if not result["newcomer"].shown else ""
    return text + "." + (" The team is in fish care." if not result["won"] else "") + (f" The way to {expedition.the(opened(result))} is open!" if opened(result) else "")


class Outing(Stage):
    SIZE = WIDTH, HEIGHT

    def __init__(self, app):
        self.trip = app.game.trip
        self.level = level = self.trip["level"]
        super().__init__(app, f"Expedition: {expedition.LEVELS[level]['name']}", f"trip_far_{level}")
        self.win.attributes("-toolwindow", True)
        self.ground = app.picture(ARENA, f"trip_near_{level}.png")
        self.row.pack_configure(fill="x", padx=8)
        self.end, self.result = math.inf, None
        self.team = list(app.game.team)
        self.looks = {}                            # pictures, looked at again now and then: their colours may still be being painted
        self.names = [p.name for p in self.team]
        self.scroll, self.beats, self.told = 0.0, [n * 2.7 for n in range(5)], set()
        self.spots = [[LEADER[0] + x - 260, LEADER[1] + y] for x, y in ROW]
        self.thing, self.pops, self.talk = None, [], (-9.0, 0, "")       # (picture, where in the water); what floats up; who says what, since when
        self.next_talk, self.asked = 6.0, None
        self.open()

    def open(self):
        """In the corner, where it leaves you room to work."""
        self.draw(0.0)
        self.win.update_idletasks()
        x, y = self.app.outing_at or (self.app.right - self.win.winfo_reqwidth() - 30, self.app.bottom - self.win.winfo_reqheight() - 50)
        self.win.geometry(f"+{round(x)}+{round(y)}")
        self.last = time.perf_counter()
        self.win.after(25, self.tick)

    def close(self):
        self.app.outing_at = self.win.winfo_x(), self.win.winfo_y()
        self.win.destroy()

    def step(self, dt):
        if not self.app.game.sandbox:              # your own fish wait while you are there
            super().step(dt)

    def sound(self, name, folder=ARENA):
        if not self.app.focus:
            self.app.play(folder, name)

    def drawn(self, key, pet, stage="adult"):
        made, seen = self.looks.get(key, (None, -9))
        if self.clock - seen >= 1:
            art = self.app.art_for(pet)
            if not made or made[0] != art:
                made = art, self.load(pet, stage, .5)
            self.looks[key] = made, self.clock
        return made[1]

    def once(self, *name):
        if name in self.told:
            return False
        self.told.add(name)
        return True

    # ------------------------------------------------------------ the picture
    def draw(self, dt):
        trip = self.trip
        event = trip["event"] if not self.result else None
        t, n = (event["t"], trip["n"]) if event else (0.0, trip["n"])
        kind = event["kind"] if event else ""
        fight = kind in ("foe", "boss")
        begin = expedition.ARRIVE if fight else ARRIVE
        waiting = kind == "friend" and event["answer"] is None
        going = (not event or kind == "calm" or t < begin or (fight and not event["steps"]) or (t > event["long"] - SWIM_ON and not waiting and any(event["nerve"])))
        self.scroll += SPEED * dt * going
        self.jolt = max(0.0, self.jolt - dt * 26)
        self.shake = min(self.jolt, 9) * math.sin(self.clock * 83), min(self.jolt, 9) * math.cos(self.clock * 71) * .8
        self.tile("far", self.backdrop, self.scroll * .25, 0)
        self.motes()
        self.things(event, t, kind)
        nerve, foe = self.energy(event, t) if fight else (list(trip["nerve"]), None)
        if event and not fight and t >= REVEAL:
            nerve = list(event["nerve"])
        self.swim(event, t, kind, nerve, dt)
        if event and kind in ART and t >= REVEAL and self.once("reveal", n):
            self.reveal(event)
        if fight:
            self.face(event, t, kind, foe, dt)
        elif kind == "friend":
            self.visitor(event, t, dt)
        else:
            self.hide("foe", ("foe", "flare"))
            self.plate(None)
        self.tile("near", self.ground, self.scroll, HEIGHT - self.ground.height() + 14)
        self.drifting(event)
        self.draw_burst()
        self.chatter(event, nerve)
        self.plates(nerve)
        self.chart(n)
        self.float_up()
        self.caption(event, t, kind, begin)
        self.controls(event, t)
        if self.result:
            if self.result["won"]:
                self.rain(dt)
            self.card()

    def tile(self, key, image, at, y):
        wide = image.width()
        x = -(at % wide)
        for k in range(math.ceil(WIDTH / wide) + 1):
            self.put((key, k), x + k * wide + self.shake[0], y + self.shake[1], image)

    def motes(self):
        """Leaves, bubbles or little lights, as they have them there."""
        colours, size, sink = MOTES[self.level]
        for n in range(MANY):
            deep = .5 + n % 4 / 6                          # the near ones go by faster
            x = (n * 97 - self.scroll * deep + 9 * math.sin(self.clock * .8 + n)) % (WIDTH + 20) - 10
            y = (n * 61 + self.clock * sink * deep) % (HEIGHT - 50)
            r = max(1, size * deep / 2)
            self.shape(("mote", n), "oval", x - r, y - r, x + r, y + r * (.6 if sink > 0 else 1), fill=colours[n % len(colours)], outline="")

    def things(self, event, t, kind):
        """What lies in their way: it stays where it is in the water, also once they have gone on."""
        if event and kind in ART and self.once("thing", self.trip["n"]):
            self.thing = self.app.picture(ARENA, f"trip_{ART[kind]}.png"), self.scroll + STOP + SPEED * max(0.0, ARRIVE - t)
            self.high = 62 if kind in AFLOAT else HEIGHT - 42 - self.thing[0].height()
        if self.thing:
            image, at = self.thing
            x = at - self.scroll
            y = self.high + (3 * math.sin(self.clock * 2) if self.high < 100 else 0)
            if x < -image.width():
                self.thing = None
            else:
                self.put("thing", x + self.shake[0], y, image)
                return
        self.hide("thing")

    def drifting(self, event):
        """Small coins coming by: whoever swims in front takes them."""
        due = [] if event or self.result else expedition.drifts(self.trip)
        for k in range(2):
            left = due[k] - self.trip["clock"] if k < len(due) else -1
            if 0 < left < 3:
                image = self.app.picture(ITEMS, f"coin_bronze_{int(self.clock * 8) % 4}.png")
                self.put(("drift", k), self.spots[0][0] + left * SPEED - image.width() / 2, self.spots[0][1] - image.height() / 2, image)
            else:
                self.hide(("drift", k))

    def caught(self):
        x, y = self.spots[0]
        self.pops.append((self.clock, x, y - 22, f"+{expedition.drift(self.trip)}", GOLD))
        self.spray(x, y, 6, ("#ffe08a", "#ffffff"), 110, .4)
        self.sound("snd_coin_1", ITEMS)

    # ------------------------------------------------------------ the team
    def order(self, nerve):
        """Who swims where: those with something left in front."""
        return sorted(range(len(nerve)), key=lambda i: nerve[i] <= 0)

    def swim(self, event, t, kind, nerve, dt):
        fight = kind in ("foe", "boss")
        for place, i in enumerate(self.order(nerve)):
            x, y = LEADER[0] + ROW[place][0], LEADER[1] + ROW[place][1]
            if fight:
                x, y = x - 30, y + (26 if place else 0)
            elif kind in ART and i == event.get("by") and ARRIVE + .2 < t < event["long"] - SWIM_ON:
                x, y = STOP + 6, 62 + 44 if kind in AFLOAT else 176
            elif kind == "rest" and ARRIVE < t < event["long"] - SWIM_ON:
                x, y = STOP + 50 - 62 * place, 170 + 8 * (place % 2)
            if fight and not event["steps"] and t > expedition.ARRIVE:      # the way round
                y -= 62
            if nerve[i] <= 0:
                y += 30
            extra = flare = 0
            if fight and event["steps"]:
                active, extra, flare = self.lunge(event, t, 0)
                if i == active and nerve[i] > 0 and t > 1.2:
                    x, y = MINE, LINE
                else:
                    extra = flare = 0
            self.glide(i, x, y, dt)
            self.beats[i] += dt * (7 if nerve[i] <= 0 else 20 if not event else 13)
            at = self.spots[i]
            self.fish(("mine", i), self.drawn(i, self.team[i]), at[0] + extra, at[1] + 4 * math.sin(self.clock * 2.4 + i * 2), 1, self.beats[i], flare=bool(flare))
        if self.trip["joined"] and not (kind == "friend"):
            self.follow(len(nerve), dt)
        elif kind != "friend":
            self.hide("friend", ("friend", "flare"))

    def glide(self, i, x, y, dt):
        at, near = self.spots[i], 1 - .04 ** dt
        at[0] += (x - at[0]) * near
        at[1] += (y - at[1]) * near

    def newcomer(self):
        """Pictures of the friendly fish."""
        who = self.trip["joined"] or self.trip["event"]["who"]
        return self.drawn("friend", expedition_pet(who), "adult" if who["grown"] else "juvenile")

    def follow(self, place, dt):
        self.glide(3, LEADER[0] + ROW[place][0], LEADER[1] + ROW[place][1], dt)
        self.beats[3] += dt * 18
        self.fish("friend", self.newcomer(), *self.spots[3], 1, self.beats[3])

    def visitor(self, event, t, dt):
        """The friendly fish comes up, waits for your answer, and comes along or goes."""
        self.beats[3] += dt * 12
        since = t - (event["long"] - expedition.GOODBYE)
        if event["answer"] is None or since < 0:
            x = 300 + 260 * (1 - ease_out(t / ARRIVE))
            self.spots[3] = [x, 128 + 6 * math.sin(self.clock * 2)]
            self.fish("friend", self.newcomer(), *self.spots[3], -1, self.beats[3])
        elif event["answer"]:
            if self.once("welcome"):
                self.spray(300, 120, 26, CONFETTI, 260, .9)
                self.sound("snd_love", ITEMS)
            self.follow(len(self.team), dt)
        else:
            self.spots[3][0] += dt * (40 + 200 * since)
            self.fish("friend", self.newcomer(), *self.spots[3], 1, self.beats[3])

    def reveal(self, event):
        """Now you see what it was."""
        at = self.spots[event.get("by", 0)]
        if event["coins"] or event["food"]:
            self.spray(STOP + 25, 190, 20, ("#ffe08a", "#ffffff", "#ffb04a"), 220, .7)
            self.sound("snd_coin_3" if event["coins"] else "snd_treasure", ITEMS)
            self.pops.append((self.clock, STOP + 25, 168, f"+{event['coins']}" if event["coins"] else "+1 food", GOLD))
            self.react(event.get("by", 0), ("Shiny!", "We are rich!", "Look what I found!") if event["coins"] else ("Yum!", "Snack time!", "That smells good!"))
        for i, (old, new) in enumerate(zip(self.trip["nerve"], event["nerve"])):
            if old != new:
                x, y = self.spots[i]
                self.pops.append((self.clock, x - 20, y + 44, f"{new - old:+d}", "#8fe388" if new > old else "#ff8a7a"))
                if new < old:
                    self.jolt = 6
                    self.sound("hit")
                    self.react(i, ("Ouch!", "Hey!", "That hurt!"))
        if event["kind"] == "net" and event["nerve"] == self.trip["nerve"]:
            self.spray(*at, 10, ("#ffffff", "#bfeaff"), 160, .5)
            self.react(event["by"], ("Too slow for me!", "Easy."))
        elif event["kind"] == "rest":
            self.react(0, ("Ahh...", "Five more minutes?"))

    # ------------------------------------------------------------ a fight
    def at_blow(self, event, t):
        """(which exchange, how far into it: 0 to 1)"""
        n = (t - expedition.ARRIVE) / expedition.BLOW
        return min(max(int(n), 0), len(event["steps"]) - 1), n - int(n) if 0 <= n < len(event["steps"]) else (0.0 if n < 0 else 1.0)

    def energy(self, event, t):
        """(what each of yours has left, and the other) as far as you have seen."""
        left, foe = list(self.trip["nerve"]), expedition.BOSS_NERVE if event["kind"] == "boss" else expedition.FOE_NERVE
        if event["steps"] and t >= expedition.ARRIVE:
            n, p = self.at_blow(event, t)
            for i, mine, theirs, _ in event["steps"][:n + (p >= .5)]:
                left[i], foe = mine, theirs
        return left, foe

    def lunge(self, event, t, side):
        """(who of yours faces it, how far this side is from its place, whether it flares)"""
        n, p = self.at_blow(event, t)
        i, _, _, hit = event["steps"][n]
        way = 1 if side == 0 else -1
        if t < expedition.ARRIVE or p >= 1:
            return i, 0.0, t > 1.5 and p < 1
        if hit == (side == 0):
            far = -18 * smooth(p / .3) if p < .3 else -18 + 42 * ease_in((p - .3) / .2) if p < .5 else 24 * (1 - smooth((p - .5) / .5))
        else:
            far = -34 * math.sin(math.pi * clip((p - .5) / .5)) if p > .5 else 0
        return i, way * far, True

    def face(self, event, t, kind, left, dt):
        """Whoever bars the way."""
        who, n = event["who"], self.trip["n"]
        begin, over = expedition.ARRIVE, expedition.ARRIVE + expedition.BLOW * len(event["steps"])
        if kind == "boss":
            self.entrance(t, who["name"])
        x, y, flare = THEIRS - (REACH[self.level] if kind == "boss" else 0) + 300 * (1 - ease_out(t / 1.7)), LINE + 4 * math.sin(self.clock * 2.1), False
        gone, way = 0.0, -1
        if event["steps"]:
            _, off, flare = self.lunge(event, t, 1)
            x += off
            k, p = self.at_blow(event, t)
            if t >= begin and p >= .5 and self.once("blow", n, k):
                self.blow(event, k)
            if t > over and left <= 0:
                gone, way, flare = t - over, 1, False
                x += 40 * gone + 190 * gone ** 2
        elif t > begin:                                   # they go round it
            x -= (t - begin) * SPEED
        self.beats[4] += dt * (26 if gone else 11)
        if kind == "boss":
            image = self.app.picture(ARENA, f"trip_boss_{self.trip['level']}_{int(self.beats[4] / 2) % 8}.png")
            if way > 0:
                image = self.turned(int(self.beats[4] / 2) % 8, image)
            self.hide(("foe", "flare"))
            self.put("foe", x + self.shake[0], y - image.height() / 2 + self.shake[1], image)
        else:
            self.fish("foe", self.drawn(("foe", n), expedition_pet(who)), x, y, way, self.beats[4], flare=flare)
        self.plate(who["name"], left, expedition.BOSS_NERVE if kind == "boss" else expedition.FOE_NERVE, 1 - ease_out((t - .6) / .5))

    def entrance(self, t, name):
        """The boss gets its name across the picture."""
        if t > .3 and self.once("entrance"):
            self.sound("drums")
            self.jolt = 9
        p = ease_out((t - .3) / .35) - ease_in((t - 1.9) / .35)
        half = 24 * clip(p)
        y = 196
        self.shape("ribbon", "rectangle", *((0, y - half, WIDTH, y + half) if half > 1 else (-9, -9, -9, -9)), fill="#7d1f2f", outline="#17122a", width=2)
        self.words("boss", WIDTH / 2 + 260 * (1 - clip(p)) * (1 if t < 1 else -1) if half > 1 else -900, y, name.upper() + "!", 26, "#ffe08a")
        self.lift("ribbon", "boss")

    def turned(self, n, image):
        cache = self.__dict__.setdefault("flipped", {})
        if n not in cache:
            cache[n] = self.app.mirrored(image)
        return cache[n]

    def blow(self, event, n):
        i, mine, theirs, hit = event["steps"][n]
        before = [(a, b) for j, a, b, _ in event["steps"][:n] if j == i][-1:] or [(self.trip["nerve"][i], None)]
        full = expedition.BOSS_NERVE if event["kind"] == "boss" else expedition.FOE_NERVE
        harm = ((event["steps"][n - 1][2] if n else full) - theirs) if hit else before[0][0] - mine
        last = n == len(event["steps"]) - 1
        x = (MINE + THEIRS) / 2
        self.jolt = 9 if last else 5
        self.burst = (1 if last else 0, self.t, x, LINE)
        self.spray(x, LINE, 20 if last else 10, ("#ffffff", "#ffe08a", "#ffb04a"), 280, .5, aim=0 if hit else math.pi, wide=2.0)
        self.pops.append((self.clock, x + (44 if hit else -70) + 26 * (n % 2), LINE - 26 + 10 * (n % 2), f"-{harm}", "#ffd257" if hit else "#ff8a7a"))
        if not mine:
            after = [j for j, *_ in event["steps"][n + 1:] if j != i][:1]
            self.react(after[0], ("My turn!", "I'll take over!", "Rest. I've got this.")) if after else self.react(i, ("I can't any more...",))
        elif last:
            self.react(i, ("Ha!", "And stay away!", "We did it!"))
        self.sound("last_hit" if last else "hit")

    # ------------------------------------------------------------ words and bars
    def bar(self, key, x, y, wide, share):
        self.shape((key, "groove"), "rectangle", x - 1, y - 1, x + wide + 1, y + 6, fill=EDGE, outline="#17122a")
        self.shape((key, "left"), "rectangle", x, y, x + wide * clip(share), y + 5, fill=GOOD if share > .5 else FADING if share > .25 else BAD, outline="")
        self.lift((key, "groove"), (key, "left"))

    def plates(self, nerve):
        self.shape("board", "rectangle", 4, 4, 182, 5 + 19 * len(nerve), fill="#231d38", outline="#17122a")
        self.lift("board")
        for i, left in enumerate(nerve):
            y = 14 + i * 19
            self.words(("name", i), 10, y, self.names[i][:14], 12, CREAM if left > 0 else "#b9b2c8", "w")
            self.bar(("energy", i), 112, y - 2, 64, left / expedition.ENERGY)
            self.lift(("name", i))

    def plate(self, name, left=0, full=1, hidden=0.0):
        """The other one's."""
        x = WIDTH - 170 + 220 * hidden if name else 900
        self.shape("board2", "rectangle", x - 6, 31, x + 164, 62, fill="#231d38", outline="#17122a")
        self.lift("board2")
        self.words("other", x, 42, name or "", 13, "#ff9a8a", "w")
        self.bar("other", x, 52, 158, left / full)
        self.lift("other")

    def chart(self, n):
        """How far they are: a dot for each event, and the last one is the boss."""
        x0, wide = WIDTH - 190, 176
        self.shape("line", "line", x0, 18, x0 + wide, 18, fill="#17122a", width=3)
        count = len(self.trip["plan"])
        here = n + (self.trip["clock"] / expedition.SWIM - 1 if not self.trip["event"] else 0)
        for k in range(count):
            x, r = x0 + wide * k / (count - 1), 6 if k == count - 1 else 3
            done = k < n or (self.result and self.result["won"])
            self.shape(("dot", k), "oval", x - r, 18 - r, x + r, 18 + r, fill=GOLD if done else "#8a2f3c" if k == count - 1 else EDGE, outline="#17122a")
            self.lift(("dot", k))
        x = x0 + wide * max(0.0, here) / (count - 1)
        self.shape("here", "polygon", x - 5, 4, x + 5, 4, x, 11, fill=CREAM, outline="#17122a")
        self.lift("here")

    def float_up(self):
        self.pops = [p for p in self.pops if self.clock - p[0] < 1.1][-6:]
        for k in range(6):
            if k < len(self.pops):
                since, x, y, text, colour = self.pops[k]
                age = self.clock - since
                self.words(("pop", k), x, y - 30 * ease_out(age), text, 18 * spring(age / .2), colour)
                self.lift(("pop", k))
            else:
                self.words(("pop", k), -900, 0, "", 12)

    def react(self, i, lines):
        self.talk = self.clock, i, random.choice(lines)

    def chatter(self, event, nerve):
        """Now and then one of them says something."""
        awake = [i for i, left in enumerate(nerve) if left > 0]
        if self.clock > self.next_talk and not event and not self.result and awake:
            i = random.choice(awake)
            self.talk = self.clock, i, random.choice(SAYS[None] + HERE[self.level] * 2 + SAYS.get(self.team[i].nature, ()) * 2)
            self.next_talk = self.clock + random.uniform(8, 15)
        since, i, text = self.talk
        if self.clock - since < (TALK if not event else 1.6) and not self.result:
            x, y = self.spots[i]
            self.bubble(max(70, x - 30), y - 54, text)
        else:
            self.bubble(-900, 0, "")

    def bubble(self, x, y, text):
        item = self.shape("talk", "text", x, y, text=text, font=SMALL, fill=INK)
        x0, y0, x1, y1 = self.canvas.bbox(item) or (x, y, x, y)
        self.shape("bubble", "rectangle", x0 - 6, y0 - 2, x1 + 6, y1 + 2, fill="#fff8e6", outline="#17122a")
        self.lift("bubble", "talk")

    def caption(self, event, t, kind, begin):
        if self.result or not event:
            text, colour = "", CREAM
        else:
            fight = kind in ("foe", "boss")
            after = begin + expedition.BLOW * len(event["steps"]) + .2 if fight else event["long"] - expedition.GOODBYE if kind == "friend" else REVEAL
            shown = event["after"] and t >= after and not (kind == "friend" and event["answer"] is None)
            text, colour = (event["after"], GOLD) if shown else (event["text"], CREAM) if t > (2.4 if kind == "boss" else .4) else ("", CREAM)
        self.words("caption", WIDTH / 2 if text else -900, HEIGHT - 19, text, 14, colour)
        x0, y0, x1, y1 = self.canvas.bbox(self.items[("caption", "")]) or (-900, 0, -900, 0)
        self.shape("band", "rectangle", x0 - 10, y0 - 3, x1 + 10, y1 + 3, fill="#231d38", outline="#17122a")          # no wider than it has to be
        self.lift("band", "caption")

    def card(self):
        """What they bring home."""
        r = self.result
        since = self.t - self.came
        p = ease_out((since - .3) / .4)
        rows = [(f"{round(r['coins'] * ease_out((since - .8) / 1.2))} coins", GOLD)]
        rows += [(f"{n} x {(g.SNACKS.get(k) or g.TREATS[k])[0]}", CREAM) for k, n in list(r["food"].items())[:4]]
        if r["newcomer"]:
            rows.append((f"{r['newcomer'].name} came along" + ("" if r["newcomer"].shown else " (put away, tank full)"), "#8fe388"))
        if r["won"] and r["fallen"]:
            rows.append((f"Worn out: {' and '.join(p.name for p in r['fallen'])}", "#b9b2c8"))
        if not r["won"]:
            rows.append(("The team rests in fish care", "#ff9a8a"))
        if opened(r):
            rows.append((f"Found the way to {expedition.the(opened(r))}!", GOLD))
        elif r["first"]:
            rows.append(("You have explored every place!", GOLD))
        half, x = (44 + 19 * len(rows)) / 2, WIDTH / 2
        for n, (text, colour) in enumerate(rows):
            self.words(("row", n), -900, 0, text, 13, colour)
        wide = max(150, *(self.fonts[13].measure(text) / 2 + 14 for text, _ in rows))
        y = HEIGHT / 2 + 10 + 260 * (1 - p)
        self.shape("card", "rectangle", x - wide, y - half, x + wide, y + half, fill="#231d38", outline="#c9a14a", width=2)
        self.lift("card")
        self.words("title", x, y - half + 19, expedition.LEVELS[self.level]["name"] + (" cleared!" if r["won"] else ": beaten"), 19, GOLD if r["won"] else CREAM)
        self.lift("title")
        for n, (text, colour) in enumerate(rows):
            self.words(("row", n), x, y - half + 44 + 19 * n, text, 13, colour)
            self.lift(("row", n))

    # ------------------------------------------------------------ under the picture
    def controls(self, event, t):
        """What they carry, or the question.  Built anew only when it says something else."""
        ask = event and event["kind"] == "friend" and event["answer"] is None
        if self.result:
            state = "home"
        elif ask:
            left = max(0, math.ceil((expedition.QUIET_ASK if self.app.focus else expedition.ASK) - t))
            state = "ask", offer(self.app.game, event["who"]), expedition.can_pay(self.app.game, event["who"]), left
        else:
            state = "loot", loot(self.trip)
        if state == self.asked:
            return
        before, self.asked = self.asked, state
        if ask and before and before[:3] == state[:3]:
            self.clock_label.config(text=f"{state[3]} s")
            return
        clear(self.row)
        text = dict(bg=BG, fg=CREAM, font=SMALL, anchor="w", justify="left", wraplength=250 if ask else 360)
        if ask:
            self.clock_label = tk.Label(self.row, text=f"{state[3]} s", bg=BG, fg=GOLD, font=BOLD, width=5)
            button(self.row, "Let it go", lambda: self.app.answer_trip(False), gold=False).pack(side="right", padx=(4, 0))
            button(self.row, "Take it along", lambda: self.app.answer_trip(True), state[2]).pack(side="right")
            self.clock_label.pack(side="right")
            tk.Label(self.row, text=state[1], **text).pack(side="left", fill="x")
        elif self.result:
            button(self.row, "Close", self.close).pack(side="right")
            tk.Label(self.row, text="They are home. This place can be explored again tomorrow.", **text).pack(side="left")
        else:
            button(self.row, "Hide", self.close, gold=False).pack(side="right")
            tk.Label(self.row, text="Found so far: " + state[1], **text).pack(side="left")

    def home(self, result):
        """They are back: say how it went, then stand still after a while."""
        self.result, self.done, self.came = result, True, self.t
        self.trip["event"] = None
        self.end = self.t + LAST
        self.sound("win" if result["won"] else "slump")
        self.draw(0.0)


def expedition_pet(who):
    return g.Pet(genes.type_of(who["genes"]), who["name"], genome=who["genes"])


# ------------------------------------------------------------ its page
class Expedition:
    """On the left the trip: where to, who goes, what they carry.  On the right what there is to choose from."""
    HELP = ("Up to three fish explore for about 8 minutes and find coins, food and sometimes a friend. Beat the boss to find the way to the next place. "
            "If all of them give up you keep what they found, but they need fish care. Each place can be explored once a day (\u2713: done today).")

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.about = tk.Frame(parent, bg=PAPER)
        self.about.pack(fill="both", expand=True)
        self.tabs = tk.Frame(menu.right, bg=PAPER)
        self.tabs.pack(fill="x")
        self.area, self.canvas, self.body = scroller(menu.right)
        self.area.pack(fill="both", expand=True)
        game, now = self.app.game, time.time()
        fresh = [n for n in range(expedition.open_to(game) + 1) if not expedition.explored(game, n, now)]
        self.level, self.shown = fresh[-1] if fresh else expedition.open_to(game), None            # the furthest one that is still to do today
        self.team, self.pack, self.tab, self.feeding, self.help = [], {}, "fish", None, None
        self.refresh()

    def stock(self):
        return {**self.app.game.snacks, **self.app.game.food}

    def refresh(self):
        game, now = self.app.game, time.time()
        trip = game.trip
        if trip:
            event = trip["event"]
            ask = event and event["kind"] == "friend" and event["answer"] is None and event
            self.level = trip["level"]
            state = ("out", trip["n"], tuple(trip["nerve"]), trip["coins"], sum(trip["food"].values()), tuple(trip["news"]), self.app.watching_trip(), game.trip_rule,
                     ask and (offer(game, ask["who"]), expedition.can_pay(game, ask["who"])))
        else:
            self.team = [p for p in self.team if p in game.own and not expedition.why_not(game, p, now)]
            stock = self.stock()
            self.pack = {k: min(n, stock.get(k, 0)) for k, n in self.pack.items() if stock.get(k)}
            state = (self.level, game.trip_rank, game.trip_rule, contest.today(now), tuple(game.trip_days.items()), tuple(id(p) for p in self.team), tuple(self.pack.items()), tuple(sorted(stock.items())), self.app.tripped,
                     self.tab, id(self.feeding), expedition.why_not_start(game, self.team, self.level, now),
                     tuple((id(p), p.name, tuple(contest.fit(p).values()), arena.stamina_text(game, p, now), expedition.why_not(game, p, now),
                            str(self.menu.thumb(p, 90, 50))) for p in game.own))
        if state == self.shown:
            return
        same = self.shown and state[0] != "out" != self.shown[0] and self.shown[9] == self.tab
        at = self.canvas.canvasy(0) if same else 0
        self.shown = state
        for part in (self.about, self.tabs, self.body):
            clear(part)
        self.help = None
        self.place(now)
        self.out(trip, ask) if trip else self.choose(now)
        self.body.update_idletasks()
        self.canvas.fit()
        self.canvas.yview_moveto(at / max(1, self.body.winfo_reqheight()))             # where you were in the list

    def note(self, parent, text, fg=SOFT, font=SMALL, **kw):
        label(parent, text, fg=fg, font=font, anchor="w", justify="left", wraplength=430).pack(fill="x", **kw)

    def head(self, text, note="", pady=0):
        """A heading with its note beside it.  The row, for a button at its end."""
        row = tk.Frame(self.about, bg=PAPER)
        row.pack(fill="x", pady=pady)
        label(row, text, fg=SEA, font=HEAD, pady=0).pack(side="left")
        label(row, note, fg=SOFT, font=SMALL).pack(side="left", padx=(8, 0), pady=(4, 0))
        return row

    # ------------------------------------------------------------ on the left: the trip
    def place(self, now):
        game = self.app.game
        place = expedition.LEVELS[self.level]
        places = tk.Frame(self.about, bg=PAPER)
        places.pack(anchor="w")
        for n, level in enumerate(expedition.LEVELS):
            known = n <= expedition.open_to(game)
            text = (level["name"].removeprefix("The ") + (" \u2713" if expedition.explored(game, n, now) else "")) if known else "?  ?  ?"
            Press(places, text, lambda k=n: self.go(k), known and (not game.trip or n == self.level), kind="sea" if n == self.level else "plain").pack(side="left", padx=(0, 2))        # all four, ticked, just fit
        snapshot(self.app, self.about, arena.art(self.app, f"trip_far_{self.level}"), 420, 84, (0, 90))
        Press(self.head(place["name"], f"Fish around {place['usual']}. Boss: {place['boss']}"), "?", self.explain, kind="plain").pack(side="right", padx=(0, 20))
        if game.trip:
            self.rules()
            return
        row = self.head("Team", "Number 1 faces trouble first", (4, 2))
        if not self.team and any(p in game.own and not expedition.why_not(game, p, now) for p in self.app.last_team):
            Press(row, "Same team", self.again, kind="plain").pack(side="right", padx=(0, 20))
        row = self.slots()
        for n in range(expedition.TEAM):
            if n < len(self.team):
                pet = self.team[n]
                box = self.slot(row, n, 66, lambda p=pet: self.pick(p))
                label(box, pet.name, font=BOLD, pady=0).pack(side="bottom")
                tk.Label(box, image=self.menu.thumb(pet, 90, 40) or "", bg=CARD, bd=0).pack(expand=True)
                tk.Label(box, text=n + 1, bg=SEA, fg="#ffffff", font=BOLD, bd=0, padx=5, pady=0).place(x=4, y=4)
            else:
                self.slot(row, n, 66, lambda: self.turn("fish"), "Add a fish")
        self.head("Food", "What is left comes back", (6, 2))
        row, packed = self.slots(), [k for k, n in self.pack.items() for _ in range(n)]
        for n in range(expedition.PACK):
            if n < len(packed):
                box = self.slot(row, n, 42, lambda k=packed[n]: self.take(k, -1))
                tk.Label(box, image=self.food_art(packed[n]) or "", bg=CARD, bd=0).pack(side="left", padx=(6, 4))
                label(box, called(packed[n]), font=BOLD, justify="left", wraplength=84, pady=0).pack(side="left")
            else:
                self.slot(row, n, 42, lambda: self.turn("food"), "Add food")
        self.rules()
        why = expedition.why_not_start(game, self.team, self.level, now)
        sure, text = expedition.chances(self.team, self.level) if self.team and not why else (2, why[0].upper() + why[1:] + "." if why else "")
        if not why and len(self.team) < expedition.TEAM:
            text += f" There is room for {expedition.TEAM - len(self.team)} more."
        self.note(self.about, text, (FINE, FINE, AMBER, BAD_INK)[sure], BOLD, pady=(8, 4))
        Press(self.about, f"Set off\n{expedition.STAMINA} stamina each", self.start, not why).pack(fill="x", padx=(0, 20))

    def rules(self):
        row = tk.Frame(self.about, bg=PAPER)
        row.pack(fill="x", pady=(10, 0))
        label(row, "If a fish wants to join:", font=BOLD).pack(side="left", padx=(0, 8))
        for key, text in expedition.RULES.items():
            Press(row, text, lambda k=key: self.rule(k), kind="sea" if self.app.game.trip_rule == key else "plain").pack(side="left", padx=(0, 4))

    def slots(self):
        row = tk.Frame(self.about, bg=PAPER)
        row.pack(fill="x", padx=(0, 20))
        row.columnconfigure((0, 1, 2), weight=1, uniform="slot")
        return row

    def slot(self, row, n, high, command, empty=""):
        """One of three places.  Click a full one to empty it, an empty one to see what could go there."""
        box = tk.Frame(row, bg=PAPER if empty else CARD, height=high, highlightthickness=1, highlightbackground=LINES if empty else EDGES, cursor="hand2")
        box.grid(row=0, column=n, sticky="ew", padx=(0, 0 if n == 2 else 6))
        box.pack_propagate(False)
        if empty:
            label(box, empty, fg=SOFT, font=SMALL).pack(expand=True)
        else:
            label(box, "\u00d7", fg=SOFT, font=BOLD, pady=0, bd=0).place(relx=1, x=-4, y=0, anchor="ne")

        def bind():                              # once everything is in it
            if box.winfo_exists():
                for w in (box, *box.winfo_children()):
                    w.bind("<Button-1>", lambda e: (Press.click(), command()))
        box.after_idle(bind)
        return box

    def explain(self):
        if self.help:
            self.help.destroy()
            self.help = None
            return
        self.help = tk.Label(self.about, text=self.HELP, bg=CARD, fg=INK, font=SMALL, justify="left", anchor="w", wraplength=410, padx=12, pady=10,
                             highlightthickness=1, highlightbackground=EDGES, cursor="hand2")
        self.help.bind("<Button-1>", lambda e: self.explain())
        self.help.place(x=0, y=34, width=452)
        self.help.lift()

    def food_art(self, kind):
        file = self.menu.item_file
        return self.menu.fit(("pack", kind), file(kind + "_shop"), 34, 34) or self.menu.fit(("pack", kind), file(kind), 34, 34)

    # ------------------------------------------------------------ on the right: what there is
    def choose(self, now):
        self.tabs.pack(fill="x", before=self.area)
        for key, text in (("fish", f"Fish  {len(self.team)}/{expedition.TEAM}"), ("food", f"Food  {sum(self.pack.values())}/{expedition.PACK}")):
            Press(self.tabs, text, lambda k=key: self.turn(k), kind="sea" if key == self.tab else "plain").pack(side="left", padx=(0, 4), pady=(0, 6))
        self.fishes(now) if self.tab == "fish" else self.foods()

    def fishes(self, now):
        game = self.app.game
        if self.app.tripped and not self.team:
            self.note(self.body, self.app.tripped, AMBER, BOLD, pady=(0, 6))
        reason = lambda p: expedition.why_not(game, p, now)
        rows = arena.fit_to_go(sorted((p for p in game.own if p.stage == "adult"), key=lambda p: -sum(contest.fit(p).values())), reason)
        for pet, why in rows:
            box = arena.card(self.body)
            if pet in self.team:
                box.outer.config(bg=SEA)
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x")
            picture = tk.Frame(row, bg=CARD, width=90, height=50)
            picture.pack(side="left", padx=(0, 10))
            picture.pack_propagate(False)
            tk.Label(picture, image=self.menu.thumb(pet, 90, 50) or "", bg=CARD, bd=0).pack(expand=True)
            top = tk.Frame(row, bg=CARD)
            top.pack(fill="x")
            if pet in self.team:
                Press(top, "Remove", lambda p=pet: self.pick(p), kind="plain").pack(side="right")
            elif why and game.snacks and game.can_snack(pet, now):
                Press(top, "Feed", lambda p=pet: self.feed(p), kind="plain").pack(side="right")
            else:
                Press(top, "Add", lambda p=pet: self.pick(p), not why and len(self.team) < expedition.TEAM, kind="sea").pack(side="right")
            label(top, f"{pet.name} {pet.sign}", font=BOLD, pady=0).pack(side="left")
            if pet in self.team:
                tk.Label(top, text=self.team.index(pet) + 1, bg=SEA, fg="#ffffff", font=BOLD, bd=0, padx=5, pady=0).pack(side="left", padx=6)
            label(row, arena.stats_text(pet).replace("   ", "  "), font=SMALL, anchor="w", justify="left", wraplength=310, pady=0).pack(fill="x")
            label(row, f"Stamina {int(contest.stamina(pet, now))}/{contest.max_stamina(pet)}: {why}" if why else arena.stamina_text(game, pet, now), fg=LOW if why else SOFT,
                  font=SMALL, anchor="w", justify="left", wraplength=310, pady=0).pack(fill="x")
            if why and pet is self.feeding:
                arena.snack_row(self.app, box, pet, now, self.refresh)
        arena.left_out(self, rows, reason, "Only adult fish can go. Keep feeding!")

    def foods(self):
        stock = self.stock()
        if not stock:
            self.note(self.body, "You have no food. With some from the shop to take along they would get further.")
        for kinds, title in ((g.SNACKS, "Wakes up a tired fish"), (g.TREATS, "May win over a friendly fish")):
            kinds = [k for k in kinds if stock.get(k)]
            if not kinds:
                continue
            self.menu.heading(self.body, title)
            grid = tk.Frame(self.body, bg=PAPER)
            grid.pack(fill="x", pady=(2, 10), padx=(0, 6))
            grid.columnconfigure((0, 1), weight=1, uniform="food")
            for n, kind in enumerate(kinds):
                have = self.pack.get(kind, 0)
                box = paper.card(grid, padx=6, pady=5)
                box.outer.grid(row=n // 2, column=n % 2, sticky="nsew", padx=(0, 4), pady=(0, 4))
                if have:
                    box.outer.config(bg=SEA)
                picture = tk.Frame(box, bg=CARD, width=34, height=36)
                picture.pack(side="left", padx=(0, 6))
                picture.pack_propagate(False)
                tk.Label(picture, image=self.food_art(kind) or "", bg=CARD, bd=0).pack(expand=True)
                Press(box, "Pack", lambda k=kind: self.take(k), have < stock[kind] and sum(self.pack.values()) < expedition.PACK, kind="plain").pack(side="right")
                label(box, called(kind), font=BOLD, anchor="w", pady=0, justify="left", wraplength=98).pack(fill="x")
                label(box, (f"{have} packed, " if have else "") + f"{stock[kind] - have} left", fg=SOFT, font=SMALL, anchor="w", pady=0).pack(fill="x")

    # ------------------------------------------------------------ what you do
    def turn(self, tab):
        self.tab = tab
        self.refresh()

    def go(self, level):
        self.level = level
        self.refresh()

    def feed(self, pet):
        self.feeding = None if self.feeding is pet else pet
        self.refresh()

    def again(self):
        """Those who went last time, as far as they can go again."""
        self.team = [p for p in self.app.last_team if p in self.app.game.own and not expedition.why_not(self.app.game, p, time.time())]
        self.refresh()

    def rule(self, key):
        self.app.game.trip_rule = key
        self.app.persist()
        self.refresh()

    def pick(self, pet):
        self.team.remove(pet) if pet in self.team else self.team.append(pet)
        self.refresh()

    def take(self, kind, by=1):
        """One more of it, or one less."""
        have = self.pack.get(kind, 0) + by
        if by < 0 or have <= self.stock().get(kind, 0) and sum(self.pack.values()) < expedition.PACK:
            self.pack[kind] = have
            if not have:
                del self.pack[kind]
        self.refresh()

    def start(self):
        if self.app.set_off(self.team, self.level, self.pack):
            self.team, self.pack = [], {}
        self.refresh()

    def out(self, trip, ask):
        self.tabs.pack_forget()
        game = self.app.game
        self.menu.heading(self.body, "They are out", f"{trip['n']} of {len(trip['plan'])} adventures behind them. Found so far: {loot(trip)}.")
        if not self.app.watching_trip():
            button(self.body, "Watch them", self.app.watch_trip).pack(anchor="w", pady=4)
        if ask:
            self.note(self.body, offer(game, ask["who"]), INK, BOLD, pady=(6, 2))
            row = tk.Frame(self.body, bg=PAPER)
            row.pack(fill="x", pady=(0, 6))
            button(row, "Take it along", lambda: self.app.answer_trip(True), expedition.can_pay(game, ask["who"])).pack(side="left", padx=(0, 4))
            button(row, "Let it go", lambda: self.app.answer_trip(False), gold=False).pack(side="left")
        for pet, left in zip(game.team, trip["nerve"]):
            self.note(self.body, f"{pet.name}:  " + (f"{left}% energy" if left else "worn out"), SEA if left > 45 else LOW, BOLD)
        for text in reversed(trip["news"]):
            self.note(self.body, text)

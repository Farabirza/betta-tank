"""One swimming fish: its pictures, how it moves and what it does.  Stats live in game.Pet."""
import math
import os
import random
import time
import tkinter as tk
from fractions import Fraction

import decor
import game as g
import genes
import pairs
import petting
import social
import win
from sprite import Sprite

GIANT = {0.5: 0.75, 0.75: 1.0, 1.0: 1.5, 1.25: 1.75, 1.5: 2.0}   # a giant's size at each setting
NEST_VISITS = 0.15         # share of a fed adult's new goals that are a trip to its bubble nest
NEST_PUFFS = 5             # bubbles added per visit, one every NEST_GAP seconds
NEST_GAP = 0.8
BOND_VISITS = 0.25         # extra share of a bonded fish's swims that visit your cursor

# Flaring at the cursor: one small picture of the open gills laid over the swimming frames.
FLARE_WAIT, FLARE_TIME, FLARE_REST = 0.5, 3.0, 12.0      # seconds: stare, flare, then calm down
FACE_OFF_TIME, FACE_OFF_REST = 4.0, 300.0                 # two fish flaring at each other
FACING = ("woo", "chase", "flare", "look")          # modes that choose which way to face
FAST = ("chase", "flare", "enter")           # modes that beat their fins quickly


def load_frames(root, folder, mouth, size, flare=None, ahead=False):
    """(frames by animation and facing, half size, mouth position) at `size` times the art.
    ahead: only what it takes to swim to the right."""
    ratio = Fraction(size).limit_denominator(8)

    def load(name):
        image = tk.PhotoImage(file=os.path.join(folder, name))
        # Tk only scales by whole numbers: enlarge first, then drop pixels
        if ratio.numerator > 1:
            image = image.zoom(ratio.numerator)
        if ratio.denominator > 1:
            image = image.subsample(ratio.denominator)
        return image

    def mirrored(image):
        flipped = tk.PhotoImage(width=image.width(), height=image.height())
        root.tk.call(flipped, "copy", image, "-subsample", -1, 1)
        return flipped

    frames = {}
    for anim, count in (("swim", 16), ("turn", 2), ("sick", 2))[:1 if ahead else 3]:
        right = [load(f"{anim}_{i}.png") for i in range(count)]
        frames[anim] = {1: right, -1: [] if ahead else [mirrored(i) for i in right]}
    if flare and not ahead:                                  # the open-gill head and its corner, each way
        head, x, y = load("flare.png"), int(flare[0] * ratio), int(flare[1] * ratio)
        frames["flare"] = {1: (head, x, y),
                           -1: (mirrored(head), right[0].width() - x - head.width(), y)}
    half = right[0].width() / 2, right[0].height() / 2
    return frames, half, (mouth[0] * size, mouth[1] * size)


class Fish:
    beyond = 0                                   # how far past the sides of the screen it may go

    def __init__(self, app, pet, x, y):
        self.app, self.pet = app, pet
        self.look = None
        self.facing = random.choice((1, -1))
        self.chase_way = self.facing
        self.vx = self.vy = 0.0
        self.mode, self.mode_until = "idle", 0.0
        self.target = (x, y)
        self.turn_queue, self.turn_clock, self.turning = [], 0, False
        self.eat_until = 0.0
        self.dragging = None
        self.dashing = False
        self.stare_since = self.flare_until = self.flare_ready = 0.0
        self.flare_drawn = None
        self.rival, self.rival_ready = None, 0.0
        self.winner = None                       # who wins the face-off, if anyone
        self.cover = None                        # the decoration it is behind, if any
        self.touching, self.heart_at = False, 0.0       # its mate (see social.contacts)
        self.errand, self.ready = None, {}       # a social script being followed, and its cooldowns
        self.prey = None                         # the pellet being chased
        self.nest_side, self.puffs, self.puff_at = 1, 0, 0.0
        self.blub_at = time.time() + random.uniform(2, 8)
        self.phase = random.uniform(0, 16)
        self.sprite = None
        self.refresh()
        self.sprite.move(x, y)
        canvas = self.sprite.canvas
        canvas.bind("<ButtonPress-1>", self.press)
        canvas.bind("<B1-Motion>", self.drag)
        canvas.bind("<ButtonRelease-1>", self.release)
        canvas.bind("<Button-3>", lambda e: app.stop_feeding() if app.overlay else app.menu(self))
        self.label()

    def label(self):
        """The name, if the settings say.  Boost countdowns show only when the fish is clicked."""
        game = self.app.game
        heart = " \u2665" if game.show_names and not game.sandbox and pairs.mate(game, self.pet) else ""
        old = " \u2726" if self.pet.elder and not game.sandbox else ""
        text = f"{self.pet.name} {self.pet.sign}{heart}{old}" if game.show_names else None
        self.sprite.set_label(text)

    @property
    def x(self):
        return self.sprite.x

    @property
    def y(self):
        return self.sprite.y

    def refresh(self):
        """Reload the pictures if the art, growth stage or size setting changed."""
        worn = self.look[0] if self.look else None
        size = self.app.game.size
        if self.pet.stage == "adult" and not self.pet.hidden and genes.phenotype(self.pet.genome)["giant"]:
            size = GIANT[size]
        art = self.app.art_for(self.pet, worn)
        stage = self.pet.stage
        if self.pet.fry > 0 and "fry" in self.app.meta.get(art, {}):
            stage = "fry"                             # just out of the egg; older pictures have none
        look = (art, stage, size)
        if look == self.look:
            return
        self.look = look
        self.frames, self.half, self.mouth = self.app.frames(look)
        self.scale = self.half[0] / 85           # 1.0 for a full-size adult
        self.turn_queue, self.turning = [], False
        first = self.frames["swim"][self.facing][0]
        if self.sprite:
            self.sprite.set_image(first)
            self.sprite.move(self.x, self.y)
        else:
            self.sprite = Sprite(self.app.root, first)

    # ------------------------------------------------------------ mouse
    def press(self, event):
        if self.app.overlay:
            self.app.drop(event.x_root, event.y_root)
        elif not self.app.invasion.holds(self):       # nobody is pulled out of a face-off
            self.calm(time.time())
            self.dragging = (event.x_root - self.x, event.y_root - self.y, False)

    def drag(self, event):
        if self.dragging:
            dx, dy, _ = self.dragging
            self.dragging = (dx, dy, True)
            self.sprite.move(event.x_root - dx, event.y_root - dy)

    def release(self, event):
        if self.dragging and not self.dragging[2]:
            self.dragging = None
            if self.app.invasion.chosen(self, time.time()):
                return
            if self.app.game.pet_fish(self.pet, time.time()):
                self.app.persist()
            self.app.describe(self)
            if not self.pet.unfit:
                self.app.bubbles.puff(self.mouth_point, 2)
            petting.react(self, time.time())
        self.dragging = None
        self.vx = self.vy = 0
        self.mode_until = 0

    # ------------------------------------------------------------ places
    def mouth_offset(self, facing):
        return (self.mouth[0] - self.half[0]) * facing, self.mouth[1] - self.half[1]

    def mouth_point(self):
        mx, my = self.mouth_offset(self.facing)
        return self.x + mx, self.y + my

    def tail_point(self):
        return self.x - self.facing * self.half[0] * 0.75, self.y

    # ------------------------------------------------------------ behaviour
    def choose_goal(self, now):
        """Where the fish wants to be and how fast."""
        app, x, y = self.app, self.x, self.y
        hx, hy = self.half
        lo_x, hi_x = app.left + hx, app.right - hx
        lo_y, hi_y = app.top + hy + self.sprite.head, app.bottom - hy
        if self.pet.sick:
            self.calm(now)
            if abs(x - self.target[0]) < 5 or self.mode != "sick":
                self.mode, self.target = "sick", (random.uniform(lo_x, hi_x), hi_y)
            return self.target, 0.6
        self.prey = None
        if self.errand and self.errand[2]:            # urgent: not even food interrupts
            goal = self.follow(now)
            if goal:
                return goal
        wanted = [p for p in app.pellets if self.pet.wants(p.food)      # the auto feeder's wait for the hungry
                  and (not p.auto or self.pet.hunger >= g.AUTO_FEED)]
        if wanted:
            self.calm(now)                            # food beats a quarrel
            self.mode = "chase"
            p = self.prey = min(wanted, key=lambda p: math.hypot(p.x - x, p.y - y))
            # Turn only for food clearly behind the centre; otherwise the mouth
            # offset flips sides with the fish and it spins under the pellet.
            dead = 20 * self.scale
            facing = 1 if p.x - x > dead else -1 if p.x - x < -dead else self.facing
            self.chase_way = facing
            mx, my = self.mouth_offset(facing)
            if math.hypot(x + mx - p.x, y + my - p.y) < max(16, 14 * self.scale):
                self.eat(p, now)
            return (p.x - mx, p.y - my), 6.0
        if self.rival:
            if self.facing_off(now):
                return self.target, 1.5
        if self.errand:
            goal = self.follow(now)
            if goal:
                return goal
        elif app.focus:
            return self.keep_quiet(now)
        elif self.watch_cursor(now):                  # stop, face it and flare
            self.mode, self.target = "flare", (x, y)
            return self.target, 0.0
        if self.mode in ("chase", "sick", "flare", "look", "act", "enter", "hide"):
            self.mode, self.mode_until = "idle", now + 1
        if now >= self.mode_until:
            if social.idea(self, now):
                return self.follow(now) or ((x, y), 0.0)
            hour = time.localtime().tm_hour
            sleepy = (0.3 if hour >= 22 or hour < 6 else 0.06) * social.trait(self, "sleepy")
            if "daphnia" in self.pet.buffs:
                sleepy = 0.0
            roll = random.random()
            if self.mode == "swim":
                self.mode, self.mode_until = "idle", now + random.uniform(1.5, 5) * social.trait(self, "idle")
                self.target = (x, y)
            elif roll < sleepy:
                self.mode, self.mode_until = "sleep", now + random.uniform(15, 40)
                self.target = (x, hi_y)
            elif roll < sleepy + NEST_VISITS and app.can_nest(self):
                self.mode, self.mode_until = "nest", now + 40
                self.nest_side = 1 if x < app.nest_x(self) else -1       # which way to face it
                self.puffs, self.puff_at = 0, 0.0
            else:
                self.mode, self.mode_until = "swim", now + 20
                others = [f for f in app.fishes if f is not self and f.can_quarrel(now)]
                roll = random.random()                        # its own dice, however sleepy it is
                # rolls above this visit it; a bonded fish does so more, even a shy one
                cursor = 1 - social.trait(self, "cursor") - (BOND_VISITS if self.pet.bonded else 0)
                if cursor - social.trait(self, "seek") < roll <= cursor and others and self.can_quarrel(now):      # go and find a rival
                    other = random.choice(others)
                    near = (self.half[0] + other.half[0]) * 0.8
                    self.target = (other.x - near if other.x > x else other.x + near, other.y)
                elif roll > cursor:                   # curious about your cursor
                    px, py = app.root.winfo_pointerxy()
                    near = 90 * self.scale
                    self.target = (px - near if px > x else px + near, py)
                else:
                    self.target = (random.uniform(lo_x, hi_x), random.uniform(lo_y, hi_y))
                self.target = (min(max(self.target[0], lo_x), hi_x), min(max(self.target[1], lo_y), hi_y))
        if self.mode == "swim" and math.hypot(self.target[0] - x, self.target[1] - y) < 12:
            self.mode_until = now
        if self.mode == "idle":
            return (self.target[0], self.target[1] + math.sin(now * 2 + self.phase) * 6), 0.5
        if self.mode == "sleep":
            return self.target, 0.35
        if self.mode == "nest":
            return self.build(now, lo_x, hi_x, lo_y)
        return self.target, 2.2

    def keep_quiet(self, now):
        """Focus mode: slowly up and down in one corner, with long rests."""
        (left, top, right, bottom), (hx, hy) = self.app.corner(), self.half
        lo_x, hi_x = left + min(hx, (right - left) / 2), right - min(hx, (right - left) / 2)
        hi_y = bottom - hy
        lo_y = min(max(top + hy, self.app.top + hy + self.sprite.head), hi_y)
        there = lo_x - 5 <= self.x <= hi_x + 5 and lo_y - 15 <= self.y <= hi_y + 15
        if self.mode not in ("swim", "idle") or now >= self.mode_until or (self.mode == "idle" and not there):
            if self.mode == "swim" and there:
                self.mode, self.mode_until, self.target = "idle", now + random.uniform(6, 15), (self.x, self.y)
            else:
                self.mode, self.mode_until = "swim", now + 30
                self.target = random.uniform(lo_x, hi_x), random.uniform(lo_y, hi_y)
        if self.mode == "idle":
            return (self.target[0], self.target[1] + math.sin(now * 1.2 + self.phase) * 4), 0.4
        if math.hypot(self.target[0] - self.x, self.target[1] - self.y) < 12:
            self.mode_until = now
        return self.target, 0.8 if there else 2.6

    # ------------------------------------------------------------ errands (see social.py)
    def run_errand(self, name, until, script, urgent=False):
        self.errand = (name, until, urgent, script)

    def follow(self, now):
        """The current errand's goal, or None once it is over."""
        errand = self.errand
        if now < errand[1]:
            goal = errand[3](self, now)
            if goal:
                return goal
        if self.errand is errand:
            self.end_errand(now)
        return None

    def end_errand(self, now):
        self.errand = None
        self.mode, self.mode_until, self.target = "idle", now + 1, (self.x, self.y)

    def ready_for(self, name, now):
        return now >= self.ready.get(name, 0.0)

    def rest(self, name, now, seconds):
        self.ready[name] = now + seconds

    def can_quarrel(self, now):
        return (social.trait(self, "flare") and not self.pet.unfit and self.pet.stage != "baby" and not self.dragging and not self.app.overlay
                and not self.errand
                and self.mode not in ("sleep", "chase", "flare") and now >= self.rival_ready)

    def meet(self, other, now):
        """Two fish close enough to annoy each other: line up mouth to mouth and flare."""
        if not (self.can_quarrel(now) and other.can_quarrel(now)):
            return
        if social.together(self, other):
            return
        if abs(self.x - other.x) > self.half[0] + other.half[0] + 60 or abs(self.y - other.y) > self.half[1]:
            return
        left, right = sorted((self, other), key=lambda f: f.x)
        reach = [abs(f.mouth_offset(1)[0]) for f in (left, right)]
        gap = sum(reach) + 16 * min(left.scale, right.scale)
        app = self.app
        start = min(max((left.x + right.x - gap) / 2, app.left + left.half[0]), app.right - right.half[0] - gap)
        level = (left.y + right.y) / 2
        winner = None
        if random.random() < social.WIN_CHANCE:
            winner = random.choices((left, right), [social.trait(f, "win") for f in (left, right)])[0]
        for fish, rival, spot, way in ((left, right, start, 1), (right, left, start + gap, -1)):
            fish.winner = winner
            fish.rival, fish.mode, fish.target = rival, "flare", (spot, level)
            fish.flare_until, fish.stare_since = now + FACE_OFF_TIME, 0.0
            fish.chase_way = way

    def facing_off(self, now):
        """True while both are still at it; afterwards they swim off their own ways."""
        rival = self.rival
        if (now < self.flare_until and rival in self.app.fishes and rival.rival is self
                and rival.mode == "flare" and not rival.dragging and not self.app.overlay):
            return True
        if self.winner and self.flare_until and now >= self.flare_until and rival.rival is self:
            loser = rival if self.winner is self else self
            social.settle(self.winner, loser, now)
            return False
        self.calm(now)
        app, away = self.app, -self.chase_way
        x = min(max(self.x + away * random.uniform(200, 450), app.left + self.half[0]), app.right - self.half[0])
        self.mode, self.mode_until, self.target = "swim", now + 8, (x, self.y)
        return False

    def calm(self, now):
        """Drop any flare, whatever started it, and any errand."""
        if self.errand:
            self.end_errand(now)
        if self.rival:
            self.rival, self.rival_ready = None, now + FACE_OFF_REST * social.trait(self, "calm")
        if self.flare_until:
            self.flare_until, self.flare_ready = 0.0, now + FLARE_REST * social.trait(self, "calm")

    def watch_cursor(self, now):
        """True while flaring: the cursor stayed close long enough to annoy the fish."""
        if self.flare_until:
            if now < self.flare_until and not self.app.overlay:
                self.face_cursor(self.app.root.winfo_pointerx())
                return True
            self.flare_until, self.flare_ready = 0.0, now + FLARE_REST * social.trait(self, "calm")
            return False
        if not social.trait(self, "flare") or self.pet.unfit or now < self.flare_ready or self.app.overlay or self.pet.stage == "baby" or self.mode == "sleep":
            self.stare_since = 0.0
            return False
        px, py = self.app.root.winfo_pointerxy()
        if abs(px - self.x) > self.half[0] + 70 * self.scale or abs(py - self.y) > self.half[1]:
            self.stare_since = 0.0
            return False
        self.stare_since = self.stare_since or now
        if now - self.stare_since < FLARE_WAIT * social.trait(self, "wait"):
            return False
        if petting.greets(self, now):
            self.stare_since = 0.0
            return False
        self.stare_since, self.flare_until = 0.0, now + FLARE_TIME
        self.chase_way = self.facing
        self.face_cursor(px)
        return True

    def face_cursor(self, px):
        if abs(px - self.x) > 20 * self.scale:        # no spinning when it is right on top
            self.chase_way = 1 if px > self.x else -1

    def draw_flare(self):
        """Lay the open gills over the picture while flaring, and take them off after."""
        canvas, key = self.sprite.canvas, None
        if self.mode == "flare" and not self.turning and not self.dragging and "flare" in self.frames:
            left, top = canvas.coords(self.sprite.item)
            image, x, y = self.frames["flare"][self.facing]
            key = (image, left + x, top + y)
        if key != self.flare_drawn:
            self.flare_drawn = key
            canvas.delete("flare")
            if key:
                canvas.create_image(key[1], key[2], anchor="nw", image=key[0], tags="flare")

    def build(self, now, lo_x, hi_x, lo_y):
        """Swim up under the nest and blow bubbles into it."""
        if not self.app.can_nest(self):               # popped full, hungry, or someone else's now
            self.mode_until = now
            return (self.x, self.y), 0.0
        reach = self.mouth_offset(self.nest_side)[0]
        spot = (min(max(self.app.nest_x(self) - reach, lo_x), hi_x), lo_y)
        if math.hypot(spot[0] - self.x, spot[1] - self.y) < 14 and now >= self.puff_at:
            self.app.blow_nest(self)
            self.puffs, self.puff_at = self.puffs + 1, now + NEST_GAP
            if self.puffs >= NEST_PUFFS:
                self.mode_until = now + NEST_GAP
        return spot, 1.8

    def eat(self, pellet, now):
        for other in self.app.fishes:                 # someone who nearly had it takes offence
            if (other is not self and other.prey is pellet and not other.errand
                    and other.ready_for("snatch", now) and "baby" not in (self.pet.stage, other.pet.stage)
                    and math.dist(other.mouth_point(), (pellet.x, pellet.y)) < 90 * other.scale):
                social.glare(other, self, now)
        self.app.savour(pellet, self)
        self.app.take_pellet(pellet)
        self.eat_until = now + 0.45
        secret = self.pet.hidden
        grew = self.app.game.eat(self.pet, pellet.food)
        by_hand = pellet.food == g.PELLET and not pellet.auto
        closer = by_hand and self.app.game.fed_by_hand(self.pet)
        if grew:
            self.grew(secret)
        elif closer:
            self.app.say(f"{self.pet.name} is getting fond of you.", 4, self, hearts=self.pet.hearts)
        self.vx += 3 * self.facing                    # the lunge
        self.app.bubbles.puff(self.mouth_point, random.randint(2, 3), gap=6)

    def grew(self, secret):
        """It reached a new stage; secret: it was a mystery fish until now."""
        self.refresh()
        grade = "" if self.app.game.sandbox else f"\nMy grade is {self.pet.grade}."
        self.app.say(f"Surprise! I'm a {self.pet.type_name}!{grade}" if secret
                     else f"I grew into {'an' if self.pet.stage == 'adult' else 'a'} {self.pet.stage}!", 5, self)

    def step(self, now, ticks):
        """Move and animate; `ticks` is how many clock ticks this step covers."""
        if self.dragging:
            self.come_out()
            self.animate(now, ticks)
            self.draw_flare()
            return
        (tx, ty), speed = self.choose_goal(now)
        if self.cover and not self.stays_behind():
            self.come_out()
        if self.mode == "chase":
            speed *= social.trait(self, "food")
        elif self.mode != "enter":
            speed *= social.trait(self, "speed")
        if "daphnia" in self.pet.buffs and self.mode != "enter":
            speed *= 1.5
        if self.pet.ill and self.mode != "enter":     # not itself today
            speed *= 0.5
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy) or 1
        # ease off gently, but not so much while hunting that a sinking pellet stays out of reach
        want = min(speed, dist / (4 if self.mode == "chase" else 8))
        ease = 1 - (1 - (0.18 if self.mode == "chase" else 0.07)) ** ticks
        self.vx += (dx / dist * want - self.vx) * ease
        self.vy += (dy / dist * want - self.vy) * ease
        if self.mode == "nest" and abs(tx - self.x) < 40:
            way = self.nest_side
        elif self.mode in FACING:
            way = self.chase_way
        else:
            way = 1 if self.vx > 0.35 else -1 if self.vx < -0.35 else self.facing
        if way != self.facing and not self.turn_queue:
            t = self.frames["turn"]
            self.turn_queue = [t[self.facing][0], t[self.facing][1], t[way][1], t[way][0]]
            self.turn_clock = 0
            self.facing = way
            if not self.pet.unfit and random.random() < 0.4:      # flick of the tail
                self.app.bubbles.puff(self.tail_point, random.randint(1, 2))
        hx, hy = self.half
        app = self.app
        low = app.bottom - hy
        if self.mode == "chase":                      # dip far enough to eat off the floor
            low = max(low, app.bottom - self.mouth_offset(self.facing)[1] - 6)
        x = min(max(self.x + self.vx * ticks, app.left + hx - self.beyond), app.right - hx + self.beyond)
        high = -math.inf if self.mode == "enter" else app.top + hy + self.sprite.head
        y = min(max(self.y + self.vy * ticks, high), max(low, min(self.y, low + 4)))
        self.animate(now, ticks)
        self.sprite.move(x, y)
        self.draw_flare()

    # ------------------------------------------------------------ behind a decoration (see decor.py)
    def go_behind(self, sprite):
        if self.cover is not sprite:
            self.cover = sprite
            win.put_behind(self.sprite.handle, sprite.handle)

    def come_out(self):
        if self.cover:
            self.cover = None
            win.put_on_top(self.sprite.handle)

    def stays_behind(self):
        """Until it has swum clear of it, or has something better to do."""
        return (self.cover in self.app.decor.values() and self.mode not in ("chase", "enter", "sick") and not self.app.overlay
                and (bool(self.errand and self.errand[0] in ("visit", "hide")) or decor.touching(self, self.cover)))

    def animate(self, now, ticks):
        self.turning = bool(self.turn_queue)          # the picture shown now is a turn frame, even on its last tick
        if self.turn_queue:
            self.sprite.set_image(self.turn_queue[0])
            self.turn_clock += ticks
            if self.turn_clock >= 2:
                self.turn_clock = 0
                self.turn_queue.pop(0)
            return
        if self.pet.unfit:
            anim, step = "sick", 0.6
        else:
            fast = now < self.eat_until or self.mode in FAST or self.dragging
            anim, step = "swim", 0.05 if fast else 0.22 if self.mode == "sleep" else 0.1
        frames = self.frames[anim][self.facing]
        self.phase = (self.phase + 0.04 * ticks / step) % 16
        self.sprite.set_image(frames[int(self.phase) % len(frames)])

    def breathe(self, now, crowd):
        """Bubbles that follow what the fish is doing; a fuller tank blows each one less often."""
        if self.pet.unfit:
            return
        bubbles = self.app.bubbles
        speed = math.hypot(self.vx, self.vy)
        if speed > 3 and not self.dashing:            # a trail when it bursts into a dash
            self.dashing = True
            bubbles.puff(self.tail_point, random.randint(2, 4), gap=4)
        elif speed < 1.5:
            self.dashing = False
        if now >= self.blub_at:
            if self.mode == "sleep":
                bubbles.puff(self.mouth_point)
                wait = random.uniform(4, 8)
            else:
                bubbles.puff(self.mouth_point, random.choice((1, 1, 2, 3)),
                             size=random.choice((0, 0, 1)), gap=7)
                wait = random.uniform(7, 18)
            self.blub_at = now + wait * math.sqrt(crowd)

    def destroy(self):
        self.sprite.destroy()

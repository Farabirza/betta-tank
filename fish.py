"""One swimming fish: its pictures, how it moves and what it does.  Stats live in game.Pet."""
import math
import os
import random
import time
import tkinter as tk
from fractions import Fraction

from sprite import Sprite


def load_frames(root, folder, mouth, size):
    """(frames by animation and facing, half size, mouth position) at `size` times the art."""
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
    for anim, count in (("swim", 16), ("turn", 2), ("sick", 2)):
        right = [load(f"{anim}_{i}.png") for i in range(count)]
        frames[anim] = {1: right, -1: [mirrored(i) for i in right]}
    half = right[0].width() / 2, right[0].height() / 2
    return frames, half, (mouth[0] * size, mouth[1] * size)


class Fish:
    def __init__(self, app, pet, x, y):
        self.app, self.pet = app, pet
        self.look = None
        self.facing = random.choice((1, -1))
        self.chase_way = self.facing
        self.vx = self.vy = 0.0
        self.mode, self.mode_until = "idle", 0.0
        self.target = (x, y)
        self.turn_queue, self.turn_clock = [], 0
        self.eat_until = 0.0
        self.dragging = None
        self.dashing = False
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
        """Show or hide the name, as the settings say."""
        self.sprite.set_label(self.pet.name if self.app.game.show_names else None)

    @property
    def x(self):
        return self.sprite.x

    @property
    def y(self):
        return self.sprite.y

    def refresh(self):
        """Reload the pictures if the art, growth stage or size setting changed."""
        worn = self.look[0] if self.look else None
        look = (self.app.art_for(self.pet, worn), self.pet.stage, self.app.game.size)
        if look == self.look:
            return
        self.look = look
        self.frames, self.half, self.mouth = self.app.frames(look)
        self.scale = self.half[0] / 85           # 1.0 for a full-size adult
        self.turn_queue = []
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
        else:
            self.dragging = (event.x_root - self.x, event.y_root - self.y, False)

    def drag(self, event):
        if self.dragging:
            dx, dy, _ = self.dragging
            self.dragging = (dx, dy, True)
            self.sprite.move(event.x_root - dx, event.y_root - dy)

    def release(self, event):
        if self.dragging and not self.dragging[2]:
            self.app.describe(self)
            if not self.pet.sick:
                self.app.bubbles.puff(self.mouth_point, 2)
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
            if abs(x - self.target[0]) < 5 or self.mode != "sick":
                self.mode, self.target = "sick", (random.uniform(lo_x, hi_x), hi_y)
            return self.target, 0.6
        if app.pellets and self.pet.wants_food():
            self.mode = "chase"
            p = min(app.pellets, key=lambda p: math.hypot(p.x - x, p.y - y))
            # Turn only for food clearly behind the centre; otherwise the mouth
            # offset flips sides with the fish and it spins under the pellet.
            dead = 20 * self.scale
            facing = 1 if p.x - x > dead else -1 if p.x - x < -dead else self.facing
            self.chase_way = facing
            mx, my = self.mouth_offset(facing)
            if math.hypot(x + mx - p.x, y + my - p.y) < max(16, 14 * self.scale):
                self.eat(p, now)
            return (p.x - mx, p.y - my), 6.0
        if self.mode in ("chase", "sick"):
            self.mode, self.mode_until = "idle", now + 1
        if now >= self.mode_until:
            hour = time.localtime().tm_hour
            sleepy = 0.3 if hour >= 22 or hour < 6 else 0.06
            roll = random.random()
            if self.mode == "swim":
                self.mode, self.mode_until = "idle", now + random.uniform(1.5, 5)
                self.target = (x, y)
            elif roll < sleepy:
                self.mode, self.mode_until = "sleep", now + random.uniform(15, 40)
                self.target = (x, hi_y)
            else:
                self.mode, self.mode_until = "swim", now + 20
                if roll > 0.85:                       # curious about your cursor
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
        return self.target, 2.2

    def eat(self, pellet, now):
        self.app.take_pellet(pellet)
        self.eat_until = now + 0.45
        secret = self.pet.hidden
        if self.app.game.eat(self.pet):
            self.refresh()
            self.app.say(f"Surprise! I'm a {self.pet.type_name}!" if secret
                         else f"I grew into a {self.pet.stage}!", 5, self)
        self.vx += 3 * self.facing                    # the lunge
        self.app.bubbles.puff(self.mouth_point, random.randint(2, 3), gap=6)

    def step(self, now, ticks):
        """Move and animate; `ticks` is how many clock ticks this step covers."""
        if self.dragging:
            self.animate(now, ticks)
            return
        (tx, ty), speed = self.choose_goal(now)
        dx, dy = tx - self.x, ty - self.y
        dist = math.hypot(dx, dy) or 1
        # ease off gently, but not so much while hunting that a sinking pellet stays out of reach
        want = min(speed, dist / (4 if self.mode == "chase" else 8))
        ease = 1 - (1 - (0.18 if self.mode == "chase" else 0.07)) ** ticks
        self.vx += (dx / dist * want - self.vx) * ease
        self.vy += (dy / dist * want - self.vy) * ease
        if self.mode == "chase":
            way = self.chase_way
        else:
            way = 1 if self.vx > 0.35 else -1 if self.vx < -0.35 else self.facing
        if way != self.facing and not self.turn_queue:
            t = self.frames["turn"]
            self.turn_queue = [t[self.facing][0], t[self.facing][1], t[way][1], t[way][0]]
            self.turn_clock = 0
            self.facing = way
            if not self.pet.sick and random.random() < 0.4:      # flick of the tail
                self.app.bubbles.puff(self.tail_point, random.randint(1, 2))
        hx, hy = self.half
        app = self.app
        low = app.bottom - hy
        if self.mode == "chase":                      # dip far enough to eat off the floor
            low = max(low, app.bottom - self.mouth_offset(self.facing)[1] - 6)
        x = min(max(self.x + self.vx * ticks, app.left + hx), app.right - hx)
        y = min(max(self.y + self.vy * ticks, app.top + hy + self.sprite.head), max(low, min(self.y, low + 4)))
        self.animate(now, ticks)
        self.sprite.move(x, y)

    def animate(self, now, ticks):
        if self.turn_queue:
            self.sprite.set_image(self.turn_queue[0])
            self.turn_clock += ticks
            if self.turn_clock >= 2:
                self.turn_clock = 0
                self.turn_queue.pop(0)
            return
        if self.pet.sick:
            anim, step = "sick", 0.6
        else:
            fast = now < self.eat_until or self.mode == "chase" or self.dragging
            anim, step = "swim", 0.05 if fast else 0.22 if self.mode == "sleep" else 0.1
        frames = self.frames[anim][self.facing]
        self.phase = (self.phase + 0.04 * ticks / step) % 16
        self.sprite.set_image(frames[int(self.phase) % len(frames)])

    def breathe(self, now, crowd):
        """Bubbles that follow what the fish is doing; a fuller tank blows each one less often."""
        if self.pet.sick:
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

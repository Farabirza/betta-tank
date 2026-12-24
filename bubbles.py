"""Air bubbles: a few small windows that rise, wobble, swell and pop.

Windows are reused (parked off screen when idle), so a bubble costs nothing while unused.
"""
import math
import random

LIMIT = 6                  # bubbles on screen at once
PARK = -4000               # y position of an unused window
POP_TICKS = 4


class Bubbles:
    def __init__(self, make_sprite, pictures, pop_picture, on_click):
        """make_sprite(image) -> sprite; pictures: small, medium, large."""
        self.make_sprite, self.pictures, self.pop_picture = make_sprite, pictures, pop_picture
        self.on_click = on_click
        self.sprites = []               # every window ever made
        self.free, self.active, self.waiting = [], [], []
        self.ticks = 0

    def puff(self, origin, count=1, size=0, gap=5, limit=LIMIT):
        """Release `count` bubbles, a few ticks apart, from wherever origin() is by then."""
        for i in range(count):
            self.waiting.append((self.ticks + i * gap + random.randint(0, 3), origin, size, limit))

    def _sprite(self, image):
        if self.free:
            sprite = self.free.pop()
            sprite.set_image(image)
            return sprite
        sprite = self.make_sprite(image)
        sprite.canvas.config(cursor="arrow")
        sprite.canvas.bind("<Button-1>", lambda e, s=sprite: self.on_click(e, s))
        self.sprites.append(sprite)
        return sprite

    def _spawn(self, origin, size, limit):
        if len(self.active) >= limit:
            return
        x, y = origin()
        x, y = x + random.uniform(-4, 4), y + random.uniform(-4, 4)
        sprite = self._sprite(self.pictures[size])
        sprite.move(x, y)
        self.active.append({"sprite": sprite, "x": x, "y": y, "size": size, "rise": 0.4,
                            "phase": random.uniform(0, math.tau), "age": 0,
                            "life": random.randint(35, 90), "pop": 0})

    def pop(self, sprite):
        """True if this burst a bubble (not one already popping)."""
        for b in self.active:
            if b["sprite"] is sprite and not b["pop"]:
                b["pop"] = POP_TICKS
                sprite.set_image(self.pop_picture)
                sprite.move(sprite.x, sprite.y)
                return True
        return False

    def _park(self, b):
        self.active.remove(b)
        b["sprite"].move(0, PARK)
        self.free.append(b["sprite"])

    def clear(self):
        self.waiting.clear()
        for b in self.active[:]:
            self._park(b)

    def update(self, top):
        self.ticks += 1
        for entry in [w for w in self.waiting if w[0] <= self.ticks]:
            self.waiting.remove(entry)
            self._spawn(*entry[1:])
        if self.ticks % 2:                  # moving a window costs CPU: half rate is plenty
            return
        for b in self.active[:]:
            if b["pop"]:
                b["pop"] -= 2
                if b["pop"] <= 0:
                    self._park(b)
                continue
            before, b["age"] = b["age"], b["age"] + 2
            b["rise"] = min(b["rise"] + 0.08, 1.6 + 0.5 * b["size"])     # speeds up as it rises
            b["y"] -= b["rise"] * 2
            sprite = b["sprite"]
            if before < b["life"] // 2 <= b["age"] and b["size"] < len(self.pictures) - 1:
                b["size"] += 1                                          # swells on the way up
                sprite.set_image(self.pictures[b["size"]])
            sprite.move(b["x"] + math.sin(b["age"] / 6 + b["phase"]) * (2 + b["size"]), b["y"])
            if b["age"] >= b["life"] or b["y"] < top + 12:
                self.pop(sprite)

"""The auto feeder's machine: it hangs in the upper half of the tank, and pellets fall out of it.
Only for show: Game.tick feeds the fish, whether you see the machine or not."""
import os

import paths
from sprite import Sprite

ITEMS = os.path.join(paths.BUNDLE, "sprites", "items")
CHUTE = .0, .42              # where pellets come out: from its middle, as a part of its size
OPEN = 22                    # ticks the flap stays open
DRIFT = 6.0                  # pixels a tick a pellet is thrown sideways at most, towards the one it is for
REST = 26, .30               # where it hangs at first: from the top, and across the tank


class Machine(Sprite):
    def __init__(self, app):
        self.app, self.grip, self.open_until = app, None, 0
        super().__init__(app.root, app.picture(ITEMS, "autofeeder_shut.png"), topmost=False)
        self.canvas.config(cursor="fleur")
        self.canvas.bind("<ButtonPress-1>", lambda e: setattr(self, "grip", (e.x_root - self.x, e.y_root - self.y)))
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.let_go)
        self.canvas.bind("<Button-3>", lambda e: app.stop_feeding() if app.overlay else app.menu(feeder=True))
        self.settle()

    def settle(self):
        """In its saved place, or as near to it as the screen allows."""
        app = self.app
        x, y = app.game.feeder_at or (app.left + (app.right - app.left) * REST[1], app.top + REST[0] + self.size[1] / 2)
        self.move(*self.inside(x, y))

    def inside(self, x, y):
        app, (w, h) = self.app, self.size
        high = app.top + h / 2
        return app.on_screen(self, x), min(max(y, high), max(high, (app.top + app.bottom) / 2 - h / 2))

    def drag(self, event):
        if self.grip and not self.app.overlay:
            x, y = self.inside(event.x_root - self.grip[0], event.y_root - self.grip[1])
            self.app.game.feeder_at = [round(x), round(y)]
            self.move(x, y)

    def let_go(self, event):
        self.grip = None
        self.app.settle_decor()                      # a click lifts a window

    def dispense(self):
        """Open the flap.  Returns where the pellet comes out."""
        self.open_until = self.app.ticks + OPEN
        self.set_image(self.app.picture(ITEMS, "autofeeder_open.png"))
        return self.x + CHUTE[0] * self.size[0], self.y + CHUTE[1] * self.size[1]

    def tick(self):
        if self.open_until and self.app.ticks >= self.open_until:
            self.open_until = 0
            self.set_image(self.app.picture(ITEMS, "autofeeder_shut.png"))


def thrown(pellet):
    """How far a pellet from the machine moves sideways now: on its way down it comes to the fish it is for."""
    if not pellet.goal:
        return 0.0
    return min(max((pellet.goal.x - pellet.x) * .06, -DRIFT), DRIFT)

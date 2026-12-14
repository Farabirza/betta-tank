"""Betta Tank: a betta that lives on your desktop.

Run:   pythonw betta_tank.py        (python betta_tank.py shows errors in a console)
       python betta_tank.py --demo  (scripted try-out, uses its own save file)

Feeder shortcut (Ctrl+Alt+F by default): click to drop pellets, Esc / right-click to stop.
Right-click the fish or the tray icon for the menu.
"""
import json
import math
import os
import queue
import random
import sys
import time
import tkinter as tk
import traceback

import game as g
import win
from bubbles import Bubbles

HERE = os.path.dirname(os.path.abspath(__file__))
SPRITES = os.path.join(HERE, "sprites")
ITEMS = os.path.join(SPRITES, "items")
DEMO = "--demo" in sys.argv
SAVE = os.path.join(HERE, "save_demo.json" if DEMO else "save.json")
LOG = os.path.join(HERE, "error.log")
KEY = "#010203"
TICK_MS = 40
MAX_PELLETS, MAX_COINS = 10, 15
FEEDER_TIMEOUT = 30


def log(text):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200_000:
            os.remove(LOG)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text.rstrip() + "\n")
    except OSError:
        pass


class Sprite:
    """One small always-on-top window holding one picture; transparent pixels click through."""

    hidden = False             # nothing may pop up while the tank is hidden

    def __init__(self, root, image):
        self.win = tk.Toplevel(root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", KEY)
        self.canvas = tk.Canvas(self.win, bg=KEY, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack()
        self.item = self.canvas.create_image(0, 0, anchor="nw")
        self.image = self.place = None
        self.size = (0, 0)
        self.x = self.y = 0.0
        self.set_image(image)

    def set_image(self, image):
        if image is not self.image:
            self.image = image
            size = image.width(), image.height()
            if size != self.size:
                self.size = size
                self.canvas.config(width=size[0], height=size[1])
                self.place = self.place and ()
            self.canvas.itemconfig(self.item, image=image)

    def move(self, x, y):
        """(x, y) is the centre."""
        self.x, self.y = x, y
        w, h = self.size
        place = (w, h, int(x - w / 2), int(y - h / 2))
        if place != self.place:
            shown = self.place is not None or self.win.state() == "normal"
            self.place = place
            self.win.geometry("%dx%d+%d+%d" % place)
            if not shown and not Sprite.hidden:
                self.win.deiconify()

    def destroy(self):
        self.win.destroy()


class App:
    def __init__(self, root):
        self.root = root
        self.left, self.top, self.right, self.bottom = win.work_area()
        self.game = g.Game.load(SAVE, time.time())
        with open(os.path.join(SPRITES, "meta.json"), encoding="utf-8") as f:
            self.meta = json.load(f)
        self.cache = {}
        self.pellets, self.coins, self.decor = [], [], {}
        self.hidden = self.user_hidden = False
        self.overlay = None
        self.feeder_clock = 0
        self.snail = None
        self.bubble = None
        self.bubble_place = None
        self.bubble_until = self.nag_at = 0
        self.ticks = 0

        # fish motion
        self.facing = 1
        self.vx = self.vy = 0.0
        self.mode, self.mode_until = "idle", 0.0
        self.target = (0, 0)
        self.turn_queue = []
        self.eat_until = 0.0
        self.dragging = None
        self.dashing = False
        self.blub_at = time.time() + 4
        self.bubbles = Bubbles(lambda image: Sprite(root, image),
                               [self.picture(ITEMS, f"bubble_{i}.png") for i in range(3)],
                               self.picture(ITEMS, "bubble_pop.png"), self.bubble_click)
        self.load_fish()
        self.fish = Sprite(root, self.frames["swim"][1][0])
        self.fish.move((self.left + self.right) / 2, (self.top + self.bottom) / 2)
        self.bind_fish()
        self.sync_shop()

        self.shell = win.Shell(os.path.join(ITEMS, "tray.ico"), self.game.hotkey, log)
        self.shell.start()
        self.shell.ready.wait(3)
        hello = "Press %s to feed me." if self.game.wants_food() else "I'm full for now."
        self.say("Hello! " + (hello % self.hotkey_label() if "%" in hello else hello), 5)
        root.after(TICK_MS, self.loop)

    # ------------------------------------------------------------ pictures
    def picture(self, *path):
        if path not in self.cache:
            self.cache[path] = tk.PhotoImage(file=os.path.join(*path))
        return self.cache[path]

    def mirrored(self, image):
        flipped = tk.PhotoImage(width=image.width(), height=image.height())
        self.root.tk.call(flipped, "copy", image, "-subsample", -1, 1)
        return flipped

    def load_fish(self):
        """Only the current fish at its current size is kept in memory."""
        self.look = (self.game.fish, self.game.stage)
        folder = os.path.join(SPRITES, *self.look)
        self.mouth = self.meta[self.look[0]][self.look[1]]["mouth"]
        self.frames = {}
        for anim, count in (("swim", 16), ("turn", 2), ("sick", 2)):
            right = [tk.PhotoImage(file=os.path.join(folder, f"{anim}_{i}.png")) for i in range(count)]
            self.frames[anim] = {1: right, -1: [self.mirrored(i) for i in right]}
        self.half = right[0].width() / 2, right[0].height() / 2

    def refresh_fish(self):
        if (self.game.fish, self.game.stage) != self.look:
            self.load_fish()
            self.turn_queue = []
            self.fish.set_image(self.frames["swim"][self.facing][0])
            self.fish.move(self.fish.x, self.fish.y)

    def bind_fish(self):
        c = self.fish.canvas
        c.bind("<ButtonPress-1>", self.fish_press)
        c.bind("<B1-Motion>", self.fish_drag)
        c.bind("<ButtonRelease-1>", self.fish_release)
        c.bind("<Button-3>", lambda e: self.stop_feeding() if self.overlay else self.menu())

    def fish_press(self, event):
        if self.overlay:
            self.drop(event.x_root, event.y_root)
        else:
            self.dragging = (event.x_root - self.fish.x, event.y_root - self.fish.y, False)

    def fish_drag(self, event):
        if self.dragging:
            dx, dy, _ = self.dragging
            self.dragging = (dx, dy, True)
            self.fish.move(event.x_root - dx, event.y_root - dy)

    def fish_release(self, event):
        if self.dragging and not self.dragging[2]:
            self.say(f"{self.game.mood} - {self.game.coins} coins\n{self.game.progress()}", 4)
            if not self.game.sick:
                self.bubbles.puff(self.mouth_point, 2)
        self.dragging = None
        self.vx = self.vy = 0
        self.mode_until = 0

    # ------------------------------------------------------------ air bubbles
    def mouth_point(self):
        mx, my = self.mouth_offset(self.facing)
        return self.fish.x + mx, self.fish.y + my

    def tail_point(self):
        return self.fish.x - self.facing * self.half[0] * 0.75, self.fish.y

    def bubble_click(self, event, sprite):
        if self.overlay:
            self.drop(event.x_root, event.y_root)
        else:
            self.bubbles.pop(sprite)

    def breathe(self, now):
        """Bubbles that follow what the fish is doing."""
        if self.game.sick:
            return
        speed = math.hypot(self.vx, self.vy)
        if speed > 3 and not self.dashing:            # a trail when it bursts into a dash
            self.dashing = True
            self.bubbles.puff(self.tail_point, random.randint(2, 4), gap=4)
        elif speed < 1.5:
            self.dashing = False
        if now >= self.blub_at:
            if self.mode == "sleep":
                self.bubbles.puff(self.mouth_point)
                self.blub_at = now + random.uniform(4, 8)
            else:
                self.bubbles.puff(self.mouth_point, random.choice((1, 1, 2, 3)),
                                  size=random.choice((0, 0, 1)), gap=7)
                self.blub_at = now + random.uniform(7, 18)

    # ------------------------------------------------------------ speech bubble
    def say(self, text, seconds=3):
        if not self.bubble:
            self.bubble = tk.Toplevel(self.root)
            self.bubble.withdraw()
            self.bubble.overrideredirect(True)
            self.bubble.attributes("-topmost", True)
            self.bubble_label = tk.Label(self.bubble, bg="#fff8e6", fg="#2a1a36", padx=10, pady=5,
                                         font=("Segoe UI", 10, "bold"), bd=2, relief="solid")
            self.bubble_label.pack()
        self.bubble_label.config(text=text)
        self.bubble_until = time.time() + seconds
        self.bubble.update_idletasks()
        self.place_bubble()
        if not self.hidden:
            self.bubble.deiconify()

    def place_bubble(self):
        w, h = self.bubble.winfo_reqwidth(), self.bubble.winfo_reqheight()
        x = min(max(self.fish.x - w / 2, self.left), self.right - w)
        y = self.fish.y - self.half[1] - h
        if y < self.top:
            y = self.fish.y + self.half[1]
        place = "+%d+%d" % (x, y)
        if place != self.bubble_place:
            self.bubble_place = place
            self.bubble.geometry(place)

    # ------------------------------------------------------------ feeder
    def hotkey_label(self):
        return "+".join(p.title() for p in self.game.hotkey.split("+"))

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
        o.bind("<Escape>", lambda e: self.stop_feeding())
        self.overlay = o
        self.feeder_clock = time.time()
        o.focus_force()
        self.raise_all()
        self.say("Feeder on - click to drop food, Esc to stop", 3)

    def stop_feeding(self):
        if self.overlay:
            self.overlay.destroy()
            self.overlay = None

    def drop(self, x, y):
        self.feeder_clock = time.time()
        if len(self.pellets) >= MAX_PELLETS:
            return
        name = "pellet_premium.png" if "premium" in self.game.owned else "pellet.png"
        p = Sprite(self.root, self.picture(ITEMS, name))
        p.phase, p.landed = random.uniform(0, 6), 0
        p.move(x, y)
        p.canvas.bind("<Button-1>", lambda e: self.drop(e.x_root, e.y_root))
        self.pellets.append(p)
        if not self.game.wants_food():
            self.say("I'm sick... I need medicine" if self.game.sick else "I'm full!", 3)

    # ------------------------------------------------------------ coins, snail, decorations
    def floor(self, sprite):
        return self.bottom - sprite.image.height() / 2

    def drop_coin(self, big=False):
        if len(self.coins) >= MAX_COINS and not big:  # never lose a rare one to the limit
            return
        c = Sprite(self.root, self.picture(ITEMS, "bigcoin_0.png" if big else "coin_0.png"))
        c.big = big
        if big:
            self.bubbles.puff(lambda: (c.x, c.y), 3, size=1, gap=3)
            self.say("Ooh, a big coin!", 3)
        c.move(self.fish.x, self.fish.y + 10)
        c.canvas.bind("<Button-1>", lambda e, c=c: self.collect(c))
        self.coins.append(c)

    def collect(self, coin):
        if coin in self.coins:
            self.coins.remove(coin)
            coin.destroy()
            value = self.game.collect(coin.big)
            if coin.big:
                self.say(f"+{value} coins!", 2)

    def sync_shop(self):
        """Create the windows for whatever has been bought."""
        for kind in g.DECOR:
            if kind in self.game.owned and kind not in self.decor:
                s = Sprite(self.root, self.picture(ITEMS, kind + ".png"))
                x = self.game.decor.get(kind) or random.randint(self.left + 80, self.right - 80)
                x = min(max(x, self.left + 40), self.right - 40)
                self.game.decor[kind] = x
                s.move(x, self.floor(s))
                s.canvas.config(cursor="sb_h_double_arrow")
                s.canvas.bind("<B1-Motion>", lambda e, s=s, k=kind: self.drag_decor(e, s, k))
                s.canvas.bind("<Button-3>", lambda e: self.menu())
                self.decor[kind] = s
        if "snail" in self.game.owned and not self.snail:
            self.snail = Sprite(self.root, self.picture(ITEMS, "snail_0.png"))
            self.snail.facing, self.snail.goal = 1, random.randint(self.left, self.right)
            self.snail.move(self.left + 60, self.floor(self.snail))

    def drag_decor(self, event, sprite, kind):
        if not self.overlay:
            x = min(max(event.x_root, self.left + 20), self.right - 20)
            self.game.decor[kind] = x
            sprite.move(x, self.floor(sprite))

    def move_snail(self):
        s = self.snail
        landed = [c for c in self.coins if c.y >= self.floor(c) - 1]
        if landed:
            s.goal = min(landed, key=lambda c: abs(c.x - s.x)).x
        elif abs(s.goal - s.x) < 2:
            if random.random() > 0.003:               # mostly rests, sometimes wanders
                return
            s.goal = random.randint(self.left + 40, self.right - 40)
        if self.ticks % 3:
            return
        step = max(-3.0, min(3.0, s.goal - s.x))
        if abs(step) > 0.5:
            s.facing = 1 if step > 0 else -1
        name = "snail_%d.png" % (self.ticks // 12 % 2)
        key = ("flip", name, s.facing)
        if key not in self.cache:
            img = self.picture(ITEMS, name)
            self.cache[key] = img if s.facing > 0 else self.mirrored(img)
        s.set_image(self.cache[key])
        s.move(s.x + step, self.floor(s))
        for c in landed:
            if abs(c.x - s.x) < 20:
                self.collect(c)

    def move_items(self):
        for p in self.pellets[:]:
            floor = self.floor(p)
            if p.y < floor:
                p.move(p.x + math.sin(self.ticks / 7 + p.phase) * 0.6, min(p.y + 1.6, floor))
            else:
                p.landed += 1
                if p.landed > 8000 / TICK_MS:          # uneaten food dissolves
                    self.pellets.remove(p)
                    p.destroy()
        for c in self.coins:
            falling = c.y < self.floor(c)
            frame = self.ticks // 4 % 4 if falling else 0
            c.set_image(self.picture(ITEMS, "%s_%d.png" % ("bigcoin" if c.big else "coin", frame)))
            c.move(c.x, min(c.y + 2.0, self.floor(c)))
        if self.snail:
            self.move_snail()

    # ------------------------------------------------------------ the fish
    def mouth_offset(self, facing):
        dx = self.mouth[0] - self.half[0]
        return dx * facing, self.mouth[1] - self.half[1]

    def choose_goal(self, now):
        """Where the fish wants to be and how fast."""
        x, y = self.fish.x, self.fish.y
        hx, hy = self.half
        lo_x, hi_x = self.left + hx, self.right - hx
        lo_y, hi_y = self.top + hy, self.bottom - hy
        if self.game.sick:
            if abs(x - self.target[0]) < 5 or self.mode != "sick":
                self.mode, self.target = "sick", (random.uniform(lo_x, hi_x), hi_y)
            return self.target, 0.6
        if self.pellets and self.game.wants_food():
            self.mode = "chase"
            p = min(self.pellets, key=lambda p: math.hypot(p.x - x, p.y - y))
            # Turn only for food clearly behind the centre; otherwise the mouth
            # offset flips sides with the fish and it spins under the pellet.
            facing = 1 if p.x - x > 20 else -1 if p.x - x < -20 else self.facing
            self.chase_way = facing
            mx, my = self.mouth_offset(facing)
            if math.hypot(x + mx - p.x, y + my - p.y) < 14:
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
                    px, py = self.root.winfo_pointerxy()
                    self.target = (px - 90 if px > x else px + 90, py)
                else:
                    self.target = (random.uniform(lo_x, hi_x), random.uniform(lo_y, hi_y))
                self.target = (min(max(self.target[0], lo_x), hi_x), min(max(self.target[1], lo_y), hi_y))
        if self.mode == "swim" and math.hypot(self.target[0] - x, self.target[1] - y) < 12:
            self.mode_until = now
        if self.mode == "idle":
            return (self.target[0], self.target[1] + math.sin(now * 2) * 6), 0.5
        if self.mode == "sleep":
            return self.target, 0.35
        return self.target, 2.2

    def eat(self, pellet, now):
        self.pellets.remove(pellet)
        pellet.destroy()
        self.eat_until = now + 0.45
        if self.game.eat():
            self.say(f"I grew into a {self.game.stage}!", 5)
            self.refresh_fish()
        self.vx += 3 * self.facing                    # the lunge
        self.bubbles.puff(self.mouth_point, random.randint(2, 3), gap=6)

    def move_fish(self, now):
        if self.dragging:
            self.animate(now)
            return
        (tx, ty), speed = self.choose_goal(now)
        dx, dy = tx - self.fish.x, ty - self.fish.y
        dist = math.hypot(dx, dy) or 1
        want = min(speed, dist / 8)
        ease = 0.18 if self.mode == "chase" else 0.07
        self.vx += (dx / dist * want - self.vx) * ease
        self.vy += (dy / dist * want - self.vy) * ease
        if self.mode == "chase":
            way = self.chase_way
        else:
            way = 1 if self.vx > 0.35 else -1 if self.vx < -0.35 else self.facing
        if way != self.facing and not self.turn_queue:
            t = self.frames["turn"]
            self.turn_queue = [t[self.facing][0], t[self.facing][1], t[way][1], t[way][0]]
            self.facing = way
            if not self.game.sick and random.random() < 0.4:      # flick of the tail
                self.bubbles.puff(self.tail_point, random.randint(1, 2))
        hx, hy = self.half
        low = self.bottom - hy
        if self.mode == "chase":                      # dip far enough to eat off the floor
            low = max(low, self.bottom - self.mouth_offset(self.facing)[1] - 6)
        x = min(max(self.fish.x + self.vx, self.left + hx), self.right - hx)
        y = min(max(self.fish.y + self.vy, self.top + hy), max(low, min(self.fish.y, low + 4)))
        self.animate(now)
        self.fish.move(x, y)

    def animate(self, now):
        if self.turn_queue:
            self.fish.set_image(self.turn_queue[0])
            if self.ticks % 2:
                self.turn_queue.pop(0)
            return
        if self.game.sick:
            anim, step = "sick", 0.6
        else:
            fast = now < self.eat_until or self.mode == "chase" or self.dragging
            anim, step = "swim", 0.05 if fast else 0.22 if self.mode == "sleep" else 0.1
        frames = self.frames[anim][self.facing]
        self.phase = (getattr(self, "phase", 0.0) + TICK_MS / 1000 / step) % 16
        self.fish.set_image(frames[int(self.phase) % len(frames)])

    # ------------------------------------------------------------ menu and shop
    def menu(self):
        m = tk.Menu(self.root, tearoff=0)
        game = self.game
        m.add_command(label=f"{game.mood}  -  {game.coins} coins", state="disabled")
        m.add_command(label=game.progress(), state="disabled")
        m.add_separator()
        m.add_command(label=f"Feeder  ({self.hotkey_label()})", command=self.toggle_feeder)
        if game.sick:
            m.add_command(label=f"Give medicine  ({min(g.MEDICINE, game.coins)} coins)", command=self.cure)
        shop = tk.Menu(m, tearoff=0)
        for title, goods in (("Fish", g.FISH), ("Upgrades", g.UPGRADES), ("Decorations", g.DECOR)):
            aisle = tk.Menu(shop, tearoff=0)
            for key, (label, price) in goods.items():
                if key in game.owned:
                    aisle.add_command(label=f"{label}  -  owned", state="disabled")
                else:
                    aisle.add_command(label=f"{label}  -  {price} coins", command=lambda k=key: self.buy(k),
                                      state="normal" if game.coins >= price else "disabled")
            shop.add_cascade(label=title, menu=aisle)
        m.add_cascade(label="Shop", menu=shop)
        fish = tk.Menu(m, tearoff=0)
        for key, (label, _) in g.FISH.items():
            if key in game.owned:
                mark = "• " if key == game.fish else "   "
                fish.add_command(label=mark + label, command=lambda k=key: self.choose(k))
        m.add_cascade(label="My fish", menu=fish)
        m.add_separator()
        m.add_command(label="Change shortcut...", command=self.ask_shortcut)
        m.add_command(label="Show" if self.user_hidden else "Hide", command=self.toggle_hidden)
        m.add_command(label="Quit", command=self.quit)
        self.open_menu = m
        self.root.focus_force()                       # so clicking elsewhere closes the menu
        m.tk_popup(*self.root.winfo_pointerxy())

    def cure(self):
        if self.game.cure():
            self.say("Much better. Now I'm hungry!", 4)
            self.persist()

    def buy(self, key):
        if self.game.buy(key):
            self.sync_shop()
            self.refresh_fish()
            self.persist()

    def choose(self, key):
        self.game.choose(key)
        self.refresh_fish()

    def ask_shortcut(self):
        self.stop_feeding()
        d = tk.Toplevel(self.root)
        d.title("Feeder shortcut")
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
                    self.shell.rebind(text)

        d.bind("<KeyPress>", pressed)
        d.geometry("+%d+%d" % ((self.left + self.right) / 2 - 180, (self.top + self.bottom) / 2 - 80))
        d.focus_force()

    # ------------------------------------------------------------ showing and hiding
    def windows(self):
        items = list(self.decor.values()) + ([self.snail] if self.snail else []) + self.bubbles.sprites
        return [s.win for s in items + self.pellets + self.coins + [self.fish]]

    def raise_all(self):
        if self.overlay:
            self.overlay.lift()
        for w in self.windows():
            w.lift()
        if self.bubble:
            self.bubble.lift()

    def toggle_hidden(self):
        self.user_hidden = not self.user_hidden
        self.update_visibility()

    def update_visibility(self):
        hide = self.user_hidden or win.fullscreen_busy()
        if hide == self.hidden:
            return
        self.hidden = Sprite.hidden = hide
        if hide:
            self.stop_feeding()
            self.bubbles.clear()
            if self.bubble:
                self.bubble.withdraw()
        for w in self.windows():
            w.withdraw() if hide else w.deiconify()

    # ------------------------------------------------------------ main loop
    def handle_shell(self):
        try:
            while True:
                event = self.shell.events.get_nowait()
                if event[0] == "hotkey":
                    self.toggle_feeder()
                elif event[0] == "hello":              # launched a second time
                    if self.user_hidden:
                        self.toggle_hidden()
                    self.raise_all()
                    self.say("I'm already here!", 3)
                elif event[0] == "menu":
                    self.root.after(1, self.menu)     # the menu blocks, keep the loop running
                elif event[0] == "bound":
                    _, ok, text = event
                    if ok:
                        self.game.hotkey = text
                        self.persist()
                    else:
                        self.say(f"Another app uses {text}.\nRight-click me to change the shortcut.", 8)
        except queue.Empty:
            pass

    def rules(self, now):
        for event in self.game.tick(now, away=self.hidden and not self.user_hidden):
            if event in ("coin", "bigcoin"):
                self.drop_coin(event == "bigcoin")
            elif event == "hungry":
                self.shell.notify("Your betta is hungry", f"Press {self.hotkey_label()} to feed it.")
                self.nag_at = 0
            else:
                self.shell.notify("Your betta is sick", "Right-click it and give it medicine.")
                self.nag_at = 0
        if (self.game.sick or self.game.hunger >= g.HUNGRY) and now >= self.nag_at:
            self.nag_at = now + 60
            self.say("I need medicine..." if self.game.sick else "I'm hungry!", 5)

    def loop(self):
        try:
            self.ticks += 1
            now = time.time()
            self.handle_shell()
            if self.ticks % 25 == 0:
                self.update_visibility()
            self.rules(now)
            if self.overlay and (win.key_down(0x1B) or now - self.feeder_clock > FEEDER_TIMEOUT):
                self.stop_feeding()
            if not self.hidden:
                self.move_items()
                self.move_fish(now)
                self.breathe(now)
                self.bubbles.update(self.top)
                if self.ticks % 50 == 0:
                    self.raise_all()
                if self.bubble and self.bubble.state() == "normal":
                    if now > self.bubble_until:
                        self.bubble.withdraw()
                    else:
                        self.place_bubble()
            if self.ticks % 250 == 0:
                self.persist()
        except Exception:
            log(traceback.format_exc())
        self.root.after(TICK_MS, self.loop)

    def persist(self):
        try:
            self.game.save(SAVE)
        except OSError:
            log(traceback.format_exc())

    def quit(self):
        self.persist()
        self.shell.stop()
        self.root.destroy()


def demo(app):
    """Scripted try-out for testing: everything bought, hungry fish, three pellets."""
    game = app.game
    game.owned |= set(g.CATALOG)
    game.xp, game.coins, game.hunger, game.sick, game.fish = 60, 999, float(g.HUNGRY), False, "blue"
    app.sync_shop()
    app.refresh_fish()
    cx, cy = (app.left + app.right) // 2, (app.top + app.bottom) // 2
    app.root.after(2000, app.toggle_feeder)
    for i, x in enumerate((cx - 300, cx + 300, cx)):
        app.root.after(3000 + i * 400, app.drop, x, cy - 200)
    for i in range(3):
        app.root.after(5000 + i * 300, app.drop_coin)
    app.root.after(6000, app.drop_coin, True)
    app.root.after(9000, app.stop_feeding)


def main():
    sys.excepthook = lambda *e: log("".join(traceback.format_exception(*e)))
    if not win.single_instance("BettaTankDemo" if DEMO else "BettaTank"):
        if not DEMO:
            win.wake_running()                        # only one betta at a time
        return
    win.dpi_aware()
    root = tk.Tk()
    root.withdraw()
    root.report_callback_exception = lambda *e: log("".join(traceback.format_exception(*e)))
    app = App(root)
    if DEMO:
        demo(app)
    root.mainloop()


if __name__ == "__main__":
    main()

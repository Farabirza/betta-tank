"""The main window: a logbook lying open on the desktop.  Its ribbons are the list of pages, and each page
fills the two halves of the book.  Everything but the small boxes (names, confirming, fish codes) is in here.

Light on purpose: built when you open it, destroyed when you close it, no animation.  It looks once a
second for what changed and leaves the rest alone, and does nothing while the window is out of sight."""
import os
import time
import tkinter as tk
from tkinter import ttk

import arena
import filming
import contest
import game as g
import genes
import heritage
import legacy
import mytank
import outing
import pages
import paper
import paths
import win
from paper import AT, BOLD, CARD, FONT, GLASS, HEAD, INK, PAPER, RIBBONS, SEA, SMALL, SOFT, TITLE, VIEW, WINDOW, Press, button, card, label
from sprite import KEY

TABS = [("today", "Today"), ("fish", "Fish"), ("food", "Food"), ("decor", "Decor"), ("upgrades", "Upgrades"), ("helpers", "Helpers")]
# the list on the left; a group with several pages has them as tabs at the top
GROUPS = (("My fish", ("fish", "pairs", "care", "family", "hall")), ("Shop", ("shop",)), ("Quests", ("quests", "rank")),
          ("Competition", ("train", "cup", "race", "show", "trip")), ("Collection", ("book",)), ("Wallpapers", ("wall",)), ("Tank", ("tank",)), ("Film", ("film",)))
PAGES = (("fish", "All fish"), ("pairs", "Pairs"), ("care", "Fish care"), ("family", "Family"), ("hall", "Hall of Fame"), ("shop", "Shop"), ("quests", "Quests"), ("rank", "Aquarium rank"), ("train", "Training"),
         ("cup", "Tournament"), ("race", "Races"), ("show", "Fish show"), ("trip", "Expedition"), ("book", "Collection"), ("wall", "Wallpapers"), ("tank", "Tank"), ("film", "Film"))
NOT_SANDBOX = ("shop", "quests", "train", "cup", "race", "trip", "pairs", "care", "show", "family", "hall", "rank")
SKILL_ART = {"harvest": "wafer", "composter": "algae_0", "guard": "crab_0", "bounty": "coin_silver_0",      # what a collector
             "treasure": "chest", "fetcher": "bottle", "lucky": "coin_gold_0"}                             # can learn, pictured
HELPER_SAYS = {"snail": "Collects coins", "hermit": "A bit faster", "ghostcrab": "Very fast",      # in a few words, on its card
               "prawn": "Fastest, leaps at falling coins", "harvest": "Algae taken by you or a collector becomes wafers",
               "guard": "Chases the mud crab off", "treasure": "Now and then digs something up",
               "composter": "A patch sometimes gives two wafers", "bounty": "Earns you the crab bounty",
               "fetcher": "Gets a chest or bottle you would miss", "lucky": "Sometimes doubles a coin it picks up"}
WORKING = "\u2713  Working"                  # the collector that is out
CONTENT = {"fish": pages.MyFish, "quests": pages.Quests, "train": arena.Training, "cup": arena.Tournament, "race": arena.Races,
           "pairs": pages.Pairs, "care": pages.FishCare, "wall": pages.Wallpapers, "book": pages.Book, "show": pages.Show, "trip": outing.Expedition, "film": filming.Film,
           "family": heritage.Family, "hall": heritage.Hall, "rank": heritage.Rank}
ROWS = 2                                     # of cards on a page of the shop


class Piece:
    """Something to press or read on the cover: a picture with a text on it.  Works like a button."""

    def __init__(self, menu, art, at, text="", command=None, font=BOLD, fill="#faf3e0", text_at=None):
        self.menu, self.art, self.at, self.command = menu, art, at, command
        self.values = {"text": text, "state": "normal"}
        self.on = self.over = False
        body = menu.body
        self.item = body.create_image(*at, anchor="nw")
        image = paper.art(menu.app, art)
        x, y = text_at or (image.width() / 2, image.height() / 2 - 1)
        self.fill, self.words = fill, body.create_text(at[0] + x, at[1] + y, font=font, fill=fill, anchor="w" if text_at else "center")
        for item in (self.item, self.words):
            body.tag_bind(item, "<Button-1>", lambda e: self.invoke())
            body.tag_bind(item, "<Enter>", lambda e: self.point(True))
            body.tag_bind(item, "<Leave>", lambda e: self.point(False))
        self.draw()

    def __getitem__(self, key):
        return self.values[key]

    cget = __getitem__

    def config(self, **kw):
        if {**self.values, **kw} != self.values:
            self.values.update(kw)
            self.draw()

    def point(self, over):
        self.over = over
        self.menu.body.config(cursor="hand2" if over and self.command and self["state"] == "normal" else "")
        self.draw()

    def picture(self):
        return self.art, self.at

    def draw(self):
        body, (art, at) = self.menu.body, self.picture()
        body.itemconfig(self.item, image=paper.art(self.menu.app, art))
        body.coords(self.item, *at)
        body.itemconfig(self.words, text=self["text"])

    def invoke(self):
        if self.command and self["state"] == "normal":
            self.menu.app.sfx("click")
            self.command()


class Ribbon(Piece):
    """A page marker: it slides out a little under the cursor, and the open one is part of its page."""

    def __init__(self, menu, name, command):
        self.key = "ribbon_" + name.lower().replace(" ", "_")
        super().__init__(menu, self.key, RIBBONS["at"][name], name, command, text_at=(RIBBONS["icon"] + 27, RIBBONS["high"] / 2 - 1))

    def picture(self):
        x, y = self.at
        if self.on:
            return self.key + "_on", (-10, y - 10)
        if self["state"] != "normal":
            return self.key + "_dim", self.at
        return (self.key + "_over", (x - 4, y)) if self.over else (self.key, self.at)

    def draw(self):
        super().draw()
        body, (art, (x, y)) = self.menu.body, self.picture()
        body.coords(self.words, (0 if self.on else x) + RIBBONS["icon"] + 27, self.at[1] + RIBBONS["high"] / 2 - 1)
        body.itemconfig(self.words, fill=INK if self.on else self.fill if self["state"] == "normal" else "#8d8f98")
        for item in (self.item, self.words):                     # the open one lies on the cover, the others stick out from under it
            body.tag_raise(item) if self.on else body.tag_lower(item, "book")


class GameMenu(pages.Pictures):
    def __init__(self, app, page="shop", pet=None):
        self.app = app
        self.page, self.tab = page, "today"
        self.last = {}                       # group -> the page of it you looked at last
        self.tabs = {}                       # page -> its tab at the top, on a page that has them
        self.album = "types"                 # the open tab of the Collection
        self.relative = 0                    # whose family was looked at last
        self.sig = self.content = None
        self.pending = []                    # (label, fish, stage) still being painted
        self.canvas = self.drawn = None      # the scrolling cards, and which page and tab they are
        self.pics = {}                       # previews, freed when the window closes
        self.win = mytank.box(app, "Betta Tank")
        self.win.overrideredirect(True)
        self.win.configure(bg=KEY)
        self.win.attributes("-transparentcolor", KEY)
        self.win.bind("<MouseWheel>", self.wheel)
        self.spread, self.spreads = 0, 1     # which pages of the shop's cards are open
        self.build_frame()
        self.show(page, pet)
        mytank.centre(app, self.win)
        self.stay_reachable()
        self.shadow = win.Shadow(self.win, os.path.join(paths.BUNDLE, "sprites", "book", "shadow.bin"), WINDOW, paper.MARGIN)
        self.win.after(1000, self.tick)

    # ------------------------------------------------------------ frame
    def alive(self):
        return bool(self.win.winfo_exists())

    def build_frame(self):
        app = self.app
        paper.install(app.root)
        self.body = tk.Canvas(self.win, width=WINDOW[0], height=WINDOW[1], bg=KEY, highlightthickness=0, bd=0)
        self.body.pack()
        self.body.create_image(*AT, image=paper.art(app, "book"), anchor="nw", tags="book")
        self.nav = {}
        for name, keys in GROUPS:
            self.nav[name] = Ribbon(self, name, lambda n=name, k=keys: self.show(self.last.get(n, k[0])))
        self.photo = Ribbon(self, "Take a photo", app.take_photo)
        self.hide = Ribbon(self, "Hide tank", app.toggle_hidden)
        self.allow_photo()
        self.seal = self.body.create_image(0, 0, image=paper.art(app, "seal"), state="hidden")      # a reward is waiting to be claimed
        self.body.tag_bind(self.seal, "<Button-1>", lambda e: self.nav["Quests"].invoke())
        self.album_seal = self.body.create_image(0, 0, image=paper.art(app, "seal"), state="hidden")      # the same, in the Collection
        self.body.tag_bind(self.album_seal, "<Button-1>", lambda e: self.open_rewards())
        self.coins = Piece(self, "tag", RIBBONS["tag"], font=("Segoe UI", -16, "bold"), fill="#2f2408", text_at=(38, 18))
        self.sandbox = Piece(self, "plaque", RIBBONS["plaque"], command=lambda: app.set_sandbox(not app.game.sandbox))
        self.close = Piece(self, "close", RIBBONS["close"], command=self.win.destroy)
        for item in ("book", self.coins.item, self.coins.words):               # hold the book by its cover to move it
            self.body.tag_bind(item, "<Button-1>", self.grab)
            self.body.tag_bind(item, "<B1-Motion>", self.drag)
        self.blank()

    def blank(self):
        """An empty spread: `left` and `right` are its pages."""
        x, y, x1, y1 = VIEW
        self.view = tk.Canvas(self.body, width=x1 - x, height=y1 - y, bg=PAPER, highlightthickness=0, bd=0)
        self.view.create_image(-x, -y, image=paper.art(self.app, "book"), anchor="nw")
        self.left, self.right = tk.Frame(self.view, bg=PAPER), tk.Frame(self.view, bg=PAPER)
        for page, (left, top, w, h) in ((self.left, paper.LEFT), (self.right, paper.RIGHT)):
            page.place(x=left, y=top, width=w, height=h)
            page.pack_propagate(False)

    @property
    def waiting(self):
        """Is the seal on the Quests ribbon?"""
        return self.body.itemcget(self.seal, "state") != "hidden"

    def grab(self, event):
        self.held = event.x_root - self.win.winfo_x(), event.y_root - self.win.winfo_y()

    def drag(self, event):
        self.win.geometry("+%d+%d" % (event.x_root - self.held[0], event.y_root - self.held[1]))

    def stay_reachable(self):
        """On a small screen the top must show, with the close button."""
        self.win.update_idletasks()
        self.win.geometry("+%d+%d" % (self.win.winfo_x(), max(self.app.top, self.win.winfo_y())))

    def allow_photo(self):
        """A tank hidden from the menu would come out empty."""
        self.photo.config(state="disabled" if self.app.user_hidden else "normal")
        self.hide.config(text="Show tank" if self.app.user_hidden else "Hide tank")

    def show(self, page, pet=None):
        """Open a page; on My fish, with this fish picked."""
        if page != self.page or not self.sig:
            self.page, self.spread = page, 0
            self.app.sfx("page")
            self.refresh(force=True)
        if pet and isinstance(self.content, pages.MyFish):
            self.content.pick(pet)

    def wheel(self, event):
        """Scroll whatever is under the cursor, or else the page."""
        w = self.win.winfo_containing(event.x_root, event.y_root)
        if isinstance(w, ttk.Treeview):                      # the fish list scrolls itself
            return
        while w and not hasattr(w, "scrolls"):
            w = w.master
        canvas = w or self.canvas
        if canvas and canvas.scrolls():
            canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        elif self.spreads > 1 and not canvas:
            self.turn(-1 if event.delta > 0 else 1)

    def turn(self, by):
        """To the next two pages of cards, or back."""
        to = max(0, min(self.spreads - 1, self.spread + by))
        if to != self.spread:
            self.spread = to
            self.app.sfx("page")
            self.refresh(force=True)

    # ------------------------------------------------------------ redraw
    def state(self):
        game = self.app.game
        if self.page in CONTENT:                             # these keep themselves up to date
            return self.page, game.sandbox
        prices = [o["price"] for o in game.daily] + [game.price(k) for k in (*g.FISH, g.MYSTERY)]
        prices += [t[1] for t in g.TREATS.values()] + [s[1] for s in g.SNACKS.values()] + [c[1] for c in g.CATALOG.values()] + [game.room_price]
        prices += [g.PELLET_PRICE]
        prices += [game.restock_price] if game.restock_price else []
        afford = sum(game.coins >= p for p in prices)      # a coin more only matters if it buys something
        return (self.page, self.tab, self.spread, len(game.book["combos"]), game.sandbox, afford, tuple(sorted(game.bought.items())), len(game.fish), game.capacity,
                tuple(sorted(game.owned)), tuple(sorted(game.food.items())), tuple(sorted(game.packs.items())), tuple(sorted(game.snacks.items())), tuple(id(o) for o in game.daily),
                (game.daily_background or {}).get("key"), game.restocked, game.size, game.hostile, game.invaders, game.sound, game.sfx, game.hotkey, game.food_key,
                game.show_names, game.surprises, game.auto_breed, tuple(sorted(game.helpers)), game.pellets, tuple(game.decor_out), tuple(sorted(game.decor_off)), tuple(k for k in g.TROPHY_DECOR if game.decor_lock(k)), game.feeder_out, game.theme_mode, len(game.backgrounds))

    def refresh(self, force=False):
        game = self.app.game
        game.refresh_daily(time.time())
        if game.sandbox and self.page in NOT_SANDBOX:        # nothing is for sale there, and no shows
            self.page = "fish"
        self.coins.config(text="Sandbox" if game.sandbox else f"{game.coins - self.app.unseen_prize()} coins")
        self.sandbox.config(text="Back to my tank" if game.sandbox else "Try the sandbox")
        waiting = 0 if game.sandbox else sum(p.ill and not p.care_until for p in game.own)
        sig = self.state()
        if sig != self.sig or force:
            self.sig = sig
            self.redraw()
        elif self.content:
            self.content.refresh()
        x, y = self.nav["Quests"].at
        self.body.coords(self.seal, x + 126, y + 22)
        self.body.itemconfig(self.seal, state="normal" if (game.unpaid or legacy.reached(game) > game.rank) and not game.sandbox else "hidden")
        self.body.tag_raise(self.seal)
        x, y = self.nav["Collection"].at
        self.body.coords(self.album_seal, x + 150, y + 10)        # a longer word: beside it
        self.body.itemconfig(self.album_seal, state="normal" if game.ready_rewards() else "hidden")
        self.body.tag_raise(self.album_seal)
        if not self.app.training():                          # it would give away how the session ends
            count = f"  ({waiting})" if waiting else ""
            self.nav["My fish"].config(text="My fish" + count)
            if "care" in self.tabs:
                self.tabs["care"].config(text="Fish care" + count)
        self.hang_pictures()

    def open_rewards(self):
        """The Collection, where there is something to claim."""
        self.album = "rewards"
        self.show("book")
        self.refresh(force=True)             # it may have been open on another tab

    def redraw(self):
        """Build the page out of sight, then swap it in, so the old one never blinks away."""
        game, old = self.app.game, self.view
        at = self.canvas.yview()[0] if self.canvas and self.drawn == (self.page, self.tab) else 0.0
        self.canvas, self.content, self.pending = None, None, []
        self.drawn = (self.page, self.tab)
        self.spreads = 1
        for name, keys in GROUPS:
            ribbon, on = self.nav[name], self.page in keys
            blocked = game.sandbox and all(k in NOT_SANDBOX for k in keys)
            if on:
                self.last[name], group = self.page, (name, keys)
            ribbon.on = on
            ribbon.values["state"] = "disabled" if blocked else "normal"
            ribbon.draw()
        self.blank()
        self.tabs = {}
        if self.page in CONTENT:
            self.title(group[0])
            if len(group[1]) > 1:
                self.tabs = self.tab_bar([(k, dict(PAGES)[k]) for k in group[1]], self.page, self.show, game.sandbox and NOT_SANDBOX)
            self.content = CONTENT[self.page](self, self.left)
            self.canvas = getattr(self.content, "canvas", None)
        elif self.page == "tank":
            self.tank_page()
        else:
            self.shop_page()
        self.view.place(x=AT[0] + VIEW[0], y=AT[1] + VIEW[1])
        if self.canvas and at:                               # stay where you had scrolled to
            self.body.update_idletasks()
            self.canvas.fit()
            self.canvas.yview_moveto(at)
        old.destroy()

    def tick(self):
        if not self.alive():
            return
        if self.win.winfo_viewable():        # you can open it while the tank is hidden
            self.refresh()
            self.shadow.stay_behind()
        self.win.after(1000, self.tick)

    # ------------------------------------------------------------ pieces
    def title(self, text, sub=""):
        label(self.left, text, font=TITLE, anchor="w", pady=0).pack(fill="x")
        if sub:
            label(self.left, sub, fg=SOFT, font=SMALL, anchor="w").pack(fill="x", pady=(0, 6))

    def sketch(self, parent):
        """Something drawn at the foot of a page that has the room."""
        drawn = tk.Label(parent, image=paper.art(self.app, "sketch"), bg=PAPER, bd=0)
        drawn.place(relx=.5, rely=1, anchor="s")
        drawn.lower()
        return drawn

    def heading(self, parent, text, note=""):
        label(parent, text, fg=SEA, font=HEAD, anchor="w", pady=0).pack(fill="x")
        if note:
            label(parent, note, fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(0, 6))

    def tab_bar(self, tabs, chosen, pick, blocked=()):
        """Tabs at the top of the page.  Returns {key: its button}."""
        bar, made = tk.Frame(self.left, bg=PAPER), {}
        bar.pack(fill="x", pady=(0, 8))
        for key, text in tabs:
            made[key] = Press(bar, text, lambda k=key: pick(k), not (blocked and key in blocked), "sea" if key == chosen else "plain")
            made[key].pack(side="left", padx=(0, 3))
        return made

    def cards(self, items, across=2):
        """items: (title, detail, button text, command, enabled, picture, and maybe the (text, command, enabled) of a second button), laid out over both pages, and as
        many more as it takes.  The picture is an image, a text, or (fish, stage) for one that may still
        have to be painted."""
        each = across * ROWS
        self.spreads = max(1, -(-len(items) // (2 * each)))
        self.spread = min(self.spread, self.spreads - 1)
        items = items[self.spread * 2 * each:][:2 * each]
        if self.spreads > 1:
            row = tk.Frame(self.right, bg=PAPER)
            row.pack(side="bottom", fill="x", pady=(8, 0))
            button(row, "Next page  \u203a", lambda: self.turn(1), self.spread < self.spreads - 1, gold=False).pack(side="right")
            label(row, f"{self.spread + 1} of {self.spreads}", fg=SOFT, font=SMALL).pack(side="right", padx=10)
            button(row, "\u2039  Back", lambda: self.turn(-1), self.spread > 0, gold=False).pack(side="right")
        for page, part in ((self.left, items[:each]), (self.right, items[each:])):
            self.grid(page, part, across)

    @staticmethod
    def room(page):
        """How high something more may be on this page."""
        used = 0
        for child in page.pack_slaves():
            pad = child.pack_info()["pady"]
            used += child.winfo_reqheight() + (sum(pad) if isinstance(pad, tuple) else 2 * pad)
        return int(page.place_info()["height"]) - used

    def fitted(self, page, items, across):
        """Cards with pictures as large as the page has room for, so that every button shows."""
        for h in (76, 64, 52, 40, 28):
            waiting = len(self.pending)
            grid = self.grid(page, items, across, h=h)
            page.update_idletasks()
            if self.room(page) >= 0 or h == 28:
                return
            grid.destroy()
            del self.pending[waiting:]

    def grid(self, page, items, across, w=150, h=76):
        wide = 460 // across
        grid = tk.Frame(page, bg=PAPER)
        grid.pack(fill="x")
        for n, (title, detail, text, command, enabled, *pic) in enumerate(items):
            box = card(grid, padx=9, pady=8)
            box.outer.grid(row=n // across, column=n % across, padx=3, pady=4, sticky="nsew")
            if pic:
                holder = tk.Frame(box, bg=GLASS, height=h + 8, highlightthickness=1, highlightbackground="#b9cfc4")
                holder.pack(fill="x", pady=(0, 6))
                holder.pack_propagate(False)
                art = pic[0]
                shown = tk.Label(holder, bg=GLASS, fg=SOFT, font=("Segoe UI", -22, "bold"))
                shown.pack(expand=True)
                if isinstance(art, tuple):
                    shown.config(text="Painting...", font=FONT)
                    self.pending.append((shown, *art, h - 6))
                elif art is None or isinstance(art, str):
                    shown.config(text=art or "?")
                else:
                    shown.config(image=art)
            label(box, title, font=BOLD, wraplength=wide - 34, justify="left", anchor="w").pack(fill="x")
            label(box, detail, fg=SOFT, font=SMALL, wraplength=wide - 34, justify="left", anchor="nw").pack(fill="both", pady=(0, 6), expand=True)
            if text:
                row = tk.Frame(box, bg=box["bg"])
                row.pack(fill="x", side="bottom")
                first = (Press(row, text, command, enabled, "sea") if text == WORKING else button(row, text, command, enabled))
                first.pack(fill="x", side="left", expand=True)
                for more, also, can in pic[1:]:
                    button(row, more, also, can, gold=False).pack(fill="x", side="left", expand=True, padx=(4, 0))
        for c in range(across):
            grid.columnconfigure(c, weight=1, uniform="card")
        return grid

    def hang_pictures(self):
        """Put up each picture as soon as it is painted, touching nothing else on the page."""
        for entry in self.pending[:]:
            shown, pet, stage, high = entry
            image = self.thumb(pet, 150, high, stage)
            if image:
                shown.config(image=image, text="")
                self.pending.remove(entry)

    def type_art(self, kind):
        folder = paths.art_dir(f"types/{kind}")
        stage = "adult" if os.path.isdir(os.path.join(folder, "adult")) else "baby"
        return self.fit(("type", kind), os.path.join(folder, stage, "swim_0.png"))

    def silhouette(self, kind, colour="#16110f"):
        """Only the shape of a type, for one that nobody has seen the colours of yet."""
        key = "outline", kind, colour
        if key not in self.pics:
            source = self.type_art(kind)
            shape = tk.PhotoImage(master=self.win, width=source.width(), height=source.height())
            for y in range(source.height()):
                run = None
                for x in range(source.width() + 1):
                    there = x < source.width() and not source.transparency_get(x, y)
                    if there and run is None:
                        run = x
                    elif not there and run is not None:
                        shape.put(colour, to=(run, y, x, y + 1))
                        run = None
            self.pics[key] = shape
        return self.pics[key]

    @staticmethod
    def item_file(name):
        return os.path.join(paths.BUNDLE, "sprites", "items", name + ".png")

    def item_art(self, name):
        """A larger picture of its own if there is one."""
        return self.fit(("shop", name), self.item_file(name + "_shop")) or self.fit(("item", name), self.item_file(name))

    def pick_tab(self, key):
        self.tab, self.spread = key, 0
        self.refresh(force=True)

    # ------------------------------------------------------------ shop
    def restock_bar(self):
        """Under today's fish: pay for other ones, and another wallpaper."""
        game, price = self.app.game, self.app.game.restock_price
        bar = tk.Frame(self.left, bg=PAPER)
        bar.pack(side="bottom", fill="x", pady=(6, 0))
        left = len(g.RESTOCK) - game.restocked
        Press(bar, f"Refresh  -  {price} coins" if price else "Refreshed for today", self.app.restock,
              bool(price) and game.coins >= price, "plain").pack(side="left")
        label(bar, f"New fish and wallpaper. {left} left today." if price else "Free new stock tomorrow.", fg=SOFT, font=SMALL,
              anchor="w").pack(side="left", padx=(10, 0))

    def shop_page(self):
        app, game = self.app, self.app.game
        note = {"decor": f"{len(game.decor_out)} of {g.MAX_DECOR} in the tank, {len(game.decor_working)} effects on.",
                "helpers": "Someone to pick up your coins, and what to teach them."}
        self.title("Shop", note.get(self.tab, "New fish arrive every day."))
        self.tab_bar(TABS, self.tab, self.pick_tab)
        if self.tab == "helpers":
            self.helpers_page()
            return
        coins = game.coins
        items = []
        if self.tab == "today":
            for offer in game.daily:
                pet = g.Pet(genes.type_of(offer["genes"]), "", genome=offer["genes"])
                items.append((pet.type_name, f"{offer['stage'].title()}  -  {offer['sex'].title()} "
                              f"{g.SIGNS[offer['sex']]}", f"Buy  -  {offer['price']} coins",
                              lambda o=offer: app.buy_daily(o), coins >= offer["price"],
                              (pet, offer["stage"])))
            self.restock_bar()
            if items:
                self.fitted(self.left, items, 2 if len(items) <= 4 else 3)
            else:
                label(self.left, "All sold. Refresh, or come back tomorrow." if game.restock_price else "All sold. Come back tomorrow.", pady=30).pack()
            sale = game.daily_background
            self.heading(self.right, "Wallpaper of the day", "It does something for your fish while it is on your desktop." if sale else "Come back tomorrow.")
            if sale:
                self.grid(self.right, [(g.BACKGROUNDS[sale["key"]][0], f"{g.WALL_EFFECTS[sale['key']][2]}  -  {sale['price']} coins", "Look...",
                                        lambda: self.show("wall"), True, self.fit(("bg", sale["key"]), paths.background_file(
                                            g.BACKGROUNDS[sale["key"]][2]), 420, 240))], 1, h=236)
            return
        elif self.tab == "fish":
            for kind, (called, _) in g.FISH.items():
                price = game.price(kind)
                have = sum(p.kind == kind for p in game.fish)
                items.append((called, f"you have {have}" if have else "colours are a surprise",
                              f"Buy  -  {price} coins", lambda k=kind: app.buy_fish(k), coins >= price,
                              self.silhouette(kind)))
            items.append(("Mystery Fish", "a baby that shows what it is when it grows up",
                          f"Buy  -  {g.MYSTERY_PRICE} coins", lambda: app.buy_fish(g.MYSTERY),
                          coins >= game.price(g.MYSTERY), self.silhouette(g.MYSTERY)))
        elif self.tab == "food":
            items.append((f"{game.pellet[1]} x{g.PELLET_PACK}", f"everyday food  -  you have {game.pellets}",
                          f"Buy  -  {g.PELLET_PRICE} coins", app.buy_pellets, coins >= g.PELLET_PRICE, self.item_art(
                              "pellet" if game.pellet[0] == g.PELLET else f"pellet_{game.pellet[0]}")))
            for kind, (called, price, pieces, effect) in ((k, t) for k, t in g.TREATS.items() if k not in g.FOUND):
                have = f"  -  you have {game.food[kind]}" if kind in game.food else ""
                left = game.packs_left(kind)
                today = f"  -  {left} left today"
                items.append((f"{called} x{pieces}", f"{effect}{have}{today}",
                              "Sold out today" if left == 0 else f"Buy  -  {price} coins",
                              lambda k=kind: app.buy_food(k), coins >= price and left != 0, self.item_art(kind)))
            for kind, (called, price, gain, _) in g.SNACKS.items():
                have = f"  -  you have {game.snacks[kind]}" if kind in game.snacks else ""
                left = game.packs_left(kind)
                items.append((called, f"restores {gain} stamina{have}  -  {left} left today",
                              f"Buy  -  {price} coins" if left else "Sold out today",
                              lambda k=kind: app.buy_snack(k), coins >= price and left > 0, self.item_art(kind)))
        elif self.tab == "decor":
            room = len(game.decor_out) < g.MAX_DECOR
            for kind, (called, price) in g.DECOR.items():
                if kind in game.owned:
                    out = kind in game.decor_out
                    gym, works = kind in g.GYM, game.decor_works(kind)
                    note = (("" if out else ", once it is back") if gym else "  -  switched off" if not works else "" if out else ", also while put away")
                    items.append((called, game.decor_words(kind) + note, "Put away" if out else "Put back",
                                  lambda k=kind, on=not out: app.show_decor(k, on), out or room, self.item_art(kind),
                                  *([] if gym else [("Effect off" if works else "Effect on", lambda k=kind, on=not works: app.set_decor_effect(k, on), True)])))
                elif game.decor_lock(kind):
                    items.append((called, f"{game.decor_words(kind)}.  {game.decor_lock(kind)} first.", f"Locked  -  {price} coins",
                                  None, False, self.item_art(kind)))
                elif kind not in g.GIFTS:                    # those come with the aquarium's rank
                    items.append((called, game.decor_words(kind), f"Buy  -  {price} coins",
                                  lambda k=kind: app.buy(k), coins >= price, self.item_art(kind)))
        else:
            items.append(("Bigger tank", f"{game.capacity} to {game.capacity + 1} fish",
                          f"Buy  -  {game.room_price} coins", app.buy_room, coins >= game.room_price, "+1 fish"))
            pellets = {row[0]: row for row in g.PELLETS}
            # one card for the pellets: the next stage to buy, or the best once you have them all
            stages = [row[0] for row in g.PELLETS[1:]]
            upcoming = next((k for k in stages if k not in game.owned), stages[-1])
            for key, (called, price) in g.UPGRADES.items():
                if (key in pellets and key != upcoming) or key in g.HELPERS or key in SKILL_ART:       # those are under Helpers
                    continue
                owned = key in game.owned
                need = game.needs(key)
                locked = not owned and bool(need) and need not in game.owned
                detail = "yours" if owned else ""
                if key in pellets:
                    detail = f"each counts as {pellets[key][3]} meals"
                    if not owned:
                        detail += f"  -  you have {game.pellet[1].lower()}"
                if locked:
                    after = f"after {g.HELPERS.get(need) or g.UPGRADES[need][0]}"
                    detail = f"{detail}  -  {after}" if detail else after
                if key == "autofeeder" and owned:
                    out = game.feeder_shown
                    items.append((called, "drag it where you like" if out else "put away, but it still feeds your fish", "Put away" if out else "Put back",
                                  lambda on=not out: app.show_feeder(on), True, self.item_art(key)))
                    continue
                art = f"pellet_{key}" if key in pellets else SKILL_ART.get(key, key)
                items.append((called, detail, "Owned" if owned else f"Buy  -  {price} coins",
                              lambda k=key: app.buy(k), not owned and not locked and coins >= price, self.item_art(art)))
        self.cards(items, 3 if self.tab == "fish" else 2)

    def helpers_page(self):
        """Who works on the left, what they can all learn on the right."""
        app, game = self.app, self.app.game

        def locked(key):
            """The name of what has to be bought before it, or None."""
            need = game.needs(key)
            return None if not need or need in game.owned else g.HELPERS.get(need) or g.UPGRADES[need][0].split(" (")[0]

        self.heading(self.left, "Collectors", "Only one works at a time.")
        items = []
        for key, called in g.HELPERS.items():
            if key not in game.owned:
                price, first = g.UPGRADES[key][1], locked(key)
                says = HELPER_SAYS[key] + (f".  Buy the {first.lower()} first." if first else "")
                text, command, enabled = f"Buy  -  {price} coins", lambda k=key: app.buy(k), not first and game.coins >= price
            elif key in game.helpers:
                says, text, command, enabled = HELPER_SAYS[key], WORKING, None, True
            else:
                says, text, command, enabled = HELPER_SAYS[key], "Use", lambda k=key: app.show_helper(k, True), True
            picture = self.fit(("helper", key), os.path.join(paths.BUNDLE, "sprites", "helpers", key, "swim_0.png"))
            items.append((called, says, text, command, enabled, picture))
        self.fitted(self.left, items, 2)

        self.heading(self.right, "Skills", "Learn each one once. Every collector can use it.")
        for key, art in SKILL_ART.items():                      # slim rows, so that all of them fit on the page
            owned, price, first = key in game.owned, g.UPGRADES[key][1], locked(key)
            box = card(self.right, padx=8, pady=4)
            box.outer.pack(fill="x", padx=3, pady=2)
            holder = tk.Frame(box, bg=GLASS, width=44, height=44, highlightthickness=1, highlightbackground="#b9cfc4")
            holder.pack(side="left", padx=(0, 8))
            holder.pack_propagate(False)
            picture = self.fit(("skill", key), self.item_file(art + "_shop"), 38, 38) or self.fit(("skill", key), self.item_file(art), 38, 38)
            tk.Label(holder, bg=GLASS, image=picture or "").pack(expand=True)
            button(box, "Learned" if owned else f"{price} coins", lambda k=key: app.buy(k),
                   not owned and not first and game.coins >= price).pack(side="right", padx=(8, 0))
            label(box, g.UPGRADES[key][0].split(" (")[0], font=BOLD, anchor="w", pady=0).pack(fill="x")
            says = f"Needs {first.lower()} first" if first else HELPER_SAYS[key]
            label(box, says, fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=255, pady=0).pack(fill="x")

    def photo_print(self, *a):
        return pages.photo_print(self.app, *a)

    # ------------------------------------------------------------ tank page
    def check(self, parent, text, var, command):
        return tk.Checkbutton(parent, text=text, variable=var, command=Press.heard(command), bg=PAPER, fg=INK, font=FONT, selectcolor=CARD, wraplength=410,
                              justify="left", activebackground=PAPER, activeforeground=SEA, anchor="w")

    def choices(self, parent, options, var, command):
        """Buttons of which one is down."""
        for value, text in options:
            Press(parent, text, lambda v=value: (var.set(v), command(v), self.refresh(force=True)), kind="sea" if var.get() == value else "plain"
                  ).pack(side="left", padx=(0, 4))

    def tank_page(self):
        app, game = self.app, self.app.game
        self.title("Tank", "How the tank looks and behaves.")
        box = tk.Frame(self.left, bg=PAPER)
        box.pack(fill="x")
        app.names_choice.set(game.show_names)
        app.sound_choice.set(game.sound)
        app.sfx_choice.set(game.sfx)
        app.hostile_choice.set(game.hostile)
        app.invader_choice.set(game.invaders)
        app.surprise_choice.set(game.surprises)
        app.auto_choice.set(game.auto_breed)
        for text, var, command in (("Show names", app.names_choice, app.set_show_names),
                                   ("Coin sounds", app.sound_choice, app.set_sound),
                                   ("Sound effects: menu, shop, food, training and contests", app.sfx_choice, app.set_sfx),
                                   ("Crab raids and algae", app.hostile_choice, app.set_hostile),
                                   ("Invading fish: they challenge yours, and a fish that loses is unwell", app.invader_choice, app.set_invaders),
                                   ("Bottles, chests and visitors", app.surprise_choice, app.set_surprises),
                                   ("Automatic breeding: healthy, well-fed pairs lay eggs by themselves, for free", app.auto_choice, app.set_auto_breed)):
            self.check(box, text, var, command).pack(fill="x", pady=2)
        helpers = [k for k in g.HELPERS if k in game.owned]
        if helpers:
            self.heading(box, "Coin collector", "One at a time.")
            app.helper_choices = {}
            for kind in helpers:
                on = app.helper_choices[kind] = tk.BooleanVar(value=kind in game.helpers)
                self.check(box, g.HELPERS[kind], on, lambda k=kind, v=on: app.show_helper(k, v.get())).pack(fill="x")

        def part(title, note=""):
            self.heading(self.right, title, note)
            row = tk.Frame(self.right, bg=PAPER)
            row.pack(fill="x", pady=(4, 20))
            return row

        app.size_choice.set(game.size)
        self.choices(part("Fish size"), [(v, f"{v:.0%}") for v in g.SIZES], app.size_choice, app.set_size)
        if len(game.backgrounds) >= 2:
            app.theme_choice = tk.StringVar(value=game.theme_mode)
            self.choices(part("Tank theme", "Which of your wallpapers is on, and when."), g.THEME_MODES.items(), app.theme_choice, app.set_theme)
        row = part("Shortcuts")
        for n, (what, which) in enumerate((("Feeder", "hotkey"), ("Change food", "food_key"))):
            label(row, what).grid(row=n, column=0, sticky="w")
            label(row, app.hotkey_label(which), font=BOLD).grid(row=n, column=1, sticky="w", padx=14)
            button(row, "Change...", lambda w=which: app.ask_shortcut(w), gold=False).grid(row=n, column=2, pady=2)
        button(part("Start over", "Asks first, and keeps a copy of your save."), "Reset all progress...", lambda: mytank.confirm_reset(app), gold=False
               ).pack(side="left")
        self.sketch(self.right)

"""The main window: a list of pages on the left, one page on the right.  Everything but the small
boxes (names, confirming, fish codes) is in here.

Light on purpose: built when you open it, destroyed when you close it, flat widgets, no
animation.  It looks once a second for what changed and leaves the rest alone, and does nothing
while the window is out of sight."""
import os
import time
import tkinter as tk
from tkinter import ttk

import arena
import contest
import game as g
import genes
import mytank
import pages
import paths
from theme import BG, PANEL, EDGE, CREAM, DIM, GOLD, TEAL, GREY, FONT, BOLD, button, scroller

TABS = [("today", "Today"), ("fish", "Fish"), ("wish", "Made to order"), ("food", "Food"), ("decor", "Decor"), ("upgrades", "Upgrades")]
# the list on the left; a group with several pages has them as tabs at the top
GROUPS = (("My fish", ("fish", "pairs", "care")), ("Shop", ("shop",)), ("Quests", ("quests",)),
          ("Competition", ("train", "cup", "race", "show")), ("Collection", ("book",)), ("Wallpapers", ("wall",)), ("Tank", ("tank",)))
PAGES = (("fish", "All fish"), ("pairs", "Pairs"), ("care", "Fish care"), ("shop", "Shop"), ("quests", "Quests"), ("train", "Training"),
         ("cup", "Tournament"), ("race", "Races"), ("show", "Fish show"), ("book", "Collection"), ("wall", "Wallpapers"), ("tank", "Tank"))
NOT_SANDBOX = ("shop", "quests", "train", "cup", "race", "pairs", "care", "show")
CONTENT = {"fish": pages.MyFish, "quests": pages.Quests, "train": arena.Training, "cup": arena.Tournament, "race": arena.Races,
           "pairs": pages.Pairs, "care": pages.FishCare, "wall": pages.Wallpapers, "book": pages.Book, "show": pages.Show}
ACROSS = 3


class GameMenu(pages.Pictures):
    def __init__(self, app, page="shop", pet=None):
        self.app = app
        self.page, self.tab = page, "today"
        self.last = {}                       # group -> the page of it you looked at last
        self.tabs = {}                       # page -> its tab at the top, on a page that has them
        self.wish = None                     # the (type, pattern) picked under Made to order
        self.sig = self.content = None
        self.pending = []                    # (label, fish, stage) still being painted
        self.canvas = self.drawn = None      # the scrolling cards, and which page and tab they are
        self.pics = {}                       # previews, freed when the window closes
        self.win = mytank.box(app, "Betta Tank")
        self.win.configure(bg=BG)
        self.win.geometry("1080x640")
        self.win.bind("<MouseWheel>", self.wheel)
        self.build_frame()
        self.show(page, pet)
        mytank.centre(app, self.win)
        self.win.after(1000, self.tick)

    # ------------------------------------------------------------ frame
    def alive(self):
        return bool(self.win.winfo_exists())

    def build_frame(self):
        head = tk.Frame(self.win, bg=PANEL)
        head.pack(fill="x")
        tk.Label(head, text="Betta Tank", bg=PANEL, fg=CREAM, font=("Segoe UI", 13, "bold"),
                 padx=14, pady=8).pack(side="left")
        self.coins = tk.Label(head, bg=GOLD, fg=BG, font=BOLD, padx=12, pady=2)
        self.coins.pack(side="right", padx=12)
        self.sandbox = button(head, "", lambda: self.app.set_sandbox(not self.app.game.sandbox), gold=False)
        self.sandbox.pack(side="right")
        self.body = tk.Frame(self.win, bg=BG)
        self.body.pack(fill="both", expand=True)
        nav = tk.Frame(self.body, bg=PANEL, width=140)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        self.nav = {}
        for label, keys in GROUPS:
            b = tk.Button(nav, text=label, anchor="w", relief="flat", bd=0, font=FONT, padx=14, pady=9,
                          command=lambda n=label, k=keys: self.show(self.last.get(n, k[0])))
            b.pack(fill="x", pady=1)
            self.nav[label] = b
        self.dot = tk.Label(self.nav["Quests"], text="\u25cf", fg="#ff4444", font=("Segoe UI", 10), bd=0, padx=0, pady=0)
        self.dot.bind("<Button-1>", lambda e: self.nav["Quests"].invoke())      # a reward is waiting to be claimed
        tk.Button(nav, text="Hide tank", anchor="w", relief="flat", bd=0, font=FONT, padx=14, pady=7,
                  bg=PANEL, fg=DIM, activebackground=EDGE, activeforeground=CREAM,
                  command=self.app.toggle_hidden).pack(side="bottom", fill="x", pady=6)
        self.photo = button(nav, "Take a photo", self.app.take_photo)
        self.photo.pack(side="bottom", fill="x", padx=8)
        self.allow_photo()
        self.view = tk.Frame(self.body, bg=BG)

    def allow_photo(self):
        """A tank hidden from the menu would come out empty."""
        self.photo.config(state="disabled" if self.app.user_hidden else "normal")

    def show(self, page, pet=None):
        """Open a page; on My fish, with this fish picked."""
        if page != self.page or not self.sig:
            self.page = page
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

    # ------------------------------------------------------------ redraw
    def state(self):
        game = self.app.game
        if self.page in CONTENT:                             # these keep themselves up to date
            return self.page, game.sandbox
        prices = [o["price"] for o in game.daily] + [game.price(k) for k in (*g.FISH, g.MYSTERY)]
        prices += [t[1] for t in g.TREATS.values()] + [s[1] for s in g.SNACKS.values()] + [c[1] for c in g.CATALOG.values()] + [game.room_price]
        prices += [game.wish_price(*self.wish)] if self.wish else []
        afford = sum(game.coins >= p for p in prices)      # a coin more only matters if it buys something
        return (self.page, self.tab, self.wish, len(game.book["combos"]), game.sandbox, afford, tuple(sorted(game.bought.items())), len(game.fish), game.capacity,
                tuple(sorted(game.owned)), tuple(sorted(game.food.items())), tuple(sorted(game.packs.items())), tuple(sorted(game.snacks.items())), tuple(id(o) for o in game.daily),
                (game.daily_background or {}).get("key"), game.size, game.hostile, game.sound, game.hotkey,
                game.show_names, game.surprises, game.auto_breed, tuple(sorted(game.helpers)), tuple(game.decor_out), game.theme_mode, len(game.backgrounds))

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
        if game.unpaid and not game.sandbox:
            self.dot.config(bg=self.nav["Quests"]["bg"])
            self.dot.place(relx=1, x=-14, rely=.5, anchor="e")
        else:
            self.dot.place_forget()
        if not self.app.training():                          # it would give away how the session ends
            count = f"  ({waiting})" if waiting else ""
            self.nav["My fish"].config(text="My fish" + count)
            if "care" in self.tabs:
                self.tabs["care"].config(text="Fish care" + count)
        self.hang_pictures()

    def redraw(self):
        """Build the page out of sight, then swap it in, so the old one never blinks away."""
        game, old = self.app.game, self.view
        at = self.canvas.yview()[0] if self.canvas and self.drawn == (self.page, self.tab) else 0.0
        self.canvas, self.content, self.pending = None, None, []
        self.drawn = (self.page, self.tab)
        for label, keys in GROUPS:
            b, on = self.nav[label], self.page in keys
            blocked = game.sandbox and all(k in NOT_SANDBOX for k in keys)
            if on:
                self.last[label], group = self.page, (label, keys)
            b.config(bg=EDGE if on else PANEL, fg=GOLD if on else CREAM, disabledforeground=GREY,
                     activebackground=EDGE, activeforeground=CREAM, state="disabled" if blocked else "normal")
        self.view, self.tabs = tk.Frame(self.body, bg=BG), {}
        if self.page in CONTENT:
            self.title(group[0])
            if len(group[1]) > 1:
                self.tabs = self.tab_bar([(k, dict(PAGES)[k]) for k in group[1]], self.page, self.show, game.sandbox and NOT_SANDBOX)
            self.content = CONTENT[self.page](self, self.view)
            self.canvas = getattr(self.content, "canvas", None)
        elif self.page == "tank":
            self.tank_page()
        else:
            self.shop_page()
        old.pack_forget()
        self.view.pack(side="left", fill="both", expand=True, padx=14, pady=10)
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
        self.win.after(1000, self.tick)

    # ------------------------------------------------------------ pieces
    def title(self, text, sub=""):
        tk.Label(self.view, text=text, bg=BG, fg=CREAM, font=("Segoe UI", 14, "bold"), anchor="w").pack(fill="x")
        if sub:
            tk.Label(self.view, text=sub, bg=BG, fg=DIM, font=FONT, anchor="w").pack(fill="x", pady=(0, 6))

    def tab_bar(self, tabs, chosen, pick, blocked=()):
        """Tabs at the top of the page.  Returns {key: its button}."""
        bar, made = tk.Frame(self.view, bg=BG), {}
        bar.pack(fill="x", pady=(0, 6))
        for key, label in tabs:
            on, off = key == chosen, bool(blocked) and key in blocked
            made[key] = tk.Button(bar, text=label, relief="flat", bd=0, font=BOLD, padx=12, pady=4,
                                  bg=TEAL if on else PANEL, fg=BG if on else CREAM, activebackground=TEAL, disabledforeground=GREY,
                                  state="disabled" if off else "normal", command=lambda k=key: pick(k))
            made[key].pack(side="left", padx=(0, 4))
        return made

    def cards(self, items, across=ACROSS):
        """items: (title, detail, button text, command, enabled, picture).  The picture is an image, a
        text, or (fish, stage) for one that may still have to be painted."""
        area, self.canvas, grid = scroller(self.view)
        area.pack(fill="both", expand=True)
        for n, (title, detail, label, command, enabled, *pic) in enumerate(items):
            card = tk.Frame(grid, bg=PANEL, padx=10, pady=8, highlightthickness=1, highlightbackground=EDGE)
            card.grid(row=n // across, column=n % across, padx=4, pady=4, sticky="nsew")
            if pic:
                holder = tk.Frame(card, bg=EDGE, height=76)
                holder.pack(fill="x", pady=(0, 6))
                holder.pack_propagate(False)
                art = pic[0]
                shown = tk.Label(holder, bg=EDGE, fg=DIM, font=("Segoe UI", 16, "bold"))
                shown.pack(expand=True)
                if isinstance(art, tuple):
                    shown.config(text="Painting...", font=FONT)
                    self.pending.append((shown, *art))
                elif art is None or isinstance(art, str):
                    shown.config(text=art or "?")
                else:
                    shown.config(image=art)
            tk.Label(card, text=title, bg=PANEL, fg=CREAM, font=BOLD, wraplength=150, justify="left",
                     anchor="w").pack(fill="x")
            tk.Label(card, text=detail, bg=PANEL, fg=DIM, font=("Segoe UI", 9), wraplength=150, justify="left",
                     anchor="w").pack(fill="x", pady=(0, 6), expand=True)
            if label:
                button(card, label, command, enabled).pack(fill="x", side="bottom")
        for c in range(across):
            grid.columnconfigure(c, weight=1, uniform="card")

    def hang_pictures(self):
        """Put up each picture as soon as it is painted, touching nothing else on the page."""
        for entry in self.pending[:]:
            shown, pet, stage = entry
            image = self.thumb(pet, 150, 70, stage)
            if image:
                shown.config(image=image, text="")
                self.pending.remove(entry)

    def type_art(self, kind):
        folder = paths.art_dir(f"types/{kind}")
        stage = "adult" if os.path.isdir(os.path.join(folder, "adult")) else "baby"
        return self.fit(("type", kind), os.path.join(folder, stage, "swim_0.png"))

    def item_art(self, name):
        return self.fit(("item", name), os.path.join(paths.BUNDLE, "sprites", "items", name + ".png"))

    def pick_tab(self, key):
        self.tab = key
        self.refresh(force=True)

    # ------------------------------------------------------------ shop
    def shop_page(self):
        app, game = self.app, self.app.game
        self.title("Shop", "New fish arrive every day.")
        self.tab_bar(TABS, self.tab, self.pick_tab)
        if self.tab == "wish":
            self.wish_page()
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
            sale = game.daily_background
            if sale:
                items.append(("Wallpaper of the day", f"{g.BACKGROUNDS[sale['key']][0]}: {g.WALL_EFFECTS[sale['key']][2].lower()}  -  {sale['price']} coins",
                              "Look...", lambda: self.show("wall"), True, self.fit(
                                  ("bg", sale["key"]), paths.background_file(g.BACKGROUNDS[sale["key"]][2]))))
            if not items:
                items.append(("All sold", "Come back tomorrow.", "", None, False))
        elif self.tab == "fish":
            for kind, (label, _) in g.FISH.items():
                price = game.price(kind)
                have = sum(p.kind == kind for p in game.fish)
                items.append((label, f"you have {have}" if have else "colours are a surprise",
                              f"Buy  -  {price} coins", lambda k=kind: app.buy_fish(k), coins >= price,
                              self.type_art(kind)))
            items.append(("Mystery Fish", "a baby that shows what it is when it grows up",
                          f"Buy  -  {g.MYSTERY_PRICE} coins", lambda: app.buy_fish(g.MYSTERY),
                          coins >= game.price(g.MYSTERY), self.type_art(g.MYSTERY)))
        elif self.tab == "food":
            for kind, (label, price, pieces, effect) in g.TREATS.items():
                have = f"  -  you have {game.food[kind]}" if kind in game.food else ""
                left = game.packs_left(kind)
                today = "" if left is None else f"  -  {left} packs left today" if left != 1 else "  -  1 pack left today"
                items.append((f"{label} x{pieces}", f"{effect}{have}{today}",
                              "Sold out today" if left == 0 else f"Buy  -  {price} coins",
                              lambda k=kind: app.buy_food(k), coins >= price and left != 0, self.item_art(kind)))
            for kind, (label, price, gain, _) in g.SNACKS.items():
                have = f"  -  you have {game.snacks[kind]}" if kind in game.snacks else ""
                left = game.packs_left(kind)
                items.append((label, ("restores all stamina" if gain >= contest.STAMINA else f"restores {gain} stamina")
                              + f"{have}  -  {left} left today",
                              f"Buy  -  {price} coins" if left else "Sold out today",
                              lambda k=kind: app.buy_snack(k), coins >= price and left > 0, self.item_art(kind)))
        elif self.tab == "decor":
            for kind, (label, price) in g.DECOR.items():
                if kind in game.owned:
                    out = kind in game.decor_out
                    items.append((label, g.DECOR_EFFECTS[kind][2] + ("" if out else ", once it is back"), "Put away" if out else "Put back",
                                  lambda k=kind, on=not out: app.show_decor(k, on), True, self.item_art(kind)))
                else:
                    items.append((label, g.DECOR_EFFECTS[kind][2], f"Buy  -  {price} coins",
                                  lambda k=kind: app.buy(k), coins >= price, self.item_art(kind)))
        else:
            items.append(("Bigger tank", f"{game.capacity} to {game.capacity + 1} fish",
                          f"Buy  -  {game.room_price} coins", app.buy_room, coins >= game.room_price, "+1 fish"))
            pellets = {row[0]: row for row in g.PELLETS}
            # one card for the pellets: the next stage to buy, or the best once you have them all
            stages = [row[0] for row in g.PELLETS[1:]]
            upcoming = next((k for k in stages if k not in game.owned), stages[-1])
            for key, (label, price) in g.UPGRADES.items():
                if key in pellets and key != upcoming:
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
                art = f"pellet_{key}" if key in pellets else "pellet"
                items.append((label, detail, "Owned" if owned else f"Buy  -  {price} coins",
                              lambda k=key: app.buy(k), not owned and not locked and coins >= price,
                              self.fit(("helper", key), os.path.join(paths.BUNDLE, "sprites", "helpers", key,
                                                                      "swim_0.png")) if key in g.HELPERS
                              else self.item_art(art)))
        self.cards(items, 4 if self.tab == "fish" else ACROSS)

    def wish_page(self):
        """Any type in any pattern, for a price: something to save up for."""
        app, game = self.app, self.app.game
        self.wish = self.wish or game.next_wish() or (g.START, "solid")
        kind, pattern = self.wish
        price = game.wish_price(kind, pattern)
        box = tk.Frame(self.view, bg=PANEL, padx=20, pady=16, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="x", pady=6)

        def line(text, fg=CREAM, font=FONT, **kw):
            tk.Label(box, text=text, bg=PANEL, fg=fg, font=font, anchor="w", justify="left").pack(fill="x", **kw)

        line("Choose the type and the pattern. It arrives as a juvenile; its exact colours are a surprise.", DIM)
        holder = tk.Frame(box, bg=EDGE, width=190, height=90)
        holder.pack(anchor="w", pady=10)
        holder.pack_propagate(False)
        tk.Label(holder, image=self.type_art(kind), bg=EDGE).pack(expand=True)
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x")
        kinds = {genes.TYPE_NAMES[k]: k for k in g.FISH}
        patterns = {p.title(): p for p in genes.PATTERNS}
        for names, now, pick in ((kinds, genes.TYPE_NAMES[kind], lambda n: self.pick_wish(kinds[n], pattern)),
                                 (patterns, pattern.title(), lambda n: self.pick_wish(kind, patterns[n]))):
            choice = tk.OptionMenu(row, tk.StringVar(self.win, value=now), *names, command=pick)
            choice.config(text=now, textvariable="", width=14)
            choice.pack(side="left", padx=(0, 8))
        missing = game.next_wish()
        if missing and missing != self.wish:
            button(row, "Cheapest one I miss", lambda: self.pick_wish(*missing), gold=False).pack(side="left")
        new = f"{kind}|{pattern}" not in game.book["combos"]
        line("New for your Collection book!" if new else "Already in your Collection book.", TEAL if new else DIM,
             pady=(10, 4))
        button(box, f"Order  -  {price} coins", lambda: app.buy_wish(kind, pattern), game.coins >= price).pack(anchor="w")

    def pick_wish(self, kind, pattern):
        self.wish = kind, pattern
        self.refresh(force=True)

    # ------------------------------------------------------------ tank page
    def check(self, parent, text, var, command):
        return tk.Checkbutton(parent, text=text, variable=var, command=command, bg=PANEL, fg=CREAM, font=FONT,
                              selectcolor=BG, activebackground=PANEL, activeforeground=CREAM, anchor="w")

    def tank_page(self):
        app, game = self.app, self.app.game
        self.title("Tank", "How the tank looks and behaves.")
        box = tk.Frame(self.view, bg=PANEL, padx=14, pady=10)
        box.pack(fill="x")
        app.names_choice.set(game.show_names)
        app.sound_choice.set(game.sound)
        app.hostile_choice.set(game.hostile)
        app.surprise_choice.set(game.surprises)
        app.auto_choice.set(game.auto_breed)
        for text, var, command in (("Show names", app.names_choice, app.set_show_names),
                                   ("Coin sounds", app.sound_choice, app.set_sound),
                                   ("Crab raids and algae", app.hostile_choice, app.set_hostile),
                                   ("Bottles, chests and visitors", app.surprise_choice, app.set_surprises),
                                   ("Automatic breeding: healthy, well-fed pairs lay eggs by themselves, for free", app.auto_choice, app.set_auto_breed)):
            self.check(box, text, var, command).pack(fill="x")
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x", pady=(8, 0))
        tk.Label(row, text="Fish size", bg=PANEL, fg=CREAM, font=FONT).pack(side="left")
        app.size_choice.set(game.size)
        for value in g.SIZES:
            tk.Radiobutton(row, text=f"{value:.0%}", value=value, variable=app.size_choice, indicatoron=False,
                           command=lambda v=value: app.set_size(v), bg=EDGE, fg=CREAM, selectcolor=TEAL,
                           activebackground=TEAL, font=FONT, relief="flat", padx=8).pack(side="left", padx=2)
        helpers = [k for k in g.HELPERS if k in game.owned]
        if helpers:
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x", pady=(8, 0))
            tk.Label(row, text="Coin collectors", bg=PANEL, fg=CREAM, font=FONT).pack(side="left")
            app.helper_choices = {}
            for kind in helpers:
                on = app.helper_choices[kind] = tk.BooleanVar(value=kind in game.helpers)
                self.check(row, g.HELPERS[kind], on, lambda k=kind, v=on: app.show_helper(k, v.get())
                           ).pack(side="left", padx=6)
        if len(game.backgrounds) >= 2:
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x", pady=(8, 0))
            tk.Label(row, text="Tank theme", bg=PANEL, fg=CREAM, font=FONT).pack(side="left")
            app.theme_choice = tk.StringVar(value=game.theme_mode)
            for mode, label in g.THEME_MODES.items():
                tk.Radiobutton(row, text=label, value=mode, variable=app.theme_choice, indicatoron=False,
                               command=lambda m=mode: app.set_theme(m), bg=EDGE, fg=CREAM, selectcolor=TEAL,
                               activebackground=TEAL, font=FONT, relief="flat", padx=8).pack(side="left", padx=2)
        row = tk.Frame(self.view, bg=BG)
        row.pack(fill="x", pady=10)
        tk.Label(row, text=f"Feeder shortcut: {app.hotkey_label()}", bg=BG, fg=DIM, font=FONT).pack(side="left")
        button(row, "Change...", app.ask_shortcut, gold=False).pack(side="left", padx=8)
        button(row, "Reset all progress...", lambda: mytank.confirm_reset(app), gold=False).pack(side="right")

"""The main menu window: a list of pages on the left, one page on the right.

Light on purpose: built when you open it, destroyed when you close it, flat widgets, no
animation, no pictures of its own.  It redraws a page only when something on it changed, at
most once a second, and does nothing while the tank is hidden."""
import os
import time
import tkinter as tk
from tkinter import ttk

import game as g
import genes
import mytank
import paths
from theme import BG, PANEL, EDGE, CREAM, DIM, GOLD, TEAL, GREY, FONT, BOLD

TABS = [("today", "Today"), ("fish", "Fish"), ("food", "Food"), ("decor", "Decor"), ("upgrades", "Upgrades")]
ACROSS = 3


class GameMenu:
    def __init__(self, app, page="shop"):
        self.app = app
        self.page, self.tab = page, "today"
        self.sig, self.painting = None, False
        self.pics = {}                       # previews, freed when the window closes
        self.win = mytank.box(app, "Betta Tank")
        self.win.configure(bg=BG)
        self.win.geometry("930x620")
        self.build_frame()
        self.show(page)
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
        body = tk.Frame(self.win, bg=BG)
        body.pack(fill="both", expand=True)
        nav = tk.Frame(body, bg=PANEL, width=150)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        self.nav = {}
        for key, label in (("fish", "My fish"), ("shop", "Shop"), ("wall", "Wallpapers"),
                           ("book", "Collection"), ("show", "Fish show"), ("tank", "Tank")):
            b = tk.Button(nav, text=label, anchor="w", relief="flat", bd=0, font=FONT, padx=14, pady=7,
                          command=lambda k=key: self.go(k))
            b.pack(fill="x", pady=1)
            self.nav[key] = b
        tk.Button(nav, text="Hide tank", anchor="w", relief="flat", bd=0, font=FONT, padx=14, pady=7,
                  bg=PANEL, fg=DIM, activebackground=EDGE, activeforeground=CREAM,
                  command=self.app.toggle_hidden).pack(side="bottom", fill="x", pady=6)
        self.view = tk.Frame(body, bg=BG)
        self.view.pack(side="left", fill="both", expand=True, padx=14, pady=10)

    def go(self, key):
        """Pages that already have a window open it; Shop and Tank show here."""
        app = self.app
        if key == "fish":
            app.show_my_fish()
        elif key == "wall":
            app.show_wallpapers()
        elif key == "book":
            app.show_book()
        elif key == "show":
            app.show_fish_show()
        else:
            self.show(key)

    def show(self, page):
        self.page = page
        self.sig = None
        self.refresh(force=True)

    # ------------------------------------------------------------ redraw
    def state(self):
        game = self.app.game
        return (self.page, self.tab, game.sandbox, game.coins, game.capacity, tuple(sorted(game.owned)),
                tuple(sorted(game.food.items())), tuple(id(o) for o in game.daily),
                (game.daily_background or {}).get("key"), game.size, game.hostile, game.sound,
                game.show_names, tuple(sorted(game.helpers)), game.theme_mode, game.wallpaper)

    def refresh(self, force=False):
        game = self.app.game
        game.refresh_daily(time.time())
        sig = self.state()
        if sig == self.sig and not force:
            return
        self.sig = sig
        self.coins.config(text="Sandbox" if game.sandbox else f"{game.coins} coins")
        for key, b in self.nav.items():
            on = key == self.page
            blocked = game.sandbox and key in ("show",)
            b.config(bg=EDGE if on else PANEL, fg=GOLD if on else (GREY if blocked else CREAM),
                     activebackground=EDGE, activeforeground=CREAM,
                     state="disabled" if (game.sandbox and key == "shop") or blocked else "normal")
        for child in self.view.winfo_children():
            child.destroy()
        if self.page == "tank":
            self.tank_page()
        else:
            self.shop_page()

    def tick(self):
        if not self.alive():
            return
        if not self.app.hidden:
            self.refresh(force=self.painting)          # look again until the colours are painted
        self.win.after(1000, self.tick)

    # ------------------------------------------------------------ pieces
    def title(self, text, sub=""):
        tk.Label(self.view, text=text, bg=BG, fg=CREAM, font=("Segoe UI", 14, "bold"), anchor="w").pack(fill="x")
        if sub:
            tk.Label(self.view, text=sub, bg=BG, fg=DIM, font=FONT, anchor="w").pack(fill="x", pady=(0, 6))

    def button(self, parent, text, command, enabled=True, gold=True):
        return tk.Button(parent, text=text, command=command, relief="flat", bd=0, font=BOLD, padx=10, pady=3,
                         bg=GOLD if gold and enabled else GREY, fg=BG if enabled else DIM,
                         activebackground=TEAL, activeforeground=BG, state="normal" if enabled else "disabled")

    def cards(self, items, across=ACROSS):
        """items: (title, detail, button text, command, enabled, picture or None)."""
        area = tk.Frame(self.view, bg=BG)
        area.pack(fill="both", expand=True)
        canvas = tk.Canvas(area, bg=BG, highlightthickness=0)
        bar = ttk.Scrollbar(area, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        grid = tk.Frame(canvas, bg=BG)
        inner = canvas.create_window(0, 0, window=grid, anchor="nw")
        grid.bind("<Configure>", lambda e: (canvas.configure(scrollregion=canvas.bbox("all")),
                                            bar.pack_forget() if grid.winfo_reqheight() <= canvas.winfo_height()
                                            else bar.pack(side="right", fill="y", before=canvas)))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(inner, width=e.width))
        self.win.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
                      if grid.winfo_reqheight() > canvas.winfo_height() else None)
        for n, (title, detail, label, command, enabled, *pic) in enumerate(items):
            card = tk.Frame(grid, bg=PANEL, padx=10, pady=8, highlightthickness=1, highlightbackground=EDGE)
            card.grid(row=n // across, column=n % across, padx=4, pady=4, sticky="nsew")
            if pic:
                holder = tk.Frame(card, bg=EDGE, height=76)
                holder.pack(fill="x", pady=(0, 6))
                holder.pack_propagate(False)
                art = pic[0]
                tk.Label(holder, bg=EDGE, fg=DIM, font=("Segoe UI", 16, "bold"),
                         **({"image": art} if art is not None and not isinstance(art, str) else
                            {"text": art or "?"})).pack(expand=True)
            tk.Label(card, text=title, bg=PANEL, fg=CREAM, font=BOLD, wraplength=150, justify="left",
                     anchor="w").pack(fill="x")
            tk.Label(card, text=detail, bg=PANEL, fg=DIM, font=("Segoe UI", 9), wraplength=150, justify="left",
                     anchor="w").pack(fill="x", pady=(0, 6), expand=True)
            if label:
                self.button(card, label, command, enabled).pack(fill="x", side="bottom")
        for c in range(across):
            grid.columnconfigure(c, weight=1, uniform="card")

    def fit(self, key, file, w=150, h=70):
        """A preview, shrunk (or doubled if tiny) to fit a card; None if the file is not there."""
        if key not in self.pics:
            if not os.path.exists(file):
                return None
            img = tk.PhotoImage(file=file)
            k = max(1, -(-img.width() // w), -(-img.height() // h))
            if k > 1:
                img = img.subsample(k, k)
            elif img.width() * 2 <= w and img.height() * 2 <= h:
                img = img.zoom(2, 2)
            self.pics[key] = img
        return self.pics[key]

    def offer_art(self, offer, pet):
        """A daily fish in its own colours; until they are painted, its type's plain ones."""
        art = self.app.art_for(pet, None)
        self.painting = self.painting or not art.startswith("painted")
        file = os.path.join(paths.art_dir(art), offer["stage"], "swim_0.png")
        return self.fit(("daily", id(offer), art), file)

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
        bar = tk.Frame(self.view, bg=BG)
        bar.pack(fill="x", pady=(0, 6))
        for key, label in TABS:
            on = key == self.tab
            tk.Button(bar, text=label, relief="flat", bd=0, font=BOLD, padx=12, pady=4,
                      bg=TEAL if on else PANEL, fg=BG if on else CREAM, activebackground=TEAL,
                      command=lambda k=key: self.pick_tab(k)).pack(side="left", padx=(0, 4))
        coins = game.coins
        items = []
        self.painting = False                    # a fish still shows its plain stand-in colours
        if self.tab == "today":
            for offer in game.daily:
                pet = g.Pet(genes.type_of(offer["genes"]), "", genome=offer["genes"])
                items.append((pet.type_name, f"{offer['stage'].title()}  -  {offer['sex'].title()} "
                              f"{g.SIGNS[offer['sex']]}", f"Buy  -  {offer['price']} coins",
                              lambda o=offer: app.buy_daily(o), coins >= offer["price"],
                              self.offer_art(offer, pet)))
            sale = game.daily_background
            if sale:
                items.append(("Wallpaper of the day", f"{g.BACKGROUNDS[sale['key']][0]}  -  {sale['price']} coins",
                              "Look...", app.show_wallpapers, True, self.fit(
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
                items.append((f"{label} x{pieces}", f"{effect}{have}", f"Buy  -  {price} coins",
                              lambda k=kind: app.buy_food(k), coins >= price, self.item_art(kind)))
        elif self.tab == "decor":
            for kind, (label, price) in g.DECOR.items():
                owned = kind in game.owned
                items.append((label, "in your tank" if owned else "drag it anywhere once bought",
                              "Owned" if owned else f"Buy  -  {price} coins",
                              lambda k=kind: app.buy(k), not owned and coins >= price, self.item_art(kind)))
            items.append(("See them", "each one as it looks in the water", "Look...", app.show_decor, True, self.item_art("castle")))
        else:
            items.append(("Bigger tank", f"{game.capacity} to {game.capacity + 1} fish",
                          f"Buy  -  {game.room_price} coins", app.buy_room, coins >= game.room_price, "+1 fish"))
            for key, (label, price) in g.UPGRADES.items():
                owned = key in game.owned
                items.append((label, "yours" if owned else "", "Owned" if owned else f"Buy  -  {price} coins",
                              lambda k=key: app.buy(k), not owned and coins >= price,
                              self.fit(("helper", key), os.path.join(paths.BUNDLE, "sprites", "helpers", key,
                                                                      "swim_0.png")) if key in g.HELPERS else "x2"))
        self.cards(items, 4 if self.tab == "fish" else ACROSS)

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
        app.sandbox_choice.set(game.sandbox)
        for text, var, command in (("Show names", app.names_choice, app.set_show_names),
                                   ("Coin sounds", app.sound_choice, app.set_sound),
                                   ("Crab raids and algae", app.hostile_choice, app.set_hostile),
                                   ("Sandbox mode (free fish, no coins)", app.sandbox_choice,
                                    lambda: app.set_sandbox(app.sandbox_choice.get()))):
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
        self.button(row, "Change...", app.ask_shortcut, gold=False).pack(side="left", padx=8)
        self.button(row, "Take a photo", app.take_photo).pack(side="right")

"""Small windows: the "My fish" list, the collection book, the shops, and the name and confirm boxes."""
import base64
import io
import os
import time
import tkinter as tk
from tkinter import ttk

import game as g
import genes
import paths
import theme


def box(app, title):
    """A small dialog that stays above the swimming fish."""
    d = tk.Toplevel(app.root)
    d.title(title)
    d.attributes("-topmost", True)
    d.resizable(False, False)
    d.bind("<Escape>", lambda e: d.destroy())
    app.dialogs.append(d)
    return d


def centre(app, d):
    d.update_idletasks()
    d.geometry("+%d+%d" % ((app.left + app.right - d.winfo_reqwidth()) / 2,
                           (app.top + app.bottom - d.winfo_reqheight()) / 2))
    d.focus_force()


def ask_name(app, pet, title="Rename fish"):
    d = box(app, title)
    tk.Label(d, padx=20, pady=8, text=f"Name for your {pet.type_name}:").pack()
    entry = tk.Entry(d, width=24, justify="center")
    entry.insert(0, pet.name)
    entry.select_range(0, "end")
    entry.pack(padx=20)

    def done(event=None):
        app.rename(pet, entry.get())
        d.destroy()

    def dice():
        entry.delete(0, "end")
        entry.insert(0, app.game.default_name())
        entry.select_range(0, "end")

    d.bind("<Return>", done)
    row = tk.Frame(d)
    row.pack(pady=10)
    tk.Button(row, text="OK", width=10, command=done).pack(side="left", padx=4)
    tk.Button(row, text="Random name", width=12, command=dice).pack(side="left", padx=4)
    centre(app, d)
    entry.focus_force()
    d.dice = dice
    d.entry, d.done = entry, done
    return d


def confirm_release(app, pet):
    d = box(app, "Release fish")
    tk.Label(d, padx=25, pady=12, text=f"Release {pet.name}, your {pet.type_name}?\n"
             "This fish and its growth are gone for good.").pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.release(pet)

    tk.Button(row, text="Release", width=10, command=yes).pack(side="left", padx=6)
    tk.Button(row, text="Keep", width=10, command=d.destroy).pack(side="left", padx=6)
    centre(app, d)
    d.yes = yes
    return d


def confirm_sell(app, pet):
    d = box(app, "Sell fish")
    tk.Label(d, padx=25, pady=12, text=f"Sell {pet.name}, your {pet.type_name},\n"
             f"for {app.game.sell_value(pet)} coins?").pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.sell(pet)

    tk.Button(row, text="Sell", width=10, command=yes).pack(side="left", padx=6)
    tk.Button(row, text="Keep", width=10, command=d.destroy).pack(side="left", padx=6)
    centre(app, d)
    d.yes = yes
    return d


def ask_look(app, pet):
    """Sandbox: choose the colours and pattern of a fish."""
    d = box(app, f"Colours of {pet.name}")
    look = genes.phenotype(pet.genome)
    colours = {part: tuple(look[part]) for part in genes.COLOURS}
    grid = tk.Frame(d, padx=25, pady=12)
    grid.pack()
    swatches = {}

    def paint(part):
        swatches[part].config(bg="#%02x%02x%02x" % colours[part])

    def pick(part):
        chosen = app.pick_colour(d, colours[part])
        if chosen and d.winfo_exists():
            colours[part] = chosen
            paint(part)

    for row, (part, label) in enumerate((("body", "Body"), ("fin", "Fins"), ("accent", "Accent"))):
        tk.Label(grid, text=label).grid(row=row, column=0, sticky="w", padx=6, pady=3)
        swatches[part] = tk.Button(grid, width=12, command=lambda p=part: pick(p))
        swatches[part].grid(row=row, column=1, pady=3)
        paint(part)
    pattern = tk.StringVar(d, value=look["pattern"].title())
    tk.Label(grid, text="Pattern").grid(row=3, column=0, sticky="w", padx=6)
    tk.OptionMenu(grid, pattern, *[p.title() for p in genes.PATTERNS]).grid(row=3, column=1, sticky="we")

    def apply():
        app.set_look(pet, colours["body"], colours["fin"], colours["accent"], pattern.get().lower())
        d.destroy()

    def dice():
        new = genes.phenotype(genes.random_fish(genes.type_of(pet.genome)))
        for part in genes.COLOURS:
            colours[part] = tuple(new[part])
            paint(part)
        pattern.set(new["pattern"].title())

    row = tk.Frame(d)
    row.pack(pady=(0, 12))
    tk.Button(row, text="Randomize", width=10, command=dice).pack(side="left", padx=4)
    tk.Button(row, text="Apply", width=10, command=apply).pack(side="left", padx=4)
    centre(app, d)
    d.colours, d.pattern, d.apply, d.dice = colours, pattern, apply, dice
    return d


def ask_code(app):
    """Paste a friend's fish code to get that fish as a baby."""
    d = box(app, "Add a fish from a code")
    price = app.game.breed_cost
    tk.Label(d, padx=20, pady=8, justify="left", text="Paste a fish code (it starts with BETTA-).\n"
             "The fish arrives as a baby, " + (f"for {price} coins." if price else "free in the sandbox.")).pack()
    entry = tk.Entry(d, width=76)
    entry.pack(padx=20)
    shown = tk.Label(d, pady=6, justify="left")
    shown.pack()
    swatches = tk.Frame(d)
    swatches.pack()
    add = tk.Button(d, text="Add fish", width=12, state="disabled")
    add.pack(pady=8)
    found = {}

    def check(event=None):
        genome = genes.from_code(entry.get())
        found["genome"] = genome
        for child in swatches.winfo_children():
            child.destroy()
        if genome:
            look = genes.phenotype(genome)
            shown.config(text=genes.title(genome), font=("Segoe UI", 10, "bold"), fg=theme.CREAM)
            for part in ("body", "fin", "accent"):
                tk.Label(swatches, width=2, bg="#%02x%02x%02x" % tuple(look[part]), relief="solid", bd=1).pack(
                    side="left", padx=2)
        else:
            shown.config(text="" if not entry.get().strip() else "That is not a whole fish code.",
                         font=("Segoe UI", 9), fg="#ff8a80")
        add.config(state="normal" if genome and app.game.coins >= price else "disabled")

    def paste():
        try:
            text = d.clipboard_get()
        except tk.TclError:
            return
        entry.delete(0, "end")
        entry.insert(0, text.strip())
        check()

    def done(event=None):
        if found.get("genome") and app.game.coins >= price:
            d.destroy()
            app.adopt(found["genome"])

    entry.bind("<KeyRelease>", check)
    d.bind("<Return>", done)
    add.config(command=done)
    tk.Button(d, text="Paste", width=8, command=paste).pack(before=shown)
    centre(app, d)
    entry.focus_force()
    d.entry, d.check, d.done, d.paste = entry, check, done, paste
    return d


class Share:
    """A fish's card, with its code, to send to a friend."""

    def __init__(self, app, pet, image, path):
        self.app, self.pet, self.image, self.path = app, pet, image, path
        self.win = box(app, f"Share {pet.name}")
        from PIL import Image
        small = io.BytesIO()                                              # a smooth, smaller copy to look at
        image.resize((340, 510), Image.LANCZOS).save(small, "PNG")
        self.picture = tk.PhotoImage(data=base64.b64encode(small.getvalue()))
        shown = tk.Label(self.win, image=self.picture, bd=0)
        shown.image = self.picture                      # the window outlives this object
        shown.pack(padx=14, pady=(14, 8))
        code = genes.to_code(pet.genome)
        line = tk.Frame(self.win)
        line.pack(fill="x", padx=14)
        entry = tk.Entry(line, width=34)
        entry.insert(0, code)
        entry.config(state="readonly", readonlybackground=theme.PANEL, fg=theme.CREAM)
        entry.pack(side="left", fill="x", expand=True, ipady=3)
        tk.Button(line, text="Copy code", command=lambda: app.copy_code(pet)).pack(side="left", padx=(6, 0))
        row = tk.Frame(self.win)
        row.pack(fill="x", padx=14, pady=10)
        tk.Button(row, text="Copy picture", command=lambda: app.copy_card(image)).pack(side="left")
        tk.Button(row, text="Save picture", command=lambda: app.save_card(pet, path)).pack(side="left", padx=6)
        tk.Label(row, text="Friends add the fish with the code.", fg=theme.DIM).pack(side="right")
        centre(app, self.win)

    def alive(self):
        return bool(self.win.winfo_exists())


class Daily:
    """Today's fish for sale, one card each."""

    def __init__(self, app):
        self.app = app
        app.game.refresh_daily(time.time())
        self.win = box(app, "Today's fish")
        self.head = tk.Label(self.win, pady=8)
        self.head.pack()
        self.row = tk.Frame(self.win)
        self.row.pack(padx=8, pady=(0, 10))
        self.shown, self.cards = None, []
        self.refresh()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def card(self, offer):
        pet = g.Pet(genes.type_of(offer["genes"]), "", genome=offer["genes"])
        look = genes.phenotype(offer["genes"])
        frame = tk.Frame(self.row, bd=1, relief="solid", padx=10, pady=8)
        frame.pack(side="left", padx=4, fill="y")
        holder = tk.Frame(frame, width=180, height=130)
        holder.pack()
        holder.pack_propagate(False)
        picture = tk.Label(holder)
        picture.pack(expand=True)
        tk.Label(frame, text=pet.type_name, font=("Segoe UI", 10, "bold"), wraplength=180).pack()
        extras = [name for name, has in (("Shimmer", look["shimmer"]), ("Giant", look["giant"]),
                                         ("Dumbo fins", look["ears"])) if has]
        for line in (f"Type: {genes.TYPE_NAMES[pet.kind]}", f"Stage: {offer['stage'].title()}",
                     f"Gender: {offer['sex'].title()} {g.SIGNS[offer['sex']]}",
                     f"Pattern: {look['pattern'].title()}", f"Special: {', '.join(extras) or 'none'}"):
            tk.Label(frame, text=line).pack(anchor="w")
        for part, label in (("body", "Body"), ("fin", "Fins"), ("accent", "Accent")):
            line = tk.Frame(frame)
            line.pack(anchor="w")
            tk.Label(line, width=2, bg="#%02x%02x%02x" % tuple(look[part]), relief="solid", bd=1).pack(side="left")
            tk.Label(line, text=f"{label}: {genes.colour_name(look[part])}").pack(side="left", padx=4)
        buy = tk.Button(frame, width=18, text=f"Buy  -  {offer['price']} coins",
                        command=lambda: (self.app.buy_daily(offer), self.refresh()))
        buy.pack(pady=(8, 0))
        return {"offer": offer, "pet": pet, "picture": picture, "buy": buy, "file": None}

    def refresh(self):
        game = self.app.game
        offers = [id(o) for o in game.daily]
        if offers != self.shown:                       # sold, or a new day
            self.shown = offers
            for child in self.row.winfo_children():
                child.destroy()
            self.cards = [self.card(o) for o in game.daily]
            if not self.cards:
                tk.Label(self.row, padx=60, pady=30, text="All sold. Come back tomorrow.").pack()
        self.head.config(text=f"You have {game.coins} coins   •   new fish every day")
        for c in self.cards:
            c["buy"].config(state="normal" if game.coins >= c["offer"]["price"] else "disabled")
            art = self.app.art_for(c["pet"], None)     # painted in the background the first time
            file = os.path.join(paths.art_dir(art), c["offer"]["stage"], "swim_0.png")
            if file != c["file"]:
                c["file"] = file
                c["picture"].image = tk.PhotoImage(file=file)
                c["picture"].config(image=c["picture"].image)

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)


class Wallpapers:
    """Every wallpaper to look at: today's for sale, and the ones you own."""
    BIG, SMALL, ACROSS = 4, 12, 5                      # pictures are shown at 1/4 and 1/12 size

    def __init__(self, app):
        self.app = app
        app.game.refresh_daily(time.time())
        self.win = box(app, "Wallpapers")
        self.head = tk.Label(self.win, pady=8)
        self.head.pack()
        self.sale = tk.Frame(self.win, bd=1, relief="solid", padx=10, pady=8)
        self.sale.pack(padx=10)
        self.gallery = tk.Frame(self.win)
        self.gallery.pack(padx=10, pady=10)
        self.pictures = {}
        self.shown = None
        self.refresh()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def picture(self, key, parent, size):
        if (key, size) not in self.pictures:
            file = paths.background_file(g.BACKGROUNDS[key][2])
            self.pictures[key, size] = tk.PhotoImage(file=file).subsample(size, size)
        label = tk.Label(parent, image=self.pictures[key, size])
        label.pack()
        return label

    def thumb_size(self):
        any_key = next(iter(g.BACKGROUNDS))
        self.picture(any_key, tk.Frame(self.win), self.SMALL)       # sizes it like the real ones
        image = self.pictures[any_key, self.SMALL]
        return image.width(), image.height()

    def refresh(self):
        game = self.app.game
        sale = game.daily_background
        state = (id(sale), game.coins >= (sale or {}).get("price", 0), tuple(sorted(game.backgrounds)),
                 game.wallpaper, bool(game.original_wallpaper))
        self.head.config(text=f"You have {game.coins} coins   \u2022   one new wallpaper each day")
        if state == self.shown:
            return
        self.shown = state
        for frame in (self.sale, self.gallery):
            for child in frame.winfo_children():
                child.destroy()
        if sale:
            tk.Label(self.sale, text="On sale today", font=("Segoe UI", 10, "bold")).pack(pady=(0, 4))
            self.picture(sale["key"], self.sale, self.BIG)
            tk.Label(self.sale, text=g.BACKGROUNDS[sale["key"]][0], font=("Segoe UI", 10, "bold")).pack(pady=(6, 0))
            tk.Button(self.sale, width=26, text=f"Buy and use  -  {sale['price']} coins",
                      state="normal" if game.coins >= sale["price"] else "disabled",
                      command=self.buy).pack(pady=(4, 0))
        else:
            left = any(k not in game.backgrounds for k in g.BACKGROUNDS)
            tk.Label(self.sale, padx=70, pady=30,
                     text="Sold for today. Come back tomorrow." if left else "You have every wallpaper.").pack()
        tk.Label(self.gallery, text="Your collection", font=("Segoe UI", 10, "bold")).grid(
            row=0, column=0, columnspan=self.ACROSS, sticky="w")
        # what you own is shown; today's is above; the rest stay a surprise
        keys = [k for k in g.BACKGROUNDS if k in game.backgrounds or not (sale and sale["key"] == k)]
        for n, key in enumerate(keys):
            card = tk.Frame(self.gallery, bd=1, relief="solid", padx=4, pady=4)
            card.grid(row=1 + n // self.ACROSS, column=n % self.ACROSS, padx=3, pady=3, sticky="n")
            if key in game.backgrounds:
                self.picture(key, card, self.SMALL)
                tk.Label(card, text=g.BACKGROUNDS[key][0]).pack()
                on = game.wallpaper == key
                tk.Button(card, width=14, text="In use" if on else "Use", state="disabled" if on else "normal",
                          command=lambda k=key: self.app.use_wallpaper(k)).pack()
            else:
                w, h = self.thumb_size()
                mystery = tk.Canvas(card, width=w, height=h, bg="#1c2a44", highlightthickness=0)
                mystery.create_text(w // 2, h // 2, text="?", fill="#8fb4e8", font=("Segoe UI", 28, "bold"))
                mystery.pack()
                tk.Label(card, text="Mystery wallpaper", fg=theme.DIM).pack()
        if game.backgrounds and (game.original_wallpaper or not game.wallpaper):
            on = not game.wallpaper
            row = tk.Frame(self.gallery)
            row.grid(row=9, column=0, columnspan=self.ACROSS, pady=(6, 0), sticky="w")
            tk.Label(row, text="Your own wallpaper", width=22, anchor="w").pack(side="left")
            tk.Button(row, width=10, text="In use" if on else "Use", state="disabled" if on else "normal",
                      command=lambda: self.app.use_wallpaper("")).pack(side="left")

    def buy(self):
        self.app.buy_wallpaper()
        self.refresh()

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)


class Decorations:
    """The decorations for sale, each as it looks in the water."""

    def __init__(self, app):
        self.app = app
        self.win = box(app, "Decorations")
        self.head = tk.Label(self.win, pady=6)
        self.head.pack()
        row = tk.Frame(self.win)
        row.pack(padx=8, pady=(0, 10))
        self.buttons = {}
        for kind, (label, price) in g.DECOR.items():
            card = tk.Frame(row, bd=1, relief="solid", padx=6, pady=6)
            card.pack(side="left", padx=4, fill="y")
            water = tk.Canvas(card, width=170, height=150, bg="#9fd8ee", highlightthickness=0)
            water.pack()
            water.create_rectangle(0, 128, 170, 150, fill="#e8cc8c", outline="")          # sand
            water.image = tk.PhotoImage(file=os.path.join(paths.BUNDLE, "sprites", "items", kind + ".png"))
            water.create_image(85, 132, image=water.image, anchor="s")
            tk.Label(card, text=label, font=("Segoe UI", 10, "bold")).pack(pady=(6, 0))
            buy = tk.Button(card, width=18, command=lambda k=kind: (self.app.buy(k), self.refresh()))
            buy.pack(pady=(4, 0))
            self.buttons[kind] = (buy, price)
        self.refresh()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def refresh(self):
        game = self.app.game
        self.head.config(text=f"You have {game.coins} coins   \u2022   drag a decoration to move it")
        for kind, (buy, price) in self.buttons.items():
            if kind in game.owned:
                buy.config(text="Owned", state="disabled")
            else:
                buy.config(text=f"Buy  -  {price} coins", state="normal" if game.coins >= price else "disabled")

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)


class FishShop:
    """Every type for sale, so you can see its shape.  Colours stay a surprise."""
    ACROSS = 6

    def __init__(self, app):
        self.app = app
        self.win = box(app, "Fish shop")
        self.head = tk.Label(self.win, pady=6)
        self.head.pack()
        grid = tk.Frame(self.win)
        grid.pack(padx=8, pady=(0, 10))
        self.buttons = {}
        kinds = [*((k, label) for k, (label, _) in g.FISH.items()), (g.MYSTERY, "Mystery Fish")]
        for n, (kind, label) in enumerate(kinds):
            card = tk.Frame(grid, bd=1, relief="solid", padx=6, pady=5)
            card.grid(row=n // self.ACROSS, column=n % self.ACROSS, padx=3, pady=3, sticky="nsew")
            holder = tk.Frame(card, width=176, height=112)
            holder.pack()
            holder.pack_propagate(False)
            folder = paths.art_dir(f"types/{kind}")
            stage = "adult" if os.path.isdir(os.path.join(folder, "adult")) else "baby"
            picture = tk.Label(holder)
            picture.image = tk.PhotoImage(file=os.path.join(folder, stage, "swim_0.png"))
            picture.config(image=picture.image)
            picture.pack(expand=True)
            tk.Label(card, text=label, font=("Segoe UI", 10, "bold")).pack()
            owned = tk.Label(card)
            owned.pack()
            buy = tk.Button(card, width=18, command=lambda k=kind: (self.app.buy_fish(k), self.refresh()))
            buy.pack(pady=(3, 0))
            self.buttons[kind] = (buy, owned)
        self.refresh()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def refresh(self):
        game = self.app.game
        self.head.config(text=f"You have {game.coins} coins   •   colours, pattern and gender are a surprise")
        for kind, (buy, owned) in self.buttons.items():
            price, have = game.price(kind), sum(p.kind == kind for p in game.fish)
            buy.config(text=f"Buy  -  {price} coins", state="normal" if game.coins >= price else "disabled")
            owned.config(text=f"you have {have}" if have else " ")

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)


class MyFish:
    """Every fish you own, swimming or put away."""
    COLUMNS = (("name", "Name", 130), ("sex", "Gender", 70), ("type", "Type", 190), ("stage", "Stage", 75),
               ("mood", "Mood", 70), ("ribbons", "Ribbons", 60), ("where", "Where", 80))

    def __init__(self, app):
        self.app = app
        sandbox = app.game.sandbox
        self.win = box(app, "Sandbox fish" if sandbox else "My fish")
        self.top = tk.Label(self.win, pady=6)
        self.top.pack()
        frame = tk.Frame(self.win)
        frame.pack(padx=10)
        self.tree = ttk.Treeview(frame, columns=[c[0] for c in self.COLUMNS], show="headings",
                                 height=9, selectmode="browse")
        for key, title, width in self.COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.config(yscrollcommand=bar.set)
        self.tree.pack(side="left")
        bar.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.buttons())
        self.tree.bind("<Double-1>", lambda e: self.toggle())

        row = tk.Frame(self.win)
        row.pack(pady=8)
        self.toggle_button = tk.Button(row, width=12, command=self.toggle)
        self.rename_button = tk.Button(row, width=12, text="Rename...",
                                       command=lambda: ask_name(app, self.picked()))
        if sandbox:                              # nothing to lose here, so no "are you sure"
            self.release_button = tk.Button(row, width=12, text="Remove",
                                            command=lambda: app.release(self.picked()))
        else:
            self.release_button = tk.Button(row, width=12, text="Release...",
                                            command=lambda: confirm_release(app, self.picked()))
        self.sell_button = None
        if not sandbox:
            self.sell_button = tk.Button(row, width=12, command=lambda: confirm_sell(app, self.picked()))
        for b in (self.toggle_button, self.rename_button, self.sell_button, self.release_button):
            if b:
                b.pack(side="left", padx=4)
        self.add_button = None
        if sandbox:
            self.add_button = tk.Menubutton(row, text="Add a fish", width=12, relief="raised")
            menu = tk.Menu(self.add_button, tearoff=0)
            for key, (label, _) in g.FISH.items():
                menu.add_command(label=label, command=lambda k=key: app.add_free(k))
            self.add_button.config(menu=menu)
            self.add_button.pack(side="left", padx=4)
        tk.Checkbutton(row, text="Show names on screen", variable=app.names_choice,
                       command=app.set_show_names).pack(side="left", padx=12)

        self.pets = {}
        self.refresh()
        first = self.tree.get_children()
        if first:
            self.tree.selection_set(first[0])
        self.buttons()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def picked(self):
        chosen = self.tree.selection()
        return self.pets.get(chosen[0]) if chosen else None

    def refresh(self):
        game = self.app.game
        self.pets = {str(id(p)): p for p in game.fish}
        for row in self.tree.get_children():
            if row not in self.pets:
                self.tree.delete(row)
        for index, (row, p) in enumerate(self.pets.items()):
            values = (p.name, f"{p.sign} {p.sex.title()}", p.type_name, p.stage.title(), p.mood,
                      f"\u2605 {p.ribbons}" if p.ribbons else "", "In tank" if p.shown else "Put away")
            if not self.tree.exists(row):
                self.tree.insert("", index, iid=row, values=values)
            elif tuple(self.tree.item(row, "values")) != values:
                self.tree.item(row, values=values)
        rest = (f"Sandbox: {len(game.fish)} fish   •   free, no coins" if game.sandbox
                else f"{len(game.fish)} fish owned   •   {game.coins} coins")
        self.top.config(text=f"{len(game.tank)} of {game.capacity} places in the tank used   •   {rest}")
        self.buttons()

    def buttons(self):
        pet, game = self.picked(), self.app.game
        state = lambda ok: "normal" if ok else "disabled"
        self.toggle_button.config(text="Put away" if pet and pet.shown else "Show in tank",
                                  state=state(pet and game.can_toggle(pet)))
        self.rename_button.config(state=state(pet))
        if self.add_button:
            self.add_button.config(state=state(len(game.tank) < game.capacity))
        can_go = state(pet and (not pet.shown or len(game.tank) > 1))
        self.release_button.config(state=can_go)
        if self.sell_button:
            self.sell_button.config(state=can_go,
                                    text=f"Sell ({game.sell_value(pet)})..." if pet else "Sell...")

    def toggle(self):
        pet = self.picked()
        if pet and self.app.game.can_toggle(pet):
            self.app.set_shown(pet, not pet.shown)

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)


class Book:
    """Everything you have ever owned: types, patterns, special traits and every combination."""
    CELL = (30, 22)
    NEED = {"types": len(genes.TYPES), "patterns": len(genes.PATTERNS)}

    def __init__(self, app):
        self.app = app
        self.win = box(app, "Collection book")
        self.head = tk.Label(self.win, pady=6)
        self.head.pack()
        self.tabs = ttk.Notebook(self.win)
        self.tabs.pack(padx=8, pady=(0, 10))
        self.pages = {}
        for key, title in (("types", "Types"), ("patterns", "Patterns"), ("combos", "Combinations")):
            self.pages[key] = tk.Frame(self.tabs, padx=6, pady=6)
            self.tabs.add(self.pages[key], text=title)
        self.pictures, self.shown = {}, None
        self.refresh()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def thumb(self, kind):
        if kind not in self.pictures:
            folder = paths.art_dir(f"types/{kind}")
            self.pictures[kind] = tk.PhotoImage(file=os.path.join(folder, "adult", "swim_0.png")).subsample(2, 2)
        return self.pictures[kind]

    def refresh(self):
        book = self.app.game.book
        state = tuple((k, tuple(sorted(v))) for k, v in sorted(book.items()))
        if state == self.shown:
            return
        self.shown = state
        self.head.config(text=f"Types {len(book['types'])}/{len(genes.TYPES)}   \u2022   "
                              f"Patterns {len(book['patterns'])}/{len(genes.PATTERNS)}   \u2022   "
                              f"Combinations {len(book['combos'])}/{self.app.game.book_size()}")
        for page in self.pages.values():
            for child in page.winfo_children():
                child.destroy()
        self.types_page(book)
        self.patterns_page(book)
        self.combos_page(book)

    def types_page(self, book):
        for n, kind in enumerate(genes.TYPE_NAMES):
            card = tk.Frame(self.pages["types"], bd=1, relief="solid", padx=6, pady=4)
            card.grid(row=n // 5, column=n % 5, padx=3, pady=3, sticky="nsew")
            holder = tk.Frame(card, width=100, height=70)
            holder.pack()
            holder.pack_propagate(False)
            found = kind in book["types"]
            if found:
                picture = tk.Label(holder, image=self.thumb(kind))
                picture.pack(expand=True)
            else:
                tk.Label(holder, text="?", font=("Segoe UI", 24, "bold"), fg=theme.DIM).pack(expand=True)
            tk.Label(card, text=genes.TYPE_NAMES[kind] if found else "Not found yet",
                     font=("Segoe UI", 9, "bold"), fg=theme.CREAM if found else theme.DIM).pack()

    def patterns_page(self, book):
        page = self.pages["patterns"]
        for row, pattern in enumerate(genes.PATTERNS):
            found = pattern in book["patterns"]
            chance = genes.RARITY[pattern]
            rare = "common" if chance >= 15 else "uncommon" if chance >= 6 else "rare" if chance >= 3 else "very rare"
            swatches = tk.Frame(page)
            swatches.grid(row=row, column=0, padx=6, pady=2)
            for colour in (genes.SCHEMES[pattern][0] if found else ((200, 200, 200),) * 3):
                tk.Label(swatches, width=2, bg="#%02x%02x%02x" % tuple(colour), relief="solid", bd=1).pack(side="left")
            tk.Label(page, text=pattern.title() if found else "???", width=14, anchor="w",
                     font=("Segoe UI", 10, "bold")).grid(row=row, column=1, sticky="w")
            bonus = g.SELL_BONUS.get(pattern)
            note = f"{rare}" + (f", sells for {round((bonus - 1) * 100)}% more" if found and bonus else "")
            tk.Label(page, text=note if found else f"Not found yet ({rare})", anchor="w", fg=theme.DIM).grid(
                row=row, column=2, sticky="w", padx=8)
        row = len(genes.PATTERNS)
        for extra, label, line in (("shimmer", "Shimmer", "a sparkling body, sells for 30% more"),
                                   ("giant", "Giant", "half as big again, sells for 30% more")):
            found = extra in book["extras"]
            tk.Label(page, text="\u2605", fg=theme.GOLD if found else theme.GREY).grid(row=row, column=0, pady=(8, 0))
            tk.Label(page, text=label if found else "???", anchor="w", font=("Segoe UI", 10, "bold")).grid(
                row=row, column=1, sticky="w", pady=(8, 0))
            tk.Label(page, text=line if found else "Not found yet (special trait)", anchor="w", fg=theme.DIM).grid(
                row=row, column=2, sticky="w", padx=8, pady=(8, 0))
            row += 1

    def combos_page(self, book):
        page = self.pages["combos"]
        w, h = self.CELL
        left, top = 110, 112
        kinds, patterns = list(genes.TYPE_NAMES), genes.PATTERNS
        canvas = tk.Canvas(page, width=left + w * len(kinds) + 4, height=top + h * len(patterns) + 4,
                           highlightthickness=0)
        canvas.pack()
        for c, kind in enumerate(kinds):
            canvas.create_text(left + c * w + w / 2, top - 4, text=genes.TYPE_NAMES[kind], angle=90, anchor="w",
                               font=("Segoe UI", 8))
        for r, pattern in enumerate(patterns):
            canvas.create_text(left - 6, top + r * h + h / 2, text=pattern.title(), anchor="e", font=("Segoe UI", 8))
            for c, kind in enumerate(kinds):
                has = f"{kind}|{pattern}" in book["combos"]
                canvas.create_rectangle(left + c * w + 1, top + r * h + 1, left + (c + 1) * w - 1,
                                        top + (r + 1) * h - 1, fill="#e0b030" if has else "#e4e4e4",
                                        outline="#a07800" if has else "#c8c8c8")
        info = tk.Label(page, text="Point at a square to see which fish it is.", pady=4)
        info.pack()

        def point(event):
            c, r = (event.x - left) // w, (event.y - top) // h
            if 0 <= c < len(kinds) and 0 <= r < len(patterns):
                has = f"{kinds[c]}|{patterns[r]}" in book["combos"]
                info.config(text=f"{patterns[r].title()} {genes.TYPE_NAMES[kinds[c]]}:  "
                                 + ("found" if has else "not found yet"))

        canvas.bind("<Motion>", point)

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)


class Show:
    """Today's fish show: a theme, five rivals, and one of your fish to enter."""

    def __init__(self, app):
        self.app = app
        app.game.refresh_show(time.time())
        self.win = box(app, "Fish show")
        self.title = tk.Label(self.win, font=("Segoe UI", 12, "bold"), pady=6)
        self.title.pack()
        self.rules = tk.Label(self.win, justify="center", padx=14, text=(
            f"Fish that fit the theme get +{g.SHOW_THEME} points. Rarer patterns, pricier tails, shimmer and giants\n"
            f"score more, and so does a well-fed fish. Only healthy, fed adults can enter, one fish a day.\n"
            f"1st place wins {g.SHOW_PRIZES[1]} coins and a ribbon (+{round(g.SELL_RIBBON * 100)}% sell value), "
            f"2nd {g.SHOW_PRIZES[2]}, 3rd {g.SHOW_PRIZES[3]}."))
        self.rules.pack()
        self.entry = tk.Frame(self.win, pady=8)
        self.entry.pack()
        self.tree = ttk.Treeview(self.win, columns=("place", "fish", "score"), show="headings", height=6,
                                 selectmode="none")
        for key, title, width in (("place", "Place", 50), ("fish", "Fish", 330), ("score", "Score", 60)):
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        self.tree.pack(padx=12)
        self.tree.tag_configure("mine", background="#ffe9a8", font=("Segoe UI", 9, "bold"))
        self.note = tk.Label(self.win, pady=8)
        self.note.pack()
        self.picks, self.shown, self.choice = {}, None, tk.StringVar(self.win)
        self.refresh()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def refresh(self):
        game = self.app.game
        game.refresh_show(time.time())
        show = game.show
        eligible = [p for p in game.own if game.can_enter(p)]
        state = (show["day"], bool(show["result"]), tuple(id(p) for p in eligible))
        self.title.config(text=f"{game.theme_name(show['theme'])}   \u2022   {time.strftime('%A')}'s show")
        if state == self.shown:
            return
        self.shown = state
        for child in self.entry.winfo_children():
            child.destroy()
        for row in self.tree.get_children():
            self.tree.delete(row)
        result = show["result"]
        if result:
            tk.Label(self.entry, font=("Segoe UI", 10, "bold"), text=(
                f"{result['pet']} came {self.app_ordinal(result['place'])}"
                + (f" and won {result['prize']} coins!" if result["prize"] else "."))).pack()
            for n, row in enumerate(result["board"], 1):
                self.tree.insert("", "end", values=(n, row["title"], row["score"]), tags=("mine",) if row["mine"] else ())
            self.note.config(text="Come back tomorrow for the next show.")
            return
        for r in show["rivals"]:
            self.tree.insert("", "end", values=("-", r["title"], "?"))
        if not eligible:
            tk.Label(self.entry, text="None of your fish can enter right now.").pack()
            self.note.config(text="They need to be healthy, fed adults: feed or cure them, or let them grow.")
            return
        self.picks = {}
        for p in eligible:
            best = game.beauty(p.genome, show["theme"]) + g.SHOW_FED
            suit = "  \u2605 fits the theme" if game.fits(show["theme"], p.genome) else ""
            self.picks[f"{p.name}  -  {genes.title(p.genome)}  (about {best}){suit}"] = p
        self.choice.set(max(self.picks, key=lambda k: game.beauty(self.picks[k].genome, show["theme"])))
        tk.OptionMenu(self.entry, self.choice, *self.picks).pack(side="left", padx=6)
        tk.Button(self.entry, text="Enter this fish", width=14, command=self.enter).pack(side="left")
        self.note.config(text="Rivals are shown with their scores once you enter.")

    @staticmethod
    def app_ordinal(n):
        return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

    def enter(self):
        pet = self.picks.get(self.choice.get())
        if pet:
            self.app.enter_show(pet)
            self.refresh()

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)

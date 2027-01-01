"""The pages of the main window that keep themselves up to date: My fish, Quests, Wallpapers, Collection,
Fish show; and the small window with one fish's details.

Each takes (menu, parent), fills parent, the left page of the book, and menu.right, the other, and has refresh(), called about once a second: it changes only
what is different, so nothing flickers and lists stay where you scrolled them."""
import os
import time
import tkinter as tk
from tkinter import ttk

import contest
import expedition
import game as g
import genes
import legacy
import letters
import mytank
import pairs
import paths
import races
import shows
import paper
from paper import (AMBER, BAD, BOLD, CARD, FAINT, FONT, GLASS, GOLD, GOOD, HEAD, HEART, Hearts, INK, LARGE, LINE, LOW, MEDALS, MINT, PAPER, SEA, SMALL,
                   SOFT, button, card, label, scroller)

NATURE_NOTES = {"Feisty": "flares quickly and often wins face-offs. Scores higher in shows",
                "Shy": "keeps away from others, never flares. Once bonded, brings presents twice as often",
                "Zippy": "swims fast and rests little. Makes coins a little faster",
                "Lazy": "swims slowly and sleeps a lot. Gets hungry more slowly",
                "Curious": "visits your cursor and pokes sleepers. Sometimes finds a coin",
                "Greedy": "races for food. Grows a little faster"}


def hexed(colour):
    return "#%02x%02x%02x" % tuple(colour)


def swatch(parent, colour, width=2):
    """A square of a fish's colour, with a rim so a dark one shows too."""
    return tk.Label(parent, width=width, bg=hexed(colour), font=SMALL, bd=0, highlightthickness=1, highlightbackground=SOFT)


def clear(frame):
    for child in frame.winfo_children():
        child.destroy()


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def photo_print(app, parent, picture, note="Painting..."):
    """A photo taped onto the page."""
    frame = paper.art(app, "photo")
    shown = tk.Canvas(parent, width=frame.width(), height=frame.height() - 22, bg=PAPER, highlightthickness=0)
    shown.create_image(0, -8, image=frame, anchor="nw")
    middle = frame.width() / 2, frame.height() / 2 - 14
    if picture:
        shown.create_image(*middle, image=picture)
    else:
        shown.create_text(*middle, text=note, font=FONT, fill=INK)
    return shown


def snapshot(app, parent, picture, w=430, h=170, at=(0, 0)):
    """Part of a larger picture, taped onto the page.  The canvas it is on."""
    holder = tk.Canvas(parent, width=w + 16, height=h + 28, bg=PAPER, highlightthickness=0)
    holder.create_rectangle(4, 14, w + 14, h + 26, fill="#d9caa6", outline="")
    holder.create_rectangle(1, 11, w + 11, h + 21, fill="#fffbf1", outline=LINE)
    view = tk.Canvas(holder, width=w, height=h, bg=GLASS, highlightthickness=0)
    view.create_image(-at[0], -at[1], image=picture, anchor="nw")
    view.place(x=6, y=16)
    tape = paper.art(app, "tape")
    holder.pack(anchor="w")
    corner = tk.Canvas(holder, width=tape.width(), height=17, bg=PAPER, highlightthickness=0)       # the half of it above the photo
    corner.create_image(0, 0, image=tape, anchor="nw")
    corner.place(x=w // 2 - 40, y=0)
    return view


class Pictures:
    """Previews of fish and things, for a window with an `app` and a dict `pics`, freed with it."""

    def fit(self, key, file, w=150, h=70, like=None):
        """A preview, shrunk (or doubled if tiny) to fit a card; None if the file is not there.
        like: size it as this other picture would be sized, so the two stay in proportion."""
        if key not in self.pics:
            if not os.path.exists(file):
                return None
            img = tk.PhotoImage(file=file)
            ref = tk.PhotoImage(file=like) if like and os.path.exists(like) else img
            k = max(1, -(-ref.width() // w), -(-ref.height() // h))
            if k > 1:
                img = img.subsample(k, k)
            elif ref.width() * 2 <= w and ref.height() * 2 <= h:
                img = img.zoom(2, 2)
            self.pics[key] = img
        return self.pics[key]

    def painted(self, pet):
        """The folder of this fish's own pictures, "" while they are being painted, or its type's
        plain ones if they can't be."""
        art = self.app.art_for(pet)
        return art if pet.hidden or art.startswith("painted") or pet.painted in self.app.unpainted else ""

    def thumb(self, pet, w, h, stage=None):
        """A preview of a fish, or None while it is being painted."""
        art, stage = self.painted(pet), stage or pet.stage
        if art and pet.fry > 0 and "fry" in self.app.meta.get(art, {}):
            stage = "fry"
        if not art:
            return None
        folder = paths.art_dir(art)                 # sized by the grown fish: a baby must look smaller
        return self.fit((art, stage, w, h), os.path.join(folder, stage, "swim_0.png"), w, h,
                        os.path.join(folder, "adult", "swim_0.png"))


RESTED = "#3a8fc4"          # the colour of stamina


class FishInfo:
    """All there is to know about picked(), in the column `info` (on `canvas`), `wide` pixels wide.  `menu`
    makes the pictures."""
    wide = 430

    def details(self):
        pet = self.picked()
        if not pet:
            return
        picture = self.menu.thumb(pet, 250, 150)
        drawn = (id(pet), pet.name, pet.sex, pet.stage, pet.fry > 0, pet.hidden, pet.painted, tuple(pet.genome["giant"]),
                 self.app.ribbons(pet), pet.bonded, id(pairs.mate(self.app.game, pet)), str(picture))
        if drawn != self.drawn:
            same = self.drawn and self.drawn[0] == drawn[0]
            self.drawn, self.live = drawn, []
            clear(self.info)
            self.draw(pet, picture)
            if not same:
                self.canvas.yview_moveto(0)
        for update in self.live:
            update()

    def section(self, text):
        label(self.info, text, fg=SEA, font=HEAD, anchor="w", pady=0).pack(fill="x", pady=(8, 0))

    def line(self, name, value, fg=INK):
        """A fact: `value` is a text, or a function when it changes by itself."""
        row = tk.Frame(self.info, bg=PAPER)
        row.pack(fill="x")
        label(row, name, fg=SOFT, font=SMALL, width=12, anchor="nw").pack(side="left", anchor="n")
        shown = label(row, "" if callable(value) else value, fg=fg, font=SMALL, anchor="w", justify="left", wraplength=self.wide - 110)
        shown.pack(side="left", fill="x")
        if callable(value):
            self.live.append(lambda: shown.config(text=value()))

    def stat(self, name, value, cap, lift):
        """One of its stats, as a bar with a line at the fish's own cap (None: a secret), and the numbers behind it.
        lift: what food adds to it for now, in gold."""
        row = tk.Frame(self.info, bg=PAPER)
        row.pack(fill="x", pady=1)
        label(row, name, fg=SOFT, font=SMALL, width=12, anchor="w").pack(side="left")
        shown = label(row, font=BOLD, width=12, anchor="e")
        shown.pack(side="right")
        box = tk.Canvas(row, height=9, width=10, bg=CARD, highlightthickness=1, highlightbackground=INK)
        box.pack(side="left", fill="x", expand=True)
        extra = box.create_rectangle(0, 0, 0, 12, outline="", fill=GOLD)
        fill = box.create_rectangle(0, 0, 0, 12, outline="", fill=SEA)
        mark = box.create_line(0, 0, 0, 12, fill=INK, width=2)

        def update(event=None):
            wide = (box.winfo_width() - 2) / contest.STAT_CAP
            box.coords(fill, 0, 0, 1 + wide * value(), 12)
            box.coords(extra, 0, 0, 1 + wide * (value() + lift()), 12)
            box.coords(mark, wide * (cap or -9), 0, wide * (cap or -9), 12)
            shown.config(text=f"{value()}{f' +{lift()}' if lift() else ''} / {cap or '?'}")

        box.bind("<Configure>", update)
        self.live.append(update)

    def bar(self, share, text, colour=lambda share: SEA):
        """A bar that follows share() (0 to 1), with text() under it."""
        box = tk.Canvas(self.info, height=11, width=10, bg=CARD, highlightthickness=1, highlightbackground=INK)
        box.pack(fill="x", pady=(2, 0))
        fill = box.create_rectangle(0, 0, 0, 12, outline="")
        under = label(self.info, font=SMALL, anchor="w", justify="left", wraplength=self.wide)
        under.pack(fill="x")

        def update(event=None):
            part = max(0.0, min(1.0, share()))
            box.coords(fill, 0, 0, 1 + (box.winfo_width() - 2) * part, 12)
            box.itemconfig(fill, fill=colour(part))
            under.config(text=text())

        box.bind("<Configure>", update)
        self.live.append(update)

    def draw(self, pet, picture):
        game = self.app.game
        self.menu.photo_print(self.info, picture).pack()
        head = tk.Frame(self.info, bg=PAPER)
        head.pack(fill="x")
        if not game.sandbox:
            hearts = Hearts(head, 18)
            hearts.pack(side="right", anchor="s", pady=(0, 4))
            self.live.append(lambda: hearts.show(pet.hearts))
        label(head, f"{pet.name} {pet.sign}", font=("Segoe Print", -24, "bold"), anchor="w", pady=0).pack(side="left")
        row = tk.Frame(self.info, bg=PAPER)
        row.pack(fill="x")
        if not game.sandbox and not pet.hidden:
            tk.Label(row, text=f"Grade {pet.grade}", bg=paper.GRADES[pet.grade], fg="#ffffff", font=BOLD, padx=8, pady=0).pack(side="right", anchor="n")
        label(row, pet.type_name, fg=SOFT, anchor="w", justify="left", wraplength=self.wide - 110).pack(side="left")

        self.section("Growth")
        self.bar(lambda: self.growth(pet)[0], lambda: self.growth(pet)[1])
        self.section("Food")
        self.bar(lambda: self.fullness(pet), lambda: self.hunger(pet),
                 lambda part: GOOD if part > .5 else LOW if part > .2 else BAD)
        if not game.sandbox:
            self.bar(lambda: contest.stamina(pet, time.time()) / contest.max_stamina(pet), lambda: self.rested(pet), lambda part: RESTED)

        self.section("About")
        self.line("Gender", pet.sex.title())
        if not game.sandbox:
            self.line("Life", lambda: (lambda text: text[0].upper() + text[1:])(legacy.age(pet)))
        self.line("Personality", f"{pet.nature}: {NATURE_NOTES[pet.nature]}")
        if not game.sandbox:
            if pet.bonded:
                self.line("Bond", lambda: "Best friends: it brings you presents" + (", two at a time" if pet.gold == g.HEARTS else "")
                          + (f", {round(100 * g.GOLD_GIFT * pet.gold)}% sooner" if pet.gold else ""))
            mate = pairs.mate(game, pet)
            self.line("Partner", lambda: f"\u2665 {mate.name}" if mate else "none yet")
        if pet.parents:
            self.line("Parents", " and ".join(pet.parents))
        if not game.sandbox:
            self.line("Coins made", lambda: str(pet.earned))
            self.line("Sells for", lambda: plural(game.sell_value(pet), "coin"))
            won = self.app.ribbons(pet)
            self.line("Shows won", "\u2605 " * min(won, 5) + str(won) if won else "none yet")
        self.line("Boosts", lambda: pet.boosts("\n") or "none")

        if not game.sandbox:
            self.section("Competition")
            for stat in contest.STATS:
                self.stat(stat.title(), lambda s=stat: pet.stats[s], None if pet.hidden else pet.caps[stat], lambda s=stat: contest.lift(pet, s))
            self.line("From play", lambda: f"{pet.played[1] if pet.played[0] == contest.today(time.time()) else 0} of {g.GYM_DAY} points today")
            self.line("Condition", lambda: contest.CONDITIONS[contest.form(game, pet, time.time())[0]][0])
            self.line("Mood", lambda: contest.MOODS[contest.form(game, pet, time.time())[1]][0])
            self.line("Level", lambda: f"{contest.LEVELS[pet.rank][0]}, races: {races.LEVELS[pet.race_rank][0]}")
            self.line("Trophies", lambda: self.trophies(pet))
            self.line("Invaders", lambda: f"{pet.defended} driven away" if pet.defended else "none driven away yet")
            shelf, state = tk.Frame(self.info, bg=PAPER), []
            shelf.pack(fill="x")

            def fill():                         # the best ones, as pictures
                import arena                    # it builds on this module
                best = arena.trophy_art(self.app, pet)
                if best != state:
                    state[:] = best
                    clear(shelf)
                    for image in best:
                        tk.Label(shelf, image=image, bg=PAPER).pack(side="left", padx=(0, 4))

            self.live.append(fill)

        self.section("Heredity")
        if pet.hidden:
            label(self.info, "A mystery until it grows up.", fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
            return
        for name, shown, hides in genes.heredity(pet.genome):
            self.line(name, shown + (f"  (carries {hides})" if hides else ""))
        look = genes.phenotype(pet.genome)
        for part, name in (("body", "Body"), ("fin", "Fins"), ("accent", "Accent")):
            row = tk.Frame(self.info, bg=PAPER)
            row.pack(fill="x", pady=1)
            label(row, name, fg=SOFT, font=SMALL, width=11, anchor="w").pack(side="left")
            swatch(row, look[part], 3).pack(side="left")
            label(row, f" {genes.colour_name(look[part])}", font=SMALL, width=9, anchor="w").pack(side="left")
            label(row, "from", fg=SOFT, font=SMALL).pack(side="left", padx=(0, 3))
            for colour in pet.genome[part]:
                swatch(row, colour).pack(side="left", padx=1)
        label(self.info, "A baby gets one of the two genes for each trait from each parent. Carried ones can show "
              "up in the babies.", fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=self.wide).pack(fill="x", pady=(4, 0))

    @staticmethod
    def growth(pet):
        """(share of the way to the next stage, in words)"""
        now = f"A fry for {int(pet.fry // 60)}:{int(pet.fry % 60):02d} more. " if pet.fry > 0 else ""
        step = pet.growth()
        if not step:
            return 1.0, now + "Adult: fully grown"
        stage, eaten, need = step
        article = "an" if stage[0] in "aeiou" else "a"
        return eaten / need, (f"{now}{pet.stage.title()}: {eaten} of {need} meals eaten.\n"
                              f"{plural(need - eaten, 'more meal')} to become {article} {stage}.")

    @staticmethod
    def trophies(pet):
        import arena                        # it builds on this module
        return arena.trophy_text(pet) or "none yet"

    def fullness(self, pet):
        return 1.0 if self.app.game.sandbox else 1.0 if pet.care_until else 0.0 if pet.sick else 1 - pet.hunger / g.HUNGRY

    def rested(self, pet):
        import arena                        # it builds on this module
        return arena.stamina_text(self.app.game, pet, time.time())

    def hunger(self, pet):
        game = self.app.game
        if game.sandbox:
            return "Never hungry in the sandbox"
        if pet.care_until:
            return f"In fish care: it is fed there. {self.app.care_left(pet).capitalize()}."
        if pet.away:
            return "On an expedition: it finds its own food there."
        if pet.sick:
            return "Sick: it needs medicine before it can eat"
        if pet.ill:
            return f"Unwell: take it to fish care. {round(100 * max(0.0, self.fullness(pet)))}% full."
        text = f"{pet.mood}, {round(100 * max(0.0, self.fullness(pet)))}% full. "
        if not pet.shown:
            return text + "Paused while it is put away."
        if "autofeeder" in game.owned:
            return text + "The auto feeder feeds it."
        if pet.hunger >= g.HUNGRY:
            return text + "Feed it now!"
        pace = (1 + g.MURK_RATE * game.murk) * game.hunger_pace(pet)     # algae makes them hungry sooner
        return text + f"Hungry in {plural(max(1, round((g.HUNGRY - pet.hunger) / pace / 60)), 'minute')}."


class FishWindow(Pictures, FishInfo):
    """The details of one fish in a small window of their own."""

    wide = 350

    def __init__(self, app, pet):
        self.app, self.pet, self.menu, self.pics = app, pet, self, {}
        self.drawn, self.live = None, []
        self.win = mytank.box(app, "Fish details")
        self.win.configure(bg=PAPER)
        self.win.geometry("400x620")
        row = tk.Frame(self.win, bg=PAPER)
        row.pack(side="bottom", fill="x", padx=10, pady=8)
        button(row, "Close", self.close).pack(side="right")
        button(row, "All my fish...", self.all_fish, gold=False).pack(side="left")
        area, self.canvas, self.info = scroller(self.win)
        area.pack(fill="both", expand=True, padx=(10, 2), pady=(8, 0))
        self.win.bind("<MouseWheel>", self.wheel)
        self.details()
        mytank.centre(app, self.win)
        self.win.after(1000, self.tick)

    def photo_print(self, *a):
        return photo_print(self.app, *a)

    def alive(self):
        return bool(self.win.winfo_exists())

    def close(self):
        self.win.destroy()

    def picked(self):
        return self.pet if self.pet in self.app.game.fish else None

    def all_fish(self):
        pet = self.pet
        self.close()
        self.app.show_game_menu("fish", pet)

    def wheel(self, event):
        if self.canvas.scrolls():
            self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def tick(self):
        if not self.alive():
            return
        if not self.picked():                 # sold, or gone some other way
            self.close()
            return
        if self.win.winfo_viewable():
            self.details()
        self.win.after(1000, self.tick)


class MyFish(FishInfo):
    """Every fish you own, swimming or put away, and all there is to know about the one you pick."""
    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        app, sandbox = self.app, self.app.game.sandbox
        self.head = label(parent, fg=SOFT, anchor="w", font=SMALL)
        self.head.pack(fill="x", pady=(0, 4))
        area, self.canvas, self.info = scroller(menu.right)
        area.pack(fill="both", expand=True)

        row = tk.Frame(parent, bg=PAPER)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        frame = tk.Frame(parent, bg=PAPER)
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=("state",), show="tree", selectmode="browse", style="Paper.Treeview")
        self.tree.column("#0", width=300, minwidth=50, anchor="w")
        self.tree.column("state", width=140, minwidth=50, anchor="w")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview, style="Paper.Vertical.TScrollbar")

        def scrolled(first, last):
            bar.set(first, last)
            if (float(first) > 0 or float(last) < 1) != bool(bar.winfo_manager()):
                bar.pack_forget() if bar.winfo_manager() else bar.pack(side="right", fill="y", before=self.tree)

        self.tree.config(yscrollcommand=scrolled)
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: (self.buttons(), self.details()))
        self.tree.bind("<Double-1>", lambda e: self.toggle())
        self.blank = tk.PhotoImage(master=self.tree, width=100, height=58)          # as wide as a thumb, so the names line up
        self.framed = {}

        self.toggle_button = button(row, "", self.toggle)
        self.rename_button = button(row, "Rename...", lambda: mytank.ask_name(app, self.picked()), gold=False)
        self.share_button = button(row, "Share...", lambda: app.share_fish(self.picked()), gold=False)
        self.sell_button = self.add_button = None
        if sandbox:                              # nothing to lose here, so no "are you sure"
            self.release_button = button(row, "Remove", lambda: app.release(self.picked()), gold=False)
            self.add_button = tk.Menubutton(row, text="Add a fish", bg=GOLD, fg=INK, activebackground=MINT, activeforeground=INK)
            menu = tk.Menu(self.add_button, tearoff=0)
            for key, (name, _) in g.FISH.items():
                menu.add_command(label=name, command=lambda k=key: app.add_free(k))
            self.add_button.config(menu=menu)
        else:
            self.sell_button = button(row, "Sell...", lambda: mytank.confirm_sell(app, self.picked()), gold=False)
            self.release_button = button(row, "Release...", self.let_go, gold=False)
        for b in (self.toggle_button, self.rename_button, self.share_button, self.sell_button, self.release_button,
                  self.add_button):
            if b:
                b.pack(side="left", padx=(0, 4))
        self.pets, self.listed, self.drawn, self.live = {}, {}, None, []
        self.refresh()

    def thumb(self, pet):
        """The fish in the middle of a picture as wide as every other."""
        small = self.menu.thumb(pet, 96, 56)
        if not small:
            return self.blank
        if small not in self.framed:
            even = self.framed[small] = tk.PhotoImage(master=self.tree, width=106, height=58)
            self.tree.tk.call(even, "copy", small, "-to", (100 - small.width()) // 2, max(0, (58 - small.height()) // 2))
        return self.framed[small]

    # ------------------------------------------------------------ the list
    def picked(self):
        chosen = self.tree.selection()
        return self.pets.get(chosen[0]) if chosen else None

    def pick(self, pet):
        if str(id(pet)) in self.pets:
            self.tree.selection_set(str(id(pet)))
            self.tree.see(str(id(pet)))
            self.buttons()
            self.details()

    def refresh(self):
        game = self.app.game
        self.pets = {str(id(p)): p for p in game.fish}
        for row in self.tree.get_children():
            if row not in self.pets:
                self.tree.delete(row)
        for index, (row, p) in enumerate(self.pets.items()):
            where = "in care" if p.care_until else "on an expedition" if p.away else "in the tank" if p.shown else "put away"
            grade = "" if game.sandbox or p.hidden else f"{p.grade}  \u2022  "
            kw = {"text": f"{p.name} {p.sign}\n{p.type_name}", "image": self.thumb(p),
                  "values": (f"{grade}{'Fry' if p.fry > 0 else p.stage.title() if game.sandbox or not p.elder else 'Ready to go' if p.leaving else 'Elder'}\n{p.mood}, {where}",)}
            now = kw["text"], str(kw["image"]), kw["values"]
            if not self.tree.exists(row):
                self.tree.insert("", index, iid=row, **kw)
            elif self.listed.get(row) != now:
                self.tree.item(row, **kw)
            self.listed[row] = now
        if not self.picked():
            self.tree.selection_set(self.tree.get_children()[0])
        self.head.config(text=f"{len(game.housed)} of {game.capacity} places in the tank used   \u2022   "
                              f"{len(game.fish)} fish {'in the sandbox' if game.sandbox else 'owned'}")
        self.buttons()
        self.details()

    def buttons(self):
        pet, game = self.picked(), self.app.game

        def enable(b, ok, **kw):
            b.config(state="normal" if ok else "disabled", **kw)

        enable(self.toggle_button, pet and game.can_toggle(pet), text="Put away" if pet and pet.shown else "Show in tank")
        enable(self.rename_button, pet)
        enable(self.share_button, pet and not pet.hidden and not game.sandbox)
        can_go = pet and game.can_spare(pet)
        leaving = pet and pet.leaving and not game.sandbox
        enable(self.release_button, can_go or leaving, text="Remove" if game.sandbox else "Goodbye..." if leaving else "Release...")
        if self.sell_button:
            enable(self.sell_button, can_go and not leaving, text=f"Sell ({game.sell_value(pet)})..." if pet else "Sell...")
        if self.add_button:
            self.add_button.config(state="normal" if len(game.housed) < game.capacity else "disabled")

    def let_go(self):
        pet = self.picked()
        self.app.say_goodbye(pet) if pet.leaving else mytank.confirm_release(self.app, pet)

    def toggle(self):
        pet = self.picked()
        if pet and self.app.game.can_toggle(pet):
            self.app.set_shown(pet, not pet.shown)


class Pairs:
    """Who belongs together, who is getting closer, and trying to pair two fish at once."""
    MOST = 12                      # couples of singles in the list, the closest first

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        area, self.paired, self.couples = scroller(parent)
        area.pack(fill="both", expand=True)
        label(self.couples, "Only a pair can breed. A healthy male and female adult that swim in the tank together become one by themselves in "
              f"about {pairs.BOND_TIME // 3600} hours. Matching them costs {pairs.MATCH_COST} coins and can fail: the closer they are, the better "
              f"the chance. After a squabble the same two need {pairs.MATCH_REST // 60} minutes.",
              fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(0, 6))
        self.pairs = tk.Frame(self.couples, bg=PAPER)
        self.pairs.pack(fill="x")
        area, self.canvas, self.body = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.shown = None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        couples = pairs.couples(game)
        singles = [(a, b) for a in game.tank if a.sex == "male" for b in pairs.suitors(game, a)]
        singles.sort(key=lambda two: -pairs.look(game, *two)["bond"])
        more, singles = max(0, len(singles) - self.MOST), singles[:self.MOST]
        thumbs = {id(p): self.menu.thumb(p, 90, 52) for two in couples + singles for p in two}
        waits = [pairs.why_not_breed(game, *two, now) for two in couples]
        blocks = [pairs.why_not_match(game, *two, now) for two in singles]
        rich = game.coins >= pairs.MATCH_COST, game.coins >= game.breed_cost
        state = (rich, more, game.auto_breed, [(id(a), id(b), a.name, b.name) for a, b in couples + singles], waits, blocks,
                 [round(100 * pairs.look(game, *two)["bond"]) for two in singles], [self.app.why_not_breed(*two) for two in couples],
                 [str(t) for t in thumbs.values()])
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        clear(self.pairs)
        self.heading(self.pairs, "Pairs", "Breeding by themselves is on: each pair rests 6 hours after laying eggs." if game.auto_breed
                     else "They can breed by themselves too: switch it on under Tank.")
        if not couples:
            label(self.pairs, "No pairs yet.", fg=SOFT, anchor="w").pack(fill="x", pady=(0, 6))
        for (a, b), wait in zip(couples, waits):
            box, row = self.row(self.pairs, a, b, thumbs)
            why = self.app.why_not_breed(a, b)
            label(box, f"{a.name} {a.sign}  \u2665  {b.name} {b.sign}", font=BOLD, anchor="w").pack(fill="x")
            note = why or (("By themselves: " + (wait or "any moment now")) if game.auto_breed else "Ready to breed")
            label(box, note, fg=SOFT if why or wait else SEA, font=SMALL, anchor="w", justify="left", wraplength=220).pack(fill="x")
            button(row, f"Breed  ({game.breed_cost} coins)", lambda a=a, b=b: (self.app.breed(a, b), self.refresh()),
                   not why and rich[1]).pack(side="left")
            button(row, "Separate...", lambda a=a, b=b: mytank.confirm_separate(self.app, a, b), gold=False).pack(side="left", padx=6)
        self.heading(self.body, "Singles", f"The closest {self.MOST}; {more} more could be matched from a fish's right-click menu." if more else "")
        if not singles:
            label(self.body, "It takes a single male and a single female, both adults and in the tank.", fg=SOFT, anchor="w", justify="left", wraplength=440).pack(fill="x")
        for (a, b), why in zip(singles, blocks):
            (box, row), bond = self.row(self.body, a, b, thumbs), pairs.look(game, a, b)
            label(box, f"{a.name} {a.sign}  and  {b.name} {b.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, why.capitalize() if why else f"Bond {round(100 * bond['bond'])}%   \u2022   chance to match {round(100 * pairs.chance(game, a, b))}%"
                  + ("\nSeparated: they won't pair up by themselves" if bond["apart"] else ""), justify="left", wraplength=220,
                  fg=LOW if why else SEA if bond["bond"] >= .5 else SOFT, font=SMALL, anchor="w").pack(fill="x")
            button(row, f"Match  ({pairs.MATCH_COST} coins)", lambda a=a, b=b: (self.app.matchmake(a, b), self.refresh()),
                   not why and rich[0]).pack(side="left")

    def heading(self, parent, title, note):
        self.menu.heading(parent, title, note)

    def row(self, parent, a, b, thumbs):
        """(where to write, where the buttons go)"""
        box = card(parent, padx=10, pady=6)
        box.outer.pack(fill="x", pady=3, padx=(0, 6))
        for pet in (a, b):
            picture = thumbs[id(pet)]
            holder = tk.Frame(box, bg=CARD, width=94, height=54)
            holder.pack(side="left", padx=(0, 4))
            holder.pack_propagate(False)
            tk.Label(holder, bg=CARD, **({"image": picture} if picture else {})).pack(expand=True)
        words = tk.Frame(box, bg=CARD)
        words.pack(side="left", fill="both", expand=True)
        row = tk.Frame(words, bg=CARD)
        row.pack(side="bottom", fill="x", pady=(4, 0))
        return words, row


class FishCare:
    """Where fish that are under the weather rest until they are well."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        label(parent, "Now and then a fish is under the weather: by bad luck, more often in murky water or when it goes "
              "hungry, or from training when its condition is low. It makes no coins and can't train, compete, breed or "
              f"be sold to a customer until it has rested here for {contest.clock(g.CARE_TIME)}, also while the game is "
              "closed. It leaves the tank meanwhile, is fed here, and swims back in once it is well.",
              fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(0, 10))
        self.room = snapshot(self.app, parent, self.app.picture(paths.BUNDLE, "sprites", "arena", "care.png"), 436, 230, (250, 20))
        menu.heading(menu.right, "Patients")
        area, self.canvas, self.body = scroller(menu.right)
        area.pack(fill="both", expand=True, pady=8)
        self.shown = None
        self.refresh()

    BEDS = ((212, 130), (100, 176), (325, 186), (60, 86), (380, 96))       # the first gets the moss

    def refresh(self):
        game = self.app.game
        pets = sorted((p for p in game.own if p.ill or p.care_until), key=lambda p: bool(p.care_until))
        thumbs = [self.menu.thumb(p, 110, 64) for p in pets]
        state = (game.care_price(), [(id(p), p.name, p.care_until, self.app.care_left(p) if p.care_until else "", str(t))
                                     for p, t in zip(pets, thumbs)])
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        self.room.delete("fish")
        resting = [t for p, t in zip(pets, thumbs) if p.care_until and t]
        for (x, y), picture in zip(self.BEDS, resting):
            self.room.create_image(x, y, image=picture, tags="fish")
        if not pets:
            label(self.body, "All your fish are well.", font=BOLD, fg=SEA, anchor="w").pack(fill="x")
        for pet, picture in zip(pets, thumbs):
            box = card(self.body)
            box.outer.pack(fill="x", pady=3, padx=(0, 6))
            tk.Label(box, bg=CARD, **({"image": picture} if picture else {})).pack(side="left", padx=(0, 12))
            if not pet.care_until:
                button(box, f"Put in care  ({game.care_price()} coins)",
                       lambda p=pet: self.app.put_in_care(p)).pack(side="right")
            label(box, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, f"Resting: {self.app.care_left(pet)}" if pet.care_until else "Under the weather: it needs rest",
                  fg=SEA if pet.care_until else LOW, font=SMALL, anchor="w").pack(fill="x")


class Quests:
    """Today's quests, and what customers are asking for."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.app.game.refresh_orders(time.time())
        self.app.game.refresh_quests(time.time())
        self.claims = tk.Frame(parent, bg=PAPER)                    # beside the title
        self.claims.place(relx=1, y=8, anchor="ne")
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True)
        self.drawn = menu.sketch(self.canvas)
        area, self.asked, self.wanted = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.shown = None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        game.refresh_quests(now)
        matching = [[p for p in game.own if game.matches(p, o)] for o in game.orders]
        state = (tuple(game.steps.items()), tuple(map(id, game.unpaid)), tuple((q["kind"], q["have"]) for q in game.quests), tuple(id(o) for o in game.orders), game.can_swap(now), tuple(game.helpers),
                 tuple(tuple((id(p), p.name, game.order_pay(p, o), game.can_spare(p)) for p in pets)
                       for o, pets in zip(game.orders, matching)))
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        clear(self.wanted)
        self.earlier()
        self.today()
        self.first_steps()
        self.menu.heading(self.wanted, "Customer requests", "Deliver a healthy adult for its sell value plus a bonus. New requests every day.")
        fresh = game.can_swap(now)
        button(self.wanted, "Refresh requests (1 a day)" if fresh else "Refreshed for today", self.swap, fresh, gold=False).pack(anchor="w", pady=(0, 8))
        if not game.orders:
            label(self.wanted, "No requests left. Refresh, or come back tomorrow." if fresh else "No requests left. New ones come tomorrow.", pady=10).pack()
        for order, pets in zip(game.orders, matching):
            self.card(order, pets)
        self.body.update_idletasks()
        room = self.canvas.master.winfo_height() - self.body.winfo_reqheight()
        self.drawn.place_forget() if room < 160 else self.drawn.place(relx=.5, rely=1, anchor="s")

    def heading(self, title, note):
        self.menu.heading(self.body, title, note)

    def earlier(self):
        """What there is to claim: a button for all of it, and what is left from before today."""
        game = self.app.game
        clear(self.claims)
        if len(game.unpaid) > 1:
            button(self.claims, f"Claim all  (+{sum(r['coins'] for r in game.unpaid)})", lambda: self.app.claim(game.unpaid)).pack()
        old = [r for r in game.unpaid if r["of"] != "step" and r["day"] != game.quests_day]
        if old:
            self.heading("From earlier days", "Finished, but not claimed yet.")
        for reward in old:
            self.goal(game.reward_name(reward), 1, 1, 0, "", reward)

    def first_steps(self):
        game = self.app.game
        left = [kind for kind in g.STEPS if not game.step_done(kind) or game.unclaimed("step", kind)]
        if not left:
            return
        done = sum(map(game.step_done, g.STEPS))
        self.heading("First steps", f"Try these once, in any order. {done} of {len(g.STEPS)} done.")
        for kind in left:
            text, need, coins, how = g.STEPS[kind]
            self.goal(text.format(n=need), game.steps.get(kind, 0), need, coins, how, game.unclaimed("step", kind))

    def today(self):
        game = self.app.game
        self.heading("Today's quests", "Claim the coins once you finish one; they wait for you. New ones tomorrow.")
        for quest in game.quests:
            _, need, coins = g.QUESTS[quest["kind"]]
            self.goal(game.quest_name(quest), quest["have"], need, coins, self.hint(quest["kind"]),
                      game.unclaimed("quest", quest["kind"]))
        if len(game.quests) == g.QUESTS_A_DAY:
            self.goal(f"Finish all {g.QUESTS_A_DAY}", sum(map(game.quest_done, game.quests)), g.QUESTS_A_DAY,
                      g.ALL_QUESTS_BONUS, "", game.unclaimed("all", "all"))

    def goal(self, text, have, need, coins, note, reward=None):
        """One thing to do.  reward: it is done, and these coins wait to be claimed."""
        done = have >= need
        box = tk.Frame(self.body, bg=PAPER, pady=7)
        box.pack(fill="x", padx=(0, 8))
        tk.Frame(self.body, bg=LINE, height=1).pack(fill="x", padx=(0, 8))
        tick = tk.Canvas(box, width=26, height=26, bg=PAPER, highlightthickness=0)
        tick.pack(side="left", padx=(0, 10))
        tick.create_polygon(4, 6, 20, 5, 21, 21, 5, 22, fill=CARD, outline=INK, width=2)
        if done:
            tick.create_line(8, 13, 12, 19, 24, 3, fill=SEA, width=4, capstyle="round", joinstyle="round")
        if reward:
            button(box, f"Claim  (+{reward['coins']})", lambda: self.app.claim([reward])).pack(side="right")
        else:
            label(box, "" if done else f"+{coins}", fg=AMBER, font=BOLD, width=5, anchor="e").pack(side="right")
            label(box, "done" if done else f"{have}/{need}", fg=GOOD if done else SOFT, font=BOLD).pack(side="right")
        label(box, text, font=BOLD, anchor="w", justify="left", wraplength=270).pack(fill="x")
        if note and not done:
            label(box, note, fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=290).pack(fill="x")

    def hint(self, kind):
        if self.app.game.helpers and (kind == "coins" or kind == "algae" and "harvest" in self.app.game.owned):
            return "Your coin collectors may get there first. You can put them away on the Tank page."
        return {"pet": "Each fish counts once every 10 minutes.",
                "train": "Under Competition > Training, with a fish that has just eaten.",
                "crab": "Click it before your collector chases it off."}.get(kind, "")

    def card(self, order, pets):
        game = self.app.game
        slip = tk.Frame(self.wanted, bg=PAPER)
        slip.pack(fill="x", padx=(0, 8), pady=(0, 10))
        tape = paper.art(self.app, "tape")
        strip = tk.Canvas(slip, height=17, width=tape.width(), bg=PAPER, highlightthickness=0)     # it holds the slip by its upper edge
        strip.create_image(0, 0, image=tape, anchor="nw")
        strip.pack()
        box = card(slip, padx=14, pady=10)
        box.outer.pack(fill="x")
        kind = order["type"]
        holder = tk.Frame(box, bg=GLASS, width=130, height=92, highlightthickness=1, highlightbackground="#b9cfc4")
        holder.pack(side="left", anchor="n", padx=(0, 14))
        holder.pack_propagate(False)
        tk.Label(holder, bg=GLASS, **({"image": self.menu.silhouette(kind, "#7f8c88")} if kind else {"text": "?", "fg": SOFT, "font": ("Segoe UI", -34, "bold")})
                 ).pack(expand=True)
        label(box, "Wanted: an adult", fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
        label(box, game.order_name(order), font=HEAD, anchor="w", justify="left", wraplength=250, pady=0).pack(fill="x")
        label(box, f"Pays its sell value + {order['bonus']} coins", fg=AMBER, font=BOLD, anchor="w").pack(fill="x")
        if not pets:
            label(box, "None of your fish match yet. Buy or breed one, and raise it.", fg=SOFT, font=SMALL, justify="left", wraplength=250,
                  anchor="w").pack(fill="x", pady=(4, 0))
        for pet in pets:
            can_go = game.can_spare(pet)
            button(box, f"Deliver {pet.name} {pet.sign}  -  {game.order_pay(pet, order)} coins",
                   lambda p=pet: mytank.confirm_order(self.app, p, order), can_go).pack(anchor="w", pady=(6, 0))

    def swap(self):
        self.app.swap_orders()
        self.refresh()



class Wallpapers:
    """Every wallpaper to look at: today's for sale, and the ones you own."""
    BIG, SMALL, ACROSS = 4, 13, 3                      # pictures are shown at 1/4 and 1/13 size

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.sale = tk.Frame(parent, bg=PAPER)
        self.sale.pack(fill="x")
        area, self.canvas, self.gallery = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.shown = None
        self.refresh()

    def picture(self, key, size):
        pics = self.menu.pics
        if ("wall", key, size) not in pics:
            pics["wall", key, size] = tk.PhotoImage(file=paths.background_file(g.BACKGROUNDS[key][2])).subsample(size, size)
        return pics["wall", key, size]

    def refresh(self):
        game = self.app.game
        sale = game.daily_background
        can_buy = bool(sale) and not game.sandbox and game.coins >= sale["price"]
        state = (id(sale), can_buy, tuple(sorted(game.backgrounds)), game.wallpaper, bool(game.original_wallpaper),
                 contest.clock(wait) if (wait := game.wall_until - time.time()) > 0 else "")
        if state == self.shown:
            return
        self.shown = state
        clear(self.sale)
        clear(self.gallery)
        if sale:
            snapshot(self.app, self.sale, self.picture(sale["key"], self.BIG), 418, 235)
            label(self.sale, "On sale today", fg=AMBER, font=BOLD, anchor="w").pack(fill="x", pady=(16, 0))
            label(self.sale, g.BACKGROUNDS[sale["key"]][0], font=HEAD, anchor="w", pady=0).pack(fill="x")
            label(self.sale, g.WALL_EFFECTS[sale["key"]][2], fg=SEA, font=BOLD, anchor="w").pack(fill="x")
            label(self.sale, "Nothing is sold in the sandbox." if game.sandbox else "A new one every day.", fg=SOFT,
                  anchor="w").pack(fill="x", pady=(0, 10))
            button(self.sale, f"Buy and use  -  {sale['price']} coins", self.buy, can_buy).pack(anchor="w")
        else:
            left = any(k not in game.backgrounds for k in g.BACKGROUNDS)
            label(self.sale, "Sold for today. Refresh the shop (Shop > Today) or come back tomorrow." if left and game.restock_price else
                  "Sold for today. Come back tomorrow." if left else "You have every wallpaper.",
                  pady=20, wraplength=400).pack()
        label(self.gallery, "Your collection", font=HEAD, fg=SEA, pady=0).grid(row=0, column=0, columnspan=self.ACROSS, sticky="w")
        label(self.gallery, "Each wallpaper of the game does something for your fish while it is on your desktop. "
              + (f"You can switch again in {state[-1]}." if state[-1] else "After switching, the next one has to wait 30 minutes."), fg=SOFT,
              font=SMALL, justify="left", wraplength=440).grid(pady=(0, 6), row=1, column=0, columnspan=self.ACROSS, sticky="w")
        # what you own is shown; today's is above; the rest stay a surprise
        keys = [k for k in g.BACKGROUNDS if k in game.backgrounds or not (sale and sale["key"] == k)]
        cards = [""] if game.backgrounds and (game.original_wallpaper or not game.wallpaper) else []
        for n, key in enumerate(cards + sorted(keys, key=lambda k: k not in game.backgrounds)):
            box = card(self.gallery, padx=6, pady=6)
            box.outer.grid(row=2 + n // self.ACROSS, column=n % self.ACROSS, padx=(0, 4), pady=3, sticky="nsew")
            if key in game.backgrounds:
                tk.Label(box, image=self.picture(key, self.SMALL), bd=0).pack()
            else:
                water = tk.Canvas(box, width=128, height=72, bg="#1c2a44", highlightthickness=0)
                water.create_text(64, 36, text="?" if key else "Your own", fill="#8fb4e8",
                                  font=("Segoe UI", -30 if key else -15, "bold"))
                water.pack()
            name = "Your own wallpaper" if not key else g.BACKGROUNDS[key][0] if key in game.backgrounds else "Mystery"
            label(box, name, font=SMALL, fg=SOFT if name == "Mystery" else INK, wraplength=128, height=2).pack(pady=(3, 0))
            if name != "Mystery":
                on = game.wallpaper == key
                label(box, g.WALL_EFFECTS[key][2] if key else "No effect", font=SMALL, fg=SEA if key else SOFT, wraplength=128,
                      height=3).pack(pady=(0, 3))
                wait = state[-1] if key and not on else ""        # back to your own at any time
                button(box, "In use" if on else f"Wait {wait}" if wait else "Use",
                       lambda k=key: (self.app.use_wallpaper(k), self.refresh()), not on and not wait).pack(fill="x")

    def buy(self):
        self.app.buy_wallpaper()
        self.refresh()


class Book:
    """Everything you have ever owned: types, patterns, special traits and every combination."""
    CELL = (43, 27)

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.head = label(parent, fg=SOFT, font=SMALL, anchor="w")
        self.head.pack(fill="x", pady=(0, 6))
        self.tabs = menu.tab_bar((("types", "Types"), ("patterns", "Patterns"), ("combos", "Combinations"), ("letters", "Letters"), ("rewards", "Rewards")),
                                 menu.album, self.open)
        self.pages = tk.Frame(parent, bg=PAPER), tk.Frame(menu.right, bg=PAPER)
        for page in self.pages:
            page.pack(fill="both", expand=True)
        self.shown = None
        self.refresh()

    def open(self, album):
        self.menu.album = album
        self.menu.refresh(force=True)

    def refresh(self):
        book = self.app.game.book
        state = (tuple((k, tuple(sorted(v))) for k, v in sorted(book.items())), len(self.app.game.claimed), tuple(sorted(self.app.game.letters.items())))
        if state == self.shown:
            return
        self.shown = state
        ready = len(self.app.game.ready_rewards())
        self.tabs["rewards"].config(text="Rewards" + (f" ({ready})" if ready else ""))
        self.head.config(text=f"Types {len(book['types'])}/{len(genes.TYPES)}   \u2022   "
                              f"Patterns {len(book['patterns'])}/{len(genes.PATTERNS)}   \u2022   "
                              f"Combinations {len(book['combos'])}/{self.app.game.book_size()}")
        for page in self.pages:
            clear(page)
        {"types": self.types_page, "patterns": self.patterns_page, "combos": self.combos_page, "letters": self.letters_page, "rewards": self.rewards_page}[self.menu.album](book)

    def rewards_page(self, book):
        game = self.app.game
        rows = game.rewards()
        ready = {key: coins for key, _, coins in game.ready_rewards()}
        if len(ready) > 1:
            button(self.pages[1], f"Claim all  (+{sum(ready.values())})", self.app.claim_milestones).pack(anchor="w", pady=(0, 6))
        milestones = [r for r in rows if ":" not in r[0]]
        # the whole rows and columns are many: show the few you are closest to
        sets = sorted((r for r in rows if ":" in r[0]), key=lambda r: (r[0] in game.claimed, -r[2] / r[3]))[:5]
        for page, title, part in zip(self.pages, ("Milestones", "Whole sets you are closest to"), (milestones, sets)):
            self.menu.heading(page, title)
            for key, what, have, need, coins in part:
                done = key in game.claimed
                row = tk.Frame(page, bg=PAPER, pady=0 if key in ready else 5)       # the button is taller than words
                row.pack(fill="x")
                tk.Frame(page, bg=LINE, height=1).pack(fill="x")
                if key in ready:
                    button(row, f"Claim  (+{coins})", lambda k=key: self.app.claim_milestones(k)).pack(side="right")
                else:
                    label(row, f"+{coins}", fg=AMBER, font=BOLD, width=6, anchor="e").pack(side="right")
                    label(row, "claimed" if done else f"{min(have, need)}/{need}", fg=GOOD if done else SOFT, font=SMALL).pack(side="right")
                label(row, what, font=BOLD, anchor="w").pack(side="left")

    def letters_page(self, book):
        """What came in bottles, to read again.  Riddles and maps you have not solved wait here too."""
        game, known = self.app.game, letters.every()
        found = sum(k in game.letters for k in known)
        halves = ("story", "message"), ("riddle", "map", "tip")
        for page, kinds in zip(self.pages, halves):
            for kind in kinds:
                label(page, letters.KINDS[kind], fg=SEA, font=HEAD, anchor="w", pady=0).pack(fill="x")
                grid = tk.Frame(page, bg=PAPER)
                grid.pack(fill="x", pady=(0, 6))
                for n, key in enumerate(k for k, one in known.items() if one["kind"] == kind):
                    have, left = key in game.letters, letters.tries(game, key)
                    text = known[key]["title"].split(", ")[-1] if kind == "story" else known[key]["title"]
                    text = f"Part {text}" if kind == "story" else text
                    line = label(grid, (text + ("  -  unsolved" if left else "")) if have else "?", fg=AMBER if left else INK if have else FAINT, font=SMALL, anchor="w")
                    line.grid(row=n // 2, column=n % 2, sticky="ew", pady=1)
                    if have:
                        line.config(cursor="hand2")
                        line.bind("<Button-1>", lambda e, k=key: self.app.show_letter(k))
                for c in range(2):
                    grid.columnconfigure(c, weight=1, uniform="letter")
        label(self.pages[0], f"{found} of {len(known)} letters. Click one to read it again; new ones drift by in bottles.", fg=SOFT, font=SMALL, anchor="w",
              wraplength=440, justify="left").pack(fill="x", pady=(4, 0))

    def types_page(self, book):
        kinds = list(genes.TYPE_NAMES)
        for page, part, rows in zip(self.pages, (kinds[:9], kinds[9:]), (3, 3)):
            for n, kind in enumerate(part):
                found = kind in book["types"]
                box = card(page, padx=6, pady=6)
                box.outer.grid(row=n // 3, column=n % 3, padx=4, pady=5, sticky="nsew")
                holder = tk.Frame(box, bg=GLASS if found else PAPER, height=88)
                holder.pack(fill="x")
                holder.pack_propagate(False)
                tk.Label(holder, bg=holder["bg"], fg=FAINT, font=("Segoe Print", -34, "bold"),
                         **({"image": self.menu.type_art(kind)} if found else {"text": "?"})).pack(expand=True)
                label(box, genes.TYPE_NAMES[kind] if found else "Not found yet", font=BOLD if found else SMALL, fg=INK if found else SOFT).pack(pady=(4, 0))
            for c in range(3):
                page.columnconfigure(c, weight=1, uniform="type")

    def patterns_page(self, book):
        half = (len(genes.PATTERNS) + 1) // 2
        rows = [(pattern, pattern in book["patterns"], pattern.title(), genes.SCHEMES[pattern][0]) for pattern in genes.PATTERNS]
        extras = (("shimmer", "Shimmer", "a sparkling body, sells for 30% more"), ("giant", "Giant", "half as big again, sells for 30% more"))
        for page, part in zip(self.pages, (rows[:half], rows[half:])):
            for pattern, found, name, colours in part:
                chance, bonus = genes.RARITY[pattern], g.SELL_BONUS.get(pattern)
                rare = "common" if chance >= 15 else "uncommon" if chance >= 6 else "rare" if chance >= 3 else "very rare"
                row = self.entry(page, name if found else "???", rare + (f", sells for {round((bonus - 1) * 100)}% more" if bonus else "")
                                 if found else f"Not found yet ({rare})")
                for colour in colours if found else ():
                    swatch(row, colour, 3).pack(side="left", padx=1)
        self.menu.heading(page, "Only on expeditions")
        for pattern in genes.WILD_PATTERNS:
            found = pattern in book["wild"]
            home = next(n for n, level in enumerate(expedition.LEVELS) if level["wild"] == pattern)
            place = expedition.the(expedition.LEVELS[home]["name"]) if home <= expedition.open_to(self.app.game) else "a place not found yet"
            row = self.entry(page, pattern.title() if found else "???", f"sells for {round((g.SELL_BONUS[pattern] - 1) * 100)}% more" if found
                             else f"Lives in {place} (very rare)")
            for colour in genes.SCHEMES[pattern][0] if found else ():
                swatch(row, colour, 3).pack(side="left", padx=1)
        self.menu.heading(page, "Special traits")
        for extra, name, note in extras:
            found = extra in book["extras"]
            label(self.entry(page, name if found else "???", note if found else "Not found yet"), "\u2605", fg=AMBER if found else FAINT).pack()

    @staticmethod
    def entry(page, name, note):
        """A line of the album.  Returns the place for its sample."""
        row = tk.Frame(page, bg=PAPER, pady=6)
        row.pack(fill="x")
        tk.Frame(page, bg=LINE, height=1).pack(fill="x")
        sample = tk.Frame(row, bg=PAPER, width=96, height=24)
        sample.pack(side="left", padx=(0, 10))
        sample.pack_propagate(False)
        label(row, name, font=BOLD, width=12, anchor="w").pack(side="left")
        label(row, note, fg=SOFT, font=SMALL, anchor="w").pack(side="left")
        return sample

    def combos_page(self, book):
        w, h = self.CELL
        kinds, patterns, top = list(genes.TYPE_NAMES), genes.PATTERNS, 112
        half = (len(kinds) + 1) // 2
        info = label(self.pages[1], "Point at a square to see which fish it is.", fg=SOFT, pady=4)
        for page, part, left in zip(self.pages, (kinds[:half], kinds[half:]), (100, 4)):
            canvas = tk.Canvas(page, width=left + w * len(part) + 4, height=top + h * len(patterns) + 4, bg=PAPER, highlightthickness=0)
            canvas.pack(anchor="w", pady=0 if left > 50 else (119, 0))             # level with the left page, which has the title
            for c, kind in enumerate(part):
                canvas.create_text(left + c * w + w / 2, top - 4, text=genes.TYPE_NAMES[kind], angle=90, anchor="w", font=SMALL, fill=INK)
            for r, pattern in enumerate(patterns):
                if left > 50:
                    canvas.create_text(left - 6, top + r * h + h / 2, text=pattern.title(), anchor="e", font=SMALL, fill=INK)
                for c, kind in enumerate(part):
                    has = f"{kind}|{pattern}" in book["combos"]
                    canvas.create_rectangle(left + c * w + 1, top + r * h + 1, left + (c + 1) * w - 1, top + (r + 1) * h - 1,
                                            fill=GOLD if has else CARD, outline=LINE)

            def point(event, part=part, left=left):
                c, r = (event.x - left) // w, (event.y - top) // h
                if 0 <= c < len(part) and 0 <= r < len(patterns):
                    has = f"{part[c]}|{patterns[r]}" in book["combos"]
                    info.config(text=f"{patterns[r].title()} {genes.TYPE_NAMES[part[c]]}:  " + ("found" if has else "not found yet"))

            canvas.bind("<Motion>", point)
        info.pack(anchor="w")


class Show:
    """Today's three fish shows: pick one, send in a fish, and see how it did."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.app.game.refresh_shows(time.time())
        self.top = tk.Frame(parent, bg=PAPER)
        self.top.pack(fill="x")
        self.body = tk.Frame(parent, bg=PAPER)
        self.body.pack(fill="both", expand=True, pady=(8, 0))
        self.other = tk.Frame(menu.right, bg=PAPER)
        self.other.pack(fill="both", expand=True)
        prize = [self.app.game.prize(g.SHOW_PRIZES[n]) for n in (1, 2, 3)]
        label(menu.right, f"1st wins {prize[0]} coins and a ribbon (+{round(g.SELL_RIBBON * 100)}% sell value), 2nd "
              f"{prize[1]}, 3rd {prize[2]}.  Three judges give up to 10 each: for colour and pattern, for fins and "
              "shape (fitting the theme pleases both), and for the routine, where training, mood and condition count.", fg=SOFT, font=SMALL, anchor="w", justify="left",
              wraplength=440).pack(side="bottom", fill="x", before=self.other)
        shows = self.app.game.shows
        self.n = next((n for n, s in enumerate(shows) if not s["result"]), 0)      # the first still open
        self.choice, self.shown, self.enter_button, self.routine = None, None, None, "glide"
        for show in shows[self.n:] + shows[:self.n]:       # so they are painted by the time they go on
            if not show["result"]:
                self.app.paint_field([r for r in show["rivals"] if "genes" in r])
        self.refresh()

    def refresh(self):
        game = self.app.game
        game.refresh_shows(time.time())
        if self.app.showing():                   # it would tell you how that ends
            if self.shown != "busy":
                self.shown, self.enter_button = "busy", None
                clear(self.top)
                clear(self.body)
                clear(self.other)
                label(self.body, "A show is on...", pady=30).pack()
            return
        show = game.shows[self.n]
        pets = [p for p in game.own if game.can_enter(p, self.n)]
        guess = {id(p): game.standing(p, show["theme"], self.routine) for p in pets}
        pets.sort(key=lambda p: -guess[id(p)])
        if self.choice not in pets:
            self.choice = pets[0] if pets else None
        thumbs = [self.menu.thumb(p, 80, 44) for p in pets]
        cannot = [] if pets else [(f"{p.name} {p.sign}", self.why_not(p)) for p in game.own]
        state = (show["day"], self.n, id(self.choice), self.routine, [guess[id(p)] for p in pets], [bool(s["result"]) for s in game.shows], cannot,
                 [(id(p), p.name, str(t)) for p, t in zip(pets, thumbs)])
        if state == self.shown:
            return
        self.shown, self.enter_button = state, None
        clear(self.top)
        clear(self.body)
        clear(self.other)
        for n, s in enumerate(game.shows):
            self.tab(n, s)
        board, entry = self.other, self.body
        self.menu.heading(board, "Result" if show["result"] else "Rivals")
        self.board(board, show)
        self.entry(entry, show, pets, thumbs, guess, cannot)

    @staticmethod
    def why_not(pet):
        if pet.stage != "adult":
            return f"still a {pet.stage}: {plural(g.STAGES[-1][1] - pet.xp, 'more meal')} to grow up"
        if not pet.shown:
            return "put away: show it in the tank first"
        return contest.unfit(pet) or f"{pet.mood.lower()}: feed it first"

    def clickable(self, widget, command):
        for w in (widget, *widget.winfo_children()):
            w.bind("<Button-1>", lambda e: command())
            w.config(cursor="hand2")

    def tab(self, n, show):
        on, result = n == self.n, show["result"]
        box = card(self.top, on, 9, 6)
        box.outer.grid(row=0, column=n, sticky="nsew", padx=(0 if n == 0 else 5, 0))
        self.top.columnconfigure(n, weight=1, uniform="show")
        label(box, f"Show {n + 1}", fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
        label(box, self.app.game.theme_name(show["theme"]), font=BOLD, anchor="w", justify="left", wraplength=125).pack(fill="x")
        label(box, "Open: send in a fish" if not result else f"{result['pet']} came {ordinal(result['place'])}"
              + (f"  (+{result['prize']} coins)" if result["prize"] else ""), font=SMALL, anchor="w", justify="left", wraplength=125,
              fg=SEA if not result else AMBER if result["place"] in MEDALS else SOFT).pack(fill="x")
        self.clickable(box, lambda: self.go(n))

    def go(self, n):
        self.n, self.choice = n, None
        self.refresh()

    def choose(self, pet):
        self.choice = pet
        self.refresh()

    def entry(self, box, show, pets, thumbs, guess, cannot):
        result = show["result"]
        if result:
            place = result["place"]
            label(box, ordinal(place), fg=AMBER if place in MEDALS else SOFT, font=("Segoe Print", -52, "bold")).pack(pady=(24, 0))
            label(box, f"{result['pet']}, {self.points(result, result['score'])} points", font=LARGE).pack()
            if "cards" in result:
                for (judge, what), points in zip(shows.JUDGES, result["cards"]):
                    label(box, f"{judge}: {shows.told(points)} for {what}", fg=SOFT).pack()
                label(box, shows.ROUTINES[result["routine"]][0] + (", with a slip" if result["slip"] else ""), fg=SOFT).pack()
            label(box, f"You won {result['prize']} coins" + (" and a ribbon!" if place == 1 else ".")
                  if result["prize"] else "No prize this time.").pack(pady=4)
            left = any(not s["result"] for s in self.app.game.shows)
            label(box, "There is another show open today." if left else "New shows tomorrow.", fg=SOFT).pack()
            return
        if not pets:
            label(box, "None of your fish can enter right now:", anchor="w").pack(fill="x", pady=(0, 4))
            area, _, rows = scroller(box)
            area.pack(fill="both", expand=True)
            for name, why in cannot:
                label(rows, name, font=BOLD, anchor="w").pack(fill="x", pady=(6, 0))
                label(rows, why, fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
            return
        self.enter_button = button(box, f"Enter {self.choice.name}", self.enter)
        self.enter_button.pack(side="bottom", fill="x", pady=(8, 0))
        self.routines(box)
        area, _, rows = scroller(box)
        area.pack(fill="both", expand=True)
        for pet, picture in zip(pets, thumbs):
            on = pet is self.choice
            row = card(rows, on, 6, 3)
            row.outer.pack(fill="x", pady=2, padx=(0, 4))
            tk.Label(row, bg=row["bg"], **({"image": picture} if picture else {"text": "..."})).pack(side="left", padx=(0, 8))
            label(row, f"about {shows.told(guess[id(pet)])}", fg=AMBER, font=BOLD).pack(side="right")
            label(row, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            suits = self.app.game.fits(show["theme"], pet.genome)
            label(row, "\u2605 fits the theme" if suits else genes.title(pet.genome), fg=SEA if suits else SOFT,
                  font=SMALL, anchor="w").pack(fill="x")
            self.clickable(row, lambda p=pet: self.choose(p))

    def routines(self, box):
        """What it will perform, and what could go wrong."""
        game, pet = self.app.game, self.choice
        form = contest.form(game, pet, game.last)
        frame = tk.Frame(box, bg=PAPER)
        frame.pack(side="bottom", fill="x", pady=(8, 0))
        self.picks = {}
        for n, (key, act) in enumerate(shows.ROUTINES.items()):
            on = key == self.routine
            cell = card(frame, on, 5, 4)
            cell.outer.grid(row=0, column=n, sticky="nsew", padx=(0, 4 if n < 2 else 0))
            frame.columnconfigure(n, weight=1, uniform="routine")
            risk = round(100 * shows.risk(contest.fit(pet), form, key))
            label(cell, act[0], font=BOLD).pack()
            label(cell, f"{act[1].title()} {contest.fit(pet)[act[1]]}", fg=SOFT, font=SMALL).pack()
            label(cell, f"about {shows.told(shows.promise(contest.fit(pet), form, key, pet.perk('show', 0)))}", fg=AMBER, font=SMALL).pack()
            label(cell, f"{risk}% slip" if risk else "never slips", fg=BAD if risk >= 20 else SOFT, font=SMALL).pack()
            self.clickable(cell, lambda k=key: self.pick(k))
            self.picks[key] = cell

    def pick(self, routine):
        self.routine = routine
        self.refresh()

    @staticmethod
    def points(result, score):
        """One from before there were judges was in whole points."""
        return shows.told(score) if "cards" in result else score

    def board(self, box, show):
        result = show["result"]
        rows = result["board"] if result else [{**r, "score": "?", "mine": False} for r in show["rivals"]]
        for n, r in enumerate(rows, 1):
            row = card(box, r["mine"], 8, 5)
            row.outer.pack(fill="x", pady=2)
            medal = result and n in MEDALS
            tk.Label(row, text=n if result else "-", width=3, font=BOLD, bg=MEDALS[n] if medal else row["bg"],
                     fg=INK if medal else SOFT).pack(side="left", padx=(0, 10))
            label(row, self.points(result, r["score"]) if result else "?", font=BOLD, fg=AMBER if result else SOFT).pack(side="right")
            if not result and r.get("rival"):
                label(row, "RIVAL", font=SMALL, fg=BAD).pack(side="right", padx=8)
            label(row, r["title"], font=BOLD if r["mine"] else FONT, anchor="w", justify="left", wraplength=290).pack(side="left", fill="x")
        if not result:
            label(box, "They go on first, and your fish last.", fg=SOFT, font=SMALL, anchor="w").pack(fill="x", pady=6)

    def enter(self):
        if self.choice:
            self.app.enter_show(self.choice, self.n, self.routine)
            self.refresh()

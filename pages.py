"""The pages of the main window that keep themselves up to date: My fish, Quests, Wallpapers, Collection,
Fish show; and the small window with one fish's details.

Each takes (menu, parent), fills parent, and has refresh(), called about once a second: it changes only
what is different, so nothing flickers and lists stay where you scrolled them."""
import os
import time
import tkinter as tk
from tkinter import ttk

import contest
import game as g
import genes
import mytank
import pairs
import paths
import races
import shows
from theme import BG, PANEL, EDGE, CREAM, DIM, GOLD, TEAL, GREY, FONT, BOLD, button, scroller

SMALL = ("Segoe UI", 9)
GOOD, LOW, BAD, HEART = "#5cc46a", "#e8c040", "#d8504a", "#ff5a5f"
MEDALS = {1: "#f2c14e", 2: "#c4c8d4", 3: "#cd8b55"}
NATURE_NOTES = {"Feisty": "flares quickly and often wins face-offs. Scores higher in shows",
                "Shy": "keeps away from others, never flares. Once bonded, brings presents twice as often",
                "Zippy": "swims fast and rests little. Makes coins a little faster",
                "Lazy": "swims slowly and sleeps a lot. Gets hungry more slowly",
                "Curious": "visits your cursor and pokes sleepers. Sometimes finds a coin",
                "Greedy": "races for food. Grows a little faster"}


def hexed(colour):
    return "#%02x%02x%02x" % tuple(colour)


def label(parent, text="", fg=CREAM, font=FONT, **kw):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=fg, font=font, **kw)


def swatch(parent, colour, width=2):
    """A square of a fish's colour, with a rim so a dark one shows too."""
    return tk.Label(parent, width=width, bg=hexed(colour), font=SMALL, bd=0, highlightthickness=1, highlightbackground=DIM)


def clear(frame):
    for child in frame.winfo_children():
        child.destroy()


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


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


class FishInfo:
    """All there is to know about picked(), in the column `info` (on `canvas`).  `menu` makes the pictures."""

    def details(self):
        pet = self.picked()
        if not pet:
            return
        picture = self.menu.thumb(pet, 190, 130)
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
        label(self.info, text, fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(10, 2))

    def line(self, name, value, fg=CREAM):
        """A fact: `value` is a text, or a function when it changes by itself."""
        row = tk.Frame(self.info, bg=PANEL)
        row.pack(fill="x")
        label(row, name, fg=DIM, font=SMALL, width=11, anchor="nw").pack(side="left", anchor="n")
        shown = label(row, "" if callable(value) else value, fg=fg, font=SMALL, anchor="w", justify="left", wraplength=180)
        shown.pack(side="left", fill="x")
        if callable(value):
            self.live.append(lambda: shown.config(text=value()))

    def bar(self, share, text, colour=lambda share: TEAL):
        """A bar that follows share() (0 to 1), with text() under it."""
        box = tk.Canvas(self.info, height=10, width=10, bg=EDGE, highlightthickness=0)
        box.pack(fill="x", pady=(2, 0))
        fill = box.create_rectangle(0, 0, 0, 10, outline="")
        under = label(self.info, font=SMALL, anchor="w", justify="left", wraplength=265)
        under.pack(fill="x")

        def update(event=None):
            part = max(0.0, min(1.0, share()))
            box.coords(fill, 0, 0, box.winfo_width() * part, 10)
            box.itemconfig(fill, fill=colour(part))
            under.config(text=text())

        box.bind("<Configure>", update)
        self.live.append(update)

    def draw(self, pet, picture):
        game = self.app.game
        holder = tk.Frame(self.info, bg=EDGE, height=138)
        holder.pack(fill="x")
        holder.pack_propagate(False)
        tk.Label(holder, bg=EDGE, fg=DIM, font=FONT, **({"image": picture} if picture else {"text": "Painting..."})
                 ).pack(expand=True)
        label(self.info, f"{pet.name} {pet.sign}", font=("Segoe UI", 13, "bold"), anchor="w").pack(fill="x", pady=(6, 0))
        label(self.info, pet.type_name, fg=DIM, anchor="w", justify="left", wraplength=265).pack(fill="x")

        self.section("Growth")
        self.bar(lambda: self.growth(pet)[0], lambda: self.growth(pet)[1])
        self.section("Food")
        self.bar(lambda: self.fullness(pet), lambda: self.hunger(pet),
                 lambda part: GOOD if part > .5 else LOW if part > .2 else BAD)

        self.section("About")
        self.line("Gender", pet.sex.title())
        self.line("Personality", f"{pet.nature}: {NATURE_NOTES[pet.nature]}")
        if not game.sandbox:
            self.line("Bond", lambda: self.app.hearts(pet.hearts), HEART)
            if pet.bonded:
                self.line("", "brings you presents")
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
                self.line(stat.title(), lambda s=stat: str(pet.stats[s]))
            self.line("Stamina", lambda: f"{int(contest.stamina(pet, time.time()))}/{contest.STAMINA}")
            self.line("Condition", lambda: contest.CONDITIONS[contest.form(game, pet, time.time())[0]][0])
            self.line("Mood", lambda: contest.MOODS[contest.form(game, pet, time.time())[1]][0])
            self.line("Level", lambda: f"{contest.LEVELS[pet.rank][0]}, races: {races.LEVELS[pet.race_rank][0]}")
            self.line("Trophies", lambda: self.trophies(pet))
            shelf, state = tk.Frame(self.info, bg=PANEL), []
            shelf.pack(fill="x")

            def fill():                         # the best ones, as pictures
                import arena                    # it builds on this module
                best = arena.trophy_art(self.app, pet)
                if best != state:
                    state[:] = best
                    clear(shelf)
                    for image in best:
                        tk.Label(shelf, image=image, bg=PANEL).pack(side="left", padx=(0, 4))

            self.live.append(fill)

        self.section("Heredity")
        if pet.hidden:
            label(self.info, "A mystery until it grows up.", fg=DIM, font=SMALL, anchor="w").pack(fill="x")
            return
        for name, shown, hides in genes.heredity(pet.genome):
            self.line(name, shown + (f"  (carries {hides})" if hides else ""))
        look = genes.phenotype(pet.genome)
        for part, name in (("body", "Body"), ("fin", "Fins"), ("accent", "Accent")):
            row = tk.Frame(self.info, bg=PANEL)
            row.pack(fill="x", pady=1)
            label(row, name, fg=DIM, font=SMALL, width=11, anchor="w").pack(side="left")
            swatch(row, look[part], 3).pack(side="left")
            label(row, f" {genes.colour_name(look[part])}", font=SMALL, width=9, anchor="w").pack(side="left")
            label(row, "from", fg=DIM, font=SMALL).pack(side="left", padx=(0, 3))
            for colour in pet.genome[part]:
                swatch(row, colour).pack(side="left", padx=1)
        label(self.info, "A baby gets one of the two genes for each trait from each parent. Carried ones can show "
              "up in the babies.", fg=DIM, font=SMALL, anchor="w", justify="left", wraplength=265).pack(fill="x", pady=(4, 0))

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

    def hunger(self, pet):
        game = self.app.game
        if game.sandbox:
            return "Never hungry in the sandbox"
        if pet.care_until:
            return f"In fish care: it is fed there. {self.app.care_left(pet).capitalize()}."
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

    def __init__(self, app, pet):
        self.app, self.pet, self.menu, self.pics = app, pet, self, {}
        self.drawn, self.live = None, []
        self.win = mytank.box(app, "Fish details")
        self.win.configure(bg=PANEL)
        self.win.geometry("330x540")
        row = tk.Frame(self.win, bg=PANEL)
        row.pack(side="bottom", fill="x", padx=10, pady=8)
        button(row, "Close", self.close).pack(side="right")
        button(row, "All my fish...", self.all_fish, gold=False).pack(side="left")
        area, self.canvas, self.info = scroller(self.win, PANEL)
        area.pack(fill="both", expand=True, padx=(10, 2), pady=(8, 0))
        self.win.bind("<MouseWheel>", self.wheel)
        self.details()
        mytank.centre(app, self.win)
        self.win.after(1000, self.tick)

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
    COLUMNS = (("name", "Name", 110), ("sex", "Gender", 75), ("type", "Type", 170), ("stage", "Stage", 70),
               ("mood", "State", 65), ("where", "Where", 70))

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        app, sandbox = self.app, self.app.game.sandbox
        self.head = label(parent, fg=DIM, anchor="w")
        self.head.pack(fill="x", pady=(0, 6))
        side = tk.Frame(parent, bg=PANEL, width=310, highlightthickness=1, highlightbackground=EDGE)
        side.pack(side="right", fill="y", padx=(10, 0))
        side.pack_propagate(False)
        area, self.canvas, self.info = scroller(side, PANEL)
        area.pack(fill="both", expand=True, padx=(10, 2), pady=8)

        main = tk.Frame(parent, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        row = tk.Frame(main, bg=BG)
        row.pack(side="bottom", fill="x", pady=(8, 0))
        frame = tk.Frame(main, bg=BG)
        frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(frame, columns=[c[0] for c in self.COLUMNS], show="headings", selectmode="browse")
        for key, title, width in self.COLUMNS:
            self.tree.heading(key, text=title, anchor="w")
            self.tree.column(key, width=width, minwidth=50, anchor="w")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.config(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: (self.buttons(), self.details()))
        self.tree.bind("<Double-1>", lambda e: self.toggle())

        self.toggle_button = button(row, "", self.toggle)
        self.rename_button = button(row, "Rename...", lambda: mytank.ask_name(app, self.picked()))
        self.share_button = button(row, "Share...", lambda: app.share_fish(self.picked()))
        self.sell_button = self.add_button = None
        if sandbox:                              # nothing to lose here, so no "are you sure"
            self.release_button = button(row, "Remove", lambda: app.release(self.picked()))
            self.add_button = tk.Menubutton(row, text="Add a fish")
            menu = tk.Menu(self.add_button, tearoff=0)
            for key, (name, _) in g.FISH.items():
                menu.add_command(label=name, command=lambda k=key: app.add_free(k))
            self.add_button.config(menu=menu)
        else:
            self.sell_button = button(row, "Sell...", lambda: mytank.confirm_sell(app, self.picked()))
            self.release_button = button(row, "Release...", lambda: mytank.confirm_release(app, self.picked()))
        for b in (self.toggle_button, self.rename_button, self.share_button, self.sell_button, self.release_button,
                  self.add_button):
            if b:
                b.pack(side="left", padx=(0, 5))
        self.pets, self.drawn, self.live = {}, None, []
        self.refresh()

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
            values = (p.name, f"{p.sign} {p.sex.title()}", p.type_name, "Fry" if p.fry > 0 else p.stage.title(),
                      p.mood, "In care" if p.care_until else "In tank" if p.shown else "Put away")
            if not self.tree.exists(row):
                self.tree.insert("", index, iid=row, values=values)
            elif tuple(self.tree.item(row, "values")) != values:
                self.tree.item(row, values=values)
        if not self.picked():
            self.tree.selection_set(self.tree.get_children()[0])
        self.head.config(text=f"{len(game.housed)} of {game.capacity} places in the tank used   \u2022   "
                              f"{len(game.fish)} fish {'in the sandbox' if game.sandbox else 'owned'}")
        self.buttons()
        self.details()

    def buttons(self):
        pet, game = self.picked(), self.app.game

        def enable(b, ok, **kw):
            b.config(state="normal" if ok else "disabled", bg=GOLD if ok else GREY, **kw)

        enable(self.toggle_button, pet and game.can_toggle(pet), text="Put away" if pet and pet.shown else "Show in tank")
        enable(self.rename_button, pet)
        enable(self.share_button, pet and not pet.hidden and not game.sandbox)
        can_go = pet and game.can_spare(pet)
        enable(self.release_button, can_go)
        if self.sell_button:
            enable(self.sell_button, can_go, text=f"Sell ({game.sell_value(pet)})..." if pet else "Sell...")
        if self.add_button:
            self.add_button.config(state="normal" if len(game.housed) < game.capacity else "disabled")

    def toggle(self):
        pet = self.picked()
        if pet and self.app.game.can_toggle(pet):
            self.app.set_shown(pet, not pet.shown)


class Pairs:
    """Who belongs together, who is getting closer, and trying to pair two fish at once."""
    MOST = 12                      # couples of singles in the list, the closest first

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        label(parent, "Only a pair can breed. A healthy male and female adult that swim in the tank together become one by themselves in "
              f"about {pairs.BOND_TIME // 3600} hours. Matching them costs {pairs.MATCH_COST} coins and can fail: the closer they are, the better "
              f"the chance. After a squabble the same two need {pairs.MATCH_REST // 60} minutes.",
              fg=DIM, anchor="w", justify="left", wraplength=850).pack(fill="x")
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True, pady=8)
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
        self.heading("Pairs", "Breeding by themselves is on: each pair rests 6 hours after laying eggs." if game.auto_breed
                     else "They can breed by themselves too: switch it on under Tank.")
        if not couples:
            label(self.body, "No pairs yet.", fg=DIM, anchor="w").pack(fill="x", pady=(0, 6))
        for (a, b), wait in zip(couples, waits):
            box = self.row(a, b, thumbs)
            button(box, "Separate...", lambda a=a, b=b: mytank.confirm_separate(self.app, a, b), gold=False).pack(side="right", padx=(6, 0))
            why = self.app.why_not_breed(a, b)
            button(box, f"Breed  ({game.breed_cost} coins)", lambda a=a, b=b: (self.app.breed(a, b), self.refresh()),
                   not why and rich[1]).pack(side="right")
            label(box, f"{a.name} {a.sign}  \u2665  {b.name} {b.sign}", font=BOLD, anchor="w").pack(fill="x")
            note = why or (("By themselves: " + (wait or "any moment now")) if game.auto_breed else "Ready to breed")
            label(box, note, fg=DIM if why or wait else TEAL, font=SMALL, anchor="w").pack(fill="x")
        self.heading("Singles", f"The closest {self.MOST}; {more} more could be matched from a fish's right-click menu." if more else "")
        if not singles:
            label(self.body, "It takes a single male and a single female, both adults and in the tank.", fg=DIM, anchor="w").pack(fill="x")
        for (a, b), why in zip(singles, blocks):
            box, bond = self.row(a, b, thumbs), pairs.look(game, a, b)
            button(box, f"Match  ({pairs.MATCH_COST} coins)", lambda a=a, b=b: (self.app.matchmake(a, b), self.refresh()),
                   not why and rich[0]).pack(side="right")
            label(box, f"{a.name} {a.sign}  and  {b.name} {b.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, why.capitalize() if why else f"Bond {round(100 * bond['bond'])}%   \u2022   chance to match {round(100 * pairs.chance(game, a, b))}%"
                  + ("   \u2022   separated: they won't pair up by themselves" if bond["apart"] else ""),
                  fg=LOW if why else TEAL if bond["bond"] >= .5 else DIM, font=SMALL, anchor="w").pack(fill="x")

    def heading(self, title, note):
        label(self.body, title, font=BOLD, fg=GOLD, anchor="w").pack(fill="x", pady=(6, 0))
        if note:
            label(self.body, note, fg=DIM, font=SMALL, anchor="w").pack(fill="x", pady=(0, 4))

    def row(self, a, b, thumbs):
        box = tk.Frame(self.body, bg=PANEL, padx=12, pady=6, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="x", pady=3, padx=(0, 6))
        for pet in (a, b):
            picture = thumbs[id(pet)]
            holder = tk.Frame(box, bg=PANEL, width=94, height=54)
            holder.pack(side="left", padx=(0, 6))
            holder.pack_propagate(False)
            tk.Label(holder, bg=PANEL, **({"image": picture} if picture else {})).pack(expand=True)
        return box


class FishCare:
    """Where fish that are under the weather rest until they are well."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        label(parent, "Now and then a fish is under the weather: by bad luck, more often in murky water or when it goes "
              "hungry, or from training when its condition is low. It makes no coins and can't train, compete, breed or "
              f"be sold to a customer until it has rested here for {contest.clock(g.CARE_TIME)}, also while the game is "
              "closed. It leaves the tank meanwhile, is fed here, and swims back in once it is well.",
              fg=DIM, anchor="w", justify="left", wraplength=850).pack(fill="x")
        self.room = tk.Canvas(parent, width=860, height=210, bg=PANEL, highlightthickness=0)
        self.room.pack(anchor="w", pady=(8, 0))
        self.room.create_image(0, -46, image=self.app.picture(paths.BUNDLE, "sprites", "arena", "care.png"), anchor="nw")
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True, pady=8)
        self.shown = None
        self.refresh()

    BEDS = ((462, 104), (350, 150), (575, 160), (300, 60), (650, 70))       # the first gets the moss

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
            label(self.body, "All your fish are well.", font=BOLD, fg=TEAL, pady=30).pack()
        for pet, picture in zip(pets, thumbs):
            box = tk.Frame(self.body, bg=PANEL, padx=12, pady=8, highlightthickness=1, highlightbackground=EDGE)
            box.pack(fill="x", pady=3, padx=(0, 6))
            tk.Label(box, bg=PANEL, **({"image": picture} if picture else {})).pack(side="left", padx=(0, 12))
            if not pet.care_until:
                button(box, f"Put in care  ({game.care_price()} coins)",
                       lambda p=pet: self.app.put_in_care(p)).pack(side="right")
            label(box, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, f"Resting: {self.app.care_left(pet)}" if pet.care_until else "Under the weather: it needs rest",
                  fg=TEAL if pet.care_until else LOW, font=SMALL, anchor="w").pack(fill="x")


class Quests:
    """Today's quests, and what customers are asking for."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.app.game.refresh_orders(time.time())
        self.app.game.refresh_quests(time.time())
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True, pady=8)
        self.shown = None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        game.refresh_quests(now)
        matching = [[p for p in game.own if game.matches(p, o)] for o in game.orders]
        state = (game.quest_scale, tuple(game.steps.items()), tuple(map(id, game.unpaid)), tuple((q["kind"], q["have"]) for q in game.quests), tuple(id(o) for o in game.orders), game.can_skip(now), tuple(game.helpers),
                 tuple(tuple((id(p), p.name, game.order_pay(p, o), game.can_spare(p)) for p in pets)
                       for o, pets in zip(game.orders, matching)))
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        self.earlier()
        self.first_steps()
        self.today()
        self.heading("Customer requests", "Deliver a healthy adult for its sell value plus a bonus. No rush: "
                     "they wait for you.")
        if not game.orders:
            label(self.body, "No requests left. A new one comes tomorrow.", pady=10).pack()
        for order, pets in zip(game.orders, matching):
            self.card(order, pets, game.can_skip(now))

    def heading(self, title, note):
        label(self.body, title, fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(8, 0))
        label(self.body, note, fg=DIM, font=SMALL, anchor="w", justify="left", wraplength=850).pack(fill="x")

    def earlier(self):
        """What there is to claim: a button for all of it, and what is left from before today."""
        game = self.app.game
        if len(game.unpaid) > 1:
            button(self.body, f"Claim all  (+{sum(r['coins'] for r in game.unpaid)})", lambda: self.app.claim(game.unpaid)
                   ).pack(anchor="e", padx=(0, 6))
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
        self.heading("Today's quests", f"Claim the coins once you finish one; they wait for you. Every adult in your tank raises the pay, up to "
                     f"{g.QUEST_SCALE} times. New ones tomorrow.")
        for quest in game.quests:
            _, need, coins = g.QUESTS[quest["kind"]]
            self.goal(game.quest_name(quest), quest["have"], need, coins * game.quest_scale, self.hint(quest["kind"]),
                      game.unclaimed("quest", quest["kind"]))
        if len(game.quests) == g.QUESTS_A_DAY:
            self.goal(f"Finish all {g.QUESTS_A_DAY}", sum(map(game.quest_done, game.quests)), g.QUESTS_A_DAY,
                      g.ALL_QUESTS_BONUS * game.quest_scale, "", game.unclaimed("all", "all"))

    def goal(self, text, have, need, coins, note, reward=None):
        """One thing to do.  reward: it is done, and these coins wait to be claimed."""
        done = have >= need
        box = tk.Frame(self.body, bg=PANEL, padx=14, pady=6, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="x", pady=3, padx=(0, 6))
        if reward:
            button(box, f"Claim  (+{reward['coins']})", lambda: self.app.claim([reward])).pack(side="right")
        else:
            label(box, "" if done else f"+{coins}", fg=GOLD, font=BOLD, width=6, anchor="e").pack(side="right")
        label(box, "done" if done else f"{have}/{need}", fg=GOOD if done else DIM, font=BOLD, width=6).pack(side="right")
        label(box, text, font=BOLD, anchor="w").pack(fill="x")
        if note and not done:
            label(box, note, fg=DIM, font=SMALL, anchor="w").pack(fill="x")

    def hint(self, kind):
        if kind in ("algae", "coins") and self.app.game.helpers:
            return "Your coin collectors may get there first. You can put them away on the Tank page."
        return {"pet": "Each fish counts once every 10 minutes.",
                "crab": "Click it before your fish chase it off."}.get(kind, "")

    def card(self, order, pets, can_skip):
        game = self.app.game
        box = tk.Frame(self.body, bg=PANEL, padx=14, pady=10, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="x", pady=4, padx=(0, 6))
        button(box, "Ask for another (1 a day)", lambda: self.skip(order), can_skip, gold=False).pack(side="right",
                                                                                                    anchor="n")
        label(box, f"Wanted: an adult {game.order_name(order)}", font=("Segoe UI", 13, "bold"),
              anchor="w").pack(fill="x")
        label(box, f"Pays its sell value + {order['bonus']} coins", fg=GOLD, font=BOLD, anchor="w").pack(fill="x")
        if not pets:
            label(box, "None of your fish match yet. Buy or breed one, and raise it.", fg=DIM, font=SMALL,
                  anchor="w").pack(fill="x", pady=(6, 0))
        for pet in pets:
            can_go = game.can_spare(pet)
            button(box, f"Deliver {pet.name} {pet.sign}  -  {game.order_pay(pet, order)} coins",
                   lambda p=pet: mytank.confirm_order(self.app, p, order), can_go).pack(anchor="w", pady=(6, 0))

    def skip(self, order):
        self.app.skip_order(order)
        self.refresh()


class Wallpapers:
    """Every wallpaper to look at: today's for sale, and the ones you own."""
    BIG, SMALL, ACROSS = 5, 12, 5                      # pictures are shown at 1/5 and 1/12 size

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        area, self.canvas, inner = scroller(parent)
        area.pack(fill="both", expand=True)
        self.sale = tk.Frame(inner, bg=PANEL, padx=12, pady=10, highlightthickness=1, highlightbackground=EDGE)
        self.sale.pack(fill="x", padx=(0, 6))
        self.gallery = tk.Frame(inner, bg=BG)
        self.gallery.pack(fill="x", pady=10)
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
            tk.Label(self.sale, image=self.picture(sale["key"], self.BIG), bd=0).pack(side="left", padx=(0, 16))
            label(self.sale, "On sale today", fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(30, 0))
            label(self.sale, g.BACKGROUNDS[sale["key"]][0], font=("Segoe UI", 14, "bold"), anchor="w").pack(fill="x")
            label(self.sale, g.WALL_EFFECTS[sale["key"]][2], fg=TEAL, font=BOLD, anchor="w").pack(fill="x")
            label(self.sale, "Nothing is sold in the sandbox." if game.sandbox else "A new one every day.", fg=DIM,
                  anchor="w").pack(fill="x", pady=(0, 10))
            button(self.sale, f"Buy and use  -  {sale['price']} coins", self.buy, can_buy).pack(anchor="w")
        else:
            left = any(k not in game.backgrounds for k in g.BACKGROUNDS)
            label(self.sale, "Sold for today. Come back tomorrow." if left else "You have every wallpaper.",
                  pady=20).pack()
        label(self.gallery, "Your collection", font=BOLD).grid(row=0, column=0, columnspan=self.ACROSS, sticky="w")
        label(self.gallery, "Each wallpaper of the game does something for your fish while it is on your desktop. "
              + (f"You can switch again in {state[-1]}." if state[-1] else "After switching, the next one has to wait 30 minutes."), fg=DIM,
              font=SMALL).grid(row=1, column=0, columnspan=self.ACROSS, sticky="w")
        # what you own is shown; today's is above; the rest stay a surprise
        keys = [k for k in g.BACKGROUNDS if k in game.backgrounds or not (sale and sale["key"] == k)]
        cards = [""] if game.backgrounds and (game.original_wallpaper or not game.wallpaper) else []
        for n, key in enumerate(cards + sorted(keys, key=lambda k: k not in game.backgrounds)):
            card = tk.Frame(self.gallery, bg=PANEL, padx=5, pady=5, highlightthickness=1, highlightbackground=EDGE)
            card.grid(row=2 + n // self.ACROSS, column=n % self.ACROSS, padx=(0, 6), pady=3, sticky="nsew")
            if key in game.backgrounds:
                tk.Label(card, image=self.picture(key, self.SMALL), bd=0).pack()
            else:
                water = tk.Canvas(card, width=139, height=78, bg="#1c2a44", highlightthickness=0)
                water.create_text(70, 39, text="?" if key else "Your own", fill="#8fb4e8",
                                  font=("Segoe UI", 24 if key else 12, "bold"))
                water.pack()
            name = "Your own wallpaper" if not key else g.BACKGROUNDS[key][0] if key in game.backgrounds else "Mystery"
            label(card, name, font=SMALL, fg=DIM if name == "Mystery" else CREAM).pack(pady=(3, 0))
            if name != "Mystery":
                on = game.wallpaper == key
                label(card, g.WALL_EFFECTS[key][2] if key else "No effect", font=SMALL, fg=TEAL if key else DIM, wraplength=139,
                      height=2).pack(pady=(0, 3))
                wait = state[-1] if key and not on else ""        # back to your own at any time
                button(card, "In use" if on else f"Wait {wait}" if wait else "Use",
                       lambda k=key: (self.app.use_wallpaper(k), self.refresh()), not on and not wait).pack(fill="x")

    def buy(self):
        self.app.buy_wallpaper()
        self.refresh()


class Book:
    """Everything you have ever owned: types, patterns, special traits and every combination."""
    CELL = (36, 26)

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.head = label(parent, fg=DIM, anchor="w")
        self.head.pack(fill="x", pady=(0, 6))
        tabs = ttk.Notebook(parent)
        tabs.pack(fill="both", expand=True)
        self.pages = {}
        for key, title in (("types", "Types"), ("patterns", "Patterns"), ("combos", "Combinations"),
                           ("rewards", "Rewards")):
            self.pages[key] = tk.Frame(tabs, bg=BG, padx=8, pady=8)
            tabs.add(self.pages[key], text=title)
        self.shown = None
        self.refresh()

    def refresh(self):
        book = self.app.game.book
        state = (tuple((k, tuple(sorted(v))) for k, v in sorted(book.items())), len(self.app.game.claimed))
        if state == self.shown:
            return
        self.shown = state
        self.head.config(text=f"Types {len(book['types'])}/{len(genes.TYPES)}   \u2022   "
                              f"Patterns {len(book['patterns'])}/{len(genes.PATTERNS)}   \u2022   "
                              f"Combinations {len(book['combos'])}/{self.app.game.book_size()}")
        for page in self.pages.values():
            clear(page)
        self.types_page(book)
        self.patterns_page(book)
        self.combos_page(book)
        self.rewards_page()

    def rewards_page(self):
        game = self.app.game
        rows = game.rewards()
        milestones = [r for r in rows if ":" not in r[0]]
        # the whole rows and columns are many: show the few you are closest to
        sets = sorted((r for r in rows if ":" in r[0]), key=lambda r: (r[0] in game.claimed, -r[2] / r[3]))[:5]
        page = self.pages["rewards"]
        for n, (key, what, have, need, coins) in enumerate(milestones + sets):
            done = key in game.claimed
            column, row = (0, n) if n < len(milestones) else (3, n - len(milestones))
            label(page, what, font=BOLD, anchor="w").grid(row=row, column=column, sticky="w", padx=(0, 12), pady=2)
            label(page, "paid" if done else f"{min(have, need)}/{need}", fg=GOOD if done else DIM,
                  font=SMALL).grid(row=row, column=column + 1, padx=6)
            label(page, f"+{coins}", fg=GOLD, font=BOLD).grid(row=row, column=column + 2, sticky="e", padx=(6, 30))

    def types_page(self, book):
        page = self.pages["types"]
        for n, kind in enumerate(genes.TYPE_NAMES):
            card = tk.Frame(page, bg=PANEL, padx=6, pady=6, highlightthickness=1, highlightbackground=EDGE)
            card.grid(row=n // 5, column=n % 5, padx=4, pady=4, sticky="nsew")
            holder = tk.Frame(card, bg=PANEL, height=84)
            holder.pack(fill="x")
            holder.pack_propagate(False)
            found = kind in book["types"]
            tk.Label(holder, bg=PANEL, fg=GREY, font=("Segoe UI", 24, "bold"),
                     **({"image": self.menu.type_art(kind)} if found else {"text": "?"})).pack(expand=True)
            label(card, genes.TYPE_NAMES[kind] if found else "Not found yet", font=("Segoe UI", 9, "bold"),
                  fg=CREAM if found else DIM).pack()
        for c in range(5):
            page.columnconfigure(c, weight=1, uniform="type")

    def patterns_page(self, book):
        page = self.pages["patterns"]
        for row, pattern in enumerate(genes.PATTERNS):
            found = pattern in book["patterns"]
            chance = genes.RARITY[pattern]
            rare = "common" if chance >= 15 else "uncommon" if chance >= 6 else "rare" if chance >= 3 else "very rare"
            swatches = tk.Frame(page, bg=BG)
            swatches.grid(row=row, column=0, padx=6, pady=4)
            for colour in genes.SCHEMES[pattern][0] if found else ():
                swatch(swatches, colour, 3).pack(side="left", padx=1)
            if not found:
                tk.Label(swatches, width=11, bg=PANEL, font=SMALL).pack()
            label(page, pattern.title() if found else "???", width=14, anchor="w", font=BOLD).grid(
                row=row, column=1, sticky="w", padx=6)
            bonus = g.SELL_BONUS.get(pattern)
            note = rare + (f", sells for {round((bonus - 1) * 100)}% more" if bonus else "")
            label(page, note if found else f"Not found yet ({rare})", fg=DIM).grid(row=row, column=2, sticky="w", padx=8)
        for row, (extra, name, note) in enumerate((("shimmer", "Shimmer", "a sparkling body, sells for 30% more"),
                                                   ("giant", "Giant", "half as big again, sells for 30% more")), row + 1):
            found = extra in book["extras"]
            label(page, "\u2605", fg=GOLD if found else GREY).grid(row=row, column=0, pady=4)
            label(page, name if found else "???", font=BOLD).grid(row=row, column=1, sticky="w", padx=6)
            label(page, note if found else "Not found yet (special trait)", fg=DIM).grid(
                row=row, column=2, sticky="w", padx=8)

    def combos_page(self, book):
        page = self.pages["combos"]
        w, h = self.CELL
        left, top = 110, 100
        kinds, patterns = list(genes.TYPE_NAMES), genes.PATTERNS
        canvas = tk.Canvas(page, width=left + w * len(kinds) + 4, height=top + h * len(patterns) + 4, bg=BG,
                           highlightthickness=0)
        canvas.pack()
        for c, kind in enumerate(kinds):
            canvas.create_text(left + c * w + w / 2, top - 4, text=genes.TYPE_NAMES[kind], angle=90, anchor="w",
                               font=SMALL, fill=CREAM)
        for r, pattern in enumerate(patterns):
            canvas.create_text(left - 6, top + r * h + h / 2, text=pattern.title(), anchor="e", font=SMALL, fill=CREAM)
            for c, kind in enumerate(kinds):
                has = f"{kind}|{pattern}" in book["combos"]
                canvas.create_rectangle(left + c * w + 1, top + r * h + 1, left + (c + 1) * w - 1,
                                        top + (r + 1) * h - 1, fill=GOLD if has else PANEL, outline=EDGE)
        info = label(page, "Point at a square to see which fish it is.", fg=DIM, pady=4)
        info.pack()

        def point(event):
            c, r = (event.x - left) // w, (event.y - top) // h
            if 0 <= c < len(kinds) and 0 <= r < len(patterns):
                has = f"{kinds[c]}|{patterns[r]}" in book["combos"]
                info.config(text=f"{patterns[r].title()} {genes.TYPE_NAMES[kinds[c]]}:  "
                                 + ("found" if has else "not found yet"))

        canvas.bind("<Motion>", point)


class Show:
    """Today's three fish shows: pick one, send in a fish, and see how it did."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.app.game.refresh_shows(time.time())
        self.top = tk.Frame(parent, bg=BG)
        self.top.pack(fill="x")
        prize = [self.app.game.prize(g.SHOW_PRIZES[n]) for n in (1, 2, 3)]
        label(parent, f"1st wins {prize[0]} coins and a ribbon (+{round(g.SELL_RIBBON * 100)}% sell value), 2nd "
              f"{prize[1]}, 3rd {prize[2]}.  Three judges give up to 10 each: for colour and pattern, for fins and "
              "shape (fitting the theme pleases both), and for the routine, where training, mood and condition count.", fg=DIM, font=SMALL, anchor="w", justify="left",
              wraplength=850).pack(fill="x", pady=8)
        self.body = tk.Frame(parent, bg=BG)
        self.body.pack(fill="both", expand=True)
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
        for n, s in enumerate(game.shows):
            self.tab(n, s)
        board = self.panel("Result" if show["result"] else "Rivals")
        board.pack(side="right", fill="both", expand=True, padx=(10, 0))
        entry = self.panel("Your entry")
        entry.pack(side="left", fill="both", expand=True)
        self.board(board, show)
        self.entry(entry, show, pets, thumbs, guess, cannot)

    @staticmethod
    def why_not(pet):
        if pet.stage != "adult":
            return f"still a {pet.stage}: {plural(g.STAGES[-1][1] - pet.xp, 'more meal')} to grow up"
        if not pet.shown:
            return "put away: show it in the tank first"
        return contest.unfit(pet) or f"{pet.mood.lower()}: feed it first"

    def panel(self, title):
        box = tk.Frame(self.body, bg=PANEL, padx=12, pady=10, highlightthickness=1, highlightbackground=EDGE, width=100)
        box.pack_propagate(False)
        label(box, title, fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(0, 6))
        return box

    def clickable(self, widget, command):
        for w in (widget, *widget.winfo_children()):
            w.bind("<Button-1>", lambda e: command())
            w.config(cursor="hand2")

    def tab(self, n, show):
        on, result = n == self.n, show["result"]
        card = tk.Frame(self.top, bg=EDGE if on else PANEL, padx=12, pady=8, highlightthickness=2,
                        highlightbackground=TEAL if on else EDGE)
        card.grid(row=0, column=n, sticky="nsew", padx=(0 if n == 0 else 8, 0))
        self.top.columnconfigure(n, weight=1, uniform="show")
        label(card, f"Show {n + 1}", fg=DIM, font=SMALL, anchor="w").pack(fill="x")
        label(card, self.app.game.theme_name(show["theme"]), font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
        label(card, "Open: send in a fish" if not result else f"{result['pet']} came {ordinal(result['place'])}"
              + (f"  (+{result['prize']} coins)" if result["prize"] else ""), font=SMALL, anchor="w",
              fg=TEAL if not result else MEDALS.get(result["place"], DIM)).pack(fill="x")
        self.clickable(card, lambda: self.go(n))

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
            label(box, ordinal(place), fg=MEDALS.get(place, DIM), font=("Segoe UI", 34, "bold")).pack(pady=(24, 0))
            label(box, f"{result['pet']}, {self.points(result, result['score'])} points", font=("Segoe UI", 12, "bold")).pack()
            if "cards" in result:
                for (judge, what), points in zip(shows.JUDGES, result["cards"]):
                    label(box, f"{judge}: {shows.told(points)} for {what}", fg=DIM).pack()
                label(box, shows.ROUTINES[result["routine"]][0] + (", with a slip" if result["slip"] else ""), fg=DIM).pack()
            label(box, f"You won {result['prize']} coins" + (" and a ribbon!" if place == 1 else ".")
                  if result["prize"] else "No prize this time.").pack(pady=4)
            left = any(not s["result"] for s in self.app.game.shows)
            label(box, "There is another show open today." if left else "New shows tomorrow.", fg=DIM).pack()
            return
        if not pets:
            label(box, "None of your fish can enter right now:", anchor="w").pack(fill="x", pady=(0, 4))
            area, _, rows = scroller(box, PANEL)
            area.pack(fill="both", expand=True)
            for name, why in cannot:
                label(rows, name, font=BOLD, anchor="w").pack(fill="x", pady=(6, 0))
                label(rows, why, fg=DIM, font=SMALL, anchor="w").pack(fill="x")
            return
        self.enter_button = button(box, f"Enter {self.choice.name}", self.enter)
        self.enter_button.pack(side="bottom", fill="x", pady=(8, 0))
        self.routines(box)
        area, _, rows = scroller(box, PANEL)
        area.pack(fill="both", expand=True)
        for pet, picture in zip(pets, thumbs):
            on = pet is self.choice
            row = tk.Frame(rows, bg=EDGE if on else PANEL, padx=6, pady=4, highlightthickness=1,
                           highlightbackground=TEAL if on else EDGE)
            row.pack(fill="x", pady=2, padx=(0, 4))
            tk.Label(row, bg=row["bg"], **({"image": picture} if picture else {"text": "..."})).pack(side="left", padx=(0, 8))
            label(row, f"about {shows.told(guess[id(pet)])}", fg=GOLD, font=BOLD).pack(side="right")
            label(row, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            suits = self.app.game.fits(show["theme"], pet.genome)
            label(row, "\u2605 fits the theme" if suits else genes.title(pet.genome), fg=TEAL if suits else DIM,
                  font=SMALL, anchor="w").pack(fill="x")
            self.clickable(row, lambda p=pet: self.choose(p))

    def routines(self, box):
        """What it will perform, and what could go wrong."""
        game, pet = self.app.game, self.choice
        form = contest.form(game, pet, game.last)
        frame = tk.Frame(box, bg=PANEL)
        frame.pack(side="bottom", fill="x", pady=(8, 0))
        self.picks = {}
        for n, (key, act) in enumerate(shows.ROUTINES.items()):
            on = key == self.routine
            cell = tk.Frame(frame, bg=EDGE if on else PANEL, padx=6, pady=5, highlightthickness=1,
                            highlightbackground=TEAL if on else EDGE)
            cell.grid(row=0, column=n, sticky="nsew", padx=(0, 4 if n < 2 else 0))
            frame.columnconfigure(n, weight=1, uniform="routine")
            risk = round(100 * shows.risk(pet.stats, form, key))
            label(cell, act[0], font=BOLD).pack()
            label(cell, f"{act[1].title()} {pet.stats[act[1]]}", fg=DIM, font=SMALL).pack()
            label(cell, f"about {shows.told(shows.promise(pet.stats, form, key, pet.perk('show', 0)))}", fg=GOLD, font=SMALL).pack()
            label(cell, f"{risk}% slip" if risk else "never slips", fg=BAD if risk >= 20 else DIM, font=SMALL).pack()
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
            row = tk.Frame(box, bg=EDGE if r["mine"] else PANEL, padx=8, pady=6, highlightthickness=1,
                           highlightbackground=TEAL if r["mine"] else EDGE)
            row.pack(fill="x", pady=2)
            medal = result and n in MEDALS
            tk.Label(row, text=n if result else "-", width=3, font=BOLD, bg=MEDALS[n] if medal else row["bg"],
                     fg=BG if medal else DIM).pack(side="left", padx=(0, 10))
            label(row, self.points(result, r["score"]) if result else "?", font=BOLD, fg=GOLD if result else DIM).pack(side="right")
            if not result and r.get("rival"):
                label(row, "RIVAL", font=SMALL, fg=BAD).pack(side="right", padx=8)
            label(row, r["title"], font=BOLD if r["mine"] else FONT, anchor="w").pack(side="left", fill="x")
        if not result:
            label(box, "They go on first, and your fish last.", fg=DIM, font=SMALL, anchor="w").pack(fill="x", pady=6)

    def enter(self):
        if self.choice:
            self.app.enter_show(self.choice, self.n, self.routine)
            self.refresh()

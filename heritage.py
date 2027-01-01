"""Pages of the main window about what lasts: the family tree, the Hall of Fame and the aquarium's rank.
Like those in pages.py: each takes (menu, parent), fills both pages of the book, and has refresh()."""
import tkinter as tk

import contest
import game as g
import genes
import legacy
from paper import AMBER, BOLD, CARD, FAINT, GLASS, GOLD, GOOD, HEAD, Hearts, INK, LINE, MINT, PAPER, SEA, SMALL, SOFT, button, card, label, scroller
from pages import clear, plural


def look(menu, who, w, h):
    """The picture of anyone in the family, or None: as it is now, or the portrait that was kept."""
    if who.get("pet"):
        return menu.thumb(who["pet"], w, h)
    file = who["genes"] and menu.app.portrait(who["genes"])
    return menu.fit(("portrait", genes.art_id(who["genes"]), w, h), file, w, h) if file else None


def where(who):
    """What has become of it, in a word or two."""
    if who.get("past"):
        return legacy.FATES[who["past"]["fate"]]
    pet = who.get("pet")
    return "" if not pet else "ready to go" if pet.leaving else "an elder" if pet.elder else "in fish care" if pet.care_until else "on an expedition" if pet.away else \
        "in the tank" if pet.shown else "put away"


class Page:
    """What the three have in common: a state, and drawing only when it changed."""
    drawn = None

    def refresh(self):
        now = self.state()
        if now != self.drawn:
            self.drawn = now
            self.draw()

    def press(self, widget, command):
        """The whole of it is a button."""
        widget.config(cursor="hand2")
        widget.bind("<Button-1>", lambda e: (self.app.sfx("click"), command()))
        for child in widget.winfo_children():
            self.press(child, command)


class Family(Page):
    """Parents, grandparents and children of the fish you pick, and everyone there is to pick."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.tree = tk.Frame(parent, bg=PAPER)
        self.tree.pack(fill="both", expand=True)
        self.note = label(menu.right, fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440)
        self.note.pack(fill="x", pady=(0, 6))
        area, self.canvas, self.body = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.chosen = menu.relative
        self.refresh()

    def everyone(self):
        game = self.app.game
        return ([legacy.person(game, p.id) for p in game.own],
                [legacy.person(game, i) for i, r in sorted(game.past.items(), key=lambda kv: (kv[1]["day"], kv[0]), reverse=True)
                 if r["fate"] == legacy.WILD])

    def state(self):
        here, gone = self.everyone()
        known = {p["id"] for p in here + gone} | set(self.app.game.past)
        if self.chosen not in known:                     # sold, or none picked yet: the one with the most family
            self.chosen = max(here, key=lambda p: (len(p["pet"].parent_ids), len(legacy.children(self.app.game, p["id"]))))["id"]
        self.menu.relative = self.chosen
        return self.chosen, [(p["id"], p["name"], where(p), str(look(self.menu, p, 96, 50)), (p.get("past") or {}).get("card")) for p in here + gone]

    def pick(self, number):
        if number:
            self.chosen = number
            self.refresh()

    def draw(self):
        game = self.app.game
        clear(self.tree)
        clear(self.body)
        me = legacy.person(game, self.chosen)
        folks = legacy.parents(game, me)
        olders = [legacy.parents(game, p) if p["id"] else [] for p in folks]
        if any(olders):
            self.generation("Grandparents", [p for two in olders for p in two], 104, 44)
        self.generation("Parents", folks, 150, 56, "It came from a shop, so its family begins here." if not folks else "")
        self.me(me)
        children = legacy.children(game, me["id"])
        self.generation("Children", children[:8], 104, 44, "" if children else "None yet." if me.get("pet") else "None.", len(children) - 8)
        here, gone = self.everyone()
        born = sum(bool(p.parents) for p in game.own)
        self.note.config(text=f"{len(here)} fish with you, {born} of them born here"
                              + (f", and {len(gone)} back in nature." if gone else ".") + " Click one to see its family.")
        self.listing("With you", here)
        if gone:
            self.listing("Back in nature", gone)

    def generation(self, title, people, w, h, empty="", more=0):
        label(self.tree, title, fg=SEA, font=HEAD, anchor="w", pady=0).pack(fill="x")
        if empty:
            label(self.tree, empty, fg=SOFT, font=SMALL, anchor="w").pack(fill="x", pady=(0, 4))
        grid = tk.Frame(self.tree, bg=PAPER)
        grid.pack(anchor="w")
        for n, who in enumerate(people):
            box = card(grid, padx=2, pady=2)
            box.outer.grid(row=n // 4, column=n % 4, padx=(0, 4), pady=(0, 4))
            self.face(box, who, w, h)
        if more > 0:
            label(self.tree, f"and {more} more", fg=SOFT, font=SMALL, anchor="w").pack(fill="x")

    def face(self, box, who, w, h):
        holder = tk.Frame(box, bg=GLASS, width=w, height=h)
        holder.pack()
        holder.pack_propagate(False)
        picture = look(self.menu, who, w - 4, h - 2)
        tk.Label(holder, bg=GLASS, fg=FAINT, font=HEAD, **({"image": picture} if picture else {"text": "?" if not who["genes"] else ""})).pack(expand=True)
        name = label(box, who["name"][:14] + (f" {g.SIGNS[who['sex']]}" if who["sex"] else ""), font=SMALL)
        name.pack()
        if who["id"]:
            self.press(box, lambda: self.pick(who["id"]))

    def me(self, me):
        """The one it is all about."""
        box = card(self.tree, on=True, padx=8, pady=5)
        box.outer.pack(fill="x", pady=(2, 4), padx=(0, 6))
        picture = look(self.menu, me, 130, 66)
        holder = tk.Frame(box, bg=MINT, width=134, height=68)
        holder.pack(side="left", padx=(0, 8))
        holder.pack_propagate(False)
        tk.Label(holder, bg=MINT, **({"image": picture} if picture else {})).pack(expand=True)
        pet, past = me.get("pet"), me.get("past")
        label(box, f"{me['name']} {g.SIGNS[me['sex']]}", font=HEAD, anchor="w", pady=0).pack(fill="x")
        text = [legacy.age(pet).capitalize() if pet else f"{legacy.FATES[past['fate']].capitalize()} since {past['day']}"]
        if past and past["fate"] == legacy.WILD:
            text.append(f"\u201c{me['name']} {past['card']}\u201d" if past["card"] else f"{plural(past['days'], 'day')} with you")
        if pet:
            why = [f"{p['name']} was a champion: +{legacy.HERITAGE} {legacy.best(p['past']['stats'])} from good training"
                   for p in legacy.parents(self.app.game, pet) if p.get("past") and p["past"]["hall"]]
            text += why
        label(box, "\n".join(text), fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=280).pack(fill="x")

    def listing(self, title, people):
        self.menu.heading(self.body, title)
        grid = tk.Frame(self.body, bg=PAPER)
        grid.pack(anchor="w", pady=(0, 6))
        for n, who in enumerate(people):
            box = card(grid, on=who["id"] == self.chosen, padx=2, pady=2)
            box.outer.grid(row=n // 4, column=n % 4, padx=(0, 4), pady=(0, 4))
            self.face(box, who, 100, 52)
            note = label(box, where(who), fg=SOFT, font=SMALL)
            note.pack()
            self.press(note, lambda who=who: self.pick(who["id"]))


class Hall(Page):
    """The champions that went back to nature."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True)
        self.side = tk.Frame(menu.right, bg=PAPER)
        self.side.pack(fill="both", expand=True)
        self.chosen = 0
        self.refresh()

    def state(self):
        game = self.app.game
        found = legacy.hall(game)
        if self.chosen not in found:
            self.chosen = found[0] if found else 0
        return self.chosen, [(i, str(look(self.menu, legacy.person(game, i), 190, 84)), game.past[i]["card"]) for i in found], len(legacy.farewells(game))

    def pick(self, number):
        self.chosen = number
        self.refresh()

    def draw(self):
        game = self.app.game
        clear(self.body)
        clear(self.side)
        found = legacy.hall(game)
        if not found:
            self.menu.heading(self.body, "Still empty")
            label(self.body, "A fish that has come first at least once, in a tournament, a race or a show, gets a place here when it goes back "
                  f"to nature.\n\nThat is after {legacy.RETIRE_AT} days as an adult. A day counts once it has swum for "
                  f"{legacy.DAY_SWIM // 60} minutes.", fg=SOFT, anchor="w", justify="left", wraplength=430).pack(fill="x")
            self.menu.sketch(self.side)
        grid = tk.Frame(self.body, bg=PAPER)
        grid.pack(anchor="w")
        for n, number in enumerate(found):
            who, past = legacy.person(game, number), game.past[number]
            box = card(grid, on=number == self.chosen, padx=6, pady=6)
            box.outer.grid(row=n // 2, column=n % 2, padx=(0, 8), pady=(0, 8))
            holder = tk.Frame(box, bg=GLASS, width=200, height=92, highlightthickness=2, highlightbackground=GOLD)
            holder.pack()
            holder.pack_propagate(False)
            picture = look(self.menu, who, 190, 84)
            tk.Label(holder, bg=GLASS, **({"image": picture} if picture else {})).pack(expand=True)
            label(box, f"{past['name']} {g.SIGNS[past['sex']]}", font=BOLD).pack()
            label(box, plural(past["firsts"], "first place"), fg=AMBER, font=SMALL).pack()
            self.press(box, lambda number=number: self.pick(number))
        self.menu.heading(self.side, "What it means", f"A champion's children learn {legacy.HERITAGE} point more from every good session in "
                          "what that parent was best at. It counts for its own children only, not for theirs.")
        if found:
            self.about(game.past[self.chosen])

    def about(self, past):
        import arena                        # it builds on pages.py, like this
        self.menu.heading(self.side, past["name"], f"{genes.title(past['genes'])}. {plural(past['days'], 'day')} with you, until {past['day']}.")
        rows = [("Won", arena.trophy_text(Past(past)) or ""), ("Shows won", str(past["ribbons"]) if past["ribbons"] else ""),
                ("Best at", f"{legacy.best(past['stats'])} ({past['stats'][legacy.best(past['stats'])]})"),
                ("All stats", ", ".join(f"{s} {past['stats'][s]}" for s in contest.STATS)),
                ("Coins found", str(past["earned"])),
                ("Children", ", ".join(c["name"] for c in legacy.children(self.app.game, self.chosen)) or "none"),
                ("Last postcard", f"{past['name']} {past['card']}" if past["card"] else "not yet")]
        for name, value in rows:
            if value:
                row = tk.Frame(self.side, bg=PAPER)
                row.pack(fill="x", pady=1)
                label(row, name, fg=SOFT, font=SMALL, width=12, anchor="nw").pack(side="left", anchor="n")
                label(row, value, font=SMALL, anchor="w", justify="left", wraplength=330).pack(side="left", fill="x")
        hearts = Hearts(self.side, 20)
        hearts.show(min(10, past["hearts"]))
        hearts.pack(anchor="w", pady=(6, 0))


class Past:
    """A record, for what reads the trophies of a fish."""

    def __init__(self, record):
        self.trophies, self.race_trophies, self.ribbons = record["trophies"], record["race_trophies"], record["ribbons"]


class Rank(Page):
    """What your aquarium is called, how far it is to the next name, and all there is to earn a star with."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.top = tk.Frame(parent, bg=PAPER)
        self.top.pack(fill="both", expand=True)
        menu.heading(menu.right, "Stars", "Each is yours for good, once you have it. Every farewell brings one more, and a champion's two.")
        area, self.canvas, self.body = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.refresh()

    def state(self):
        game = self.app.game
        busy = self.app.busy()                   # what you are watching would show here how it ends
        return busy, game.rank, None if busy else (legacy.stars(game), tuple(legacy.progress(game).items()), len(game.stars))

    def draw(self):
        game = self.app.game
        clear(self.top)
        have, due = legacy.stars(game), legacy.reached(game)
        name = legacy.RANKS[game.rank][0]
        label(self.top, name, font=("Segoe Print", -26, "bold"), fg=SEA, anchor="w", pady=0).pack(fill="x")
        if due > game.rank:
            label(self.top, f"Your stars are enough for a {legacy.RANKS[due][0]}!", font=BOLD, anchor="w").pack(fill="x")
            button(self.top, "Hold the ceremony", self.app.celebrate).pack(anchor="w", pady=(4, 6))
        elif game.rank + 1 < len(legacy.RANKS):
            after, need, _ = legacy.RANKS[game.rank + 1]
            label(self.top, f"\u2605 {have} of {need} for a {after}", fg=AMBER, font=BOLD, anchor="w").pack(fill="x")
            bar = tk.Canvas(self.top, width=430, height=13, bg=CARD, highlightthickness=1, highlightbackground=INK)
            bar.create_rectangle(0, 0, 432 * have / need, 14, fill=GOLD, outline="")
            bar.pack(anchor="w", pady=(2, 8))
        else:
            label(self.top, f"\u2605 {have} stars. There is nothing higher.", fg=AMBER, font=BOLD, anchor="w").pack(fill="x", pady=(0, 8))
        for n, (called, need, gives) in enumerate(legacy.RANKS):
            got = n <= game.rank
            row = tk.Frame(self.top, bg=PAPER, pady=3)
            row.pack(fill="x")
            tk.Frame(self.top, bg=LINE, height=1).pack(fill="x")
            label(row, f"\u2605 {need}", fg=AMBER if got else FAINT, font=BOLD, width=6, anchor="w").pack(side="left")
            words = tk.Frame(row, bg=PAPER)
            words.pack(side="left", fill="x", expand=True)
            label(words, called, font=BOLD, fg=INK if got else SOFT, anchor="w", pady=0).pack(fill="x")
            gift = ["one more place in the tank"] * ("places" in gives) + [f"{gives.get('coins')} coins"] * ("coins" in gives)
            if "decor" in gives:
                gift.append(f"{g.DECOR[gives['decor']][0]}: {g.DECOR_EFFECTS[gives['decor']][2]}")
            label(words, (", ".join(gift)[:1].upper() + ", ".join(gift)[1:]) or "Where everyone begins",
                  fg=SOFT, font=SMALL, anchor="w", pady=0).pack(fill="x")
            if "decor" in gives:
                tk.Label(row, image=self.menu.fit(("gift", gives["decor"]), self.menu.item_file(gives["decor"]), 56, 38), bg=PAPER).pack(side="right", padx=8)
            elif got and n:
                label(row, "yours", fg=GOOD, font=SMALL).pack(side="right", padx=8)
        clear(self.body)
        if self.app.busy():
            label(self.body, "Wait until what you are watching is over...", pady=20).pack()
            return
        counts, section = legacy.progress(game), None
        for key, part, text, need in legacy.GOALS:
            if part != section:
                section = part
                label(self.body, part, fg=SEA, font=HEAD, anchor="w", pady=0).pack(fill="x", pady=(4, 0))
            done = key in game.stars
            row = tk.Frame(self.body, bg=PAPER)
            row.pack(fill="x", padx=(0, 8))
            label(row, "\u2605" if done else "\u2606", fg=AMBER if done else FAINT, font=("Segoe UI", -17), pady=0).pack(side="left", padx=(0, 6))
            label(row, text, fg=INK if done else SOFT, font=SMALL, anchor="w", pady=0).pack(side="left")
            if not done and need > 1:
                label(row, f"{counts[key]}/{need}", fg=SOFT, font=SMALL, pady=0).pack(side="right")
        gone = legacy.farewells(game)
        label(self.body, "Farewells", fg=SEA, font=HEAD, anchor="w", pady=0).pack(fill="x", pady=(4, 0))
        label(self.body, f"\u2605 {sum(1 + r['hall'] for r in gone)} from {len(gone)} fish back in nature" if gone
              else f"None yet: a fish can go back to nature after {legacy.RETIRE_AT} days.", fg=AMBER if gone else SOFT, font=SMALL, anchor="w").pack(fill="x")

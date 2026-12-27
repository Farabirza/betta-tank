"""The Training and Tournament pages of the main window.  What you watch opens in windows of its own (stage.py)."""
import time
import tkinter as tk

import contest
import game as g
import genes
import paths
import races
import rivals
from pages import BAD, GOOD, LOW, SMALL, clear, label
from theme import BG, PANEL, EDGE, CREAM, DIM, GOLD, TEAL, BOLD, button, scroller


def form_text(game, pet, now):
    condition, mood = contest.form(game, pet, now)
    return f"Condition: {contest.CONDITIONS[condition][0]}    Mood: {contest.MOODS[mood][0]}"


def risk_text(game, pet, now):
    """(what could go wrong in training today, the colour to say it in)"""
    condition, mood = contest.form(game, pet, now)
    risk = round(100 * contest.train_risk(condition, mood))
    if not risk:
        return "Ready to train: nothing can go wrong today.", GOOD
    if condition > contest.UNFIT:
        return f"{risk}% risk of learning nothing: its mood is low.", LOW
    return f"{risk}% risk of failing and falling ill: better let it rest today.", BAD if risk >= 25 else LOW


def stamina_text(game, pet, now):
    left, wait = contest.stamina(pet, now), contest.full_in(pet, now, game.boon("rest"))
    return f"Stamina {int(left)}/{contest.STAMINA}" + (f"  (full in {contest.clock(wait)})" if wait else "")


def snack_row(app, box, pet, now, done):
    """Buttons to give a tired fish the stamina food you have.  done: what to call after one."""
    if not app.game.snacks or not app.game.can_snack(pet, now):
        return
    row = tk.Frame(box, bg=PANEL)
    row.pack(fill="x", pady=(4, 0))
    label(row, "Restore stamina:", fg=DIM, font=SMALL).pack(side="left", padx=(0, 6))
    for kind, (name, _, gain, _) in g.SNACKS.items():
        if kind in app.game.snacks:
            button(row, f"{name} +{gain}  ({app.game.snacks[kind]})",
                   lambda k=kind: (app.give_snack(pet, k), done()), gold=False).pack(side="left", padx=(0, 6))


def trophy_text(pet):
    """"Local: 2 gold, 1 bronze"; one line for each level it has placed at, tournaments first, then races."""
    lines = []
    for levels, trophies, kind in ((contest.LEVELS, pet.trophies, ""), (races.LEVELS, pet.race_trophies, " race")):
        for level, (name, *_) in enumerate(levels):
            won = [f"{trophies[f'{level}:{p}']} {medal}" for p, medal in contest.PLACES.items()
                   if f"{level}:{p}" in trophies]
            if won:
                lines.append(f"{name}{kind}: {', '.join(won)}")
    return "\n".join(lines)


def art(app, name):
    return app.picture(paths.BUNDLE, "sprites", "arena", name + ".png")


def trophy_art(app, pet):
    """Pictures of the best it has won: the cup where it came first, else a medal."""
    shelf = []
    for kind, trophies in (("cup", pet.trophies), ("race", pet.race_trophies)):
        for level in range(4):
            if any(f"{level}:{place}" in trophies for place in contest.PLACES):
                shelf.append((level, art(app, f"{kind if f'{level}:1' in trophies else 'medal'}_{level}_small")))
    return [image for _, image in sorted(shelf, key=lambda s: -s[0])[:4]]


def score(record):
    """How it stands with a rival, in words."""
    if not record["last"]:
        return "you have not met"
    return f"you beat it {record['beaten']}, it beat you {record['lost']}"


def card(parent):
    box = tk.Frame(parent, bg=PANEL, padx=12, pady=8, highlightthickness=1, highlightbackground=EDGE)
    box.pack(fill="x", pady=3, padx=(0, 6))
    return box


class Training:
    """Spend coins and a fish's stamina to raise its stats."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        label(parent, f"A session costs coins and {contest.TRAIN_COST} stamina, which comes back by itself (empty to full in "
              f"{contest.RECOVER // 3600} hours). A fish in good condition and mood learns more. One that is not up to it "
              "can fail, and may even end up unwell.", fg=DIM, anchor="w", justify="left", wraplength=850).pack(fill="x")
        self.news = label(parent, fg=GOLD, font=BOLD, anchor="w")
        self.news.pack(fill="x")
        self.wall = label(parent, fg=TEAL, font=SMALL, anchor="w")
        self.wall.pack(fill="x")
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True, pady=8)
        self.shown = None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        pets = [p for p in game.own if p.stage != "baby"]
        busy = self.app.training()
        if not busy:                             # not before you have seen it
            self.news.config(text=self.app.trained)
        helping = [text for what, _, text in game.effects if what in ("rest", "training") or what in contest.STATS]
        self.wall.config(text=f"Your wallpaper and decorations: {'. '.join(helping)}." if helping else "")
        state = busy, tuple(game.snacks.items()), tuple((id(p), p.name, tuple(p.stats.values()), stamina_text(game, p, now), form_text(game, p, now),
                             contest.why_not_train(game, p, now),
                             tuple(game.coins >= contest.train_price(game, p, s) for s in contest.STATS)) for p in pets)
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        if not pets:
            label(self.body, "No fish old enough to train yet.", pady=20).pack()
        if busy:                                 # the numbers would give away how it ends
            label(self.body, "A session is on...", pady=30).pack()
            return
        for pet in pets:
            why = contest.why_not_train(game, pet, now)
            box = card(self.body)
            label(box, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, f"{stamina_text(game, pet, now)}    {form_text(game, pet, now)}" + (f"    ({why})" if why else ""),
                  fg=DIM, font=SMALL, anchor="w").pack(fill="x")
            if not why:
                text, colour = risk_text(game, pet, now)
                label(box, text, fg=colour, font=SMALL, anchor="w").pack(fill="x", pady=(0, 4))
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x")
            for stat in contest.STATS:
                price, full = contest.train_price(game, pet, stat), pet.stats[stat] >= contest.STAT_CAP
                button(row, f"{stat.title()} {pet.stats[stat]}\n" + ("at its best" if full else f"train: {price} coins"),
                       lambda p=pet, s=stat: self.train(p, s),
                       not why and not full and game.coins >= price).pack(side="left", padx=(0, 6))
            snack_row(self.app, box, pet, now, self.refresh)

    def train(self, pet, stat):
        self.app.train(pet, stat)
        self.refresh()


class Tournament:
    """Sign a fish up, and climb the bracket one match at a time."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True)
        best = max((p.rank for p in self.app.game.own), default=0)
        self.level, self.shown = best, None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        cup = game.cup
        if self.app.watching():
            state = "watching"
        elif cup:
            state = ("cup", id(cup), cup["round"])
        else:
            state = (self.level, tuple(game.snacks.items()), tuple((id(p), p.name, p.rank, stamina_text(game, p, now), form_text(game, p, now),
                                        contest.why_not_enter(game, p, self.level, now)) for p in game.own))
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        if state == "watching":
            label(self.body, "A match is on...", pady=30).pack()
        elif cup:
            self.run(cup)
        else:
            self.sign_up()

    # ------------------------------------------------------------ choosing
    def sign_up(self):
        game, now = self.app.game, time.time()
        label(self.body, "A knockout of 8. Flare-offs only: nobody gets hurt. The top 3 win coins and a trophy, "
              "and may enter the next level.", fg=DIM, anchor="w", justify="left", wraplength=850).pack(fill="x")
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=8)
        for n, (name, *_) in enumerate(contest.LEVELS):
            on = n == self.level
            tk.Button(row, text=name, relief="flat", bd=0, font=BOLD, padx=12, pady=4, bg=TEAL if on else PANEL,
                      fg=BG if on else CREAM, activebackground=TEAL,
                      command=lambda k=n: self.pick(k)).pack(side="left", padx=(0, 4))
        name, cost, prizes, usual = contest.LEVELS[self.level]
        tk.Label(row, image=art(self.app, f"cup_{self.level}_small"), bg=BG).pack(side="left", padx=8)
        label(self.body, f"Gold {game.prize(prizes[0])}, silver {game.prize(prizes[1])}, bronze {game.prize(prizes[2])} coins.  Entry: {cost} stamina.  "
              f"Rivals have stats around {usual}.", fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(0, 4))
        adults = sorted((p for p in game.own if p.stage == "adult"), key=lambda p: -sum(p.stats.values()))
        if not adults:
            label(self.body, "Only adult fish can enter. Keep feeding!", pady=20).pack()
        for pet in adults:
            why = contest.why_not_enter(game, pet, self.level, now)
            box = card(self.body)
            button(box, "Enter", lambda p=pet: self.enter(p), not why).pack(side="right")
            label(box, f"{pet.name} {pet.sign}" + (f"    {why}" if why else ""), font=BOLD, anchor="w").pack(fill="x")
            label(box, "   ".join(f"{s.title()} {v}" for s, v in pet.stats.items()), font=SMALL,
                  anchor="w").pack(fill="x")
            label(box, f"{form_text(game, pet, now)}    {stamina_text(game, pet, now)}", fg=DIM, font=SMALL,
                  anchor="w").pack(fill="x")
            snack_row(self.app, box, pet, now, self.refresh)

    def pick(self, level):
        self.level = level
        self.refresh()

    def enter(self, pet):
        self.app.enter_tournament(pet, self.level)
        self.refresh()

    # ------------------------------------------------------------ under way
    def run(self, cup):
        game = self.app.game
        round_name, foe = contest.next_match(cup)
        them, me = cup["entrants"][foe], cup["entrants"][0]
        label(self.body, f"{contest.LEVELS[cup['level']][0]} tournament", font=("Segoe UI", 13, "bold"),
              anchor="w").pack(fill="x")
        box = card(self.body)
        button(box, f"Watch the {round_name.lower()}", self.watch).pack(side="right")
        label(box, f"{round_name}: {me['name']}  vs  {them['name']}", font=BOLD, anchor="w").pack(fill="x")
        if them.get("rival"):
            label(box, f"Your rival! {them['name']}, {rivals.RIVALS[them['rival']]['title']}: "
                  f"{score(rivals.record(game, them['rival']))}.", fg=GOLD, font=SMALL, anchor="w").pack(fill="x")
        for who in (me, them):
            label(box, f"{who['name']}, {genes.title(who['genes'])}:  "
                  f"{contest.CONDITIONS[who['condition']][0].lower()} condition, "
                  f"{contest.MOODS[who['mood']][0].lower()};  "
                  + ", ".join(f"{s} {v}" for s, v in who["stats"].items()), fg=DIM, font=SMALL,
                  anchor="w").pack(fill="x")
        if cup["results"]:
            label(self.body, "So far", fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(10, 2))
        names = [e["name"] for e in cup["entrants"]]
        for number, a, b, winner in cup["results"]:
            loser = b if winner == a else a
            label(self.body, f"{contest.ROUNDS[number]}:  {names[winner]} beat {names[loser]}", font=SMALL,
                  fg=CREAM if 0 in (a, b) else DIM, anchor="w").pack(fill="x")

    def watch(self):
        self.app.play_match()
        self.refresh()


class Races:
    """Six fish and five legs: pick a level, see who else swims, and send one of yours."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True)
        self.level, self.shown = max((p.race_rank for p in self.app.game.own), default=0), None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        if self.app.racing():
            state = "racing"
        else:
            state = (self.level, tuple(game.snacks.items()), game.races, tuple(game.rivals), self.app.raced, tuple(
                (id(p), p.name, p.race_rank, tuple(p.stats.values()), stamina_text(game, p, now), form_text(game, p, now),
                 races.why_not_race(game, p, self.level, now)) for p in game.own))
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        if state == "racing":
            label(self.body, "A race is on...", pady=30).pack()
        else:
            self.sign_up()

    def sign_up(self):
        game, now = self.app.game, time.time()
        label(self.body, "Six fish, five legs. Agility counts most: sprints are nearly all agility, hoops need focus too "
              "(or it bumps into them), and currents need toughness and strength. The top 3 win coins and may enter the next "
              "level.", fg=DIM, anchor="w", justify="left", wraplength=850).pack(fill="x")
        if self.app.raced:
            label(self.body, self.app.raced, fg=GOLD, font=BOLD, anchor="w").pack(fill="x", pady=(4, 0))
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=8)
        for n, (name, *_) in enumerate(races.LEVELS):
            on = n == self.level
            tk.Button(row, text=name, relief="flat", bd=0, font=BOLD, padx=12, pady=4, bg=TEAL if on else PANEL,
                      fg=BG if on else CREAM, activebackground=TEAL,
                      command=lambda k=n: self.pick(k)).pack(side="left", padx=(0, 4))
        name, cost, prizes, usual, course = races.LEVELS[self.level]
        tk.Label(row, image=art(self.app, f"race_{self.level}_small"), bg=BG).pack(side="left", padx=8)
        label(self.body, f"1st {game.prize(prizes[0])}, 2nd {game.prize(prizes[1])}, 3rd {game.prize(prizes[2])} coins.  Entry: {cost} stamina.  "
              f"The others have stats around {usual}.", fg=GOLD, font=BOLD, anchor="w").pack(fill="x")
        parts = ", ".join(f"{s} {round(100 * v)}%" for s, v in races.shares(self.level).items())
        label(self.body, f"Course: {', '.join(course)}.  What counts: {parts}.", font=SMALL, anchor="w").pack(fill="x")
        others = races.field(game, self.level, list(g.FISH), g.NAMES)
        label(self.body, "In the next race: " + ", ".join(
            f"{o['name']} ({rivals.RIVALS[o['rival']]['title']})" if o.get("rival") else o["name"] for o in others),
            fg=DIM, font=SMALL, anchor="w", justify="left", wraplength=850).pack(fill="x", pady=(0, 4))
        self.app.paint_field(others)                      # so they wear their own colours by the time you enter
        weights = races.shares(self.level)
        adults = sorted((p for p in game.own if p.stage == "adult"),
                        key=lambda p: -sum(p.stats[s] * w for s, w in weights.items()))
        if not adults:
            label(self.body, "Only adult fish can enter. Keep feeding!", pady=20).pack()
        for pet in adults:
            why = races.why_not_race(game, pet, self.level, now)
            box = card(self.body)
            button(box, "Race", lambda p=pet: self.enter(p), not why).pack(side="right")
            label(box, f"{pet.name} {pet.sign}" + (f"    {why}" if why else ""), font=BOLD, anchor="w").pack(fill="x")
            label(box, "   ".join(f"{s.title()} {pet.stats[s]}" for s in weights), font=SMALL, anchor="w").pack(fill="x")
            label(box, f"{form_text(game, pet, now)}    {stamina_text(game, pet, now)}", fg=DIM, font=SMALL,
                  anchor="w").pack(fill="x")
            snack_row(self.app, box, pet, now, self.refresh)

    def pick(self, level):
        self.level = level
        self.refresh()

    def enter(self, pet):
        self.app.race(pet, self.level)
        self.refresh()


"""The Training and Tournament pages of the main window.  What you watch opens in windows of its own (stage.py)."""
import time
import tkinter as tk

import contest
import game as g
import genes
import legacy
import paper
import paths
import races
import rivals
from pages import clear, snapshot
from paper import AMBER, BAD, BOLD, CARD, FONT, GOOD, HEAD, INK, LINE, LOW, PAPER, SEA, SMALL, SOFT, Press, button, label, scroller


def form_text(game, pet, now):
    condition, mood = contest.form(game, pet, now)
    return f"Condition: {contest.CONDITIONS[condition][0]}    Mood: {contest.MOODS[mood][0]}"


def risk_text(game, pet, now):
    """(what could go wrong in training today, the colour to say it in)"""
    condition, mood = contest.form(game, pet, now)
    risk = round(100 * contest.train_risk(condition, mood, pet))
    if not risk:
        return "Ready to train: nothing can go wrong today.", GOOD
    if condition > contest.UNFIT:
        return f"{risk}% risk of learning nothing: its mood is low.", LOW
    return f"{risk}% risk of failing and falling ill: better let it rest today.", BAD if risk >= 25 else LOW


def stamina_text(game, pet, now):
    left, wait = contest.stamina(pet, now), contest.full_in(pet, now, game.boon("rest"))
    return f"Stamina {int(left)}/{contest.max_stamina(pet)}" + (f"  (full in {contest.clock(wait)})" if wait else "")


def snack_row(app, box, pet, now, done):
    """Buttons to give a tired fish the stamina food you have.  done: what to call after one."""
    if not app.game.snacks or not app.game.can_snack(pet, now):
        return
    row = tk.Frame(box, bg=CARD)
    row.pack(fill="x", pady=(4, 0))
    label(row, "Stamina:", fg=SOFT, font=SMALL).grid(row=0, column=0, padx=(0, 4))
    for n, kind in enumerate(k for k in g.SNACKS if k in app.game.snacks):         # two in a row: more don't fit
        name, _, gain, _ = g.SNACKS[kind]
        button(row, f"{name} +{gain} ({app.game.snacks[kind]})",
               lambda k=kind: (app.give_snack(pet, k), done()), gold=False).grid(row=n // 2, column=1 + n % 2, sticky="ew", padx=(0, 3), pady=(0, 3))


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
    box = paper.card(parent)
    box.outer.pack(fill="x", pady=3, padx=(0, 6))
    return box


def level_picker(menu, parent, levels, chosen, pick, cup):
    """The levels to choose from, and the cup you can win at the one that is chosen."""
    row = tk.Frame(parent, bg=PAPER)
    row.pack(fill="x", pady=(8, 4))
    for n, (name, *_) in enumerate(levels):
        Press(row, name, lambda k=n: pick(k), kind="sea" if n == chosen else "plain").pack(side="left", padx=(0, 4))
    tk.Label(row, image=art(menu.app, f"{cup}_{chosen}_small"), bg=PAPER).pack(side="right", padx=4)


def prize_line(parent, place, coins):
    row = tk.Frame(parent, bg=PAPER)
    row.pack(fill="x", pady=1)
    label(row, place, font=BOLD, width=8, anchor="w").pack(side="left")
    label(row, f"{coins} coins", fg=AMBER, font=BOLD).pack(side="left")


def stats_text(pet, stats=contest.STATS):
    return "   ".join(f"{s.title()} {pet.stats[s]}" + (f" +{more}" if (more := contest.lift(pet, s)) else "") for s in stats)


def fit_to_go(pets, reason):
    """[(pet, "" or why not now)]: only those that just need a rest are kept beside the ones that can go, and come after them."""
    return sorted(((p, why) for p in pets if not (why := reason(p)) or why.startswith("too tired")), key=lambda row: bool(row[1]))


def left_out(page, rows, reason, young="Only adult fish can enter. Keep feeding!"):
    """A word about the fish that are not in the list, so that none seems lost."""
    game = page.app.game
    here = {id(p) for p, _ in rows}
    others = [(p, reason(p)) for p in game.own if id(p) not in here]
    if game.sandbox or not others:
        text = "Not in the sandbox." if game.sandbox else ""
    elif not rows and all(p.stage == "baby" or "grown" in why or "young" in why for p, why in others):
        text = young
    else:
        hungry = [p.name for p, why in others if why == "feed it first"]
        text = (f"{len(others)} more can't take part now." if rows else "None of your fish can take part now.")
        if hungry:
            text += f" Feed first: {', '.join(hungry[:4])}" + (f" and {len(hungry) - 4} more." if len(hungry) > 4 else ".")
    if text:
        label(page.body, text, fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=430).pack(fill="x", pady=(6, 8))


def entrant(page, pet, why, now, verb, enter, stats=contest.STATS):
    """One of your fish, that can be sent in unless there is a reason why not."""
    game = page.app.game
    box = card(page.body)
    top = tk.Frame(box, bg=CARD)
    top.pack(fill="x")
    button(top, verb, enter, not why).pack(side="right")
    picture = page.menu.thumb(pet, 90, 50)
    if picture:
        tk.Label(top, image=picture, bg=CARD).pack(side="left", padx=(0, 10))
    label(top, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
    if why:
        label(top, why[0].upper() + why[1:], fg=LOW, font=SMALL, anchor="w", justify="left", wraplength=230).pack(fill="x")
    for text in (stats_text(pet, stats), form_text(game, pet, now), stamina_text(game, pet, now)):
        label(box, text, fg=INK if text.startswith(stats[0].title()) or "Agility" in text else SOFT, font=SMALL, anchor="w").pack(fill="x")
    snack_row(page.app, box, pet, now, page.refresh)


class Training:
    """Spend coins and a fish's stamina to raise its stats."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        label(parent, f"A session costs coins and {contest.TRAIN_COST} stamina, which comes back by itself ({contest.STAMINA} points in "
              f"{contest.RECOVER // 3600} hours). A fish in good condition and mood learns more. One that is not up to it "
              "can fail, and may even end up unwell. Each fish has a limit that no training takes it past; its babies often have a higher one.", fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(0, 10))
        snapshot(self.app, parent, art(self.app, "gym"), 436, 230, (110, 90))
        self.news = label(parent, fg=AMBER, font=BOLD, anchor="w", justify="left", wraplength=440)
        self.news.pack(fill="x", pady=(12, 0))
        self.wall = label(parent, fg=SEA, font=SMALL, anchor="w", justify="left", wraplength=440)
        self.wall.pack(fill="x", pady=(6, 0))
        menu.heading(menu.right, "Your fish")
        area, self.canvas, self.body = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.shown = None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        reason = lambda p: contest.why_not_train(game, p, now)
        grown = [p for p in game.own if p.stage != "baby"]
        away = grown and not any(p.shown for p in grown)
        busy = self.app.training()
        if not busy:                             # not before you have seen it
            self.news.config(text=self.app.trained)
        helping = [text for what, _, text in game.effects if what in ("rest", "training") or what in contest.STATS]
        self.wall.config(text=f"Your wallpaper and decorations: {'. '.join(helping)}." if helping else "")
        state = busy, away, tuple(game.snacks.items()), tuple((id(p), p.name, tuple(p.stats.values()), "seagrape" in p.buffs, stamina_text(game, p, now), form_text(game, p, now),
                             contest.why_not_train(game, p, now), p.elder,
                             tuple(game.coins >= contest.train_price(game, p, s) for s in contest.STATS)) for p in game.own)
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        if busy:                                 # the numbers would give away how it ends
            label(self.body, "A session is on...", pady=30).pack()
            return
        rows = fit_to_go(grown, reason)
        if away:
            label(self.body, "None of your grown fish are in the tank right now.", pady=20).pack()
        for pet, why in rows:
            box = card(self.body)
            top = tk.Frame(box, bg=CARD)
            top.pack(fill="x")
            label(top, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, stamina_text(game, pet, now), fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
            label(box, form_text(game, pet, now), fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
            if why:
                label(box, why[0].upper() + why[1:], fg=LOW, font=SMALL, anchor="w").pack(fill="x", pady=(0, 4))
            if not why:
                text, colour = risk_text(game, pet, now)
                label(box, text, fg=colour, font=SMALL, anchor="w", justify="left", wraplength=410).pack(fill="x", pady=(0, 4))
            for text in dict.fromkeys(f"{why[0].upper() + why[1:]}: +{points}" + (f" {stat}" if points and "champion" in why else "")
                                      for stat in contest.STATS for points, why in legacy.lesson(game, pet, stat)):
                label(box, text, fg=SEA, font=SMALL, anchor="w").pack(fill="x")
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x")
            row.columnconfigure((0, 1), weight=1, uniform="stat")
            for n, stat in enumerate(contest.STATS):                  # two by two: each shows its own limit
                price, full = contest.train_price(game, pet, stat), pet.stats[stat] >= pet.caps[stat]
                button(row, f"{stat.title()} {pet.stats[stat]} / {pet.caps[stat]}\n" + ("at its limit" if full else f"{price} coins"),
                       lambda p=pet, s=stat: self.train(p, s),
                       not why and not full and game.coins >= price).grid(row=n // 2, column=n % 2, sticky="ew", padx=(0, 4), pady=(0, 4))
            snack_row(self.app, box, pet, now, self.refresh)
        if not away:
            left_out(self, rows, reason, "No fish old enough to train yet.")

    def train(self, pet, stat):
        self.app.train(pet, stat)
        self.refresh()


class Tournament:
    """Sign a fish up, and climb the bracket one match at a time."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.about = tk.Frame(parent, bg=PAPER)
        self.about.pack(fill="both", expand=True)
        area, self.canvas, self.body = scroller(menu.right)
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
        clear(self.about)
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
        label(self.about, "A knockout of 8. Flare-offs only: nobody gets hurt. The top 3 win coins and a trophy, "
              "and may enter the next level. A fish can enter each cup once a day.", fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x")
        level_picker(self.menu, self.about, contest.LEVELS, self.level, self.pick, "cup")
        name, cost, prizes, usual = contest.LEVELS[self.level]
        snapshot(self.app, self.about, art(self.app, f"level_{self.level}"), 436, 200, (110, 100))
        self.menu.heading(self.about, f"{name} cup", f"Entry costs {cost} stamina. Rivals have stats around {usual}.")
        for place, coins in zip(("Gold", "Silver", "Bronze"), prizes):
            prize_line(self.about, place, game.prize(coins))
        self.menu.heading(self.body, "Who will you send in?")
        adults = sorted((p for p in game.own if p.stage == "adult"), key=lambda p: -sum(contest.fit(p).values()))
        reason = lambda p: contest.why_not_enter(game, p, self.level, now)
        rows = fit_to_go(adults, reason)
        for pet, why in rows:
            entrant(self, pet, why, now, "Enter", lambda p=pet: self.enter(p))
        left_out(self, rows, reason)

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
        self.menu.heading(self.about, f"{contest.LEVELS[cup['level']][0]} tournament")
        snapshot(self.app, self.about, art(self.app, f"level_{cup['level']}"), 436, 200, (110, 100))
        label(self.about, f"{round_name}: {me['name']}  vs  {them['name']}", font=HEAD, anchor="w", justify="left", wraplength=440).pack(
            fill="x", pady=(10, 0))
        if them.get("rival"):
            label(self.about, f"Your rival! {them['name']}, {rivals.RIVALS[them['rival']]['title']}: "
                  f"{score(rivals.record(game, them['rival']))}.", fg=AMBER, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x")
        button(self.about, f"Watch the {round_name.lower()}", self.watch).pack(anchor="w", pady=10)
        for who in (me, them):
            box = card(self.body)
            label(box, who["name"], font=BOLD, anchor="w").pack(fill="x")
            label(box, f"{genes.title(who['genes'])}, {contest.CONDITIONS[who['condition']][0].lower()} condition, "
                  f"{contest.MOODS[who['mood']][0].lower()}", fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=410).pack(fill="x")
            label(box, "   ".join(f"{s.title()} {v}" for s, v in who["stats"].items()), font=SMALL, anchor="w").pack(fill="x")
        if cup["results"]:
            self.menu.heading(self.body, "So far")
        names = [e["name"] for e in cup["entrants"]]
        for number, a, b, winner in cup["results"]:
            loser = b if winner == a else a
            label(self.body, f"{contest.ROUNDS[number]}:  {names[winner]} beat {names[loser]}", font=SMALL,
                  fg=INK if 0 in (a, b) else SOFT, anchor="w").pack(fill="x")

    def watch(self):
        self.app.play_match()
        self.refresh()


class Races:
    """Six fish and five legs: pick a level, see who else swims, and send one of yours."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        self.about = tk.Frame(parent, bg=PAPER)
        self.about.pack(fill="both", expand=True)
        area, self.canvas, self.body = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.level, self.shown = max((p.race_rank for p in self.app.game.own), default=0), None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        if self.app.racing():
            state = "racing"
        else:
            state = (self.level, tuple(game.snacks.items()), game.races, tuple(game.rivals), self.app.raced, tuple(
                (id(p), p.name, p.race_rank, tuple(contest.fit(p).values()), stamina_text(game, p, now), form_text(game, p, now),
                 races.why_not_race(game, p, self.level, now)) for p in game.own))
        if state == self.shown:
            return
        self.shown = state
        clear(self.about)
        clear(self.body)
        if state == "racing":
            label(self.body, "A race is on...", pady=30).pack()
        else:
            self.sign_up()

    def sign_up(self):
        game, now = self.app.game, time.time()
        label(self.about, "Six fish, five legs. Agility counts most: sprints are nearly all agility, hoops need focus too "
              "(or it bumps into them), and currents need toughness and strength. The top 3 win coins and may enter the next "
              "level. A fish can swim each race once a day.", fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=440).pack(fill="x")
        if self.app.raced:
            label(self.about, self.app.raced, fg=AMBER, font=BOLD, anchor="w", justify="left", wraplength=440).pack(fill="x", pady=(4, 0))
        level_picker(self.menu, self.about, races.LEVELS, self.level, self.pick, "race")
        name, cost, prizes, usual, course = races.LEVELS[self.level]
        snapshot(self.app, self.about, art(self.app, f"far_{self.level}"), 436, 140, (120, 130))
        self.menu.heading(self.about, f"{name} race", f"Entry costs {cost} stamina. The others have stats around {usual}.")
        for place, coins in zip(("1st", "2nd", "3rd"), prizes):
            prize_line(self.about, place, game.prize(coins))
        others = races.field(game, self.level, list(g.FISH), g.NAMES)
        self.app.paint_field(others)                      # so they wear their own colours by the time you enter
        weights = races.shares(self.level)
        self.menu.heading(self.body, "The next race")
        for text in (f"Course: {', '.join(course)}", "What counts: " + ", ".join(f"{s} {round(100 * v)}%" for s, v in weights.items()),
                     "Also in it: " + ", ".join(f"{o['name']} ({rivals.RIVALS[o['rival']]['title']})" if o.get("rival") else o["name"] for o in others)):
            label(self.body, text, fg=SOFT, font=SMALL, anchor="w", justify="left", wraplength=430).pack(fill="x")
        self.menu.heading(self.body, "Who will you send in?")
        adults = sorted((p for p in game.own if p.stage == "adult"),
                        key=lambda p: -sum(contest.fit(p)[s] * w for s, w in weights.items()))
        reason = lambda p: races.why_not_race(game, p, self.level, now)
        rows = fit_to_go(adults, reason)
        for pet, why in rows:
            entrant(self, pet, why, now, "Race", lambda p=pet: self.enter(p), tuple(weights))
        left_out(self, rows, reason)

    def pick(self, level):
        self.level = level
        self.refresh()

    def enter(self, pet):
        self.app.race(pet, self.level)
        self.refresh()


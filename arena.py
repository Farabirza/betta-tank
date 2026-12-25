"""The Training and Tournament pages of the main window, and the little window a match is watched in.

The rules (contest.py) have settled a match before it is shown, so closing the window loses nothing.
"""
import os
import time
import tkinter as tk

import contest
import game as g
import genes
import mytank
import paths
from fish import load_frames
from pages import BAD, GOOD, LOW, SMALL, clear, label
from theme import BG, PANEL, EDGE, CREAM, DIM, GOLD, TEAL, FONT, BOLD, button, scroller

WIDTH, HEIGHT = 540, 280
FRAME_MS = 100
APPROACH, EXCHANGE, LEAVE = 8, 6, 14     # frames: swimming in, each exchange, the loser leaving
MEDALS = {"gold": "#f2c14e", "silver": "#c4c8d4", "bronze": "#cd8b55"}


def form_text(game, pet, now):
    condition, mood = contest.form(game, pet, now)
    return f"Condition: {contest.CONDITIONS[condition][0]}    Mood: {contest.MOODS[mood][0]}"


def stamina_text(pet, now):
    left, wait = contest.stamina(pet, now), contest.full_in(pet, now)
    return f"Stamina {int(left)}/{contest.STAMINA}" + (f"  (full in {contest.clock(wait)})" if wait else "")


def trophy_text(pet):
    """"Local: 2 gold, 1 bronze"; one line for each level it has placed at."""
    lines = []
    for level, (name, *_) in enumerate(contest.LEVELS):
        won = [f"{pet.trophies[f'{level}:{p}']} {medal}" for p, medal in contest.PLACES.items()
               if f"{level}:{p}" in pet.trophies]
        if won:
            lines.append(f"{name}: {', '.join(won)}")
    return "\n".join(lines)


def card(parent):
    box = tk.Frame(parent, bg=PANEL, padx=12, pady=8, highlightthickness=1, highlightbackground=EDGE)
    box.pack(fill="x", pady=3, padx=(0, 6))
    return box


class Training:
    """Spend a fish's stamina to raise its stats."""

    def __init__(self, menu, parent):
        self.menu, self.app = menu, menu.app
        label(parent, f"A session costs {contest.TRAIN_COST} stamina, which comes back by itself (empty to full in "
              f"{contest.RECOVER // 3600} hours). Training and tournaments share it. A fish must be fed to train.",
              fg=DIM, anchor="w", justify="left", wraplength=850).pack(fill="x")
        area, self.canvas, self.body = scroller(parent)
        area.pack(fill="both", expand=True, pady=8)
        self.shown = None
        self.refresh()

    def refresh(self):
        game, now = self.app.game, time.time()
        pets = [p for p in game.own if p.stage != "baby"]
        state = tuple((id(p), p.name, tuple(p.stats.values()), stamina_text(p, now), form_text(game, p, now),
                       contest.why_not_train(game, p, now)) for p in pets)
        if state == self.shown:
            return
        self.shown = state
        clear(self.body)
        if not pets:
            label(self.body, "No fish old enough to train yet.", pady=20).pack()
        for pet in pets:
            why = contest.why_not_train(game, pet, now)
            box = card(self.body)
            label(box, f"{pet.name} {pet.sign}", font=BOLD, anchor="w").pack(fill="x")
            label(box, f"{stamina_text(pet, now)}    {form_text(game, pet, now)}" + (f"    ({why})" if why else ""),
                  fg=DIM, font=SMALL, anchor="w").pack(fill="x", pady=(0, 4))
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x")
            for stat in contest.STATS:
                button(row, f"Train {stat}  {pet.stats[stat]}", lambda p=pet, s=stat: self.train(p, s),
                       not why and pet.stats[stat] < contest.STAT_CAP).pack(side="left", padx=(0, 6))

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
            state = (self.level, tuple((id(p), p.name, p.rank, stamina_text(p, now), form_text(game, p, now),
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
        label(self.body, f"Gold {prizes[0]}, silver {prizes[1]}, bronze {prizes[2]} coins.  Entry: {cost} stamina.  "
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
            label(box, f"{form_text(game, pet, now)}    {stamina_text(pet, now)}", fg=DIM, font=SMALL,
                  anchor="w").pack(fill="x")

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


class Match:
    """Two bettas flaring at each other until one has had enough."""

    def __init__(self, app, result):
        self.app, self.result = app, result
        level = contest.LEVELS[result["level"]][0]
        self.win = mytank.box(app, f"{level} {result['round'].lower()}")
        self.win.configure(bg=BG)
        self.canvas = tk.Canvas(self.win, width=WIDTH, height=HEIGHT, bg="#1c4a72", highlightthickness=0)
        self.canvas.pack(padx=8, pady=8)
        self.row = tk.Frame(self.win, bg=BG)
        self.row.pack(pady=(0, 8))
        button(self.row, "Skip", self.skip, gold=False).pack()
        self.sides = [self.load(result["me"]), self.load(result["them"])]
        self.frame, self.done = 0, False
        self.end = APPROACH + EXCHANGE * len(result["steps"]) + LEAVE
        self.win.protocol("WM_DELETE_WINDOW", self.close)        # closed early: still say how it went
        self.win.bind("<Escape>", lambda e: self.close())
        mytank.centre(app, self.win)
        self.draw()
        self.win.after(FRAME_MS, self.tick)

    def alive(self):
        return bool(self.win.winfo_exists())

    def load(self, who):
        """(name, frames, mouth).  Shows the plain fish of its type while its colours are painted."""
        app = self.app
        pet = g.Pet(genes.type_of(who["genes"]), who["name"], genome=who["genes"])
        art = app.art_for(pet)
        meta = app.meta[art]["adult"]
        frames, _, mouth = load_frames(app.root, os.path.join(paths.art_dir(art), "adult"), meta["mouth"], 1.0,
                                       meta.get("flare"))
        return who["name"], frames, mouth

    def tick(self):
        if not self.alive() or self.done:       # skipped: leave the result on the canvas
            return
        if not self.app.hidden:
            self.frame += 1
            self.draw()
        if not self.done:
            self.win.after(FRAME_MS, self.tick)

    def skip(self):
        if not self.done:
            self.frame = self.end
            self.draw()

    def draw(self):
        c, steps = self.canvas, self.result["steps"]
        frame = min(self.frame, self.end)
        struck = max(0, min(len(steps), (frame - APPROACH) // EXCHANGE))     # exchanges that have landed
        nerve = steps[struck - 1][:2] if struck else (contest.NERVE, contest.NERVE)
        leaving = frame - APPROACH - EXCHANGE * len(steps)
        c.delete("all")
        for side, (name, frames, mouth) in enumerate(self.sides):
            way = 1 if side == 0 else -1
            image = frames["swim"][way][frame % 16]
            width = image.width()
            mouth_x = mouth[0] if way > 0 else width - mouth[0]
            x = WIDTH / 2 - way * 14 - mouth_x - way * 12 * max(0, APPROACH - frame)
            y = 165 - mouth[1]
            lost = leaving > 0 and nerve[side] <= 0
            if lost:                                        # it has had enough: turns and swims off
                way = -way
                image = frames["swim"][way][frame % 16]
                x += way * 16 * leaving
            elif struck and steps[struck - 1][2] != side and (frame - APPROACH) % EXCHANGE < 3:
                x += -way * 10 * (frame % 2 * 2 - 1)        # it flinches
            c.create_image(x, y, image=image, anchor="nw")
            if not lost and frame >= APPROACH and "flare" in frames:
                head, fx, fy = frames["flare"][way]
                c.create_image(x + fx, y + fy, image=head, anchor="nw")
            left = 14 if side == 0 else WIDTH - 214
            c.create_text(left if side == 0 else left + 200, 14, text=name, fill=CREAM, font=BOLD,
                          anchor="w" if side == 0 else "e")
            c.create_rectangle(left, 26, left + 200, 38, fill=EDGE, outline="")
            share = nerve[side] / contest.NERVE
            if share > 0:
                c.create_rectangle(left, 26, left + 200 * share, 38, outline="",
                                   fill=GOOD if share > .5 else LOW if share > .2 else BAD)
        c.create_text(WIDTH / 2, 32, text=self.result["round"], fill=GOLD, font=BOLD)
        if frame >= self.end and not self.done:
            self.finish()

    def outcome(self):
        """(how it went, the colour to say it in)"""
        result, place = self.result, self.result["place"]
        winner = self.sides[0 if result["won"] else 1][0]
        if not result["done"]:
            return f"{winner} wins!", CREAM
        if not place:
            return f"{winner} wins. No trophy this time.", CREAM
        medal = contest.PLACES[place]
        return f"{medal.title()} trophy!  +{result['prize']} coins", MEDALS[medal]

    def close(self):
        unseen = not self.done
        self.done = True
        self.win.destroy()
        if unseen:
            self.app.say(self.outcome()[0], 6)

    def finish(self):
        self.done = True
        result = self.result
        text, colour = self.outcome()
        self.canvas.create_text(WIDTH / 2, HEIGHT - 26, text=text, fill=colour, font=("Segoe UI", 15, "bold"))
        clear(self.row)
        if not result["done"]:
            button(self.row, "Next match", self.next).pack(side="left", padx=4)
        button(self.row, "Close", self.win.destroy, gold=result["done"]).pack(side="left", padx=4)

    def next(self):
        self.win.destroy()
        self.app.play_match()

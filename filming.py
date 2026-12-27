"""Filming the tank.  The studio notes where everything is while you play, then has film.py make the video of it in
a process of its own.  Also the Film page of the main window."""
import os
import shutil
import subprocess
import sys
import time
import tkinter as tk
import traceback

import film
import nest
import paths
import win
from paper import AMBER, BOLD, CARD, FONT, GOLD, HEART, INK, LINE, MINT, PAPER, SEA, SMALL, SOFT, button, card, label, scroller
from sprite import KEY, Sprite

FOLDER = os.path.join(paths.DATA, "films")
CAMERAS = (("follow", "Follow a fish"), ("still", "Stay still"), ("whole", "Whole tank"))
ZOOMS = (("wide", "Wide"), ("medium", "Medium"), ("close", "Close"))
SHAPES = tuple((k, k) for k in film.FRAMES) + (("own", "Own size"),)
LENGTHS = ((15, "15 s"), (30, "30 s"), (60, "60 s"), (0, "Until I stop"))
LONGEST = 300                              # seconds, for "until I stop"
KEEP = 5                                   # recordings; the videos made of them all stay
START = {"camera": "follow", "zoom": "medium", "shape": "9:16", "width": 1080, "height": 1920, "length": 30, "sound": True, "caption": False}
NEEDS = "Making videos takes a free program called ffmpeg. Install it once with this command, then restart the game:\nwinget install ffmpeg"


def clock(seconds):
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


class Studio:
    def __init__(self, app, log):
        self.app, self.log = app, log
        self.settings = {**START, **self.checked(film.read(os.path.join(FOLDER, "settings.json"), {}))}
        self.pet = None                    # the fish to follow
        self.state = "idle"                # "recording", then "saving" its pictures
        self.jobs, self.job, self.making = [], None, None      # videos still to make; the one being made, and its process
        self.panel = self.finder = None
        self.serial = 0

    @staticmethod
    def checked(saved):
        """Only what makes sense, of settings from a file."""
        allowed = {"camera": dict(CAMERAS), "zoom": dict(ZOOMS), "shape": dict(SHAPES), "length": dict(LENGTHS), "sound": (True, False),
                   "caption": (True, False)}
        good = {k: v for k, v in saved.items() if k in allowed and isinstance(v, (str, int)) and v in allowed[k]} if isinstance(saved, dict) else {}
        for k in ("width", "height"):
            if isinstance(saved, dict) and film.side(saved.get(k, "")):
                good[k] = film.side(saved[k])
        return good

    def set(self, **changed):
        self.settings.update(changed)
        os.makedirs(FOLDER, exist_ok=True)
        try:
            film.write(os.path.join(FOLDER, "settings.json"), self.settings)
        except OSError:
            self.log("film: " + traceback.format_exc())

    @property
    def size(self):
        s = self.settings
        return film.FRAMES.get(s["shape"]) or (s["width"], s["height"])

    @property
    def area(self):
        return self.app.left, self.app.top, self.app.right, self.app.bottom

    def star(self):
        """The swimming fish the camera follows: the one you picked, or else the first."""
        return next((f for f in self.app.fishes if f.pet is self.pet), None) or next(iter(self.app.fishes), None)

    def why_not(self):
        """What keeps you from filming now, or ""."""
        if not film.ffmpeg():
            return NEEDS
        if self.state != "idle" or self.finder:
            return "You are filming already."
        if self.app.hidden:
            return "Show the tank first."
        if self.settings["camera"] == "follow" and not self.star():
            return "There is no fish in the tank to follow."
        return ""

    # -------------------------------------------------------- recording
    def begin(self):
        """The button on the Film page.  A camera that stays still wants its place first."""
        why = self.why_not()
        if why:
            self.app.say(why, 6)
            return
        self.close_menu()
        if self.settings["camera"] == "still":
            self.finder = Finder(self)
        else:
            self.record()

    def film_fish(self, pet):
        """From its right-click menu: this one, with the settings as they are."""
        self.pet = pet
        self.set(camera="follow")
        self.begin()

    def close_menu(self):
        menu = self.app.game_menu
        if menu and menu.alive():
            menu.win.destroy()

    def record(self, centre=None):
        app = self.app
        if self.settings["camera"] == "follow" and not self.star():      # it left while you were busy
            return
        self.folder = os.path.join(FOLDER, time.strftime("%Y%m%d-%H%M%S"))
        try:
            os.makedirs(self.folder)
            source = app.wallpaper_file()
            if source and os.path.exists(source):
                shutil.copyfile(source, os.path.join(self.folder, "wallpaper"))
        except OSError:
            self.log("film: " + traceback.format_exc())
            shutil.rmtree(self.folder, ignore_errors=True)
            app.say("I couldn't start filming: see error.log.", 5)
            return
        self.centre = centre or ((app.left + app.right) / 2, (app.top + app.bottom) / 2)
        self.wanted = dict(self.settings)
        self.frames, self.times, self.sounds, self.cast = [], [], [], {}
        self.pictures = []                 # the images themselves: holding on to them keeps them alive
        self.numbers = {}                  # id of an image -> its place in there
        self.length, self.before = 0.0, None
        self.hero = self.key(self.star().sprite, "f") if self.settings["camera"] == "follow" else None
        self.state = "recording"
        self.panel = Panel(self)

    def key(self, sprite, kind):
        """The same name for the same thing for as long as it is there."""
        if not hasattr(sprite, "film_key"):
            self.serial += 1
            sprite.film_key = f"{kind}{self.serial}"
        return sprite.film_key

    def number(self, image):
        n = self.numbers.get(id(image))
        if n is None:
            n = self.numbers[id(image)] = len(self.pictures)
            self.pictures.append(image)
        return n

    def look(self):
        """What is on show now, from the back to the front: [key, picture, middle x, middle y]."""
        app, out = self.app, []

        def put(s, kind="s"):
            if s.place and s.y > app.top - 400:                       # not a bubble that is put away
                out.append([self.key(s, kind), self.number(s.image), round(s.x, 2), round(s.y, 2)])

        def swim(fish):
            put(fish.sprite, "f")
            s, flare = fish.sprite, fish.flare_drawn
            if flare and s.place:                                     # its open gills lie over it
                image, x, y = flare
                left = (max(s.size[0], s.text_width) - s.size[0]) // 2
                out.append([s.film_key + "+", self.number(image), round(s.x + x - left + (image.width() - s.size[0]) / 2, 2),
                            round(s.y + y - s.head + (image.height() - s.size[1]) / 2, 2)])

        for d in app.standing():
            for fish in app.fishes:
                if fish.cover is d:
                    swim(fish)
            put(d)
        for s in [*app.helpers.values(), *app.hostile.sprites()]:
            put(s)
        if app.nest:
            x0, y0 = app.nest.x - nest.WIDTH / 2, app.top
            for i, (x, y, image) in enumerate(app.nest.placed):
                out.append([f"n{i}", self.number(image), round(x0 + x, 2), round(y0 + y, 2)])
            if app.nest.eggs:
                kind = "eyed" if app.nest.progress > .75 else "egg"
                out += [[f"e{i}", kind, round(x0 + x, 2), round(y0 + y, 2)] for i, (x, y) in enumerate(app.nest.egg_spots())]
        for s in app.bubbles.sprites:
            put(s, "b")
        for s in [*app.lights(True), *app.pellets, *app.coins, *app.surprises.sprites(), *app.effects]:
            put(s)
        standing = app.standing()
        for s in app.invasion.under():
            put(s)
        for fish in app.fishes:
            if fish.cover not in standing:
                swim(fish)
            self.cast.setdefault(self.key(fish.sprite, "f"), [fish.pet.name, fish.pet.type_name])
        if app.invasion.fish:
            swim(app.invasion.fish)
        for s in app.invasion.bars:
            put(s)
        for s in app.lights(False):
            put(s)
        return out

    def note(self):
        """Once a tick, after everything has moved, while the tank is on show."""
        if self.state != "recording":
            return
        now = time.perf_counter()
        if self.before is not None:
            self.length += min(now - self.before, .25)               # the film stands still while the tank is hidden
        self.before = now
        self.times.append(round(self.length, 4))
        self.frames.append(self.look())
        self.panel.show(self.length)
        if self.length >= (self.wanted["length"] or LONGEST):
            self.stop()

    def hear(self, name):
        if self.state == "recording":
            self.sounds.append([round(self.length, 3), name])

    def stop(self):
        """Enough: keep it, and make the video."""
        if self.state != "recording":
            return
        self.end_panel()
        if self.length < 1:
            self.discard()
            self.app.say("That was too short for a video.", 4)
            return
        self.state, self.saved = "saving", 0
        self.app.say("Cut! Your video is being made.", 4)

    def discard(self):
        """Never mind."""
        if self.finder:
            self.finder.close()
        if self.state != "idle":
            self.end_panel()
            shutil.rmtree(self.folder, ignore_errors=True)
            self.forget()

    def end_panel(self):
        if self.panel:
            self.panel.close()
            self.panel = None

    def forget(self):
        self.state, self.frames, self.pictures, self.numbers = "idle", [], [], {}

    def save_some(self):
        """A few pictures at a time, so that nothing stutters."""
        until = time.perf_counter() + .008
        while self.saved < len(self.pictures) and time.perf_counter() < until:
            self.pictures[self.saved].write(os.path.join(self.folder, f"{self.saved}.png"), format="png")
            self.saved += 1
        if self.saved < len(self.pictures):
            return
        app, w = self.app, self.wanted
        film.write(os.path.join(self.folder, "take.json"), {
            "screen": [app.root.winfo_screenwidth(), app.root.winfo_screenheight()], "area": self.area,
            "times": self.times, "frames": self.frames, "sounds": self.sounds})
        film.write(os.path.join(self.folder, "info.json"), {"when": time.time(), "length": round(self.length, 1), "fish": self.cast, "star": self.hero,
                                                            "centre": self.centre})
        folder = self.folder
        self.forget()
        self.order(folder, w)
        for old in self.takes()[KEEP:]:
            if not any(os.path.dirname(j) == old[0] for j in [*self.jobs, self.job] if j):
                shutil.rmtree(old[0], ignore_errors=True)

    # -------------------------------------------------------- videos
    def takes(self):
        """The recordings, newest first: [(folder, info)]."""
        out = []
        for name in sorted(os.listdir(FOLDER), reverse=True) if os.path.isdir(FOLDER) else []:
            info = film.read(os.path.join(FOLDER, name, "info.json"))
            if info:
                out.append((os.path.join(FOLDER, name), info))
        return out

    def order(self, folder, settings=None):
        """Have a video made of a recording, with these settings or those on the page."""
        s, info = settings or self.settings, film.read(os.path.join(folder, "info.json"), {})
        if any(folder == os.path.dirname(j) for j in [*self.jobs, self.job] if j):
            return
        size = film.FRAMES.get(s["shape"]) or (s["width"], s["height"])
        camera, star = s["camera"], info["star"]
        if settings is None and self.pet:                            # somebody else in the same recording?
            star = next((k for k, (name, _) in info["fish"].items() if name == self.pet.name), star)
        star = star or next(iter(info["fish"]), None)
        if camera == "follow" and not star:
            camera = "whole"
        who = info["fish"][star][0] if camera == "follow" else None
        about = f"{size[0]} x {size[1]}, " + (f"following {who}" if who else "whole tank" if camera == "whole" else "camera still")
        stem = os.path.join(win.pictures_folder(), "Betta Tank", time.strftime("Betta Tank film %Y-%m-%d %H-%M-%S"))
        path, n = stem + ".mp4", 2
        while os.path.exists(path):
            path, n = f"{stem} ({n}).mp4", n + 1
        job = os.path.join(folder, "job.json")
        film.write(job, {"camera": camera, "fish": star, "zoom": s["zoom"], "centre": info["centre"], "size": size, "sound": s["sound"],
                         "caption": info["fish"][star] if who and s["caption"] else None, "about": about, "out": path,
                         "items": os.path.join(paths.BUNDLE, "sprites", "items")})
        self.jobs.append(job)
        self.next_job()

    def next_job(self):
        if self.making or not self.jobs:
            return
        self.job = self.jobs.pop(0)
        maker = ["--film"] if paths.FROZEN else [os.path.join(paths.BUNDLE, "film.py")]
        try:
            with open(os.path.join(paths.DATA, "error.log"), "a", encoding="utf-8") as errors:
                self.making = subprocess.Popen([sys.executable, *maker, self.job], stdout=subprocess.DEVNULL, stderr=errors,
                                               creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS)
        except OSError:
            self.log("film: " + traceback.format_exc())
            self.job = None
            self.app.say("I couldn't make the video: see error.log.", 5)

    def progress(self):
        """How far the video being made is, from 0 to 1."""
        return film.read(os.path.join(os.path.dirname(self.job), "progress.json"), 0) if self.job else 0

    def work(self):
        """Once a tick, also while the tank is hidden."""
        if self.state == "recording" and self.app.hidden:
            self.before = None
        if self.state == "saving":
            try:
                self.save_some()
            except (OSError, tk.TclError):
                self.log("film: " + traceback.format_exc())
                self.discard()
                self.app.say("I couldn't save that film: see error.log.", 5)
        if self.making and self.making.poll() is not None:
            failed, job = self.making.returncode, film.read(self.job, {})
            self.making = self.job = None
            if failed or not os.path.exists(job.get("out", "")):
                self.app.say("I couldn't make the video: see error.log.", 6)
            else:
                self.app.say("Your video is ready!\n(Open menu > Film)", 6)
            self.next_job()
            self.app.refresh_my_fish()

    def remove(self, folder):
        """Throw a recording away; the videos made of it stay."""
        if not any(folder == os.path.dirname(j) for j in [*self.jobs, self.job] if j):
            shutil.rmtree(folder, ignore_errors=True)
            self.app.refresh_my_fish()

    def quit(self):
        """What was being recorded is lost; a video being made is finished without us."""
        self.discard()


class Floating:
    """A small window of ours over the tank, that is not in the film."""

    def __init__(self, studio):
        self.studio, app = studio, studio.app
        self.win = tk.Toplevel(app.root)
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        app.dialogs.append(self.win)                 # stays above the fish, and hides with the tank

    def appear(self):
        if not Sprite.hidden:
            self.win.deiconify()

    def close(self):
        if self.win.winfo_exists():
            self.win.destroy()


class Panel(Floating):
    """While filming: how long already, and the way to stop.  For a camera that stays still, also what it sees."""

    def __init__(self, studio):
        super().__init__(studio)
        app, self.shown = studio.app, None
        self.win.configure(bg=GOLD)
        row = tk.Frame(self.win, bg=PAPER, padx=10, pady=6)
        row.pack(padx=2, pady=2)
        self.dot = label(row, "\u25cf", fg=HEART, font=("Segoe UI", -18))
        self.dot.pack(side="left")
        self.text = label(row, "", font=BOLD, width=11, anchor="w")
        self.text.pack(side="left", padx=(2, 8))
        button(row, "Stop", studio.stop).pack(side="left")
        button(row, "Discard", studio.discard, gold=False).pack(side="left", padx=(4, 0))
        self.win.update_idletasks()
        self.win.geometry("+%d+%d" % (app.right - self.win.winfo_reqwidth() - 16, app.top + 16))
        self.frame = Outline(studio, studio.centre, HEART) if studio.settings["camera"] == "still" else None
        self.show(0)
        self.appear()

    def show(self, seconds):
        if int(seconds * 2) == self.shown or not self.win.winfo_exists():
            return
        self.shown = int(seconds * 2)
        whole = self.studio.wanted["length"]
        self.text.config(text=clock(seconds) + (f" / {clock(whole)}" if whole else ""))
        self.dot.config(fg=PAPER if self.shown % 2 else HEART)

    def close(self):
        if self.frame:
            self.frame.close()
        super().close()


class Outline(Floating):
    """The edge of what a camera sees.  Clicks inside it go through."""
    EDGE = 3

    def __init__(self, studio, centre, colour):
        super().__init__(studio)
        self.size = film.view_size(studio.area, studio.size, studio.settings["zoom"])
        self.win.configure(bg=KEY)
        self.win.attributes("-transparentcolor", KEY)
        w, h = map(round, self.size)
        self.box = tk.Canvas(self.win, width=w, height=h, bg=KEY, highlightthickness=0, bd=0)
        self.box.pack()
        self.box.create_rectangle(1, 1, w - 2, h - 2, outline=colour, width=self.EDGE, tags="edge")
        self.move(*centre)
        self.appear()

    def move(self, x, y):
        """Its middle, as near to there as keeps it in the tank."""
        area, (w, h) = self.studio.area, self.size
        self.centre = min(max(x, area[0] + w / 2), area[2] - w / 2), min(max(y, area[1] + h / 2), area[3] - h / 2)
        self.win.geometry("+%d+%d" % (self.centre[0] - w / 2, self.centre[1] - h / 2))


class Finder(Outline):
    """Where should the camera stand?  A frame to drag about, then start."""

    def __init__(self, studio):
        app = studio.app
        super().__init__(studio, ((app.left + app.right) / 2, app.bottom), GOLD)
        bar = tk.Frame(self.win, bg=PAPER, padx=8, pady=6, cursor="fleur")
        words = label(bar, "Drag me", font=BOLD, cursor="fleur")
        words.pack()
        row = tk.Frame(bar, bg=PAPER)
        row.pack(pady=(4, 0))
        button(row, "Film", self.start).pack(side="left")
        button(row, "Cancel", self.close, gold=False).pack(side="left", padx=(4, 0))
        self.box.create_window(self.size[0] / 2, 10, window=bar, anchor="n")
        for w in (bar, words, self.box):
            w.bind("<Button-1>", self.grab)
            w.bind("<B1-Motion>", self.drag)

    def grab(self, event):
        self.held = event.x_root - self.centre[0], event.y_root - self.centre[1]

    def drag(self, event):
        self.move(event.x_root - self.held[0], event.y_root - self.held[1])

    def start(self):
        self.close()
        if not self.studio.app.hidden:
            self.studio.record(self.centre)

    def close(self):
        self.studio.finder = None
        super().close()


class Film:
    """The page in the main window: what to film and how, and what you filmed."""

    def __init__(self, menu, parent):
        self.menu, self.app, self.studio = menu, menu.app, menu.app.studio
        s, self.vars, self.drawn, self.pics = self.studio.settings, {}, None, {}
        label(parent, "It records the tank only: no windows, icons or messages.", fg=SOFT, font=SMALL, anchor="w").pack(fill="x", pady=(0, 8))
        self.box = tk.Frame(parent, bg=PAPER)
        self.box.pack(fill="x")
        self.row("Camera", "camera", CAMERAS)
        if s["camera"] == "follow":
            self.fish_row()
        if s["camera"] != "whole":
            self.row("Zoom", "zoom", ZOOMS)
        self.row("Frame", "shape", SHAPES)
        if s["shape"] == "own":
            self.own_size()
        self.row("Length", "length", LENGTHS)
        for key, text in (("sound", "Game sounds"), *([("caption", "Write the fish's name in the video")] if s["camera"] == "follow" else [])):
            var = self.vars[key] = tk.BooleanVar(menu.win, value=s[key])
            menu.check(self.box, text, var, lambda k=key, v=var: self.studio.set(**{k: v.get()})).pack(fill="x", pady=(2, 0))
        self.start = button(parent, "Place the camera..." if s["camera"] == "still" else "Start filming", self.go)
        self.start.pack(fill="x", side="bottom")
        self.why = label(parent, "", fg=AMBER, font=SMALL, justify="left", anchor="w", wraplength=440)
        self.why.pack(fill="x", side="bottom", pady=(0, 6))
        menu.heading(menu.right, "Your films", f"Your last {KEEP} recordings. You can make another video of each, with the settings on the left.")
        button(menu.right, "Open the folder with your videos", self.open_folder, gold=False).pack(side="bottom", anchor="w", pady=(8, 0))
        area, self.canvas, self.list = scroller(menu.right)
        area.pack(fill="both", expand=True)
        self.refresh()

    def row(self, title, key, options):
        line = tk.Frame(self.box, bg=PAPER)
        line.pack(fill="x", pady=(0, 10))
        label(line, title, font=BOLD, width=8, anchor="w").pack(side="left")
        var = self.vars[key] = (tk.IntVar if key == "length" else tk.StringVar)(self.menu.win, value=self.studio.settings[key])
        self.menu.choices(line, options, var, lambda v: self.studio.set(**{key: v}))

    def fish_row(self):
        line = tk.Frame(self.box, bg=PAPER)
        line.pack(fill="x", pady=(0, 10))
        label(line, "Fish", font=BOLD, width=8, anchor="w").pack(side="left")
        star = self.studio.star()
        swimming = {f"{f.pet.name} {f.pet.sign}  -  {f.pet.type_name}": f.pet for f in self.app.fishes}
        if not swimming:
            label(line, "Nobody is in the tank.", fg=SOFT).pack(side="left")
            return
        now = next(text for text, pet in swimming.items() if pet is star.pet or pet.name == star.pet.name)
        choice = tk.OptionMenu(line, tk.StringVar(self.menu.win, value=now), *swimming, command=lambda text: self.pick(swimming[text], choice, text))
        choice.config(text=now, textvariable="", width=30, relief="flat", bg=CARD, fg=INK, activebackground=MINT, activeforeground=INK,
                      highlightthickness=1, highlightbackground=LINE)
        choice.pack(side="left")

    def pick(self, pet, choice, text):
        self.studio.pet = pet
        choice.config(text=text)

    def own_size(self):
        line = tk.Frame(self.box, bg=PAPER)
        line.pack(fill="x", pady=(0, 10))
        label(line, "", width=8, font=BOLD).pack(side="left")
        for key, after in (("width", "x"), ("height", "pixels")):
            var = self.vars[key] = tk.StringVar(self.menu.win, value=str(self.studio.settings[key]))
            entry = tk.Entry(line, textvariable=var, width=6, font=FONT, bg=CARD, fg=INK, relief="flat", highlightthickness=1,
                             highlightbackground=LINE, highlightcolor=SEA, justify="center")
            entry.pack(side="left", ipady=3)
            entry.bind("<FocusOut>", lambda e: self.take_size())
            entry.bind("<Return>", lambda e: self.take_size())
            label(line, after, fg=SOFT).pack(side="left", padx=6)

    def take_size(self):
        """What was typed, made to fit."""
        for key in ("width", "height"):
            if key in self.vars:
                self.studio.set(**{key: film.side(self.vars[key].get()) or self.studio.settings[key]})
                self.vars[key].set(str(self.studio.settings[key]))

    def go(self):
        self.take_size()
        self.studio.begin()

    def again(self, folder):
        self.take_size()
        self.studio.order(folder)
        self.refresh()

    def open_folder(self):
        folder = os.path.join(win.pictures_folder(), "Betta Tank")
        os.makedirs(folder, exist_ok=True)
        os.startfile(folder)

    def refresh(self):
        studio = self.studio
        why = studio.why_not()
        if (self.why["text"], self.start["state"]) != (why, "disabled" if why else "normal"):
            self.why.config(text=why)
            self.start.config(state="disabled" if why else "normal")
        takes = studio.takes()
        busy = {os.path.dirname(j) for j in [*studio.jobs, studio.job] if j}
        sig = [(folder, info.get("video"), info.get("about"), folder in busy) for folder, info in takes], studio.state
        if sig != self.drawn:
            self.drawn = sig
            self.fill(takes, busy)
        if studio.job:
            self.doing.config(text=f"Making the video... {studio.progress():.0%}")

    def fill(self, takes, busy):
        for w in self.list.winfo_children():
            w.destroy()
        self.pics, self.doing = {}, label(self.list)
        if self.studio.state == "saving":
            label(self.list, "Saving what you filmed...", fg=SEA, font=BOLD, anchor="w").pack(fill="x", pady=4)
        if not takes and self.studio.state == "idle":
            label(self.list, "Nothing yet. Pick a fish and start!", fg=SOFT, anchor="w").pack(fill="x", pady=4)
        for folder, info in takes:
            slip = card(self.list)
            slip.outer.pack(fill="x", pady=(0, 6))
            try:
                self.pics[folder] = tk.PhotoImage(master=self.menu.win, file=os.path.join(folder, "thumb.png"))
            except tk.TclError:                                      # no video yet
                self.pics[folder] = tk.PhotoImage(master=self.menu.win, width=60, height=84)
            holder = tk.Frame(slip, bg=slip["bg"], width=112, height=84)
            holder.pack(side="left", padx=(0, 12))
            holder.pack_propagate(False)
            tk.Label(holder, image=self.pics[folder], bg=slip["bg"], bd=0).pack(expand=True)
            text = tk.Frame(slip, bg=slip["bg"])
            text.pack(side="left", fill="both", expand=True)
            when = time.localtime(info["when"])
            label(text, f"{when.tm_mday} {time.strftime('%b, %H:%M', when)}  -  {clock(info['length'])}", font=BOLD, anchor="w").pack(fill="x")
            row = tk.Frame(text, bg=slip["bg"])
            row.pack(side="bottom", fill="x")
            about = info.get("about", "No video yet")
            if folder in busy:
                line = label(text, "Waiting for its turn...", fg=SEA, font=SMALL, anchor="w")
                if self.studio.job and folder == os.path.dirname(self.studio.job):
                    self.doing = line
                line.pack(fill="x")
                continue
            there = os.path.exists(info.get("video", ""))
            label(text, about if there or "video" not in info else "The video is not there any more", fg=SOFT, font=SMALL, anchor="w").pack(fill="x")
            if there:
                button(row, "Watch", lambda v=info["video"]: os.startfile(v)).pack(side="left", padx=(0, 4))
            button(row, "New video", lambda f=folder: self.again(f), bool(film.ffmpeg()), gold=False).pack(side="left", padx=(0, 4))
            button(row, "Remove", lambda f=folder: self.studio.remove(f), gold=False).pack(side="left")

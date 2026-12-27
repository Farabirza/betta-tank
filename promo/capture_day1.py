"""Record the Day 1 clip from the running game: python promo/capture_day1.py

Uses a throwaway save, a plain mock-editor backdrop, and grabs one screen
region frame by frame with the game's clock stepped by hand.
"""
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["BETTA_DATA"] = tempfile.mkdtemp(prefix="betta_clip_")      # never the real tank
sys.path.insert(0, os.path.dirname(HERE))

import tkinter as tk
from PIL import Image, ImageDraw, ImageFont, ImageGrab, ImageTk

import betta_tank as bt
import game as g
import genes
import win

X, Y, W, H = 200, 100, 432, 768          # screen region; scaled 2.5x to 1080x1920
FPS, SECONDS = 25, 11                    # 25 fps = the game's own 40 ms tick
OUT = os.path.join(HERE, "out", "day1.mp4")
assert bt.SAVE.startswith(os.environ["BETTA_DATA"])


class SilentShell:                       # no second tray icon or hotkey
    def __init__(self, *a):
        import queue, threading
        self.events = queue.Queue()
        self.ready = threading.Event()
        self.ready.set()

    def __getattr__(self, name):
        return lambda *a, **k: None


def backdrop():
    """A mock code editor, so it reads as a desktop with nothing private on it."""
    font = lambda name, size: ImageFont.truetype("C:/Windows/Fonts/" + name, size)
    im = Image.new("RGB", (W, H), "#1e1e2a")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 34), fill="#14141c")
    d.text((14, 8), "main.py - Editor", "#8a8aa0", font("segoeui.ttf", 14))
    d.text((W - 90, 6), "\u2013   \u25a1   \u00d7", "#8a8aa0", font("segoeui.ttf", 16))
    rng = random.Random(4)
    for n, y in enumerate(range(235, H - 60, 24), 1):
        d.text((14, y), f"{n:>2}", "#4a4a60", font("consola.ttf", 13))
        x = 50 + 24 * rng.choice((0, 0, 1, 1, 2))
        for _ in range(rng.choice((0, 1, 2, 3, 3))):
            w = rng.randint(30, 110)
            d.rounded_rectangle((x, y + 4, x + w, y + 12), 4, fill=rng.choice(("#3d4466", "#4b3d60", "#345055")))
            x += w + 10
    d.rectangle((0, H - 46, W, H), fill="#111118")
    for i, colour in enumerate(("#4c8bf5", "#f5b94c", "#5ac177", "#c96bd6", "#e06c75")):
        d.rounded_rectangle((96 + i * 50, H - 37, 124 + i * 50, H - 9), 6, fill=colour)
    big = font("segoeuib.ttf", 34)
    for i, line in enumerate(("Day 1 of turning", "a betta fish into", "a desktop pet")):
        d.text((W / 2, 110 + i * 42), line, "white", big, anchor="mm", stroke_width=3, stroke_fill="#000000")
    return im


def main():
    random.seed(7)
    win.dpi_aware()
    win.work_area = lambda: (X, Y + 230, X + W, Y + H - 46)          # where the fish may swim
    win.Shell = SilentShell
    bt.App.say = lambda *a, **k: None
    real_time = time.time
    clock = [real_time()]
    time.time = lambda: clock[0]

    root = tk.Tk()
    root.withdraw()
    back = tk.Toplevel(root)
    back.overrideredirect(True)
    back.geometry(f"{W}x{H}+{X}+{Y}")
    back.attributes("-topmost", True)
    picture = ImageTk.PhotoImage(backdrop())
    tk.Label(back, image=picture, bd=0).pack()

    root.after = lambda *a, **k: None                                # we drive the loop ourselves
    app = bt.App(root)
    game = app.game
    del game.fish[1:]
    pet = game.fish[0]
    pet.genome = genes.LEGACY["blue"]
    pet.kind, pet.name, pet.xp, pet.hunger, pet.sick, pet.shown = "halfmoon", "Blue", 60, float(g.HUNGRY), False, True
    game.show_names = game.hostile = game.surprises = game.sound = False
    game.food = {}
    app.sync_fish()

    app.art_for(pet)                                                 # paint the royal blue one first
    deadline = real_time() + 120
    while app.painting and real_time() < deadline:
        time.sleep(0.2)
        app.check_painting()
    assert app.load_meta(pet.painted), "the fish was not painted"
    app.sync_fish()

    fish = app.fishes[0]
    fish.sprite.move(X + 120, Y + 560)

    def front():
        back.lift()
        app.raise_all()
        for coin in app.coins:                       # or it hides behind the fish it fell from
            coin.win.lift()

    encoder = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-vf", "scale=1296:2304:flags=neighbor,scale=1080:1920:flags=lanczos", "-c:v", "libx264", "-crf", "17",
         "-pix_fmt", "yuv420p", OUT], stdin=subprocess.PIPE)

    drops = {int(t * FPS) + i * 4: x + (i - 1) * 22 for t, x in ((1.8, 290), (4.0, 100), (6.3, 280)) for i in range(3)}
    due = real_time()
    for frame in range(SECONDS * FPS):
        pet.hunger = float(g.HUNGRY)                                 # still hungry for the next burst
        if frame in drops:
            app.drop(X + drops[frame], Y + 330)
        if frame == int(8.8 * FPS):
            app.drop_coin(fish, "bronze")
        clock[0] += 1 / FPS
        app.loop()
        root.update()                                                # apply moves before raising
        front()
        root.update()
        shot = ImageGrab.grab((X, Y, X + W, Y + H), include_layered_windows=True, all_screens=True)
        encoder.stdin.write(shot.convert("RGB").tobytes())
        due += 1 / FPS
        time.sleep(max(0, due - real_time()))
    encoder.stdin.close()
    encoder.wait()
    shutil.rmtree(os.environ["BETTA_DATA"], ignore_errors=True)
    print("pellets left:", len(app.pellets), "->", OUT)
    root.destroy()


if __name__ == "__main__":
    main()

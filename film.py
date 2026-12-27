"""Draws the video of a recording: the camera's path, every picture of the film, and its sounds.

Runs in a process of its own (python film.py <job.json>), so that the tank keeps swimming.  A recording is a
folder: take.json (where everything was, tick by tick), info.json (what the menu shows of it), wallpaper, and the
pictures that were on show, 0.png and up.  Needs Pillow, numpy and ffmpeg.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import wave

FPS = 60
FRAMES = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
SMALLEST, LARGEST = 240, 3840              # sides of a frame of your own
ZOOMS = {"wide": 1.0, "medium": .62, "close": .38}      # how much of the largest view that fits in the tank
JUMP = 60                                  # further than this between two ticks is a new place, not a movement
GLIDE = .55                                # seconds the camera takes to follow
RATE = 44100
MOST = 90_000_000                          # pixels of an enlarged wallpaper to keep ready


def side(text):
    """A width or height somebody typed, made to fit: whole, even and not absurd.  None if it is no number."""
    try:
        return min(max(int(float(text)), SMALLEST), LARGEST) // 2 * 2
    except (ValueError, OverflowError):
        return None


def view_size(area, size, zoom):
    """How much of the tank a frame of this shape shows."""
    wide, high = area[2] - area[0], area[3] - area[1]
    shape = size[0] / size[1]
    w = min(wide, high * shape) * ZOOMS[zoom]
    return w, w / shape


def cover(Image, path, width, height):
    """The wallpaper filling a screen of this size, as Windows shows it; plain water if there is none."""
    try:
        image = Image.open(path).convert("RGB")
        scale = max(width / image.width, height / image.height)
        image = image.resize((max(width, round(image.width * scale)), max(height, round(image.height * scale))))
        left, top = (image.width - width) // 2, (image.height - height) // 2
        return image.crop((left, top, left + width, top + height))
    except (OSError, ValueError, TypeError, AttributeError):
        water = Image.new("RGB", (1, 2))
        water.putpixel((0, 0), (36, 128, 178))
        water.putpixel((0, 1), (10, 40, 86))
        return water.resize((width, height), Image.BILINEAR)


# ------------------------------------------------------------ the camera
def smooth(np, values, sigma):
    """Without jolts, and without lagging behind: it knows what comes next."""
    reach = max(1, int(sigma * 3))
    bell = np.exp(-.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    return np.convolve(np.pad(values, reach, mode="edge"), bell / bell.sum(), mode="valid")


def follow(np, times, xs, ys, at, view, area):
    """The middle of the picture at each of the moments `at`, for a fish that was at xs, ys."""
    out = []
    for places, size, low, high, lead in ((xs, view[0], area[0], area[2], .16), (ys, view[1], area[1], area[3], 0)):
        low, high = low + size / 2, max(low + size / 2, high - size / 2)
        fish = np.interp(at, times, places)
        speed = np.gradient(smooth(np, fish, .35 * FPS)) * FPS if len(fish) > 1 else fish * 0
        goal = np.clip(fish + lead * size * np.tanh(speed / 120), low, high)       # more room where it is heading
        path = smooth(np, goal, GLIDE * FPS)
        path = np.clip(path, fish - .36 * size, fish + .36 * size)                 # a dash must not take it out of the picture
        out.append(np.clip(smooth(np, np.clip(path, low, high), .1 * FPS), low, high))
    return out


# ------------------------------------------------------------ the recording
def steady(frames):
    """Bubbles only move every other tick; put them halfway in between."""
    at = [{e[0]: e for e in frame} for frame in frames]
    for before, now, after in zip(at, at[1:], at[2:]):
        for key, entry in now.items():
            if key.startswith("b") and key in before and key in after:
                old, new = before[key], after[key]
                if entry[2:] == old[2:] != new[2:] and abs(new[3] - old[3]) < JUMP:
                    entry[2], entry[3] = (old[2] + new[2]) / 2, (old[3] + new[3]) / 2


def between(now, after, part):
    """Where everything is, `part` of the way from one tick to the next."""
    then = {e[0]: e for e in after}
    for key, picture, x, y in now:
        to = then.get(key)
        if to and abs(to[2] - x) < JUMP and abs(to[3] - y) < JUMP:
            x, y = x + (to[2] - x) * part, y + (to[3] - y) * part
        yield picture, x, y


def egg(Image, eyes):
    """As the nest draws them; they are no picture of their own."""
    from PIL import ImageDraw
    image = Image.new("RGBA", (7, 9), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((0, 0, 6, 8), fill="#f6ecd2", outline="#b9a878")
    if eyes:
        draw.point([(2, 3), (4, 3)], fill="#3a2c3c")
    return image


class Artist:
    """Paints the tank as seen by a camera, at any size."""

    def __init__(self, folder, take, scale):
        from PIL import Image
        self.Image, self.folder, self.scale, self.scaled = Image, folder, scale, {}
        self.left, self.top, self.right, self.bottom = take["area"]
        width, height = take["screen"]
        self.ready = min(scale, math.sqrt(MOST / (width * height)))        # a huge one is enlarged as needed instead
        size = round(width * self.ready), round(height * self.ready)
        self.water = cover(Image, os.path.join(folder, "wallpaper"), *size)

    def picture(self, n):
        if n not in self.scaled:
            image = egg(self.Image, n == "eyed") if isinstance(n, str) else self.Image.open(os.path.join(self.folder, f"{n}.png")).convert("RGBA")
            size = max(1, round(image.width * self.scale)), max(1, round(image.height * self.scale))
            if self.scale > 1:                                             # crisp pixels, all of one size
                k = math.ceil(self.scale)
                image = image.resize((image.width * k, image.height * k), self.Image.NEAREST)
            self.scaled[n] = image.resize(size, self.Image.BOX if self.scale > 1 else self.Image.LANCZOS)
        return self.scaled[n]

    def draw(self, entries, x, y, size):
        """What is seen from the corner x, y of the tank on."""
        s, left, top = self.scale, round(x * self.scale), round(y * self.scale)
        if self.ready == s:
            seen = self.water.crop((left, top, left + size[0], top + size[1]))
        else:
            k = self.ready / s
            box = [min(max(v, 0), end) for v, end in zip((left * k, top * k, (left + size[0]) * k, (top + size[1]) * k), self.water.size * 2)]
            seen = self.water.resize(size, self.Image.BICUBIC, box=box)
        for n, cx, cy in entries:
            art = self.picture(n)
            px, py = round(cx * s - art.width / 2) - left, round(cy * s - art.height / 2) - top
            if -art.width < px < size[0] and -art.height < py < size[1]:
                seen.paste(art, (px, py), art)
        return seen


def caption(size, name, kind):
    """The fish's name, for near the bottom: high enough for what the video apps write there."""
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    def font(file, big):
        try:
            return ImageFont.truetype(os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", file), max(10, round(big)))
        except OSError:
            return ImageFont.load_default(max(10, round(big)))

    unit = min(size) / 1080
    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    y = size[1] * (.76 if size[1] > size[0] else .84)
    lines = (name, font("segoeprb.ttf", 74 * unit), y), (kind, font("segoeuib.ttf", 34 * unit), y + 74 * unit)
    for ink, dx in (((8, 22, 38, 235), 3 * unit), ((255, 246, 222, 255), 0)):
        draw = ImageDraw.Draw(layer)
        for text, face, at in lines:
            draw.text((size[0] / 2 + dx, at + dx), text, font=face, fill=ink, anchor="mm", stroke_width=round(2 * unit) if dx else 0,
                      stroke_fill=ink)
        if dx:
            layer = layer.filter(ImageFilter.GaussianBlur(5 * unit))
    return layer


def film(folder, take, job):
    """Every picture of the video, one after the other."""
    import numpy as np
    from PIL import Image, ImageEnhance, ImageFilter
    size, area, times = tuple(job["size"]), take["area"], take["times"]
    frames = take["frames"]
    steady(frames)
    at = np.arange(max(1, int(times[-1] * FPS))) / FPS
    back = None
    if job["camera"] == "whole":
        wide, high = area[2] - area[0], area[3] - area[1]
        shape = wide / high / (size[0] / size[1])
        if .92 < shape < 1.08:                               # nearly the same shape: no use for bars that thin
            scale = max(size[0] / wide, size[1] / high)
            inner = size
        else:
            scale = min(size[0] / wide, size[1] / high)
            inner = max(1, round(wide * scale)), max(1, round(high * scale))
        artist = Artist(folder, take, scale)
        xs = np.full(len(at), (area[0] + area[2] - inner[0] / scale) / 2)
        ys = np.full(len(at), area[3] - inner[1] / scale)               # the floor stays in it
        if inner != size:                                    # the same water, out of focus, around it
            back = cover(Image, os.path.join(folder, "wallpaper"), *(max(2, v // 8) for v in size)).filter(ImageFilter.GaussianBlur(5))
            back = ImageEnhance.Brightness(back.resize(size, Image.BICUBIC)).enhance(.55)
    else:
        view, inner = view_size(area, size, job["zoom"]), size
        artist = Artist(folder, take, size[0] / view[0])
        if job["camera"] == "follow":
            seen = [(t, e[2], e[3]) for t, frame in zip(times, frames) for e in frame if e[0] == job["fish"]]
            xs, ys = follow(np, *zip(*seen), at, view, area)
        else:
            xs, ys = (np.full(len(at), min(max(v, low + s / 2), high - s / 2))
                      for v, s, low, high in zip(job["centre"], view, area[:2], area[2:]))
        xs, ys = xs - view[0] / 2, ys - view[1] / 2
    words = caption(size, *job["caption"]) if job.get("caption") else None
    n = 0
    for i, t in enumerate(at):
        while n + 1 < len(times) and times[n + 1] <= t:
            n += 1
        after = min(n + 1, len(times) - 1)
        part = (t - times[n]) / (times[after] - times[n]) if times[after] > times[n] else 0
        shot = artist.draw(between(frames[n], frames[after], min(max(part, 0), 1)), xs[i], ys[i], inner)
        if back:
            whole = back.copy()
            whole.paste(shot, ((size[0] - inner[0]) // 2, (size[1] - inner[1]) // 2))
            shot = whole
        if words:
            shot.paste(words, (0, 0), words)
        yield i, len(at), shot


# ------------------------------------------------------------ sounds
def mix(take, items, seconds, target):
    """Every sound where it was heard, on one track."""
    import numpy as np
    track = np.zeros(int(seconds * RATE) + 1)
    for t, name in take["sounds"]:
        with wave.open(os.path.join(items, name + ".wav")) as f:
            sound = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, f.getnchannels()).mean(1)
            rate = f.getframerate()
        sound = np.interp(np.arange(int(len(sound) * RATE / rate)) * rate / RATE, np.arange(len(sound)), sound)
        start = int(t * RATE)
        sound = sound[:max(0, len(track) - start)]
        track[start:start + len(sound)] += sound
    with wave.open(target, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(np.clip(track, -32000, 32000).astype("<i2").tobytes())


# ------------------------------------------------------------ the video
def ffmpeg():
    """The program that makes the video file, or None: beside the game, or installed."""
    beside = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "ffmpeg.exe")
    return beside if os.path.exists(beside) else shutil.which("ffmpeg")


def write(path, data):
    """All of it or nothing: somebody may be reading."""
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def read(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def make(file):
    """Do a job: see Studio.order in filming.py for what is in one."""
    job = read(file)
    folder = os.path.dirname(file)
    take = read(os.path.join(folder, "take.json"))
    size, part, sounds = job["size"], os.path.join(folder, "part.mp4"), os.path.join(folder, "sounds.wav")
    command = [ffmpeg(), "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
               "-r", str(FPS), "-i", "-"]
    if job["sound"]:
        mix(take, job["items"], take["times"][-1], sounds)
        command += ["-i", sounds, "-c:a", "aac", "-b:a", "160k"]
    command += ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-threads", "4",
                "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", part]
    try:
        coder = subprocess.Popen(command, stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        thumb = None
        try:
            for i, count, shot in film(folder, take, job):
                coder.stdin.write(shot.tobytes())
                if i == count // 2:
                    thumb = shot.copy()
                if i % 30 == 0:
                    write(os.path.join(folder, "progress.json"), i / count)
            coder.stdin.close()
        except OSError:                                      # it gave up; it has said why
            pass
        except BaseException:
            coder.kill()
            coder.wait()
            raise
        if coder.wait():
            raise SystemExit(f"ffmpeg stopped with {coder.returncode}")
        os.makedirs(os.path.dirname(job["out"]), exist_ok=True)
        shutil.move(part, job["out"])
        thumb.thumbnail((112, 84))
        thumb.save(os.path.join(folder, "thumb.png"))
        info = read(os.path.join(folder, "info.json"), {})
        write(os.path.join(folder, "info.json"), {**info, "video": job["out"], "about": job["about"]})
    finally:
        for left in (part, sounds, os.path.join(folder, "progress.json")):
            if os.path.exists(left):
                os.remove(left)


if __name__ == "__main__":
    make(sys.argv[1])

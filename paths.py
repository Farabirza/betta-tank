"""Where things live.  The game's own files are read-only; everything it writes goes in DATA."""
import os
import shutil
import sys

FROZEN = getattr(sys, "frozen", False)               # running as a built .exe
BUNDLE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
# BETTA_DATA points a test run somewhere else, so it can't touch the real save
DATA = os.environ.get("BETTA_DATA") or os.path.join(
    os.environ.get("APPDATA") or os.path.expanduser("~"), "BettaTank")
# where earlier versions kept the save: next to the program
OLD = os.path.dirname(sys.executable) if FROZEN else BUNDLE


def art_dir(art):
    """The folder of a fish's pictures: painted ones are the player's own, the rest ship."""
    if art.startswith("painted"):
        return os.path.join(DATA, art)
    return os.path.join(BUNDLE, "sprites", art)


def prepare(old=None):
    """Make DATA, and the first time copy in what an earlier version saved.  The old files stay."""
    old = old or OLD
    os.makedirs(DATA, exist_ok=True)
    saved, target = os.path.join(old, "save.json"), os.path.join(DATA, "save.json")
    if os.path.exists(target) or not os.path.exists(saved):
        return
    pictures = os.path.join(old, "sprites", "painted")
    if os.path.isdir(pictures):                       # not vital: missing ones are painted again
        shutil.copytree(pictures, art_dir("painted"), dirs_exist_ok=True)
    shutil.copy2(saved, target + ".tmp")
    os.replace(target + ".tmp", target)               # last, so a half-done copy is tried again

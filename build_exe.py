"""Builds dist/BettaTank/BettaTank.exe.  Needs PyInstaller:  pip install pyinstaller"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# only what the game reads while running; never the save or painted fish
FILES = ("sprites/types", "sprites/items", "sprites/helpers", "sprites/arena", "sprites/book", "sprites/letters", "tools/templates", "source/baby.webp", "source/fry.webp",
         "background")

args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
        "--name", "BettaTank", "--icon", os.path.join(HERE, "betta.ico"),
        "--paths", os.path.join(HERE, "tools"), "--hidden-import", "bred_art", "--hidden-import", "card"]
for name in FILES:
    source = os.path.join(HERE, name)
    target = name if os.path.isdir(source) else os.path.dirname(name)
    args += ["--add-data", source + os.pathsep + target]
sys.exit(subprocess.call(args + [os.path.join(HERE, "betta_tank.py")], cwd=HERE))

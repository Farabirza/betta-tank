"""Draws the README poster, docs/lineup.png: every betta with the name of its type.

Run:  python tools/make_lineup.py      (needs Pillow, only to build)
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import game  # noqa: E402

ORDER = ["blue", "rainbow", "redblue", "scarlet", "mustard", "nemo", "violet", "crowntail", "wild",
         "ember", "emerald", "dumbo", "platinum", "alien", "sunset"]
COLS = 3
CELL_W, ART_H, LABEL_H = 400, 280, 46
BACK, INK = (24, 62, 92), (255, 243, 208)


def main():
    kinds = ORDER + [k for k in game.FISH if k not in ORDER]     # new fish go at the end
    rows = (len(kinds) + COLS - 1) // COLS
    poster = Image.new("RGB", (CELL_W * COLS, (ART_H + LABEL_H) * rows), BACK)
    draw = ImageDraw.Draw(poster)
    font = ImageFont.truetype("segoeuib.ttf", 28)
    for i, kind in enumerate(kinds):
        x, y = i % COLS * CELL_W, i // COLS * (ART_H + LABEL_H)
        fish = Image.open(os.path.join(ROOT, "sprites", kind, "adult", "swim_0.png")).convert("RGBA")
        fish = fish.resize((fish.width * 2, fish.height * 2), Image.NEAREST)
        poster.paste(fish, (x + (CELL_W - fish.width) // 2, y + (ART_H - fish.height) // 2), fish)
        draw.text((x + CELL_W // 2, y + ART_H + LABEL_H // 2 - 6), game.FISH[kind][0],
                  font=font, fill=INK, anchor="mm")
    poster.save(os.path.join(ROOT, "docs", "lineup.png"), optimize=True)


if __name__ == "__main__":
    main()

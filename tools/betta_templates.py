"""Turn the generated art in raw/betta_templates into tools/templates/*.png.

All six were drawn over the same body, so they are shrunk to their real pixel grid (320x180)
and cut with ONE shared box: the body and mouth sit at the same place in every template.
"""
import json
import os

from PIL import Image

ROOT = os.path.join(os.path.dirname(__file__), "..")
RAW = os.path.join(ROOT, "raw", "betta_templates")
OUT = os.path.join(ROOT, "tools", "templates")
NAMES = ("veiltail", "halfmoon", "plakat", "dumbo", "crowntail", "double")

ims = {}
for name in NAMES:
    im = Image.open(os.path.join(RAW, name + ".webp")).convert("RGBA").resize((320, 180), Image.BOX)
    alpha = im.getchannel("A").point(lambda a: 255 if a > 127 else 0)
    im = im.convert("RGB").quantize(48, dither=Image.Dither.NONE).convert("RGBA")
    im.putalpha(alpha)
    ims[name] = im
boxes = [i.getchannel("A").getbbox() for i in ims.values()]
PAD = 15                                 # room for the fins to sway without being cut off
box = (min(b[0] for b in boxes) - PAD, min(b[1] for b in boxes) - PAD,
       max(b[2] for b in boxes) + PAD, max(b[3] for b in boxes) + PAD)
for name, im in ims.items():
    im.crop(box).save(os.path.join(OUT, name + ".png"))
with open(os.path.join(OUT, "box.json"), "w") as f:
    json.dump(box, f)                    # bred_art.py places its body outlines with this
print("box", box)

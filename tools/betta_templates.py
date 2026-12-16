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
NAMES = ("veiltail", "halfmoon", "plakat", "dumbo", "crowntail", "double", "delta", "spade", "rosetail",
         "halfsun", "overhalfmoon", "round", "comb", "feathertail", "wild")



def pixels(name):
    """A raw drawing at its real pixel grid, in flat colours with hard edges."""
    im = Image.open(os.path.join(RAW, name + ".webp")).convert("RGBA").resize((320, 180), Image.BOX)
    alpha = im.getchannel("A").point(lambda a: 255 if a > 127 else 0)
    im = im.convert("RGB").quantize(48, dither=Image.Dither.NONE).convert("RGBA")
    im.putalpha(alpha)
    return im


ims = {name: pixels(name) for name in NAMES}
# the first six set the box: a later drawing must fit it, so older fish keep their exact size
boxes = [ims[name].getchannel("A").getbbox() for name in NAMES[:6]]
PAD = 15                                 # room for the fins to sway without being cut off
box = (min(b[0] for b in boxes) - PAD, min(b[1] for b in boxes) - PAD,
       max(b[2] for b in boxes) + PAD, max(b[3] for b in boxes) + PAD)
for name, im in ims.items():
    im.crop(box).save(os.path.join(OUT, name + ".png"))
pixels("veiltail_flare").crop(box).save(os.path.join(OUT, "flare.png"))     # only its head is used
for name in ("samurai", "alien", "dragon"):                                # only their bodies are used
    pixels("pattern_" + name).crop(box).save(os.path.join(OUT, f"pattern_{name}.png"))
with open(os.path.join(OUT, "box.json"), "w") as f:
    json.dump(box, f)                    # bred_art.py places its body outlines with this
print("box", box)

"""Adds the fry stage to the ready-made fish in sprites/types/ without painting the rest again.

Run:  python tools/add_fry.py       (needs Pillow and numpy, only to build)
"""
import json
import os

import numpy as np
from PIL import Image

import bred_art  # noqa: F401  (puts the project on the path)
import paths
import slice_sheets as sheets


def main():
    hatchling = sheets.cut("fry", False, sheets.FRY_SIZE)
    for kind in sorted(os.listdir(os.path.join(paths.BUNDLE, "sprites", "types"))):
        name = f"types/{kind}"
        folder = paths.art_dir(name)
        adult = Image.open(os.path.join(folder, "adult", "swim_0.png")).convert("RGBA")
        meta_file = os.path.join(folder, "meta.json")
        with open(meta_file, encoding="utf-8") as f:
            meta = json.load(f)
        meta["fry"] = sheets.save_stage(name, "fry", [sheets.tint(frame, adult) for frame in hatchling])
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=1)
        print(kind, meta["fry"])


if __name__ == "__main__":
    main()

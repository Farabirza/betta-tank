"""Fish genetics: two alleles for every trait.  No pictures here, and nothing to install.

A genome is a plain dict that goes into save.json.  Colours blend, shapes follow dominance.
"""
import colorsys
import hashlib
import json
import random

PATTERNS = ["koi", "marble", "butterfly", "ombre", "solid"]          # dominant first
TAILS = ["crown", "halfmoon", "veil", "plakat", "double"]            # dominant first
TAIL_NAMES = {"crown": "Crowntail", "halfmoon": "Halfmoon", "veil": "Veiltail",
              "plakat": "Plakat", "double": "Double Tail"}
COLOURS = ("body", "fin", "accent")
MUTATION = 0.04              # chance, per trait, that a passed-on allele changes


def _genome(body, fin, accent, pattern, tail, ears=False, shimmer=False):
    two = lambda v: [list(v), list(v)] if isinstance(v, tuple) else [v, v]
    return {"body": two(body), "fin": two(fin), "accent": two(accent), "pattern": two(pattern),
            "tail": two(tail), "ears": two(ears), "shimmer": two(shimmer), "seed": [0, 0]}


ROYAL, SCARLET, SUN = (28, 66, 220), (226, 38, 24), (250, 205, 20)
INK, PEARL, SKY = (46, 36, 62), (238, 232, 234), (96, 168, 236)
TEAL, VIOLET, EMERALD = (24, 172, 160), (150, 58, 224), (24, 170, 92)
ORANGE, PINK, CYAN = (255, 118, 24), (240, 116, 170), (60, 220, 230)

# what each shop fish passes on to its children
FOUNDERS = {
    "blue": _genome(ROYAL, ROYAL, SKY, "solid", "halfmoon"),
    "scarlet": _genome(SCARLET, SCARLET, ORANGE, "solid", "halfmoon"),
    "crowntail": _genome(INK, SCARLET, INK, "butterfly", "crown"),
    "ember": _genome(SCARLET, ORANGE, PEARL, "marble", "halfmoon"),
    "wild": _genome(TEAL, SCARLET, CYAN, "ombre", "plakat", shimmer=True),
    "platinum": _genome(PEARL, PEARL, SKY, "solid", "crown"),
    "redblue": _genome(SKY, SCARLET, ROYAL, "solid", "halfmoon"),
    "mustard": _genome(ROYAL, SUN, INK, "butterfly", "halfmoon"),
    "emerald": _genome(EMERALD, SUN, EMERALD, "ombre", "halfmoon", shimmer=True),
    "violet": _genome(VIOLET, VIOLET, TEAL, "butterfly", "veil"),
    "nemo": _genome(PEARL, PEARL, SCARLET, "koi", "halfmoon"),
    "rainbow": _genome(PINK, SKY, SUN, "marble", "double"),
    "alien": _genome(TEAL, TEAL, CYAN, "marble", "plakat", shimmer=True),
    "dumbo": _genome(PINK, PINK, SKY, "ombre", "halfmoon", ears=True),
    "sunset": _genome(ROYAL, ORANGE, SUN, "ombre", "veil"),
}


def _mutate(trait, value, rng):
    if trait in COLOURS:
        h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in value])
        h = (h + rng.uniform(-0.08, 0.08)) % 1
        s = min(1, max(0.0, s + rng.uniform(-0.1, 0.1)))
        v = min(1, max(0.25, v + rng.uniform(-0.1, 0.1)))
        return [round(x * 255) for x in colorsys.hsv_to_rgb(h, s, v)]
    if trait == "pattern":
        return rng.choice(PATTERNS)
    if trait == "tail":
        return rng.choice(TAILS)
    if trait == "seed":
        return rng.randrange(1 << 30)
    return not value


def breed(mum, dad, rng=random):
    """A child gets one allele of every trait from each parent."""
    child = {}
    for trait in mum:
        pair = [rng.choice(mum[trait]), rng.choice(dad[trait])]
        child[trait] = [_mutate(trait, a, rng) if rng.random() < MUTATION else a for a in pair]
    child["seed"] = [rng.randrange(1 << 30), rng.randrange(1 << 30)]     # its own markings
    return child


def _blend(a, b):
    ha, sa, va = colorsys.rgb_to_hsv(*[x / 255 for x in a])
    hb, sb, vb = colorsys.rgb_to_hsv(*[x / 255 for x in b])
    if sa < 0.1:                      # white has no hue of its own to pull towards
        ha = hb
    elif sb < 0.1:
        hb = ha
    turn = ((hb - ha + 0.5) % 1) - 0.5
    rgb = colorsys.hsv_to_rgb((ha + turn / 2) % 1, (sa + sb) / 2, (va + vb) / 2)
    return tuple(round(x * 255) for x in rgb)


def phenotype(genome):
    """Alleles -> what you can see."""
    return {
        **{c: _blend(*genome[c]) for c in COLOURS},
        "pattern": min(genome["pattern"], key=PATTERNS.index),
        "tail": min(genome["tail"], key=TAILS.index),
        "ears": all(genome["ears"]), "shimmer": all(genome["shimmer"]),     # recessive
        "seed": genome["seed"][0] ^ genome["seed"][1],
    }


def clean(genome):
    """A genome read from the save file, or None if it is not one.  Never raises."""
    try:
        def pair(trait, ok):
            values = genome[trait]
            if len(values) != 2 or not all(ok(v) for v in values):
                raise ValueError(trait)
            return list(values)

        colour = lambda c: len(c) == 3 and all(type(x) is int and 0 <= x <= 255 for x in c)
        flag = lambda v: type(v) is bool
        return {**{c: [list(v) for v in pair(c, colour)] for c in COLOURS},
                "pattern": pair("pattern", PATTERNS.__contains__),
                "tail": pair("tail", TAILS.__contains__),
                "ears": pair("ears", flag), "shimmer": pair("shimmer", flag),
                "seed": pair("seed", lambda v: type(v) is int and 0 <= v < 1 << 30)}
    except (KeyError, TypeError, ValueError):
        return None


def art_id(genome):
    """The name of the folder holding this genome's pictures."""
    return hashlib.sha1(json.dumps(genome, sort_keys=True).encode()).hexdigest()[:12]


def title(genome):
    p = phenotype(genome)
    return "Bred " + ("Dumbo" if p["ears"] else TAIL_NAMES[p["tail"]]) + " Betta"


def stand_in(genome):
    """The shop fish shown while this genome's own pictures are being painted."""
    p = phenotype(genome)
    if p["ears"]:
        return "dumbo"
    return {"crown": "crowntail", "plakat": "wild", "veil": "violet"}.get(p["tail"], "blue")

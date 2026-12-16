"""Fish genetics: two alleles for every trait.  No pictures here, and nothing to install.

A genome is a plain dict that goes into save.json.  Colours blend, shapes follow dominance.
"""
import colorsys
import hashlib
import json
import random

PATTERNS = ["solid", "ombre", "butterfly", "marble", "koi"]          # dominant first: rare ones hide
TAILS = ["veil", "plakat", "halfmoon", "crown", "double"]            # dominant first
# the types you can buy, with the tail gene of each
TYPES = {"veiltail": "veil", "plakat": "plakat", "halfmoon": "halfmoon", "crowntail": "crown",
         "double": "double", "dumbo": "halfmoon"}
TYPE_NAMES = {"veiltail": "Veiltail", "plakat": "Plakat", "halfmoon": "Halfmoon",
              "crowntail": "Crowntail", "double": "Double Tail", "dumbo": "Dumbo"}
RARITY = {"solid": 40, "ombre": 22, "butterfly": 22, "marble": 9, "koi": 7}     # chance in 100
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

# the hand-drawn fish of earlier versions, so an old save turns into the closest new fish
LEGACY = {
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


# hand-picked colours for random fish, by pattern: (body, fin, accent)
SCHEMES = {
    "solid": [(ROYAL, ROYAL, SKY), (SCARLET, SCARLET, ORANGE), (PEARL, PEARL, SKY), (INK, INK, VIOLET),
              (TEAL, TEAL, CYAN), (VIOLET, VIOLET, PINK), (EMERALD, EMERALD, CYAN), (SKY, SCARLET, ROYAL),
              (SUN, SUN, ORANGE), (ORANGE, ORANGE, SUN)],
    "ombre": [(ROYAL, ORANGE, SUN), (TEAL, SCARLET, CYAN), (EMERALD, SUN, EMERALD),
              (SCARLET, ORANGE, SUN), (VIOLET, SKY, PEARL), (PINK, PINK, SKY), (INK, SCARLET, INK)],
    "butterfly": [(ROYAL, SUN, INK), (INK, SCARLET, PEARL), (VIOLET, VIOLET, TEAL), (SKY, ROYAL, PEARL),
                  (SCARLET, SCARLET, PEARL), (TEAL, ORANGE, INK)],
    "marble": [(SKY, SCARLET, ROYAL), (SCARLET, ORANGE, PEARL), (PINK, SKY, SUN), (TEAL, TEAL, CYAN),
               (PEARL, PEARL, ROYAL), (VIOLET, PINK, SUN)],
    "koi": [(PEARL, PEARL, SCARLET), (PEARL, PEARL, ORANGE), (SUN, PEARL, SCARLET), (PEARL, SKY, ROYAL)],
}


def _jitter(colour, rng):
    h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in colour])
    h = (h + rng.uniform(-0.025, 0.025)) % 1
    s = min(1, max(0.0, s + rng.uniform(-0.06, 0.06)))
    v = min(1, max(0.2, v + rng.uniform(-0.06, 0.06)))
    return tuple(round(x * 255) for x in colorsys.hsv_to_rgb(h, s, v))


def plain(kind):
    """The red fish of a type, as the templates were drawn."""
    return _genome(SCARLET, SCARLET, ORANGE, "solid", TYPES[kind], ears=kind == "dumbo")


def random_fish(kind, rng=random):
    """A shop fish of this type: random colours, and now and then a trait it hides."""
    pattern = rng.choices(PATTERNS, [RARITY[p] for p in PATTERNS])[0]
    body, fin, accent = (_jitter(c, rng) for c in rng.choice(SCHEMES[pattern]))
    genome = _genome(body, fin, accent, pattern, TYPES[kind], ears=kind == "dumbo")

    def hide(trait, order, chance):
        rarer = order[order.index(genome[trait][0]) + 1:]     # only what the shown one covers
        if rarer and rng.random() < chance:
            genome[trait][1] = rng.choice(rarer)

    hide("pattern", PATTERNS, 0.3)
    hide("tail", TAILS, 0.25)
    if kind != "dumbo" and rng.random() < 0.08:
        genome["ears"][1] = True
    roll = rng.random()                                       # shown 8 in 100, carried 15
    genome["shimmer"] = [True, True] if roll < 0.08 else [False, True] if roll < 0.23 else [False, False]
    genome["seed"] = [rng.randrange(1 << 30), rng.randrange(1 << 30)]
    return genome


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


def repaint(genome, body, fin, accent, pattern):
    """A copy of this genome wearing exactly these colours and pattern."""
    two = lambda colour: [list(colour), list(colour)]
    return {**genome, "body": two(body), "fin": two(fin), "accent": two(accent), "pattern": [pattern] * 2}


ART_VERSION = 2            # raise it when bred_art.py paints differently: fish are repainted


def art_id(genome):
    """The name of the folder holding this genome's pictures."""
    text = f"{ART_VERSION}{json.dumps(genome, sort_keys=True)}"
    return hashlib.sha1(text.encode()).hexdigest()[:12]


def type_of(genome):
    """Which of TYPES this genome looks like."""
    p = phenotype(genome)
    if p["ears"]:
        return "dumbo"
    return {"crown": "crowntail", "veil": "veiltail"}.get(p["tail"], p["tail"])


def title(genome):
    p = phenotype(genome)
    words = ["Shimmer"] if p["shimmer"] else []
    if p["pattern"] != "solid":
        words.append(p["pattern"].title())
    return " ".join(words + [TYPE_NAMES[type_of(genome)]])


def stand_in(genome):
    """The folder under sprites/ to show while this genome's own pictures are being painted."""
    return "types/" + type_of(genome)

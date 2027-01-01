"""Fish genetics: two alleles for every trait.  No pictures here, and nothing to install.

A genome is a plain dict that goes into save.json.  Colours blend, shapes follow dominance.
"""
import base64
import colorsys
import hashlib
import json
import random
import struct
import zlib

PATTERNS = ["solid", "ombre", "butterfly", "cambodian", "mustard gas", "marble", "samurai",
            "dragon scale", "koi", "galaxy", "alien"]                  # dominant first: rare ones hide
WILD_PATTERNS = ["reed tiger", "forest leopard", "coral mosaic", "deep lantern"]      # only met on expeditions; recessive to all of them
ALL_PATTERNS = PATTERNS + WILD_PATTERNS
TAILS = ["wild", "veil", "round", "delta", "plakat", "comb", "halfmoon", "spade", "overhalfmoon",
         "crown", "halfsun", "double", "feathertail", "rosetail"]              # dominant first
# the types you can buy, with the tail gene of each
TYPES = {"veiltail": "veil", "plakat": "plakat", "halfmoon": "halfmoon", "crowntail": "crown",
         "double": "double", "dumbo": "halfmoon", "delta": "delta", "spade": "spade", "rosetail": "rosetail",
         "halfsun": "halfsun", "overhalfmoon": "overhalfmoon", "round": "round", "comb": "comb", "feathertail": "feathertail", "wild": "wild"}
TYPE_NAMES = {"veiltail": "Veiltail", "plakat": "Plakat", "halfmoon": "Halfmoon",
              "crowntail": "Crowntail", "double": "Double Tail", "dumbo": "Dumbo",
              "delta": "Delta", "spade": "Spade Tail", "rosetail": "Rosetail",
              "halfsun": "Half-sun", "overhalfmoon": "Over-halfmoon", "round": "Round Tail", "comb": "Comb Tail",
              "feathertail": "Feathertail", "wild": "Wild Type"}
RARITY = {"solid": 30, "ombre": 16, "butterfly": 16, "cambodian": 8, "mustard gas": 8, "marble": 7,
          "koi": 5, "samurai": 3, "dragon scale": 3, "galaxy": 2, "alien": 2,
          **dict.fromkeys(WILD_PATTERNS, 1)}        # chance in 100
COLOURS = ("body", "fin", "accent")
MUTATION = 0.04              # chance, per trait, that a passed-on allele changes


def _genome(body, fin, accent, pattern, tail, ears=False, shimmer=False, giant=False):
    two = lambda v: [list(v), list(v)] if isinstance(v, tuple) else [v, v]
    return {"body": two(body), "fin": two(fin), "accent": two(accent), "pattern": two(pattern),
            "tail": two(tail), "ears": two(ears), "shimmer": two(shimmer), "giant": two(giant), "seed": [0, 0]}


ROYAL, SCARLET, SUN = (28, 66, 220), (226, 38, 24), (250, 205, 20)
INK, PEARL, SKY = (46, 36, 62), (238, 232, 234), (96, 168, 236)
TEAL, VIOLET, EMERALD = (24, 172, 160), (150, 58, 224), (24, 170, 92)
ORANGE, PINK, CYAN = (255, 118, 24), (240, 116, 170), (60, 220, 230)
FLESH = (244, 208, 196)                 # the pale body of a Cambodian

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
    "cambodian": [(FLESH, SCARLET, ORANGE), (FLESH, ROYAL, SKY), (FLESH, VIOLET, PINK)],
    "mustard gas": [(ROYAL, ROYAL, SUN), (TEAL, TEAL, SUN), (INK, ROYAL, ORANGE), (EMERALD, EMERALD, SUN)],
    "samurai": [(INK, INK, PEARL), (INK, SCARLET, PEARL), (INK, INK, SKY), (ROYAL, INK, PEARL)],
    "dragon scale": [(SCARLET, SCARLET, PEARL), (INK, SCARLET, PEARL), (ROYAL, ROYAL, SKY), (ORANGE, SCARLET, SUN)],
    "galaxy": [(PEARL, SKY, ROYAL), (PEARL, PEARL, SCARLET), (SKY, VIOLET, INK)],
    "alien": [(INK, TEAL, EMERALD), (INK, ROYAL, CYAN), (INK, EMERALD, SKY)],
    "reed tiger": [((222, 172, 62), (120, 158, 62), (44, 58, 34)), ((206, 186, 84), (210, 128, 42), (52, 44, 32))],
    "forest leopard": [((204, 146, 58), (140, 100, 44), (54, 34, 22)), ((186, 160, 76), (104, 122, 52), (44, 36, 20))],
    "coral mosaic": [((252, 146, 92), (62, 190, 196), (252, 242, 224)), ((244, 110, 116), (70, 150, 216), (252, 236, 206))],
    "deep lantern": [((26, 34, 68), (32, 48, 100), (90, 242, 236)), ((36, 26, 66), (58, 36, 104), (176, 255, 140))],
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


def random_fish(kind, rng=random, pattern=None):
    """A shop fish of this type: random colours, and now and then a trait it hides.
    pattern: the one it must show, else a random one."""
    pattern = pattern or rng.choices(PATTERNS, [RARITY[p] for p in PATTERNS])[0]
    body, fin, accent = (_jitter(c, rng) for c in rng.choice(SCHEMES[pattern]))
    genome = _genome(body, fin, accent, pattern, TYPES[kind], ears=kind == "dumbo")

    def hide(trait, order, chance):
        rarer = order[order.index(genome[trait][0]) + 1:]     # only what the shown one covers
        if rarer and rng.random() < chance:
            genome[trait][1] = rng.choice(rarer)

    if pattern in PATTERNS:                                   # a wild one has two of its own
        hide("pattern", PATTERNS, 0.3)
    hide("tail", TAILS, 0.25)
    if kind != "dumbo" and rng.random() < 0.08:
        genome["ears"][1] = True
    roll = rng.random()                                       # shown 8 in 100, carried 15
    genome["shimmer"] = [True, True] if roll < 0.08 else [False, True] if roll < 0.23 else [False, False]
    roll = rng.random()                                       # giants: shown 3 in 100, carried 10
    genome["giant"] = [True, True] if roll < 0.03 else [False, True] if roll < 0.13 else [False, False]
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
        "pattern": min(genome["pattern"], key=ALL_PATTERNS.index),
        "tail": min(genome["tail"], key=TAILS.index),
        "ears": all(genome["ears"]), "shimmer": all(genome["shimmer"]),     # recessive
        "giant": all(genome["giant"]),                                       # recessive too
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
                "pattern": pair("pattern", ALL_PATTERNS.__contains__),
                "tail": pair("tail", TAILS.__contains__),
                "ears": pair("ears", flag), "shimmer": pair("shimmer", flag),
                "giant": pair("giant", flag) if "giant" in genome else [False, False],   # older saves
                "seed": pair("seed", lambda v: type(v) is int and 0 <= v < 1 << 30)}
    except (KeyError, TypeError, ValueError):
        return None


# A fish as a short text to share.  These two lists are part of the format: never reorder them,
# only add new patterns and tails at the end, so every code ever shared keeps working.
CODE_PATTERNS = ["solid", "ombre", "butterfly", "marble", "koi", "cambodian", "mustard gas", "samurai",
                 "dragon scale", "galaxy", "alien", "reed tiger", "forest leopard", "coral mosaic", "deep lantern"]
CODE_TAILS = ["veil", "delta", "plakat", "halfmoon", "spade", "crown", "double", "rosetail", "halfsun",
              "overhalfmoon", "round", "comb", "feathertail", "wild"]
CODE_PREFIX = "BETTA"


def to_code(genome):
    """BETTA-XXXXX-XXXXX-...: the whole genome, with a check so a typo is noticed."""
    flags = 0
    for bit, trait in enumerate(("ears", "shimmer", "giant")):
        flags |= (genome[trait][0] << (2 * bit)) | (genome[trait][1] << (2 * bit + 1))
    data = struct.pack(">B18B2B2BB2I", 1, *[x for c in COLOURS for v in genome[c] for x in v],
                       *[CODE_PATTERNS.index(v) for v in genome["pattern"]],
                       *[CODE_TAILS.index(v) for v in genome["tail"]], flags, *genome["seed"])
    data += struct.pack(">H", zlib.crc32(data) & 0xFFFF)
    text = base64.b32encode(data).decode().rstrip("=")
    return "-".join([CODE_PREFIX] + [text[i:i + 5] for i in range(0, len(text), 5)])


def from_code(text):
    """The genome in a code, or None if it is not a whole, correct code.  Never raises."""
    try:
        text = "".join(c for c in str(text).upper() if c.isalnum())
        if text.startswith(CODE_PREFIX):
            text = text[len(CODE_PREFIX):]
        data = base64.b32decode(text + "=" * (-len(text) % 8))
        if len(data) != 34 or data[0] != 1 or zlib.crc32(data[:-2]) & 0xFFFF != struct.unpack(">H", data[-2:])[0]:
            return None
        v = struct.unpack(">B18B2B2BB2I", data[:-2])
        colours = [[list(v[1 + 6 * k + 3 * j:4 + 6 * k + 3 * j]) for j in range(2)] for k in range(3)]
        flags = v[23]
        bit = lambda n: bool(flags >> n & 1)
        return clean({**dict(zip(COLOURS, colours)),
                      "pattern": [CODE_PATTERNS[i] for i in v[19:21]], "tail": [CODE_TAILS[i] for i in v[21:23]],
                      "ears": [bit(0), bit(1)], "shimmer": [bit(2), bit(3)], "giant": [bit(4), bit(5)],
                      "seed": list(v[24:26])})
    except (ValueError, TypeError, IndexError, struct.error):
        return None


def repaint(genome, body, fin, accent, pattern):
    """A copy of this genome wearing exactly these colours and pattern."""
    two = lambda colour: [list(colour), list(colour)]
    return {**genome, "body": two(body), "fin": two(fin), "accent": two(accent), "pattern": [pattern] * 2}


ART_VERSION = 4            # raise it when bred_art.py paints differently: fish are repainted


def art_id(genome):
    """The name of the folder holding this genome's pictures."""
    drawn = {k: v for k, v in genome.items() if k != "giant"}       # a giant is only shown larger
    text = f"{ART_VERSION}{json.dumps(drawn, sort_keys=True)}"
    if phenotype({**drawn, "giant": [False, False]})["pattern"] in ("samurai", "alien", "dragon scale"):
        text += "drawn"                                    # repaint those painted before the drawings
    elif phenotype({**drawn, "giant": [False, False]})["pattern"] == "galaxy":
        text += "sheen" if all(drawn["shimmer"]) else "nebula"     # and those before their night sky
    return hashlib.sha1(text.encode()).hexdigest()[:12]


def type_of(genome):
    """Which of TYPES this genome looks like."""
    p = phenotype(genome)
    if p["ears"]:
        return "dumbo"
    return {"crown": "crowntail", "veil": "veiltail"}.get(p["tail"], p["tail"])


def heredity(genome):
    """[(trait, what it shows, what it hides or "")]: what a fish can pass on without showing it."""
    tail = lambda t: TYPE_NAMES[{"crown": "crowntail", "veil": "veiltail"}.get(t, t)]
    rows = []
    for label, trait, order, name in (("Pattern", "pattern", ALL_PATTERNS, str.title), ("Tail", "tail", TAILS, tail)):
        shown, other = sorted(genome[trait], key=order.index)
        rows.append((label, name(shown), name(other) if other != shown else ""))
    for label, trait in (("Dumbo fins", "ears"), ("Shimmer", "shimmer"), ("Giant", "giant")):
        rows.append((label, "Yes" if all(genome[trait]) else "No",
                     label if any(genome[trait]) and not all(genome[trait]) else ""))
    return rows


def title(genome):
    p = phenotype(genome)
    words = ["Giant"] if p["giant"] else []
    words += ["Shimmer"] if p["shimmer"] else []
    if p["pattern"] != "solid":
        words.append(p["pattern"].title())
    return " ".join(words + [TYPE_NAMES[type_of(genome)]])


def colour_name(rgb):
    """A colour in a word, for describing a fish."""
    h, s, v = colorsys.rgb_to_hsv(*[x / 255 for x in rgb])
    if v < 0.3:
        return "Black"
    if s < 0.12:
        return "White" if v > 0.75 else "Grey"
    if s < 0.25 and v > 0.85:
        return "Cream"
    for limit, name in ((15, "Red"), (40, "Orange"), (65, "Yellow"), (160, "Green"), (195, "Teal"),
                        (215, "Sky blue"), (255, "Blue"), (295, "Purple"), (345, "Pink")):
        if h * 360 < limit:
            return name
    return "Red"


def stand_in(genome):
    """The folder under sprites/ to show while this genome's own pictures are being painted."""
    return "types/" + type_of(genome)

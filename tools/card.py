"""A fish card: the picture to send to a friend with a fish's code.  Needs Pillow.

    render(info, art_file, frame_file) -> a PIL image, 1024 x 1536
    copy_image(image)      -> puts it on the Windows clipboard

The game imports this when you open "Share fish"; nothing is drawn until then."""
import io
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1536
GOLD, GOLD_DARK, CREAM, INK = (232, 190, 92), (150, 110, 40), (246, 236, 206), (36, 26, 20)
FONTS = r"C:\Windows\Fonts"
# where the empty plates of tools' frame picture (sprites/items/card_frame.png) are
NAME, SUBTITLE, ABILITY_BOX = (518, 102, 520), (513, 193, 470), (511, 1221, 760)
PILLS = ((302, 1392, 290), (720, 1392, 290))
FISH_BOX = (512, 700, 640, 470)                       # centre x, centre y, widest and tallest
ABILITY = {
    "Feisty": ("Fighting Spirit", "Flares at rivals and charges the crab raider."),
    "Shy": ("Quiet Corner", "Keeps to calm corners and hides when the tank gets crowded."),
    "Zippy": ("Swift Fins", "Darts about the tank and is first to every meal."),
    "Lazy": ("Gentle Drift", "Floats slowly and naps beside the plants."),
    "Curious": ("Explorer", "Visits every corner and greets each newcomer."),
    "Greedy": ("Hearty Appetite", "Races for every pellet that falls."),
}


def symbols(size):
    try:
        return ImageFont.truetype(os.path.join(FONTS, "seguisym.ttf"), size)
    except OSError:
        return ImageFont.load_default()


def font(size, bold=True, serif=True):
    name = ("georgiab.ttf" if bold else "georgia.ttf") if serif else ("segoeuib.ttf" if bold else "segoeui.ttf")
    try:
        return ImageFont.truetype(os.path.join(FONTS, name), size)
    except OSError:
        return ImageFont.load_default()


def fit(draw, text, size, width, **kw):
    f = font(size, **kw)
    while size > 12 and draw.textlength(text, font=f) > width:
        size -= 2
        f = font(size, **kw)
    return f


def render(info, art_file, frame_file):
    """info: name, title, sex, stage, nature, earned, ribbons.  Returns a 1024 x 1536 picture."""
    card = Image.open(frame_file).convert("RGB")
    if card.size != (W, H):
        card = card.resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(card)

    art = Image.open(art_file).convert("RGBA")             # the fish, enlarged in whole steps
    cx, cy, bw, bh = FISH_BOX
    scale = min(bw / art.width, bh / art.height)
    scale = int(scale) if scale >= 1 else scale
    art = art.resize((max(1, round(art.width * scale)), max(1, round(art.height * scale))), Image.NEAREST)
    card.paste(art, (cx - art.width // 2, cy - art.height // 2), art)

    x, y, w = NAME
    name = info["name"] or "Unnamed"
    d.text((x, y), name, font=fit(d, name, 84, w), fill=INK, anchor="mm")
    x, y, w = SUBTITLE
    title = info["title"] + " Betta"
    d.text((x, y), title, font=fit(d, title, 42, w, bold=False), fill=CREAM, anchor="mm")

    x, y, w = ABILITY_BOX
    head, body = ABILITY.get(info["nature"], ("Calm Waters", "Swims along without a care."))
    heading = f"{info['nature']}: {head}"
    d.text((x, y - 62), heading, font=fit(d, heading, 58, w), fill=CREAM, anchor="mm")
    lines = textwrap.wrap(body, 40)[:2]
    for n, line in enumerate(lines):
        d.text((x, y + 14 + 52 * n + (26 if len(lines) == 1 else 0)), line, font=font(40, bold=False),
               fill=CREAM, anchor="mm")

    for (px, py, pw), label, mark in zip(PILLS, (f"{info['stage'].title()}", f"{info['earned']} coins"),
                                         ("sex", "coin")):
        left = px - pw // 2 + 14
        if mark == "coin":
            d.ellipse((left, py - 27, left + 54, py + 27), fill=GOLD, outline=GOLD_DARK, width=4)
            d.text((left + 27, py), "$", font=font(32, serif=False), fill=GOLD_DARK, anchor="mm")
        else:
            d.text((left + 27, py), "\u2642" if info["sex"] == "male" else "\u2640", font=symbols(52),
                   fill=GOLD, anchor="mm")
        d.text((left + 74, py), label, font=fit(d, label, 42, pw - 110), fill=CREAM, anchor="lm")
    if info.get("ribbons"):                                # a star for each show won
        d.text((W // 2, 1066), "\u2605" * min(info["ribbons"], 8), font=symbols(56), fill=GOLD, anchor="mm",
               stroke_width=3, stroke_fill=GOLD_DARK)
    return card


def copy_image(image):
    """The picture on the Windows clipboard, so it can be pasted into a chat."""
    import ctypes
    from ctypes import wintypes
    out = io.BytesIO()
    image.convert("RGB").save(out, "BMP")
    data = out.getvalue()[14:]                             # a clipboard picture has no file header
    k, u = ctypes.windll.kernel32, ctypes.windll.user32
    k.GlobalAlloc.restype, k.GlobalAlloc.argtypes = wintypes.HGLOBAL, (wintypes.UINT, ctypes.c_size_t)
    k.GlobalLock.restype, k.GlobalLock.argtypes = ctypes.c_void_p, (wintypes.HGLOBAL,)
    k.GlobalUnlock.argtypes = (wintypes.HGLOBAL,)
    u.SetClipboardData.argtypes = (wintypes.UINT, wintypes.HANDLE)
    handle = k.GlobalAlloc(0x0002, len(data))              # GMEM_MOVEABLE
    ctypes.memmove(k.GlobalLock(handle), data, len(data))
    k.GlobalUnlock(handle)
    if not u.OpenClipboard(None):
        return False
    try:
        u.EmptyClipboard()
        return bool(u.SetClipboardData(8, handle))        # CF_DIB
    finally:
        u.CloseClipboard()

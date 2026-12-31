"""The look of the main window: an aquarist's logbook, ink on cream paper.

The names are not those of theme.py, which the dark windows (matches, races, shows) keep using.  Sizes are
in pixels, so that a page holds the same on every screen."""
import os
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

import paths

PAPER, CARD, LINE, EDGE = "#f8f0dc", "#fffbf1", "#dccdac", "#c4b28a"
OFF = "#e6dcc2"                                               # a button that does nothing now
INK, SOFT, FAINT = "#22304a", "#6b6458", "#a79c84"
AMBER, SEA, GOOD, LOW, BAD, HEART = "#8a5f0c", "#12756b", "#2f7d3c", "#9a5b00", "#b8372f", "#d3322d"
GOLD_HEART = "#e39a12"
GOLD, MINT, GLASS = "#eebc46", "#cfe6dd", "#dcebe4"             # behind things, never for text
GRADES = {"E": "#8a8272", "D": "#6f7d8c", "C": "#2f7d3c", "B": "#12756b", "A": "#2b62a8", "S": "#6d3fa0", "SS": "#b0541a",
          "SSS": "#b8372f"}                                   # behind white letters
MEDALS = {1: "#eebc46", 2: "#c4c8d4", 3: "#d99a63"}
FONT, BOLD, SMALL = ("Segoe UI", -14), ("Segoe UI", -14, "bold"), ("Segoe UI", -13)
LARGE, TITLE, HEAD = ("Segoe UI", -18, "bold"), ("Segoe Print", -28, "bold"), ("Segoe Print", -18, "bold")

# where everything is, in the window (tools/slice_logbook.py makes the pictures to fit)
WINDOW, BOOK, AT = (1330, 736), (1180, 696), (150, 40)
FLAT = ((86, 40, 558, 620), (620, 40, 1094, 620))              # on the book: the plain part of each page
VIEW = (88, 34, 1092, 622)                                     # on the book: what changes with the page
LEFT, RIGHT = (8, 10, 460, 574), (534, 10, 462, 574)           # on that: x, y, width, height of each page
MARGIN = 44                                                    # of the shadow round the window
RIBBONS = {"off": 182, "on": 240, "high": 46, "under": 38, "icon": 24,
           "at": {**{name: (6, 74 + 54 * n) for n, name in enumerate(
               ("My fish", "Shop", "Quests", "Competition", "Collection", "Wallpapers", "Tank", "Film"))},
               "Take a photo": (6, 594), "Hide tank": (6, 646)},
           "tag": (1010, 1), "plaque": (156, 3), "close": (1200, 1)}


def art(app, name):
    return app.picture(paths.BUNDLE, "sprites", "book", name + ".png")


def install(root):
    """The lists and scrollbars on paper; the others keep the dark look."""
    st = ttk.Style(root)
    st.configure("Paper.Treeview", background=PAPER, fieldbackground=PAPER, foreground=INK, rowheight=66, borderwidth=0, font=FONT,
                 bordercolor=PAPER, lightcolor=PAPER, darkcolor=PAPER)
    st.map("Paper.Treeview", background=[("selected", MINT)], foreground=[("selected", INK)])
    st.layout("Paper.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    st.layout("Paper.Treeview.Item", [("Treeitem.image", {"side": "left", "sticky": ""}), ("Treeitem.text", {"side": "left", "sticky": ""})])
    st.configure("Paper.Vertical.TScrollbar", background=LINE, troughcolor=PAPER, bordercolor=PAPER, lightcolor=LINE, darkcolor=LINE,
                 arrowcolor=SOFT, borderwidth=0)
    st.map("Paper.Vertical.TScrollbar", background=[("disabled", PAPER), ("active", EDGE)], arrowcolor=[("disabled", PAPER)])


class Press(tk.Button):
    """A raised button.  Its picture is made as wide as its text needs."""
    made = {}
    click = staticmethod(lambda: None)                         # the sound of it; the app sets this

    def __init__(self, parent, text="", command=None, enabled=True, kind="gold"):
        super().__init__(parent, text=text, command=self.heard(command), relief="flat", bd=0, highlightthickness=0, font=BOLD, padx=0, pady=0,
                         bg=parent["bg"], activebackground=parent["bg"], fg=INK, activeforeground=INK, disabledforeground="#857a63",
                         compound="center", cursor="hand2")
        self.kind, self.wide = kind, 0
        self.face = tkfont.Font(self, BOLD)
        self.config(state="normal" if enabled else "disabled")
        self.bind("<Configure>", lambda e: self.paint(e.width))

    @staticmethod
    def heard(command):
        """The click comes first, so that the sound of what it does takes over."""
        return command and (lambda: (Press.click(), command())[1])

    def configure(self, cnf=None, **kw):
        kw = {**(cnf or {}), **kw} if not isinstance(cnf, str) else kw
        if "command" in kw:
            cnf, kw = None, {**kw, "command": self.heard(kw["command"])}
        got = super().configure(cnf if isinstance(cnf, str) else None, **kw)
        if ("text" in kw or "state" in kw) and hasattr(self, "face"):
            self.wide = 0
            self.paint(0)
        return got

    config = configure

    def paint(self, wide):
        lines = self["text"].split("\n")
        wide = max(wide, 24 + max(map(self.face.measure, lines)))
        if wide != self.wide:
            self.wide = wide
            if self["state"] == "disabled":                      # Tk draws a disabled picture full of holes
                super().configure(image="", bg=OFF, padx=9, pady=2)
            else:
                super().configure(image=self.stretch(self.kind, wide, 28 if len(lines) == 1 else 46), bg=self.master["bg"], padx=0, pady=0)

    def stretch(self, kind, wide, high):
        """The two ends of the picture, and its middle as often as it takes."""
        key = str(self.tk), kind, wide, high
        if key not in self.made:
            source = tk.PhotoImage(master=self._root(), file=os.path.join(paths.BUNDLE, "sprites", "book", f"press_{kind}_{high}.png"))
            image = tk.PhotoImage(master=self._root(), width=wide, height=high)
            copy = lambda x0, x1, to0, to1: self.tk.call(image, "copy", source, "-from", x0, 0, x1, high, "-to", to0, 0, to1, high)
            copy(0, 12, 0, 12)
            copy(12, 36, 12, wide - 12)
            copy(36, 48, wide - 12, wide)
            self.made[key] = image
        return self.made[key]


def button(parent, text, command, enabled=True, gold=True):
    return Press(parent, text, command, enabled, "gold" if gold else "plain")


def label(parent, text="", fg=INK, font=FONT, **kw):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=fg, font=font, **kw)


class Hearts(tk.Frame):
    """How fond a fish is of you: five hearts that fill red, and then turn gold one by one."""

    def __init__(self, parent, size=18):
        super().__init__(parent, bg=parent["bg"])
        self.golden, self.red = (tk.Label(self, bg=parent["bg"], fg=colour, font=("Segoe UI", -size, "bold"), bd=0, padx=0, pady=0)
                                 for colour in (GOLD_HEART, HEART))
        self.golden.pack(side="left")
        self.red.pack(side="left")

    def show(self, hearts):
        """hearts: 0 to 10."""
        gold = max(0, hearts - 5)
        for part, text in ((self.golden, "\u2665" * gold), (self.red, ("\u2665" * min(hearts, 5)).ljust(5, "\u2661")[gold:])):
            if part["text"] != text:
                part.config(text=text)
            if text and not part.winfo_manager():
                part.pack(side="left")
            elif not text:                               # an empty one still takes some room
                part.pack_forget()
        if gold and self.red["text"]:
            self.golden.pack(side="left", before=self.red)


def card(parent, on=False, padx=12, pady=8):
    """A slip of paper lying on the page.  Fill the frame you get; place its `outer`."""
    outer = tk.Frame(parent, bg=EDGE if not on else SEA)
    inner = tk.Frame(outer, bg=MINT if on else CARD, padx=padx, pady=pady)
    inner.pack(fill="both", expand=True, padx=(1, 2), pady=(1, 3))
    inner.outer = outer
    return inner


def scroller(parent, bg=PAPER):
    """(area to place, canvas, frame to fill): a column that scrolls when it is too tall.
    The mouse wheel is handled once, by the main window, for whichever one is under the cursor."""
    area = tk.Frame(parent, bg=bg)
    canvas = tk.Canvas(area, bg=bg, highlightthickness=0, width=10, height=10)
    bar = ttk.Scrollbar(area, orient="vertical", command=canvas.yview, style="Paper.Vertical.TScrollbar")
    canvas.configure(yscrollcommand=bar.set)
    canvas.pack(side="left", fill="both", expand=True)
    inner = tk.Frame(canvas, bg=bg)
    window = canvas.create_window(0, 0, window=inner, anchor="nw")
    canvas.scrolls = lambda: inner.winfo_reqheight() > canvas.winfo_height()

    def fit(event=None):
        canvas.itemconfigure(window, width=canvas.winfo_width())
        canvas.configure(scrollregion=(0, 0, canvas.winfo_width(), inner.winfo_reqheight()))
        if canvas.scrolls() != bool(bar.winfo_manager()):
            bar.pack(side="right", fill="y", before=canvas) if canvas.scrolls() else bar.pack_forget()

    canvas.fit = fit
    inner.bind("<Configure>", fit)
    canvas.bind("<Configure>", fit)
    return area, canvas, inner

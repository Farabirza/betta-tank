"""The look of the windows you watch something in (matches, races, shows, training): dark purple, cream, gold.

install() sets what a widget looks like that has no colours of its own: ink on paper, like the main window
(paper.py), for the small boxes that ask something."""
import tkinter as tk
from tkinter import ttk

import paper

BG, PANEL, EDGE = "#1d1b2e", "#2a2742", "#3b3760"
CREAM, DIM, GOLD, TEAL, GREY = "#f3ead2", "#a09bbd", "#f2c14e", "#2ec4b6", "#4a4668"
GOOD, LOW, BAD = "#5cc46a", "#e8c040", "#d8504a"
FONT, BOLD = ("Segoe UI", 10), ("Segoe UI", 10, "bold")


def install(root):
    ink, page, card, line, soft = paper.INK, paper.PAPER, paper.CARD, paper.EDGE, paper.SOFT

    def opt(pattern, **kw):
        for key, value in kw.items():
            root.option_add(f"*{pattern}.{key}", value)

    opt("Toplevel", background=page)
    opt("Frame", background=page)
    opt("Label", background=page, foreground=ink, font=FONT)
    opt("Button", background=paper.GOLD, foreground=ink, activeBackground=paper.MINT, activeForeground=ink,
        disabledForeground=soft, relief="flat", borderWidth=0, font=BOLD, padX=10, padY=3)
    for kind in ("Checkbutton", "Radiobutton"):
        opt(kind, background=page, foreground=ink, activeBackground=page, activeForeground=paper.SEA,
            selectColor=card, font=FONT)
    opt("Entry", background=card, foreground=ink, insertBackground=ink, relief="flat",
        highlightThickness=1, highlightBackground=line, highlightColor=paper.SEA, font=FONT)
    opt("Spinbox", background=card, foreground=ink, font=FONT)

    opt("Menubutton", background=paper.GOLD, foreground=ink, activeBackground=paper.MINT, activeForeground=ink,
        disabledForeground=soft, relief="flat", borderWidth=0, highlightThickness=0, font=BOLD, padX=10, padY=4)

    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=BG, foreground=CREAM, fieldbackground=PANEL, font=FONT,
                 bordercolor=EDGE, lightcolor=EDGE, darkcolor=EDGE, troughcolor=PANEL)
    st.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=CREAM, rowheight=24,
                 borderwidth=0)
    st.map("Treeview", background=[("selected", TEAL)], foreground=[("selected", BG)])
    st.configure("Treeview.Heading", background=EDGE, foreground=GOLD, font=BOLD, relief="flat")
    st.map("Treeview.Heading", background=[("active", GREY)])
    st.configure("TNotebook", background=BG, borderwidth=0)
    st.configure("TNotebook.Tab", background=PANEL, foreground=CREAM, padding=(14, 5), font=BOLD)
    st.map("TNotebook.Tab", background=[("selected", TEAL)], foreground=[("selected", BG)],
           padding=[("selected", (14, 5))], expand=[("selected", (0, 0, 0, 0))], lightcolor=[("selected", TEAL)],
           bordercolor=[("selected", TEAL)])
    st.configure("TScrollbar", background=EDGE, arrowcolor=CREAM, borderwidth=0)
    st.map("TScrollbar", background=[("disabled", PANEL), ("active", GREY)], arrowcolor=[("disabled", PANEL)])
    st.configure("TCombobox", fieldbackground=PANEL, background=EDGE, foreground=CREAM)
    st.configure("TProgressbar", background=TEAL, troughcolor=PANEL)


def button(parent, text, command, enabled=True, gold=True):
    return tk.Button(parent, text=text, command=command, relief="flat", bd=0, font=BOLD, padx=10, pady=3,
                     bg=GOLD if gold and enabled else GREY, fg=BG if enabled and gold else CREAM if enabled else DIM,
                     activebackground=TEAL, activeforeground=BG, state="normal" if enabled else "disabled")


def scroller(parent, bg=BG):
    """(area to place, canvas, frame to fill): a column that scrolls when it is too tall.
    The mouse wheel is handled once, by the main window, for whichever one is under the cursor."""
    area = tk.Frame(parent, bg=bg)
    canvas = tk.Canvas(area, bg=bg, highlightthickness=0, width=10, height=10)
    bar = ttk.Scrollbar(area, orient="vertical", command=canvas.yview)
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

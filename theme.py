"""The game's look for every window: dark purple panels, cream text, gold buttons.

Installed once as Tk defaults, so each window picks it up without styling its own widgets;
anything that sets a colour itself (the speech bubble, swatches, picture frames) keeps it."""
from tkinter import ttk

BG, PANEL, EDGE = "#1d1b2e", "#2a2742", "#3b3760"
CREAM, DIM, GOLD, TEAL, GREY = "#f3ead2", "#a09bbd", "#f2c14e", "#2ec4b6", "#4a4668"
FONT, BOLD = ("Segoe UI", 10), ("Segoe UI", 10, "bold")


def install(root):
    def opt(pattern, **kw):
        for key, value in kw.items():
            root.option_add(f"*{pattern}.{key}", value)

    opt("Toplevel", background=BG)
    opt("Frame", background=BG)
    opt("Label", background=BG, foreground=CREAM, font=FONT)
    opt("Button", background=GOLD, foreground=BG, activeBackground=TEAL, activeForeground=BG,
        disabledForeground=DIM, relief="flat", borderWidth=0, font=BOLD, padX=10, padY=3)
    for kind in ("Checkbutton", "Radiobutton"):
        opt(kind, background=BG, foreground=CREAM, activeBackground=BG, activeForeground=GOLD,
            selectColor=PANEL, font=FONT)
    opt("Entry", background=PANEL, foreground=CREAM, insertBackground=CREAM, relief="flat",
        highlightThickness=1, highlightBackground=EDGE, highlightColor=TEAL, font=FONT)
    opt("Spinbox", background=PANEL, foreground=CREAM, font=FONT)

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
    st.map("TNotebook.Tab", background=[("selected", TEAL)], foreground=[("selected", BG)])
    st.configure("TScrollbar", background=EDGE, arrowcolor=CREAM, borderwidth=0)
    st.configure("TCombobox", fieldbackground=PANEL, background=EDGE, foreground=CREAM)
    st.configure("TProgressbar", background=TEAL, troughcolor=PANEL)

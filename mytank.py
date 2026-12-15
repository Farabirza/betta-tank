"""Small windows: the "My fish" list, and the name and confirm boxes."""
import tkinter as tk
from tkinter import ttk

import game as g


def box(app, title):
    """A small dialog that stays above the swimming fish."""
    d = tk.Toplevel(app.root)
    d.title(title)
    d.attributes("-topmost", True)
    d.resizable(False, False)
    d.bind("<Escape>", lambda e: d.destroy())
    app.dialogs.append(d)
    return d


def centre(app, d):
    d.update_idletasks()
    d.geometry("+%d+%d" % ((app.left + app.right - d.winfo_reqwidth()) / 2,
                           (app.top + app.bottom - d.winfo_reqheight()) / 2))
    d.focus_force()


def ask_name(app, pet, title="Rename fish"):
    d = box(app, title)
    tk.Label(d, padx=20, pady=8, text=f"Name for your {pet.type_name}:").pack()
    entry = tk.Entry(d, width=24, justify="center")
    entry.insert(0, pet.name)
    entry.select_range(0, "end")
    entry.pack(padx=20)

    def done(event=None):
        app.rename(pet, entry.get())
        d.destroy()

    d.bind("<Return>", done)
    tk.Button(d, text="OK", width=10, command=done).pack(pady=10)
    centre(app, d)
    entry.focus_force()
    d.entry, d.done = entry, done
    return d


def confirm_release(app, pet):
    d = box(app, "Release fish")
    tk.Label(d, padx=25, pady=12, text=f"Release {pet.name}, your {pet.type_name}?\n"
             "This fish and its growth are gone for good.").pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.release(pet)

    tk.Button(row, text="Release", width=10, command=yes).pack(side="left", padx=6)
    tk.Button(row, text="Keep", width=10, command=d.destroy).pack(side="left", padx=6)
    centre(app, d)
    d.yes = yes
    return d


class MyFish:
    """Every fish you own, swimming or put away."""
    COLUMNS = (("name", "Name", 130), ("type", "Type", 190), ("stage", "Stage", 75),
               ("mood", "Mood", 70), ("where", "Where", 80))

    def __init__(self, app):
        self.app = app
        sandbox = app.game.sandbox
        self.win = box(app, "Sandbox fish" if sandbox else "My fish")
        self.top = tk.Label(self.win, pady=6)
        self.top.pack()
        frame = tk.Frame(self.win)
        frame.pack(padx=10)
        self.tree = ttk.Treeview(frame, columns=[c[0] for c in self.COLUMNS], show="headings",
                                 height=9, selectmode="browse")
        for key, title, width in self.COLUMNS:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor="w")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        self.tree.config(yscrollcommand=bar.set)
        self.tree.pack(side="left")
        bar.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.buttons())
        self.tree.bind("<Double-1>", lambda e: self.toggle())

        row = tk.Frame(self.win)
        row.pack(pady=8)
        self.toggle_button = tk.Button(row, width=12, command=self.toggle)
        self.rename_button = tk.Button(row, width=12, text="Rename...",
                                       command=lambda: ask_name(app, self.picked()))
        if sandbox:                              # nothing to lose here, so no "are you sure"
            self.release_button = tk.Button(row, width=12, text="Remove",
                                            command=lambda: app.release(self.picked()))
        else:
            self.release_button = tk.Button(row, width=12, text="Release...",
                                            command=lambda: confirm_release(app, self.picked()))
        for b in (self.toggle_button, self.rename_button, self.release_button):
            b.pack(side="left", padx=4)
        self.add_button = None
        if sandbox:
            self.add_button = tk.Menubutton(row, text="Add a fish", width=12, relief="raised")
            menu = tk.Menu(self.add_button, tearoff=0)
            for key, (label, _) in g.FISH.items():
                menu.add_command(label=label, command=lambda k=key: app.add_free(k))
            self.add_button.config(menu=menu)
            self.add_button.pack(side="left", padx=4)
        tk.Checkbutton(row, text="Show names on screen", variable=app.names_choice,
                       command=app.set_show_names).pack(side="left", padx=12)

        self.pets = {}
        self.refresh()
        first = self.tree.get_children()
        if first:
            self.tree.selection_set(first[0])
        self.buttons()
        centre(app, self.win)
        self.tick()

    def alive(self):
        return bool(self.win.winfo_exists())

    def picked(self):
        chosen = self.tree.selection()
        return self.pets.get(chosen[0]) if chosen else None

    def refresh(self):
        game = self.app.game
        self.pets = {str(id(p)): p for p in game.fish}
        for row in self.tree.get_children():
            if row not in self.pets:
                self.tree.delete(row)
        for index, (row, p) in enumerate(self.pets.items()):
            values = (p.name, p.type_name, p.stage.title(), p.mood,
                      "In tank" if p.shown else "Put away")
            if not self.tree.exists(row):
                self.tree.insert("", index, iid=row, values=values)
            elif tuple(self.tree.item(row, "values")) != values:
                self.tree.item(row, values=values)
        rest = (f"Sandbox: {len(game.fish)} fish   •   free, no coins" if game.sandbox
                else f"{len(game.fish)} fish owned   •   {game.coins} coins")
        self.top.config(text=f"{len(game.tank)} of {g.MAX_FISH} places in the tank used   •   {rest}")
        self.buttons()

    def buttons(self):
        pet, game = self.picked(), self.app.game
        state = lambda ok: "normal" if ok else "disabled"
        self.toggle_button.config(text="Put away" if pet and pet.shown else "Show in tank",
                                  state=state(pet and game.can_toggle(pet)))
        self.rename_button.config(state=state(pet))
        if self.add_button:
            self.add_button.config(state=state(len(game.tank) < g.MAX_FISH))
        self.release_button.config(state=state(pet and (not pet.shown or len(game.tank) > 1)))

    def toggle(self):
        pet = self.picked()
        if pet and self.app.game.can_toggle(pet):
            self.app.set_shown(pet, not pet.shown)

    def tick(self):
        if self.alive():
            self.refresh()
            self.win.after(1000, self.tick)

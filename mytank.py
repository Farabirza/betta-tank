"""Small boxes over the tank: names, confirming, colours, fish codes and the share card."""
import base64
import io
import tkinter as tk

import contest
import genes
import pairs
import paper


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

    def dice():
        entry.delete(0, "end")
        entry.insert(0, app.game.default_name())
        entry.select_range(0, "end")

    d.bind("<Return>", done)
    row = tk.Frame(d)
    row.pack(pady=10)
    tk.Button(row, text="OK", width=10, command=done).pack(side="left", padx=4)
    tk.Button(row, text="Random name", width=12, command=dice).pack(side="left", padx=4)
    centre(app, d)
    entry.focus_force()
    d.dice = dice
    d.entry, d.done = entry, done
    return d


def forfeit(app, pet):
    """What else you lose when this fish goes."""
    game = app.game
    return (("\nIt will drop out of its tournament." if pet is game.cup_pet else "")
            + ("\nIt is guarding eggs: they will be lost." if game.clutch and pet is game.keeper else "")
            + (f"\nIt is grade {pet.grade}: a fish this good is hard to breed again."
               if pet.grade in contest.FINE and not pet.hidden and not game.sandbox else ""))


def confirm_separate(app, a, b):
    d = box(app, "Separate a pair")
    tk.Label(d, padx=25, pady=12, text=f"Separate {a.name} and {b.name}?\n"
             "They lose their bond, and only pair up again\nif you match them.  Neither takes a new\n"
             f"partner for {contest.clock(pairs.SEPARATE_REST)}.").pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.separate(a, b)

    tk.Button(row, text="Separate", width=10, command=yes).pack(side="left", padx=6)
    tk.Button(row, text="Keep", width=10, command=d.destroy).pack(side="left", padx=6)
    centre(app, d)
    d.yes = yes


def confirm_release(app, pet):
    d = box(app, "Release fish")
    tk.Label(d, padx=25, pady=12, text=f"Release {pet.name}, your {pet.type_name}?\n"
             "This fish and its growth are gone for good, without a farewell gift." + forfeit(app, pet)).pack()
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


def confirm_sell(app, pet):
    d = box(app, "Sell fish")
    tk.Label(d, padx=25, pady=12, text=f"Sell {pet.name}, your {pet.type_name},\n"
             f"for {app.game.sell_value(pet)} coins?" + forfeit(app, pet)).pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.sell(pet)

    tk.Button(row, text="Sell", width=10, command=yes).pack(side="left", padx=6)
    tk.Button(row, text="Keep", width=10, command=d.destroy).pack(side="left", padx=6)
    centre(app, d)
    d.yes = yes
    return d


def confirm_reset(app):
    d = box(app, "Reset all progress")
    game = app.game
    tk.Label(d, padx=25, pady=12, justify="left", text=(
        "Start all over with one new Veiltail?\n\n"
        f"You lose your {game.coins} coins, all {len(game.own)} of your fish, everything you bought,\n"
        "your wallpapers, trophies, Collection book, family tree and Hall of Fame,\n"
        "your aquarium's rank, and your sandbox.\n\n"
        "Your settings stay. A copy of your save is kept in the game's data folder.")).pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.reset()

    tk.Button(row, text="Reset everything", bg="#d8504a", fg="#ffffff", command=yes).pack(side="left", padx=6)
    keep = tk.Button(row, text="Keep my tank", command=d.destroy)
    keep.pack(side="left", padx=6)
    centre(app, d)
    keep.focus_set()
    d.yes = yes
    return d


def confirm_order(app, pet, order):
    d = box(app, "Customer request")
    tk.Label(d, padx=25, pady=12, text=f"Give {pet.name}, your {pet.type_name}, to the customer\n"
             f"for {app.game.order_pay(pet, order)} coins? It will be gone for good." + forfeit(app, pet)).pack()
    row = tk.Frame(d)
    row.pack(pady=(0, 12))

    def yes():
        d.destroy()
        app.fill_order(pet, order)

    tk.Button(row, text="Deliver", width=10, command=yes).pack(side="left", padx=6)
    tk.Button(row, text="Keep", width=10, command=d.destroy).pack(side="left", padx=6)
    centre(app, d)
    d.yes = yes
    return d


def ask_look(app, pet):
    """Sandbox: choose the colours and pattern of a fish."""
    d = box(app, f"Colours of {pet.name}")
    look = genes.phenotype(pet.genome)
    colours = {part: tuple(look[part]) for part in genes.COLOURS}
    grid = tk.Frame(d, padx=25, pady=12)
    grid.pack()
    swatches = {}

    def paint(part):
        swatches[part].config(bg="#%02x%02x%02x" % colours[part])

    def pick(part):
        chosen = app.pick_colour(d, colours[part])
        if chosen and d.winfo_exists():
            colours[part] = chosen
            paint(part)

    for row, (part, label) in enumerate((("body", "Body"), ("fin", "Fins"), ("accent", "Accent"))):
        tk.Label(grid, text=label).grid(row=row, column=0, sticky="w", padx=6, pady=3)
        swatches[part] = tk.Button(grid, width=12, command=lambda p=part: pick(p))
        swatches[part].grid(row=row, column=1, pady=3)
        paint(part)
    pattern = tk.StringVar(d, value=look["pattern"].title())
    tk.Label(grid, text="Pattern").grid(row=3, column=0, sticky="w", padx=6)
    tk.OptionMenu(grid, pattern, *[p.title() for p in genes.PATTERNS]).grid(row=3, column=1, sticky="we")

    def apply():
        app.set_look(pet, colours["body"], colours["fin"], colours["accent"], pattern.get().lower())
        d.destroy()

    def dice():
        new = genes.phenotype(genes.random_fish(genes.type_of(pet.genome)))
        for part in genes.COLOURS:
            colours[part] = tuple(new[part])
            paint(part)
        pattern.set(new["pattern"].title())

    row = tk.Frame(d)
    row.pack(pady=(0, 12))
    tk.Button(row, text="Randomize", width=10, command=dice).pack(side="left", padx=4)
    tk.Button(row, text="Apply", width=10, command=apply).pack(side="left", padx=4)
    centre(app, d)
    d.colours, d.pattern, d.apply, d.dice = colours, pattern, apply, dice
    return d


def ask_code(app):
    """Paste a friend's fish code to get that fish as a baby."""
    d = box(app, "Add a fish from a code")
    tk.Label(d, padx=20, pady=8, justify="left", text="Paste a fish code (it starts with BETTA-).\n"
             "The fish arrives as a baby" + (", free in the sandbox." if app.game.sandbox
                                              else ".  A rarer one costs more.")).pack()
    entry = tk.Entry(d, width=76)
    entry.pack(padx=20)
    shown = tk.Label(d, pady=6, justify="left")
    shown.pack()
    swatches = tk.Frame(d)
    swatches.pack()
    add = tk.Button(d, text="Add fish", width=12, state="disabled")
    add.pack(pady=8)
    found = {}

    def check(event=None):
        genome = genes.from_code(entry.get())
        found["genome"] = genome
        for child in swatches.winfo_children():
            child.destroy()
        price = app.game.code_price(genome) if genome else 0
        if genome:
            look = genes.phenotype(genome)
            shown.config(text=genes.title(genome) + (f"  -  {price} coins" if price else ""), font=("Segoe UI", 10, "bold"), fg=paper.INK)
            for part in ("body", "fin", "accent"):
                tk.Label(swatches, width=2, bg="#%02x%02x%02x" % tuple(look[part]), relief="solid", bd=1).pack(
                    side="left", padx=2)
        else:
            shown.config(text="" if not entry.get().strip() else "That is not a whole fish code.",
                         font=("Segoe UI", 9), fg=paper.BAD)
        add.config(state="normal" if genome and app.game.coins >= price else "disabled")

    def paste():
        try:
            text = d.clipboard_get()
        except tk.TclError:
            return
        entry.delete(0, "end")
        entry.insert(0, text.strip())
        check()

    def done(event=None):
        if found.get("genome") and app.game.coins >= app.game.code_price(found["genome"]):
            d.destroy()
            app.adopt(found["genome"])

    entry.bind("<KeyRelease>", check)
    d.bind("<Return>", done)
    add.config(command=done)
    tk.Button(d, text="Paste", width=8, command=paste).pack(before=shown)
    centre(app, d)
    entry.focus_force()
    d.entry, d.check, d.done, d.paste = entry, check, done, paste
    return d


class Share:
    """A fish's card, with its code, to send to a friend."""

    def __init__(self, app, pet, image, path):
        self.app, self.pet, self.image, self.path = app, pet, image, path
        self.win = box(app, f"Share {pet.name}")
        from PIL import Image
        small = io.BytesIO()                                              # a smooth, smaller copy to look at
        image.resize((340, 510), Image.LANCZOS).save(small, "PNG")
        self.picture = tk.PhotoImage(data=base64.b64encode(small.getvalue()))
        shown = tk.Label(self.win, image=self.picture, bd=0)
        shown.image = self.picture                      # the window outlives this object
        shown.pack(padx=14, pady=(14, 8))
        code = genes.to_code(pet.genome)
        line = tk.Frame(self.win)
        line.pack(fill="x", padx=14)
        entry = tk.Entry(line, width=34)
        entry.insert(0, code)
        entry.config(state="readonly", readonlybackground=paper.CARD, fg=paper.INK)
        entry.pack(side="left", fill="x", expand=True, ipady=3)
        tk.Button(line, text="Copy code", command=lambda: app.copy_code(pet)).pack(side="left", padx=(6, 0))
        row = tk.Frame(self.win)
        row.pack(fill="x", padx=14, pady=10)
        tk.Button(row, text="Copy picture", command=lambda: app.copy_card(image)).pack(side="left")
        tk.Button(row, text="Save picture", command=lambda: app.save_card(pet, path)).pack(side="left", padx=6)
        tk.Label(row, text="Friends add the fish with the code.", fg=paper.SOFT).pack(side="right")
        centre(app, self.win)

    def alive(self):
        return bool(self.win.winfo_exists())

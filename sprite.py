"""One small always-on-top window holding one picture; transparent pixels click through."""
import tkinter as tk

KEY = "#010203"            # this colour is invisible


class Sprite:
    hidden = False             # nothing may pop up while the tank is hidden
    tuck = None                # puts a new window behind the menus: Windows shows it in front of everything

    def __init__(self, root, image, topmost=True):
        self.win, self.topmost = tk.Toplevel(root), topmost
        self.win.withdraw()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", topmost)
        self.win.attributes("-transparentcolor", KEY)
        self.canvas = tk.Canvas(self.win, bg=KEY, highlightthickness=0, bd=0, cursor="hand2")
        self.canvas.pack()
        self.item = self.canvas.create_image(0, 0, anchor="nw")
        self.image = self.place = self.text = None
        self.size = (0, 0)
        self.head = self.text_width = 0          # room for a name above the picture
        self.offsets = {}                        # how far each letter layer was centred
        self.x = self.y = 0.0
        self.set_image(image)

    def set_image(self, image):
        if image is not self.image:
            self.image = image
            size = image.width(), image.height()
            if size != self.size:
                self.size = size
                self.layout()
            self.canvas.itemconfig(self.item, image=image)

    def set_label(self, text):
        """Write a name above the picture (None removes it)."""
        if text == self.text:
            return
        self.text, c = text, self.canvas
        c.delete("name")
        self.offsets.clear()
        self.head = self.text_width = 0
        if text:
            font = ("Segoe UI", 9, "bold")
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 1), (0, 0)):   # outline, then letters
                c.create_text(dx, dy, text=text, font=font, anchor="n", tags="name", justify="center",
                              fill="#161226" if dx or dy else "#fff3d0")
            x0, y0, x1, y1 = c.bbox("name")
            self.head, self.text_width = y1 - y0, x1 - x0
        self.layout()

    def layout(self):
        """Fit the window around the picture and the name."""
        width = max(self.size[0], self.text_width)
        self.canvas.config(width=width, height=self.size[1] + self.head)
        self.canvas.coords(self.item, (width - self.size[0]) // 2, self.head)
        for item in self.canvas.find_withtag("name"):
            self.canvas.move(item, width // 2 - self.offsets.get(item, 0), 0)
            self.offsets[item] = width // 2
        self.place = self.place and ()
        if self.place is not None:
            self.move(self.x, self.y)

    def move(self, x, y):
        """(x, y) is the centre of the picture."""
        self.x, self.y = x, y
        w, h = max(self.size[0], self.text_width), self.size[1]
        place = (w, h + self.head, int(x - w / 2), int(y - h / 2) - self.head)
        if place != self.place:
            shown = self.place is not None or self.win.state() == "normal"
            self.place = place
            if not shown and not Sprite.hidden:
                if self.topmost and Sprite.tuck:       # out of sight until it is in its place in the pile
                    self.win.geometry("%dx%d+-9000+-9000" % place[:2])
                    self.win.deiconify()
                    self.win.update_idletasks()
                    Sprite.tuck(self.handle)
                else:
                    self.win.deiconify()
            self.win.geometry("%dx%d+%d+%d" % place)

    @property
    def handle(self):
        """The window, as Windows knows it."""
        return int(self.win.frame(), 16)

    def destroy(self):
        self.win.destroy()

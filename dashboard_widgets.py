"""Tk controls used by the desktop overview. All device writes go through the GUI."""

import tkinter as tk
from tkinter import font
from collections import deque

from PIL import ImageTk

from dashboard_art import mix, sparkline, symbol
from port_modes import mode_label, summary


def face(size, bold=False):
    return ("Segoe UI", -size, "bold" if bold else "normal")


def rounded(canvas, x, y, w, h, r, fill, outline=""):
    r = min(r, h/2, w/2)
    points = (x+r, y, x+w-r, y, x+w, y, x+w, y+r,
              x+w, y+h-r, x+w, y+h, x+w-r, y+h, x+r, y+h,
              x, y+h, x, y+h-r, x, y+r, x, y)
    canvas.create_polygon(points, smooth=True, splinesteps=20, fill=fill, outline=outline)


def label(parent, text="", size=15, bold=False, color=None, **options):
    return tk.Label(parent, text=text, font=face(size, bold), bd=0, padx=0, pady=0,
                    background=parent["bg"], fg=color or parent.palette["text"], **options)


def icon(parent, name, color, size=22):
    widget = label(parent)
    set_icon(widget, name, color, size)
    return widget


def set_icon(widget, name, color, size):
    widget.photo = ImageTk.PhotoImage(symbol(name, color, size), master=widget)
    widget.configure(image=widget.photo)


class Action(tk.Canvas):
    """Focusable icon/text button, including the power switch variant."""

    def __init__(self, parent, command, text="", glyph=None, *, outlined=False,
                 active=False, size=16, color=None):
        super().__init__(parent, bg=parent["bg"], highlightthickness=0, bd=0,
                         takefocus=True, cursor="hand2", width=1, height=1)
        self.palette = parent.palette
        self.command = command
        self.text = text
        self.glyph = glyph
        self.outlined = outlined
        self.active = active
        self.size = size
        self.color = color
        self.enabled = True
        self.hover = False
        self.focused = False
        self.bind("<Configure>", self.paint)
        self.bind("<Enter>", lambda e: self.update_state(hover=True))
        self.bind("<Leave>", lambda e: self.update_state(hover=False))
        self.bind("<FocusIn>", lambda e: self.update_state(focused=True))
        self.bind("<FocusOut>", lambda e: self.update_state(focused=False))
        self.bind("<Button-1>", self.invoke)
        self.bind("<Return>", self.invoke)
        self.bind("<space>", self.invoke)

    def invoke(self, event=None):
        if self.enabled:
            self.command()

    def update_state(self, **changes):
        if all(getattr(self, k) == v for k, v in changes.items()):
            return
        for k, v in changes.items():
            setattr(self, k, v)
        self.configure(cursor="hand2" if self.enabled else "arrow", takefocus=self.enabled)
        self.paint()

    def paint(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if min(w, h) < 4:
            return
        self.delete("all")
        p = self.palette
        fg = (self.color or p["text"]) if self.enabled else p["muted"]
        bg = p["hover"] if self.hover and self.enabled else self["bg"]
        edge = p["green"] if self.focused else p["border"] if self.outlined else ""
        rounded(self, 1, 1, w-2, h-2, 8, bg, edge)
        if self.glyph == "switch":
            fill = p["green"] if self.active else p["track"]
            if not self.enabled:
                fill = mix(bg, fill, 0.4)
            self.create_rectangle(h/2, 4, w-h/2, h-4, fill=fill, outline="")
            for center in (h/2, w-h/2):
                radius = h/2-4
                self.create_oval(center-radius, 4, center+radius, h-4, fill=fill, outline="")
            x = w-h/2 if self.active else h/2
            r = h/2-7
            self.create_oval(x-r, h/2-r, x+r, h/2+r, fill="#ffffff", outline="")
            return
        if self.glyph:
            side = min(self.size+5, h-6)
            tint = p["green"] if self.active else fg
            self.photo = ImageTk.PhotoImage(symbol(self.glyph, tint, side), master=self)
            left = (w-side)/2
            if self.text:
                left -= (font.Font(self, font=face(self.size, True)).measure(self.text)+9)/2
            self.create_image(left, h/2, image=self.photo, anchor="w")
        if self.text:
            offset = (side+9)/2 if self.glyph else 0
            self.create_text(w/2+offset, h/2, text=self.text, fill=fg, font=face(self.size, True))
        if self.active:
            self.create_line(7, h-2, w-7, h-2, width=3, fill=p["green"], capstyle="round")


class Metric(tk.Canvas):
    """One card. The sparkline contains the last 60 inventory samples."""

    def __init__(self, parent, kind, name, accent, command):
        self.palette = p = parent.palette
        super().__init__(parent, highlightthickness=0, bd=0, bg=p["surface"], cursor="hand2")
        self.accent = p[accent]
        self.samples = deque(maxlen=60)
        self.glyph = icon(self, kind, self.accent, 26)
        self.title = label(self, name, 17, True)
        self.value = label(self, "--", 36, True)
        self.source = label(self, size=12, color=p["muted"])
        self.secondary = label(self, size=12, color=p["muted"])
        self.badge = label(self, size=13, bold=True)
        self.bind("<Configure>", self.layout)
        for widget in [self, *self.winfo_children()]:
            widget.bind("<Button-1>", lambda e: command())

    def layout(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 100 or h < 100:
            return
        p = self.palette
        self.delete("all")
        self.create_rectangle(0, 0, w, h, fill=p["bg"], outline="")
        rounded(self, 1, 1, w-2, h-2, 14, p["surface"], p["border"])
        left = 16 if w < 350 else 23
        self.glyph.place(x=left, y=14)
        self.title.place(x=left+34, y=15)
        self.badge.place(x=w-left, y=16, anchor="ne")
        self.value.configure(font=face(min(49, w//7, int((h*.57-48)/1.38)), True))
        self.value.place(x=left, y=39)
        self.source.place(x=left, y=h*0.57, anchor="w")
        self.secondary.place(x=w-left, y=h*0.57, anchor="e")
        self.plot()

    def plot(self):
        w, h = self.winfo_width()-26, int(self.winfo_height()*0.29)
        if w < 60 or h < 12:
            return
        self.delete("trend")
        self.photo = ImageTk.PhotoImage(
            sparkline(list(self.samples), w, h, self.accent, self["bg"]), master=self)
        self.create_image(13, self.winfo_height()-11, anchor="sw", image=self.photo, tags="trend")

    def set_badge(self, text, color):
        bg = mix(self["bg"], color, 0.14) if text else self["bg"]
        self.badge.configure(text=f"  {text}  " if text else "", fg=color, bg=bg)


def level_at(x, width):
    """Map a bar click to levels 1 through 10. Off is a separate action."""
    return min(10, max(1, int(10*x/max(width, 1))+1))


class EquipmentRow(tk.Frame):
    def __init__(self, parent, port, name, equipment, speed, submit):
        self.palette = p = parent.palette
        super().__init__(parent, bd=0, bg=p["surface"], height=70)
        self.port = port
        self.submit = submit
        self.enabled = True
        self.last_on = 1
        self.oscillates = False
        self.pending = False
        self.settings = {}
        self.mode = Action(self, lambda: None, "Unknown", outlined=True, size=13)
        self.badge = tk.Canvas(self, bg=self["bg"], bd=0, highlightthickness=0)
        rounded(self.badge, 1, 1, 49, 37, 8, p["header"], p["border"])
        self.badge.create_text(25, 19, text=f"{port:02d}", font=face(17, True), fill=p["text"])
        self.glyph = label(self)
        self.title = label(self, size=17, bold=True, anchor="w")
        self.subtitle = label(self, size=12, color=p["muted"], anchor="w")
        self.bars = tk.Canvas(self, bg=self["bg"], bd=0, highlightthickness=0, cursor="hand2")
        self.bars.bind("<Button-1>", lambda e: self.request(level_at(e.x, self.bars.winfo_width())))
        self.bars.bind("<Configure>", self.paint)
        self.minus = Action(self, lambda: self.request(self.speed-1), glyph="minus", outlined=True)
        self.plus = Action(self, lambda: self.request(self.speed+1), glyph="plus", outlined=True)
        self.number = Action(self, self.show_levels, size=19)
        self.switch = Action(self, lambda: self.request(0 if self.speed else self.last_on), glyph="switch")
        tk.Frame(self, bg=p["border"]).place(x=0, y=0, relwidth=1, height=1)
        self.set_equipment(name, equipment)
        self.set_level(speed)
        self.bind("<Configure>", self.layout)
        self.pack(fill="x")

    def set_equipment(self, name, equipment):
        glyph = {"Humidifier": "humidifier", "Dehumidifier": "humidifier",
                 "Exhaust Fan": "exhaust", "Inline Fan": "exhaust", "Fan": "fan",
                 "Oscillating Fan": "fan", "Light": "light"}.get(equipment, "outlet")
        set_icon(self.glyph, glyph, self.palette["text"], 35)
        custom = name not in ("", f"Port {self.port}", equipment)
        self.title.configure(text=name if custom else equipment)
        self.detail = "Oscillation on device" if self.oscillates else equipment if custom else ""
        self.update_detail()

    def set_settings(self, settings):
        self.settings = settings
        self.mode.update_state(text=mode_label(settings), color=self.palette["blue"])
        self.update_detail()

    def update_detail(self):
        detail = summary(self.settings) if self.settings else self.detail
        if self.detail and detail != self.detail:
            detail += " · " + self.detail
        self.subtitle.configure(text="Updating..." if self.pending else detail)
        self.layout()

    def layout(self, event=None):
        w, y = self.winfo_width(), self.winfo_height()//2
        if w < 400:
            return
        start = round(w*0.38)
        self.badge.place(x=round(w*0.052), y=y, width=52, height=40, anchor="center")
        self.glyph.place(x=round(w*0.12), y=y, anchor="center")
        x = round(w*0.12)+32
        self.title.place(x=x, y=y-(9 if self.subtitle["text"] else 0), width=start-x-9, anchor="w")
        self.subtitle.place(x=x, y=y+13, width=start-x-9, anchor="w")
        self.mode.place(x=start, y=y, width=round(w*.132), height=35, anchor="w")
        self.bars.place(x=round(w*.53), y=y, width=round(w*.13), height=32, anchor="w")
        for widget, dx in ((self.minus, -43), (self.number, 0), (self.plus, 43)):
            widget.place(x=round(w*0.77)+dx, y=y, width=37, height=37, anchor="center")
        self.switch.place(x=round(w*0.94), y=y, width=64, height=37, anchor="center")

    def request(self, target):
        if self.enabled and 0 <= target <= 10 and target != self.speed:
            self.submit(target)

    def show_levels(self):
        menu = tk.Menu(self, tearoff=False)
        for i in range(11):
            menu.add_command(label=str(i) if i else "0  Off", command=lambda n=i: self.request(n))
        try:
            menu.tk_popup(self.number.winfo_rootx(), self.number.winfo_rooty()+35)
        finally:
            menu.destroy()

    def set_level(self, speed):
        self.speed = speed
        if speed:
            self.last_on = speed
        self.number.update_state(text=str(speed))
        self.switch.update_state(active=speed > 0)
        self.update_buttons()

    def set_enabled(self, enabled, pending=False):
        if pending != self.pending:
            self.pending = pending
            self.update_detail()
        if enabled != self.enabled:
            self.enabled = enabled
            self.update_buttons()

    def update_buttons(self):
        enabled = self.enabled
        self.minus.update_state(enabled=enabled and self.speed > 0)
        self.plus.update_state(enabled=enabled and self.speed < 10)
        self.number.update_state(enabled=enabled)
        self.switch.update_state(enabled=enabled)
        self.bars.configure(cursor="hand2" if enabled else "arrow")
        self.paint()

    def paint(self, event=None):
        self.bars.delete("all")
        width = self.bars.winfo_width()/10
        if width < 6:
            return
        p = self.palette
        for i in range(10):
            fill = p["green"] if i < self.speed else p["track"]
            if not self.enabled:
                fill = mix(self["bg"], fill, 0.55)
            rounded(self.bars, width*i+2, 10, width-4, 12, 4, fill)

"""Responsive desktop overview. The application owns cloud and scheduler state."""

import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from dashboard_art import DARK, LIGHT
from dashboard_widgets import Action, Metric, icon, label
from ports import device_choices, port_numbers


def panel(parent, color="bg", **kwargs):
    frame = tk.Frame(parent, bg=parent.palette[color], **kwargs)
    frame.palette = parent.palette
    return frame


class Dashboard(tk.Frame):
    def __init__(self, app):
        self.app = app
        self.palette = p = DARK if app.config.get("dark_mode", True) else LIGHT
        super().__init__(app.root, bg=p["bg"])
        app.root.minsize(820, 660)
        self.pack(fill="both", expand=True)
        self.logo = label(self, "Smokology", 21, True, cursor="hand2")
        try:
            with Image.open(Path(app.get_logo_path())) as original:
                logo = original.crop(original.getbbox())
                logo.thumbnail((142, 44), Image.Resampling.LANCZOS)
                self.logo.photo = ImageTk.PhotoImage(logo, master=self)
                self.logo.configure(image=self.logo.photo)
        except OSError:
            pass
        self.logo.bind("<Button-1>", lambda e: app.show_about())
        self.nav = [
            Action(self, lambda: self.viewport.yview_moveto(0), "Overview", "overview", active=True),
            Action(self, app.open_live_chart, "History", "history"),
            Action(self, app.show_scheduler_window, "Schedules", "calendar"),
            Action(self, app.show_notification_log, "Alerts", "bell"),
        ]
        self.settings = Action(self, app.show_settings_menu, glyph="settings", size=22)
        self.lines = [panel(self, "border") for _ in range(4)]
        app.device_var = tk.StringVar(self)
        self.device = label(self, size=29, bold=True, anchor="w", cursor="hand2")
        self.device.bind("<Button-1>", lambda e: self.choose_device())
        self.chevron = Action(self, self.choose_device, glyph="down", color=p["green"])
        self.status = label(self, size=15, bold=True)
        self.model = label(self, size=14, color=p["muted"], anchor="w")
        self.clock = icon(self, "clock", p["text"], 19)
        app.last_updated_label = label(self, size=14)
        self.refresh = Action(self, app.refresh_all, "Refresh", "refresh", outlined=True)

        self.cards = {}
        app.source_labels = {}
        for kind, field, title, accent in (
            ("temp", "temperature_f", "Temperature", "green"),
            ("humidity", "humidity", "Humidity", "blue"),
            ("vpd", "vpd", "VPD", "gold"),
        ):
            command = app.open_vpd_chart if kind == "vpd" else app.open_live_chart
            card = Metric(self, kind, title, accent, command)
            self.cards[kind] = card
            app.source_labels[field] = card.source
            setattr(app, "inside_" + kind + "_label", card.value)
            setattr(app, "outside_" + kind + "_label", card.secondary)

        self.heading = label(self, "Connected equipment", 21, True)
        app.alert_indicator = label(self, size=13, bold=True)
        self.count = label(self, size=16, color=p["muted"])
        self.edit = Action(self, app.show_rename_ports, glyph="edit")
        self.table = panel(self, "surface", highlightthickness=1, highlightbackground=p["border"])
        header = panel(self.table, "header", height=39)
        header.pack(fill="x")
        for title, x, anchor in [("PORT", .052, "center"), ("EQUIPMENT", .11, "w"),
                                 ("MODE", .446, "center"), ("LEVEL", .53, "w"),
                                 ("POWER", .94, "center")]:
            label(header, title, 13, True, p["muted"]).place(relx=x, rely=.5, anchor=anchor)
        self.scroll = ttk.Scrollbar(self.table)
        self.viewport = tk.Canvas(self.table, bg=p["surface"], bd=0, highlightthickness=0,
                                  yscrollcommand=self.scroll.set)
        self.scroll.configure(command=self.viewport.yview)
        self.viewport.pack(side="left", fill="both", expand=True)
        app.ports_frame = tk.Frame(self.viewport, bg=p["surface"])
        app.ports_frame.palette = p
        self.window = self.viewport.create_window(0, 0, window=app.ports_frame, anchor="nw")
        self.empty = label(self.table, "No connected equipment", color=p["muted"])
        self.viewport.bind("<Configure>", self.fit_rows)
        self.wheel_binding = app.root.bind("<MouseWheel>", self.wheel, add="+")
        self.bind("<Destroy>", lambda e: app.root.unbind("<MouseWheel>", self.wheel_binding))

        self.auto = Action(self, self.choose_refresh, glyph="down", outlined=True)
        self.alerts = Action(self, app.toggle_alerts, glyph="bell")
        self.ranges = Action(self, app.show_color_ranges, "Edit ranges", "sliders")
        self.monitor = Action(self, self.toggle_monitoring, glyph="lock")
        self.timer = Action(self, self.toggle_timer, glyph="timer", outlined=True)
        self.bind("<Configure>", self.layout)
        self.sync_toolbar()

    def layout(self, event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 400 or h < 400:
            return
        pad = max(16, (w-1540)//2)
        width = w-2*pad
        nav, head = min(80, h//12), min(120, h//9)
        card_h, title_h, foot = min(265, h//5), min(84, h//13), min(108, h//10)
        self.logo.place(x=pad+4, y=nav//2, anchor="w")
        self.lines[0].place(x=0, y=nav, relwidth=1, height=1)
        self.lines[1].place(x=pad+161, y=nav//4, width=1, height=nav//2)
        self.lines[2].place(x=w-pad-60, y=nav//4, width=1, height=nav//2)
        span = min(222, (width-240)//4)
        for i, button in enumerate(self.nav):
            button.place(x=pad+172+i*span, y=6, width=span-6, height=nav-11)
        self.settings.place(x=w-pad, y=nav//2, anchor="e", width=48, height=44)
        y = nav+head//2
        name_w = min(self.device.winfo_reqwidth()+3, width-535)
        self.device.place(x=pad+6, y=y-11, width=name_w, anchor="w")
        self.chevron.place(x=pad+name_w+10, y=y-11, width=31, height=32, anchor="w")
        self.status.place(x=pad+name_w+52, y=y-11, anchor="w")
        self.model.place(x=pad+7, y=y+18, width=width-412, anchor="w")
        self.clock.place(x=w-pad-392, y=y, anchor="w")
        self.app.last_updated_label.place(x=w-pad-360, y=y, anchor="w")
        self.refresh.place(x=w-pad, y=y, width=120, height=43, anchor="e")
        y = nav+head
        for i, card in enumerate(self.cards.values()):
            x = (width+14)*i//3
            card.place(x=pad+x, y=y, width=(width+14)*(i+1)//3-x-14, height=card_h)
        y += card_h+title_h//2
        self.heading.place(x=pad+4, y=y, anchor="w")
        self.app.alert_indicator.place(x=pad+width//2, y=y, anchor="center")
        self.count.place(x=w-pad-52, y=y, anchor="e")
        self.edit.place(x=w-pad, y=y, anchor="e", width=40, height=40)
        y += title_h//2
        self.table.place(x=pad, y=y, width=width, height=h-foot-y-15)
        self.lines[3].place(x=0, y=h-foot, relwidth=1, height=1)
        y = h-foot//2
        for button, x, size in [(self.auto, 0, 192), (self.alerts, .245, 140),
                                (self.ranges, .43, 144), (self.monitor, .62, 145)]:
            button.place(x=pad+round(x*width), y=y, anchor="w", width=size, height=44)
        self.timer.place(x=w-pad, y=y, anchor="e", width=145, height=44)

    def fit_rows(self, event=None):
        rows = self.app.ports_frame.winfo_children()
        w, h = self.viewport.winfo_width(), self.viewport.winfo_height()
        height = max(56, min(110, h//max(1, len(rows))))
        for row in rows:
            row.configure(height=height)
        total = height*len(rows)
        self.viewport.itemconfigure(self.window, width=w, height=max(1, total))
        self.viewport.configure(scrollregion=(0, 0, w, total), yscrollincrement=1)
        if total > h:
            self.scroll.pack(side="right", fill="y", before=self.viewport)
        else:
            self.scroll.pack_forget()
            self.viewport.yview_moveto(0)
        if rows:
            self.empty.place_forget()
        else:
            self.empty.place(relx=.5, rely=.6, anchor="center")

    def wheel(self, event):
        if str(event.widget).startswith(str(self.viewport)) and self.scroll.winfo_ismapped():
            self.viewport.yview_scroll(-int(event.delta/2), "units")

    def sync_device(self):
        app = self.app
        device = app.selected_device
        app.device_choices = device_choices(app.devices)
        app.device_var.set(next((name for name, key in app.device_choices.items()
                                 if key == device["devId"]), ""))
        self.device.configure(text=device.get("devName") or "Controller")
        self.chevron.update_state(enabled=len(app.device_choices) > 1 or not app.device_var.get())
        capacity = len(port_numbers(device))
        model = device.get("devModel") or (f"{capacity}-port controller" if capacity else "Controller")
        self.model.configure(text=model)
        online = (device.get("deviceInfo") or {}).get("online")
        if online in (1, "1"):
            state, color = "Online", "green"
        elif online in (0, "0") or not app.device_var.get():
            state, color = "Offline", "red"
        else:
            state, color = "Unknown", "muted"
        self.status.configure(text="●  "+state, fg=self.palette[color])
        self.count.configure(text=f"{len(app.port_controls)} of {capacity} ports")
        self.layout()

    def popup(self, button, items):
        menu = tk.Menu(self, tearoff=False)
        for title, command in items:
            menu.add_command(label=title, command=command)
        try:
            menu.tk_popup(button.winfo_rootx(), button.winfo_rooty()+button.winfo_height())
        finally:
            menu.destroy()

    def choose_device(self):
        if self.chevron.enabled:
            self.popup(self.device, [(name, lambda n=name: self.select_device(n))
                                     for name in self.app.device_choices])

    def select_device(self, name):
        self.app.device_var.set(name)
        self.app.on_device_change()

    def choose_refresh(self):
        self.popup(self.auto, [("Off" if not s else f"Every {s} seconds",
                                lambda n=s: self.app.set_refresh_rate(n)) for s in (0, 2, 5, 10)])

    def toggle_timer(self):
        if self.app.timer_end_ts:
            self.app.cancel_timer()
        else:
            self.app.set_timer()

    def paused(self):
        return str(self.app.selected_device["devId"]) in self.app.scheduler.paused

    def toggle_monitoring(self):
        if self.paused() and not self.app.scheduler.read_only:
            self.app.resume_selected_device()
        else:
            self.app.toggle_monitoring()

    def sync_toolbar(self):
        app, p = self.app, self.palette
        try:
            rate = int(app.config.get("refresh_interval_ms", 5000))/1000
        except (ValueError, TypeError):
            rate = 5
        state = f"{rate:g}s" if app.auto_refresh_active else "off"
        self.auto.update_state(text="Auto-refresh  "+state)
        enabled = app.config.get("alerts_enabled", True)
        self.alerts.update_state(text="Alerts on" if enabled else "Alerts off",
                                 color=p["green"] if enabled else p["muted"])
        locked = app.scheduler.read_only
        paused = self.paused()
        mode = "Read-only" if locked else "Paused" if paused else "Controls on"
        self.monitor.update_state(text=mode, color=p["gold"] if locked or paused else p["text"])
        text = "Set timer"
        if app.timer_end_ts:
            minutes, seconds = divmod(max(0, int(app.timer_end_ts-time.time())), 60)
            text = f"×  {minutes:02d}:{seconds:02d}"
        self.timer.update_state(text=text)

    def clear_samples(self):
        for card in self.cards.values():
            card.samples.clear()

    def record_sample(self):
        for kind, card in self.cards.items():
            card.samples.append(getattr(self.app, "latest_inside_" + kind))
            card.plot()

    def update_badge(self, kind, value, color):
        card = self.cards[kind]
        if color in ("#CC0000", "#FF8C00"):
            default_min = {"temp": 70, "humidity": 50, "vpd": .8}[kind]
            low = value < self.app.config.get(kind+"_green_min", default_min)
            card.set_badge("Low" if low else "High",
                           self.palette["red" if color == "#CC0000" else "gold"])
        else:
            card.set_badge("", card.accent)

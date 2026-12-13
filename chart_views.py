import tkinter as tk
from tkinter import ttk


class ChartViews:
    def sample_history(self):
        import time
        now = time.time()
        # Append sample if values available
        if self.latest_inside_temp is not None and self.latest_inside_humidity is not None:
            self.history['timestamps'].append(now)
            self.history['inside_temp'].append(self.latest_inside_temp)
            self.history['inside_humidity'].append(self.latest_inside_humidity)
            self.history['inside_vpd'].append(self.latest_inside_vpd if self.latest_inside_vpd is not None else float('nan'))
            # Prune older than 12 hours (43200 seconds)
            cutoff = now - 43200
            while self.history['timestamps'] and self.history['timestamps'][0] < cutoff:
                for k in ['timestamps', 'inside_temp', 'inside_humidity', 'inside_vpd']:
                    self.history[k].pop(0)
        # Redraw chart if open
        try:
            if self.chart_window and self.chart_canvas:
                self.draw_chart()
            if self.vpd_chart_window and self.vpd_chart_canvas:
                self.draw_vpd_chart()
        except Exception:
            pass
        # Reschedule next sample (30 seconds)
        self.root.after(30000, self.sample_history)

    def open_live_chart(self):
        if self.chart_window and tk.Toplevel.winfo_exists(self.chart_window):
            self.chart_window.lift()
            return
        win = tk.Toplevel(self.root)
        win.title("Live Chart – Inside Temp/Humidity/VPD (12h)")
        win.geometry("1100x500")
        controls = ttk.Frame(win)
        controls.pack(fill=tk.X, padx=10, pady=(10, 0))
        # Time window controls
        ttk.Label(controls, text="Window:").pack(side=tk.LEFT)
        self.chart_time_var = tk.IntVar(value=int(self.chart_window_sec))
        def set_window(sec):
            self.chart_window_sec = int(sec)
            self.chart_offset_sec = 0
            self.chart_time_var.set(int(sec))
            self.draw_chart()
        for label, sec in [("30m", 1800), ("2h", 7200), ("6h", 21600), ("12h", 43200)]:
            ttk.Radiobutton(controls, text=label, value=sec, variable=self.chart_time_var,
                            command=lambda s=sec: set_window(s)).pack(side=tk.LEFT, padx=4)
        # Series toggles
        ttk.Label(controls, text="   Series:").pack(side=tk.LEFT, padx=(10, 0))
        self.chart_temp_var = tk.BooleanVar(value=self.chart_show_temp)
        self.chart_hum_var = tk.BooleanVar(value=self.chart_show_humidity)
        self.chart_vpd_var = tk.BooleanVar(value=self.chart_show_vpd)
        def on_toggle():
            self.chart_show_temp = bool(self.chart_temp_var.get())
            self.chart_show_humidity = bool(self.chart_hum_var.get())
            self.chart_show_vpd = bool(self.chart_vpd_var.get())
            self.draw_chart()
        ttk.Checkbutton(controls, text="Temp", variable=self.chart_temp_var, command=on_toggle).pack(side=tk.LEFT, padx=2)
        ttk.Checkbutton(controls, text="Humidity", variable=self.chart_hum_var, command=on_toggle).pack(side=tk.LEFT, padx=2)
        ttk.Checkbutton(controls, text="VPD", variable=self.chart_vpd_var, command=on_toggle).pack(side=tk.LEFT, padx=2)

        canvas = tk.Canvas(win, width=1060, height=400, bg='white', highlightthickness=1, highlightbackground='#cccccc')
        canvas.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        self.chart_window = win
        self.chart_canvas = canvas
        # Mouse interactions for zoom/pan
        canvas.bind("<MouseWheel>", self.on_chart_zoom)
        canvas.bind("<ButtonPress-1>", self.on_chart_pan_start)
        canvas.bind("<B1-Motion>", self.on_chart_pan_move)
        canvas.bind("<Double-Button-1>", self.on_chart_reset_view)
        # Draw once on open after window is shown
        win.update_idletasks()
        self.draw_chart()

    def open_vpd_chart(self):
        if self.vpd_chart_window and tk.Toplevel.winfo_exists(self.vpd_chart_window):
            self.vpd_chart_window.lift()
            return
        win = tk.Toplevel(self.root)
        win.title("Live Chart – VPD (12h, 0–10 kPa)")
        win.geometry("1100x500")
        controls = ttk.Frame(win)
        controls.pack(fill=tk.X, padx=10, pady=(10, 0))
        ttk.Label(controls, text="Window:").pack(side=tk.LEFT)
        self.vpd_time_var = tk.IntVar(value=int(self.vpd_chart_window_sec))
        def set_window(sec):
            self.vpd_chart_window_sec = int(sec)
            self.vpd_chart_offset_sec = 0
            self.vpd_time_var.set(int(sec))
            self.draw_vpd_chart()
        for label, sec in [("30m", 1800), ("2h", 7200), ("6h", 21600), ("12h", 43200)]:
            ttk.Radiobutton(controls, text=label, value=sec, variable=self.vpd_time_var,
                            command=lambda s=sec: set_window(s)).pack(side=tk.LEFT, padx=4)

        canvas = tk.Canvas(win, width=1060, height=400, bg='white', highlightthickness=1, highlightbackground='#cccccc')
        canvas.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        self.vpd_chart_window = win
        self.vpd_chart_canvas = canvas
        canvas.bind("<MouseWheel>", self.on_vpd_zoom)
        canvas.bind("<ButtonPress-1>", self.on_vpd_pan_start)
        canvas.bind("<B1-Motion>", self.on_vpd_pan_move)
        canvas.bind("<Double-Button-1>", self.on_vpd_reset_view)
        win.update_idletasks()
        self.draw_vpd_chart()

    def draw_chart(self):
        if not (self.chart_window and self.chart_canvas):
            return
        c = self.chart_canvas
        c.delete('all')
        c.update_idletasks()
        w = max(c.winfo_width(), 1060)
        h = max(c.winfo_height(), 400)
        pad_left, pad_right, pad_top, pad_bottom = 60, 20, 20, 40
        plot_w = max(10, w - pad_left - pad_right)
        plot_h = max(10, h - pad_top - pad_bottom)
        self.chart_seconds_per_pixel = max(1e-6, self.chart_window_sec / max(plot_w, 1))
        # Axes
        c.create_rectangle(pad_left, pad_top, pad_left + plot_w, pad_top + plot_h, outline='#333333', width=2)
        ts = self.history['timestamps']
        if not ts:
            c.create_text(w/2, h/2, text='No data yet. Sampling every 30 seconds…', fill='#333333', font=('Arial', 14))
            return
        now = max(ts[-1], __import__('time').time())
        xmin = now - float(self.chart_window_sec) + self.chart_offset_sec
        xmax = now + self.chart_offset_sec
        # Build visible indices
        start_idx = 0
        while start_idx < len(ts) and ts[start_idx] < xmin:
            start_idx += 1
        xdata = ts[start_idx:]
        tdata = self.history['inside_temp'][start_idx:]
        hdata = self.history['inside_humidity'][start_idx:]
        vdata = self.history['inside_vpd'][start_idx:]
        # Primary Y range for temp/humidity (fixed 0–100 for clarity)
        primary_ymin, primary_ymax = 0, 100
        # Secondary Y range for VPD (fixed 0–10 kPa)
        vpd_ymin, vpd_ymax = 0.0, 10.0
        # Helpers
        def x_to_px(x):
            if xmax == xmin:
                return pad_left
            return pad_left + plot_w * (x - xmin) / (xmax - xmin)
        def y_to_px_primary(y):
            return pad_top + plot_h - plot_h * (y - primary_ymin) / (primary_ymax - primary_ymin)
        def y_to_px_vpd(y):
            return pad_top + plot_h - plot_h * (y - vpd_ymin) / (vpd_ymax - vpd_ymin)
        # Grid lines (4 vertical, 4 horizontal)
        for i in range(5):
            gx = pad_left + i * (plot_w / 4)
            c.create_line(gx, pad_top, gx, pad_top + plot_h, fill='#e0e0e0', width=1)
            # Time tick labels aligned to current view
            t_at = xmin + (xmax - xmin) * i / 4.0
            try:
                txt = __import__('time').strftime('%H:%M', __import__('time').localtime(t_at))
            except Exception:
                txt = str(int(t_at))
            c.create_text(gx, pad_top + plot_h + 15, text=txt, fill='#333333', font=('Arial', 9))
        for i in range(5):
            gy = pad_top + i * (plot_h / 4)
            c.create_line(pad_left, gy, pad_left + plot_w, gy, fill='#e0e0e0', width=1)
            # Primary (left) labels every 25 units from 100 to 0
            y_val = primary_ymin + (primary_ymax - primary_ymin) * (4 - i) / 4
            c.create_text(pad_left - 5, gy, anchor='e', text=f'{y_val:.0f}', fill='#333333', font=('Arial', 9))
            # Secondary (right) labels for VPD 0–10
            vpd_val = vpd_ymin + (vpd_ymax - vpd_ymin) * (4 - i) / 4
            c.create_text(pad_left + plot_w + 5, gy, anchor='w', text=f'{vpd_val:.1f} kPa', fill='#1B9E3E', font=('Arial', 9))
        # Draw series
        def draw_series(data, color):
            pts = []
            for xi, yi in zip(xdata, data):
                if yi != yi:  # NaN
                    continue
                pts.extend([x_to_px(xi), y_to_px_primary(yi)])
            if len(pts) >= 4:
                c.create_line(*pts, fill=color, width=2)
        if self.chart_show_temp:
            draw_series(tdata, '#FF6B35')     # Temp: orange
        if self.chart_show_humidity:
            draw_series(hdata, '#004E89')     # Humidity: blue
        if self.chart_show_vpd:
            pts = []
            for xi, yi in zip(xdata, vdata):
                if yi != yi:
                    continue
                pts.extend([x_to_px(xi), y_to_px_vpd(yi)])
            if len(pts) >= 4:
                c.create_line(*pts, fill='#1B9E3E', width=2)
        # X-axis label
        c.create_text(w/2, h - 10, text='Time (visible window) →', fill='#333333', font=('Arial', 10))
        # Y-axis label
        c.create_text(10, h/2, text='Temp/Humidity', fill='#333333', font=('Arial', 10), angle=90)
        c.create_text(w - 10, h/2, text='VPD (kPa)', fill='#1B9E3E', font=('Arial', 10), angle=270)
        # Legend
        c.create_rectangle(w - 230, pad_top + 5, w - 20, pad_top + 70, fill='white', outline='#333333', width=2)
        c.create_line(w - 215, pad_top + 20, w - 190, pad_top + 20, fill='#FF6B35', width=3)
        c.create_text(w - 180, pad_top + 20, anchor='w', text='Temp (°F)', fill='#333333', font=('Arial', 10, 'bold'))
        c.create_line(w - 215, pad_top + 40, w - 190, pad_top + 40, fill='#004E89', width=3)
        c.create_text(w - 180, pad_top + 40, anchor='w', text='Humidity (%)', fill='#333333', font=('Arial', 10, 'bold'))
        c.create_line(w - 215, pad_top + 60, w - 190, pad_top + 60, fill='#1B9E3E', width=3)
        c.create_text(w - 180, pad_top + 60, anchor='w', text='VPD (kPa)', fill='#333333', font=('Arial', 10, 'bold'))

    def draw_vpd_chart(self):
        if not (self.vpd_chart_window and self.vpd_chart_canvas):
            return
        import time as _time
        c = self.vpd_chart_canvas
        c.delete('all')
        c.update_idletasks()
        w = max(c.winfo_width(), 1060)
        h = max(c.winfo_height(), 400)
        pad_left, pad_right, pad_top, pad_bottom = 60, 20, 20, 40
        plot_w = max(10, w - pad_left - pad_right)
        plot_h = max(10, h - pad_top - pad_bottom)
        self.vpd_chart_seconds_per_pixel = max(1e-6, self.vpd_chart_window_sec / max(plot_w, 1))
        c.create_rectangle(pad_left, pad_top, pad_left + plot_w, pad_top + plot_h, outline='#333333', width=2)
        ts = self.history['timestamps']
        if not ts:
            c.create_text(w/2, h/2, text='No data yet. Sampling every 30 seconds…', fill='#333333', font=('Arial', 14))
            return
        now = max(ts[-1], _time.time())
        xmin = now - float(self.vpd_chart_window_sec) + self.vpd_chart_offset_sec
        xmax = now + self.vpd_chart_offset_sec
        start_idx = 0
        while start_idx < len(ts) and ts[start_idx] < xmin:
            start_idx += 1
        xdata = ts[start_idx:]
        vdata = self.history['inside_vpd'][start_idx:]
        ymin, ymax = 0.0, 10.0
        def x_to_px(x):
            if xmax == xmin:
                return pad_left
            return pad_left + plot_w * (x - xmin) / (xmax - xmin)
        def y_to_px(y):
            return pad_top + plot_h - plot_h * (y - ymin) / (ymax - ymin)
        # Vertical grid + time labels
        for i in range(5):
            gx = pad_left + i * (plot_w / 4)
            c.create_line(gx, pad_top, gx, pad_top + plot_h, fill='#e0e0e0', width=1)
            t_at = xmin + (xmax - xmin) * i / 4.0
            txt = __import__('time').strftime('%H:%M', __import__('time').localtime(t_at))
            c.create_text(gx, pad_top + plot_h + 15, text=txt, fill='#333333', font=('Arial', 9))
        # Horizontal grid: major every 0.5 (lines), minor every 0.1 (tick marks only) to reduce clutter
        step_major = 0.5
        v = ymin
        while v <= ymax + 1e-9:
            gy = y_to_px(v)
            c.create_line(pad_left, gy, pad_left + plot_w, gy, fill='#e2e2e2', width=1)
            c.create_text(pad_left - 5, gy, anchor='e', text=f'{v:.1f}', fill='#333333', font=('Arial', 9))
            v += step_major
        # Minor ticks every 0.1 without drawing full grid lines
        v = ymin
        while v <= ymax + 1e-9:
            gy = y_to_px(v)
            c.create_line(pad_left - 4, gy, pad_left, gy, fill='#b5b5b5', width=1)
            v += 0.1
        # Series line
        pts = []
        for xi, yi in zip(xdata, vdata):
            if yi != yi:
                continue
            pts.extend([x_to_px(xi), y_to_px(yi)])
        if len(pts) >= 4:
            c.create_line(*pts, fill='#1B9E3E', width=2)
        # Labels
        c.create_text(w/2, h - 10, text='Time (visible window) →', fill='#333333', font=('Arial', 10))
        c.create_text(10, h/2, text='VPD (kPa)', fill='#333333', font=('Arial', 10), angle=90)
        # Legend
        c.create_rectangle(w - 160, pad_top + 5, w - 20, pad_top + 35, fill='white', outline='#333333', width=2)
        c.create_line(w - 145, pad_top + 20, w - 120, pad_top + 20, fill='#1B9E3E', width=3)
        c.create_text(w - 110, pad_top + 20, anchor='w', text='VPD (kPa)', fill='#333333', font=('Arial', 10, 'bold'))

    def on_vpd_zoom(self, event):
        direction = -1 if event.delta > 0 else 1
        factor = 0.8 if direction == -1 else 1.25
        new_win = min(86400, max(300, self.vpd_chart_window_sec * factor))
        self.vpd_chart_window_sec = new_win
        if hasattr(self, 'vpd_time_var'):
            self.vpd_time_var.set(int(new_win))
        self.draw_vpd_chart()

    def on_vpd_pan_start(self, event):
        self.vpd_chart_pan_last_x = event.x

    def on_vpd_pan_move(self, event):
        if self.vpd_chart_pan_last_x is None or self.vpd_chart_seconds_per_pixel is None:
            return
        dx = event.x - self.vpd_chart_pan_last_x
        self.vpd_chart_pan_last_x = event.x
        self.vpd_chart_offset_sec -= dx * self.vpd_chart_seconds_per_pixel
        self.vpd_chart_offset_sec = max(-86400, min(86400, self.vpd_chart_offset_sec))
        self.draw_vpd_chart()

    def on_vpd_reset_view(self, event=None):
        self.vpd_chart_offset_sec = 0
        self.draw_vpd_chart()

    def on_chart_zoom(self, event):
        direction = -1 if event.delta > 0 else 1
        factor = 0.8 if direction == -1 else 1.25
        new_win = min(86400, max(300, self.chart_window_sec * factor))
        self.chart_window_sec = new_win
        self.chart_time_var.set(int(new_win))
        self.draw_chart()

    def on_chart_pan_start(self, event):
        self.chart_pan_last_x = event.x

    def on_chart_pan_move(self, event):
        if self.chart_pan_last_x is None or self.chart_seconds_per_pixel is None:
            return
        dx = event.x - self.chart_pan_last_x
        self.chart_pan_last_x = event.x
        self.chart_offset_sec -= dx * self.chart_seconds_per_pixel
        self.chart_offset_sec = max(-86400, min(86400, self.chart_offset_sec))
        self.draw_chart()

    def on_chart_reset_view(self, event=None):
        self.chart_offset_sec = 0
        self.draw_chart()

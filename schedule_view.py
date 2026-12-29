import tkinter as tk
import threading
from tkinter import ttk, messagebox
from ports import device_choices, port_numbers
from port_modes import (MODES, mode_label, mode_block, number, triggers, schedule,
                        summary, group_rules, vpd_triggers)
from scheduler import ScheduleAction, ScheduleFrequency


class ScheduleView:
    def refresh_controller_settings(self, done=None, port_number=None):
        """Read settings outside Tk. Ignore older results across sessions and writes."""
        device = self.selected_device
        client = self.client
        device_id = device["devId"]
        rows = dict(self.port_controls)
        if port_number is not None:
            rows = {port_number: rows[port_number]}
        token = object()
        self.settings_refresh = token

        def apply(results, groups):
            if self.client is not client:
                return
            if (self.settings_refresh is not token or not self.selected_device
                    or self.selected_device["devId"] != device_id):
                if done:
                    done(False)
                return
            self.controller_groups = groups
            for port, settings in results.items():
                if (self.port_controls.get(port) is rows[port]
                        and (device_id, port) not in self.port_update_locks):
                    rows[port]["row"].set_settings(settings)
            if done:
                done(True)
            self.root.event_generate("<<ControllerSettingsUpdated>>", when="tail")

        def read():
            results = {}
            for port in rows:
                try:
                    settings = client.get_port_settings(device_id, port)
                    results[port] = settings if isinstance(settings, dict) else {}
                except Exception:
                    results[port] = {}
            try:
                groups = client.get_automation_groups(device_id, device.get("devType"))
            except Exception:
                groups = None
            self.root.after(0, apply, results, groups)

        threading.Thread(target=read, daemon=True).start()

    def show_port_mode(self, port):
        row = self.port_controls[port]["row"]
        device = self.selected_device
        device_id = device["devId"]
        win = tk.Toplevel(self.root)
        win.title(f"Port {port} · Controller settings")
        win.transient(self.root)
        win.grab_set()
        body = ttk.Frame(win, padding=20)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text=f"Port {port}   {row.title['text']}", font=("Segoe UI", 15, "bold")).pack(anchor="w")
        info = ttk.Label(body, text="Reading controller settings…", wraplength=465)
        info.pack(anchor="w", pady=12)
        buttons = ttk.Frame(body)
        buttons.pack(fill="x")

        def current():
            return (win.winfo_exists() and self.selected_device
                    and self.selected_device["devId"] == device_id
                    and self.port_controls.get(port, {}).get("row") is row)

        def change(target, settings):
            if not current() or not row.enabled or row.settings is not settings:
                messagebox.showwarning("Settings changed", "Reopen this port to review its current mode.", parent=win)
                return
            detail = summary(dict(settings, atType=target))
            if target in (1, 2):
                level = settings["onSpead" if target == 2 else "offSpead"]
                detail = f"Saved level {level}"
            if not messagebox.askyesno(
                    "Change controller mode",
                    f"Switch port {port} from {mode_label(settings)} to {MODES[target]}?\n\n"
                    f"{detail}\n\nThis replaces the active mode immediately. "
                    "Desktop schedules may still override it.", parent=win, default="no"):
                return
            if current() and row.enabled and row.settings is settings:
                win.destroy()
                self.set_port_mode(port, target, settings)

        def render(fresh):
            if not win.winfo_exists():
                return
            if not fresh or not current():
                info.configure(text="Port changed. Close and reopen its settings.")
                return
            s = row.settings
            rules = group_rules(self.controller_groups, port)
            lines = [f"Current mode   {mode_label(s)}    ·    Live level {row.speed}",
                     f"Saved on / off levels   {s.get('onSpead', '—')} / {s.get('offSpead', '—')}",
                     "Saved Auto triggers   " + (triggers(s) or "None reported"),
                     "Saved schedule   " + (schedule(s) or "None reported"),
                     "VPD triggers   " + (vpd_triggers(s) or "None reported"),
                     "Advanced rules   " + ("\n".join(rules) or "None reported"),
                     "", "Times use the controller clock. Only the current mode is active."]
            if not row.enabled or row.pending:
                lines.append("Controls locked. Check the dashboard status.")
            elif mode_block(s, 2):
                lines.append(mode_block(s, 2))
            info.configure(text="\n".join(lines))
            for target in (3, 2, 1, 7):
                available = row.enabled and not mode_block(s, target) and number(s.get("atType")) != target
                ttk.Button(buttons, text=MODES[target], state="normal" if available else "disabled",
                           command=lambda t=target: change(t, s)).pack(side="left", padx=3)

        ttk.Button(body, text="Close", command=win.destroy).pack(anchor="e", pady=(12, 0))
        self.refresh_controller_settings(render, port)

    def show_scheduler_window(self):
        """Show automation scheduler window."""
        win = tk.Toplevel(self.root)
        win.title("Automation Scheduler")
        win.geometry("1050x700")
        device_id = self.selected_device["devId"]
        controller = ttk.LabelFrame(win, text="Controller settings · controller local time", padding=8)
        controller.pack(fill="x", padx=10, pady=(10, 0))
        cols = ("Port", "Equipment", "Mode", "Current settings", "Saved schedule", "Advanced rules")
        modes = ttk.Treeview(controller, columns=cols, show="headings", height=6)
        for name, width in zip(cols, (55, 145, 105, 245, 175, 248)):
            modes.heading(name, text=name)
            modes.column(name, width=width, minwidth=45)
        scroll = ttk.Scrollbar(controller, command=modes.yview)
        modes.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        modes.pack(fill="x")
        hint = ttk.Label(controller, text="Double-click a port for saved triggers and mode controls.")
        hint.pack(anchor="w", pady=(6, 0))

        def show_modes(fresh=True):
            if not win.winfo_exists():
                return
            modes.delete(*modes.get_children())
            if not fresh or not self.selected_device or self.selected_device["devId"] != device_id:
                hint.configure(text="Controller changed. Reopen Schedules.")
                return
            hint.configure(text="Double-click a port for saved triggers and mode controls.")
            for port, control in self.port_controls.items():
                row = control["row"]
                s = row.settings
                groups = group_rules(self.controller_groups, port)
                modes.insert("", "end", iid=str(port), values=(
                    port, row.title["text"], mode_label(s), summary(s), schedule(s) or "—",
                    " / ".join(groups) or "—"))

        def inspect(event):
            item = modes.identify_row(event.y)
            if (item and self.selected_device and self.selected_device["devId"] == device_id
                    and int(item) in self.port_controls):
                self.show_port_mode(int(item))

        modes.bind("<Double-1>", inspect)
        binding = self.root.bind("<<ControllerSettingsUpdated>>", lambda event: show_modes(), add="+")
        win.bind("<Destroy>", lambda event: self.root.unbind("<<ControllerSettingsUpdated>>", binding)
                 if event.widget is win else None)
        show_modes()
        if self.selected_device.get("devType") is not None:
            self.refresh_controller_settings()

        # Header
        header_frame = ttk.Frame(win)
        header_frame.pack(fill=tk.X, padx=10, pady=10)
        ttk.Label(header_frame, text="Desktop actions",
                 font=("Arial", 14, "bold")).pack(side=tk.LEFT)

        # Buttons
        btn_frame = ttk.Frame(header_frame)
        btn_frame.pack(side=tk.RIGHT)

        def refresh_list():
            """Refresh the scheduler list."""
            tree.delete(*tree.get_children())
            for action in self.scheduler.get_all_actions():
                status = "✓ Enabled" if action.enabled else "✗ Disabled"
                if action.enabled and self.scheduler.read_only:
                    status = "Read-only"
                elif action.enabled and str(action.device_id) in self.scheduler.paused:
                    status = "Paused"
                tree.insert('', 'end', iid=action.action_id, values=(
                    action.action_id[:8],
                    action.description or f"Port {action.port}",
                    action.action_type.replace('_', ' ').title(),
                    f"{action.frequency.value.title()}",
                    action.trigger_value or "N/A",
                    status
                ))

        def add_action():
            """Open dialog to add new scheduled action."""
            dialog = tk.Toplevel(win)
            dialog.title("Add Scheduled Action")
            dialog.geometry("500x550")

            frame = ttk.Frame(dialog, padding="20")
            frame.pack(fill=tk.BOTH, expand=True)

            # Description
            ttk.Label(frame, text="Description:", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky=tk.W, pady=5)
            desc_var = tk.StringVar()
            ttk.Entry(frame, textvariable=desc_var, width=40).grid(row=0, column=1, sticky=tk.EW, pady=5)

            # Device & Port
            ttk.Label(frame, text="Device:", font=("Arial", 10, "bold")).grid(row=1, column=0, sticky=tk.W, pady=5)
            choices = device_choices(self.devices)
            device_names = list(choices)
            selected = self.selected_device.get("devId")
            device_var = tk.StringVar(value=next((k for k, v in choices.items() if v == selected), ""))
            device_combo = ttk.Combobox(frame, textvariable=device_var, values=device_names, state="readonly", width=37)
            device_combo.grid(row=1, column=1, sticky=tk.EW, pady=5)

            ttk.Label(frame, text="Port:", font=("Arial", 10, "bold")).grid(row=2, column=0, sticky=tk.W, pady=5)
            port_var = tk.StringVar()
            port_combo = ttk.Combobox(frame, textvariable=port_var, state="readonly", width=10)
            port_combo.grid(row=2, column=1, sticky=tk.W, pady=5)

            def available_ports():
                device_id = choices.get(device_var.get())
                device = next((d for d in self.devices if d.get("devId") == device_id), {})
                return port_numbers(device)

            def refresh_ports(event=None):
                numbers = available_ports()
                port_combo.configure(values=numbers)
                port_var.set(str(numbers[0]) if numbers else "")

            device_combo.bind("<<ComboboxSelected>>", refresh_ports)
            refresh_ports()

            # Action
            ttk.Label(frame, text="Action:", font=("Arial", 10, "bold")).grid(row=3, column=0, sticky=tk.W, pady=5)
            action_var = tk.StringVar(value="turn_on")
            action_combo = ttk.Combobox(frame, textvariable=action_var,
                                        values=["turn_on", "turn_off", "set_speed"],
                                        state="readonly", width=37)
            action_combo.grid(row=3, column=1, sticky=tk.EW, pady=5)

            # Speed (for set_speed)
            ttk.Label(frame, text="Speed (0-10):", font=("Arial", 10, "bold")).grid(row=4, column=0, sticky=tk.W, pady=5)
            speed_var = tk.IntVar(value=5)
            speed_spin = ttk.Spinbox(frame, from_=0, to=10, textvariable=speed_var, width=10)
            speed_spin.grid(row=4, column=1, sticky=tk.W, pady=5)

            # Trigger Type
            ttk.Label(frame, text="Trigger Type:", font=("Arial", 10, "bold")).grid(row=5, column=0, sticky=tk.W, pady=5)
            trigger_var = tk.StringVar(value="time")
            trigger_combo = ttk.Combobox(frame, textvariable=trigger_var,
                                        values=["time", "range"], state="readonly", width=37)
            trigger_combo.grid(row=5, column=1, sticky=tk.EW, pady=5)

            # Trigger Value
            ttk.Label(frame, text="Trigger (HH:MM:SS or HH:MM-HH:MM):", font=("Arial", 10, "bold")).grid(row=6, column=0, sticky=tk.W, pady=5)
            trigger_value_var = tk.StringVar(value="12:00:00")
            ttk.Entry(frame, textvariable=trigger_value_var, width=40).grid(row=6, column=1, sticky=tk.EW, pady=5)

            # Frequency
            ttk.Label(frame, text="Frequency:", font=("Arial", 10, "bold")).grid(row=7, column=0, sticky=tk.W, pady=5)
            freq_var = tk.StringVar(value="daily")
            freq_combo = ttk.Combobox(frame, textvariable=freq_var,
                                      values=["once", "daily", "weekly", "monthly"],
                                      state="readonly", width=37)
            freq_combo.grid(row=7, column=1, sticky=tk.EW, pady=5)

            ttk.Frame(frame).grid(row=8)  # Spacer

            def save_action():
                try:
                    import uuid
                    device_id = choices.get(device_var.get())
                    if not device_id or not port_var.get() or int(port_var.get()) not in available_ports():
                        raise ValueError("Select an available port on the chosen controller.")

                    action = ScheduleAction(
                        action_id=str(uuid.uuid4())[:8],
                        device_id=device_id,
                        port=int(port_var.get()),
                        action_type=action_var.get(),
                        action_value=speed_var.get() if action_var.get() == "set_speed" else None,
                        trigger_type=trigger_var.get(),
                        trigger_value=trigger_value_var.get(),
                        frequency=ScheduleFrequency(freq_var.get()),
                        enabled=True,
                        description=desc_var.get()
                    )

                    action.validate()
                    self.scheduler.add_action(action)
                    messagebox.showinfo("Success", "Scheduled action added!")
                    dialog.destroy()
                    refresh_list()
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to add action: {str(e)}")

            ttk.Button(frame, text="Save Action", command=save_action).grid(row=9, column=0, columnspan=2, pady=20)

        def delete_action():
            """Delete selected action."""
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("Warning", "Please select an action to delete")
                return

            action_id = selected[0]
            if messagebox.askyesno("Confirm", f"Delete action {action_id}?"):
                self.scheduler.remove_action(action_id)
                refresh_list()

        def toggle_action():
            """Enable/disable selected action."""
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("Warning", "Please select an action")
                return

            action_id = selected[0]
            action = self.scheduler.get_action(action_id)
            if action:
                if action.enabled:
                    self.scheduler.disable_action(action_id)
                else:
                    self.scheduler.enable_action(action_id)
                refresh_list()

        ttk.Button(btn_frame, text="➕ Add Action", command=add_action).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="🗑️ Delete", command=delete_action).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="⏸️ Toggle", command=toggle_action).pack(side=tk.LEFT, padx=5)
        def refresh_all():
            refresh_list()
            show_modes()
            if self.selected_device and self.selected_device["devId"] == device_id:
                self.refresh_controller_settings()

        ttk.Button(btn_frame, text="🔄 Refresh", command=refresh_all).pack(side=tk.LEFT, padx=5)

        # Treeview for actions
        columns = ('ID', 'Description', 'Action', 'Frequency', 'Trigger', 'Status')
        tree = ttk.Treeview(win, columns=columns, show='headings', height=20)

        tree.column('ID', width=60, minwidth=60)
        tree.column('Description', width=200, minwidth=150)
        tree.column('Action', width=100, minwidth=80)
        tree.column('Frequency', width=100, minwidth=80)
        tree.column('Trigger', width=150, minwidth=120)
        tree.column('Status', width=100, minwidth=80)

        tree.heading('ID', text='ID')
        tree.heading('Description', text='Description')
        tree.heading('Action', text='Action')
        tree.heading('Frequency', text='Frequency')
        tree.heading('Trigger', text='Trigger')
        tree.heading('Status', text='Status')

        # Scrollbar
        scrollbar = ttk.Scrollbar(win, orient='vertical', command=tree.yview)
        tree.configure(yscroll=scrollbar.set)

        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=10)

        # Initial load
        refresh_list()

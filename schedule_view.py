import tkinter as tk
from tkinter import ttk, messagebox
from scheduler import ScheduleAction, ScheduleFrequency


class ScheduleView:
    def show_scheduler_window(self):
        """Show automation scheduler window."""
        win = tk.Toplevel(self.root)
        win.title("Automation Scheduler")
        win.geometry("1000x600")

        # Header
        header_frame = ttk.Frame(win)
        header_frame.pack(fill=tk.X, padx=10, pady=10)
        ttk.Label(header_frame, text="Scheduled Actions",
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
            device_names = [d.get('devName', f"Device {i+1}") for i, d in enumerate(self.devices)]
            device_var = tk.StringVar(value=device_names[0] if device_names else "")
            device_combo = ttk.Combobox(frame, textvariable=device_var, values=device_names, state="readonly", width=37)
            device_combo.grid(row=1, column=1, sticky=tk.EW, pady=5)

            ttk.Label(frame, text="Port:", font=("Arial", 10, "bold")).grid(row=2, column=0, sticky=tk.W, pady=5)
            port_var = tk.IntVar(value=1)
            port_spin = ttk.Spinbox(frame, from_=1, to=4, textvariable=port_var, width=10)
            port_spin.grid(row=2, column=1, sticky=tk.W, pady=5)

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
                    # Find device ID from name
                    device_id = None
                    for device in self.devices:
                        if device.get('devName', '') == device_var.get():
                            device_id = device.get('devId')
                            break

                    if not device_id:
                        messagebox.showerror("Error", "Please select a device")
                        return

                    action = ScheduleAction(
                        action_id=str(uuid.uuid4())[:8],
                        device_id=device_id,
                        port=port_var.get(),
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
        ttk.Button(btn_frame, text="🔄 Refresh", command=refresh_list).pack(side=tk.LEFT, padx=5)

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

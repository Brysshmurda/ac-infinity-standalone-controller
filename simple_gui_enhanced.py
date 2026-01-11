"""
AC Infinity GUI Controller - Enhanced Version
Features: Alerts, Auto-start, Multi-device, Custom Labels, System Tray, Dark Mode
         Single Instance, Notification Logging, Automation Scheduling
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from tkinter.scrolledtext import ScrolledText
import threading
import json
import os
from datetime import datetime
import time
from ac_infinity_client import ACInfinityClient
from device_manager import DeviceController, SensorMonitor
from instance_manager import SingleInstanceManager
from notification_manager import NotificationManager
from scheduler import Scheduler, ScheduleAction, ScheduleFrequency
import pystray
from PIL import Image, ImageDraw
import winreg

# Optional toast notifications (Windows 10/11)
try:
    from win10toast import ToastNotifier
except ImportError:
    ToastNotifier = None


class Config:
    """Configuration management."""
    CONFIG_FILE = "ac_infinity_config.json"
    
    @staticmethod
    def load():
        """Load configuration from file."""
        if os.path.exists(Config.CONFIG_FILE):
            try:
                with open(Config.CONFIG_FILE, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {
            'port_labels': {},
            'dark_mode': False,
            'auto_refresh': True,
            'refresh_interval_ms': 5000,
            'start_minimized': False,
            'window_geometry': None,
            'temp_alert_low': 65,
            'temp_alert_high': 85,
            'humidity_alert_low': 40,
            'humidity_alert_high': 70,
            'alerts_enabled': True,
            # Temperature color ranges (F)
            'temp_green_min': 70,
            'temp_green_max': 80,
            'temp_yellow_min': 65,
            'temp_yellow_max': 85,
            # Humidity color ranges (%)
            'humidity_green_min': 50,
            'humidity_green_max': 65,
            'humidity_yellow_min': 40,
            'humidity_yellow_max': 75,
            # VPD color ranges (kPa)
            'vpd_green_min': 0.8,
            'vpd_green_max': 1.2,
            'vpd_yellow_min': 0.6,
            'vpd_yellow_max': 1.5
        }
    
    @staticmethod
    def save(config):
        """Save configuration to file."""
        try:
            with open(Config.CONFIG_FILE, 'w') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            print(f"Error saving config: {e}")


class SimplifiedACInfinityGUI:
    """Simplified GUI for AC Infinity device control."""
    
    def __init__(self, root):
        self.root = root
        self.root.title("AC Infinity Controller")
        self.root.state('zoomed')  # Open in fullscreen on Windows
        
        # Load config
        self.config = Config.load()
        # Restore window geometry if saved
        try:
            geom = self.config.get('window_geometry')
            if geom:
                self.root.geometry(geom)
        except Exception:
            pass
        
        self.client = None
        self.controller = None
        self.monitor = None
        self.devices = []
        self.selected_device = None
        self.port_controls = {}
        self.last_port_speeds = {}
        self.pending_updates = {}
        self.last_api_request = {}
        self.port_update_locks = {}  # Track which ports are being updated (prevent auto-refresh overwrite)
        self.auto_refresh_active = False
        self.tray_icon = None
        self.log_entries = []  # in-memory session logs
        self.log_viewer = None
        self.toaster = ToastNotifier() if 'ToastNotifier' in globals() and ToastNotifier else None
        
        # Initialize managers for new features
        self.notification_manager = NotificationManager("notification_log.json")
        self.scheduler = Scheduler("schedules.json")
        self.instance_manager = SingleInstanceManager("AC_Infinity_Controller")
        self.last_closed_notification_ids = []  # Track recently closed notifications
        self.last_alert_time = 0  # Timestamp of last alert notification
        self.alert_cooldown_seconds = 300  # 5 minutes between repeat alerts
        
        # Check single instance before continuing with UI initialization
        if not self.check_single_instance():
            return  # Exit if another instance is already running
        self.chart_window = None
        self.chart_canvas = None
        self.history = {
            'timestamps': [],
            'inside_temp': [],
            'inside_humidity': [],
            'inside_vpd': []
        }
        self.latest_inside_temp = None
        self.latest_inside_humidity = None
        self.latest_inside_vpd = None
        self.latest_outside_temp = None
        self.latest_outside_humidity = None
        self.latest_outside_vpd = None
        # Last values for trend arrows
        self.trend_last_values = {
            'inside_temp': None,
            'inside_humidity': None,
            'inside_vpd': None,
            'outside_temp': None,
            'outside_humidity': None,
            'outside_vpd': None
        }
        self.chart_window_sec = 43200
        self.chart_offset_sec = 0
        self.chart_pan_last_x = None
        self.chart_seconds_per_pixel = None
        self.chart_show_temp = True
        self.chart_show_humidity = True
        self.chart_show_vpd = True
        self.last_alert_message = None
        # Timer
        self.timer_after_id = None
        self.timer_end_ts = None
        self.timer_label = None
        self.legend_timer_label = None
        # Secondary VPD-only chart
        self.vpd_chart_window = None
        # Remember Me state
        self.remember_me = False
        self.vpd_chart_canvas = None
        self.vpd_chart_window_sec = 43200
        self.vpd_chart_offset_sec = 0
        self.vpd_chart_pan_last_x = None
        self.vpd_chart_seconds_per_pixel = None
        # Cached tray title helper
        self._tray_title_cache = "AC Infinity Controller"
        
        # Alert tracking
        self.alert_states = {
            'temp_low': False,
            'temp_high': False,
            'humidity_low': False,
            'humidity_high': False
        }
        
        # Apply theme
        self.apply_theme()
        
        # Setup system tray
        self.setup_tray()
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        # Start 30s sampler for history
        self.root.after(30000, self.sample_history)
        # Start 1s timer tick updater
        self.root.after(1000, self._timer_tick)
        
        # Check for saved credentials and auto-login
        if self.config.get('remember_me', False) and self.config.get('saved_email') and self.config.get('saved_password'):
            self.attempt_auto_login()
        else:
            self.create_login_screen()

    def attempt_auto_login(self):
        """Attempt automatic login with saved credentials."""
        try:
            email = self.config.get('saved_email')
            password = self.config.get('saved_password')
            
            self.client = ACInfinityClient(email, password)
            self.client.login()
            self.controller = DeviceController(self.client)
            self.monitor = SensorMonitor(self.client)
            self.devices = self.client.get_devices()
            
            if self.devices:
                self.remember_me = True
                self.selected_device = self.devices[0]
                self.create_main_interface()
                # Always keep live updates on
                self.config['auto_refresh'] = True
                Config.save(self.config)
                self.start_auto_refresh()
                # Honor start minimized preference after auto-login
                if self.config.get('start_minimized', False):
                    self.hide_window()
                self.log("Auto-login successful")
            else:
                self.log("Auto-login failed: No devices found")
                self.create_login_screen()
        except Exception as e:
            self.log(f"Auto-login failed: {e}")
            # Clear invalid credentials and show login screen
            self.config.pop('saved_email', None)
            self.config.pop('saved_password', None)
            self.config['remember_me'] = False
            Config.save(self.config)
            self.create_login_screen()

    def check_single_instance(self):
        """
        Check if another instance is already running.
        If yes, show the other instance's window in fullscreen and exit this one.
        
        Returns:
            True if this is the first instance, False if another is running
        """
        if not self.instance_manager.acquire_lock():
            # Another instance is running - try to bring it to focus
            try:
                import ctypes
                import subprocess
                
                # Find the other instance's window and bring it to foreground
                subprocess.run(['tasklist'], capture_output=True)
                
                # Use Windows API to find and activate window
                hwnd = ctypes.windll.user32.FindWindowW(None, "AC Infinity Controller")
                if hwnd:
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
                    ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE = 3
                    
                messagebox.showinfo(
                    "Already Running",
                    "AC Infinity Controller is already running.\n\n"
                    "The existing window has been brought to focus."
                )
            except Exception as e:
                messagebox.showinfo(
                    "Already Running",
                    "AC Infinity Controller is already running in another window."
                )
            
            # Exit this instance
            self.root.quit()
            return False
        
        return True

    def get_logo_path(self):
        """Get path to logo.png (works for both script and frozen EXE)."""
        import sys
        if getattr(sys, 'frozen', False):
            # Running as EXE
            base_path = sys._MEIPASS
        else:
            # Running as script
            base_path = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(base_path, 'logo.png')

    def open_config_file(self):
        """Open the JSON config file in the default editor."""
        try:
            path = os.path.abspath(Config.CONFIG_FILE)
            if not os.path.exists(path):
                # Ensure file exists
                Config.save(self.config)
            os.startfile(path)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open config: {e}")

    def open_app_folder(self):
        """Open the application folder in Explorer."""
        try:
            os.startfile(os.path.abspath('.'))
        except Exception as e:
            messagebox.showerror("Error", f"Failed to open folder: {e}")

    def copy_device_id(self):
        """Copy current device ID to clipboard."""
        try:
            if not self.selected_device:
                messagebox.showinfo("Info", "No device selected yet.")
                return
            dev_id = self.selected_device.get('devId')
            if not dev_id:
                messagebox.showinfo("Info", "Current device has no ID.")
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(str(dev_id))
            messagebox.showinfo("Copied", "Device ID copied to clipboard.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to copy device ID: {e}")

    def show_about(self):
        """Show About dialog with logo."""
        about = tk.Toplevel(self.root)
        about.title("About")
        about.geometry("400x300")
        about.resizable(False, False)
        
        try:
            logo_path = self.get_logo_path()
            self.log(f"About dialog: loading logo from {logo_path}")
            if os.path.exists(logo_path):
                from PIL import ImageTk
                logo_img = Image.open(logo_path)
                logo_img.thumbnail((300, 100), Image.Resampling.LANCZOS)
                logo_photo = ImageTk.PhotoImage(logo_img)
                logo_label = ttk.Label(about, image=logo_photo)
                logo_label.image = logo_photo  # Keep reference
                logo_label.pack(pady=20)
                self.log("About dialog: logo loaded successfully")
            else:
                self.log(f"About dialog: logo file not found at {logo_path}")
        except Exception as e:
            self.log(f"About dialog: error loading logo: {e}")
            import traceback
            self.log(f"Traceback: {traceback.format_exc()}")
        
        ttk.Label(about, text="AC Infinity Controller", font=("Arial", 16, "bold")).pack(pady=10)
        ttk.Label(about, text="Enhanced GUI for AC Infinity Devices", font=("Arial", 10)).pack()
        ttk.Label(about, text="Features: Auto-refresh, Alerts, Live Charts, Logs", font=("Arial", 9)).pack(pady=5)
        ttk.Button(about, text="Close", command=about.destroy).pack(pady=20)

    # -----------------
    # Logging utilities
    # -----------------
    def log(self, message: str):
        from datetime import datetime
        ts = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        line = f"[{ts}] {message}"
        self.log_entries.append(line)
        # Limit in-memory log size
        if len(self.log_entries) > 5000:
            self.log_entries = self.log_entries[-5000:]
        # Update viewer if open
        if self.log_viewer and hasattr(self.log_viewer, 'text'):
            try:
                self.log_viewer.text.configure(state='normal')
                self.log_viewer.text.insert('end', line + "\n")
                self.log_viewer.text.see('end')
                self.log_viewer.text.configure(state='disabled')
            except Exception:
                pass

    def open_log_viewer(self):
        if self.log_viewer and tk.Toplevel.winfo_exists(self.log_viewer):
            self.log_viewer.lift()
            return
        win = tk.Toplevel(self.root)
        win.title("Log Viewer")
        win.geometry("800x400")
        text = ScrolledText(win, wrap='none')
        text.pack(fill=tk.BOTH, expand=True)
        text.configure(state='normal')
        for line in self.log_entries:
            text.insert('end', line + "\n")
        text.configure(state='disabled')
        btn_frame = ttk.Frame(win)
        btn_frame.pack(fill=tk.X)
        def do_clear():
            self.log_entries.clear()
            text.configure(state='normal')
            text.delete('1.0', 'end')
            text.configure(state='disabled')
        ttk.Button(btn_frame, text='Clear', command=do_clear).pack(side=tk.LEFT, padx=4, pady=4)
        self.log_viewer = win
        self.log_viewer.text = text

    def show_notification_log(self):
        """Show notification history in a new window."""
        win = tk.Toplevel(self.root)
        win.title("Notification Log")
        win.geometry("900x500")
        
        # Header
        header_frame = ttk.Frame(win)
        header_frame.pack(fill=tk.X, padx=10, pady=10)
        ttk.Label(header_frame, text="Notification History", 
                 font=("Arial", 14, "bold")).pack(side=tk.LEFT)
        
        # Buttons
        btn_frame = ttk.Frame(header_frame)
        btn_frame.pack(side=tk.RIGHT)
        
        def refresh_log():
            """Refresh the notification log display."""
            tree.delete(*tree.get_children())
            notifications = self.notification_manager.get_notification_log_summary(limit=100)
            for notif in notifications:
                timestamp = notif.get('timestamp', 'N/A')
                # Format timestamp to be more readable
                try:
                    dt = datetime.fromisoformat(timestamp)
                    timestamp = dt.strftime('%Y-%m-%d %H:%M:%S')
                except:
                    pass
                
                tree.insert('', 'end', values=(
                    timestamp,
                    notif.get('type', 'info').upper(),
                    notif.get('title', ''),
                    notif.get('message', '')
                ))
        
        def clear_log():
            """Clear the notification log."""
            if messagebox.askyesno("Clear Log", "Are you sure you want to clear all notifications?"):
                self.notification_manager.clear_log()
                refresh_log()
        
        ttk.Button(btn_frame, text="🔄 Refresh", command=refresh_log).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="🗑️ Clear All", command=clear_log).pack(side=tk.LEFT, padx=5)
        
        # Treeview for notifications
        columns = ('Timestamp', 'Type', 'Title', 'Message')
        tree = ttk.Treeview(win, columns=columns, show='headings', height=15)
        
        tree.column('Timestamp', width=160, minwidth=150)
        tree.column('Type', width=80, minwidth=60)
        tree.column('Title', width=200, minwidth=150)
        tree.column('Message', width=460, minwidth=300)
        
        tree.heading('Timestamp', text='Timestamp')
        tree.heading('Type', text='Type')
        tree.heading('Title', text='Title')
        tree.heading('Message', text='Message')
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(win, orient='vertical', command=tree.yview)
        tree.configure(yscroll=scrollbar.set)
        
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=10)
        
        # Initial load
        refresh_log()
        
        # Auto-refresh every 5 seconds
        def auto_refresh():
            if win.winfo_exists():
                refresh_log()
                win.after(5000, auto_refresh)
        
        win.after(5000, auto_refresh)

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
                tree.insert('', 'end', values=(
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
                    
                    # Register callback to execute action
                    def execute_callback(act):
                        """Execute the scheduled action."""
                        try:
                            if act.action_type == "turn_on":
                                self.controller.turn_on_port(act.device_id, act.port)
                                self.send_toast("Scheduled Action", f"Port {act.port} turned ON", "info")
                            elif act.action_type == "turn_off":
                                self.controller.turn_off_port(act.device_id, act.port)
                                self.send_toast("Scheduled Action", f"Port {act.port} turned OFF", "info")
                            elif act.action_type == "set_speed":
                                self.controller.set_speed_gradual(act.device_id, act.port, act.action_value or 5)
                                self.send_toast("Scheduled Action", f"Port {act.port} speed set to {act.action_value}", "info")
                            self.refresh_sensors()
                        except Exception as e:
                            self.send_toast("Scheduled Action Error", f"Failed: {str(e)}", "error")
                    
                    self.scheduler.add_action(action, execute_callback)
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
            
            action_id = tree.item(selected[0])['values'][0]
            if messagebox.askyesno("Confirm", f"Delete action {action_id}?"):
                self.scheduler.remove_action(action_id)
                refresh_list()
        
        def toggle_action():
            """Enable/disable selected action."""
            selected = tree.selection()
            if not selected:
                messagebox.showwarning("Warning", "Please select an action")
                return
            
            action_id = tree.item(selected[0])['values'][0]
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
        
        # Start scheduler if not already running
        if not self.scheduler.running:
            self.scheduler.start()

    # -----------------
    # History & Chart
    # -----------------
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
        import math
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
        import math, time as _time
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

    def export_settings(self):
        """Export current settings to a JSON file."""
        try:
            default_name = "ac_infinity_config_export.json"
            path = filedialog.asksaveasfilename(
                title="Export Settings",
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                initialfile=default_name
            )
            if not path:
                return
            with open(path, 'w') as f:
                json.dump(self.config, f, indent=2)
            messagebox.showinfo("Exported", f"Settings exported to:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to export settings: {e}")

    def import_settings(self):
        """Import settings from a JSON file and apply them."""
        try:
            path = filedialog.askopenfilename(
                title="Import Settings",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
            )
            if not path:
                return
            with open(path, 'r') as f:
                data = json.load(f)
                if not isinstance(data, dict):
                    raise ValueError("Invalid settings file format")
            # Merge imported settings over current config
            self.config.update(data)
            Config.save(self.config)
            # Apply immediate UI updates where possible
            self.update_legend()
            # Respect auto-refresh setting instantly
            if self.config.get('auto_refresh', True):
                self.start_auto_refresh()
            else:
                self.stop_auto_refresh()
            messagebox.showinfo("Imported", f"Settings imported from:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to import settings: {e}")
    
    def apply_theme(self):
        """Apply dark or light theme."""
        if self.config.get('dark_mode', False):
            # Dark theme
            self.bg_color = "#2b2b2b"
            self.fg_color = "#ffffff"
            self.frame_bg = "#3c3c3c"
            self.entry_bg = "#4a4a4a"
            self.entry_fg = "#ffffff"
            
            style = ttk.Style()
            style.theme_use('clam')
            style.configure(".", background=self.bg_color, foreground=self.fg_color,
                          fieldbackground=self.entry_bg)
            style.configure("TLabel", background=self.bg_color, foreground=self.fg_color)
            style.configure("TFrame", background=self.bg_color)
            style.configure("TLabelFrame", background=self.bg_color, foreground=self.fg_color)
            style.configure("TButton", background=self.frame_bg, foreground=self.fg_color)
            style.configure("TCheckbutton", background=self.bg_color, foreground=self.fg_color)
            # Improve Combobox visibility in dark mode
            style.configure(
                "TCombobox",
                foreground=self.entry_fg,
                fieldbackground=self.entry_bg,
                background=self.entry_bg,
                arrowcolor="#ffffff",
                bordercolor="#666666",
                lightcolor="#666666",
                darkcolor="#222222"
            )
            style.map(
                "TCombobox",
                fieldbackground=[("disabled", "#3a3a3a"), ("readonly", self.entry_bg), ("!disabled", self.entry_bg)],
                foreground=[("disabled", "#aaaaaa"), ("!disabled", self.entry_fg)],
                background=[("active", self.entry_bg), ("!active", self.entry_bg)],
                arrowcolor=[("disabled", "#888888"), ("!disabled", "#ffffff")]
            )
            # Dropdown list colors for the Combobox popdown (Tk expects lowercase option names)
            try:
                # Target the popdown listbox used by ttk::combobox
                self.root.option_add("*TCombobox*Listbox*background", "#2b2b2b")
                self.root.option_add("*TCombobox*Listbox*foreground", "#ffffff")
                self.root.option_add("*TCombobox*Listbox*selectBackground", "#3d6dcc")
                self.root.option_add("*TCombobox*Listbox*selectForeground", "#ffffff")
                self.root.option_add("*TCombobox*Listbox*font", "Arial 11")
                # Also provide generic Listbox defaults as a fallback across themes/platforms
                self.root.option_add("*Listbox*background", "#2b2b2b")
                self.root.option_add("*Listbox*foreground", "#ffffff")
                self.root.option_add("*Listbox*selectBackground", "#3d6dcc")
                self.root.option_add("*Listbox*selectForeground", "#ffffff")
            except Exception:
                pass
            
            self.root.configure(bg=self.bg_color)
        else:
            # Light theme (default)
            self.bg_color = "#f0f0f0"
            self.fg_color = "#000000"
            self.frame_bg = "#ffffff"
            self.entry_bg = "#ffffff"
            self.entry_fg = "#000000"
            
            style = ttk.Style()
            style.theme_use('default')
            self.root.configure(bg=self.bg_color)
    
    def toggle_theme(self):
        """Toggle between dark and light mode."""
        self.config['dark_mode'] = not self.config.get('dark_mode', False)
        Config.save(self.config)
        messagebox.showinfo("Theme Changed", 
                           "Theme will be applied on next restart.\nRestarting app...")
        self.restart_app()
    
    def restart_app(self):
        """Restart the application."""
        import sys
        self.root.destroy()
        os.execv(sys.executable, ['python'] + sys.argv)
    
    def logout(self):
        """Log out and return to login screen, clearing remember me."""
        # Stop auto-refresh
        self.stop_auto_refresh()
        
        # Clear saved credentials and remember me
        self.config.pop('saved_email', None)
        self.config.pop('saved_password', None)
        self.config['remember_me'] = False
        Config.save(self.config)
        
        # Clear client
        self.client = None
        self.controller = None
        self.monitor = None
        self.devices = []
        self.selected_device = None
        self.remember_me = False
        
        # Destroy main interface
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # Return to login screen
        self.create_login_screen()
    
    def setup_tray(self):
        """Setup system tray icon."""
        def create_image():
            # Try to load logo, fall back to simple icon
            try:
                logo_path = self.get_logo_path()
                self.log(f"Tray icon: trying to load logo from {logo_path}")
                if os.path.exists(logo_path):
                    base = Image.new('RGBA', (256, 256), (255, 255, 255, 0))
                    img = Image.open(logo_path).convert('RGBA')
                    # Scale up and center inside a 256x256 canvas for better tray clarity
                    img = img.resize((220, 220), Image.Resampling.LANCZOS)
                    base.paste(img, ((256 - img.width)//2, (256 - img.height)//2), img)
                    self.log("Tray icon: logo loaded successfully (256x256)")
                    return base
                else:
                    self.log(f"Tray icon: logo file not found at {logo_path}")
            except Exception as e:
                self.log(f"Tray icon: error loading logo: {e}")
                import traceback
                self.log(f"Traceback: {traceback.format_exc()}")
            # Fallback: create a simple icon
            self.log("Tray icon: using fallback blue circle")
            width = 256
            height = 256
            image = Image.new('RGBA', (width, height), (255, 255, 255, 0))
            dc = ImageDraw.Draw(image)
            dc.ellipse([64, 64, 192, 192], fill='blue')
            dc.ellipse([96, 96, 160, 160], fill='white')
            return image
        
        def do_show(icon, item):
            self.show_window()
        def do_hide(icon, item):
            self.hide_window()
        def do_exit(icon, item):
            self.quit_app()
        def do_refresh_now(icon, item):
            self.root.after(0, self.refresh_all)
        def do_open_chart(icon, item):
            self.root.after(0, self.open_live_chart)
        def do_open_logs(icon, item):
            self.root.after(0, self.open_log_viewer)
        def toggle_auto_refresh(icon, item):
            if self.auto_refresh_active:
                self.stop_auto_refresh()
                self.config['auto_refresh'] = False
            else:
                self.config['auto_refresh'] = True
                self.start_auto_refresh()
            Config.save(self.config)
        def toggle_alerts(icon, item):
            self.config['alerts_enabled'] = not self.config.get('alerts_enabled', True)
            Config.save(self.config)
        def toggle_autostart(icon, item):
            want = not self.is_autostart_enabled()
            self.set_autostart(want)
        def open_cfg(icon, item):
            self.root.after(0, self.open_config_file)
        def open_folder(icon, item):
            self.root.after(0, self.open_app_folder)
        def do_about(icon, item):
            self.root.after(0, self.show_about)
        def do_restart(icon, item):
            self.root.after(0, self.restart_app)
        def do_copy_dev_id(icon, item):
            self.root.after(0, self.copy_device_id)
        def do_dark_mode(icon, item):
            self.root.after(0, self.toggle_theme)
        def timer_set_dialog(icon, item):
            self.root.after(0, self.set_timer)
        def timer_cancel(icon, item):
            self.root.after(0, self.cancel_timer)
        def timer_quick(mins):
            self.root.after(0, lambda: self.start_timer_minutes(mins))
        
        menu = pystray.Menu(
            pystray.MenuItem("Show", do_show),
            pystray.MenuItem("Hide", do_hide),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Open Live Chart", do_open_chart),
            pystray.MenuItem("Open VPD Chart", lambda i: self.root.after(0, self.open_vpd_chart)),
            pystray.MenuItem("Open Log Viewer", do_open_logs),
            pystray.MenuItem("Refresh Now", do_refresh_now),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Auto-refresh",
                toggle_auto_refresh,
                checked=lambda item: self.auto_refresh_active
            ),
            pystray.MenuItem(
                "Alerts Enabled",
                toggle_alerts,
                checked=lambda item: self.config.get('alerts_enabled', True)
            ),
            pystray.MenuItem(
                "Auto-start on Login",
                toggle_autostart,
                checked=lambda item: self.is_autostart_enabled()
            ),
            pystray.MenuItem(
                "Dark Mode (restart)",
                do_dark_mode
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Timer",
                pystray.Menu(
                    pystray.MenuItem("Set Timer…", timer_set_dialog),
                    pystray.MenuItem("Cancel Timer", timer_cancel),
                    pystray.Menu.SEPARATOR,
                    pystray.MenuItem("5 min", lambda i: timer_quick(5)),
                    pystray.MenuItem("10 min", lambda i: timer_quick(10)),
                    pystray.MenuItem("30 min", lambda i: timer_quick(30)),
                )
            ),
            pystray.MenuItem("Open Config File", open_cfg),
            pystray.MenuItem("Open App Folder", open_folder),
            pystray.MenuItem("Copy Device ID", do_copy_dev_id),
            pystray.MenuItem("About", do_about),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Restart App", do_restart),
            pystray.MenuItem("Exit", do_exit)
        )
        
        self.tray_icon = pystray.Icon("AC Infinity", create_image(), "AC Infinity Controller", menu)
        
        # Start tray icon in background thread
        threading.Thread(target=self.tray_icon.run, daemon=True).start()
    
    def show_window(self):
        """Show main window."""
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        try:
            # Update stored geometry when shown
            self.config['window_geometry'] = self.root.winfo_geometry()
            Config.save(self.config)
        except Exception:
            pass
    
    def hide_window(self):
        """Hide main window to system tray."""
        try:
            self.config['window_geometry'] = self.root.winfo_geometry()
            Config.save(self.config)
        except Exception:
            pass
        self.root.withdraw()
    
    def on_closing(self):
        """Handle window close - minimize to tray instead of quit."""
        if messagebox.askyesno("Minimize to Tray", 
                              "Keep running in system tray?\n\n" +
                              "Yes = Minimize to tray\n" +
                              "No = Exit application"):
            self.hide_window()
        else:
            self.quit_app()
    
    def quit_app(self):
        """Quit application completely."""
        self.auto_refresh_active = False
        # Stop scheduler and release instance lock
        self.scheduler.stop()
        self.instance_manager.release_lock()
        
        # Save config one final time before exit
        try:
            # Persist window geometry
            self.root.update_idletasks()
            self.config['window_geometry'] = self.root.winfo_geometry()
        except Exception:
            pass
        # Clear credentials if Remember Me was not checked
        if not self.remember_me:
            self.config.pop('saved_email', None)
            self.config.pop('saved_password', None)
            self.config['remember_me'] = False
        Config.save(self.config)
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.quit()
    
    def setup_autostart(self):
        """Setup Windows autostart."""
        try:
            import sys
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            app_name = "AC Infinity Controller"
            app_path = os.path.abspath(sys.argv[0])
            
            # Open registry key
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, 
                               winreg.KEY_SET_VALUE)
            
            # Set value
            if getattr(sys, 'frozen', False):
                # Frozen EXE: run the exe directly
                command = f'"{sys.executable}"'
            else:
                # Script: run via current pythonw/python
                command = f'"{sys.executable}" "{app_path}"'
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, command)
            winreg.CloseKey(key)
            
            messagebox.showinfo("Success", 
                              "Auto-start enabled!\n" +
                              "App will launch on Windows startup.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to setup auto-start: {e}")
    
    def remove_autostart(self):
        """Remove Windows autostart."""
        try:
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            app_name = "AC Infinity Controller"
            
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0,
                               winreg.KEY_SET_VALUE)
            try:
                winreg.DeleteValue(key, app_name)
                messagebox.showinfo("Success", "Auto-start disabled.")
            except FileNotFoundError:
                messagebox.showinfo("Info", "Auto-start was not enabled.")
            winreg.CloseKey(key)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to remove auto-start: {e}")
    
    def is_autostart_enabled(self) -> bool:
        """Check if Windows autostart is enabled via registry."""
        try:
            key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
            app_name = "AC Infinity Controller"
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_READ)
            try:
                _ = winreg.QueryValueEx(key, app_name)
                winreg.CloseKey(key)
                return True
            except FileNotFoundError:
                winreg.CloseKey(key)
                return False
        except Exception:
            return False
    
    def set_autostart(self, enabled: bool):
        """Enable or disable autostart, reflecting the current toggle state."""
        if enabled:
            self.setup_autostart()
        else:
            self.remove_autostart()
    
    def create_login_screen(self):
        """Create login interface."""
        login_frame = ttk.Frame(self.root, padding="40")
        login_frame.pack(expand=True, fill=tk.BOTH)
        
        ttk.Label(login_frame, text="AC Infinity Login", 
                 font=("Arial", 20, "bold")).pack(pady=20)
        
        ttk.Label(login_frame, text="Email:", font=("Arial", 12)).pack(pady=5)
        email_entry = ttk.Entry(login_frame, width=40, font=("Arial", 11))
        email_entry.pack(pady=5)
        # Load saved email if exists
        saved_email = self.config.get('saved_email', '')
        if saved_email:
            email_entry.insert(0, saved_email)
        
        ttk.Label(login_frame, text="Password:", font=("Arial", 12)).pack(pady=5)
        password_entry = ttk.Entry(login_frame, width=40, show="*", font=("Arial", 11))
        password_entry.pack(pady=5)
        # Load saved password if exists
        saved_password = self.config.get('saved_password', '')
        if saved_password:
            password_entry.insert(0, saved_password)
        
        # Remember Me checkbox
        remember_var = tk.BooleanVar(value=self.config.get('remember_me', False))
        ttk.Checkbutton(login_frame, text="Remember Me", variable=remember_var).pack(pady=10)
        
        def login():
            email = email_entry.get()
            password = password_entry.get()
            
            if not email or not password:
                messagebox.showerror("Error", "Please enter email and password")
                return
            
            try:
                self.client = ACInfinityClient(email, password)
                self.client.login()
                self.controller = DeviceController(self.client)
                self.monitor = SensorMonitor(self.client)
                self.devices = self.client.get_devices()
                
                if self.devices:
                    # Save remember me preference
                    self.remember_me = remember_var.get()
                    self.config['remember_me'] = self.remember_me
                    
                    # Save credentials if Remember Me is checked
                    if self.remember_me:
                        self.config['saved_email'] = email
                        self.config['saved_password'] = password
                    else:
                        self.config.pop('saved_email', None)
                        self.config.pop('saved_password', None)
                    
                    self.selected_device = self.devices[0]
                    login_frame.destroy()
                    self.create_main_interface()
                    # Always keep live updates on
                    self.config['auto_refresh'] = True
                    Config.save(self.config)
                    self.start_auto_refresh()
                    # Honor start minimized preference after login
                    if self.config.get('start_minimized', False):
                        self.hide_window()
                else:
                    messagebox.showerror("Error", "No devices found")
            except Exception as e:
                messagebox.showerror("Error", f"Login failed: {str(e)}")
        
        ttk.Button(login_frame, text="Login", command=login, width=20).pack(pady=20)
        
        # Large logo at bottom of login page
        try:
            logo_path = self.get_logo_path()
            if os.path.exists(logo_path):
                from PIL import ImageTk
                logo_img = Image.open(logo_path)
                logo_img.thumbnail((600, 200), Image.Resampling.LANCZOS)
                self.login_logo_photo = ImageTk.PhotoImage(logo_img)
                logo_label = ttk.Label(login_frame, image=self.login_logo_photo)
                logo_label.pack(pady=20)
        except Exception as e:
            self.log(f"Login logo error: {e}")
    
    def create_main_interface(self):
        """Create main control interface."""
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(expand=True, fill=tk.BOTH)
        
        # Logo at top-center (larger size)
        try:
            logo_path = self.get_logo_path()
            self.log(f"Loading logo from: {logo_path}")
            if os.path.exists(logo_path):
                from PIL import ImageTk
                logo_img = Image.open(logo_path)
                logo_img.thumbnail((400, 120), Image.Resampling.LANCZOS)
                self.logo_photo = ImageTk.PhotoImage(logo_img)
                logo_label = ttk.Label(main_frame, image=self.logo_photo, cursor="hand2")
                logo_label.pack(pady=(0, 10))
                logo_label.bind("<Button-1>", lambda e: self.show_about())
                self.log("Logo loaded successfully")
            else:
                self.log(f"Logo file not found at: {logo_path}")
        except Exception as e:
            self.log(f"Logo display error: {e}")
            import traceback
            self.log(f"Traceback: {traceback.format_exc()}")
        
        # Header
        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Device selector (if multiple devices)
        if len(self.devices) > 1:
            ttk.Label(header_frame, text="Device:", font=("Arial", 12)).pack(side=tk.LEFT, padx=5)
            device_names = [d.get('devName', f"Device {i+1}") for i, d in enumerate(self.devices)]
            self.device_var = tk.StringVar(value=device_names[0])
            device_dropdown = ttk.Combobox(header_frame, textvariable=self.device_var,
                                          values=device_names, state="readonly", width=20)
            device_dropdown.pack(side=tk.LEFT, padx=5)
            device_dropdown.bind("<<ComboboxSelected>>", self.on_device_change)
        else:
            device_name = self.selected_device.get('devName', 'Device')
            ttk.Label(header_frame, text=device_name, 
                     font=("Arial", 16, "bold")).pack(side=tk.LEFT)

        # Settings menu
        settings_btn = ttk.Button(header_frame, text="⚙ Settings", 
                                 command=self.show_settings_menu)
        settings_btn.pack(side=tk.RIGHT, padx=2)
        
        ttk.Button(header_frame, text="↻ Refresh", 
                  command=self.refresh_all).pack(side=tk.RIGHT, padx=2)
        
        # Alert status indicator
        self.alert_indicator = ttk.Label(header_frame, text="", font=("Arial", 10, "bold"))
        self.alert_indicator.pack(side=tk.RIGHT, padx=10)
        
        # Sensor readings
        sensor_frame = ttk.LabelFrame(main_frame, text="Environment Monitoring", padding="15")
        sensor_frame.pack(fill=tk.X, pady=(0, 15))
        
        # Inside tent (probe) sensors
        inside_frame = ttk.LabelFrame(sensor_frame, text="Inside Tent (Probe)", padding="10")
        inside_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        inside_display = ttk.Frame(inside_frame)
        inside_display.pack()
        
        self.inside_temp_label = ttk.Label(inside_display, text="--°F", 
                                          font=("Arial", 16, "bold"), foreground="#FF6B35")
        self.inside_temp_label.grid(row=0, column=0, padx=15)
        ttk.Label(inside_display, text="Temp", font=("Arial", 8), 
                 foreground="gray").grid(row=1, column=0)
        
        self.inside_humidity_label = ttk.Label(inside_display, text="--%", 
                                              font=("Arial", 16, "bold"), foreground="#004E89")
        self.inside_humidity_label.grid(row=0, column=1, padx=15)
        ttk.Label(inside_display, text="Humidity", font=("Arial", 8), 
                 foreground="gray").grid(row=1, column=1)
        
        self.inside_vpd_label = ttk.Label(inside_display, text="-- kPa", 
                                         font=("Arial", 16, "bold"), foreground="#1B9E3E")
        self.inside_vpd_label.grid(row=0, column=2, padx=15)
        ttk.Label(inside_display, text="VPD", font=("Arial", 8), 
                 foreground="gray").grid(row=1, column=2)
        
        # Outside/room (controller) sensors
        outside_frame = ttk.LabelFrame(sensor_frame, text="Outside/Room (Controller)", padding="10")
        outside_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        
        outside_display = ttk.Frame(outside_frame)
        outside_display.pack()
        
        self.outside_temp_label = ttk.Label(outside_display, text="--°F", 
                                           font=("Arial", 16, "bold"), foreground="#FF6B35")
        self.outside_temp_label.grid(row=0, column=0, padx=15)
        ttk.Label(outside_display, text="Temp", font=("Arial", 8), 
                 foreground="gray").grid(row=1, column=0)
        
        self.outside_humidity_label = ttk.Label(outside_display, text="--%", 
                                               font=("Arial", 16, "bold"), foreground="#004E89")
        self.outside_humidity_label.grid(row=0, column=1, padx=15)
        ttk.Label(outside_display, text="Humidity", font=("Arial", 8), 
                 foreground="gray").grid(row=1, column=1)
        
        self.outside_vpd_label = ttk.Label(outside_display, text="-- kPa", 
                                          font=("Arial", 16, "bold"), foreground="#1B9E3E")
        self.outside_vpd_label.grid(row=0, column=2, padx=15)
        ttk.Label(outside_display, text="VPD", font=("Arial", 8), 
                 foreground="gray").grid(row=1, column=2)
        
        # Port controls
        self.ports_frame = ttk.Frame(main_frame)
        self.ports_frame.pack(expand=True, fill=tk.BOTH)
        
        self.load_port_controls()
        
        # Legend at bottom: shows configured ranges in a bordered box
        self.legend_frame = None
        self.create_legend(main_frame)
        
        # Start scheduler for automation
        if not self.scheduler.running:
            self.scheduler.start()
        
        # Initial refresh
        self.refresh_sensors()

    def create_legend(self, parent):
        """Create a legend box at bottom showing all configured ranges."""
        self.legend_frame = ttk.LabelFrame(parent, text="Range Settings", padding="10")
        self.legend_frame.pack(fill=tk.X, pady=(10, 0))
        self._render_legend()

    def update_legend(self):
        """Update legend widgets after settings change."""
        if not self.legend_frame:
            return
        self._render_legend()

    def _render_legend(self):
        # Clear existing
        for w in self.legend_frame.winfo_children():
            w.destroy()

        def fmt_range(lo, hi):
            return f"{lo}–{hi}"

        # Colors
        gray = "gray"
        green = "#00AA00"
        yellow = "#FFB100"
        red = "#DD0000"

        # Compute current ranges
        t_g_min = self.config.get('temp_green_min', 70)
        t_g_max = self.config.get('temp_green_max', 80)
        t_y_min = self.config.get('temp_yellow_min', 65)
        t_y_max = self.config.get('temp_yellow_max', 85)
        
        h_g_min = self.config.get('humidity_green_min', 50)
        h_g_max = self.config.get('humidity_green_max', 65)
        h_y_min = self.config.get('humidity_yellow_min', 40)
        h_y_max = self.config.get('humidity_yellow_max', 75)
        
        v_g_min = self.config.get('vpd_green_min', 0.8)
        v_g_max = self.config.get('vpd_green_max', 1.2)
        v_y_min = self.config.get('vpd_yellow_min', 0.6)
        v_y_max = self.config.get('vpd_yellow_max', 1.5)

        # Create rows for each metric
        # Row 1: Temperature
        temp_frame = ttk.Frame(self.legend_frame)
        temp_frame.pack(fill=tk.X, pady=2)
        ttk.Label(temp_frame, text="Temperature:", font=("Arial", 10, "bold"), width=12).pack(side=tk.LEFT)
        ttk.Label(temp_frame, text=f"Red: <{t_y_min}°F", foreground=red, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(temp_frame, text=f"Yellow: {t_y_min}–{t_g_min}°F", foreground=yellow, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(temp_frame, text=f"Green: {t_g_min}–{t_g_max}°F", foreground=green, font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=5)
        ttk.Label(temp_frame, text=f"Yellow: {t_g_max}–{t_y_max}°F", foreground=yellow, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(temp_frame, text=f"Red: >{t_y_max}°F", foreground=red, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        
        # Row 2: Humidity
        hum_frame = ttk.Frame(self.legend_frame)
        hum_frame.pack(fill=tk.X, pady=2)
        ttk.Label(hum_frame, text="Humidity:", font=("Arial", 10, "bold"), width=12).pack(side=tk.LEFT)
        ttk.Label(hum_frame, text=f"Red: <{h_y_min}%", foreground=red, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(hum_frame, text=f"Yellow: {h_y_min}–{h_g_min}%", foreground=yellow, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(hum_frame, text=f"Green: {h_g_min}–{h_g_max}%", foreground=green, font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=5)
        ttk.Label(hum_frame, text=f"Yellow: {h_g_max}–{h_y_max}%", foreground=yellow, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(hum_frame, text=f"Red: >{h_y_max}%", foreground=red, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        
        # Row 3: VPD
        vpd_frame = ttk.Frame(self.legend_frame)
        vpd_frame.pack(fill=tk.X, pady=2)
        ttk.Label(vpd_frame, text="VPD:", font=("Arial", 10, "bold"), width=12).pack(side=tk.LEFT)
        ttk.Label(vpd_frame, text=f"Red: <{v_y_min}", foreground=red, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(vpd_frame, text=f"Yellow: {v_y_min}–{v_g_min}", foreground=yellow, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(vpd_frame, text=f"Green: {v_g_min}–{v_g_max}", foreground=green, font=("Arial", 9, "bold")).pack(side=tk.LEFT, padx=5)
        ttk.Label(vpd_frame, text=f"Yellow: {v_g_max}–{v_y_max}", foreground=yellow, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        ttk.Label(vpd_frame, text=f"Red: >{v_y_max}", foreground=red, font=("Arial", 9)).pack(side=tk.LEFT, padx=5)
        
        # Row 4: Action buttons
        button_frame = ttk.Frame(self.legend_frame)
        button_frame.pack(fill=tk.X, pady=(5, 0))
        
        # Quick edit button for color ranges
        edit_btn = ttk.Button(button_frame, text="Edit Ranges", command=self.show_color_ranges)
        edit_btn.pack(side=tk.LEFT, padx=5)
        
        # Alerts quick toggle using bell icon
        alerts_on = self.config.get('alerts_enabled', True)
        bell_text = "🔔 Alerts Enabled" if alerts_on else "🔕 Alerts Disabled"
        def toggle_alerts():
            self.config['alerts_enabled'] = not self.config.get('alerts_enabled', True)
            Config.save(self.config)
            # Re-render to update icon state immediately
            self._render_legend()
        bell_btn = ttk.Button(button_frame, text=bell_text, command=toggle_alerts)
        bell_btn.pack(side=tk.LEFT, padx=5)
        
        # Auto-refresh play/pause toggle
        playing = self.auto_refresh_active
        play_text = "⏸ Auto-Refresh On" if playing else "▶ Auto-Refresh Off"
        def toggle_play():
            if self.auto_refresh_active:
                self.stop_auto_refresh()
                self.config['auto_refresh'] = False
            else:
                self.config['auto_refresh'] = True
                self.start_auto_refresh()
            Config.save(self.config)
            self._render_legend()
        play_btn = ttk.Button(button_frame, text=play_text, command=toggle_play)
        play_btn.pack(side=tk.LEFT, padx=5)

        # Manual notification test
        ttk.Button(button_frame, text="🔔 Test Notification", command=self.test_notification).pack(side=tk.LEFT, padx=5)

        # Timer controls and live remaining time
        def open_timer():
            self.set_timer()
        def cancel_timer():
            self.cancel_timer()
        ttk.Button(button_frame, text="⏱ Set Timer", command=open_timer).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="✖ Cancel Timer", command=cancel_timer).pack(side=tk.LEFT, padx=5)
        self.legend_timer_label = ttk.Label(button_frame, text="Timer: --", font=("Arial", 9))
        self.legend_timer_label.pack(side=tk.RIGHT, padx=5)
    
    def load_port_controls(self):
        """Load port controls for selected device."""
        # Clear existing controls
        for widget in self.ports_frame.winfo_children():
            widget.destroy()
        self.port_controls.clear()
        
        device_id = self.selected_device.get('devId')
        port_count = self.selected_device.get('devPortCount', 4)
        ports_data = self.selected_device.get('deviceInfo', {}).get('ports', [])
        
        for port_num in range(1, min(port_count + 1, 5)):
            port_data = next((p for p in ports_data if p.get('port') == port_num), None)
            
            if not port_data or port_data.get('online') != 1:
                continue
            
            try:
                port_settings = self.client.get_port_settings(device_id, port_num)
                dev_setting = port_settings.get('devSetting', {})
                
                device_type = "Fan"
                sec_fuc_devtype = dev_setting.get('secFucDevtype', 0)
                is_open_dose_time = dev_setting.get('isOpenDoseTime', 0)
                
                if sec_fuc_devtype == 1793:
                    device_type = "Oscillating Fan"
                elif is_open_dose_time == 1:
                    device_type = "Light"
                elif port_num == 1:
                    device_type = "Inline Fan"
                
                # Get custom label if exists
                port_key = f"{device_id}_{port_num}"
                port_name = self.config.get('port_labels', {}).get(port_key, 
                                                                   f'Port {port_num}')
                current_speed = port_data.get('speak', 0)
                
                port_control = self.create_port_control(self.ports_frame, port_num, 
                                                       port_name, device_type, 
                                                       current_speed, True)
                self.port_controls[port_num] = port_control
                self.last_port_speeds[port_num] = current_speed
            except Exception as e:
                print(f"Error loading port {port_num}: {e}")
    
    def on_device_change(self, event=None):
        """Handle device selection change."""
        if hasattr(self, 'device_var'):
            selected_name = self.device_var.get()
            for device in self.devices:
                if device.get('devName', '') == selected_name:
                    self.selected_device = device
                    self.load_port_controls()
                    self.refresh_sensors()
                    break
    
    def show_settings_menu(self):
        """Show settings popup menu."""
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="Alert Settings", command=self.show_alert_settings)
        menu.add_command(label="Color Ranges", command=self.show_color_ranges)
        menu.add_command(label="Rename Ports", command=self.show_rename_ports)
        menu.add_command(label="Open Live Chart", command=self.open_live_chart)
        menu.add_command(label="Open VPD Chart", command=self.open_vpd_chart)
        menu.add_command(label="Open Log Viewer", command=self.open_log_viewer)
        menu.add_command(label="View Notification Log", command=self.show_notification_log)
        menu.add_command(label="Automation Scheduler", command=self.show_scheduler_window)
        menu.add_command(label="Set Timer...", command=self.set_timer)
        menu.add_command(label="Cancel Timer", command=self.cancel_timer)
        menu.add_separator()
        # Indicators (checkbuttons) for key settings
        alerts_var = tk.BooleanVar(value=self.config.get('alerts_enabled', True))
        def on_toggle_alerts():
            self.config['alerts_enabled'] = alerts_var.get()
            Config.save(self.config)
        menu.add_checkbutton(label="Alerts Enabled", variable=alerts_var, command=on_toggle_alerts)
        
        dark_var = tk.BooleanVar(value=self.config.get('dark_mode', False))
        # Toggling theme will restart the app; variable state will persist via config
        menu.add_checkbutton(label="Dark Mode", variable=dark_var, command=self.toggle_theme)
        
        auto_var = tk.BooleanVar(value=self.is_autostart_enabled())
        menu.add_checkbutton(label="Auto-start on Login", variable=auto_var, 
                             command=lambda: self.set_autostart(auto_var.get()))

        # Start minimized toggle
        start_min_var = tk.BooleanVar(value=self.config.get('start_minimized', False))
        def on_toggle_start_min():
            self.config['start_minimized'] = start_min_var.get()
            Config.save(self.config)
        menu.add_checkbutton(label="Start Minimized to Tray", variable=start_min_var, command=on_toggle_start_min)

        # Auto-refresh toggle
        refresh_var = tk.BooleanVar(value=self.auto_refresh_active)
        def on_toggle_refresh():
            enabled = refresh_var.get()
            self.config['auto_refresh'] = enabled
            Config.save(self.config)
            if enabled:
                self.start_auto_refresh()
            else:
                self.stop_auto_refresh()
        menu.add_checkbutton(label="Auto-refresh", variable=refresh_var, command=on_toggle_refresh)

        # Auto-refresh interval submenu
        interval_menu = tk.Menu(menu, tearoff=0)
        interval_var = tk.IntVar(value=int(self.config.get('refresh_interval_ms', 5000)))
        def set_interval(ms):
            interval_var.set(ms)
            self.config['refresh_interval_ms'] = int(ms)
            Config.save(self.config)
            if self.auto_refresh_active:
                self.stop_auto_refresh()
                self.start_auto_refresh()
        interval_menu.add_radiobutton(label="Every 2 seconds", value=2000, variable=interval_var, command=lambda: set_interval(2000))
        interval_menu.add_radiobutton(label="Every 5 seconds", value=5000, variable=interval_var, command=lambda: set_interval(5000))
        interval_menu.add_radiobutton(label="Every 10 seconds", value=10000, variable=interval_var, command=lambda: set_interval(10000))
        menu.add_cascade(label="Auto-refresh Interval", menu=interval_menu)

        menu.add_separator()
        # QoL utilities
        menu.add_command(label="Open Config File", command=self.open_config_file)
        menu.add_command(label="Open App Folder", command=self.open_app_folder)
        menu.add_command(label="Export Settings", command=self.export_settings)
        menu.add_command(label="Import Settings", command=self.import_settings)
        menu.add_command(label="Copy Device ID", command=self.copy_device_id)
        menu.add_command(label="Restart App", command=self.restart_app)
        
        menu.add_separator()
        menu.add_command(label="Log Out", command=self.logout)
        menu.add_command(label="Minimize to Tray", command=self.hide_window)
        
        # Show menu at cursor
        try:
            menu.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            menu.grab_release()
    
    def show_color_ranges(self):
        """Show color range configuration dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Color Range Settings")
        dialog.geometry("500x550")
        
        ttk.Label(dialog, text="Sensor Color Ranges", 
                 font=("Arial", 14, "bold")).pack(pady=10)
        
        ttk.Label(dialog, text="Green = Good | Yellow = OK | Red = Bad",
                 font=("Arial", 9), foreground="gray").pack(pady=5)
        
        # Create notebook for tabs
        notebook = ttk.Notebook(dialog)
        notebook.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)
        
        # Temperature tab
        temp_frame = ttk.Frame(notebook, padding="15")
        notebook.add(temp_frame, text="Temperature (°F)")
        
        ttk.Label(temp_frame, text="Green Range (Good):", font=("Arial", 10, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(5, 2), sticky=tk.W)
        ttk.Label(temp_frame, text="Min:").grid(row=1, column=0, sticky=tk.W, padx=5)
        temp_green_min = tk.DoubleVar(value=self.config.get('temp_green_min', 70))
        ttk.Entry(temp_frame, textvariable=temp_green_min, width=10).grid(row=1, column=1, padx=5)
        ttk.Label(temp_frame, text="Max:").grid(row=2, column=0, sticky=tk.W, padx=5)
        temp_green_max = tk.DoubleVar(value=self.config.get('temp_green_max', 80))
        ttk.Entry(temp_frame, textvariable=temp_green_max, width=10).grid(row=2, column=1, padx=5)
        
        ttk.Label(temp_frame, text="Yellow Range (OK):", font=("Arial", 10, "bold")).grid(
            row=3, column=0, columnspan=2, pady=(15, 2), sticky=tk.W)
        ttk.Label(temp_frame, text="Min:").grid(row=4, column=0, sticky=tk.W, padx=5)
        temp_yellow_min = tk.DoubleVar(value=self.config.get('temp_yellow_min', 65))
        ttk.Entry(temp_frame, textvariable=temp_yellow_min, width=10).grid(row=4, column=1, padx=5)
        ttk.Label(temp_frame, text="Max:").grid(row=5, column=0, sticky=tk.W, padx=5)
        temp_yellow_max = tk.DoubleVar(value=self.config.get('temp_yellow_max', 85))
        ttk.Entry(temp_frame, textvariable=temp_yellow_max, width=10).grid(row=5, column=1, padx=5)
        
        ttk.Label(temp_frame, text="Red (Bad): Outside yellow range",
                 font=("Arial", 9), foreground="gray").grid(
            row=6, column=0, columnspan=2, pady=(15, 5), sticky=tk.W)
        
        # Humidity tab
        hum_frame = ttk.Frame(notebook, padding="15")
        notebook.add(hum_frame, text="Humidity (%)")
        
        ttk.Label(hum_frame, text="Green Range (Good):", font=("Arial", 10, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(5, 2), sticky=tk.W)
        ttk.Label(hum_frame, text="Min:").grid(row=1, column=0, sticky=tk.W, padx=5)
        hum_green_min = tk.DoubleVar(value=self.config.get('humidity_green_min', 50))
        ttk.Entry(hum_frame, textvariable=hum_green_min, width=10).grid(row=1, column=1, padx=5)
        ttk.Label(hum_frame, text="Max:").grid(row=2, column=0, sticky=tk.W, padx=5)
        hum_green_max = tk.DoubleVar(value=self.config.get('humidity_green_max', 65))
        ttk.Entry(hum_frame, textvariable=hum_green_max, width=10).grid(row=2, column=1, padx=5)
        
        ttk.Label(hum_frame, text="Yellow Range (OK):", font=("Arial", 10, "bold")).grid(
            row=3, column=0, columnspan=2, pady=(15, 2), sticky=tk.W)
        ttk.Label(hum_frame, text="Min:").grid(row=4, column=0, sticky=tk.W, padx=5)
        hum_yellow_min = tk.DoubleVar(value=self.config.get('humidity_yellow_min', 40))
        ttk.Entry(hum_frame, textvariable=hum_yellow_min, width=10).grid(row=4, column=1, padx=5)
        ttk.Label(hum_frame, text="Max:").grid(row=5, column=0, sticky=tk.W, padx=5)
        hum_yellow_max = tk.DoubleVar(value=self.config.get('humidity_yellow_max', 75))
        ttk.Entry(hum_frame, textvariable=hum_yellow_max, width=10).grid(row=5, column=1, padx=5)
        
        ttk.Label(hum_frame, text="Red (Bad): Outside yellow range",
                 font=("Arial", 9), foreground="gray").grid(
            row=6, column=0, columnspan=2, pady=(15, 5), sticky=tk.W)
        
        # VPD tab
        vpd_frame = ttk.Frame(notebook, padding="15")
        notebook.add(vpd_frame, text="VPD (kPa)")
        
        ttk.Label(vpd_frame, text="Green Range (Good):", font=("Arial", 10, "bold")).grid(
            row=0, column=0, columnspan=2, pady=(5, 2), sticky=tk.W)
        ttk.Label(vpd_frame, text="Min:").grid(row=1, column=0, sticky=tk.W, padx=5)
        vpd_green_min = tk.DoubleVar(value=self.config.get('vpd_green_min', 0.8))
        ttk.Entry(vpd_frame, textvariable=vpd_green_min, width=10).grid(row=1, column=1, padx=5)
        ttk.Label(vpd_frame, text="Max:").grid(row=2, column=0, sticky=tk.W, padx=5)
        vpd_green_max = tk.DoubleVar(value=self.config.get('vpd_green_max', 1.2))
        ttk.Entry(vpd_frame, textvariable=vpd_green_max, width=10).grid(row=2, column=1, padx=5)
        
        ttk.Label(vpd_frame, text="Yellow Range (OK):", font=("Arial", 10, "bold")).grid(
            row=3, column=0, columnspan=2, pady=(15, 2), sticky=tk.W)
        ttk.Label(vpd_frame, text="Min:").grid(row=4, column=0, sticky=tk.W, padx=5)
        vpd_yellow_min = tk.DoubleVar(value=self.config.get('vpd_yellow_min', 0.6))
        ttk.Entry(vpd_frame, textvariable=vpd_yellow_min, width=10).grid(row=4, column=1, padx=5)
        ttk.Label(vpd_frame, text="Max:").grid(row=5, column=0, sticky=tk.W, padx=5)
        vpd_yellow_max = tk.DoubleVar(value=self.config.get('vpd_yellow_max', 1.5))
        ttk.Entry(vpd_frame, textvariable=vpd_yellow_max, width=10).grid(row=5, column=1, padx=5)
        
        ttk.Label(vpd_frame, text="Red (Bad): Outside yellow range",
                 font=("Arial", 9), foreground="gray").grid(
            row=6, column=0, columnspan=2, pady=(15, 5), sticky=tk.W)
        
        # Save button
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)
        
        def save_ranges():
            self.config['temp_green_min'] = temp_green_min.get()
            self.config['temp_green_max'] = temp_green_max.get()
            self.config['temp_yellow_min'] = temp_yellow_min.get()
            self.config['temp_yellow_max'] = temp_yellow_max.get()
            self.config['humidity_green_min'] = hum_green_min.get()
            self.config['humidity_green_max'] = hum_green_max.get()
            self.config['humidity_yellow_min'] = hum_yellow_min.get()
            self.config['humidity_yellow_max'] = hum_yellow_max.get()
            self.config['vpd_green_min'] = vpd_green_min.get()
            self.config['vpd_green_max'] = vpd_green_max.get()
            self.config['vpd_yellow_min'] = vpd_yellow_min.get()
            self.config['vpd_yellow_max'] = vpd_yellow_max.get()
            Config.save(self.config)
            messagebox.showinfo("Success", "Color ranges saved!\nColors will update on next sensor refresh.")
            self.update_legend()
            dialog.destroy()
        
        ttk.Button(button_frame, text="Save Settings", command=save_ranges).pack()
    
    def show_alert_settings(self):
        """Show alert configuration dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Alert Settings")
        dialog.geometry("400x300")
        
        ttk.Label(dialog, text="Temperature & Humidity Alerts", 
                 font=("Arial", 14, "bold")).pack(pady=10)
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        # Enable alerts
        alerts_var = tk.BooleanVar(value=self.config.get('alerts_enabled', True))
        ttk.Checkbutton(frame, text="Enable Alerts", 
                       variable=alerts_var).grid(row=0, column=0, columnspan=2, pady=10)
        
        # Temperature alerts
        ttk.Label(frame, text="Temperature (°F):", font=("Arial", 11, "bold")).grid(
            row=1, column=0, columnspan=2, pady=(10, 5), sticky=tk.W)
        
        ttk.Label(frame, text="Low:").grid(row=2, column=0, sticky=tk.W, padx=5)
        temp_low_var = tk.IntVar(value=self.config.get('temp_alert_low', 65))
        ttk.Entry(frame, textvariable=temp_low_var, width=10).grid(row=2, column=1, padx=5)
        
        ttk.Label(frame, text="High:").grid(row=3, column=0, sticky=tk.W, padx=5)
        temp_high_var = tk.IntVar(value=self.config.get('temp_alert_high', 85))
        ttk.Entry(frame, textvariable=temp_high_var, width=10).grid(row=3, column=1, padx=5)
        
        # Humidity alerts
        ttk.Label(frame, text="Humidity (%):", font=("Arial", 11, "bold")).grid(
            row=4, column=0, columnspan=2, pady=(10, 5), sticky=tk.W)
        
        ttk.Label(frame, text="Low:").grid(row=5, column=0, sticky=tk.W, padx=5)
        hum_low_var = tk.IntVar(value=self.config.get('humidity_alert_low', 40))
        ttk.Entry(frame, textvariable=hum_low_var, width=10).grid(row=5, column=1, padx=5)
        
        ttk.Label(frame, text="High:").grid(row=6, column=0, sticky=tk.W, padx=5)
        hum_high_var = tk.IntVar(value=self.config.get('humidity_alert_high', 70))
        ttk.Entry(frame, textvariable=hum_high_var, width=10).grid(row=6, column=1, padx=5)
        
        def save_settings():
            self.config['alerts_enabled'] = alerts_var.get()
            self.config['temp_alert_low'] = temp_low_var.get()
            self.config['temp_alert_high'] = temp_high_var.get()
            self.config['humidity_alert_low'] = hum_low_var.get()
            self.config['humidity_alert_high'] = hum_high_var.get()
            Config.save(self.config)
            messagebox.showinfo("Success", "Alert settings saved!")
            dialog.destroy()
        
        ttk.Button(frame, text="Save", command=save_settings).grid(
            row=7, column=0, columnspan=2, pady=20)
    
    def show_rename_ports(self):
        """Show port renaming dialog."""
        dialog = tk.Toplevel(self.root)
        dialog.title("Rename Ports")
        dialog.geometry("400x400")
        
        ttk.Label(dialog, text="Custom Port Labels", 
                 font=("Arial", 14, "bold")).pack(pady=10)
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        device_id = self.selected_device.get('devId')
        entries = {}
        
        row = 0
        for port_num in sorted(self.port_controls.keys()):
            port_key = f"{device_id}_{port_num}"
            current_label = self.config.get('port_labels', {}).get(port_key, f'Port {port_num}')
            
            ttk.Label(frame, text=f"Port {port_num}:", 
                     font=("Arial", 10, "bold")).grid(row=row, column=0, sticky=tk.W, pady=5)
            
            var = tk.StringVar(value=current_label)
            entry = ttk.Entry(frame, textvariable=var, width=25)
            entry.grid(row=row, column=1, padx=10, pady=5)
            entries[port_key] = var
            row += 1
        
        def save_labels():
            if 'port_labels' not in self.config:
                self.config['port_labels'] = {}
            
            for port_key, var in entries.items():
                self.config['port_labels'][port_key] = var.get()
            
            Config.save(self.config)
            self.load_port_controls()  # Reload with new labels
            messagebox.showinfo("Success", "Port labels saved!")
            dialog.destroy()
        
        ttk.Button(frame, text="Save Labels", command=save_labels).grid(
            row=row, column=0, columnspan=2, pady=20)
    
    def create_port_control(self, parent, port_num, port_name, device_type, 
                           current_speed, is_online):
        """Create simplified port control."""
        port_frame = ttk.LabelFrame(parent, text=f"{port_name} ({device_type})", padding="15")
        port_frame.pack(fill=tk.X, pady=5)
        
        control_dict = {'port_num': port_num}
        
        # Status indicator
        status_frame = ttk.Frame(port_frame)
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        status_color = "#00AA00" if is_online else "#CCCCCC"
        status_text = "ONLINE" if is_online else "OFFLINE"
        status_label = ttk.Label(status_frame, text=f"● {status_text}", 
                                font=("Arial", 9, "bold"), foreground=status_color)
        status_label.pack(side=tk.LEFT)
        control_dict['status_label'] = status_label
        
        # Current speed display
        speed_display = ttk.Label(status_frame, text=f"Speed: {current_speed}", 
                                 font=("Arial", 11, "bold"), foreground="#0066CC")
        speed_display.pack(side=tk.RIGHT)
        control_dict['speed_display'] = speed_display
        
        # Power status display
        power_status = ttk.Label(status_frame, 
                                text="POWERED ON" if current_speed > 0 else "POWERED OFF",
                                font=("Arial", 10, "bold"), 
                                foreground="#00AA00" if current_speed > 0 else "#CC0000")
        power_status.pack(side=tk.LEFT, padx=(10, 0))
        control_dict['power_status'] = power_status
        
        is_on_var = tk.BooleanVar(value=current_speed > 0)
        control_dict['is_on_var'] = is_on_var
        control_dict['last_on_speed'] = max(current_speed, 1) if current_speed > 0 else 1
        
        # Speed control
        slider_frame = ttk.Frame(port_frame)
        slider_frame.pack(fill=tk.X)
        
        ttk.Label(slider_frame, text="Speed:", font=("Arial", 10)).pack(side=tk.LEFT, padx=(0, 10))
        
        speed_var = tk.IntVar(value=current_speed)
        control_dict['speed_var'] = speed_var
        
        speed_value_label = ttk.Label(slider_frame, text=str(speed_var.get()), 
                                      font=("Arial", 12, "bold"), foreground="#0066CC", width=3)
        speed_value_label.pack(side=tk.RIGHT)
        control_dict['speed_value_label'] = speed_value_label
        
        def on_speed_change(val):
            speed = int(val) if val else 0
            speed_value_label.config(text=str(speed))
            if speed == 0:
                power_status.config(text="POWERED OFF", foreground="#CC0000")
            else:
                power_status.config(text="POWERED ON", foreground="#00AA00")
            
            if port_num in self.pending_updates:
                self.root.after_cancel(self.pending_updates[port_num])
                del self.pending_updates[port_num]
            
            self.set_port_speed(port_num, speed)
        
        speed_dropdown = ttk.Combobox(slider_frame, textvariable=speed_var, 
                                      values=list(range(0, 11)), state="readonly", width=5,
                                      font=("Arial", 11))
        speed_dropdown.pack(side=tk.LEFT, padx=10)
        speed_dropdown.bind("<<ComboboxSelected>>", lambda e: on_speed_change(speed_var.get()))
        control_dict['speed_dropdown'] = speed_dropdown
        
        if device_type == "Oscillating Fan":
            osc_frame = ttk.Frame(port_frame)
            osc_frame.pack(fill=tk.X, pady=(10, 0))
            
            ttk.Label(osc_frame, 
                     text="Note: Oscillation settings are hardware-controlled and read-only",
                     font=("Arial", 9), foreground="#FF6B35").pack(side=tk.LEFT)
        
        return control_dict
    
    def set_port_speed(self, port_num, target_speed):
        """Set port speed with gradual ramping."""
        import time
        import threading
        
        # Lock this port to prevent auto-refresh from overwriting during update
        self.port_update_locks[port_num] = time.time()
        
        last_request = self.last_api_request.get(port_num, 0)
        time_since_last = time.time() - last_request
        if time_since_last < 1.0:
            time.sleep(1.0 - time_since_last)
        
        self.last_api_request[port_num] = time.time()
        
        device_id = self.selected_device.get('devId')
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        self.log(f"API: Setting Port {port_num} to Speed {target_speed}")
        
        def do_update():
            try:
                if target_speed == 1:
                    self.controller.set_speed_gradual(device_id, port_num, 2, step_delay=1.0)
                    time.sleep(1.1)
                    self.controller.set_speed_gradual(device_id, port_num, 1, step_delay=1.0)
                else:
                    self.controller.set_speed_gradual(device_id, port_num, target_speed, step_delay=3.0)
                
                self.root.after(500, lambda: self.update_port_display(port_num))
                if port_num in self.port_controls:
                    self.port_controls[port_num]['is_on_var'].set(target_speed > 0)
                
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ✓ Speed updated")
            except Exception as e:
                print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ✗ Error: {e}")
            finally:
                # Release lock after 5 seconds to allow auto-refresh to update again
                time.sleep(5)
                if port_num in self.port_update_locks:
                    del self.port_update_locks[port_num]
        
        threading.Thread(target=do_update, daemon=True).start()
    
    def update_port_display(self, port_num):
        """Update single port display."""
        if port_num not in self.port_controls:
            return
        
        try:
            device_id = self.selected_device.get('devId')
            settings = self.client.get_port_settings(device_id, port_num)
            current_speed = settings.get('onSelfSpead', 0)
            
            control = self.port_controls[port_num]
            control['speed_display'].config(text=f"Speed: {current_speed}")
            control['is_on_var'].set(current_speed > 0)
            
            self.last_port_speeds[port_num] = current_speed
        except:
            pass

    def _compose_tray_title(self) -> str:
        """Build tray tooltip showing latest readings and timer state."""
        try:
            parts = []
            if self.latest_inside_temp is not None and self.latest_inside_humidity is not None:
                vpd_in = f"{self.latest_inside_vpd:.2f} kPa" if self.latest_inside_vpd is not None else "-- kPa"
                parts.append(f"Inside: {self.latest_inside_temp:.1f}°F {self.latest_inside_humidity:.1f}% {vpd_in}")
            if self.latest_outside_temp is not None and self.latest_outside_humidity is not None:
                vpd_out = f"{self.latest_outside_vpd:.2f} kPa" if self.latest_outside_vpd is not None else "-- kPa"
                parts.append(f"Outside: {self.latest_outside_temp:.1f}°F {self.latest_outside_humidity:.1f}% {vpd_out}")
            # Timer status if active
            if self.timer_end_ts:
                remaining = int(max(0, self.timer_end_ts - time.time()))
                m, s = divmod(remaining, 60)
                h, m = divmod(m, 60)
                prefix = self.timer_label or "Timer"
                if h:
                    timer_txt = f"{prefix} {h:01d}:{m:02d}:{s:02d}"
                else:
                    timer_txt = f"{prefix} {m:02d}:{s:02d}"
                parts.append(timer_txt)
            if not parts:
                return "AC Infinity Controller"
            return " | ".join(parts)
        except Exception:
            return "AC Infinity Controller"

    def _update_tray_title(self):
        """Apply composed title to tray icon if available."""
        try:
            if not self.tray_icon:
                return
            title = self._compose_tray_title()
            if title != self._tray_title_cache:
                self.tray_icon.title = title
                self._tray_title_cache = title
        except Exception:
            pass

    def _trend_arrow(self, key: str, current_value, tolerance: float) -> str:
        """Return arrow indicating trend (↑ rising, ↓ falling, → steady) with simple noise tolerance."""
        if current_value is None:
            self.trend_last_values[key] = None
            return ""
        prev = self.trend_last_values.get(key)
        self.trend_last_values[key] = current_value
        if prev is None:
            return ""
        if current_value > prev + tolerance:
            return " ↑"
        if current_value < prev - tolerance:
            return " ↓"
        return " →"
    
    def get_value_color(self, value, value_type):
        """Get color for value based on configured ranges.
        Returns: color string (#RRGGBB)
        """
        if value is None:
            return "#888888"  # Gray for no data
        
        if value_type == 'temp':
            green_min = self.config.get('temp_green_min', 70)
            green_max = self.config.get('temp_green_max', 80)
            yellow_min = self.config.get('temp_yellow_min', 65)
            yellow_max = self.config.get('temp_yellow_max', 85)
        elif value_type == 'humidity':
            green_min = self.config.get('humidity_green_min', 50)
            green_max = self.config.get('humidity_green_max', 65)
            yellow_min = self.config.get('humidity_yellow_min', 40)
            yellow_max = self.config.get('humidity_yellow_max', 75)
        elif value_type == 'vpd':
            green_min = self.config.get('vpd_green_min', 0.8)
            green_max = self.config.get('vpd_green_max', 1.2)
            yellow_min = self.config.get('vpd_yellow_min', 0.6)
            yellow_max = self.config.get('vpd_yellow_max', 1.5)
        else:
            return "#000000"
        
        # Check ranges: Green -> Yellow -> Red
        if green_min <= value <= green_max:
            return "#00AA00"  # Green - Good
        elif yellow_min <= value <= yellow_max:
            return "#FF8C00"  # Orange/Yellow - OK
        else:
            return "#CC0000"  # Red - Bad
    
    def check_alerts(self, inside_temp, inside_humidity):
        """Check sensor values against alert thresholds."""
        if not self.config.get('alerts_enabled', True):
            self.alert_indicator.config(text="", foreground="gray")
            self.last_alert_message = None
            self.last_alert_time = 0  # Reset cooldown when alerts disabled
            return
        
        alerts = []
        toast_lines = []
        
        if inside_temp is not None:
            if inside_temp < self.config.get('temp_alert_low', 65):
                alerts.append("TEMP LOW")
                toast_lines.append(f"Temp low: {inside_temp:.1f}°F (< {self.config.get('temp_alert_low', 65)}°F)")
            elif inside_temp > self.config.get('temp_alert_high', 85):
                alerts.append("TEMP HIGH")
                toast_lines.append(f"Temp high: {inside_temp:.1f}°F (> {self.config.get('temp_alert_high', 85)}°F)")
        
        if inside_humidity is not None:
            if inside_humidity < self.config.get('humidity_alert_low', 40):
                alerts.append("HUMIDITY LOW")
                toast_lines.append(f"Humidity low: {inside_humidity:.1f}% (< {self.config.get('humidity_alert_low', 40)}%)")
            elif inside_humidity > self.config.get('humidity_alert_high', 70):
                alerts.append("HUMIDITY HIGH")
                toast_lines.append(f"Humidity high: {inside_humidity:.1f}% (> {self.config.get('humidity_alert_high', 70)}%)")
        
        if alerts:
            alert_text = "⚠ " + " | ".join(alerts)
            self.alert_indicator.config(text=alert_text, foreground="#FF0000")
            # Only send notification if cooldown period has passed
            current_time = time.time()
            time_since_last = current_time - self.last_alert_time
            if time_since_last >= self.alert_cooldown_seconds:
                toast_message = " | ".join(toast_lines) if toast_lines else alert_text
                self.send_toast("AC Infinity Alert", toast_message)
                self.last_alert_time = current_time
                self.last_alert_message = toast_message
        else:
            self.alert_indicator.config(text="✓ Normal", foreground="#00AA00")
            self.last_alert_message = None
            self.last_alert_time = 0  # Reset cooldown when back to normal

    def send_toast(self, title, message, notification_type="info"):
        """
        Show a Windows toast notification if available.
        Manages notification queue to ensure only one displays at a time.
        """
        # Log the notification
        notif_id = self.notification_manager.log_notification(title, message, notification_type)
        
        # Close previous notification if one is active
        if self.last_closed_notification_ids:
            # We can't actually close the toast display once shown, but we track it
            self.last_closed_notification_ids.clear()
        
        if not self.toaster:
            # Fallback if toast library is unavailable
            try:
                messagebox.showinfo(title, message)
            except Exception:
                pass
            return
        
        try:
            # Try showing a toast; if it doesn't activate, fall back to dialog
            shown = False
            try:
                shown = self.toaster.show_toast(title, message, duration=5, threaded=True, sound=True)
            except Exception:
                shown = False

            # If the toast did not show, provide a reliable fallback
            if not shown:
                try:
                    messagebox.showinfo(title, message)
                except Exception:
                    pass
        except Exception:
            # Any unexpected error: ensure user still gets notified
            try:
                messagebox.showinfo(title, message)
            except Exception:
                pass

    def test_notification(self):
        """Trigger a test notification to verify alert delivery."""
        self.send_toast("AC Infinity Notification Test", "This is a test notification.")

    # ---------------- Timer Utilities ---------------- #
    def set_timer(self):
        """Prompt for a timer (minutes) and start it."""
        mins = simpledialog.askinteger("Set Timer", "Minutes from now:", minvalue=1, maxvalue=1440)
        if not mins:
            return
        self.start_timer_minutes(mins)

    def start_timer_minutes(self, mins: int):
        """Start a timer for the given minutes (no dialog)."""
        try:
            # Cancel previous timer
            if self.timer_after_id:
                self.root.after_cancel(self.timer_after_id)
                self.timer_after_id = None
            self.timer_end_ts = time.time() + int(mins) * 60
            self.timer_label = f"{int(mins)} minute timer"
            self.timer_after_id = self.root.after(int(int(mins) * 60000), self._timer_fired)
            messagebox.showinfo("Timer Set", f"Timer set for {int(mins)} minute(s).")
        finally:
            # Ensure legend label updates immediately
            self._update_timer_label()

    def cancel_timer(self):
        if self.timer_after_id:
            self.root.after_cancel(self.timer_after_id)
            self.timer_after_id = None
            self.timer_end_ts = None
            self.timer_label = None
            messagebox.showinfo("Timer", "Timer canceled.")
        else:
            messagebox.showinfo("Timer", "No active timer to cancel.")

    def _timer_fired(self):
        label = self.timer_label or "Timer"
        self.timer_after_id = None
        self.timer_end_ts = None
        self.timer_label = None
        # Prefer tray toast with default ding; fall back to dialog only if toast unavailable
        if self.toaster:
            self.send_toast("Timer Done", f"{label} finished.")
        else:
            messagebox.showinfo("Timer Done", f"{label} finished.")
        self._update_timer_label()

    def _timer_tick(self):
        """Update countdown label every second."""
        self._update_timer_label()
        self.root.after(1000, self._timer_tick)

    def _update_timer_label(self):
        """Refresh the legend timer label text with remaining time."""
        try:
            if not self.legend_timer_label:
                return
            if self.timer_end_ts:
                remaining = int(max(0, self.timer_end_ts - time.time()))
                m, s = divmod(remaining, 60)
                h, m = divmod(m, 60)
                prefix = self.timer_label or "Timer"
                if h:
                    txt = f"Timer: {prefix} — {h:01d}:{m:02d}:{s:02d}"
                else:
                    txt = f"Timer: {prefix} — {m:02d}:{s:02d}"
            else:
                txt = "Timer: --"
            self.legend_timer_label.config(text=txt)
            # Also push timer state into tray tooltip
            self._update_tray_title()
        except Exception:
            pass
    
    def refresh_sensors(self):
        """Refresh sensor readings."""
        try:
            device_id = self.selected_device.get('devId')
            device_info = self.selected_device.get('deviceInfo', {})
            
            # Inside (probe)
            sensors = device_info.get('sensors', [])
            inside_temp = None
            inside_humidity = None
            inside_vpd = None
            
            for sensor in sensors:
                sensor_type = sensor.get('sensorType')
                sensor_data = sensor.get('sensorData', 0)
                if sensor_type == 0:
                    inside_temp = sensor_data / 100.0
                elif sensor_type == 2:
                    inside_humidity = sensor_data / 100.0
                elif sensor_type == 3:
                    inside_vpd = sensor_data / 100.0
            
            # Outside (controller)
            outside_temp = device_info.get('temperatureF', 0) / 100.0
            outside_humidity = device_info.get('humidity', 0) / 100.0
            outside_vpd_raw = device_info.get('vpdnums', 0)
            outside_vpd = outside_vpd_raw / 100.0 if outside_vpd_raw else None
            
            # Update displays with color coding
            if inside_temp is not None:
                temp_color = self.get_value_color(inside_temp, 'temp')
                hum_color = self.get_value_color(inside_humidity, 'humidity')
                vpd_color = self.get_value_color(inside_vpd, 'vpd')

                temp_arrow = self._trend_arrow('inside_temp', inside_temp, 0.2)
                hum_arrow = self._trend_arrow('inside_humidity', inside_humidity, 0.5)
                vpd_arrow = self._trend_arrow('inside_vpd', inside_vpd, 0.03)
                
                self.inside_temp_label.config(text=f"{inside_temp:.1f}°F{temp_arrow}", foreground=temp_color)
                self.inside_humidity_label.config(text=f"{inside_humidity:.1f}%{hum_arrow}", foreground=hum_color)
                if inside_vpd is not None:
                    self.inside_vpd_label.config(text=f"{inside_vpd:.2f} kPa{vpd_arrow}", foreground=vpd_color)
                else:
                    self.inside_vpd_label.config(text="-- kPa", foreground="#888888")
                # Store latest values for sampler and tray tooltip
                self.latest_inside_temp = inside_temp
                self.latest_inside_humidity = inside_humidity
                self.latest_inside_vpd = inside_vpd
                
                # Check alerts
                self.check_alerts(inside_temp, inside_humidity)
            else:
                self.inside_temp_label.config(text="No Probe", foreground="#888888")
                self.inside_humidity_label.config(text="--", foreground="#888888")
                self.inside_vpd_label.config(text="--", foreground="#888888")
                self.alert_indicator.config(text="", foreground="gray")
                # Clear latest if no probe
                self.latest_inside_temp = None
                self.latest_inside_humidity = None
                self.latest_inside_vpd = None
                self._trend_arrow('inside_temp', None, 0)
                self._trend_arrow('inside_humidity', None, 0)
                self._trend_arrow('inside_vpd', None, 0)
            
            # Color code outside sensors too
            out_temp_color = self.get_value_color(outside_temp, 'temp')
            out_hum_color = self.get_value_color(outside_humidity, 'humidity')
            out_vpd_color = self.get_value_color(outside_vpd, 'vpd')
            
            out_temp_arrow = self._trend_arrow('outside_temp', outside_temp, 0.2)
            out_hum_arrow = self._trend_arrow('outside_humidity', outside_humidity, 0.5)
            out_vpd_arrow = self._trend_arrow('outside_vpd', outside_vpd, 0.03)

            self.outside_temp_label.config(text=f"{outside_temp:.1f}°F{out_temp_arrow}", foreground=out_temp_color)
            self.outside_humidity_label.config(text=f"{outside_humidity:.1f}%{out_hum_arrow}", foreground=out_hum_color)
            if outside_vpd is not None:
                self.outside_vpd_label.config(text=f"{outside_vpd:.2f} kPa{out_vpd_arrow}", foreground=out_vpd_color)
            else:
                self.outside_vpd_label.config(text="-- kPa", foreground="#888888")
            # Store latest outside values
            self.latest_outside_temp = outside_temp
            self.latest_outside_humidity = outside_humidity
            self.latest_outside_vpd = outside_vpd
            
            # Update tray tooltip with current summary (includes timer if active)
            self._update_tray_title()
        except Exception as e:
            self.log(f"Error refreshing sensors: {e}")
    
    def refresh_all(self):
        """Refresh all displays."""
        try:
            self.devices = self.client.get_devices()
            if self.devices:
                # Find current device in updated list
                current_id = self.selected_device.get('devId')
                for device in self.devices:
                    if device.get('devId') == current_id:
                        self.selected_device = device
                        break
        except Exception as e:
            self.log(f"Error refreshing device data: {e}")
        
        self.refresh_sensors()
        
        for port_num in self.port_controls.keys():
            self.update_port_display(port_num)
    
    def auto_refresh(self):
        """Background auto-refresh."""
        if not self.auto_refresh_active:
            return
        
        def background_refresh():
            try:
                devices = self.client.get_devices()
                if devices:
                    current_id = self.selected_device.get('devId')
                    for device in devices:
                        if device.get('devId') == current_id:
                            self.selected_device = device
                            break
                    self.root.after(0, self.update_ui_from_background)
            except:
                pass
        
        threading.Thread(target=background_refresh, daemon=True).start()
        try:
            interval = int(self.config.get('refresh_interval_ms', 5000))
        except Exception:
            interval = 5000
        self.root.after(max(500, interval), self.auto_refresh)
    
    def update_ui_from_background(self):
        """Update UI from background refresh."""
        self.refresh_sensors()
        self.check_and_update_port_speeds()
        # If chart open, redraw to reflect latest data
        try:
            if self.chart_window and self.chart_canvas:
                self.draw_chart()
        except Exception:
            pass
    
    def check_and_update_port_speeds(self):
        """Check and update port speeds if changed."""
        try:
            ports_data = self.selected_device.get('deviceInfo', {}).get('ports', [])
            
            for port_num in self.port_controls.keys():
                try:
                    # Skip ports that are currently being updated manually
                    if port_num in self.port_update_locks:
                        continue
                    
                    port_data = next((p for p in ports_data if p.get('port') == port_num), None)
                    if not port_data:
                        continue
                    
                    current_speed = port_data.get('speak', 0)
                    last_speed = self.last_port_speeds.get(port_num, -1)
                    
                    if current_speed != last_speed:
                        self.last_port_speeds[port_num] = current_speed
                        control = self.port_controls[port_num]
                        control['speed_display'].config(text=f"Speed: {current_speed}")
                        
                        if current_speed == 0:
                            control['power_status'].config(text="POWERED OFF", foreground="#CC0000")
                            control['is_on_var'].set(False)
                        else:
                            control['power_status'].config(text="POWERED ON", foreground="#00AA00")
                            control['is_on_var'].set(True)
                            control['last_on_speed'] = current_speed
                except:
                    pass
        except:
            pass
    
    def start_auto_refresh(self):
        """Start automatic background refresh."""
        if self.auto_refresh_active:
            return
        self.auto_refresh_active = True
        self.log("Auto-refresh started")
        self.auto_refresh()
    
    def stop_auto_refresh(self):
        """Stop automatic background refresh."""
        self.auto_refresh_active = False
        self.log("Auto-refresh stopped")


def main():
    root = tk.Tk()
    app = SimplifiedACInfinityGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()

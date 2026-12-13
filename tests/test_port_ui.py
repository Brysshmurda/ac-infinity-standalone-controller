"""Exercise the real Tk forms with no login, network, or saved settings."""

import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import Mock, patch

from simple_gui_enhanced import SimplifiedACInfinityGUI as GUI
from tests.test_ports import controller


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class PortFormTests(unittest.TestCase):
    def test_inventory_labels_and_schedule_selection(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        gui = GUI.__new__(GUI)
        gui.root = root
        gui.auto_refresh_active = False
        gui.timer_end_ts = gui.timer_label = None
        gui.client = Mock()
        gui.client.get_port_settings.return_value = {}
        gui.log = gui._update_tray_title = Mock()
        gui.get_logo_path = lambda: ""
        gui.scheduler = Mock(running=True, read_only=False, paused={})
        gui.scheduler.get_all_actions.return_value = []
        gui.port_controls = {}
        gui.last_port_speeds = {}
        gui.history = {}
        gui.trend_last_values = {}
        gui.config = {}
        gui.devices = [controller(8, {1: 10, 6: 6, 7: 6, 8: 5}), controller(2, {1: 4}, "other")]
        gui.selected_device = gui.devices[0]
        gui.selected_device["deviceInfo"].update(temperatureF=7974, humidity=4675,
                                                  vpdnums=184, sensors=None)
        gui.create_main_interface()
        self.assertEqual(list(gui.port_controls), [1, 6, 7, 8])
        self.assertTrue(gui.inside_temp_label.cget("text").startswith("79.74"))
        self.assertIn("Unknown", gui.port_controls[7]["frame"].cget("text"))

        gui.show_rename_ports()
        dialog = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
        dialog.withdraw()
        combos = [w for w in descendants(dialog) if isinstance(w, ttk.Combobox)]
        self.assertEqual(len(combos), 4)
        for combo, label in zip(combos, ["Fan", "Fan", "Humidifier", "Exhaust Fan"]):
            combo.set(label)
        with patch("simple_gui_enhanced.Config.save"):
            next(w for w in descendants(dialog) if isinstance(w, ttk.Button)).invoke()
        self.assertIn("Humidifier", gui.port_controls[7]["frame"].cget("text"))
        self.assertIn("Exhaust Fan", gui.port_controls[8]["frame"].cget("text"))

        gui.show_scheduler_window()
        win = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
        win.withdraw()
        next(w for w in descendants(win) if isinstance(w, ttk.Button)
             and "Add Action" in w.cget("text")).invoke()
        for widget in descendants(win):
            if isinstance(widget, tk.Toplevel):
                widget.withdraw()
        choices = [w for w in descendants(win) if isinstance(w, ttk.Combobox)]
        self.assertEqual(len(choices[1].cget("values")), 8)
        choices[0].current(1)
        root.update_idletasks()
        choices[0].event_generate("<<ComboboxSelected>>")
        self.assertEqual(len(choices[1].cget("values")), 2)
        gui.client.set_device_port.assert_not_called()

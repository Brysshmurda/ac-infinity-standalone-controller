"""Exercise the real Tk forms with no login, network, or saved settings."""

import tkinter as tk
from datetime import datetime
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
    def setUp(self):
        root = tk.Tk()
        root.withdraw()
        self.addCleanup(root.destroy)
        self.addCleanup(root.update_idletasks)
        gui = GUI.__new__(GUI)
        gui.root = root
        gui.auto_refresh_active = False
        gui.timer_after_id = gui.timer_end_ts = gui.timer_label = None
        gui.client = Mock()
        gui.automation = None
        gui.chart_window = None
        gui.port_update_locks = {}
        gui.client.get_port_settings.return_value = {"atType": 2, "isOpenAutomation": 0}
        gui.log = gui._update_tray_title = Mock()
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
        self.gui = gui

    def test_last_updated_tracks_successful_polls_even_with_same_values(self):
        gui = self.gui
        devices = gui.devices
        label = gui.last_updated_label
        self.assertIn("Last updated", label.cget("text"))
        with patch("simple_gui_enhanced.datetime") as clock:
            clock.now.return_value = datetime(2026, 12, 13, 14, 10, 5)
            gui.apply_inventory(devices, gui.client)
            self.assertIn("02:10:05", label.cget("text"))
            clock.now.return_value = datetime(2026, 12, 13, 14, 10, 10)
            gui.client.get_devices.return_value = devices
            gui.refresh_all()
            last_success = label.cget("text")
            self.assertIn("02:10:10", last_success)
            clock.now.return_value = datetime(2026, 12, 13, 14, 10, 15)
            gui.client.get_devices.side_effect = TimeoutError()
            gui.refresh_all()
            gui.refresh_sensors()
            gui.apply_inventory([], gui.client)
            gui.apply_inventory(devices, Mock())
            gui.apply_inventory([devices[1]], gui.client)
            self.assertEqual(label.cget("text"), last_success)

    def test_inventory_labels_and_schedule_selection(self):
        gui = self.gui
        root = gui.root
        self.assertEqual(list(gui.port_controls), [1, 6, 7, 8])
        self.assertTrue(gui.inside_temp_label.cget("text").startswith("79.74"))
        self.assertIn("Unknown", gui.port_controls[7]["row"].title.cget("text"))

        gui.show_rename_ports()
        dialog = next(w for w in root.winfo_children() if isinstance(w, tk.Toplevel))
        dialog.withdraw()
        combos = [w for w in descendants(dialog) if isinstance(w, ttk.Combobox)]
        self.assertEqual(len(combos), 4)
        for combo, label in zip(combos, ["Fan", "Fan", "Humidifier", "Exhaust Fan"]):
            combo.set(label)
        with patch("simple_gui_enhanced.Config.save"):
            next(w for w in descendants(dialog) if isinstance(w, ttk.Button)).invoke()
        self.assertIn("Humidifier", gui.port_controls[7]["row"].title.cget("text"))
        self.assertIn("Exhaust Fan", gui.port_controls[8]["row"].title.cget("text"))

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

    def test_card_history_uses_only_fresh_samples_from_selected_controller(self):
        gui = self.gui
        temp = gui.dashboard.cards["temp"]
        self.assertEqual(list(temp.samples), [79.74])
        gui.refresh_sensors()
        gui.apply_inventory([], gui.client)
        gui.apply_inventory(gui.devices, Mock())
        self.assertEqual(list(temp.samples), [79.74])
        info = gui.selected_device["deviceInfo"]
        info.update(sensors=[{"sensorType": 0, "sensorData": 7743}])
        gui.apply_inventory(gui.devices, gui.client)
        self.assertIn("probe", temp.source["text"])
        self.assertIn("79.74", temp.secondary["text"])
        info.update(sensors=[], temperatureF=None)
        gui.apply_inventory(gui.devices, gui.client)
        self.assertEqual(list(temp.samples), [79.74, 77.43, None])
        self.assertEqual(temp.value["text"], "--")
        self.assertEqual(temp.secondary["text"], "")
        gui.dashboard.select_device(list(gui.device_choices)[1])
        self.assertEqual(list(temp.samples), [None])
        self.assertEqual(gui.dashboard.count["text"], "1 of 2 ports")
        self.assertEqual(gui.selected_device["devId"], "other")
        gui.scheduler.prepare_manual.assert_not_called()

    def test_ranges_and_alert_settings_are_independent(self):
        gui = self.gui
        card = gui.dashboard.cards["vpd"]
        self.assertEqual(card.badge["text"].strip(), "High")
        with patch("simple_gui_enhanced.Config.save"):
            gui.dashboard.alerts.invoke()
        self.assertEqual(gui.alert_indicator["text"], "")
        self.assertEqual(card.badge["text"].strip(), "High")
        gui.config["vpd_green_max"] = 2
        gui.update_legend()
        self.assertEqual(card.badge["text"], "")
        gui.show_range_legend()
        self.assertTrue(gui.legend_frame.winfo_exists())

    def test_power_and_level_controls_wait_for_confirmed_speeds(self):
        gui = self.gui
        gui.set_port_speed = Mock()
        row = gui.port_controls[1]["row"]
        row.plus.invoke()
        gui.set_port_speed.assert_not_called()
        row.minus.invoke()
        gui.set_port_speed.assert_called_once_with(1, 9)
        self.assertEqual(row.speed, 10)
        gui.display_speed(1, 9)
        row.switch.invoke()
        gui.set_port_speed.assert_called_with(1, 0)
        gui.client.get_port_settings.return_value = {"atType": 1, "onSelfSpead": 9}
        gui.update_port_display(1)
        self.assertFalse(row.switch.active)
        row.switch.invoke()
        gui.set_port_speed.assert_called_with(1, 9)
        gui.check_and_update_port_speeds()
        self.assertEqual(row.speed, 10)
        self.assertTrue(row.switch.active)

    def test_read_only_paused_pending_and_offline_disable_all_inputs(self):
        gui = self.gui
        gui.set_port_speed = Mock()
        row = gui.port_controls[6]["row"]

        def assert_blocked():
            gui.refresh_write_controls()
            for button in (row.plus, row.minus, row.number, row.switch):
                self.assertFalse(button.enabled)
                button.invoke()
            row.request(3)
            gui.set_port_speed.assert_not_called()

        gui.scheduler.read_only = True
        assert_blocked()
        gui.scheduler.read_only = False
        gui.scheduler.paused["large"] = "failure"
        assert_blocked()
        gui.scheduler.paused.clear()
        gui.port_update_locks[("large", 6)] = 123
        assert_blocked()
        self.assertTrue(gui.port_controls[1]["row"].enabled)
        gui.selected_device["deviceInfo"]["ports"][1]["speak"] = 3
        gui.check_and_update_port_speeds()
        self.assertEqual(row.speed, 6)
        gui.port_update_locks.clear()
        gui.selected_device["deviceInfo"]["online"] = 0
        assert_blocked()
        gui.selected_device["deviceInfo"]["online"] = 1
        gui.apply_inventory(gui.devices, gui.client)
        self.assertTrue(row.enabled)
        self.assertEqual(row.speed, 3)

    def test_refresh_rate_changes_replace_prior_poll_job(self):
        gui = self.gui
        with patch("simple_gui_enhanced.Config.save"), patch("simple_gui_enhanced.threading.Thread"):
            gui.set_refresh_rate(2)
            first = gui.refresh_job
            gui.set_refresh_rate(10)
            self.assertNotIn(first, gui.root.tk.call("after", "info"))
            self.assertIn("10s", gui.dashboard.auto.text)
            self.assertEqual(gui.config["refresh_interval_ms"], 10000)
            gui.set_refresh_rate(0)
            self.assertIsNone(gui.refresh_job)
            self.assertIn("off", gui.dashboard.auto.text)

    def test_timer_button_tracks_start_and_cancel(self):
        gui = self.gui
        with patch("simple_gui_enhanced.messagebox.showinfo"):
            gui.start_timer_minutes(5)
            self.assertIn(":", gui.dashboard.timer.text)
            gui.dashboard.timer.invoke()
            self.assertIsNone(gui.timer_end_ts)
            self.assertEqual(gui.dashboard.timer.text, "Set timer")

    def test_resizing_and_bar_clicks_with_eight_connected_ports(self):
        gui = self.gui
        root = gui.root
        root.attributes("-alpha", 0)
        root.geometry("820x660")
        root.deiconify()
        root.update()
        view = gui.dashboard
        self.assertFalse(view.scroll.winfo_ismapped())
        gui.apply_inventory([controller(8, dict.fromkeys(range(1, 9), 6))], gui.client)
        root.update()
        self.assertTrue(view.scroll.winfo_ismapped())
        gui.set_port_speed = Mock()
        row = gui.port_controls[1]["row"]
        row.bars.event_generate("<Button-1>", x=row.bars.winfo_width()-1, y=15)
        gui.set_port_speed.assert_called_once_with(1, 10)
        for size in ["820x660", "1250x900"]:
            root.geometry(size)
            root.update()
            self.assertLess(view.cards["temp"].winfo_x(), view.cards["humidity"].winfo_x())
            self.assertLessEqual(view.table.winfo_y()+view.table.winfo_height(), view.timer.winfo_y())
            self.assertLessEqual(row.bars.winfo_x()+row.bars.winfo_width(), row.minus.winfo_x())
        gui.apply_inventory([controller(8, {})], gui.client)
        root.update()
        self.assertFalse(view.scroll.winfo_ismapped())
        self.assertTrue(view.empty.winfo_ismapped())

    def test_level_command_is_reserved_and_uses_the_original_controller(self):
        gui = self.gui
        gui.controller = Mock()
        row = gui.port_controls[7]["row"]
        gui.scheduler.prepare_manual.side_effect = lambda device, port, run: run
        with patch("simple_gui_enhanced.threading.Thread") as worker:
            row.plus.invoke()
            row.plus.invoke()
            worker.assert_called_once()
            self.assertTrue(row.pending)
            self.assertFalse(row.enabled)
            gui.dashboard.select_device(list(gui.device_choices)[1])
            with patch.object(gui.root, "after", side_effect=lambda ms, fn: fn()):
                worker.call_args.kwargs["target"]()
        gui.controller.set_manual_speed.assert_called_once_with("large", 7, 7, displayed_level=6)
        self.assertEqual(gui.port_update_locks, {})
        self.assertEqual(gui.port_controls[1]["row"].speed, 4)

    def test_explicit_light_theme_and_logo_fallback(self):
        from dashboard_art import LIGHT

        gui = self.gui
        gui.dashboard.destroy()
        gui.config["dark_mode"] = False
        gui.get_logo_path = lambda: ""
        gui.create_main_interface()
        self.assertEqual(gui.dashboard["bg"], LIGHT["bg"])
        self.assertEqual(gui.dashboard.logo["text"], "Smokology")
        self.assertEqual(gui.dashboard.cards["temp"].value["fg"], LIGHT["text"])

    def test_controller_schedules_are_separate_from_desktop_actions(self):
        gui = self.gui
        gui.apply_theme()
        row = gui.port_controls[6]["row"]
        row.set_settings(dict(atType=7, schedStartTime=240, schedEndtTime=59))
        self.assertEqual(row.mode.text, "Schedule")
        self.assertIn("04:00", row.subtitle["text"])
        gui.show_scheduler_window()
        win = next(w for w in gui.root.winfo_children() if isinstance(w, tk.Toplevel))
        win.withdraw()
        controller, desktop = [w for w in descendants(win) if isinstance(w, ttk.Treeview)]
        style = ttk.Style(gui.root)
        for table in (controller, desktop):
            for state in ((), ("selected",)):
                bg = gui.root.winfo_rgb(style.lookup(table.winfo_class(), "background", state))
                fg = gui.root.winfo_rgb(style.lookup(table.winfo_class(), "foreground", state))
                self.assertGreater(min(fg) - max(bg), 30000)
        self.assertEqual(controller.get_children(), ("1", "6", "7", "8"))
        self.assertIn("00:59", controller.set("6", "Saved schedule"))
        self.assertFalse(desktop.get_children())
        gui.show_port_mode = Mock()
        row.switch.invoke()
        gui.show_port_mode.assert_called_once_with(6)
        gui.scheduler.prepare_manual.assert_not_called()

    def test_mode_dialog_requires_confirmation_and_respects_pause(self):
        gui = self.gui
        row = gui.port_controls[8]["row"]
        settings = dict(atType=2, isOpenAutomation=0, activeHt=1, devHtf=75,
                        onSpead=5, offSpead=0)
        gui.client.get_port_settings.return_value = settings
        gui.client.get_automation_groups.return_value = []
        gui.controller = Mock()
        gui.scheduler.prepare_manual.side_effect = lambda device, port, run: run

        def open_mode():
            with patch("schedule_view.threading.Thread") as reader:
                row.mode.invoke()
                with patch.object(gui.root, "after", side_effect=lambda ms, fn, *a: fn(*a)):
                    reader.call_args.kwargs["target"]()
            dialog = next(w for w in gui.root.winfo_children() if isinstance(w, tk.Toplevel))
            dialog.withdraw()
            button = next(w for w in descendants(dialog) if isinstance(w, ttk.Button)
                          and w["text"] == "Auto")
            return dialog, button

        gui.scheduler.paused["large"] = "Cloud error"
        gui.refresh_write_controls()
        dialog, button = open_mode()
        self.assertTrue(button.instate(["disabled"]))
        dialog.destroy()
        gui.scheduler.paused.clear()
        gui.refresh_write_controls()
        dialog, button = open_mode()
        with patch("schedule_view.messagebox.askyesno", return_value=False):
            button.invoke()
        gui.scheduler.prepare_manual.assert_not_called()
        with patch("schedule_view.messagebox.askyesno", return_value=True), patch(
                "simple_gui_enhanced.threading.Thread") as worker:
            button.invoke()
            self.assertTrue(row.pending)
            self.assertEqual(row.mode.text, "Manual on")
            with patch.object(gui.root, "after", side_effect=lambda ms, fn: fn()), patch.object(
                    gui, "refresh_all"):
                worker.call_args.kwargs["target"]()
        gui.client.switch_port_mode.assert_called_once_with("large", 8, 3, settings)
        self.assertFalse(row.pending)

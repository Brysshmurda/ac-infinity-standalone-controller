"""Offline startup and exit tests. Never use the user's stored login."""

import os
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest.mock import Mock, patch

from cloud_policy import CloudError
from config import Config, application_directory
from simple_gui_enhanced import SimplifiedACInfinityGUI as GUI


class StartupTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_paths_ignore_launch_directory(self):
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.folder)
        expected = Path(__file__).resolve().parents[1]
        self.assertEqual(application_directory(), expected)
        self.assertEqual(Config.CONFIG_FILE, expected / "ac_infinity_config.json")
        with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "executable", str(self.folder / "install" / "app.exe")):
            self.assertEqual(application_directory(), self.folder / "install")

    def make_gui(self):
        file = patch.object(Config, "CONFIG_FILE", self.folder / "settings.json")
        file.start()
        self.addCleanup(file.stop)
        gui = GUI.__new__(GUI)
        gui.root = tk.Tk()
        gui.root.withdraw()
        self.addCleanup(self.cleanup_root, gui.root)
        gui.config = {}
        self.assertTrue(Config.remember(gui.config, "mock@example.org", "dummy-password"))
        Config.save(gui.config)
        gui.log = Mock()
        gui.instance_manager = Mock()
        gui.scheduler = Mock()
        gui.tray_icon = Mock()
        gui.get_logo_path = lambda: ""
        gui.create_main_interface = Mock()
        gui.start_auto_refresh = Mock()
        return gui

    @staticmethod
    def cleanup_root(root):
        try:
            root.update_idletasks()
            root.destroy()
        except tk.TclError:
            pass  # Exit already destroyed the window.

    def click(self, gui, title):
        frame, = gui.root.winfo_children()
        next(w for w in frame.winfo_children()
             if isinstance(w, ttk.Button) and w["text"] == title).invoke()

    @patch("simple_gui_enhanced.ACInfinityClient")
    def test_timeout_then_retry_without_retyping_password(self, client):
        gui = self.make_gui()
        client.return_value.login.side_effect = [CloudError("Timeout", transient=True), None]
        client.return_value.get_devices.return_value = [{"devId": "example"}]
        gui.attempt_auto_login()
        self.assertEqual(Config.password(Config.load()), "dummy-password")
        self.click(gui, "Retry saved login")
        gui.create_main_interface.assert_called_once()
        gui.start_auto_refresh.assert_called_once()
        self.assertEqual(client.call_count, 2)
        self.assertEqual(Config.password(Config.load()), "dummy-password")

    @patch("simple_gui_enhanced.ACInfinityClient")
    def test_inventory_failure_then_exit_preserves_login(self, client):
        gui = self.make_gui()
        client.return_value.get_devices.side_effect = CloudError("503", transient=True)
        gui.attempt_auto_login()
        gui.root.update_idletasks()
        gui.quit_app()
        self.assertEqual(Config.password(Config.load()), "dummy-password")

    @patch("simple_gui_enhanced.ACInfinityClient")
    def test_explicit_forget_after_empty_inventory(self, client):
        gui = self.make_gui()
        client.return_value.get_devices.return_value = []
        gui.attempt_auto_login()
        self.click(gui, "Forget saved login")
        saved = Config.load()
        self.assertFalse(saved["remember_me"])
        self.assertNotIn("protected_password", saved)
        self.assertNotIn("saved_email", saved)

    @patch("simple_gui_enhanced.messagebox.askyesno", return_value=False)
    def test_no_exits_even_when_settings_directory_is_read_only(self, prompt):
        gui = self.make_gui()
        gui.create_login_screen()
        gui.root.update_idletasks()
        with patch.object(Config, "save", side_effect=PermissionError):
            gui.on_closing()
        prompt.assert_called_once()
        gui.scheduler.stop.assert_called_once()
        gui.instance_manager.release_lock.assert_called_once()
        gui.tray_icon.stop.assert_called_once()
        with self.assertRaises(tk.TclError):
            gui.root.winfo_exists()

    @patch("simple_gui_enhanced.messagebox.askyesno", return_value=True)
    def test_yes_keeps_app_in_tray(self, prompt):
        gui = self.make_gui()
        gui.on_closing()
        self.assertEqual(gui.root.state(), "withdrawn")
        gui.scheduler.stop.assert_not_called()
        gui.tray_icon.stop.assert_not_called()
        gui.instance_manager.release_lock.assert_not_called()

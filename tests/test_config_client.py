import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
import pywintypes
import win32crypt

from ac_infinity_client import ACInfinityClient
from config import Config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "config.json"
        config_path = patch.object(Config, "CONFIG_FILE", self.path)
        config_path.start()
        self.addCleanup(config_path.stop)
        self.legacy = dict(saved_email="mock@example.org", saved_password="dummy-password",
                           remember_me=True, dark_mode=True)
        self.path.write_text(json.dumps(self.legacy))

    def test_legacy_password_migrates_and_round_trips(self):
        Config.load()
        self.assertNotIn("dummy-password", self.path.read_text())
        self.assertNotIn("saved_password", self.path.read_text())
        data = Config.load()
        self.assertEqual(Config.password(data), "dummy-password")
        data["saved_email"] = "other@example.org"
        self.assertIsNone(Config.password(data))

    def test_protection_failure_does_not_fall_back_to_plaintext(self):
        with patch.object(win32crypt, "CryptProtectData", side_effect=pywintypes.error()):
            data = Config.load()
        self.assertFalse(data["remember_me"])
        self.assertNotIn("dummy-password", self.path.read_text())

    def test_portable_settings_exclude_credentials(self):
        for data in (self.legacy, Config.load()):
            self.assertEqual(Config.portable(data), {"dark_mode": True})

    def test_logout_removes_credentials(self):
        data = Config.load()
        Config.forget(data)
        Config.save(data)
        self.assertEqual(Config.load(), {"dark_mode": True, "remember_me": False})


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.client = ACInfinityClient("mock@example.org", "dummy-password")
        self.client.session = Mock()
        self.client.session.headers = {}
        self.client.session.post.return_value.json.return_value = {
            "code": 200, "data": {"token": "dummy", "appId": "42"}
        }
        self.client.session.put.return_value.json.return_value = {"code": 200}

    def test_every_endpoint_uses_https_and_timeouts(self):
        client = self.client
        client.login()
        client.get_devices()
        client.get_device_info("id")
        client.get_port_settings("id", 1)
        client.get_device_settings("id")
        client.get_device_history("id")
        client._set_ai_controller_port("id", 1, {}, {})
        client._set_standard_controller_port("id", 1, {}, {})
        calls = client.session.post.call_args_list + client.session.put.call_args_list
        self.assertEqual(len(calls), 8)
        for call in calls:
            self.assertTrue(call.args[0].startswith("https://"))
            self.assertEqual(call.kwargs["timeout"], (5, 15))
            self.assertFalse(call.kwargs["allow_redirects"])

    def test_network_errors_hide_device_query(self):
        self.client.session.put.side_effect = requests.Timeout("url?devId=private")
        with self.assertRaisesRegex(Exception, "Timeout") as error:
            self.client._set_ai_controller_port("id", 1, {}, {})
        self.assertNotIn("private", str(error.exception))


class InstallerTests(unittest.TestCase):
    def test_installer_and_development_use_runtime_requirements(self):
        root = Path(__file__).resolve().parents[1]
        self.assertIn("install -r requirements.txt", (root / "INSTALL_AND_RUN.bat").read_text())
        self.assertIn("-r requirements.txt", (root / "requirements-dev.txt").read_text())
        self.assertIn("win10toast==", (root / "requirements.txt").read_text())
        from simple_gui_enhanced import ToastNotifier
        self.assertIsNotNone(ToastNotifier)

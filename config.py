import json
import os
import sys
from pathlib import Path

import pywintypes
import win32crypt


def application_directory():
    """Windows startup can set the working directory to System32."""
    entry = sys.executable if getattr(sys, "frozen", False) else __file__
    return Path(entry).resolve().parent


class Config:
    """Configuration management."""
    APP_DIR = application_directory()
    CONFIG_FILE = APP_DIR / "ac_infinity_config.json"

    @staticmethod
    def load():
        """Load configuration from file."""
        if os.path.exists(Config.CONFIG_FILE):
            try:
                with open(Config.CONFIG_FILE, 'r', encoding="utf8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                data = None
            if isinstance(data, dict) and "saved_password" in data:
                password = data.pop("saved_password")
                if password and data.get("remember_me") and data.get("saved_email"):
                    Config.remember(data, data["saved_email"], password)
                Config.save(data)
            if isinstance(data, dict):
                return data
        return {
            'port_labels': {},
            'dark_mode': True,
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
        data = dict(config)
        data.pop("saved_password", None)
        path = Path(Config.CONFIG_FILE)
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf8")
        temp.replace(path)

    @staticmethod
    def portable(data):
        private = {"remember_me", "saved_email", "saved_password", "protected_password"}
        return {k: v for k, v in data.items() if k not in private}

    @staticmethod
    def forget(config):
        for key in ("saved_password", "protected_password", "saved_email"):
            config.pop(key, None)
        config["remember_me"] = False

    @staticmethod
    def remember(config, email, password):
        Config.forget(config)
        try:
            blob = win32crypt.CryptProtectData(
                password.encode("utf8"), "AC Infinity", email.encode("utf8"), None, None, 1
            )
        except pywintypes.error:
            return False
        config.update(saved_email=email, protected_password=blob.hex(), remember_me=True)
        return True

    @staticmethod
    def password(config):
        if not config.get("remember_me"):
            return None
        try:
            blob = bytes.fromhex(config["protected_password"])
            entropy = config["saved_email"].encode("utf8")
            return win32crypt.CryptUnprotectData(blob, entropy, None, None, 1)[1].decode("utf8")
        except (KeyError, ValueError, TypeError, pywintypes.error):
            return None

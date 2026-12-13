import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from config import Config
from device_type_manager import DeviceTypeManager, identify_equipment, save_port_preferences
from simple_gui_enhanced import SimplifiedACInfinityGUI as GUI


class EquipmentTests(unittest.TestCase):
    def test_unrecognized_equipment_including_port_one(self):
        client = Mock()
        client.get_port_settings.return_value = {"devSetting": None}
        self.assertEqual(DeviceTypeManager(client).get_device_type("a", 1)["type"], "unknown")
        for item in (None, {}, {"devType": 999}, {"portName": "Not a fan"}):
            self.assertEqual(identify_equipment({}, item)["name"], "Unknown")

    def test_exact_names_and_metadata(self):
        for name, expected in (("Humidifier", "humidifier"), ("Dehumidifier", "dehumidifier"),
                               ("  EXHAUST ", "exhaust_fan"), ("Fan", "fan")):
            self.assertEqual(identify_equipment({}, {"portName": name})["type"], expected)
        self.assertEqual(identify_equipment({"devSetting": {"isOpenDoseTime": 1}})["type"], "light")
        self.assertEqual(identify_equipment({"deviceType": "humidifier"})["type"], "humidifier")

    def test_known_device_code_precedes_name_but_accepts_override(self):
        settings = {"devSetting": {"secFucDevtype": "1793"}}
        port = {"portName": "Light"}
        self.assertEqual(identify_equipment(settings, port)["type"], "oscillating_fan")
        self.assertEqual(identify_equipment(settings, port, "fan")["type"], "fan")
        self.assertEqual(identify_equipment(settings, port, "unknown")["type"], "unknown")

    def test_saved_overrides_remain_local_to_controller_and_port(self):
        config = {}
        for port, kind in ((1, "fan"), (6, "fan"), (7, "humidifier"), (8, "exhaust_fan")):
            save_port_preferences(config, "large", port, f"Device {port}", kind)
        save_port_preferences(config, "other", 7, "Second", "fan")
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(Config, "CONFIG_FILE", Path(directory) / "config.json"):
                Config.save(config)
                saved = Config.load()
        gui = Mock(selected_device={"devId": "large"}, config=saved,
                   port_controls={port: {"frame": Mock(), "detected": identify_equipment({})}
                                  for port in (1, 6, 7, 8)})
        GUI.refresh_port_labels(gui)
        for port, expected in ((1, "Fan"), (6, "Fan"), (7, "Humidifier"), (8, "Exhaust Fan")):
            gui.port_controls[port]["frame"].configure.assert_called_once_with(
                text=f"Device {port} ({expected})")
        save_port_preferences(saved, "large", 7, "Mist", None)
        GUI.refresh_port_labels(gui)
        gui.port_controls[7]["frame"].configure.assert_called_with(text="Mist (Unknown)")
        self.assertNotIn("large_7", saved["port_types"])
        self.assertEqual(saved["port_types"]["other_7"], "fan")
        self.assertFalse(gui.client.mock_calls)
        self.assertFalse(gui.controller.mock_calls)

    def test_missing_metadata_cannot_assign_capabilities(self):
        result = identify_equipment({}, override="oscillating_fan")
        self.assertEqual(result["devtype"], 0)
        self.assertEqual(result["source"], "override")
        with self.assertRaises(ValueError):
            save_port_preferences({}, "device", 1, "Fan", "not_supported")

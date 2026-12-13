import unittest
from unittest.mock import Mock

from automation import Automation
from ports import device_choices, online_ports, port_numbers
from scheduler import ScheduleAction
from simple_gui_enhanced import SimplifiedACInfinityGUI as GUI


def controller(count, active, device_id="large"):
    return {"devId": device_id, "devName": "Controller", "devPortCount": count,
            "deviceInfo": {"ports": [
                {"port": str(port), "online": 1, "speak": speed}
                for port, speed in active.items()
            ]}}


class PortTests(unittest.TestCase):
    def setUp(self):
        self.large = controller("8", {1: 10, 6: 6, 7: 6, 8: 5})
        self.small = controller(2, {2: 1}, "small")

    def test_capacity_and_connected_ports_are_distinct(self):
        self.assertEqual(port_numbers(self.large), list(range(1, 9)))
        self.assertEqual(list(online_ports(self.large)), [1, 6, 7, 8])
        self.assertEqual(port_numbers(self.small), [1, 2])
        self.assertEqual(port_numbers(controller(4, {})), [1, 2, 3, 4])

    def test_missing_capacity_preserves_gaps_and_rejects_bad_entries(self):
        device = controller(None, {0: 1, 2: 4, 8: 2, 99: 9})
        device["deviceInfo"]["ports"].extend([None, {}, {"port": "bad"}])
        self.assertEqual(port_numbers(device), [2, 8])
        self.assertEqual(port_numbers({"deviceInfo": None}), [])

    def test_same_names_do_not_merge_controllers(self):
        choices = device_choices([self.large, self.small])
        self.assertEqual(list(choices.values()), ["large", "small"])
        gui = Mock(devices=[self.small, self.large], device_choices=choices)
        gui.device_var.get.return_value = next(iter(choices))
        GUI.on_device_change(gui)
        self.assertIs(gui.selected_device, self.large)

    def test_gui_loads_high_ports_even_if_metadata_fails(self):
        gui = Mock(selected_device=self.large, port_controls={}, last_port_speeds={}, config={"port_labels": {"large_8": "Vent"}})
        gui.ports_frame.winfo_children.return_value = []
        gui.create_port_control.side_effect = lambda *args: {}
        gui.client.get_port_settings.side_effect = TimeoutError()
        GUI.load_port_controls(gui)
        self.assertEqual(gui.last_port_speeds[8], 5)
        self.assertEqual(list(gui.port_controls), [1, 6, 7, 8])
        self.assertEqual(gui.create_port_control.call_args.args[1:3], (8, "Vent"))
        self.assertEqual(gui.create_port_control.call_args.args[4], 5)

    def test_dispatch_validates_current_controller_inventory(self):
        client = Mock()
        dispatch = Automation(client, [self.small, self.large])
        action = ScheduleAction("a", "small", 8, "turn_off", trigger_value="12:00")
        self.assertFalse(dispatch(action))
        action.device_id = "large"
        dispatch(action)
        dispatch.update_devices([self.small])
        self.assertFalse(dispatch(action))
        client.turn_off_port.assert_called_once_with("large", 8)

    def test_refresh_preserves_selection_and_rebuilds_changed_ports(self):
        gui = Mock(selected_device=self.large, port_controls={1: {}})
        GUI.apply_inventory(gui, [self.small, self.large], gui.client)
        self.assertIs(gui.selected_device, self.large)
        gui.load_port_controls.assert_called_once()
        GUI.apply_inventory(gui, [self.small], Mock())
        self.assertIs(gui.selected_device, self.large)

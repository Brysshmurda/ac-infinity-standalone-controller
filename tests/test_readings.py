import math
import unittest
from unittest.mock import Mock

from chart_views import ChartViews, draw_series
from device_manager import SensorMonitor
from readings import decode_readings
from simple_gui_enhanced import SimplifiedACInfinityGUI as GUI


class ReadingTests(unittest.TestCase):
    def test_controller_only_inventory(self):
        # Synthetic inventory in hundredths, based on the reported display values.
        info = {"temperatureF": 7974, "humidity": 4675, "vpdnums": 184, "sensors": None}
        client = Mock()
        client.get_devices.return_value = [{"devId": 1, "deviceInfo": info}]
        result = SensorMonitor(client).get_current_readings("1")
        self.assertEqual(result["temperature_f"], 79.74)
        self.assertEqual(result["humidity"], 46.75)
        self.assertEqual(result["vpd"], 1.84)
        self.assertEqual(result["sensor_location"], "controller")

    def test_partial_probe_and_malformed_entries(self):
        info = {"sensors": [None, 2, {}, {"sensorType": "0", "sensorData": "7500"},
                            {"sensorType": 2, "sensorData": "bad"}],
                "temperatureF": 8000, "humidity": "4500", "vpdnums": None}
        result = decode_readings(info)
        self.assertEqual(result["temperature_f"], 75)
        self.assertEqual(result["controller"]["temperature_f"], 80)
        self.assertEqual(result["humidity"], 45)
        self.assertIsNone(result["vpd"])
        self.assertEqual(result["sources"], {"temperature_f": "probe", "humidity": "controller",
                                              "vpd": "unavailable"})
        self.assertEqual(result["sensor_location"], "mixed")

    def test_zero_is_a_reading(self):
        result = decode_readings({"sensors": [{"sensorType": 3, "sensorData": 0}],
                                  "temperature": 0, "humidity": 0, "vpdnums": 210})
        self.assertEqual(result["vpd"], 0)
        self.assertEqual(result["humidity"], 0)
        self.assertEqual(result["temperature_f"], 32)

    def test_absent_nonfinite_or_wrong_types(self):
        for info in (None, {}, [], {"temperature": "NaN", "humidity": True,
                                     "temperatureF": "inf", "vpdnums": {}}):
            self.assertEqual(decode_readings(info)["sensor_location"], "unavailable")

    def test_gui_replaces_stale_values_and_keeps_valid_fields(self):
        gui = Mock(selected_device={"devId": 1, "deviceInfo": {"humidity": 5050}},
                   history={}, source_labels={k: Mock() for k in ("temperature_f", "humidity", "vpd")})
        gui._trend_arrow.return_value = ""
        GUI.refresh_sensors(gui)
        gui.check_alerts.assert_called_once_with(None, 50.5)
        self.assertIsNone(gui.latest_inside_temp)
        self.assertEqual(gui.inside_temp_label.configure.call_args.kwargs["text"], "--")
        self.assertEqual(gui.inside_humidity_label.configure.call_args.kwargs["text"], "50.50%")
        self.assertIn("controller", gui.source_labels["humidity"].configure.call_args.kwargs["text"])

    def test_missing_measurement_does_not_raise_a_low_alert(self):
        gui = Mock(config={})
        GUI.check_alerts(gui, None, 50)
        gui.send_toast.assert_not_called()
        self.assertIn("Incomplete", gui.alert_indicator.config.call_args.kwargs["text"])

    def test_history_keeps_partial_samples(self):
        history = {k: [] for k in ("timestamps", "inside_temp", "inside_humidity", "inside_vpd")}
        gui = Mock(history=history, latest_inside_temp=None, latest_inside_humidity=45,
                   latest_inside_vpd=0, chart_window=None, vpd_chart_window=None)
        ChartViews.sample_history(gui)
        self.assertTrue(math.isnan(history["inside_temp"][0]))
        self.assertEqual(history["inside_humidity"], [45])
        self.assertEqual(history["inside_vpd"], [0])

    def test_chart_does_not_bridge_missing_measurement(self):
        canvas = Mock()
        draw_series(canvas, range(5), [1, 2, math.nan, 3, 4], float, float, "red")
        self.assertEqual([c.args for c in canvas.create_line.call_args_list],
                         [(0, 1, 1, 2), (3, 3, 4, 4)])

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

from automation import Automation
from device_manager import DeviceController
from scheduler import Scheduler, ScheduleAction, ScheduleFrequency


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "schedules.json"
        self.controller = Mock()
        self.dispatch = Automation(self.controller, [{"devId": "device", "devPortCount": 1}])
        self.scheduler = Scheduler(self.path, default_callback=self.dispatch)
        self.now = datetime(2026, 12, 13, 12, 0, 59)
        self.action = ScheduleAction(
            "id", "device", 1, "set_speed", 0, trigger_value="12:00:59",
            frequency=ScheduleFrequency.ONCE,
        )
        self.scheduler.add_action(self.action)

    def test_restart_executes_once_and_preserves_zero(self):
        for _ in range(2):
            Scheduler(self.path, default_callback=self.dispatch)._check_due_actions(self.now)
        self.controller.set_speed_gradual.assert_called_once_with("device", 1, 0)
        self.assertIn("speed set to 0", self.dispatch.events.get_nowait()[1])

    def test_zero_writes_off_even_with_zero_stored_speed(self):
        client = Mock()
        client.get_port_settings.return_value = {"onSelfSpead": 0}
        DeviceController(client).set_speed_gradual("device", 1, 0)
        params = client.set_device_port.call_args.args[2]
        self.assertEqual(params["atType"], DeviceController.MODE_OFF)
        self.assertEqual(params["onSelfSpead"], 0)

    def test_never_early_and_tolerates_late_poll(self):
        self.scheduler._check_due_actions(self.now - timedelta(seconds=1))
        self.controller.set_speed_gradual.assert_not_called()
        self.scheduler._check_due_actions(self.now + timedelta(seconds=2))
        self.controller.set_speed_gradual.assert_called_once()

    def test_failure_retries_without_consuming_once(self):
        self.controller.target_reached.return_value = False
        self.controller.set_speed_gradual.side_effect = [TimeoutError("offline"), {}]
        self.scheduler._check_due_actions(self.now)
        self.assertIsNone(Scheduler(self.path).get_action("id").last_execution)
        self.assertTrue(self.dispatch.events.empty())  # No toast for each retry.
        self.scheduler._check_due_actions(self.now + timedelta(seconds=1))
        self.assertEqual(self.controller.set_speed_gradual.call_count, 1)
        self.scheduler._check_due_actions(self.now + timedelta(seconds=10))
        self.assertEqual(self.controller.set_speed_gradual.call_count, 2)
        self.assertIsNotNone(Scheduler(self.path).get_action("id").last_execution)

    def test_missing_callback_does_not_consume_action(self):
        Scheduler(self.path)._check_due_actions(self.now)
        self.assertIsNone(Scheduler(self.path).get_action("id").last_execution)

    def test_device_outside_current_account_is_skipped(self):
        self.action.device_id = "other"
        self.scheduler._check_due_actions(self.now)
        self.assertIsNone(self.action.last_execution)
        self.assertFalse(self.controller.mock_calls)

    def test_range_and_disabled_actions(self):
        self.action.trigger_type = "range"
        self.action.trigger_value = "23:00-02:00"
        self.action.action_type = "turn_off"
        self.scheduler._check_due_actions(self.now)
        self.scheduler.disable_action("id")
        self.scheduler._check_due_actions(self.now.replace(hour=1))
        self.assertFalse(self.controller.mock_calls)
        self.scheduler.enable_action("id")
        self.scheduler._check_due_actions(self.now.replace(hour=1))
        self.controller.turn_off_port.assert_called_once_with("device", 1)

    def test_bad_input_is_rejected(self):
        for speed in (-1, 11, None):
            self.action.action_value = speed
            with self.assertRaises(ValueError):
                self.action.validate()
        self.action.action_value = 1
        self.action.trigger_value = "24:00:90"
        with self.assertRaises(ValueError):
            self.action.validate()

    def test_legacy_minute_trigger_and_per_action_callback(self):
        self.action.trigger_value = "12:00"
        callback = Mock()
        self.scheduler.add_action(self.action, callback)
        self.scheduler._check_due_actions(self.now)
        callback.assert_called_once_with(self.action)
        self.assertFalse(self.controller.mock_calls)

    def test_daily_overnight_range_does_not_repeat_at_midnight(self):
        self.action.frequency = ScheduleFrequency.DAILY
        self.action.trigger_type = "range"
        self.action.trigger_value = "23:00-02:00"
        start = self.now.replace(hour=23)
        self.scheduler._check_due_actions(start)
        self.scheduler._check_due_actions(start + timedelta(hours=1))
        self.controller.set_speed_gradual.assert_called_once()
        self.scheduler._check_due_actions(start + timedelta(days=1))
        self.assertEqual(self.controller.set_speed_gradual.call_count, 2)

    def test_midnight_late_poll_preserves_next_occurrence(self):
        self.action.frequency = ScheduleFrequency.DAILY
        self.action.trigger_value = "23:59:59"
        midnight = self.now.replace(hour=0, minute=0, second=0)
        self.scheduler._check_due_actions(midnight)
        self.scheduler._check_due_actions(midnight + timedelta(seconds=1))
        self.controller.set_speed_gradual.assert_called_once()
        self.scheduler._check_due_actions(midnight + timedelta(days=1, seconds=-1))
        self.assertEqual(self.controller.set_speed_gradual.call_count, 2)

    def test_notification_failure_cannot_replay_command(self):
        from simple_gui_enhanced import SimplifiedACInfinityGUI
        gui = Mock(automation=self.dispatch)
        gui.send_toast.side_effect = RuntimeError("notification failure")
        self.scheduler._check_due_actions(self.now)
        with self.assertRaisesRegex(RuntimeError, "notification failure"):
            SimplifiedACInfinityGUI.process_schedule_events(gui)
        gui.root.after.assert_called_once()
        self.scheduler._check_due_actions(self.now + timedelta(seconds=1))
        self.controller.set_speed_gradual.assert_called_once()

"""Exercise command dispatch with a simulated clock and no network access."""

import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from ac_infinity_client import ACInfinityClient
from automation import Automation
from cloud_policy import CloudError, CommandCancelled, check_write, guard_writes
from device_manager import DeviceController
from scheduler import ScheduleAction, Scheduler


class RetryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "schedules.json"
        self.start = datetime(2026, 12, 13, 12)
        self.callback = Mock(side_effect=TimeoutError("offline"))
        self.restart()
        self.action = ScheduleAction("a", "dev", 1, "turn_off",
                                     trigger_type="range", trigger_value="12:00-13:00")
        self.scheduler.add_action(self.action)

    def restart(self):
        self.scheduler = Scheduler(self.path, default_callback=self.callback)

    def tick(self, seconds):
        self.scheduler._check_due_actions(self.start + timedelta(seconds=seconds))

    def test_hour_outage_three_attempts_one_notice_and_explicit_recovery(self):
        for second in range(3600):
            self.tick(second)
        self.assertEqual(self.callback.call_count, 3)
        self.assertIsNone(self.action.last_execution)
        self.assertEqual(self.scheduler.events.get_nowait()[0], "Device paused")
        self.assertTrue(self.scheduler.events.empty())
        self.restart()
        self.tick(86400)
        self.assertEqual(self.callback.call_count, 3)
        self.scheduler.resume("dev")
        self.callback.side_effect = None
        self.tick(86401)
        self.assertEqual(self.callback.call_count, 4)
        self.assertIsNotNone(self.scheduler.get_action("a").last_execution)

    @patch("scheduler.random.uniform", side_effect=[6, 13])
    def test_backoff_and_budget_survive_restart(self, jitter):
        for second in (0, 5, 6, 18, 19, 30):
            self.restart()
            self.tick(second)
        self.assertEqual(self.callback.call_count, 3)
        self.assertEqual([c.args for c in jitter.call_args_list], [(5, 7.5), (10, 15)])
        self.assertIn("dev", self.scheduler.paused)
        self.scheduler.resume("dev")
        self.tick(40)
        self.assertEqual(self.callback.call_count, 3)

    def test_retry_after_applies_to_device_across_restart(self):
        self.callback.side_effect = CloudError("busy", transient=True, retry_after=90)
        self.tick(0)
        self.restart()
        self.tick(89)
        with self.assertRaises(CommandCancelled):
            self.scheduler.prepare_manual("dev", 2, Mock(), self.start + timedelta(seconds=89))
        self.assertEqual(self.callback.call_count, 1)
        self.tick(90)
        self.assertEqual(self.callback.call_count, 2)

    def test_late_rate_limit_blocks_already_queued_override(self):
        queued = []
        manual = Mock()

        def rate_limited(action):
            queued.append(self.scheduler.prepare_manual("dev", 1, manual, self.start))
            raise CloudError("busy", transient=True, retry_after=120)

        self.callback.side_effect = rate_limited
        self.tick(0)
        self.assertFalse(queued[0]())
        manual.assert_not_called()
        self.restart()
        with self.assertRaises(CommandCancelled):
            self.scheduler.prepare_manual("dev", 2, manual, self.start + timedelta(seconds=119))

    def test_unreadable_file_blocks_writes_and_preserves_original(self):
        self.path.write_text("truncated")
        self.restart()
        self.assertTrue(self.scheduler.read_only)
        with self.assertRaises(OSError):
            self.scheduler.set_read_only(False)
        with self.assertRaises(CommandCancelled):
            self.scheduler.prepare_manual("dev", 1, Mock())
        self.scheduler.stop(logout=True)
        self.assertEqual(self.path.read_text(), "truncated")

    def test_failed_manual_reservation_suspends_all_writes(self):
        manual = Mock()
        with patch.object(Path, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                self.scheduler.prepare_manual("other", 1, manual, self.start)
        self.tick(0)
        manual.assert_not_called()
        self.callback.assert_not_called()
        self.assertTrue(self.scheduler.read_only)

    def test_transient_readback_error_does_not_blindly_repeat_write(self):
        client = Mock()
        client.set_device_port.side_effect = TimeoutError()
        client.get_port_settings.side_effect = [TimeoutError(), {"atType": 1}]
        self.scheduler.default_callback = Automation(DeviceController(client), [{"devId": "dev", "devPortCount": 1}])
        self.tick(0)
        self.tick(10)
        self.assertIsNone(self.action.last_execution)
        self.tick(30)
        self.assertIsNotNone(self.action.last_execution)
        self.assertEqual(client.get_port_settings.call_count, 2)
        client.set_device_port.assert_called_once()

    def test_manual_failures_pause_without_automatic_replay(self):
        command = Mock(side_effect=TimeoutError())
        for _ in range(3):
            self.assertFalse(self.scheduler.prepare_manual("dev", 2, command, self.start)())
        self.tick(20)
        self.callback.assert_not_called()
        self.assertEqual(command.call_count, 3)
        self.assertIn("dev", self.scheduler.paused)

    def test_retry_does_not_escape_window(self):
        self.action.trigger_value = "12:00-12:01"
        self.tick(59)
        self.tick(70)
        self.assertEqual(self.callback.call_count, 1)

    def test_permanent_error_isolated_to_one_device(self):
        self.callback.side_effect = [CloudError("unauthorized"), True]
        other = ScheduleAction("b", "other", 1, "turn_on", trigger_value="12:00")
        self.scheduler.add_action(other)
        self.tick(0)
        self.tick(30)
        self.assertIn("dev", self.scheduler.paused)
        self.assertNotIn("other", self.scheduler.paused)
        self.assertIsNotNone(other.last_execution)
        self.assertEqual(self.callback.call_count, 2)

    def test_read_only_persists_and_cancels_outstanding_commands(self):
        self.tick(0)
        manual = Mock()
        job = self.scheduler.prepare_manual("dev", 2, manual, self.start)
        self.scheduler.set_read_only(True)
        self.assertFalse(job())
        manual.assert_not_called()
        self.restart()
        self.tick(15)
        with self.assertRaises(CommandCancelled):
            self.scheduler.prepare_manual("dev", 1, manual)
        self.scheduler.set_read_only(False)
        self.tick(20)
        self.assertEqual(self.callback.call_count, 1)

    def test_disable_or_remove_cancels_retries(self):
        self.tick(0)
        self.scheduler.disable_action("a")
        self.scheduler.enable_action("a")
        self.tick(12)
        self.assertEqual(self.callback.call_count, 1)
        self.tick(86400)
        self.scheduler.remove_action("a")
        self.tick(86410)
        self.assertEqual(self.callback.call_count, 2)

    def test_logout_cancels_pending_retry(self):
        self.tick(0)
        self.scheduler.stop(logout=True)
        self.restart()
        self.tick(15)
        self.assertEqual(self.callback.call_count, 1)

    def test_new_schedule_beats_older_retry(self):
        self.tick(0)
        new = ScheduleAction("b", "dev", 1, "turn_on", trigger_value="12:00:10")
        self.scheduler.add_action(new)
        self.callback.side_effect = None
        self.tick(10)
        self.tick(20)
        self.assertEqual(self.callback.call_count, 2)
        self.assertIs(self.callback.call_args.args[0], new)
        self.assertIsNone(self.action.last_execution)

    def test_latest_manual_command_supersedes_queued_job_and_retry(self):
        self.tick(0)
        first, latest = Mock(), Mock()
        old = self.scheduler.prepare_manual("dev", 1, first, self.start)
        new = self.scheduler.prepare_manual("dev", 1, latest, self.start)
        self.assertFalse(old())
        self.assertTrue(new())
        self.restart()
        self.tick(20)
        first.assert_not_called()
        latest.assert_called_once()
        self.assertEqual(self.callback.call_count, 1)

    def test_inflight_ramp_serializes_manual_override_and_checks_cancellation(self):
        started, release = threading.Event(), threading.Event()
        writes = []

        def ramp(action):
            started.set()
            release.wait(3)
            check_write()
            writes.append("stale")

        self.callback.side_effect = ramp
        worker = threading.Thread(target=self.tick, args=(0,))
        worker.start()
        self.assertTrue(started.wait(2))
        job = self.scheduler.prepare_manual("dev", 1, lambda: writes.append("manual"), self.start)
        manual = threading.Thread(target=job)
        manual.start()
        try:
            self.assertTrue(self.scheduler.prepare_manual("dev", 2, lambda: writes.append("other"), self.start)())
            self.assertEqual(writes, ["other"])
        finally:
            release.set()
            worker.join(3)
            manual.join(3)
        self.assertEqual(writes, ["other", "manual"])

    def test_legacy_schedule_and_failed_reservation(self):
        self.path.write_text(json.dumps([self.action.to_dict()]))
        self.restart()
        with patch.object(Path, "replace", side_effect=OSError("disk full")):
            self.tick(0)
        self.assertTrue(self.scheduler.read_only)
        self.callback.assert_not_called()

    def test_timeout_after_success_reconciles_all_command_types(self):
        for kind, speed in (("turn_off", 0), ("turn_on", 10), ("set_speed", 4)):
            with self.subTest(kind=kind):
                client = Mock()
                client.set_device_port.side_effect = TimeoutError()
                client.get_port_settings.return_value = {"atType": 2, "onSelfSpead": 3}
                dispatch = Automation(DeviceController(client), [{"devId": "dev", "devPortCount": 1}])
                scheduler = Scheduler(self.path.parent / (kind + ".json"), default_callback=dispatch)
                action = ScheduleAction("id", "dev", 1, kind, speed, trigger_value="12:00")
                scheduler.add_action(action)
                scheduler._check_due_actions(self.start)
                self.assertIsNone(action.last_execution)
                client.get_port_settings.return_value = {"atType": 2 if speed else 1, "onSelfSpead": speed}
                scheduler._check_due_actions(self.start + timedelta(seconds=10))
                self.assertIsNotNone(action.last_execution)
                client.set_device_port.assert_called_once()


class CloudTests(unittest.TestCase):
    def setUp(self):
        self.client = ACInfinityClient()
        self.client.user_id = "test"
        self.client.session = Mock()
        self.client.session.headers = {}

    def test_response_code_and_http_errors(self):
        response = self.client.session.post.return_value
        response.headers = {"Retry-After": "45"}
        for code in (400, 401, 403, 429, 503):
            for http in (True, False):
                with self.subTest(code=code, http=http):
                    response.status_code = code
                    response.raise_for_status.side_effect = requests.HTTPError(response=response) if http else None
                    response.json.return_value = {"code": code}
                    with self.assertRaises(CloudError) as error:
                        self.client.get_devices()
                    self.assertEqual(error.exception.transient, code in (429, 503))
                    self.assertEqual(error.exception.retry_after, 45)

    def test_http_date_and_tls_failure(self):
        deadline = datetime.now(timezone.utc) + timedelta(seconds=120)
        response = Mock(headers={"Retry-After": format_datetime(deadline, usegmt=True)})
        self.assertGreater(CloudError.from_status(429, response).retry_after, 115)
        self.assertFalse(CloudError.from_request(requests.exceptions.SSLError()).transient)

    def test_final_write_guard_blocks_both_endpoints_but_allows_reads(self):
        self.client.session.post.return_value.json.return_value = {"code": 200, "data": []}
        allowed = Mock(return_value=True)
        with guard_writes(allowed):
            allowed.return_value = False
            for send in (self.client._set_standard_controller_port, self.client._set_ai_controller_port):
                with self.assertRaises(CommandCancelled):
                    send("dev", 1, {}, {})
            self.client.session.post.assert_not_called()
            self.client.session.put.assert_not_called()
            self.assertEqual(self.client.get_devices(), [])

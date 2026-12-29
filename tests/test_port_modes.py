import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlsplit

from ac_infinity_client import ACInfinityClient
from device_manager import DeviceController
from cloud_policy import CloudError, CommandCancelled, guard_writes
from port_modes import group_rules, mode_block, mode_label, schedule, summary, triggers


class ModeTests(unittest.TestCase):
    def setUp(self):
        self.saved = dict(devId="example", externalPort=8, atType=2, modeType=15,
                          isOpenAutomation=0, onSpead=5, offSpead=0, onSelfSpead=0,
                          activeHt=1, devHtf=75, activeLt=0, activeHh=0, activeLh=0,
                          schedStartTime=240, schedEndtTime=59, modeSetid="private",
                          devSetting={"nested": True}, fieldSet=[], restore=False)
        self.live = dict(port=8, online=1, curMode=2, isOpenAutomation=0)
        self.client = ACInfinityClient()
        self.client.user_id = "test"
        self.client.session = Mock()
        self.client.session.post.return_value.json.return_value = {"code": 200}
        self.client.get_devices = Mock(return_value=[
            dict(devType=18, devId="example", deviceInfo=dict(online=1, ports=[self.live]))])
        self.client.get_port_settings = Mock(return_value=self.saved)

    def switch(self, target=3):
        self.client.switch_port_mode("example", 8, target, self.saved)

    def test_midnight_wrap_and_disabled_schedule(self):
        self.assertEqual(schedule(self.saved), "04:00 – 00:59 (+1 day)")
        for value in (65535, -1, 1440, None, "bad"):
            invalid = dict(self.saved, schedStartTime=value)
            self.assertFalse(schedule(invalid))
            self.assertTrue(mode_block(invalid, 7))

    def test_active_and_saved_triggers_are_distinct(self):
        self.assertEqual(mode_label(self.saved), "Manual on")
        self.assertEqual(summary(self.saved), "Inactive · High temp 75°F")
        self.assertEqual(triggers(self.saved), "High temp 75°F")
        auto = dict(self.saved, atType="3", activeLh=1, devLh=50)
        self.assertEqual(summary(auto), "High temp 75°F, Low RH 50%")
        self.assertTrue(mode_block(dict(auto, activeLh=0, activeHt=0), 3))

    def test_advanced_groups_match_port_mask_and_report_failures(self):
        groups = [dict(grouptDevType=129, advName="Night", beginTime=1260, endTime=60, isOn=1)]
        self.assertEqual(group_rules(groups, 1), group_rules(groups, 8))
        self.assertIn("Night", group_rules(groups, 8)[0])
        self.assertEqual(group_rules(groups, 6), [])
        self.assertIn("unavailable", group_rules(None, 6)[0])
        self.client.session.post.return_value.json.return_value = {"code": 200, "data": groups}
        self.assertEqual(self.client.get_automation_groups("example", 18), groups)
        self.assertTrue(self.client.session.post.call_args.args[0].endswith("/getGroups"))

    def test_switch_preserves_saved_fields_and_verifies_mode(self):
        for before, target in ((2, 3), (3, 2), (3, 1), (1, 7)):
            with self.subTest(before=before, target=target):
                self.saved["atType"] = self.live["curMode"] = before
                self.client.get_port_settings.side_effect = [self.saved, dict(self.saved, atType=target)]
                self.client.session.post.reset_mock()
                self.switch(target)
                self.client.session.post.assert_called_once()
                url = urlsplit(self.client.session.post.call_args.args[0])
                self.assertEqual(url.path, "/api/dev/addDevMode")
                self.assertFalse(url.query)
                values = self.client.session.post.call_args.kwargs["data"]
                self.assertEqual(values["atType"], target)
                for key in ("onSpead", "offSpead", "devHtf", "schedStartTime", "schedEndtTime"):
                    self.assertEqual(values[key], self.saved[key])
                self.assertEqual(values["restore"], 0)
                self.assertFalse({"devSetting", "fieldSet", "modeSetid"}.intersection(values))

    @patch("time.sleep")
    def test_manual_step_uses_live_level_and_preserves_full_form(self, sleep):
        self.live["speak"] = 1
        self.saved.update(speak=1, onSelfSpead=0, onSpead=5, interval=17, insidePortAi=4)
        def accept(url, **kwargs):
            self.assertEqual(url, self.client.BASE_URL + "/api/dev/addDevMode")
            data = kwargs["data"]
            self.assertEqual(data["externalPort"], 8)
            self.assertEqual(data["modeType"], 2)
            self.assertEqual(data["onSpead"], 2)
            self.assertEqual(data["interval"], 17)
            self.assertEqual(data["insidePortAi"], 4)
            self.assertEqual(data["devHtf"], 75)
            self.assertNotIn("modeSetid", data)
            self.live["speak"] = 2
            return Mock(json=Mock(return_value={"code": 200}))
        self.client.session.post.side_effect = accept
        DeviceController(self.client).set_manual_speed("example", 8, 2, displayed_level=1)
        self.client.session.post.assert_called_once()

    @patch("time.sleep")
    def test_manual_100001_requires_matching_inventory_and_port_settings(self, sleep):
        self.live["speak"] = 1
        before = self.client.get_devices.return_value[0]
        after = dict(before, deviceInfo=dict(online=1, ports=[dict(self.live, speak=2)]))
        self.client.session.post.return_value.json.return_value = {"code": "100001"}
        for change in ({}, dict(speak=1), dict(atType=3), dict(externalPort=7),
                       dict(devId="other"), dict(isOpenAutomation=1)):
            with self.subTest(change=change):
                self.client.session.post.reset_mock()
                self.client.get_devices.side_effect = [ [before], [before], [after], [after] ]
                actual = dict(self.saved, speak=2)
                actual.update(change)
                self.client.get_port_settings.side_effect = [self.saved, actual, actual]
                controller = DeviceController(self.client)
                if change:
                    with self.assertRaisesRegex(CloudError, "100001"):
                        controller.set_manual_speed("example", 8, 2, displayed_level=1)
                else:
                    controller.set_manual_speed("example", 8, 2, displayed_level=1)
                self.client.session.post.assert_called_once()

    @patch("time.sleep")
    def test_ambiguous_response_never_continues_ramp_or_masks_other_errors(self, sleep):
        self.live["speak"] = 1
        for code, target in ((100001, 3), (401, 2)):
            self.client.session.post.return_value.json.return_value = {"code": code}
            self.client.session.post.reset_mock()
            with self.assertRaisesRegex(CloudError, str(code)):
                DeviceController(self.client).set_manual_speed("example", 8, target, displayed_level=1)
            self.client.session.post.assert_called_once()
            sleep.assert_not_called()

    @patch("time.sleep")
    def test_no_replay_after_rejection_or_unconfirmed_output(self, sleep):
        self.live["speak"] = 2
        for code in (100001, 200):
            self.client.session.post.reset_mock()
            self.client.session.post.return_value.json.return_value = {"code": code}
            with self.assertRaises(CloudError):
                DeviceController(self.client).set_manual_speed("example", 8, 1, displayed_level=2)
            self.client.session.post.assert_called_once()
            self.assertEqual(self.client.session.post.call_args.kwargs["data"]["onSpead"], 1)

    def test_stale_manual_click_cannot_override_new_mode_or_level(self):
        for change in (dict(speak=4), dict(speak=1, curMode=3),
                       dict(speak=1, curMode=2, isOpenAutomation=1)):
            self.live.update(change)
            with self.assertRaises(CommandCancelled):
                DeviceController(self.client).set_manual_speed("example", 8, 2, displayed_level=1)
        self.client.session.post.assert_not_called()

    def test_changed_or_incomplete_settings_cancel_before_writing(self):
        for change in (dict(devHtf=74), dict(isOpenAutomation=1), dict(externalPort=1),
                       dict(devId="other"), dict(atType=7), dict(onSpead=None)):
            self.client.get_port_settings.return_value = dict(self.saved, **change)
            with self.assertRaises(CommandCancelled):
                self.switch()
        self.client.get_port_settings.return_value = self.saved
        allowed = Mock(return_value=True)
        with guard_writes(allowed), self.assertRaises(CommandCancelled):
            allowed.return_value = False
            self.switch()
        self.live["online"] = 0
        with self.assertRaises(CommandCancelled):
            self.switch()
        self.client.session.post.assert_not_called()

    @patch("time.sleep")
    def test_port_one_mode_error_requires_matching_saved_settings_and_live_output(self, sleep):
        self.saved.update(externalPort=1, atType=3, onSpead=10, devHtf=76,
                          schedStartTime=65535, schedEndtTime=65535)
        self.live.update(port=1, curMode=3, speak=0)
        before = self.client.get_devices.return_value[0]
        after = dict(before, deviceInfo=dict(online=1, ports=[dict(self.live, curMode=2, speak=10)]))
        self.client.session.post.return_value.json.return_value = {"code": 100001}
        for change in ({}, dict(speak=9), dict(devHtf=77), dict(atType=3), dict(externalPort=8)):
            with self.subTest(change=change):
                self.client.session.post.reset_mock()
                self.client.get_devices.side_effect = [[before], [after], [after], [after]]
                actual = dict(self.saved, atType=2, speak=10)
                actual.update(change)
                self.client.get_port_settings.side_effect = [self.saved, actual, actual, actual]
                if change:
                    with self.assertRaisesRegex(CloudError, "unconfirmed"):
                        self.client.switch_port_mode("example", 1, 2, self.saved)
                else:
                    self.client.switch_port_mode("example", 1, 2, self.saved)
                self.client.session.post.assert_called_once()

    @patch("time.sleep")
    def test_power_off_error_requires_off_mode_on_both_reads(self, sleep):
        self.live.update(speak=1)
        before = self.client.get_devices.return_value[0]
        after = dict(before, deviceInfo=dict(online=1, ports=[dict(self.live, curMode=1, speak=0)]))
        self.client.session.post.return_value.json.return_value = {"code": 100001}
        self.client.get_devices.side_effect = [[before], [after]]
        self.client.get_port_settings.side_effect = [self.saved, dict(self.saved, atType=1, speak=0)]
        DeviceController(self.client).set_manual_speed("example", 8, 0, displayed_level=1)
        self.client.session.post.assert_called_once()

    @patch("time.sleep")
    def test_unconfirmed_change_and_cloud_rejection_do_not_retry(self, sleep):
        with self.assertRaisesRegex(CloudError, "unconfirmed"):
            self.switch()
        self.client.session.post.assert_called_once()
        self.client.session.post.reset_mock()
        self.client.session.post.return_value.json.return_value = {"code": 100001}
        with self.assertRaisesRegex(CloudError, "100001"):
            self.switch()
        self.client.session.post.assert_called_once()

"""
AC Infinity Cloud API Client
Provides programmatic access to AC Infinity devices through their cloud API.
"""

from cloud_policy import CloudError, CommandCancelled, check_write
from port_modes import mode_block, mode_signature, number
from ports import online_ports
import requests
import time
from typing import Dict, List
from datetime import datetime


class AmbiguousManualWrite(CloudError):
    """A manual write returned an error despite a possible output change."""


class ACInfinityClient:
    """Client for interacting with AC Infinity Cloud API."""
    
    TIMEOUT = (5, 15)  # connect and read timeouts in seconds
    BASE_URL = "https://www.acinfinityserver.com"
    
    def __init__(self, email: str = None, password: str = None):
        """
        Initialize the AC Infinity client.
        
        Args:
            email: Your AC Infinity account email
            password: Your AC Infinity account password
        """
        self.email = email
        self.password = password
        self.token = None
        self.user_id = None
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'okhttp/4.12.0'
        })
    
    def login(self, email: str = None, password: str = None) -> Dict:
        """
        Authenticate with AC Infinity cloud.
        
        Args:
            email: Your AC Infinity account email (optional if provided in __init__)
            password: Your AC Infinity account password (optional if provided in __init__)
            
        Returns:
            Dict containing user information and authentication status
            
        Raises:
            Exception: If authentication fails
        """
        email = email or self.email
        password = password or self.password
        
        if not email or not password:
            raise ValueError("Email and password are required for authentication")
        
        # AC Infinity API truncates passwords to 25 characters
        normalized_password = password[0:25]
        
        endpoint = f"{self.BASE_URL}/api/user/appUserLogin"
        payload = {
            "appEmail": email,
            "appPasswordl": normalized_password
        }
        
        try:
            response = self.session.post(endpoint, data=payload, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                self.token = data.get('data', {}).get('token')
                self.user_id = data.get('data', {}).get('appId')
                
                # Update session headers with user ID as token
                self.session.headers.update({
                    'token': self.user_id
                })
                
                return data.get('data', {})
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def get_devices(self) -> List[Dict]:
        """
        Get all devices associated with your account.
        
        Returns:
            List of device dictionaries containing device information
            
        Raises:
            Exception: If not authenticated or request fails
        """
        if not self.user_id:
            raise Exception("Not authenticated. Please call login() first.")
        
        endpoint = f"{self.BASE_URL}/api/user/devInfoListAll"
        payload = {"userId": self.user_id}
        
        try:
            response = self.session.post(endpoint, data=payload, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                devices = data.get('data', [])
                return devices
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def get_device_info(self, device_id: str) -> Dict:
        """
        Get detailed information about a specific device.
        
        Args:
            device_id: The device ID
            
        Returns:
            Dict containing device information
        """
        if not self.user_id:
            raise Exception("Not authenticated. Please call login() first.")
        
        endpoint = f"{self.BASE_URL}/api/dev/getdevModeSettingList"
        payload = {
            "devId": device_id,
            "port": 0
        }
        
        try:
            response = self.session.post(endpoint, data=payload, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data.get('data', {})
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def get_port_settings(self, device_id: str, port: int) -> Dict:
        """
        Get detailed settings for a specific port.
        
        Args:
            device_id: The device ID
            port: Port number (1-8 depending on device)
            
        Returns:
            Dict containing port settings including current speed, mode, etc.
        """
        if not self.user_id:
            raise Exception("Not authenticated. Please call login() first.")
        
        endpoint = f"{self.BASE_URL}/api/dev/getdevModeSettingList"
        payload = {
            "devId": device_id,
            "port": port
        }
        
        try:
            response = self.session.post(endpoint, data=payload, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data.get('data', {})
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def get_automation_groups(self, device_id, device_type):
        """Read the mobile app's advanced rules separately from port modes."""
        if not self.user_id:
            raise CloudError("Sign in to read automation rules.")
        try:
            response = self.session.post(
                f"{self.BASE_URL}/api/version=2.0/dev/getGroups",
                data={"devId": device_id},
                headers={"devId": str(device_id), "devType": str(device_type)},
                timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            result = response.json()
        except requests.exceptions.RequestException as exc:
            raise CloudError.from_request(exc) from None
        if result.get("code") != 200:
            raise CloudError.from_status(result.get("code"), response)
        groups = result.get("data")
        if not isinstance(groups, list) or not all(isinstance(g, dict) for g in groups):
            raise CloudError("Automation response unavailable.")
        return groups

    def _confirm_mode_after_error(self, device_id, port, target, current):
        """Read only. A level by itself cannot confirm a mode change."""
        expected = mode_signature(dict(current, atType=target))
        level = {1: current["offSpead"], 2: current["onSpead"]}.get(target)
        for delay in (0.6, 1.5, 2.5):
            time.sleep(delay)
            check_write()
            device = next((d for d in self.get_devices() if d.get("devId") == device_id), None)
            live = online_ports(device).get(port) if device else None
            if (not live or device["deviceInfo"].get("online") not in (1, "1")
                    or str(live.get("isOpenAutomation")) not in ("0", "False")):
                return False
            if number(live.get("curMode")) != target:
                continue
            actual = self.get_port_settings(device_id, port)
            if (isinstance(actual, dict) and str(actual.get("devId")) == str(device_id)
                    and number(actual.get("externalPort")) == port
                    and number(actual.get("atType")) == target and not mode_block(actual, target)
                    and mode_signature(actual) == expected
                    and (level is None or number(live.get("speak")) == number(actual.get("speak")) == number(level))):
                check_write()
                return True
        return False

    def switch_port_mode(self, device_id, port, target, reviewed):
        """Send one mode change using fresh settings. Never retry a mode change."""
        device = next((d for d in self.get_devices() if d.get("devId") == device_id), None)
        live = online_ports(device).get(port) if device else None
        if (not live or (device.get("deviceInfo") or {}).get("online") not in (1, "1")
                or str(live.get("isOpenAutomation")) not in ("0", "False")
                or number(live.get("curMode")) != number(reviewed.get("atType"))):
            raise CommandCancelled("Port status changed or unavailable.")
        current = self.get_port_settings(device_id, port)
        if (not isinstance(current, dict) or mode_block(current, target)
                or not {"schedStartTime", "schedEndtTime", "modeType", "activeHt",
                        "activeLt", "activeHh", "activeLh"}.issubset(current)
                or mode_signature(current) != mode_signature(reviewed)
                or number(current.get("externalPort")) != port
                or str(current.get("devId")) != str(device_id)):
            raise CommandCancelled("Port settings changed or unavailable.")
        if number(current.get("atType")) == target:
            return
        if number(device.get("devType")) in (20, 21, 22):
            self._set_ai_controller_port(device_id, port, {"atType": target}, current)
        else:
            try:
                self._set_standard_controller_port(device_id, port, {"atType": target}, current)
            except CloudError as error:
                if number(device.get("devType")) != 18 or error.code != "100001":
                    raise
                if self._confirm_mode_after_error(device_id, port, target, current):
                    return
                raise CloudError(f"Cloud code 100001. Port {port} mode unconfirmed.") from error
        actual = self.get_port_settings(device_id, port)
        if (not isinstance(actual, dict) or number(actual.get("atType")) != target
                or str(actual.get("devId")) != str(device_id)
                or number(actual.get("externalPort")) != port
                or mode_signature(actual) != mode_signature(dict(current, atType=target))):
            raise CloudError("Mode change unconfirmed. Check the controller.")

    def set_device_port(self, device_id: str, port: int, setting: Dict, *, expected_level=None) -> Dict:
        """
        Set parameters for a specific port on a device.
        
        Args:
            device_id: The device ID
            port: Port number (1-8 depending on device)
            setting: Dictionary containing port settings to update
                Example: {
                    "atType": 2,  # 1=Off, 2=On, 3=Auto, etc.
                    "onSpead": 5,  # Speed level when on (0-10)
                    "offSpead": 0  # Speed level when off (0-10)
                }
            
        Returns:
            Dict containing response data
        """
        if not self.user_id:
            raise Exception("Not authenticated. Please call login() first.")
        
        # First, get current settings for this port
        current_settings = self.get_port_settings(device_id, port)
        
        # Check if this is an AI controller (Type 20, 21, 22)
        # AI controllers use a different endpoint
        devices = self.get_devices()
        device = next((d for d in devices if str(d.get('devId')) == str(device_id)), None)
        if not device:
            raise CommandCancelled("Controller is no longer available.")
        is_ai_controller = number(device.get("devType")) in (20, 21, 22)
        if expected_level is not None:
            live = online_ports(device).get(port)
            mode = number(current_settings.get("atType"))
            if (not live or (device.get("deviceInfo") or {}).get("online") not in (1, "1")
                    or number(live.get("speak")) != expected_level
                    or mode not in (1, 2) or number(live.get("curMode")) != mode
                    or str(live.get("isOpenAutomation")) not in ("0", "False")
                    or mode_block(current_settings, setting["atType"])
                    or number(current_settings.get("externalPort")) != port
                    or str(current_settings.get("devId")) != str(device_id)
                    or not {"schedStartTime", "schedEndtTime", "activeHt", "activeLt",
                            "activeHh", "activeLh", "modeType"}.issubset(current_settings)):
                raise CommandCancelled("Manual port state changed or unavailable.")
        
        if is_ai_controller:
            return self._set_ai_controller_port(device_id, port, setting, current_settings)
        try:
            return self._set_standard_controller_port(device_id, port, setting, current_settings)
        except CloudError as error:
            # Only the write itself can have taken effect. Never reinterpret
            # errors from the inventory/settings reads above.
            if expected_level is not None and number(device.get("devType")) == 18 and error.code == "100001":
                raise AmbiguousManualWrite(str(error), code=error.code) from error
            raise
    
    def _set_ai_controller_port(self, device_id: str, port: int, setting: Dict, current_settings: Dict) -> Dict:
        """Set port settings for AI controllers (Type 20, 21, 22) using modeAndSetting endpoint."""
        from urllib.parse import urlencode

        # Merge devSetting with main settings
        flattened = current_settings.get('devSetting', {}).copy()
        flattened.update(current_settings)
        
        # Build parameters from current settings
        params = {}
        for key, value in flattened.items():
            if key in ['devSetting', 'fieldSet', 'ipcSetting']:
                continue
            if value is None:
                continue
            if isinstance(value, bool):
                params[key] = str(value).lower()
            elif isinstance(value, (dict, list)):
                continue  # Skip complex types
            else:
                params[key] = str(value)
        
        # Override with desired settings
        params['devId'] = str(device_id)
        params['port'] = str(port)
        for key, value in setting.items():
            params[key] = str(value)
        
        # Set modeAndSettingIdStr based on atType (required for AI controllers)
        at_type = int(params.get('atType', current_settings.get('atType', 2)))
        mode_setting_map = {
            1: "[16,17]",  # OFF
            2: "[16,18]",  # ON
            3: "[112,16,19,32,98,99]",  # AUTO
            4: "[16,20,21]",  # TIMER_TO_ON
            5: "[16,20,21]",  # TIMER_TO_OFF
            6: "[16,22,23,40]",  # CYCLE
            7: "[16,22,23,40]",  # SCHEDULE
            8: "[16,81,32,98,99]"  # VPD
        }
        params['modeAndSettingIdStr'] = mode_setting_map.get(at_type, "[16,18]")
        
        endpoint = f"{self.BASE_URL}/api/dev/modeAndSetting?{urlencode(params)}"
        
        try:
            # AI controllers require minversion header and PUT method
            headers = self.session.headers.copy()
            headers['minversion'] = '3.5'
            check_write()
            response = self.session.put(endpoint, headers=headers, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def _set_standard_controller_port(self, device_id: str, port: int, setting: Dict, current_settings: Dict) -> Dict:
        """Set port settings for standard controllers using addDevMode endpoint."""
        
        # addDevMode replaces the flat record. Keep new firmware fields, omit
        # record IDs and nested objects, and encode flags as integer form values.
        skip = {"modeSetid", "devSetting", "fieldSet", "ipcSetting", "timestamp",
                "reportSeq", "devMacAddr", "devTimeZone"}
        payload = {k: int(v) if isinstance(v, bool) else v
                   for k, v in {**current_settings, **setting}.items()
                   if k not in skip and isinstance(v, (str, int, float, bool))}
        payload.update(devId=str(device_id), externalPort=port)
        if (number(payload.get("onSpead")) or 0) > 0:
            payload["modeType"] = 2
        try:
            check_write()
            response = self.session.post(f"{self.BASE_URL}/api/dev/addDevMode", data=payload,
                                         timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def get_device_settings(self, device_id: str) -> Dict:
        """
        Get current settings for all ports on a device.
        
        Args:
            device_id: The device ID
            
        Returns:
            Dict containing all port settings
        """
        if not self.user_id:
            raise Exception("Not authenticated. Please call login() first.")
        
        endpoint = f"{self.BASE_URL}/api/dev/getDevSetting"
        payload = {
            "devId": device_id
        }
        
        try:
            response = self.session.post(endpoint, data=payload, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data.get('data', {})
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None
    
    def get_device_history(self, device_id: str, start_time: int = None, end_time: int = None) -> List[Dict]:
        """
        Get historical data for a device.
        
        Args:
            device_id: The device ID
            start_time: Start timestamp (Unix timestamp in seconds)
            end_time: End timestamp (Unix timestamp in seconds)
            
        Returns:
            List of historical data points
        """
        if not self.token:
            raise Exception("Not authenticated. Please call login() first.")
        
        if not start_time:
            # Default to last 24 hours
            start_time = int((datetime.now().timestamp() - 86400))
        
        if not end_time:
            end_time = int(datetime.now().timestamp())
        
        endpoint = f"{self.BASE_URL}/api/dev/getDevHistory"
        payload = {
            "devId": device_id,
            "startTime": start_time,
            "endTime": end_time
        }
        
        try:
            response = self.session.post(endpoint, data=payload, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data.get('data', [])
            else:
                raise CloudError.from_status(data.get("code"), response)
                
        except requests.exceptions.RequestException as e:
            raise CloudError.from_request(e) from None

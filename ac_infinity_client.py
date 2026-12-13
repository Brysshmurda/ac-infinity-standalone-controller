"""
AC Infinity Cloud API Client
Provides programmatic access to AC Infinity devices through their cloud API.
"""

import json
import requests
from typing import Dict, List
from datetime import datetime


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
                raise Exception(f"Login failed: {data.get('msg', 'Unknown error')}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to connect to AC Infinity API: {type(e).__name__}") from None
    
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
                raise Exception(f"Failed to get devices: {data.get('msg', 'Unknown error')}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to retrieve devices: {type(e).__name__}") from None
    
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
                raise Exception(f"Failed to get device info: {data.get('msg', 'Unknown error')}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to retrieve device info: {type(e).__name__}") from None
    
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
                raise Exception(f"Failed to get port settings: {data.get('msg', 'Unknown error')}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to retrieve port settings: {type(e).__name__}") from None
    
    def set_device_port(self, device_id: str, port: int, setting: Dict) -> Dict:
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
        is_ai_controller = device and device.get('devType') in [20, 21, 22]
        
        if is_ai_controller:
            return self._set_ai_controller_port(device_id, port, setting, current_settings)
        else:
            return self._set_standard_controller_port(device_id, port, setting, current_settings)
    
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
            response = self.session.put(endpoint, headers=headers, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data
            else:
                raise Exception(f"Failed to set port: {data.get('msg', 'Unknown error')} (code: {data.get('code')})")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to set device port: {type(e).__name__}") from None
    
    def _set_standard_controller_port(self, device_id: str, port: int, setting: Dict, current_settings: Dict) -> Dict:
        """Set port settings for standard controllers using addDevMode endpoint."""
        from urllib.parse import urlencode
        
        # List of all device control keys (from Home Assistant integration)
        device_control_keys = [
            'devId', 'externalPort', 'modeSetid', 'modeType', 'masterPort', 'surplus',
            'onSpead', 'offSpead', 'onSelfSpead', 'atType', 'powerState', 'power',
            'loadState', 'loadType', 'speak', 'abnormalState', 'toward',
            'schedStartTime', 'schedEndtTime', 'acitveTimerOn', 'acitveTimerOff',
            'activeCycleOn', 'activeCycleOff', 'activeHtVpd', 'activeHtVpdNums',
            'activeLtVpd', 'activeLtVpdNums', 'vpdstatus', 'vpdnums', 'vpdSettingMode',
            'targetVpd', 'targetVpdSwitch', 'isUpdateVpdNums',
            'devHt', 'activeHt', 'devLt', 'activeLt', 'temperature', 'targetTemp',
            'targetTSwitch', 'insideTemp', 'outsideTemp', 'devHtf', 'devLtf',
            'temperatureF', 'targetTempF', 'devHh', 'activeHh', 'devLh', 'activeLh',
            'humidity', 'targetHumi', 'targetHumiSwitch', 'trend', 'tTrend', 'hTrend',
            'insideTrend', 'outsideTrend', 'unit', 'ecOrTds', 'ecUnit', 'tdsUnit',
            'ecTdsSettingMode', 'ecTdsAccuracy', 'ecTdsTargetSwitch',
            'ecTdsTargetValueEcUs', 'ecTdsTargetValueEcMs', 'ecTdsTargetValueTdsPpm',
            'ecTdsTargetValueTdsPpt', 'ecTdsHighSwitch', 'ecTdsHighValueEcUs',
            'ecTdsHighValueEcMs', 'ecTdsHighValueTdsPpm', 'ecTdsHighValueTdsPpt',
            'ecTdsLowSwitchEc', 'ecTdsLowSwitchTds', 'ecTdsLowValueEcUs',
            'ecTdsLowValueEcMs', 'ecTdsLowValueTdsPpm', 'ecTdsLowValueTdsPpt',
            'phSettingMode', 'phAccuracy', 'phTargetSwitch', 'phTargetValue',
            'phHighSwitch', 'phHighValue', 'phLowSwitch', 'phLowValue',
            'co2SettingMode', 'co2Accuracy', 'co2TargetSwitch', 'co2TargetValue',
            'co2HighSwitch', 'co2HighValue', 'co2LowSwitch', 'co2LowValue',
            'co2FanSettingMode', 'co2FanAccuracy', 'co2FanTargetSwitch',
            'co2FanTargetValue', 'co2FanHighSwitch', 'co2FanHighValue',
            'co2FanLowSwitch', 'co2FanLowValue', 'moistureSettingMode',
            'moistureAccuracy', 'moistureTargetSwitch', 'moistureTargetValue',
            'moistureHighSwitch', 'moistureHighValue', 'moistureLowSwitch',
            'moistureLowValue', 'waterLevelSettingMode', 'waterLevelAccuracy',
            'waterLevelTargetSwitch', 'waterLevelTargetValue', 'waterLevelHighSwitch',
            'waterLevelHighValue', 'waterLevelLowSwitch', 'waterLevelLowValue',
            'waterTempSettingMode', 'waterTempAccuracy', 'waterTempTargetSwitch',
            'waterTempTargetValue', 'waterTempHighSwitch', 'waterTempHighValue',
            'waterTempLowSwitch', 'waterTempLowValue', 'waterTempTargetValueF',
            'waterTempHighValueF', 'waterTempLowValueF', 'isOpenAutomation',
            'settingMode', 'onlyUpdateSpeed', 'restore'
        ]
        
        # Build parameters dictionary with all fields
        # Exclude fields that shouldn't be sent in updates
        exclude_fields = {'devSetting', 'fieldSet', 'ipcSetting', 'timestamp', 'reportSeq'}
        
        update_params = {}
        for key in device_control_keys:
            if key in exclude_fields:
                continue
            value = setting.get(key, current_settings.get(key))
            # Skip if value is None and not in settings (field doesn't exist for this device)
            if value is None:
                continue
            elif isinstance(value, bool):
                value = str(value).lower()
            elif isinstance(value, (dict, list)):
                value = json.dumps(value)
            update_params[key] = str(value)
        
        # Always include devId and port (port is not in device_control_keys)
        update_params['devId'] = str(device_id)
        update_params['port'] = str(port)
        
        # Apply user-specified settings on top
        for key, value in setting.items():
            update_params[key] = str(value)
        
        # Use URL parameters with empty POST body (matching Home Assistant implementation)
        endpoint = f"{self.BASE_URL}/api/dev/addDevMode?{urlencode(update_params)}"
        
        
        try:
            # POST with URL parameters and no body data
            response = self.session.post(endpoint, data=None, timeout=self.TIMEOUT, allow_redirects=False)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('code') == 200:
                return data
            else:
                raise Exception(f"Failed to set port: {data.get('msg', 'Unknown error')} (code: {data.get('code')})")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to set device port: {type(e).__name__}") from None
    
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
                raise Exception(f"Failed to get settings: {data.get('msg', 'Unknown error')}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to retrieve device settings: {type(e).__name__}") from None
    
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
                raise Exception(f"Failed to get history: {data.get('msg', 'Unknown error')}")
                
        except requests.exceptions.RequestException as e:
            raise Exception(f"Failed to retrieve device history: {type(e).__name__}") from None

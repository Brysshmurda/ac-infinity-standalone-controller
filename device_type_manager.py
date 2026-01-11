#!/usr/bin/env python3
"""Enhanced device manager with device-specific controls"""

from typing import Dict, List, Optional
from ac_infinity_client import ACInfinityClient
import json


class DeviceTypeManager:
    """Manages device-specific settings for different port device types"""
    
    def __init__(self, client: ACInfinityClient):
        self.client = client
    
    def get_device_type(self, device_id: str, port: int) -> Dict:
        """Detect what type of device is connected to a port"""
        settings = self.client.get_port_settings(device_id, port)
        dev_setting = settings.get('devSetting', {})
        
        sec_fuc_devtype = dev_setting.get('secFucDevtype', 0)
        is_open_dose_time = dev_setting.get('isOpenDoseTime', 0)
        
        if sec_fuc_devtype == 1793:
            return {'type': 'oscillating_fan', 'name': 'Oscillating Fan', 'devtype': 1793}
        elif is_open_dose_time == 1:
            return {'type': 'light', 'name': 'Light', 'devtype': 0}
        else:
            return {'type': 'fan', 'name': 'Fan', 'devtype': 0}
    
    def get_oscillating_fan_params(self, device_id: str, port: int) -> Dict:
        """Get oscillating fan parameters"""
        settings = self.client.get_port_settings(device_id, port)
        dev_setting = settings.get('devSetting', {})
        
        sec_params_raw = dev_setting.get('secFucParams', '[]')
        if isinstance(sec_params_raw, str):
            sec_params = json.loads(sec_params_raw)
        else:
            sec_params = sec_params_raw
        
        params = {}
        for param in sec_params:
            param_id = param.get('secFucParamId')
            param_val = param.get('secFucParamNum')
            if param_id == 1:
                params['oscillation_mode'] = param_val
            elif param_id == 2:
                params['oscillation_range'] = param_val
            elif param_id == 3:
                params['oscillation_speed'] = param_val
        
        params['status'] = dev_setting.get('secFucStatus', 0)
        params['uuid'] = dev_setting.get('uuid')
        params['uuid_sta'] = dev_setting.get('uuidSta', 0)
        params['uuid_type'] = dev_setting.get('uuidType', 0)
        
        return params
    
    def set_oscillating_fan_params(self, device_id: str, port: int, 
                                   oscillation_mode: int = None,
                                   oscillation_range: int = None,
                                   oscillation_speed: int = None,
                                   enable: bool = None) -> Dict:
        """Update oscillating fan parameters"""
        # Get current settings
        current = self.get_oscillating_fan_params(device_id, port)
        settings = self.client.get_port_settings(device_id, port)
        dev_setting = settings.get('devSetting', {})
        
        # Build params array - preserve current values if not specified
        params = [
            {"secFucParamId": 1, "secFucParamNum": oscillation_mode if oscillation_mode is not None else current.get('oscillation_mode', 0)},
            {"secFucParamId": 2, "secFucParamNum": oscillation_range if oscillation_range is not None else current.get('oscillation_range', 5)},
            {"secFucParamId": 3, "secFucParamNum": oscillation_speed if oscillation_speed is not None else current.get('oscillation_speed', 0)}
        ]
        
        # Determine status - use provided value or keep current
        status = 1 if enable else 0 if enable is not None else current.get('status', 0)
        
        # Start with existing settings and update oscillation fields
        setting = dev_setting.copy()
        setting.update({
            "atType": 2 if setting.get('atType') is None else setting.get('atType'),  # Default to 2 if None
            "secFucDevtype": 1793,
            "secFucStatus": status,
            "secFucParamNums": 3,
            "secFucParams": json.dumps(params),
        })
        
        return self.client.set_device_port(device_id, port, setting)
    
    def get_light_params(self, device_id: str, port: int) -> Dict:
        """Get light parameters"""
        settings = self.client.get_port_settings(device_id, port)
        dev_setting = settings.get('devSetting', {})
        
        return {
            'on_duration': dev_setting.get('onDoseTime', 60),
            'off_duration': dev_setting.get('offDoseTime', 1),
            'photocell': dev_setting.get('photocellSwitch', 1),
            'is_dose_enabled': dev_setting.get('isOpenDoseTime', 1),
            'dev_light': dev_setting.get('devLight', 3)
        }
    
    def set_light_params(self, device_id: str, port: int,
                        on_duration: int = None,
                        off_duration: int = None,
                        photocell: bool = None,
                        enable_dose: bool = None) -> Dict:
        """Update light parameters"""
        # Get current settings
        current = self.get_light_params(device_id, port)
        settings = self.client.get_port_settings(device_id, port)
        dev_setting = settings.get('devSetting', {})
        
        setting = {
            "atType": 2,  # ON mode
            "onSpead": dev_setting.get('onSpead', 10),
            "onSelfSpead": dev_setting.get('onSelfSpead', 10),
            "offSpead": 0,
            "onDoseTime": on_duration if on_duration is not None else current['on_duration'],
            "offDoseTime": off_duration if off_duration is not None else current['off_duration'],
            "photocellSwitch": 1 if photocell else 0 if photocell is not None else current['photocell'],
            "isOpenDoseTime": 1 if enable_dose else 0 if enable_dose is not None else current['is_dose_enabled'],
            "devLight": current['dev_light']
        }
        
        return self.client.set_device_port(device_id, port, setting)

#!/usr/bin/env python3
"""Enhanced device manager with device-specific controls"""

from typing import Dict
from ac_infinity_client import ACInfinityClient
import json


EQUIPMENT = {
    "fan": "Fan",
    "inline_fan": "Inline Fan",
    "oscillating_fan": "Oscillating Fan",
    "exhaust_fan": "Exhaust Fan",
    "humidifier": "Humidifier",
    "dehumidifier": "Dehumidifier",
    "light": "Light",
    "heater": "Heater",
    "outlet": "Outlet",
    "unknown": "Unknown",
}
TYPE_NAMES = {label.casefold(): key for key, label in EQUIPMENT.items()}
TYPE_NAMES.update({"exhaust": "exhaust_fan", "grow light": "light"})


def identify_equipment(settings, port_data=None, override=None):
    """Classify display labels only. Never select a write protocol from a label."""
    settings = settings if isinstance(settings, dict) else {}
    nested = settings.get("devSetting")
    nested = nested if isinstance(nested, dict) else {}
    port_data = port_data if isinstance(port_data, dict) else {}
    code = nested.get("secFucDevtype", settings.get("secFucDevtype"))
    kind, source = "unknown", "unknown"
    if override in EQUIPMENT:
        kind, source = override, "override"
    elif str(code) == "1793":
        kind, source = "oscillating_fan", "metadata"
    else:
        # Match complete names only. In particular, a dehumidifier is not a humidifier.
        for record in (nested, settings, port_data):
            for key in ("deviceType", "devType", "portName"):
                text = str(record.get(key, "")).strip().casefold().replace("_", " ")
                if text in TYPE_NAMES:
                    kind = TYPE_NAMES[text]
                    source = "port name" if key == "portName" else "metadata"
                    break
            if source != "unknown":
                break
        if source == "unknown" and nested.get("isOpenDoseTime") in (1, "1"):
            kind, source = "light", "dose setting"
    return {"type": kind, "name": EQUIPMENT[kind], "source": source,
            "devtype": 1793 if str(code) == "1793" else 0}


def save_port_preferences(config, device_id, port, label, kind):
    """Keep the local display name separate from the optional equipment type."""
    if kind is not None and kind not in EQUIPMENT:
        raise ValueError("Unsupported equipment type")
    key = f"{device_id}_{port}"
    labels = config.setdefault("port_labels", {})
    overrides = config.setdefault("port_types", {})
    if label.strip():
        labels[key] = label.strip()
    else:
        labels.pop(key, None)
    if kind is None:
        overrides.pop(key, None)
    else:
        overrides[key] = kind


class DeviceTypeManager:
    """Manages device-specific settings for different port device types"""
    
    def __init__(self, client: ACInfinityClient):
        self.client = client
    
    def get_device_type(self, device_id: str, port: int, port_data=None, override=None) -> Dict:
        """Read the port settings and resolve an equipment display label."""
        settings = self.client.get_port_settings(device_id, port)
        return identify_equipment(settings, port_data, override)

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

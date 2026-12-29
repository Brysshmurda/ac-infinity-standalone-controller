"""
Device management utilities for AC Infinity devices.
Provides helper functions for common device operations.
"""

from typing import Dict, List, Optional
from ac_infinity_client import ACInfinityClient, AmbiguousManualWrite
from cloud_policy import check_write, CloudError, CommandCancelled
from port_modes import number
from ports import online_ports
from readings import decode_readings


class DeviceController:
    """Helper class for controlling AC Infinity devices."""
    
    # Mode constants (matching Home Assistant AtType)
    MODE_OFF = 1
    MODE_ON = 2
    MODE_AUTO = 3
    MODE_TIMER_TO_ON = 4
    MODE_TIMER_TO_OFF = 5
    MODE_CYCLE = 6
    MODE_SCHEDULE = 7
    MODE_VPD = 8
    
    def __init__(self, client: ACInfinityClient):
        """
        Initialize device controller.
        
        Args:
            client: Authenticated ACInfinityClient instance
        """
        self.client = client
    
    def target_reached(self, device_id, port, target):
        """Require a known mode before replaying a potentially successful write."""
        settings = self.client.get_port_settings(device_id, port)
        mode = int(settings["atType"])
        if target == 0:
            return mode == self.MODE_OFF
        return mode == self.MODE_ON and number(settings.get("speak", settings.get("onSelfSpead"))) == target

    def set_manual_speed(self, device_id, port, target_speed, *, displayed_level=None):
        """Ramp from live output. Confirm each step without replaying writes."""
        import time

        if type(target_speed) is not int or target_speed not in range(11):
            raise ValueError("Speed must be between 0 and 10")
        if displayed_level is None:
            displayed_level = number(self.client.get_port_settings(device_id, port).get("speak"))
        if displayed_level not in range(11):
            raise CommandCancelled("Live output unavailable.")
        current = displayed_level
        while current != target_speed:
            check_write()
            level = current + (1 if target_speed > current else -1)
            mode = self.MODE_ON if level else self.MODE_OFF
            updates = {"atType": mode, "onSelfSpead": level}
            if level:
                updates["onSpead"] = level
            else:
                updates["offSpead"] = 0
            ambiguous = False
            try:
                self.client.set_device_port(device_id, port, updates, expected_level=current)
            except AmbiguousManualWrite:
                # Never continue a ramp after an ambiguous response. Verify
                # both the output and the manual on/off mode for a final step.
                if level != target_speed:
                    raise
                ambiguous = True
            # Only poll for confirmation. Another write could override an app change.
            for delay in (0.6, 1.5, 2.5):
                time.sleep(delay)
                check_write()
                device = next((d for d in self.client.get_devices()
                               if str(d.get("devId")) == str(device_id)), None)
                live = online_ports(device).get(port) if device else None
                if ambiguous:
                    if (not live or device["deviceInfo"].get("online") not in (1, "1")
                            or number(live.get("curMode")) != mode
                            or str(live.get("isOpenAutomation")) not in ("0", "False")):
                        raise CloudError(f"Cloud code 100001. Port {port} status changed or unavailable.")
                    if number(live.get("speak")) != level:
                        continue
                    actual = self.client.get_port_settings(device_id, port)
                    if (isinstance(actual, dict) and str(actual.get("devId")) == str(device_id)
                            and number(actual.get("externalPort")) == port
                            and number(actual.get("atType")) == mode
                            and str(actual.get("isOpenAutomation")) in ("0", "False")
                            and number(actual.get("speak")) == level):
                        check_write()
                        return
                    continue
                if not live or number(live.get("curMode")) not in (1, 2):
                    raise CommandCancelled("Port disconnected or left manual mode.")
                if number(live.get("speak")) == level and number(live["curMode"]) == mode:
                    break
            else:
                if ambiguous:
                    raise CloudError(f"Cloud code 100001. Port {port} level {level} unconfirmed.")
                raise CloudError(f"Port {port} did not confirm level {level}.")
            current = level
            if current != target_speed:
                time.sleep(2.4)

    def set_speed_gradual(self, device_id: str, port: int, target_speed: int, step_delay: float = 0.5) -> Dict:
        """
        Gradually change port speed to avoid equipment damage.
        
        Args:
            device_id: Device ID
            port: Port number
            target_speed: Desired speed (0-10)
            step_delay: Delay between steps in seconds (default 0.5)
            
        Returns:
            Final response dictionary
        """
        import time
        
        if type(target_speed) is not int or not 0 <= target_speed <= 10:
            raise ValueError("Speed must be between 0 and 10")

        # Get current speed
        settings = self.client.get_port_settings(device_id, port)
        current_speed = int(settings.get('speak', settings.get('onSelfSpead', 0)))
        
        # Determine direction
        if current_speed == target_speed:
            if target_speed == 0:
                return self.turn_off_port(device_id, port)
            if int(settings.get("atType", self.MODE_ON)) != self.MODE_ON:
                return self.turn_on_port(device_id, port, target_speed)
            return {"msg": "Already at target speed"}
        
        step = 1 if target_speed > current_speed else -1
        
        # Gradually change speed
        result = None
        for speed in range(current_speed + step, target_speed + step, step):
            setting = {
                "atType": self.MODE_ON if speed > 0 else self.MODE_OFF,
                "onSpead": speed,
                "onSelfSpead": speed,
                "offSpead": 0
            }
            result = self.client.set_device_port(device_id, port, setting)
            if step_delay > 0 and speed != target_speed:
                time.sleep(step_delay)
        
        return result if result else {"msg": "No change needed"}
    
    def turn_on_port(self, device_id: str, port: int, speed: int = 10) -> Dict:
        """
        Turn on a specific port.
        
        Args:
            device_id: Device ID
            port: Port number
            speed: Speed level (0-10), default is 10
            
        Returns:
            Response dictionary
        """
        setting = {
            "atType": self.MODE_ON,  # On mode
            "onSpead": speed,
            "onSelfSpead": speed,  # Set actual running speed directly
            "offSpead": 0
        }
        return self.client.set_device_port(device_id, port, setting)
    
    def turn_off_port(self, device_id: str, port: int) -> Dict:
        """
        Turn off a specific port.
        
        Args:
            device_id: Device ID
            port: Port number
            
        Returns:
            Response dictionary
        """
        setting = {
            "atType": self.MODE_OFF,
            "onSpead": 0,
            "onSelfSpead": 0,  # Set actual running speed to 0
            "offSpead": 0
        }
        return self.client.set_device_port(device_id, port, setting)
    
    def set_auto_mode(self, device_id: str, port: int, on_speed: int = 10, off_speed: int = 0) -> Dict:
        """
        Set port to auto mode (based on VPD/temperature triggers).
        
        Args:
            device_id: Device ID
            port: Port number
            on_speed: Speed when triggered on
            off_speed: Speed when off
            
        Returns:
            Response dictionary
        """
        setting = {
            "atType": self.MODE_AUTO,
            "onSpead": on_speed,            "onSelfSpead": on_speed,  # Initialize actual speed            "onSelfSpead": on_speed,  # Initialize actual speed
            "offSpead": off_speed
        }
        return self.client.set_device_port(device_id, port, setting)
    
    def set_cycle_mode(self, device_id: str, port: int, on_speed: int = 10, off_speed: int = 0) -> Dict:
        """
        Set port to cycle mode.
        
        Args:
            device_id: Device ID
            port: Port number
            on_speed: Speed during on cycle
            off_speed: Speed during off cycle
            
        Returns:
            Response dictionary
        """
        setting = {
            "atType": self.MODE_CYCLE,
            "onSpead": on_speed,
            "offSpead": off_speed
        }
        return self.client.set_device_port(device_id, port, setting)
    
    def list_all_devices(self) -> List[Dict]:
        """
        Get and display all devices with basic information.
        
        Returns:
            List of device information dictionaries
        """
        devices = self.client.get_devices()
        
        print("\n" + "="*60)
        print("AC INFINITY DEVICES")
        print("="*60)
        
        for idx, device in enumerate(devices, 1):
            print(f"\n{idx}. Device ID: {device.get('devId', 'Unknown')}")
            print(f"   Name: {device.get('devName', 'Unknown')}")
            print(f"   Model: {device.get('devModel', 'Unknown')}")
            print(f"   MAC Address: {device.get('devMac', 'Unknown')}")
            print(f"   Online: {'Yes' if device.get('online') == 1 else 'No'}")
            
        print("="*60 + "\n")
        
        return devices
    
    def get_device_status(self, device_id: str) -> Dict:
        """
        Get comprehensive status information for a device.
        
        Args:
            device_id: Device ID
            
        Returns:
            Device status dictionary with settings and sensor data
        """
        info = self.client.get_device_info(device_id)
        settings = self.client.get_device_settings(device_id)
        
        status = {
            "device_info": info,
            "settings": settings
        }
        
        return status
    
    def display_device_status(self, device_id: str):
        """
        Display formatted device status information.
        
        Args:
            device_id: Device ID
        """
        status = self.get_device_status(device_id)
        info = status['device_info']
        settings = status['settings']
        
        print("\n" + "="*60)
        print(f"DEVICE STATUS: {info.get('devName', device_id)}")
        print("="*60)
        
        # Display sensor data if available
        if 'temperature' in info:
            print(f"\nTemperature: {info['temperature']}°F")
        if 'humidity' in info:
            print(f"Humidity: {info['humidity']}%")
        if 'vpd' in info:
            print(f"VPD: {info['vpd']}")
        
        # Display port settings
        port_settings = settings.get('ports', {})
        if port_settings:
            print("\nPort Settings:")
            for port_num, port_data in port_settings.items():
                mode_names = {
                    1: "ON",
                    2: "OFF",
                    3: "AUTO",
                    4: "TIMER TO ON",
                    5: "TIMER TO OFF",
                    6: "CYCLE"
                }
                mode = mode_names.get(port_data.get('at'), 'UNKNOWN')
                speed = port_data.get('onSpead', 0)
                enabled = "Enabled" if port_data.get('speak') == 1 else "Disabled"
                
                print(f"  Port {port_num}: {enabled} | Mode: {mode} | Speed: {speed}")
        
        print("="*60 + "\n")


class SensorMonitor:
    """Monitor sensor data from AC Infinity devices."""
    
    def __init__(self, client: ACInfinityClient):
        """
        Initialize sensor monitor.
        
        Args:
            client: Authenticated ACInfinityClient instance
        """
        self.client = client
    
    def get_current_readings(self, device_id: str) -> Dict:
        """
        Get current sensor readings.
        Prioritizes probe sensors (inside tent) over controller sensors (room).
        
        Args:
            device_id: Device ID
            
        Returns:
            Dictionary with temperature, humidity, and VPD readings
        """
        # Get devices and find the one we want
        devices = self.client.get_devices()
        device = next((d for d in devices if str(d.get('devId')) == str(device_id)), None)
        
        if not device:
            raise Exception(f"Device {device_id} not found")
        
        return decode_readings(device.get("deviceInfo"))

    def get_history(self, device_id: str, hours: int = 24) -> List[Dict]:
        """
        Get historical sensor data.
        
        Args:
            device_id: Device ID
            hours: Number of hours of history to retrieve
            
        Returns:
            List of historical data points
        """
        from datetime import datetime, timedelta
        
        end_time = int(datetime.now().timestamp())
        start_time = int((datetime.now() - timedelta(hours=hours)).timestamp())
        
        return self.client.get_device_history(device_id, start_time, end_time)

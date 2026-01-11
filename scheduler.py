"""
Scheduler - Automation and scheduling for device control.
Supports time-based, range-based, and recurring schedules.
"""

import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from enum import Enum
import threading
import time


class ScheduleFrequency(Enum):
    """Schedule frequency options."""
    ONCE = "once"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class TimeUnit(Enum):
    """Time unit options."""
    SECONDS = "seconds"
    MINUTES = "minutes"
    HOURS = "hours"
    DAYS = "days"
    WEEKS = "weeks"
    MONTHS = "months"


class ScheduleAction:
    """Represents a single scheduled action."""
    
    def __init__(
        self,
        action_id: str,
        device_id: str,
        port: int,
        action_type: str,  # "turn_on", "turn_off", "set_speed"
        action_value: int = None,  # speed (0-10) for set_speed
        trigger_type: str = "time",  # "time" or "range"
        trigger_value: str = None,  # time string "HH:MM:SS" or range "HH:MM-HH:MM"
        frequency: ScheduleFrequency = ScheduleFrequency.DAILY,
        enabled: bool = True,
        description: str = ""
    ):
        """
        Initialize a scheduled action.
        
        Args:
            action_id: Unique identifier for this action
            device_id: Device to control
            port: Port number
            action_type: Type of action (turn_on, turn_off, set_speed)
            action_value: Value for action (speed for set_speed)
            trigger_type: "time" or "range"
            trigger_value: Time or range string
            frequency: How often to repeat
            enabled: Whether this action is enabled
            description: Human-readable description
        """
        self.action_id = action_id
        self.device_id = device_id
        self.port = port
        self.action_type = action_type
        self.action_value = action_value
        self.trigger_type = trigger_type
        self.trigger_value = trigger_value
        self.frequency = frequency
        self.enabled = enabled
        self.description = description
        self.last_execution = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'action_id': self.action_id,
            'device_id': self.device_id,
            'port': self.port,
            'action_type': self.action_type,
            'action_value': self.action_value,
            'trigger_type': self.trigger_type,
            'trigger_value': self.trigger_value,
            'frequency': self.frequency.value,
            'enabled': self.enabled,
            'description': self.description,
            'last_execution': self.last_execution
        }
    
    @staticmethod
    def from_dict(data: Dict) -> 'ScheduleAction':
        """Create from dictionary (JSON deserialization)."""
        action = ScheduleAction(
            action_id=data.get('action_id'),
            device_id=data.get('device_id'),
            port=data.get('port'),
            action_type=data.get('action_type'),
            action_value=data.get('action_value'),
            trigger_type=data.get('trigger_type', 'time'),
            trigger_value=data.get('trigger_value'),
            frequency=ScheduleFrequency(data.get('frequency', 'daily')),
            enabled=data.get('enabled', True),
            description=data.get('description', '')
        )
        action.last_execution = data.get('last_execution')
        return action


class Scheduler:
    """Manages scheduled automation tasks."""
    
    def __init__(self, schedule_file: str = "schedules.json", check_interval: int = 60):
        """
        Initialize scheduler.
        
        Args:
            schedule_file: Path to JSON file storing schedules
            check_interval: How often to check for due actions (seconds)
        """
        self.schedule_file = schedule_file
        self.check_interval = check_interval
        self.actions: Dict[str, ScheduleAction] = {}
        self.action_callbacks: Dict[str, Callable] = {}  # Map action_id -> callback
        self.running = False
        self.check_thread = None
        
        # Load existing schedules
        self.load_schedules()
    
    def load_schedules(self):
        """Load schedules from file."""
        if os.path.exists(self.schedule_file):
            try:
                with open(self.schedule_file, 'r') as f:
                    data = json.load(f)
                    for action_dict in data:
                        action = ScheduleAction.from_dict(action_dict)
                        self.actions[action.action_id] = action
            except (json.JSONDecodeError, IOError):
                pass
    
    def save_schedules(self):
        """Save schedules to file."""
        try:
            data = [action.to_dict() for action in self.actions.values()]
            with open(self.schedule_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving schedules: {e}")
    
    def add_action(self, action: ScheduleAction, callback: Callable = None):
        """
        Add a scheduled action.
        
        Args:
            action: ScheduleAction instance
            callback: Function to call when action triggers: callback(action)
        """
        self.actions[action.action_id] = action
        if callback:
            self.action_callbacks[action.action_id] = callback
        self.save_schedules()
    
    def remove_action(self, action_id: str) -> bool:
        """
        Remove a scheduled action.
        
        Args:
            action_id: ID of action to remove
            
        Returns:
            True if removed, False if not found
        """
        if action_id in self.actions:
            del self.actions[action_id]
            self.action_callbacks.pop(action_id, None)
            self.save_schedules()
            return True
        return False
    
    def update_action(self, action: ScheduleAction):
        """Update an existing action."""
        self.actions[action.action_id] = action
        self.save_schedules()
    
    def enable_action(self, action_id: str):
        """Enable a scheduled action."""
        if action_id in self.actions:
            self.actions[action_id].enabled = True
            self.save_schedules()
    
    def disable_action(self, action_id: str):
        """Disable a scheduled action."""
        if action_id in self.actions:
            self.actions[action_id].enabled = False
            self.save_schedules()
    
    def start(self):
        """Start the scheduler background thread."""
        if not self.running:
            self.running = True
            self.check_thread = threading.Thread(target=self._check_loop, daemon=True)
            self.check_thread.start()
    
    def stop(self):
        """Stop the scheduler."""
        self.running = False
        if self.check_thread:
            self.check_thread.join(timeout=5)
    
    def _check_loop(self):
        """Background thread loop that checks for due actions."""
        while self.running:
            try:
                self._check_due_actions()
            except Exception as e:
                print(f"Error in scheduler check loop: {e}")
            time.sleep(self.check_interval)
    
    def _check_due_actions(self):
        """Check which actions are due and execute them."""
        now = datetime.now()
        
        for action in self.actions.values():
            if not action.enabled:
                continue
            
            # Check if action is due
            if self._is_action_due(action, now):
                self._execute_action(action)
    
    def _is_action_due(self, action: ScheduleAction, now: datetime) -> bool:
        """
        Check if an action is due to execute.
        
        Args:
            action: ScheduleAction to check
            now: Current datetime
            
        Returns:
            True if action should execute
        """
        # Check frequency constraints
        if not self._check_frequency(action, now):
            return False
        
        # Check trigger type
        if action.trigger_type == "time":
            return self._check_time_trigger(action, now)
        elif action.trigger_type == "range":
            return self._check_range_trigger(action, now)
        
        return False
    
    def _check_frequency(self, action: ScheduleAction, now: datetime) -> bool:
        """Check if action should run based on frequency."""
        if action.frequency == ScheduleFrequency.ONCE:
            # Only run once total
            return action.last_execution is None
        
        if action.last_execution is None:
            return True
        
        last_exec = datetime.fromisoformat(action.last_execution)
        
        if action.frequency == ScheduleFrequency.DAILY:
            # Run once per day
            return now.date() > last_exec.date()
        elif action.frequency == ScheduleFrequency.WEEKLY:
            # Run once per week
            return (now - last_exec).days >= 7
        elif action.frequency == ScheduleFrequency.MONTHLY:
            # Run once per month
            if now.month != last_exec.month or now.year != last_exec.year:
                return True
        
        return False
    
    def _check_time_trigger(self, action: ScheduleAction, now: datetime) -> bool:
        """Check if a time-based trigger is active."""
        try:
            # Parse time string HH:MM:SS
            time_parts = action.trigger_value.split(':')
            hour = int(time_parts[0])
            minute = int(time_parts[1])
            second = int(time_parts[2]) if len(time_parts) > 2 else 0
            
            # Check if current time matches (with 1-minute tolerance)
            if (now.hour == hour and now.minute == minute):
                return True
        except (ValueError, IndexError, AttributeError):
            pass
        
        return False
    
    def _check_range_trigger(self, action: ScheduleAction, now: datetime) -> bool:
        """Check if current time is within a range."""
        try:
            # Parse time range HH:MM-HH:MM
            times = action.trigger_value.split('-')
            start_parts = times[0].split(':')
            end_parts = times[1].split(':')
            
            start_hour = int(start_parts[0])
            start_minute = int(start_parts[1])
            end_hour = int(end_parts[0])
            end_minute = int(end_parts[1])
            
            now_minutes = now.hour * 60 + now.minute
            start_minutes = start_hour * 60 + start_minute
            end_minutes = end_hour * 60 + end_minute
            
            if end_minutes < start_minutes:
                # Range spans midnight
                return now_minutes >= start_minutes or now_minutes < end_minutes
            else:
                return start_minutes <= now_minutes < end_minutes
        except (ValueError, IndexError, AttributeError):
            pass
        
        return False
    
    def _execute_action(self, action: ScheduleAction):
        """Execute a scheduled action."""
        # Mark as executed
        action.last_execution = datetime.now().isoformat()
        self.save_schedules()
        
        # Call registered callback if exists
        callback = self.action_callbacks.get(action.action_id)
        if callback:
            try:
                callback(action)
            except Exception as e:
                print(f"Error executing scheduled action {action.action_id}: {e}")
    
    def get_action(self, action_id: str) -> Optional[ScheduleAction]:
        """Get a scheduled action by ID."""
        return self.actions.get(action_id)
    
    def get_all_actions(self) -> List[ScheduleAction]:
        """Get all scheduled actions."""
        return list(self.actions.values())
    
    def get_actions_for_device(self, device_id: str, port: int = None) -> List[ScheduleAction]:
        """
        Get all actions for a specific device/port.
        
        Args:
            device_id: Device ID
            port: Port number (optional)
            
        Returns:
            List of matching actions
        """
        actions = []
        for action in self.actions.values():
            if action.device_id == device_id:
                if port is None or action.port == port:
                    actions.append(action)
        return actions

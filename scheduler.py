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
from pathlib import Path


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
    
    def validate(self):
        if self.action_type not in ("turn_on", "turn_off", "set_speed"):
            raise ValueError("Unknown action")
        if self.action_type == "set_speed" and (
            type(self.action_value) is not int or not 0 <= self.action_value <= 10
        ):
            raise ValueError("Speed must be between 0 and 10")
        if not self.device_id or type(self.port) is not int or self.port < 1:
            raise ValueError("A device and positive port number are required")
        if self.trigger_type == "time":
            self.trigger_time()
        elif self.trigger_type == "range":
            start, end = self.trigger_value.split("-")
            for value in (start, end):
                datetime.strptime(value, "%H:%M")
            if start == end:
                raise ValueError("Start and end must differ")
        else:
            raise ValueError("Unknown trigger type")

    def trigger_time(self):
        fmt = "%H:%M:%S" if self.trigger_value.count(":") == 2 else "%H:%M"
        return datetime.strptime(self.trigger_value, fmt).time()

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
    
    def __init__(self, schedule_file: str = "schedules.json", check_interval: int = 1, default_callback: Callable = None):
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
        self.default_callback = default_callback
        self._stop = threading.Event()
        self._save_lock = threading.Lock()
        self._retry_after = {}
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
            with self._save_lock:
                data = [action.to_dict() for action in list(self.actions.values())]
                path = Path(self.schedule_file)
                tmp = path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(data, indent=2), encoding="utf8")
                tmp.replace(path)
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
            self._retry_after.pop(action_id, None)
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
            self._stop = threading.Event()
            self.running = True
            self.check_thread = threading.Thread(target=self._check_loop, args=(self._stop,), daemon=True)
            self.check_thread.start()
    
    def stop(self):
        """Stop the scheduler."""
        self.running = False
        self._stop.set()
    
    def _check_loop(self, stop):
        while not stop.is_set():
            self._check_due_actions(stop=stop)
            stop.wait(self.check_interval)

    def _check_due_actions(self, now=None, stop=None):
        for action in self.get_all_actions():
            if stop and stop.is_set():
                return
            if not action.enabled or self.actions.get(action.action_id) is not action:
                continue
            try:
                current = now or datetime.now()
                if current < self._retry_after.get(action.action_id, datetime.min):
                    continue
                if self._is_action_due(action, current):
                    self._execute_action(action, current)
            except Exception as exc:
                print(f"Invalid schedule {action.action_id}: {exc}")

    def _occurrence(self, action, now):
        """Return the current trigger's start, or None outside its window."""
        if action.trigger_type == "time":
            start = datetime.combine(now.date(), action.trigger_time())
            duration = timedelta(minutes=1)
        elif action.trigger_type == "range":
            left, right = action.trigger_value.split("-")
            start = datetime.combine(now.date(), datetime.strptime(left, "%H:%M").time())
            end = datetime.combine(now.date(), datetime.strptime(right, "%H:%M").time())
            if end < start:
                end += timedelta(days=1)
            duration = end - start
        else:
            return None
        if start > now:
            start -= timedelta(days=1)
        return start if now - start < duration else None

    def _is_action_due(self, action, now):
        occurrence = self._occurrence(action, now)
        return occurrence is not None and self._check_frequency(action, occurrence)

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
            return (now.date() - last_exec.date()).days >= 7
        elif action.frequency == ScheduleFrequency.MONTHLY:
            # Run once per month
            return (now.year, now.month) > (last_exec.year, last_exec.month)
        
        return False
    
    def _execute_action(self, action, now=None):
        callback = self.action_callbacks.get(action.action_id, self.default_callback)
        if callback is None:
            return False
        now = now or datetime.now()
        occurrence = self._occurrence(action, now)
        try:
            if callback(action) is False:
                raise RuntimeError("Controller rejected action")
        except Exception as exc:
            self._retry_after[action.action_id] = now + timedelta(seconds=10)
            print(f"Error executing scheduled action {action.action_id}: {exc}")
            return False

        self._retry_after.pop(action.action_id, None)
        # Record the intended occurrence so late polls don't consume the next day.
        action.last_execution = (occurrence or now).isoformat()
        self.save_schedules()
        return True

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

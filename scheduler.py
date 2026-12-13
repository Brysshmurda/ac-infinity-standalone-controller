"""
Scheduler - Automation and scheduling for device control.
Supports time-based, range-based, and recurring schedules.
"""

import json
import os
import random
from queue import SimpleQueue
from cloud_policy import CloudError, CommandCancelled, guard_writes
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
        self.occurrence = None
        self.attempts = 0
        self.retry_at = None
        self.cancelled = False
    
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
            'occurrence': self.occurrence,
            'attempts': self.attempts,
            'retry_at': self.retry_at,
            'cancelled': self.cancelled,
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
        action.occurrence = data.get("occurrence")
        action.attempts = data.get("attempts", 0)
        action.retry_at = data.get("retry_at")
        action.cancelled = data.get("cancelled", False)
        return action


class Scheduler:
    """Manages scheduled automation tasks."""
    
    MAX_ATTEMPTS = 3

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
        self._state = threading.RLock()
        self._ports = {}
        self._manual = {}
        self.events = SimpleQueue()
        self.read_only = False
        self.paused = {}
        self.failures = {}
        self.cooldowns = {}
        self.running = False
        self.check_thread = None
        
        # Load existing schedules
        self._load_failed = False
        try:
            self.load_schedules()
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            self._load_failed = True
            self.read_only = True
            self.actions.clear()
            self.events.put(("Monitoring only", "Cannot load schedules. Repair schedules.json and restart.", "error"))
    
    def load_schedules(self):
        if not os.path.exists(self.schedule_file):
            return
        with open(self.schedule_file, encoding="utf8") as source:
            data = json.load(source)
        # Legacy schedules are a bare list without a device policy.
        if isinstance(data, dict):
            self.read_only = data.get("read_only", False)
            self.paused = data.get("paused", {})
            self.cooldowns = data.get("cooldowns", {})
            self.failures = data.get("failures", {})
            data = data["actions"]
        for item in data:
            action = ScheduleAction.from_dict(item)
            if action.retry_at:
                datetime.fromisoformat(action.retry_at)
            self.actions[action.action_id] = action
        for deadline in self.cooldowns.values():
            datetime.fromisoformat(deadline)

    def save_schedules(self):
        # Commit reservations and device policy together before allowing a write.
        with self._state:
            data = {
                "actions": [a.to_dict() for a in self.actions.values()],
                "read_only": self.read_only,
                "paused": self.paused,
                "cooldowns": self.cooldowns,
                "failures": self.failures,
            }
            path = Path(self.schedule_file)
            tmp = path.with_suffix(".json.tmp")
            try:
                if self._load_failed:
                    raise OSError("Repair schedules.json and restart before saving.")
                tmp.write_text(json.dumps(data, indent=2), encoding="utf8")
                tmp.replace(path)
            except OSError:
                self.read_only = True
                self._cancel_pending()
                self.events.put(("Monitoring only", "Could not save schedules. Writes suspended.", "error"))
                raise

    def add_action(self, action: ScheduleAction, callback: Callable = None):
        with self._state:
            self.actions[action.action_id] = action
            if callback:
                self.action_callbacks[action.action_id] = callback
            self.save_schedules()

    def remove_action(self, action_id: str) -> bool:
        with self._state:
            if self.actions.pop(action_id, None) is None:
                return False
            self.action_callbacks.pop(action_id, None)
            self.save_schedules()
            return True

    def update_action(self, action: ScheduleAction):
        self.add_action(action)

    def enable_action(self, action_id: str):
        with self._state:
            if action_id in self.actions:
                self.actions[action_id].enabled = True
                self.save_schedules()

    def disable_action(self, action_id: str):
        with self._state:
            action = self.actions.get(action_id)
            if action:
                action.enabled = False
                action.cancelled = True
                self.save_schedules()

    def _cancel_pending(self):
        self._manual.clear()
        for action in self.actions.values():
            if action.attempts:
                action.cancelled = True

    def set_read_only(self, enabled):
        with self._state:
            self.read_only = enabled
            if enabled:
                self._cancel_pending()
            self.save_schedules()

    def resume(self, device):
        with self._state:
            self.paused.pop(str(device), None)
            self.failures.pop(str(device), None)
            # Never bypass Retry-After or revive a failed occurrence.
            self.save_schedules()

    def _blocked(self, device, now):
        return (self.read_only or self._stop.is_set() or device in self.paused
                or (device in self.cooldowns and now < datetime.fromisoformat(self.cooldowns[device])))

    def _record_cooldown(self, device, now, wait):
        try:
            deadline = now + timedelta(seconds=wait)
        except OverflowError:
            deadline = datetime.max
        previous = self.cooldowns.get(device, "")
        self.cooldowns[device] = max(previous, deadline.isoformat())

    def _failure(self, device, error, now, action=None):
        transient = isinstance(error, (TimeoutError, ConnectionError)) or (
            isinstance(error, CloudError) and error.transient)
        wait = error.retry_after if isinstance(error, CloudError) else 0
        if wait:
            self._record_cooldown(device, now, wait)
        count = self.failures.get(device, 0) + 1
        self.failures[device] = count
        exhausted = action and action.attempts >= self.MAX_ATTEMPTS
        if not transient or exhausted or count >= self.MAX_ATTEMPTS:
            if device not in self.paused:
                reason = str(error) if isinstance(error, CloudError) else type(error).__name__
                self.paused[device] = reason
                for other in self.actions.values():
                    if str(other.device_id) == device and other.attempts:
                        other.cancelled = True
                self.events.put(("Device paused", f"{device}: {reason}. Check the device, then resume in Settings.", "error"))
        elif action:
            base = 5 * 2 ** (action.attempts - 1)
            delay = random.uniform(base, base * 1.5)  # Device cooldown also applies.
            action.retry_at = (now + timedelta(seconds=delay)).isoformat()
        else:
            self.events.put(("Manual command failed", f"Check device {device} before retrying.", "error"))
        self.save_schedules()

    def prepare_manual(self, device, port, command, now=None):
        """Reserve the latest user intent on Tk's thread, run the returned job off-thread."""
        key = (str(device), port)
        token = object()
        with self._state:
            current = now or datetime.now()
            if self._blocked(key[0], current):
                raise CommandCancelled("Writes are paused, rate limited or read-only.")
            lock = self._ports.setdefault(key, threading.Lock())
            self._supersede(key, current)
            self.save_schedules()
            self._manual[key] = token

        def allowed():
            return self._manual.get(key) is token and not self._blocked(key[0], now or datetime.now())

        def run():
            with lock:
                try:
                    with guard_writes(allowed):
                        command()
                    with self._state:
                        self.failures.pop(key[0], None)
                        self.save_schedules()
                except CommandCancelled:
                    return False
                except Exception as error:
                    with self._state:
                        self._failure(key[0], error, now or datetime.now())
                    return False
                finally:
                    with self._state:
                        if self._manual.get(key) is token:
                            del self._manual[key]
                return True
        return run

    def _supersede(self, key, now, winner=None):
        for other in self.actions.values():
            if other is winner or (str(other.device_id), other.port) != key or not other.enabled:
                continue
            try:
                occurrence = self._occurrence(other, now)
            except (TypeError, ValueError, AttributeError):
                continue
            if occurrence and (winner is None or occurrence.isoformat() <= winner.occurrence):
                other.occurrence = occurrence.isoformat()
                other.cancelled = True

    def start(self):
        """Start the scheduler background thread."""
        if not self.running:
            self._stop = threading.Event()
            self.running = True
            self.check_thread = threading.Thread(target=self._check_loop, args=(self._stop,), daemon=True)
            self.check_thread.start()
    
    def stop(self, logout=False):
        """Stop the scheduler."""
        self.running = False
        self._stop.set()
        with self._state:
            self._manual.clear()
            if logout:
                self._cancel_pending()
                try:
                    self.save_schedules()
                except OSError:
                    pass  # Writes are already blocked. Logout must still clear credentials.

    def _check_loop(self, stop):
        while not stop.is_set():
            self._check_due_actions(stop=stop)
            stop.wait(self.check_interval)

    def _check_due_actions(self, now=None, stop=None):
        due = []
        for action in self.get_all_actions():
            if not action.enabled:
                continue
            try:
                current = now or datetime.now()
                occurrence = self._occurrence(action, current)
                if occurrence and self._check_frequency(action, occurrence):
                    due.append((occurrence, action))
            except (ValueError, TypeError, AttributeError) as exc:
                print(f"Invalid schedule {action.action_id}: {exc}")
        # If a newer command and an older retry coincide, the newer intent wins.
        for _, action in sorted(due, key=lambda item: item[0], reverse=True):
            if stop and stop.is_set():
                return
            try:
                self._execute_action(action, now)
            except OSError:
                return  # save_schedules already suspended writes and queued an alert.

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
        device = str(action.device_id)
        key = (device, action.port)
        with self._state:
            lock = self._ports.setdefault(key, threading.Lock())
        # A busy port must not block the scheduler for other devices.
        if not lock.acquire(blocking=False):
            return False
        try:
            return self._dispatch(action, key, now)
        finally:
            lock.release()

    def _dispatch(self, action, key, now):
        device = key[0]
        with self._state:
            current = now or datetime.now()
            callback = self.action_callbacks.get(action.action_id, self.default_callback)
            occurrence = self._occurrence(action, current)
            if (not callback or not occurrence or not action.enabled or key in self._manual
                    or self.actions.get(action.action_id) is not action
                    or self._blocked(device, current) or not self._check_frequency(action, occurrence)):
                return False
            if action.occurrence != occurrence.isoformat():
                action.occurrence = occurrence.isoformat()
                action.attempts = 0
                action.retry_at = None
                action.cancelled = False
            if (action.cancelled or action.attempts >= self.MAX_ATTEMPTS
                    or (action.retry_at and current < datetime.fromisoformat(action.retry_at))):
                return False
            self._supersede(key, current, action)
            action.attempts += 1
            self.save_schedules()
            session = self._stop

        def allowed():
            current = now or datetime.now()
            return (not session.is_set() and action.enabled and not action.cancelled
                    and self.actions.get(action.action_id) is action and key not in self._manual
                    and not self._blocked(device, current)
                    and self._occurrence(action, current) == occurrence)

        try:
            with guard_writes(allowed):
                accepted = callback(action)
        except CommandCancelled:
            return False
        except Exception as error:
            with self._state:
                if not action.cancelled and not session.is_set():
                    self._failure(device, error, now or datetime.now(), action)
                elif isinstance(error, CloudError) and error.retry_after:
                    # A newer command can cancel a retry, never a server cooldown.
                    self._record_cooldown(device, now or datetime.now(), error.retry_after)
                    self.save_schedules()
            return False
        with self._state:
            if accepted is False:
                action.cancelled = True
            else:
                action.last_execution = occurrence.isoformat()
                self.failures.pop(device, None)
            self.save_schedules()
            return accepted is not False

    def get_action(self, action_id: str) -> Optional[ScheduleAction]:
        """Get a scheduled action by ID."""
        return self.actions.get(action_id)
    
    def get_all_actions(self) -> List[ScheduleAction]:
        """Get all scheduled actions."""
        with self._state:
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

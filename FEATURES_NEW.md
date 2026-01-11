# AC Infinity Controller - New Features Documentation

## Overview

This document describes the new features added to the AC Infinity Controller application:

1. **Single Instance Enforcement** - Only one instance runs at a time
2. **Enhanced Notification System** - Notification logging and management
3. **Automation Scheduler** - Schedule device actions based on time or ranges

---

## 1. Single Instance Enforcement

### What It Does
- Ensures only **one instance** of the AC Infinity Controller can run at a time
- If you try to open the app again, it will:
  - Detect the existing instance
  - Bring the existing window to focus (fullscreen)
  - Exit the new instance
  - Show an informational message

### How It Works
- Uses a **lock file** stored in the system temp folder
- Checks if the process holding the lock is still alive
- Automatically cleans up stale lock files from crashed instances

### Implementation
- **File:** `instance_manager.py`
- **Class:** `SingleInstanceManager`
- **Integration:** Called automatically in `__init__` of GUI

### Usage
- **No user action needed** - works automatically
- Lock file: `%TEMP%\AC_Infinity_Controller_locks\AC_Infinity_Controller.lock`

---

## 2. Enhanced Notification System

### What It Does
- **Logs all notifications** to a persistent JSON file
- Displays notifications one at a time
- Allows viewing notification history with timestamps
- Supports notification types: info, alert, error, warning

### Key Features
- ✓ **Notification Log File:** `notification_log.json`
- ✓ **View Log:** Settings → "View Notification Log"
- ✓ **Auto-save:** All notifications automatically logged
- ✓ **Rich Metadata:** Timestamp, type, title, message for each notification

### How to Use

#### Viewing Notification History
1. Click "Settings" in the main window
2. Select "View Notification Log"
3. A new window opens showing:
   - Recent notifications (most recent first)
   - Timestamp of each notification
   - Notification type (INFO, ALERT, ERROR, WARNING)
   - Title and full message
4. Use "🔄 Refresh" to reload the latest notifications
5. Use "🗑️ Clear All" to delete the entire notification history

#### Notification Log File
- Location: `notification_log.json` in the app directory
- Format: JSON array of notification objects
- Each notification contains:
  ```json
  {
    "id": "a1b2c3d4",
    "timestamp": "2026-01-10T15:30:45.123456",
    "unix_timestamp": 1736510445.123456,
    "type": "alert",
    "title": "Temperature Alert",
    "message": "Inside temperature is too high (88°F)"
  }
  ```

### Implementation
- **File:** `notification_manager.py`
- **Class:** `NotificationManager`
- **Methods:**
  - `log_notification()` - Log a new notification
  - `get_notification_log_summary()` - Get recent notifications
  - `clear_log()` - Delete all logged notifications

---

## 3. Automation Scheduler

### What It Does
- **Schedule automatic actions** on your AC Infinity devices
- **Trigger types:** Time-based (specific time) or Range-based (time windows)
- **Recurrence options:** Once, Daily, Weekly, Monthly
- **Actions:** Turn on, Turn off, Set speed (0-10)

### How to Use

#### Opening the Scheduler
1. Click "Settings" in the main window
2. Select "Automation Scheduler"
3. A new window opens with your scheduled actions

#### Adding a Scheduled Action
1. Click "➕ Add Action" button
2. Fill in the form:
   - **Description:** Give your action a name (e.g., "Evening Fan Ramp Down")
   - **Device:** Select which device to control
   - **Port:** Select port 1-4
   - **Action:** Choose what to do
     - `turn_on` - Turn port on at full speed
     - `turn_off` - Turn port off
     - `set_speed` - Set to specific speed (0-10)
   - **Speed:** Only used for `set_speed` action (0 = off, 10 = full)
   - **Trigger Type:** 
     - `time` - Trigger at specific time
     - `range` - Trigger when within a time window
   - **Trigger Value:**
     - For `time`: Use `HH:MM:SS` format (e.g., `12:00:00`)
     - For `range`: Use `HH:MM-HH:MM` format (e.g., `06:00-22:00`)
   - **Frequency:**
     - `once` - Run one time only
     - `daily` - Run every day at trigger time
     - `weekly` - Run once per week
     - `monthly` - Run once per month

3. Click "Save Action"

#### Managing Actions
- **🗑️ Delete:** Select an action and click to remove it
- **⏸️ Toggle:** Enable/disable an action without deleting it
- **🔄 Refresh:** Update the action list

#### Example Schedules

**Example 1: Daily Evening Shutdown**
- Description: "Evening Lights Off"
- Device: Main Controller
- Port: 3 (lights)
- Action: turn_off
- Trigger Type: time
- Trigger Value: 20:00:00 (8 PM)
- Frequency: daily
- Result: Lights turn off every day at 8 PM

**Example 2: Daytime Fan Range**
- Description: "Daytime Ventilation"
- Device: Main Controller
- Port: 1 (fan)
- Action: set_speed
- Speed: 7
- Trigger Type: range
- Trigger Value: 06:00-18:00 (6 AM to 6 PM)
- Frequency: daily
- Result: Fan runs at speed 7 between 6 AM and 6 PM daily

**Example 3: Weekly Deep Ventilation**
- Description: "Weekly Fresh Air"
- Device: Main Controller
- Port: 2 (exhaust)
- Action: turn_on
- Trigger Type: time
- Trigger Value: 10:00:00 (10 AM)
- Frequency: weekly
- Result: Exhaust fan runs every week at 10 AM

### How It Works

#### Scheduler Architecture
- **Continuous Monitoring:** Background thread checks every 60 seconds
- **Smart Execution:** Only runs actions that meet all conditions:
  - Action is enabled
  - Trigger time/range matches
  - Frequency rules allow execution
- **Automatic Logging:** All executions logged to notification system
- **Persistent Storage:** All schedules saved to `schedules.json`

#### Trigger System

**Time-based Triggers (Exact Time)**
- Format: `HH:MM:SS` (24-hour format)
- Examples:
  - `09:00:00` - 9 AM
  - `14:30:00` - 2:30 PM
  - `23:59:59` - 11:59:59 PM

**Range-based Triggers (Time Window)**
- Format: `HH:MM-HH:MM` (24-hour format)
- Examples:
  - `06:00-18:00` - 6 AM to 6 PM
  - `22:00-06:00` - 10 PM to 6 AM (crosses midnight)
- Any time within the range triggers the action

#### Frequency Rules
- **Once:** Runs only one time ever (no repeat)
- **Daily:** Runs once per calendar day
- **Weekly:** Runs once every 7+ days
- **Monthly:** Runs once per calendar month

### Implementation
- **File:** `scheduler.py`
- **Classes:**
  - `ScheduleAction` - Represents a single scheduled action
  - `Scheduler` - Manages all scheduled actions
  - `ScheduleFrequency`, `TimeUnit` - Enumerations

### Schedule Storage
- **File:** `schedules.json` in app directory
- **Format:** JSON array of action objects
- Each action contains:
  ```json
  {
    "action_id": "a1b2c3d4",
    "device_id": "12345678",
    "port": 1,
    "action_type": "turn_on",
    "action_value": null,
    "trigger_type": "time",
    "trigger_value": "12:00:00",
    "frequency": "daily",
    "enabled": true,
    "description": "Noon Fan Startup",
    "last_execution": "2026-01-10T12:00:05.123456"
  }
  ```

### Limitations & Notes
- Minimum check interval is 60 seconds (actions execute within ~1 minute of trigger time)
- Range triggers spanning midnight (e.g., 22:00-06:00) are fully supported
- Speed values must be 0-10
- Each device/port can have multiple scheduled actions
- Scheduler starts automatically when you open the main interface

---

## File Structure

### New Files Added
```
AC Infinity Controller/
├── instance_manager.py       # Single instance enforcement
├── notification_manager.py   # Notification logging & management
├── scheduler.py              # Automation scheduling engine
├── notification_log.json     # Persistent notification history (auto-created)
└── schedules.json            # Persistent schedule storage (auto-created)
```

### Modified Files
```
AC Infinity Controller/
└── simple_gui_enhanced.py    # Integrated all new features
```

---

## Configuration

All features are configured through the UI:
- No manual config file edits needed
- Settings auto-save to JSON files
- Notification and schedule logs persist between restarts

---

## Troubleshooting

### Single Instance Issues
- **Problem:** App crashes on startup
  - **Solution:** Delete `%TEMP%\AC_Infinity_Controller_locks\` folder and restart

### Notification Log Issues
- **Problem:** Notification log won't open
  - **Solution:** Ensure `notification_log.json` exists and is readable
  - Check file isn't corrupted (should be valid JSON)

### Scheduler Issues
- **Problem:** Scheduled actions not executing
  - Check action is **enabled** (⏸️ toggle shows status)
  - Check trigger time/range format is correct
  - Check device/port are online and responding
  - Look in "View Notification Log" for execution details

- **Problem:** Want to reset all schedules
  - Delete `schedules.json` file and restart app

---

## Tips & Best Practices

1. **Test before deploying:** Use the "🔔 Test Notification" button to verify alerts work
2. **Name your actions:** Use descriptive names in the scheduler (e.g., "Morning Lights On" not "Action 1")
3. **Monitor notifications:** Regularly check "View Notification Log" to see system activity
4. **Stagger timings:** If running multiple actions, space them out to avoid overwhelming the device
5. **Range triggers:** Use overlapping ranges to ensure continuous operation
6. **Documentation:** Document your automation rules for future reference

---

## Technical Details

### Threading Model
- GUI runs in main thread
- Scheduler runs in background daemon thread
- Notifications logged synchronously to avoid races
- All operations thread-safe via JSON file locking

### Performance
- Memory impact: ~1-2 MB per 1000 logged notifications
- CPU: Negligible (scheduler checks every 60 seconds)
- Disk I/O: Only on notification log, schedule update, or manual trigger

### Compatibility
- **Windows:** Full support (tested on Windows 10/11)
- **Python:** 3.7+
- **Dependencies:** win10toast, pystray, Pillow (already required)

---

## Version History

- **v2.1.0** - Added Single Instance, Notification Logging, Automation Scheduler
- **v2.0.x** - Previous features (Alerts, Charts, Tray, Dark Mode)

---

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review notification logs for error details
3. Check schedule configuration for issues
4. Consult app logs in "Open Log Viewer"


# Quick Reference Guide - New Features

## 🚀 Quick Start

### Single Instance Enforcement
- **Automatic** - Works without user action
- Try opening the app twice - second instance will exit and bring first to focus

### Notification Log
1. Click **Settings** → **"View Notification Log"**
2. See all notifications with timestamps
3. Click **🔄 Refresh** to update
4. Click **🗑️ Clear All** to delete history

### Create Your First Schedule
1. Click **Settings** → **"Automation Scheduler"**
2. Click **"➕ Add Action"**
3. Fill in the form:
   - **Description:** What this does (e.g., "Evening Shutdown")
   - **Device:** Pick your controller
   - **Port:** 1-4
   - **Action:** turn_on / turn_off / set_speed
   - **Speed:** 0-10 (only for set_speed)
   - **Trigger Type:** time or range
   - **Trigger Value:**
     - Time format: `14:30:00` (24-hour)
     - Range format: `06:00-18:00`
   - **Frequency:** once / daily / weekly / monthly
4. Click **"Save Action"**

---

## 📋 Common Schedules

### Morning Lights On
- Action: `turn_on`
- Trigger: `07:00:00` (7 AM)
- Frequency: `daily`

### Daytime Ventilation
- Action: `set_speed` (speed: 7)
- Trigger: `06:00-18:00` (6 AM-6 PM)
- Frequency: `daily`

### Evening Shutdown
- Action: `turn_off`
- Trigger: `22:00:00` (10 PM)
- Frequency: `daily`

### Weekly Deep Clean
- Action: `turn_on`
- Trigger: `10:00:00` (10 AM)
- Frequency: `weekly`

### Overnight Low
- Action: `set_speed` (speed: 2)
- Trigger: `22:00-06:00` (10 PM-6 AM)
- Frequency: `daily`

---

## ⏰ Time Format Guide

### Time Trigger Format: `HH:MM:SS`
```
00:00:00  = Midnight
06:00:00  = 6 AM
12:00:00  = Noon
14:30:00  = 2:30 PM
18:45:30  = 6:45:30 PM
23:59:59  = 11:59:59 PM
```

### Range Trigger Format: `HH:MM-HH:MM`
```
06:00-18:00   = 6 AM to 6 PM
22:00-06:00   = 10 PM to 6 AM (crosses midnight)
09:00-17:00   = 9 AM to 5 PM (business hours)
00:00-24:00   = All day (trigger always active)
```

---

## 🎮 Scheduler Controls

| Button | Function |
|--------|----------|
| ➕ Add Action | Create new scheduled action |
| 🗑️ Delete | Remove selected action |
| ⏸️ Toggle | Enable/disable selected action |
| 🔄 Refresh | Update the action list |

---

## 📊 Notification Log Columns

| Column | Meaning |
|--------|---------|
| Timestamp | When the notification occurred |
| Type | INFO, ALERT, ERROR, or WARNING |
| Title | Short subject line |
| Message | Full notification text |

---

## 🔍 Troubleshooting Quick Fixes

### Action not executing?
- [ ] Is the action **enabled**? (check ⏸️ toggle)
- [ ] Is the trigger time/range correct? (check time format)
- [ ] Is the device online?
- [ ] Check notification log for errors

### App won't start?
- [ ] Delete `%TEMP%\AC_Infinity_Controller_locks\` folder
- [ ] Restart the app

### Notification log empty?
- [ ] The file is created on first notification
- [ ] Run a test: Settings → Legend → 🔔 Test Notification

### Want to reset schedules?
- [ ] Delete `schedules.json` file
- [ ] Restart the app

---

## 📁 Important Files

| File | Purpose |
|------|---------|
| `notification_log.json` | Stores all notifications (auto-created) |
| `schedules.json` | Stores all scheduled actions (auto-created) |
| `FEATURES_NEW.md` | Full feature documentation |
| `IMPLEMENTATION_SUMMARY.md` | Implementation details |

---

## ⚡ Tips & Tricks

1. **Test actions before scheduling:** Use "🔔 Test Notification" to verify alerts work
2. **Check logs regularly:** Review notification log for system activity
3. **Overlap ranges:** Create multiple ranges for continuous coverage
4. **Name clearly:** Use descriptive action names (e.g., "6AM Startup" not "Action1")
5. **Stagger timing:** Space out actions to avoid overwhelming the device
6. **Document yours:** Write down what each automation does

---

## 🆘 Need Help?

1. **Full documentation:** See `FEATURES_NEW.md`
2. **Implementation details:** See `IMPLEMENTATION_SUMMARY.md`
3. **Check logs:** Settings → "View Notification Log" or "Open Log Viewer"
4. **Verify config:** Look at `notification_log.json` and `schedules.json`

---

## Version Info

- **Feature Set:** v2.1.0
- **Components:**
  - Single Instance Manager
  - Notification Manager
  - Automation Scheduler
  - Enhanced GUI Integration


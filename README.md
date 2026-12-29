# AC Infinity Controller

<div align="center">

![Version](https://img.shields.io/badge/version-2.1.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.7+-green.svg)
![Windows](https://img.shields.io/badge/platform-Windows%2010%2F11-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

**Advanced Device Control & Automation for AC Infinity Controllers**

[Features](#features) • [Installation](#installation) • [Quick Start](#quick-start) • [Documentation](#documentation) • [Contributing](#contributing)

</div>

---

## 🎯 Overview

AC Infinity Controller is a **professional-grade automation system** for controlling AC Infinity devices. Manage multiple devices, set up complex automations, monitor conditions, and maintain a complete history of all actions - all from a single unified interface.

### ✨ Key Highlights
- **Single Instance:** Only one app instance runs at a time
- **Smart Scheduling:** Time-based and range-based automations
- **Notification Logging:** Complete history of all events
- **Multi-Device Support:** Control multiple AC Infinity devices
- **Live Charts:** Real-time monitoring with VPD tracking
- **Dark Mode:** Easy on the eyes during long sessions
- **System Tray:** Minimalist operation with quick access
- **Auto-Start:** Launch automatically with Windows

---

## Automation and account settings

The desktop scheduler runs while the application is open and signed in. It checks every second.
Time triggers accept `HH:MM` or `HH:MM:SS` in local time. A late poll can run an action
within 60 seconds of its target. A missed window does not replay hours later. Check
previously saved one-time actions before relying on them. Earlier versions could mark
them complete without sending a command.

### Controller ports

The desktop controls show connected ports with their original numbers. Scroll to see
additional ports. The scheduler lists the selected controller's advertised ports and
any additional reported ports through port 8. If capacity is missing, only reported
numbers are available. An unavailable target is skipped.

### Equipment labels

Open **Settings > Port Labels and Equipment** to choose a local display name and
equipment type for each connected port. Choose **Automatic** to clear an override.
For example, two fans on ports 1 and 6, a humidifier on 7 and an exhaust fan on 8
can be labeled independently of any other controller. Automatic labels use known
metadata and exact name matches. Unrecognized devices show **Unknown**.
A label describes equipment only. It never enables a control or sends a command.

### Sensor readings

The current panel, alerts and charts use the first available source for each metric,
preferring probe data and falling back to controller fields. Source labels describe
the API fields, not the physical location of the sensor. Missing values display as
`--` and leave gaps in charts. Switching controllers starts a new chart history.

### Cloud command recovery

- Scheduled commands get at most three attempts per occurrence, including the initial attempt.
  Only transient failures qualify for a retry. The two randomized delays are 5 to 7.5 seconds
  and 10 to 15 seconds. A server Retry-After deadline can extend either delay. Attempts never
  start outside the trigger window. A speed ramp may require several API calls per attempt.
- Before a retry, the app reads the port mode and speed. If the requested state is already
  present, the command succeeds without another write. Failed reads do not trigger blind writes.
- A manual change supersedes pending schedules for the same port in the current window.
  Newer scheduled actions supersede older retries. Manual commands never retry automatically.
  Cancellation stops future writes but cannot recall a request already sent.
- A permanent error or three consecutive failures pause writes for the affected device.
  Check its state and connectivity, sign in again if required, select the device and choose
  **Settings > Resume paused device**. Other active schedules may run immediately. Resuming
  preserves server cooldowns and does not revive an exhausted occurrence.
- **Settings > Read-only monitoring (all devices)** suspends manual and scheduled writes
  while sensor readings continue. Turn it off to allow writes again. A device pause still
  requires separate recovery.

The scheduler reads older schedule lists. On save it writes an object containing the actions,
attempt counts, pauses, monitoring preference and cooldowns to `schedules.json`. Keep a backup
of the original file if you plan to downgrade. If the file cannot be loaded or updated,
the app suspends writes. Repair the file or restore a backup and restart.

Remember Me uses Windows DPAPI under the current Windows account. The first launch migrates
a legacy saved password. If protection fails, the app drops the password and requires manual
sign-in. Login fields are excluded from settings imports and exports. Older backups and exports
may still contain plaintext passwords. HTTPS requests use 5-second connect and 15-second read
timeouts. Controller updates retain the API's query parameters, so avoid sharing raw URLs.

### Offline tests on Windows

Run from the project directory with Python 3.10 and the runtime dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
```

The tests use temporary files, Windows DPAPI, and simulated controller requests.

## ✨ Features

### Core Features (v1.0+)
- ✅ Multi-device support with custom labels
- ✅ Real-time sensor monitoring (temp, humidity, VPD)
- ✅ Live charts with zoom/pan controls
- ✅ Alert system with customizable thresholds
- ✅ System tray integration
- ✅ Dark mode / Light mode themes
- ✅ Auto-start on Windows login
- ✅ Remember me (auto-login)

### v2.1.0 New Features
- ✅ **Single Instance Enforcement** - Only one instance runs at a time
- ✅ **Notification Logging** - All notifications saved with timestamps
- ✅ **Notification Viewer** - View complete notification history
- ✅ **Automation Scheduler** - Time-based and range-based scheduling
- ✅ **Multiple Frequencies** - Once, Daily, Weekly, Monthly
- ✅ **Device Actions** - Turn on/off, set speed (0-10)
- ✅ **Background Execution** - 24/7 scheduler (while app is running)
- ✅ **Persistent Storage** - All automations and logs survive restarts
- **Launch AC Infinity.bat** - Quick launcher (after first install)
- **Launch AC Infinity.vbs** - Silent launcher (no console window)
- **simple_gui_enhanced.py** - Main application
- **ac_infinity_config.json** - Your saved settings (auto-created)

---

## ⚙️ Settings Auto-Save

All settings are automatically saved to `ac_infinity_config.json`:

### 1. Color Ranges (Settings → Color Ranges)
Configure Good/OK/Bad thresholds for Temperature, Humidity, and VPD

### 2. Alert Settings (Settings → Alert Settings)  
Enable/disable alerts and set warning thresholds

### 3. Port Labels (Settings → Rename Ports)
Custom names for each port

### 4. Theme (Settings → Dark/Light Mode)
Display preference

### 5. Auto-start (Settings → Enable Auto-start)
Launch on Windows startup

**All settings save automatically when you:**
- Click "Save" in any settings dialog
- Close the application
- Change device settings

---

## 🎨 Color Coding Guide

Sensor values change color based on your configured ranges:

- 🟢 **Green** = Perfect! Values in ideal range
- 🟡 **Yellow/Orange** = OK. Values acceptable but not ideal  
- 🔴 **Red** = Warning! Values outside acceptable range

Configure your own ranges in Settings → Color Ranges.

---

## 🎮 Usage

### First Time
1. Double-click `INSTALL_AND_RUN.bat`
2. Wait for installation
3. Log in with AC Infinity credentials

### Daily Use
- **Launch**: Double-click `Launch AC Infinity.bat`
- **Control**: Use dropdown selectors (0-10)
- **Monitor**: Color-coded readings update every 5 seconds
- **Customize**: Settings menu (⚙️)

---

## 🔧 Troubleshooting

**App won't start?**
- Make sure Python 3.8+ is installed
- Run `INSTALL_AND_RUN.bat` again

**Settings not saving?**
- Check `ac_infinity_config.json` is not read-only
- Ensure write permissions to folder

---

## Original Library Documentation

```python
from ac_infinity_client import ACInfinityClient
from device_manager import DeviceController

# Initialize and authenticate
client = ACInfinityClient("your-email@example.com", "your-password")
client.login()

# Create a device controller
controller = DeviceController(client)

# List all devices
devices = controller.list_all_devices()

# Get your device ID (from the list above)
device_id = "your-device-id"

# Turn on port 1 at speed 8 (0-10)
controller.turn_on_port(device_id, port=1, speed=8)

# Set port 2 to auto mode
controller.set_auto_mode(device_id, port=2, on_speed=10, off_speed=0)

# Turn off port 3
controller.turn_off_port(device_id, port=3)
```

## Usage Examples

### Interactive Example
Run the included example script:
```bash
python example.py
```

This will prompt for your credentials and show you:
- All your devices
- Current sensor readings
- Device settings
- Historical data

### Monitor Sensor Data
```python
from ac_infinity_client import ACInfinityClient
from device_manager import SensorMonitor

client = ACInfinityClient("email@example.com", "password")
client.login()

monitor = SensorMonitor(client)
device_id = "your-device-id"

# Get current readings
readings = monitor.get_current_readings(device_id)
print(f"Temperature: {readings['temperature']}°F")
print(f"Humidity: {readings['humidity']}%")
print(f"VPD: {readings['vpd']}")

# Get last 24 hours of history
history = monitor.get_history(device_id, hours=24)
```

### Control Device Ports
```python
from ac_infinity_client import ACInfinityClient
from device_manager import DeviceController

client = ACInfinityClient("email@example.com", "password")
client.login()

controller = DeviceController(client)
device_id = "your-device-id"

# Turn on port 1 at maximum speed
controller.turn_on_port(device_id, port=1, speed=10)

# Set port 2 to cycle mode
controller.set_cycle_mode(device_id, port=2, on_speed=8, off_speed=2)

# Display device status
controller.display_device_status(device_id)
```

## Operating Modes

Each port can be set to different modes:

- **ON (1)**: Port runs continuously at specified speed
- **OFF (2)**: Port is turned off
- **AUTO (3)**: Port adjusts based on VPD/temperature triggers
- **TIMER TO ON (4)**: Timer-based activation
- **TIMER TO OFF (5)**: Timer-based deactivation
- **CYCLE (6)**: Alternates between on/off cycles

## API Reference

### ACInfinityClient

The main client for interacting with AC Infinity cloud API.

#### Methods:
- `login(email, password)` - Authenticate with cloud
- `get_devices()` - List all devices
- `get_device_info(device_id)` - Get device details
- `get_device_settings(device_id)` - Get current port settings
- `set_device_port(device_id, port, setting)` - Control a specific port
- `get_device_history(device_id, start_time, end_time)` - Get historical data

### DeviceController

Helper class for common device operations.

#### Methods:
- `turn_on_port(device_id, port, speed)` - Turn on a port
- `turn_off_port(device_id, port)` - Turn off a port
- `set_auto_mode(device_id, port, on_speed, off_speed)` - Enable auto mode
- `set_cycle_mode(device_id, port, on_speed, off_speed)` - Enable cycle mode
- `list_all_devices()` - Display all devices with details
- `display_device_status(device_id)` - Show device status

### SensorMonitor

Monitor sensor data from devices.

#### Methods:
- `get_current_readings(device_id)` - Get current sensor values
- `get_history(device_id, hours)` - Get historical sensor data

## Configuration

### Environment Variables (Optional)
You can set environment variables to avoid hardcoding credentials:

```bash
export AC_INFINITY_EMAIL="your-email@example.com"
export AC_INFINITY_PASSWORD="your-password"
```

Then use them in your code:
```python
import os
from ac_infinity_client import ACInfinityClient

email = os.getenv('AC_INFINITY_EMAIL')
password = os.getenv('AC_INFINITY_PASSWORD')

client = ACInfinityClient(email, password)
```

## Troubleshooting

### Authentication Issues
- Verify your email and password are correct
- Ensure you have an active AC Infinity account
- Check that your device is online and connected to WiFi

### Device Not Responding
- Verify the device ID is correct
- Check that the device is online in the AC Infinity app
- Ensure the port number is valid for your device (typically 1-4)

### API Errors
- Make sure you're logged in before making API calls
- Check your internet connection
- Verify the API endpoint hasn't changed

## Security Notes

⚠️ **Important Security Practices:**
- Never commit credentials to version control
- Use environment variables or secure credential storage
- Keep your credentials secure and private
- Rotate passwords regularly

## Device Compatibility

This library should work with AC Infinity devices including:
- Controller 69 Pro
- Controller 67
- UIS Platform controllers
- Any AC Infinity device with cloud connectivity

---

## 📋 Requirements

- **Python:** 3.7 or higher
- **OS:** Windows 10 or Windows 11
- **Internet:** For cloud API communication with AC Infinity
- **AC Infinity Account:** With registered devices

### Dependencies
All are automatically installed via pip:
- `requests` - HTTP library for API calls
- `Pillow` (PIL) - Image processing for UI
- `pystray` - System tray integration
- `win10toast` - Windows notifications (optional)

---

## 🚀 Installation

### Option 1: Executable (Easiest - No Python Required)

1. Download the latest `.exe` from [Releases](https://github.com/yourusername/AC-Infinity-Controller/releases)
2. Run the executable
3. Login with your AC Infinity credentials
4. Done! ✓

### Option 2: Python Installation

**Prerequisites:**
- Python 3.7+ installed
- pip package manager

**Steps:**

1. Clone the repository:
```bash
git clone https://github.com/yourusername/AC-Infinity-Controller.git
cd AC-Infinity-Controller
```

2. Create virtual environment (recommended):
```bash
python -m venv .venv
.venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Run the application:
```bash
python simple_gui_enhanced.py
```

---

## 🎯 Quick Start

### First Time Setup

1. **Launch the app** and login with your AC Infinity credentials
2. **Enable Auto-start** (Settings → Auto-start on Login) - optional
3. **Configure alerts** (Settings → Alert Settings) - recommended
4. **Start monitoring** - View live sensor data and charts

### Create Your First Automation

1. **Settings** → **Automation Scheduler**
2. Click **"➕ Add Action"**
3. Fill in:
   - **Description:** What this automation does
   - **Device:** Select your controller
   - **Port:** 1-4
   - **Action:** turn_on / turn_off / set_speed
   - **Speed:** 0-10 (only for set_speed)
   - **Trigger Type:** time or range
   - **Trigger Value:** 
     - Time: `14:30:00` (2:30 PM)
     - Range: `06:00-18:00` (6 AM-6 PM)
   - **Frequency:** once / daily / weekly / monthly
4. Click **"Save Action"** - Done!

### Example Automations

**Turn off lights at 8 PM every night:**
- Action: turn_off | Port: 3 | Trigger: 20:00:00 | Frequency: daily

**Run fan during business hours (6 AM-6 PM):**
- Action: set_speed (speed 7) | Trigger: 06:00-18:00 | Frequency: daily

**Weekly deep ventilation:**
- Action: turn_on | Trigger: 10:00:00 | Frequency: weekly

---

## 📚 Documentation

### User Guides
- **[Quick Reference](docs/QUICK_REFERENCE.md)** - Common tasks and examples
- **[Features Guide](docs/FEATURES_NEW.md)** - Complete feature documentation

### For Developers
- **[Architecture](docs/ARCHITECTURE.md)** - System design and components
- **[Contributing](CONTRIBUTING.md)** - How to contribute

---

## 💾 Data Storage

All data is stored locally in the app directory:

```
AC Infinity Controller/
├── ac_infinity_config.json    # Settings & preferences
├── notification_log.json      # Notification history
├── schedules.json            # Automation schedules
└── [other files]
```

---

## 🆘 Troubleshooting

### App won't start
- Check Python version: `python --version` (need 3.7+)
- Reinstall dependencies: `pip install -r requirements.txt --force-reinstall`
- Check error log: Settings → "Open Log Viewer"

### Automations not executing
- Verify action is **enabled** (⏸️ toggle)
- Check trigger format is correct
- Review notification log for errors
- Ensure device is online

### Multiple instances running
- Close all instances and restart
- Delete lock file: `%TEMP%\AC_Infinity_Controller_locks\`

### Need more help?
- Check [Documentation](docs/)
- Open an [Issue](https://github.com/yourusername/AC-Infinity-Controller/issues)

---

## 🔄 Updates & Changelog

### Staying Up to Date

1. **Check for Updates:** In Settings (when available)
2. **Manual Update:** 
   - Download latest version from [Releases](https://github.com/yourusername/AC-Infinity-Controller/releases)
   - Your settings and automations are preserved

### Version History

See [CHANGELOG.md](CHANGELOG.md) for:
- New features in each version
- Bug fixes and improvements
- Known issues
- Migration guides

**Current Version:** 2.1.0

---

## 🤝 Contributing

We welcome contributions! Whether it's bug reports, feature requests, or code improvements:

1. **Report Issues:** [Open an Issue](https://github.com/yourusername/AC-Infinity-Controller/issues)
2. **Suggest Features:** [Discussions](https://github.com/yourusername/AC-Infinity-Controller/discussions)
3. **Submit Code:** See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines

### Development Setup

```bash
# Clone your fork
git clone https://github.com/yourusername/AC-Infinity-Controller.git
cd AC-Infinity-Controller

# Create feature branch
git checkout -b feature/my-feature

# Install dev dependencies
pip install -r requirements-dev.txt

# Make changes and test
python simple_gui_enhanced.py

# Commit and push
git add .
git commit -m "Add: description of changes"
git push origin feature/my-feature
```

---

## 📄 License

This project is licensed under the **MIT License** - see [LICENSE](LICENSE) file for details.

### MIT License Summary
- ✅ Free for personal and commercial use
- ✅ Can modify and distribute
- ✅ Must include license and copyright notice
- ❌ No warranty provided

---

## 🙏 Acknowledgments

- **AC Infinity** - For the excellent device platform
- **Community Contributors** - For feedback and improvements
- **Open Source Libraries** - Requests, Pillow, pystray, win10toast

---

## 📞 Support

### Getting Help
- **Documentation:** Check the [docs](docs/) folder
- **Issues:** Report bugs [here](https://github.com/yourusername/AC-Infinity-Controller/issues)
- **Discussions:** Chat with community [here](https://github.com/yourusername/AC-Infinity-Controller/discussions)

### Contact
- Create an issue with your question
- Check existing issues for similar problems
- Review documentation before posting

---

## 🎯 Roadmap

### Planned Features
- [ ] Web dashboard for remote control
- [ ] Mobile app (iOS/Android)
- [ ] Email notifications
- [ ] Slack/Discord integration
- [ ] Advanced graphing and reports
- [ ] Docker container support
- [ ] Home Assistant integration

### Recent Updates
- **v2.1.0** - Single instance, notifications, scheduler
- **v2.0.0** - Live charts, VPD tracking
- **v1.0.0** - Initial release

---

<div align="center">

**[⬆ Back to Top](#ac-infinity-controller)**

Made with ❤️ for the AC Infinity community

</div>
1. Check the troubleshooting section
2. Review the example code
3. Refer to AC Infinity's official support for device-specific questions

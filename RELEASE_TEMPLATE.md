# Release Template & Publishing Guide

Use this guide when creating releases on GitHub to ensure consistency and provide clear information to users.

## 📋 Release Naming Convention

```
v[MAJOR].[MINOR].[PATCH]

Examples:
- v2.1.0 (Major release with new features)
- v2.1.1 (Patch for bug fixes)
- v3.0.0 (New major version with breaking changes)
```

## 🎯 Release Template

Copy and customize this template for each release:

---

## 📦 Template for v2.x.x Release

```markdown
# Version [X.Y.Z] - [Release Theme]

## 🎉 What's New

[1-2 sentence summary of major changes]

## ✨ Features

### New Features
- Feature 1: Short description
- Feature 2: Short description
- Feature 3: Short description

### Improvements
- Improvement 1: What got better
- Improvement 2: What got better

### Bug Fixes
- Fixed issue #123: Brief description
- Fixed issue #124: Brief description

## 📥 Installation

### For End Users (Easiest)
Download `AC_Infinity_Controller.exe` below and run it. No Python installation needed!

### For Developers
```bash
git clone https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git
cd AC-Infinity-Controller
git checkout v[X.Y.Z]
pip install -r requirements.txt
python simple_gui_enhanced.py
```

## 📚 Documentation
- [README](../README.md) - Full documentation
- [CHANGELOG](../CHANGELOG.md) - Complete version history
- [Features Guide](../docs/FEATURES_NEW.md) - Detailed features
- [Quick Reference](../docs/QUICK_REFERENCE.md) - Common tasks

## 🐛 Known Issues
- [List any known issues in this version]
- [See Troubleshooting in README for solutions]

## 🔄 Upgrading from Previous Versions
[Any special instructions for upgrades]

---

## 📋 Example Releases

### Example 1: Major Feature Release

```markdown
# Version 2.1.0 - Automation & Scheduling

AC Infinity Controller now supports powerful automation scheduling!

## ✨ Features

### 🆕 New Features
- **Single Instance** - Only one app instance runs at a time
- **Automation Scheduler** - Schedule device actions by time or time range
- **Notification Log** - Complete history of all notifications
- **Notification Queue** - Only one notification displays at a time

### Details

#### Automation Scheduler
- Time-based triggers (e.g., `14:30:00` for 2:30 PM)
- Range-based triggers (e.g., `06:00-18:00` for 6 AM-6 PM)
- Recurrence options: once, daily, weekly, monthly
- Actions: turn on/off, set speed (0-10)
- Background execution every 60 seconds
- Persistent storage (survives app restarts)

#### Single Instance
- Prevents multiple app instances
- Brings existing window to focus if already running
- Automatic lock file management

#### Notification System
- All notifications logged with timestamps
- Automatic history tracking
- View log in Settings → Notification Log

### 🐛 Bug Fixes
- Fixed multiple instance conflicts
- Fixed notification stacking
- Fixed scheduler data persistence

## 📥 Installation

**Download Executable:** `AC_Infinity_Controller.exe` below

**Or Python:**
```bash
pip install -r requirements.txt
python simple_gui_enhanced.py
```

## 📚 Quick Start

### Create Your First Automation

1. **Settings** → **Automation Scheduler**
2. Click **➕ Add Action**
3. Fill in:
   - **Description:** "Turn off lights at 8 PM"
   - **Device:** Select your controller
   - **Port:** 3
   - **Action:** turn_off
   - **Trigger:** 20:00:00
   - **Frequency:** daily
4. Click **Save Action**

### Example Automations

**Turn off lights at 8 PM (daily):**
- Description: Turn off lights
- Device: Main Controller
- Port: 3
- Action: turn_off
- Trigger: 20:00:00
- Frequency: daily

**Run ventilation 6 AM - 6 PM (daily):**
- Description: Daytime ventilation
- Device: Ventilation Box
- Port: 1
- Action: set_speed (speed: 7)
- Trigger: 06:00-18:00
- Frequency: daily

**Weekly deep clean (Monday 10 AM):**
- Description: Weekly deep ventilation
- Device: Main Controller
- Port: 2
- Action: turn_on
- Trigger: 10:00:00
- Frequency: weekly

## 📖 Documentation
- [README](../README.md)
- [CHANGELOG](../CHANGELOG.md)
- [Features Guide](../docs/FEATURES_NEW.md)
- [Quick Reference](../docs/QUICK_REFERENCE.md)

## ⚠️ Known Issues
- Scheduler only runs while app is open (alternative solutions in README)
- Notification log may grow large over time (clear periodically)

## 🔗 Links
- [Report Issues](../../issues)
- [Feature Requests](../../discussions)
- [Contributing Guide](../CONTRIBUTING.md)

---

**Thanks for using AC Infinity Controller!** ❤️
```

### Example 2: Bug Fix Release

```markdown
# Version 2.0.5 - Bug Fixes

This release fixes critical issues in device control and charting.

## 🐛 Bug Fixes
- Fixed #145: Charts not updating after device change
- Fixed #142: Speed control not responding to input
- Fixed #141: Theme colors not persisting on restart
- Fixed #139: Device list scrolling with many devices

## 🔄 Improvements
- Improved performance when loading 50+ devices
- Better error handling for network timeouts
- Faster chart rendering with large datasets

## 📥 Download
**Get the latest:** `AC_Infinity_Controller.exe` below

## 📖 Documentation
- [README](../README.md)
- [CHANGELOG](../CHANGELOG.md)

No new features in this release - focus on stability and performance.

---

**Upgrade recommended for all users experiencing the above issues.**
```

### Example 3: Beta/Pre-release

```markdown
# Version 2.2.0-beta.1 - Web Dashboard Preview

⚠️ **BETA VERSION** - Not recommended for production use

This is a pre-release version featuring the new web dashboard. Please report any bugs!

## 🆕 New in Beta
- Web dashboard accessible at `http://localhost:8080`
- Remote device control from browser
- Live charts in web interface
- Mobile-friendly responsive design

## ⚠️ Known Issues in Beta
- Web dashboard may timeout after 1 hour
- CORS errors on some network configurations
- Performance impact when polling many devices

## 🔧 How to Test

1. Download and install this beta version
2. Launch the app and enable web dashboard in Settings
3. Open http://localhost:8080 in your browser
4. Test features and report issues

## 📝 Feedback
[Please report issues here](../../issues/new) with:
- Device type and count
- Browser used
- Error messages
- Network setup (if relevant)

## 📖 Documentation
- [README](../README.md)
- [CONTRIBUTING](../CONTRIBUTING.md)

---

**Thanks for testing! Your feedback helps make AC Infinity Controller better.** 🙏
```

## 🎨 Release Best Practices

### DO ✅
- Use clear, descriptive version numbers (v2.1.0)
- Highlight major new features
- List bug fixes with issue numbers
- Include installation instructions
- Attach compiled .exe for end users
- Link to documentation
- Provide upgrade instructions
- Thank contributors

### DON'T ❌
- Use vague version numbers (v2 or latest)
- Include unfinished features
- Make very long release notes (keep under 500 words)
- Remove old releases (keep history)
- Forget to update CHANGELOG.md
- Commit breaking changes without major version bump
- Forget to test before releasing

## 📅 Release Cadence

**Recommended Schedule:**
- **Patch releases (v2.1.z)**: As needed for bug fixes
- **Minor releases (v2.y.0)**: Monthly for new features
- **Major releases (vx.0.0)**: Quarterly or as needed

## ✅ Pre-Release Checklist

Before creating a release:

- [ ] All code is committed and pushed
- [ ] CHANGELOG.md is updated with new version
- [ ] Version numbers are consistent
- [ ] Code is tested thoroughly
- [ ] README is up to date
- [ ] Documentation is complete
- [ ] Executable (.exe) is built and tested
- [ ] Release notes are written
- [ ] No sensitive data is included

## 🚀 Release Automation (Future)

To automate releases, consider:
- GitHub Actions to build .exe automatically
- Auto-generate release notes from commits
- Automated testing before release
- Automatic changelog updates

See `.github/workflows/` examples online.

---

## 📞 Support

Questions about releases?
- Check [GITHUB_SETUP.md](GITHUB_SETUP.md)
- See [GitHub Releases Documentation](https://docs.github.com/en/repositories/releasing-projects-on-github)

---

**Questions? Check GITHUB_SETUP.md for complete instructions!**

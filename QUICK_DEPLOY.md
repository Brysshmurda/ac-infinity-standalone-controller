# 🚀 5-Minute GitHub Deployment Guide

**TLDR:** Create repo → Push code → Create release

---

## ⚡ The 3-Step Process

### STEP 1️⃣: Create Repository on GitHub (2 min)

Go to **[github.com/new](https://github.com/new)**

```
Fill in:
  Repository name: AC-Infinity-Controller
  Description: Unofficial Python client for AC Infinity with automation
  Visibility: Public
  
SKIP: "Initialize this repository with:"
  ☐ README (you have one)
  ☐ .gitignore (you have one)
  ☐ License (you have one)

Click: "Create repository"
```

---

### STEP 2️⃣: Push Your Code (2 min)

Open **PowerShell** in your project folder:

```powershell
C:\Users\brys\Desktop\AC Infinity Controller>
```

Copy & paste these commands:

```powershell
git init

git remote add origin https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git

git add .

git commit -m "Initial commit: AC Infinity Controller v2.1.0

- Single instance enforcement
- Notification system with logging
- Automation scheduler
- Device control and monitoring"

git branch -M main

git push -u origin main
```

**↳ GitHub may ask you to login - follow the browser prompt**

---

### STEP 3️⃣: Create Release (1 min)

Go to your GitHub repository → **Releases** (right side)

Click: **"Create a new release"**

```
Tag version:        v2.1.0
Release title:      Version 2.1.0 - Major Release

Description:        [COPY FROM BELOW]
```

### Description Template

```markdown
## ✨ What's New

### 🆕 Major Features
- **Single Instance** - Only one app window runs at a time
- **Automation Scheduler** - Schedule device actions by time or time range
- **Notification Log** - Complete history of all notifications
- **Notification Queue** - Only one notification displays at a time

### 📋 Features
- Time-based triggers (e.g., 14:30:00)
- Range-based triggers (e.g., 06:00-18:00)
- Recurrence: once, daily, weekly, monthly
- Actions: turn on/off, set speed 0-10
- Background execution (checks every 60 seconds)
- Persistent storage (survives app restarts)

### 🔧 Installation

**For Windows Users (Easiest):**
Download `AC_Infinity_Controller.exe` below - no Python needed!

**For Python Developers:**
```bash
git clone https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git
pip install -r requirements.txt
python simple_gui_enhanced.py
```

### 📚 Documentation
- [README](../../README.md) - Full docs
- [Features](../../docs/FEATURES_NEW.md) - Detailed guide
- [Quick Reference](../../docs/QUICK_REFERENCE.md) - Common tasks
- [Changelog](../../CHANGELOG.md) - All versions

### 📝 What Changed
- New files: instance_manager.py, notification_manager.py, scheduler.py
- Updated: simple_gui_enhanced.py with integrated systems
- New UI: Settings menu with Notification Log and Automation Scheduler

### ⚠️ Known Issues
- Scheduler only runs while app is open
  - Solution: Use Windows Task Scheduler for 24/7 automation
  - See README Troubleshooting for details

---
v2.1.0 | January 15, 2024
```

Click: **"Publish release"**

---

## ✅ DONE! 

Your project is now on GitHub! 🎉

### What happens next?

1. **Users can find your project** - Search GitHub for "AC Infinity Controller"
2. **Users can download the code** - Clone your repository
3. **Users can report issues** - Issues tab appears automatically
4. **Users can see your code** - All files are visible
5. **Users can use the app** - Run the .exe you provided

---

## 📝 For Future Updates

### To update your code:

```powershell
git add .
git commit -m "Feature: description of change"
git push origin main
```

### To release a new version:

1. Update [CHANGELOG.md](CHANGELOG.md)
2. Push the change
3. Create new release with tag `v2.2.0`

---

## 📞 Need Help?

- Full details in: [GITHUB_SETUP.md](GITHUB_SETUP.md)
- Release examples in: [RELEASE_TEMPLATE.md](RELEASE_TEMPLATE.md)
- Setup checklist in: [GITHUB_READY.md](GITHUB_READY.md)

---

## 🎯 Replace These!

Before pushing, replace in files:
- `YOUR_USERNAME` → Your GitHub username
- `[Your Name/Organization]` in LICENSE → Your name/org

---

**Questions?** See [GITHUB_SETUP.md](GITHUB_SETUP.md) for complete walkthrough!

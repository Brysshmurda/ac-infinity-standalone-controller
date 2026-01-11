# GitHub Setup & Release Guide

This guide walks you through uploading AC Infinity Controller to GitHub and managing releases.

## 📋 Prerequisites

1. **GitHub Account** - Create at [github.com](https://github.com) if you don't have one
2. **Git Installed** - Download from [git-scm.com](https://git-scm.com)
3. **Repository Files** - You already have them!

## 🚀 Initial Setup (One Time)

### Step 1: Create Repository on GitHub

1. Go to [github.com/new](https://github.com/new)
2. Fill in:
   - **Repository name:** `AC-Infinity-Controller`
   - **Description:** `Unofficial Python client for AC Infinity cloud-connected devices with automation and scheduling`
   - **Visibility:** Choose based on preference:
     - Public: Anyone can see and use
     - Private: Only you can access
3. **DO NOT** initialize with README (you already have one)
4. Click **"Create repository"**

### Step 2: Initialize Local Repository

Open PowerShell in your project folder and run:

```powershell
# Initialize git repository
git init

# Add GitHub as remote (replace YOUR_USERNAME)
git remote add origin https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git

# Verify setup
git remote -v
```

Expected output:
```
origin  https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git (fetch)
origin  https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git (push)
```

### Step 3: Initial Commit and Push

```powershell
# Stage all files
git add .

# Commit
git commit -m "Initial commit: AC Infinity Controller v2.1.0

- Single instance enforcement
- Notification system with logging
- Automation scheduler
- Device control and monitoring"

# Push to GitHub (first time requires authentication)
git branch -M main
git push -u origin main
```

**Note:** GitHub may open a browser for authentication on first push.

---

## 📝 Making Changes & Pushing Updates

### Workflow for Updates

```powershell
# 1. Make your changes in the code

# 2. Check what changed
git status

# 3. Stage your changes
git add .
# Or specific file: git add simple_gui_enhanced.py

# 4. Commit with meaningful message
git commit -m "Add: Feature description

- Change 1
- Change 2
- Fixes issue #123 (if applicable)"

# 5. Push to GitHub
git push origin main
```

### Commit Message Format

```
[Type]: Brief description (50 chars max)

Optional detailed explanation.
- Bullet point 1
- Bullet point 2

Fixes #123  (if closing an issue)
```

**Types:**
- `Add:` - New feature
- `Fix:` - Bug fix
- `Update:` - Change to existing feature
- `Refactor:` - Code improvement
- `Docs:` - Documentation
- `Test:` - Testing changes

---

## 🏷️ Creating Releases

### What to Release

You should create a release when:
- New version is ready for users
- New features are complete
- Bug fixes are merged
- Documentation is updated

### How to Create a Release

#### Method 1: GitHub Web Interface (Easiest)

1. Go to your repository on GitHub
2. Click **"Releases"** on the right side
3. Click **"Create a new release"**
4. Fill in:
   - **Tag version:** `v2.1.0` (must start with `v`)
   - **Release title:** `Version 2.1.0 - Major Release`
   - **Description:** (see template below)
5. **If you have .exe file:**
   - Drag and drop executable in "Attach binaries" section
6. Click **"Publish release"**

#### Method 2: Command Line

```powershell
# Create a tag for the release
git tag -a v2.1.0 -m "Version 2.1.0 - Major Release"

# Push the tag to GitHub
git push origin v2.1.0

# Then go to GitHub to create release from the tag
```

### Release Description Template

```markdown
## ✨ What's New in v2.1.0

### Major Features
- Single instance enforcement - Only one app instance runs at a time
- Notification system - All alerts logged with timestamps
- Automation scheduler - Schedule device actions by time or time ranges

### Features
- Time-based triggers (14:30:00)
- Range-based triggers (06:00-18:00)
- Multiple recurrence: once, daily, weekly, monthly
- Device automation: turn on/off, set speed

### Bug Fixes
- Fixed multiple instance conflicts
- Fixed notification stack-up
- Fixed scheduler data loss

### Installation

**For Users (Easiest):**
Download `AC_Infinity_Controller.exe` below and run it.

**For Python Developers:**
```
git clone https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git
cd AC-Infinity-Controller
pip install -r requirements.txt
python simple_gui_enhanced.py
```

### Documentation
- [README](README.md) - Full documentation
- [CHANGELOG](CHANGELOG.md) - Version history
- [Features Guide](docs/FEATURES_NEW.md) - Detailed feature docs
- [Quick Reference](docs/QUICK_REFERENCE.md) - Common tasks

### Known Issues
- Scheduler only works while app is running
- See [Troubleshooting](README.md#-troubleshooting) for solutions

---

[Previous Releases](../../releases)
```

---

## 📦 Creating Executable Release

To let users download a ready-to-run `.exe` file:

### Build Executable with PyInstaller

1. **Install PyInstaller:**
   ```powershell
   pip install pyinstaller
   ```

2. **Build the executable:**
   ```powershell
   pyinstaller --onefile --windowed --name "AC Infinity Controller" simple_gui_enhanced.py
   ```

   This creates: `dist\AC Infinity Controller.exe`

3. **Test the executable:**
   - Run the .exe from the `dist` folder
   - Verify all features work
   - Check it's a manageable file size (~50-100 MB)

4. **Attach to GitHub Release:**
   - Go to the release you created
   - Click **"Edit"**
   - Drag `.exe` file into the attachment area
   - Update release notes if needed
   - Click **"Update release"**

### Continuous Release Process

For each new version:

1. Update version in code (if you have a version constant)
2. Update [CHANGELOG.md](../CHANGELOG.md) with changes
3. Commit: `git commit -m "Bump version to v2.2.0"`
4. Tag: `git tag v2.2.0`
5. Push: `git push origin main && git push origin v2.2.0`
6. Create release on GitHub with .exe file

---

## 🔄 Branch Workflow (Optional)

For more organized development:

```powershell
# Create feature branch
git checkout -b feature/my-feature

# Make changes
# ...

# Commit to feature branch
git commit -m "Add: my feature"
git push origin feature/my-feature

# Go to GitHub and create Pull Request
# After review, merge to main

# Switch back to main
git checkout main
git pull origin main

# Delete feature branch
git branch -d feature/my-feature
git push origin --delete feature/my-feature
```

---

## 📊 Repository Settings

### GitHub Pages (Optional - for documentation website)

1. Go to repository **Settings**
2. Scroll to **"Pages"**
3. Under **"Source":**
   - Select branch: `main`
   - Select folder: `docs`
   - Click **"Save"**

This hosts your documentation at: `https://your-username.github.io/AC-Infinity-Controller`

### Releases & Prerelease

Make sure releases are set as **"Latest release"** or **"Pre-release"** appropriately:
- Major releases: "Latest release"
- Beta versions: Mark as "Pre-release"

---

## 👥 Accepting Contributions

To allow others to contribute:

1. Go to **Settings** → **Collaborators** → **Add people**
2. Or let them fork and submit Pull Requests

For Pull Requests:
1. They fork your repository
2. Make changes in their fork
3. Submit Pull Request to your `main` branch
4. Review code and merge

See [CONTRIBUTING.md](../CONTRIBUTING.md) for contribution guidelines.

---

## 📈 Tracking Issues & PRs

### Creating Issues
Users can report bugs at: `GitHub.com/YOUR_USERNAME/AC-Infinity-Controller/issues`

### Managing Issues
Use labels to organize:
- `bug` - Something is broken
- `feature` - New feature request
- `enhancement` - Improve existing feature
- `documentation` - Docs need updating
- `help wanted` - Need community help

---

## 🔐 Credentials & Sensitive Data

⚠️ **IMPORTANT:** Never commit:
- API keys or credentials
- Config files with personal data
- Password files
- OAuth tokens
- Database connection strings

These are already in `.gitignore`:
- `ac_infinity_config.json` - Contains your login
- `notification_log.json` - Contains user data
- `schedules.json` - Contains automation data

If you accidentally commit sensitive data:
1. Delete from repository: `git rm --cached filename`
2. Update `.gitignore`
3. Commit and push
4. Optionally use `git filter-branch` to remove from history

---

## 🆘 Troubleshooting

### "fatal: not a git repository"
```powershell
git init
git remote add origin https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git
```

### Authentication fails
- Use personal access token instead of password
- Generate at: GitHub → Settings → Developer settings → Personal access tokens

### Wrong remote URL
```powershell
# Check current remote
git remote -v

# Fix it
git remote set-url origin https://github.com/YOUR_USERNAME/AC-Infinity-Controller.git
```

### Want to start over
```powershell
# Remove .git folder
Remove-Item .git -Recurse -Force

# Reinitialize
git init
git remote add origin https://...
git add .
git commit -m "Initial commit"
git push -u origin main
```

---

## 📚 Additional Resources

- [GitHub Guides](https://guides.github.com/)
- [Git Documentation](https://git-scm.com/doc)
- [GitHub Releases Documentation](https://docs.github.com/en/repositories/releasing-projects-on-github)
- [Semantic Versioning](https://semver.org/)
- [Keep a Changelog](https://keepachangelog.com/)

---

## Next Steps

1. ✅ Create GitHub account (if needed)
2. ✅ Install Git
3. ✅ Create repository on GitHub
4. ✅ Run local setup (`git init`, `git remote add origin ...`)
5. ✅ Push initial commit
6. ✅ Create first release with version tag
7. ✅ (Optional) Build and attach .exe file
8. ✅ Share repository link with users

---

**You're all set! Your project is now on GitHub.** 🎉

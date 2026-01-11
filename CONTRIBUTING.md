# Contributing to AC Infinity Controller

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing to the project.

## 📋 Code of Conduct

Be respectful and professional in all interactions. We welcome contributions from everyone regardless of experience level.

## 🐛 Reporting Bugs

### Before Submitting a Bug Report
- Check existing [issues](https://github.com/yourusername/AC-Infinity-Controller/issues) to avoid duplicates
- Verify the bug exists in the latest version
- Collect relevant information (OS, Python version, error messages)

### Submitting a Bug Report
Include:
1. **Title** - Clear, descriptive summary
2. **Steps to Reproduce** - Exact steps to trigger the issue
3. **Expected Behavior** - What should happen
4. **Actual Behavior** - What actually happens
5. **Environment** - Windows version, Python version, app version
6. **Screenshots** - If applicable
7. **Error Log** - From Settings → "Open Log Viewer"

**Template:**
```
## Bug Description
[Your description]

## Steps to Reproduce
1. [First step]
2. [Second step]
3. [etc]

## Expected Behavior
[What should happen]

## Actual Behavior
[What happens]

## Environment
- OS: Windows 10/11
- Python: 3.x.x
- App Version: 2.1.0

## Screenshots
[Attach if relevant]
```

## ✨ Suggesting Enhancements

### Before Suggesting
- Check existing [issues](https://github.com/yourusername/AC-Infinity-Controller/issues)
- Verify feature isn't already planned in [Roadmap](README.md#-roadmap)
- Consider if it aligns with project scope

### Submitting a Suggestion
Include:
1. **Title** - Clear description of feature
2. **Use Case** - Why this feature is needed
3. **Proposed Solution** - How it should work
4. **Alternatives** - Other approaches considered

**Template:**
```
## Feature Request
[Your feature description]

## Use Case
[Why you need this]

## Proposed Solution
[How it should work]

## Alternatives Considered
[Other approaches]

## Additional Context
[Screenshots, examples, etc]
```

## 🔧 Contributing Code

### Development Setup

1. **Fork the repository** on GitHub
2. **Clone your fork:**
   ```bash
   git clone https://github.com/yourusername/AC-Infinity-Controller.git
   cd AC-Infinity-Controller
   ```

3. **Create a feature branch:**
   ```bash
   git checkout -b feature/your-feature-name
   ```
   
   Use branch naming:
   - `feature/` - New features
   - `bugfix/` - Bug fixes
   - `docs/` - Documentation updates
   - `refactor/` - Code improvements

4. **Create virtual environment:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

5. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt
   ```

### Making Changes

1. **Follow Python Style Guide** (PEP 8)
2. **Add docstrings** to new functions/classes
3. **Add type hints** where possible
4. **Keep commits atomic** - one logical change per commit
5. **Write clear commit messages:**
   ```
   [Type]: Brief description
   
   Optional detailed explanation
   
   Fixes #123  (if fixing an issue)
   ```
   
   Types: `Add:`, `Fix:`, `Refactor:`, `Docs:`, `Test:`

### Testing Your Changes

1. **Test thoroughly** before submitting
2. **Test on Windows 10/11** if possible
3. **Test with Python 3.7+**
4. **Run existing features** to ensure nothing breaks
5. **Test edge cases** (missing devices, network errors, etc.)

### Before Submitting

- [ ] Code follows PEP 8 style guide
- [ ] All docstrings are present
- [ ] Type hints are added where applicable
- [ ] Changes are tested on Windows
- [ ] Python 3.7+ compatibility verified
- [ ] No breaking changes (or justified)
- [ ] Commit messages are clear
- [ ] Comments explain complex logic

### Submitting a Pull Request

1. **Push to your fork:**
   ```bash
   git push origin feature/your-feature-name
   ```

2. **Create Pull Request on GitHub** with:
   - Clear title describing changes
   - Description of what changed and why
   - Reference to related issues: `Fixes #123`
   - Checklist of testing performed

3. **PR Title Format:**
   ```
   [Type] Brief description
   
   - What changed
   - Why it changed
   - Testing performed
   
   Fixes #123
   ```

4. **Types:** Feature, Bugfix, Improvement, Docs, Refactor

5. **Be responsive** to feedback and requests
6. **Keep PR focused** - one feature per PR
7. **Request review** from maintainers

## 📝 Documentation

### Documentation Guidelines

1. **Keep docs up to date** with code changes
2. **Document new features** in [FEATURES_NEW.md](docs/FEATURES_NEW.md)
3. **Update [CHANGELOG.md](CHANGELOG.md)** with your changes
4. **Include code comments** for complex logic
5. **Add docstrings** to all functions/classes

### Documentation Format

```python
def my_function(param1: str, param2: int) -> bool:
    """
    Brief description of what function does.
    
    Longer description explaining the function in detail.
    
    Args:
        param1 (str): Description of param1
        param2 (int): Description of param2
    
    Returns:
        bool: Description of return value
    
    Example:
        >>> my_function("test", 42)
        True
    """
    pass
```

## 🎯 Project Structure

```
AC Infinity Controller/
├── simple_gui_enhanced.py    # Main GUI application
├── device_manager.py         # Device communication
├── instance_manager.py       # Single instance enforcement
├── notification_manager.py   # Notification logging
├── scheduler.py              # Automation scheduler
├── docs/                     # Documentation
│   ├── FEATURES_NEW.md
│   └── QUICK_REFERENCE.md
├── requirements.txt          # Dependencies
├── LICENSE                   # MIT License
├── README.md                 # Main documentation
├── CHANGELOG.md              # Version history
└── CONTRIBUTING.md           # This file
```

## 🔍 Code Review Process

1. **Automated checks** run on your PR
2. **Maintainer reviews** for:
   - Code quality
   - Testing coverage
   - Documentation completeness
   - Alignment with project goals
3. **Feedback provided** in PR comments
4. **Changes requested** if needed
5. **Approval and merge** when ready

## 📦 Release Process

1. Create release branch from `main`
2. Update [CHANGELOG.md](CHANGELOG.md)
3. Update version in source code
4. Create GitHub release with:
   - Version tag (v2.1.0)
   - Changelog entry
   - Executable (.exe) attachment
5. Announce in discussions

## 💬 Getting Help

- **Questions:** Open a [Discussion](https://github.com/yourusername/AC-Infinity-Controller/discussions)
- **Issues:** Report bugs [here](https://github.com/yourusername/AC-Infinity-Controller/issues)
- **Documentation:** Check [docs/](docs/) folder
- **Code:** Review existing code for patterns

## 📚 Resources

- [Python Style Guide (PEP 8)](https://www.python.org/dev/peps/pep-0008/)
- [Git Documentation](https://git-scm.com/doc)
- [GitHub Guides](https://guides.github.com/)
- [Markdown Guide](https://www.markdownguide.org/)

## ✅ Contributor Recognition

We appreciate all contributions! Contributors will be:
- Credited in [CHANGELOG.md](CHANGELOG.md)
- Listed in [README.md](README.md#-acknowledgments)
- Recognized in GitHub contributors page

---

**Thank you for helping make AC Infinity Controller better! 🎉**

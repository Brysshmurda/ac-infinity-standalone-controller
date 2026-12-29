"""Decode cloud port settings without creating desktop scheduler actions."""

MODES = {1: "Manual off", 2: "Manual on", 3: "Auto", 4: "Timer on",
         5: "Timer off", 6: "Cycle", 7: "Schedule", 8: "VPD"}


def number(value):
    try:
        return int(str(value))
    except ValueError:
        return None


def clock_time(value):
    minutes = number(value)
    if minutes is None or not 0 <= minutes < 1440:
        return None
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def window(start, end):
    start, end = clock_time(start), clock_time(end)
    if not start or not end:
        return ""
    return f"{start} – {end}" + (" (+1 day)" if start > end else "")


def schedule(settings):
    return window(settings.get("schedStartTime"), settings.get("schedEndtTime"))


def triggers(settings):
    values = []
    for flag, field, title, unit in (
        ("activeHt", "devHtf", "High temp", "°F"),
        ("activeLt", "devLtf", "Low temp", "°F"),
        ("activeHh", "devHh", "High RH", "%"),
        ("activeLh", "devLh", "Low RH", "%"),
        ("targetTSwitch", "targetTempF", "Target temp", "°F"),
        ("targetHumiSwitch", "targetHumi", "Target RH", "%"),
    ):
        if str(settings.get(flag)) in ("1", "True"):
            value = number(settings.get(field))
            values.append(f"{title} {value}{unit}" if value is not None else f"{title} enabled")
    return ", ".join(values)


def vpd_triggers(settings):
    return ", ".join(label for key, label in (
        ("activeHtVpd", "High VPD"), ("activeLtVpd", "Low VPD"),
        ("targetVpdSwitch", "Target VPD")) if str(settings.get(key)) in ("1", "True"))


def advanced(settings):
    return str(settings.get("isOpenAutomation")) in ("1", "True")


def mode_label(settings):
    if advanced(settings):
        return "Advanced"
    return MODES.get(number(settings.get("atType")), "Unknown")


def summary(settings):
    if advanced(settings):
        return "App automation"
    mode = number(settings.get("atType"))
    if mode == 7:
        return schedule(settings) or "Schedule unavailable"
    if mode == 3:
        return triggers(settings) or "No triggers reported"
    if mode == 8:
        return vpd_triggers(settings) or "VPD control"
    if mode == 6:
        return f"On {settings.get('activeCycleOn', '?')}s / off {settings.get('activeCycleOff', '?')}s"
    if mode in (4, 5):
        key = "acitveTimerOn" if mode == 4 else "acitveTimerOff"
        return f"Timer {settings.get(key, '?')}s"
    if mode in (1, 2):
        if triggers(settings):
            return "Inactive · " + triggers(settings)
        if schedule(settings):
            return "Inactive · " + schedule(settings)
        return "Manual control"
    return "Settings unavailable"


def group_rules(groups, port):
    if groups is None:
        return ["Advanced rules unavailable"]
    rules = []
    for group in groups:
        mask = number(group.get("grouptDevType"))
        if not mask or mask < 0 or not mask & (1 << (port-1)):
            continue
        state = {1: "Enabled", 0: "Disabled"}.get(number(group.get("isOn")), "Unknown")
        times = window(group.get("beginTime"), group.get("endTime"))
        if number(group.get("onTimeSwitch")) == 1:
            times = "Continuous"
        name = group.get("advName") or "Advanced rule"
        rules.append(f"{name} · {state} · {times or 'Window unavailable'}")
    return rules


def mode_block(settings, target):
    """Return the reason a switch cannot safely use the existing configuration."""
    if target not in (1, 2, 3, 7):
        return "Unsupported mode."
    if str(settings.get("isOpenAutomation")) not in ("0", "False"):
        return "Check advanced automation in the mobile app before switching."
    if number(settings.get("atType")) not in MODES:
        return "Current mode unavailable."
    for key in ("onSpead", "offSpead"):
        if number(settings.get(key)) not in range(11):
            return "Saved levels unavailable."
    if target == 7 and not schedule(settings):
        return "No saved schedule."
    if target == 3 and not triggers(settings):
        return "Configure Auto triggers in the mobile app first."
    return ""


def mode_signature(settings):
    """Values which must still match what the user reviewed."""
    return (mode_label(settings), settings.get("onSpead"), settings.get("offSpead"),
            schedule(settings), triggers(settings), vpd_triggers(settings))

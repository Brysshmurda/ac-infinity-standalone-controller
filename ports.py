"""Translate controller inventory into stable device and port choices."""


def device_choices(devices):
    # Names need not be unique. Keep the identity attached to the menu entry
    # even when a background refresh returns a different device ordering.
    return {f"{i}. {d.get('devName') or 'Controller'}": d["devId"]
            for i, d in enumerate(devices, 1) if d.get("devId")}


def _number(value):
    try:
        number = int(str(value))
    except ValueError:
        return None
    return number if 1 <= number <= 8 else None


def inventory(device):
    ports = (device.get("deviceInfo") or {}).get("ports") or []
    result = {}
    for entry in ports:
        if isinstance(entry, dict):
            number = _number(entry.get("port"))
            if number:
                result[number] = entry
    return result


def port_numbers(device):
    """Use the advertised capacity plus any explicitly reported higher ports."""
    count = _number(device.get("devPortCount")) or 0
    return sorted(set(range(1, count + 1)).union(inventory(device)))


def online_ports(device):
    return {number: entry for number, entry in sorted(inventory(device).items())
            if entry.get("online") in (1, "1")}

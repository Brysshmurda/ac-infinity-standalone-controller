"""Decode AC Infinity inventory fields independently, preserving zero and unknown."""

from math import isfinite


def hundredths(value):
    if isinstance(value, bool):
        return None
    try:
        result = float(value) / 100
    except (TypeError, ValueError, OverflowError):
        return None
    return result if isfinite(result) else None


def decode_readings(info):
    """Return selected measurements, their field sources and controller values."""
    if not isinstance(info, dict):
        info = {}
    probe = {}
    sensors = info.get("sensors")
    if isinstance(sensors, list):
        for sensor in sensors:
            if isinstance(sensor, dict):
                value = hundredths(sensor.get("sensorData"))
                if value is not None:
                    probe[str(sensor.get("sensorType"))] = value

    controller = {
        "temperature_f": hundredths(info.get("temperatureF")),
        "humidity": hundredths(info.get("humidity")),
        "vpd": hundredths(info.get("vpdnums")),
    }
    celsius = hundredths(info.get("temperature"))
    if controller["temperature_f"] is None and celsius is not None:
        controller["temperature_f"] = celsius * 1.8 + 32

    values, sources = {}, {}
    for name, kind in (("temperature_f", "0"), ("humidity", "2"), ("vpd", "3")):
        values[name] = probe.get(kind, controller[name])
        if values[name] is None:
            sources[name] = "unavailable"
        else:
            sources[name] = "probe" if kind in probe else "controller"

    temp = values["temperature_f"]
    values["temperature_c"] = (temp - 32) * (5 / 9) if temp is not None else None
    used = set(sources.values()) - {"unavailable"}
    values["sensor_location"] = "mixed" if len(used) > 1 else next(iter(used), "unavailable")
    values["sources"] = sources
    values["controller"] = controller
    values["online"] = info.get("online") in (1, "1")
    return values

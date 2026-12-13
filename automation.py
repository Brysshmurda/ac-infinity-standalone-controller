"""Dispatch authenticated controller commands without depending on Tk."""

from queue import SimpleQueue


class Automation:
    def __init__(self, controller, devices):
        self.controller = controller
        self.device_ids = {str(device["devId"]) for device in devices if device.get("devId")}
        self.events = SimpleQueue()

    def __call__(self, action):
        device, port = action.device_id, action.port
        if str(device) not in self.device_ids:
            # Schedules may belong to another signed-in account.
            return False
        try:
            action.validate()
            if action.action_type == "turn_on":
                self.controller.turn_on_port(device, port)
                status = "turned ON"
            elif action.action_type == "turn_off":
                self.controller.turn_off_port(device, port)
                status = "turned OFF"
            else:
                self.controller.set_speed_gradual(device, port, action.action_value)
                status = f"speed set to {action.action_value}"
        except Exception as exc:
            self.events.put(("Scheduled Action Error", f"Port {port}: {exc}", "error"))
            raise
        self.events.put(("Scheduled Action", f"Port {port} {status}", "info"))

"""Dispatch authenticated controller commands without depending on Tk."""

from queue import SimpleQueue

from ports import port_numbers


class Automation:
    def __init__(self, controller, devices):
        self.controller = controller
        self.events = SimpleQueue()
        self.update_devices(devices)

    def update_devices(self, devices):
        self.ports = {str(d["devId"]): port_numbers(d) for d in devices if d.get("devId")}

    def __call__(self, action):
        device, port = action.device_id, action.port
        ports = self.ports.get(str(device))
        if ports is None:
            # Schedules may belong to another signed-in account.
            return False
        action.validate()
        if port not in ports:
            self.events.put(("Schedule skipped", f"Port {port} not in controller inventory.", "error"))
            return False
        target = {"turn_on": 10, "turn_off": 0}.get(action.action_type, action.action_value)
        # A timeout can occur after a successful write. Reconcile before any retry.
        if action.attempts > 1 and self.controller.target_reached(device, port, target):
            status = f"already at speed {target}"
        elif action.action_type == "turn_on":
            self.controller.turn_on_port(device, port)
            status = "turned ON"
        elif action.action_type == "turn_off":
            self.controller.turn_off_port(device, port)
            status = "turned OFF"
        else:
            self.controller.set_speed_gradual(device, port, target)
            status = f"speed set to {target}"
        self.events.put(("Scheduled Action", f"Port {port} {status}", "info"))

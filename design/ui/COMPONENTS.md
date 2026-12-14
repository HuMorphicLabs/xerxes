# Xerxes Studio Component Specifications

- `TopStatusBar`: Displays brand, active profile, backend selector, WS status, latency, robot state pill, theme toggle, Arm/Disarm control, and persistent `STOP` button.
- `SidebarNav`: Renders the 12 domain sections with Lucide icons, active indicator, and keyboard focus support.
- `JointInspectorPanel`: Shows selected joint telemetry fields (`commanded_deg`, `measured_deg`, `estimated_deg`, `feedback_available`, `limits_deg`, `servo_channel`, `calibrated`).
- `BottomTelemetryDock`: Tabbed dock for live structured logs, safety event history, and telemetry rate/IMU summary.
- `SimulatedDataBanner`: Non-dismissible amber indicator whenever `simulated === true` or `calibrated === false`.

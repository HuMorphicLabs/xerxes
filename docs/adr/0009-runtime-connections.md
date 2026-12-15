# Runtime serial connections

Studio polls GET /api/v1/devices and /api/v1/connection. Selecting and confirming the adapter sends PUT /api/v1/connection with a detected port. A null port closes the adapter and returns to OFFLINE. Desktop startup always waits for operator selection. Mock remains an explicit development fixture. This session choice never edits YAML. The backend keeps ownership of serial output, starts disarmed, and checks the existing control token. Discovery identifies ports only. No probe, motion or automatic reconnect is issued.

The runtime stages the new backend before replacing the old session. Active motion or arming blocks a switch. Calibration and motion commands must match the selected hardware mode. Physical play requests include physical=true.

A future ROS 2 bridge can subscribe to runtime telemetry and submit commands through the same arbitration layer. Physical joint feedback is unavailable with the current PWM setup. Publish commanded targets separately.

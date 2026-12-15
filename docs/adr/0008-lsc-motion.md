# LSC motion and differential neck

The runtime owns the port. Desktop requires explicit hardware permission, a configured 9600 baud serial port, verified mapping, calibrated status and explicit arming. Confirm the controller exposes LSC serial framing and its channel numbering before enabling. Software stop cancels subsequent frames. A move already buffered in the controller can finish.

The 20 direct targets are absolute servo degrees from Robot_Joint_Actuator_Configuration.xlsx. Each calibration triple is MIN, T Pose, MAX. Enter corresponding measured pulse anchors and verified channel IDs in calibration.yaml and servo_mapping.yaml. The two neck rows use signed mix coefficients [pitch, roll] in servo degrees per logical degree from neutral. Verify the linear approximation within the measured operating range. The controller rejects an entire sequence if either output exceeds travel. Full linkage geometry remains unknown.

Start the mock runtime with uv run xerxes start --profile mock. In Studio open Motion, select T-pose, add a frame, change targets and add another frame. Preview validates all targets. Arm explicitly to play. The timeline saves locally in the browser. Each frame uses one timed group move. Telemetry reports targets without assuming position feedback.

## Studio editing and calibration

Studio stores version 1 motions as offsets from each workbook T-pose. The API still accepts absolute degrees for direct targets. Webots snapshots use simulation coordinates and are preview-only. The older browser timeline can be recovered from Motion Studio.

With the runtime disarmed, Calibration saves a validated, machine-local config/lsc.local.json overlay. This file overrides channel and pulse anchors on restart. Every physical channel requires verification before arming. The bench endpoint accepts one provisional row and one explicitly confirmed pulse while whole-body motion is disarmed and idle. It checks saved channel conflicts and provisional limits. Save row persists only the selected calibration. Full playback still requires verified calibration and arming. Mechanically isolate coupled actuators for bench tests. The Guide page covers editing and playback.

# Xerxes Studio Dashboard Specification

## Five-Zone Layout

1. **Top Navigation Bar (48px fixed height)**
   - Xerxes branding & build/protocol badge.
   - Active operating profile badge (`mock`, `webots`, `desktop`, `raspberry_pi`, `remote`, `esp32`).
   - Backend selector / capability summary.
   - Connection status pill (`Connected` / `Reconnecting` / `Offline`) + RTT network latency (`ms`).
   - Robot state badge (`OFFLINE`, `CONNECTED`, `DISARMED`, `ARMED`, `EXECUTING`, `STOPPING`, `FAULT`).
   - Simulated vs Hardware indicator banner.
   - Arm / Disarm button (disabled when uncalibrated on physical profiles).
   - Persistent **STOP** control (`red`, always reachable, keyboard shortcut `Space` / `Esc` safety binding in active control mode).
   - Theme toggle (Dark / Light).

2. **Left Navigation Sidebar (220px desktop / collapsible rail on tablet)**
   - Overview
   - Joint Control
   - Motion Studio
   - Locomotion
   - Calibration
   - Sensors
   - Simulation
   - Perception
   - Intelligence
   - Diagnostics
   - Terminal
   - Settings

3. **Central Workspace**
   - Interactive 3D robot viewport (Phase 2: Three.js / React Three Fiber + URDF Loader).
   - Joint visualization & target vs measured/estimated pose comparison.
   - Motion preview, camera presets (`Front`, `Side`, `Iso`), and robot orientation widget.
   - Phase 1 shell renders live 22-DOF kinematic summary & telemetry integrity grid.

4. **Right Inspector (320px)**
   - Selected joint header (`name`, `group`, `index`, `axis`).
   - Explicit feedback breakdown:
     - `commanded_deg`
     - `measured_deg` (or `Feedback unavailable`)
     - `estimated_deg` (labeled `Simulated` when applicable)
   - Mechanical limits (`limits_deg` or `Uncalibrated`).
   - Servo channel (`servo_channel` or `Unassigned`).
   - Calibration verification badge.

5. **Bottom Workspace (220px collapsible dock)**
   - Tabs: `Telemetry Graphs`, `Live Logs`, `Event History`, `Motion Timeline` (Phase 2 keyframes/playback).

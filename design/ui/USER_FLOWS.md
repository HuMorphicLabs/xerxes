# Xerxes Studio User Flows

## 1. Startup & Telemetry Connection
1. Operator opens Xerxes Studio (`http://localhost:5173`).
2. Studio queries `GET /api/v1/status`, `GET /api/v1/capabilities`, and `GET /api/v1/joints`.
3. Studio opens native WebSocket connections to `/ws/telemetry`, `/ws/events`, and `/ws/logs`.
4. Top bar displays `DISARMED`, `MOCK (SIMULATED)`, and live WebSocket heartbeat/RTT.

## 2. Inspecting Joint Feedback Honesty
1. Operator selects any of the 22 joints (e.g., `left_knee_pitch`).
2. Right Inspector displays `Commanded: 0.00°`, `Measured: Unavailable`, `Estimated (Simulated): ...`, `Channel: Unassigned`, `Calibration: Uncalibrated`.
3. Operator can immediately distinguish synthetic estimates from physical sensor feedback.

## 3. Safety Stop Flow
1. Operator clicks persistent red **STOP** button in the top navigation bar.
2. Studio sends `POST /api/v1/safety/stop` with `{ mode: "software_stop", reason: "Studio operator stop" }`.
3. Backend transitions to `DISARMED` and broadcasts a `safety.stop` event over `/ws/events`.
4. Event History and Live Logs update immediately.

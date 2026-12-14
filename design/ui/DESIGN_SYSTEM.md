# Xerxes Studio Design System

## Visual Direction

- **Industrial Control Station**: Inspired by QGroundControl and precision robotics telemetry workstations.
- **Dark-First Surfaces**: Graphite and charcoal backgrounds (`#0D1014`, `#141920`, `#1B222C`) with crisp 1px hairlines (`#26303D`). Optional light theme supported via CSS custom properties.
- **Restrained Accent**: Technical cyan/blue (`#38BDF8` / `#0EA5E9`) for active navigation, selection, and nominal links.
- **Strict Semantic Colors**:
  - **Green (`#22C55E`)**: Verified healthy state, live connection, calibrated hardware.
  - **Amber (`#F59E0B`)**: Simulated/mock mode, uncalibrated warning, unavailable feedback.
  - **Red (`#EF4444`)**: Critical fault, `FAULT` state, `STOP` / `E-STOP` controls ONLY.
- **High Information Density**: Compact engineering panels, tabular numerals (`font-variant-numeric: tabular-nums`) for angles/latency/Hz, zero decorative clutter.
- **Performance**: 30–60 FPS viewport target; telemetry packets (20–30 Hz) update leaf stores/refs without triggering full-shell React re-renders.

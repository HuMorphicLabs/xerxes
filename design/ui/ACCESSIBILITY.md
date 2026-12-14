# Accessibility Standards

- WCAG AA contrast (`>= 4.5:1`) for all primary telemetry text in both Dark and Light themes.
- Complete keyboard navigation (`Tab`, `Shift+Tab`, `Enter`, arrow keys in joint table).
- `aria-live="polite"` on safety status updates and `aria-live="assertive"` on `FAULT` / `STOP` alerts.
- Semantic status indicators always pair color with explicit text labels (`DISARMED`, `SIMULATED`, `UNAVAILABLE`) so colorblind operators never rely on hue alone.

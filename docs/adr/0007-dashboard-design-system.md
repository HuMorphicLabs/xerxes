# ADR 0007: Xerxes Studio Design System and Separation

- **Status:** Accepted
- **Date:** 2026-12-14

## Context

Industrial robotics control interfaces require high information density, unambiguous safety indicators, strict distinction between commanded/measured/estimated/unavailable feedback, and 30–60 FPS viewport rendering without sacrificing maintainability.

## Decision

Maintain a dedicated design workspace in `design/ui/` containing design tokens (`colors.json`, `typography.json`, `spacing.json`, `themes.json`), wireframes, interaction flows, and component specs, separate from the production React + TypeScript + Vite + Tailwind CSS implementation in `apps/studio/`.

- Dark-first graphite/charcoal palette with restrained cyan/blue accents.
- Semantic status colors: green (healthy), amber (warning/simulated), red (critical fault / stop).
- High-frequency telemetry updates routed through bounded Zustand slices and non-rerendering subscriptions rather than re-rendering the full application shell per packet.

## Consequences

- Designers and engineers can iterate on tokens, flows, and specifications without coupling prototypes into production bundles.
- Production Studio preserves consistent engineering ergonomics across desktop and tablet layouts.

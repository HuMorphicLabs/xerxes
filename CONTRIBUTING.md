# Contributing to Xerxes

Thank you for contributing to **Xerxes**!

## Development Standards

1. **Architecture & Safety First**:
   - All servo/hardware access goes through the Hardware Abstraction Layer (`src/xerxes/hal/`) and Runtime Orchestrator (`src/xerxes/runtime/`).
   - The Studio frontend and CLI must only communicate with the backend runtime via REST (`/api/v1/`) and WebSocket (`/ws/*`).
   - Never assume servo IDs, pulse widths, directions, or mechanical limits when calibration has not been verified.
   - Never simulate physical hardware success on unimplemented commands.

2. **Code Quality**:
   - Python: Python 3.12+, strict `mypy` typing, `ruff` lint & format, `pytest` unit/integration tests.
   - TypeScript/React: strict `tsconfig`, `eslint`, `prettier`, `vitest`.
   - Write Architecture Decision Records under `docs/adr/` for significant cross-cutting changes.

3. **Workflow**:
   - Run `uv sync` and `pnpm install`.
   - Install pre-commit hooks with `uv run pre-commit install`.
   - Verify before committing:
     ```bash
     uv run ruff check .
     uv run mypy
     uv run pytest
     pnpm --filter xerxes-studio lint
     pnpm --filter xerxes-studio typecheck
     pnpm --filter xerxes-studio test
     pnpm --filter xerxes-studio build
     ```

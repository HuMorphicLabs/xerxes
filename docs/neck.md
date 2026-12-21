# Hybrid neck calibration

The two rod actuators share a platform. The third servo supplies local yaw. No physical workspace is verified. The wizard uses the mock runtime only and never opens a controller.

## Start

Use the repository root. Run uv sync --group dev and pnpm install --frozen-lockfile. Set XERXES_ADMIN_TOKEN privately in the runtime shell and CLI shell. On Windows PowerShell generate it with `$env:XERXES_ADMIN_TOKEN = [guid]::NewGuid().ToString()`. On Raspberry Pi OS use `export XERXES_ADMIN_TOKEN=$(openssl rand -hex 32)`. Run `uv run xerxes start --profile mock` and in a second shell `pnpm --filter xerxes-studio dev`. Stay on loopback. Use an SSH tunnel for a remote Pi.

Open Calibration → Hybrid neck. Enter the admin token if prompted. The wizard uses the same session as Cognitive Systems.

1. Supply an assembly identifier, distinct channels, models and provisional command bounds. Confirm the rods are disconnected. Starting replaces the draft and retains saved revisions.
2. Select each actuator. Simulated jogs change a command by at most 5 µs with 250 ms between steps. Angles appear in the mock HAL only after fitting. Measure independently at the endpoints and neutral. Label simulated values honestly.
3. Choose a linear or piecewise fit. Reversed directions are supported. Duplicate samples, turns and extrapolation are rejected.
4. Record horn offsets, platform pitch and roll, yaw, branch and coordinate frame. Confirm alignment without preload. Saving a revision validates the command conversion only.
5. Enter measured geometry as JSON in metres and radians. Null means unknown. Never use synthetic dimensions as hardware settings. Export before discarding a draft. Restoring or importing a revision marks it invalid until recalibration.

## Interfaces

The module lives under src/xerxes/neck. The API under /api/v1/neck uses the Studio Bearer token. GET status, calibration, geometry, actuator/{name} and history/{revision}. History compares the saved version with the draft. PUT geometry or POST calibration/{action}. Available actions are start, jog, sample, fit, neutral, geometry, validate, save, abort, import, restore and invalidate. See /docs for JSON fields. Revisions and draft are atomic JSON files in runtime/neck. Samples and fitted parameters are separate fields. Calibration updates use the existing event bus.

Run `xerxes neck status`, `xerxes neck geometry show`, `xerxes neck calibrate actuator neck_left` or `xerxes neck calibrate sample sample.json`. Other calibration actions accept the corresponding JSON request file. Set XERXES_RUNTIME_URL if the API runs on another port.

A simulated sample file can contain `{"axis":"neck_left","command":1460,"measured_deg":3,"source":"simulated"}`. This value belongs only to the test fixture. Run `uv run pytest tests/cognition/test_neck.py`. The ik and fk commands and POST kinematics/inverse or forward are synthetic sum/difference tests only. They cannot drive hardware.

## Remaining verification

Measure the shaft origins and axes, horn radii and bases, rod lengths, platform attachment points, pivot construction, passive joint limits, branch, rotation order, yaw mounting, head mass and centre of mass. Validate backlash, repeatability and dynamic limits. The wizard cannot certify a real assembly. Existing independent yaw bench testing remains separate. The coupled actuators are blocked on physical LSC writes.

Next implement real sensor adapters, measured linkage fitting, forward and inverse closure, Jacobian and workspace checks, then coordinated trajectories. For Webots, first compare the three model axes and sensor zero readings to the fixture with hardware disconnected. No Webots sensor adapter, IMU fusion, physical homing or AI neck commands are enabled. A head IMU alone does not establish relative yaw.

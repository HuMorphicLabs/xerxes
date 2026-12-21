# EBLIS

Own task history and rule-based tool selection. Accept text commands through the command API. Use only registered capabilities. Next add planner contract tests for ambiguous instructions before introducing new planners.

Use the shared lifecycle and GET /api/v1/eblis/status. Configure config/cognition/eblis.yaml and document artifacts in models/eblis/manifest.json. Run `uv run --group dev pytest tests/cognition/eblis` independently. See [integration guide](../../../../docs/cognition/README.md) for authentication and shared tests.

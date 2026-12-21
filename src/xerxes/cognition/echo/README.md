# ECHO

Own microphone discovery and transcript events. The mock transcribe tool echoes supplied text. The echo extra supports sounddevice discovery. Next add explicit capture and a licensed speech recognizer.

Use the shared lifecycle and GET /api/v1/echo/status. Configure config/cognition/echo.yaml and document artifacts in models/echo/manifest.json. Run `uv run --group dev pytest tests/cognition/echo` independently. See [integration guide](../../../../docs/cognition/README.md) for authentication and shared tests.

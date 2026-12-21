# VESPER

Own queued speech and cancellation. Mock simulates playback. The vesper extra supports pyttsx3 and a local voice. Pending messages can be removed. An active native utterance may finish. Next isolate playback for interruption.

Use the shared lifecycle and GET /api/v1/vesper/status. Configure config/cognition/vesper.yaml and document artifacts in models/vesper/manifest.json. Run `uv run --group dev pytest tests/cognition/vesper` independently. See [integration guide](../../../../docs/cognition/README.md) for authentication and shared tests.

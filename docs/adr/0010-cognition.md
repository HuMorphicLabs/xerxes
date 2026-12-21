# In-process cognitive services

Use the existing FastAPI lifespan, event bus and profile system. Typed envelopes and an allowlisted planner keep service contracts explicit. Optional packages load at the capability boundary. This avoids five deployments but shares one process and failure domain. Keep blocking providers off the event loop.

PostgreSQL owns durable vision records. Explicit disposable SQLite supports isolated tests. Store validated images in the same transaction boundary as their metadata for consistent deletion. Monitor database growth before scaling. KRATOS only reads the skill library and safety snapshot. Physical execution remains outside the cognitive interface.

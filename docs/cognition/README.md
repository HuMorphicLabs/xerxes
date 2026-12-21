# Xerxes cognitive systems

Run from the Xerxes repository root. Keep the development server local. Use fictional data only.

## Start in PowerShell

```powershell
uv sync --frozen --group dev --extra database
$env:XERXES_ODIN_DB = "memory"
$env:XERXES_ADMIN_TOKEN = [guid]::NewGuid().ToString()
$env:XERXES_ADMIN_TOKEN
uv run --no-sync xerxes start --profile mock
```

Copy the generated token privately. In another terminal run `pnpm install --frozen-lockfile` then `pnpm --filter xerxes-studio dev`. Open [Cognitive Overview](http://localhost:5173/cognition) and enter the token. The routes under /cognition are overview, odin, vision-database, echo, vesper, kratos and eblis. The existing camera lab remains at /intelligence.

Choose ODIN Database, add a fictional person, record consent, select the person, upload a test image and check samples and embeddings separately. Try **Check all cognitive systems**, **List registered people** and **Preview standing** in EBLIS. KRATOS reports timeline metadata. Use Motion Studio for animated playback.

## Persistence and access

Memory mode uses temporary SQLite and loses all rows on shutdown. For PostgreSQL, provision an empty database with pgvector available. Set XERXES_DATABASE_URL privately and remove the memory override. As a migration owner run once before starting the runtime.

```powershell
Remove-Item Env:XERXES_ODIN_DB -ErrorAction SilentlyContinue
psql "$env:XERXES_DATABASE_URL" -v ON_ERROR_STOP=1 -1 -f src/xerxes/cognition/odin/database/001_vision.sql
```

Use a separate runtime role with schema usage and table CRUD privileges. The migration adds vector and vision.persons, face_samples, face_embeddings, objects and audit_log. Back up existing databases first. Roll back by restoring a verified backup. Connection failure does not switch providers.

Cognitive requests require Bearer credentials. XERXES_VIEWER_TOKEN allows reads including private sample access, so restrict it to authorized reviewers. XERXES_ADMIN_TOKEN enables writes. Use distinct secrets. Studio keeps the credential in session storage. These shared roles do not identify individual operators. Keep the service on loopback pending per-user identity, TLS, encrypted storage and backup review. Do not share logs with tokens or personal data.

Samples require consent. Use single JPEG or PNG files up to 5 MiB, at least 96 pixels per side and at most 12 megapixels. The server re-encodes images. Contrast checks do not establish identity. Consent withdrawal removes samples and embeddings. Deactivation retains records. Delete requires confirmation. Audit retention defaults to 90 days with pruning on writes. No recognition cache exists. Keep model weights, recordings, profiles and backups outside Git.

## Interfaces

Use /docs for request schemas. All paths below share /api/v1.

- GET cognition/status, cognition/services, cognition/services/{name}, {name}/status. POST cognition/services/{name}/{action} for start, stop, restart, enable or disable.
- GET odin/database/health, odin/database/stats, odin/audit and odin/objects. POST odin/camera/{action}.
- GET or POST odin/persons. GET or PATCH odin/persons/{id}. GET odin/persons/{id}/embeddings. GET or POST odin/persons/{id}/samples using a raw image body for POST.
- GET odin/samples/{id}. POST odin/samples/{id}/regenerate. DELETE odin/{persons|samples|embeddings}/{id}?confirm=true.
- GET eblis/tools, eblis/tasks and kratos/skills. POST echo/test, vesper/test, kratos/preview and eblis/command with a text field. Events flow through /ws/events.

Run the CLI in a shell with the same token and XERXES_RUNTIME_URL if the runtime differs from http://127.0.0.1:8000. Each group supports status.

```text
xerxes cognition services
xerxes odin db status
xerxes odin db list
xerxes odin db search Example
xerxes odin db add
xerxes odin db edit UUID
xerxes odin db delete UUID
xerxes echo test
xerxes vesper test "Hello"
xerxes kratos skills
xerxes kratos preview standing
xerxes eblis tools
xerxes eblis command "Check all cognitive systems"
xerxes eblis tasks
```

## Independent development

Each team owns src/xerxes/cognition/NAME, tests/cognition/NAME, config/cognition/NAME.yaml and models/NAME/manifest.json. Core owns common schemas, events, supervisor, API, safety and HAL. Frontend owns Studio with ODIN review for vision-database. See CONTRIBUTING.md for branches and review rules. Replace example-org handles before requiring CODEOWNERS.

Set enabled to false in unused local configs or stop services in Studio. XERXES_COGNITION=0 disables the entire layer. Runtime changes last until restart. Use the service README for focused tests. Register new providers through the owning service, validate configuration, document inputs and model licensing, and test missing dependencies. Coordinate schema changes with Core. Never import another team's provider directly.

Run `uv run --no-sync pytest tests/cognition` and the full pytest suite before release. Only set XERXES_TEST_POSTGRES for a disposable pgvector instance. CI creates its own. Run Ruff, mypy and Studio lint, test and build. The optional browser smoke test uses node tests/cognition/studio.cjs with PLAYWRIGHT_CORE pointing to an installed playwright-core package and CHROME_CHANNEL=chrome. Reserve ports 8098 and 5198.

Next validate migrations and consent deletion on PostgreSQL, then test licensed local encoders against consented fixtures and measure false matches before enabling recognition.

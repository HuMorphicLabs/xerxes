# ODIN team setup

Use the Xerxes repository root. Install uv, Node.js 22 and pnpm 9 first. Use Python 3.12 or 3.13. No robot, camera or PostgreSQL server is required for the local workspace.

## Import the existing PostgreSQL members on Windows

Double-click [import-odin.bat](import-odin.bat). It uses XERXES_DATABASE_URL from the shell or .env.odin. With no URL it prompts privately for the postgres password on localhost port 5432, database XerXes. The prompt does not save the password. Run this launcher again to reconnect or configure a restricted runtime role for normal Studio use.

The importer copies xerxes.people and xerxes.face_embeddings joined with xerxes.ai_models into the vision schema of the same database in a transaction. It uses pgvector when available and JSONB arrays otherwise. Back up before migrating. Run with a trusted local user. Imported profiles stay inactive pending consent review. The report shows counts and vector verification. Reruns skip previously imported people, including deleted ones. Subsequent edits or additional photos in the original system are not synchronized. There is no writeback to the original tables. The import does not reconstruct photos from vectors.

For unattended use with a private XERXES_DATABASE_URL run uv run --extra odin python -m xerxes.cognition.odin.database.bulk --apply. Set XERXES_ODIN_DB=postgresql for the regular launcher. The older individual import instructions below apply to separate source and target connections.

## Windows

Double-click [setup-odin.bat](setup-odin.bat). This runs Xerxes directly from src, installs locked dependencies, starts ODIN in a mock robot runtime and serves Studio on loopback. Allow time for PyTorch and the first VGGFace2 download. Open [ODIN Database](http://127.0.0.1:3201/operator/cognition/vision-database) and enter the temporary token printed in the terminal. Keep it private. Stop Studio on port 3201 before starting the ODIN mock profile. The launcher selects a free API port. Use the URLs printed in the terminal. Ctrl+C stops the session. Use `setup-odin.bat --setup-only` to install without launching.

## Manual installation

```sh
uv sync --extra odin
pnpm install --frozen-lockfile
uv run --no-sync python scripts/start_odin.py
```

For backend-only development omit pnpm and use the following commands.

```sh
uv run --no-sync python scripts/start_odin.py --check
uv run --no-sync python scripts/start_odin.py --api-only
```

Check loads the configured model and tests database access. The API runs on 127.0.0.1 port 8000. The other cognitive services are disabled. Keep using --no-sync or --extra odin with uv run so optional packages stay installed.

## Optional environment

Copy .env.odin.example to .env.odin in the root. Shell values take precedence. Leave tokens unset for a random administrator token each session. Use distinct high-entropy tokens for persistent admin and viewer roles. Viewers can read private photos. Keep the server on loopback and use only authorized data. These shared roles are for local development. Use encrypted storage and restrict access to the database file and backups.

| Variable | Meaning |
| --- | --- |
| XERXES_ODIN_DB | sqlite persists locally, memory is ephemeral, postgresql uses pgvector |
| XERXES_ODIN_FILE | SQLite file, defaults to ~/.xerxes/odin.sqlite3 outside Git |
| XERXES_ODIN_ENCODER | facenet or off for database-only work |
| XERXES_DATABASE_URL | Private PostgreSQL destination connection string |
| XERXES_ADMIN_TOKEN | Optional write credential |
| XERXES_VIEWER_TOKEN | Optional read credential |
| TORCH_HOME | Optional model cache root |

FaceNet uses MTCNN with image size 160 and margin 20, InceptionResnetV1 VGGFace2 and 512 normalized values. For offline provisioning place the trusted 20180402-114759-vggface2.pt from [the model manifest](models/odin/manifest.json) under TORCH_HOME/checkpoints. The default cache is ~/.cache/torch/checkpoints. Never load arbitrary pickle files. If the encoder is unavailable, resolve the error from --check and restart. Profile editing still works without a model.

## Manage people

1. Open ODIN Database and select Add person. Fill in name, role, department, organization, email and About. Record actual consent before adding photos.
2. Choose Manage photos and upload an authorized JPEG or PNG up to 5 MiB. Use one clearly visible face. A working encoder generates an embedding automatically.
3. Use Replace image to replace a photo and its vectors. With the model off, replacement clears stale vectors. Use Regenerate for one photo or Rebuild all photo embeddings for the whole profile. The batch rolls back if any photo fails.
4. Use Embeddings to inspect or delete individual vectors. Enable recognition on reviewed profiles to include them in Search by face. Scores rank similar active profiles and do not prove identity.
5. Deactivate to exclude a member from matching. Withdrawing consent deletes photos and vectors. Confirm Delete person to remove the entire profile. Audit records remain under the retention policy.

## PostgreSQL and original ODIN import

Back up the destination first. Install pgvector on PostgreSQL. Set XERXES_DATABASE_URL in your PowerShell session for psql and set XERXES_ODIN_DB to postgresql. Use a migration owner to apply both scripts in order.

```powershell
psql "$env:XERXES_DATABASE_URL" -v ON_ERROR_STOP=1 -1 -f src/xerxes/cognition/odin/database/001_vision.sql
psql "$env:XERXES_DATABASE_URL" -v ON_ERROR_STOP=1 -1 -f src/xerxes/cognition/odin/database/002_legacy.sql
```

Use a limited CRUD role at runtime. To copy an authorized member set ODIN_SOURCE_URL in the shell to the original PostgreSQL database using a read-only role. Confirm the original ODIN model matches FaceNet VGGFace2. Replace PERSON_ID with the source ID.

```sh
uv run --no-sync --env-file .env.odin python -m xerxes.cognition.odin.database.legacy PERSON_ID --confirm-consent
```

Omit --env-file .env.odin if using shell variables only. This copies the name and normalized FaceNet vectors from xerxes.people, xerxes.ai_models and xerxes.face_embeddings. It leaves originals untouched and rejects repeat imports of the same ID. Review the inactive profile, add About and upload source photos manually. Legacy vectors have no linked photo and cannot be regenerated from vectors alone. Rebuilding photo embeddings preserves legacy vectors. Delete obsolete legacy vectors manually. Changes to Studio do not propagate to the original database.

## Verification

```sh
uv run --extra odin pytest tests/cognition/odin
pnpm --filter xerxes-studio typecheck
pnpm --filter xerxes-studio build
```

Set XERXES_TEST_POSTGRES only for a disposable test database. Never commit credentials, private photos, checkpoints or database files.

## Recheck an existing ODIN import

Run from the Xerxes root with the intended PostgreSQL connection in the local
`.env.odin`. Use only the trusted original Database directory. Back up the
database before applying changes.

```powershell
uv run --extra odin python -m xerxes.cognition.odin.database.standalone "G:\path\to\Database"
```

Review the counts. Repeat with `--apply` to commit. The default rolls back.
Each export must match exactly one existing member and its stored FaceNet
vectors. This fills empty profile fields and links missing photos only where
consent is recorded. It preserves existing edits and does not enroll new
identities. Resolve identity or vector mismatches before retrying.

## ArcFace recognition and face tracking

Keep the original FaceNet enrollment settings. ArcFace runs in parallel and
requires PostgreSQL with pgvector, the ODIN dependencies and CPU ONNX Runtime.
The local installation uses PostgreSQL 15 and pgvector 1.0.0.

1. Back up the database. For a new server, install pgvector for its PostgreSQL
   major version and run src/xerxes/cognition/odin/database/003_arcface.sql as
   the database owner. Grant the ODIN role USAGE on schema odin_arc and
   SELECT, INSERT on odin_arc.features. Retain the existing vision permissions.
2. Run `uv sync --extra odin`. Place det_500m.onnx and w600k_mbf.onnx from
   [Buffalo S](https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_s.zip)
   in `~/.xerxes/odin-models/buffalo_s/`. The runtime checks both SHA-256 hashes.
   Review [InsightFace model licensing](https://github.com/deepinsight/insightface#license)
   before deployment. The provided pretrained weights are for noncommercial research.
3. Set `XERXES_ODIN_ARCFACE=1` in .env.odin. Use Studio's **Index ArcFace**
   on a consented member or run
   `uv run --extra odin python -m xerxes.cognition.odin.database.arc` from this repo.
   This adds up to 20 quality-approved single-face samples per consenting member.
   Rerun after enrolling or replacing images. Source deletions cascade to the
   index. Original photos and FaceNet vectors are preserved during indexing.
4. Start `uv run --extra odin python scripts/start_odin.py --api-only`.
   Use the printed local API address and an admin bearer token for POST requests.
   Start `/api/v1/cognition/services/odin/start`, then
   `/api/v1/odin/camera/start?index=0`. Poll `/api/v1/odin/camera/tracks`
   for fresh frames. Each response includes transient track IDs and x,y,width,height
   boxes. Unknown people have null identity fields. Stop with
   `/api/v1/odin/camera/stop`. POST JPEG or PNG to `/api/v1/odin/search`
   for a single face without a camera.

ArcFace stores float32 unit vectors of length 512. HNSW uses half precision,
cosine distance, m=16, ef_construction=64 and ef_search=40. The best 40
candidate vectors are re-ranked at float32 precision and grouped by person.
A cosine score of 0.50 and runner-up margin of 0.08 are starting values.
Validate on held-out images before relying on identity results.
The face tracker associates overlapping face boxes. A crossing, low overlap
or gap over 1.5 seconds forces reassessment. Known identities are rechecked
every five seconds and unknowns after one second. Consent and active status
are checked on cached results. This does not track bodies outside face view.

To switch back, set XERXES_ODIN_ARCFACE=0 and restart ODIN. Leave the
separate schema and extension in place to preserve data.

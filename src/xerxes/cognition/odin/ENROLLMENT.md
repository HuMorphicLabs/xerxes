# ODIN enrollment

Use Database → Members → Bulk import or Adaptive enrollment as a Studio administrator.
The local folder is src/xerxes/cognition/odin/data. For each person create
a subfolder containing details.json and an images directory. Copy
schemas/details.example.json and fill in the real values. Only set consent_granted
to true after explicit authorization. Use a unique uppercase member_code, never
reassign it, and specify priority_level from 0 through 10. The complete contract
is schemas/member.schema.json. The folder name is only a label.

Start with Dry run. Review each report and add photos if fewer than 20 pass.
Use JPEG, PNG or WebP and a single face. The directory importer accepts up to
300 files per member, 12 MB and 20 megapixels each. For large sets use folders.
Studio resizes individual uploads to 800 pixels on the longest side and limits
the combined base64 payload to 6.9 MB. Uploads do not need to be put in data.

Import new skips known codes. Matching legacy names require manual review.
Metadata update keeps existing references and permanent memory. Explicit
re-enrollment replaces that member’s ArcFace set in a single transaction.
Review and enable recognition separately. Cancel takes effect between members.
Failed entries stay selected for retry. Reports live in the current page.

The 004_management.sql migration requires the database owner. Grant the Studio
role USAGE on odin_admin, SELECT/INSERT/UPDATE/DELETE on its tables and DELETE
on odin_arc.features in addition to the existing grants. Back up before migration.
Memory is managed manually. Clearing a memory and saving deletes it after confirmation.
Temporary memory is filtered on read and cleaned up when a memory is saved.

## Flat folders and saved jobs
Place photos directly inside data/Member_Name or in images/. If both exist,
images/ takes priority. Use Bulk import > Create details. Verify any suggested
existing member before linking. Category, priority and consent require explicit input.
Save details.json, dry-run, then choose Import new or explicit re-enrollment.
An incomplete set leaves existing recognition unchanged. Studio starts one worker
by default. Set XERXES_ODIN_WORKERS=1, 2 or 3 in .env.odin and restart Studio.
Resume latest report retrieves the latest job. Cancellation skips locked jobs.
Jobs are retained for 30 days. Temporary memory expires on read and is purged hourly.
Only completed /api/v1/eblis/command requests with an explicit active, consented
person_id update last conversation memory. Anonymous interactions remain unlinked.

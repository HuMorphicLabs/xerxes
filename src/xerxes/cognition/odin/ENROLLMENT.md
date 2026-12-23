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

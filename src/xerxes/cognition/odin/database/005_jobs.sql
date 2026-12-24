CREATE TABLE IF NOT EXISTS odin_admin.jobs(
 batch text NOT NULL, folder text NOT NULL, action text NOT NULL, code text NOT NULL,
 state text DEFAULT 'queued', result jsonb, created timestamptz DEFAULT now(), PRIMARY KEY(batch,folder));
CREATE INDEX IF NOT EXISTS queued_odin ON odin_admin.jobs(created) WHERE state='queued';
CREATE SCHEMA IF NOT EXISTS odin_admin;
CREATE TABLE IF NOT EXISTS odin_admin.profiles(
 person_id text PRIMARY KEY REFERENCES vision.persons ON DELETE CASCADE,
 member_code text UNIQUE NOT NULL, details jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS odin_admin.images(
 sample_id text PRIMARY KEY REFERENCES vision.face_samples ON DELETE CASCADE,
 digest text UNIQUE NOT NULL, metrics jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS odin_admin.conversation_memory(
 person_id text REFERENCES vision.persons ON DELETE CASCADE,
 kind text CHECK(kind IN ('permanent','last','temporary')), body text NOT NULL,
 expires_at timestamptz, PRIMARY KEY(person_id,kind),
 CHECK((kind='temporary')=(expires_at IS NOT NULL)));
CREATE TABLE IF NOT EXISTS odin_admin.observations(
 id text PRIMARY KEY,person_id text REFERENCES vision.persons ON DELETE CASCADE,
 observation text NOT NULL,created_at timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS odin_admin.identity_events(
 id text PRIMARY KEY,person_id text REFERENCES vision.persons ON DELETE CASCADE,
 event text NOT NULL,created_at timestamptz DEFAULT now());
CREATE INDEX IF NOT EXISTS events_pid ON odin_admin.identity_events(person_id,created_at);
CREATE INDEX IF NOT EXISTS observations_pid ON odin_admin.observations(person_id,created_at);
CREATE OR REPLACE FUNCTION odin_admin.withdraw() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 DELETE FROM odin_admin.conversation_memory WHERE person_id=NEW.id;
 DELETE FROM odin_admin.observations WHERE person_id=NEW.id;
 RETURN NEW;
END;$$;
CREATE OR REPLACE TRIGGER clear_memory AFTER UPDATE OF consent ON vision.persons
FOR EACH ROW WHEN(OLD.consent AND NOT NEW.consent) EXECUTE FUNCTION odin_admin.withdraw();
-- Install with a database owner. Existing FaceNet storage remains unchanged.
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
CREATE SCHEMA IF NOT EXISTS odin_arc;
CREATE TABLE IF NOT EXISTS odin_arc.features (
 sample_id text PRIMARY KEY,
 person_id text NOT NULL,
 embedding public.vector(512) NOT NULL,
 model text NOT NULL DEFAULT 'buffalo_s-w600k_mbf-9cc6e4a7'
 CHECK (model='buffalo_s-w600k_mbf-9cc6e4a7'),
 FOREIGN KEY (sample_id,person_id) REFERENCES vision.face_samples(id,person_id)
 ON DELETE CASCADE,
 CHECK (abs(public.vector_norm(embedding)-1)<0.001)
);
CREATE INDEX IF NOT EXISTS arc_person ON odin_arc.features(person_id);
CREATE INDEX IF NOT EXISTS arc_cosine ON odin_arc.features USING hnsw
 ((embedding::public.halfvec(512)) public.halfvec_cosine_ops)
 WITH (m=16, ef_construction=64);

-- A changed source image must be re-indexed, even when its sample ID stays the same.
CREATE OR REPLACE FUNCTION odin_arc.invalidate_image() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 DELETE FROM odin_arc.features WHERE sample_id=OLD.id;
 RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION odin_arc.invalidate_image() FROM PUBLIC;
CREATE OR REPLACE TRIGGER arc_image_changed AFTER UPDATE OF image ON vision.face_samples
 FOR EACH ROW WHEN (OLD.image IS DISTINCT FROM NEW.image)
 EXECUTE FUNCTION odin_arc.invalidate_image();

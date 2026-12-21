-- Imported vectors have no corresponding reference photo.
ALTER TABLE vision.face_embeddings ALTER COLUMN sample_id DROP NOT NULL;

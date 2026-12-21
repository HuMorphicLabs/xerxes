CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS vision;
CREATE TABLE IF NOT EXISTS vision.persons(
id text PRIMARY KEY,full_name text NOT NULL,role text NOT NULL,department text NOT NULL,organization text NOT NULL,email text,description text,consent boolean NOT NULL,active boolean NOT NULL,created_at text NOT NULL,updated_at text NOT NULL,CHECK(NOT active OR consent));
CREATE TABLE IF NOT EXISTS vision.face_samples(id text PRIMARY KEY,person_id text NOT NULL REFERENCES vision.persons ON DELETE CASCADE,image bytea NOT NULL,quality real NOT NULL,created_at text NOT NULL,UNIQUE(id,person_id));
CREATE TABLE IF NOT EXISTS vision.face_embeddings(id text PRIMARY KEY,person_id text NOT NULL REFERENCES vision.persons ON DELETE CASCADE,sample_id text,embedding vector NOT NULL,model text NOT NULL,version text NOT NULL,quality real NOT NULL,created_at text NOT NULL,FOREIGN KEY(sample_id,person_id) REFERENCES vision.face_samples(id,person_id) ON DELETE CASCADE,UNIQUE(sample_id,model,version));
CREATE TABLE IF NOT EXISTS vision.objects(id text PRIMARY KEY,label text NOT NULL,created_at text NOT NULL);
CREATE TABLE IF NOT EXISTS vision.audit_log(id text PRIMARY KEY,action text NOT NULL,subject text NOT NULL,actor text NOT NULL,created_at text NOT NULL);
CREATE INDEX IF NOT EXISTS samples_person ON vision.face_samples(person_id);
CREATE INDEX IF NOT EXISTS embeddings_person ON vision.face_embeddings(person_id);

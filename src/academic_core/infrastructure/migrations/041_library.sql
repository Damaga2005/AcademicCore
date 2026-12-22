-- 041: Biblioteca (UI-5). Lo que se añade a course_documents; los bytes siguen en resources.
CREATE TABLE IF NOT EXISTS library_files (
  subject_id TEXT NOT NULL,
  resource_id TEXT NOT NULL,
  meta TEXT NOT NULL DEFAULT '{}',
  questions TEXT NOT NULL DEFAULT '[]',
  errata TEXT NOT NULL DEFAULT '[]',
  PRIMARY KEY (subject_id, resource_id));
CREATE TABLE IF NOT EXISTS library_attempts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_id TEXT NOT NULL,
  resource_id TEXT NOT NULL,
  at TEXT NOT NULL,
  minutes INTEGER,
  scores TEXT NOT NULL DEFAULT '[]',
  total TEXT NOT NULL,
  seen INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_library_attempts ON library_attempts(subject_id, resource_id);
-- respuestas a apartados con solución numérica; `source` guarda el apartado como estaba al contestar
CREATE TABLE IF NOT EXISTS library_answers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_id TEXT NOT NULL,
  resource_id TEXT NOT NULL,
  number TEXT NOT NULL,
  at TEXT NOT NULL,
  source TEXT NOT NULL,
  answer TEXT NOT NULL,
  correct INTEGER NOT NULL,
  reason TEXT NOT NULL DEFAULT '');

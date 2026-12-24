-- 042: UI-6 · Practicar. Solo añade tablas. Los intentos corregidos siguen donde estaban (assessment_evidence,
-- library_answers, exercise_answers y mistake_tries).
-- ejercicios generados por el motor para una asignatura
CREATE TABLE IF NOT EXISTS practice_exercises (
  id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  lab TEXT NOT NULL,
  name TEXT NOT NULL,
  level INTEGER NOT NULL,
  source TEXT NOT NULL,
  at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_practice_exercises ON practice_exercises(subject_id);
-- tema y concepto puestos a mano
CREATE TABLE IF NOT EXISTS practice_tags (
  exercise TEXT PRIMARY KEY,
  topic_id TEXT NOT NULL DEFAULT '',
  concept TEXT NOT NULL DEFAULT '');
-- lo que dice el alumno: self (bien/mal, comparando con la solución), rate, review (para repasar) y seen (miró los pasos)
CREATE TABLE IF NOT EXISTS practice_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  exercise TEXT NOT NULL,
  kind TEXT NOT NULL,
  value TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_practice_log ON practice_log(exercise);
-- simulacros generados; `items` guarda cada ejercicio como estaba, con lo contestado y los puntos
CREATE TABLE IF NOT EXISTS practice_mocks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_id TEXT NOT NULL,
  title TEXT NOT NULL,
  at TEXT NOT NULL,
  minutes INTEGER,
  items TEXT NOT NULL,
  total TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_practice_mocks ON practice_mocks(subject_id);

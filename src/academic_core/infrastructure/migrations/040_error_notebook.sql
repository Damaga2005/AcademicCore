-- 040: NX-5 / UI-16 (additive): cuaderno de errores.
-- `exercise_answers`: lo que se entregó y cómo se corrigió en los ejercicios de Circuitos y de
-- Lógica digital (028 y 034 solo guardan el veredicto). `lab` es 'circuits' o 'digital';
-- `exercise` y `correction`, los mismos digests que en esas tablas; `source`, `answer` y `result`,
-- JSON. Repetir lo mismo el mismo día no duplica; otro día sí cuenta, porque es otro repaso.
-- `mistake_tries`: lo que se hace en el propio cuaderno. `mistake` identifica la pregunta;
-- `kind` es 'try' (respuesta corregida) o 'known' («ya lo entiendo»).
CREATE TABLE IF NOT EXISTS exercise_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lab TEXT NOT NULL,
    student_id TEXT NOT NULL,
    exercise TEXT NOT NULL,
    correction TEXT NOT NULL,
    generated INTEGER NOT NULL,
    hint INTEGER NOT NULL DEFAULT 0,
    source TEXT NOT NULL,
    answer TEXT NOT NULL,
    result TEXT NOT NULL,
    at TEXT NOT NULL,
    day TEXT NOT NULL,
    UNIQUE (lab, student_id, exercise, correction, day)
);
CREATE TABLE IF NOT EXISTS mistake_tries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mistake TEXT NOT NULL,
    kind TEXT NOT NULL,
    answer TEXT NOT NULL DEFAULT '',
    correct INTEGER NOT NULL DEFAULT 0,
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_mistake_tries ON mistake_tries(mistake, id);

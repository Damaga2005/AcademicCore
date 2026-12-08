-- 036: AerospaceLab (additive): banco persistente de ejercicios aeroespaciales.
-- `aero_exercises_own`: ejercicios redactados por el alumno; la clave es (alumno, clave).
-- `datos` es el JSON de las entradas de enunciado tal como las recibe el motor (E0).
-- `aero_exercise_attempts`: respuestas corregidas por el motor (solo añadir).
CREATE TABLE IF NOT EXISTS aero_exercises_own (
    student_id TEXT NOT NULL,
    clave TEXT NOT NULL,
    enunciado TEXT NOT NULL,
    tipo TEXT NOT NULL,
    datos TEXT NOT NULL,
    pregunta TEXT NOT NULL,
    unidad TEXT NOT NULL,
    creado TEXT NOT NULL,
    PRIMARY KEY (student_id, clave)
);
CREATE TABLE IF NOT EXISTS aero_exercise_attempts (
    student_id TEXT NOT NULL,
    clave TEXT NOT NULL,
    respuesta TEXT NOT NULL,
    correcta INTEGER NOT NULL,
    valor_motor TEXT NOT NULL,
    error_relativo TEXT NOT NULL,
    verificado INTEGER NOT NULL,
    creado TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_aero_exercise_attempts_student
    ON aero_exercise_attempts(student_id, creado);

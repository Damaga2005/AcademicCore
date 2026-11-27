-- 032: CI-15 §18.3 (additive): ejercicios de circuitos creados o importados por el
-- alumno, guardados como datos de usuario. La clave es (alumno, digest del ejercicio
-- B.2): guardar dos veces el mismo no duplica. `crudo` es el JSON canónico validado;
-- `origen` dice de dónde vino ("importado" o "enunciado").
CREATE TABLE IF NOT EXISTS circuit_exercises_own (
    student_id TEXT NOT NULL,
    digest TEXT NOT NULL,
    ident TEXT NOT NULL,
    origen TEXT NOT NULL,
    crudo TEXT NOT NULL,
    creado TEXT NOT NULL,
    PRIMARY KEY (student_id, digest)
);
CREATE INDEX IF NOT EXISTS ix_circuit_exercises_own_student
    ON circuit_exercises_own(student_id, creado);

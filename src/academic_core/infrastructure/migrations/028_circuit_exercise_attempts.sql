-- 028: CI-13 §15.3.5 (additive): intentos corregidos de ejercicios de circuitos
-- generados, para elegir el siguiente según los fallos recientes. Un intento por
-- (alumno, digest del ejercicio, digest de la corrección): corregir dos veces lo
-- mismo con las mismas respuestas no duplica. `errores` es JSON (lista de ids de
-- errores típicos) y `pasos_fallados` JSON (ids de objetivo sin todos los puntos).
CREATE TABLE IF NOT EXISTS circuit_exercise_attempts (
    student_id TEXT NOT NULL,
    digest TEXT NOT NULL,
    correccion_digest TEXT NOT NULL,
    plantilla TEXT NOT NULL,
    nivel INTEGER NOT NULL,
    veredicto TEXT NOT NULL,
    puntos TEXT NOT NULL,
    total TEXT NOT NULL,
    errores TEXT NOT NULL DEFAULT '[]',
    pasos_fallados TEXT NOT NULL DEFAULT '[]',
    creado TEXT NOT NULL,
    PRIMARY KEY (student_id, digest, correccion_digest)
);
CREATE INDEX IF NOT EXISTS ix_circuit_exercise_attempts_student
    ON circuit_exercise_attempts(student_id, creado);

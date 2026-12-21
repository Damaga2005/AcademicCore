-- 034: DL-12 §15.2/§15.4 (additive): ejercicios digitales entregados a un alumno y sus
-- intentos corregidos, para no repetir ejercicios y elegir el siguiente según los
-- resultados. `contenido` es el sha256 del ejercicio sin id, semilla ni solución (dos
-- semillas que dan la misma función son el mismo ejercicio); `plantilla`, `nivel` y
-- `semilla` permiten reproducirlo. Un intento por (alumno, contenido, digest de la
-- corrección): corregir dos veces lo mismo no duplica. `pista`: nivel 0-3 usado.
CREATE TABLE IF NOT EXISTS digital_exercises_delivered (
    student_id TEXT NOT NULL,
    contenido TEXT NOT NULL,
    plantilla TEXT NOT NULL,
    nivel INTEGER NOT NULL,
    semilla TEXT NOT NULL,
    entregado TEXT NOT NULL,
    PRIMARY KEY (student_id, contenido)
);
CREATE TABLE IF NOT EXISTS digital_exercise_attempts (
    student_id TEXT NOT NULL,
    contenido TEXT NOT NULL,
    correccion TEXT NOT NULL,
    plantilla TEXT NOT NULL,
    nivel INTEGER NOT NULL,
    veredicto TEXT NOT NULL,
    pista INTEGER NOT NULL,
    creado TEXT NOT NULL,
    PRIMARY KEY (student_id, contenido, correccion)
);
CREATE INDEX IF NOT EXISTS ix_digital_exercise_attempts_student
    ON digital_exercise_attempts(student_id, creado);

-- 027: CI-13 §15.3.6 (additive): ejercicios de circuitos generados y entregados a un
-- alumno. La clave es (alumno, digest): entregar dos veces el mismo ejercicio no
-- duplica, y el generador consulta los digests ya entregados para no repetirlos.
-- `digest` es el del ejercicio B.2 generado (sha256 de su JSON canónico);
-- `plantilla`, `semilla`, `nivel` y `trampas` permiten reproducirlo.
CREATE TABLE IF NOT EXISTS circuit_exercises_delivered (
    student_id TEXT NOT NULL,
    digest TEXT NOT NULL,
    plantilla TEXT NOT NULL,
    version INTEGER NOT NULL,
    semilla TEXT NOT NULL,
    nivel INTEGER NOT NULL,
    trampas TEXT NOT NULL DEFAULT '',
    entregado TEXT NOT NULL,
    PRIMARY KEY (student_id, digest)
);
CREATE INDEX IF NOT EXISTS ix_circuit_exercises_delivered_plantilla
    ON circuit_exercises_delivered(student_id, plantilla);

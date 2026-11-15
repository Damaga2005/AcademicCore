-- 029: CI-14 §16.2 y §16.7 (additive): nivel de explicación recordado por usuario (y por pregunta)
-- y cuadernos del alumno. `clave` es '' para el nivel por defecto del usuario o el id de la
-- pregunta/ejercicio para uno concreto. El cuaderno guarda el JSON completo (`contenido`) y su
-- digest; `id` es el digest, así guardar dos veces lo mismo no duplica.
CREATE TABLE IF NOT EXISTS circuit_tutor_levels (
    student_id TEXT NOT NULL,
    clave TEXT NOT NULL DEFAULT '',
    nivel TEXT NOT NULL,
    actualizado TEXT NOT NULL,
    PRIMARY KEY (student_id, clave)
);
CREATE TABLE IF NOT EXISTS circuit_notebooks (
    id TEXT NOT NULL,
    student_id TEXT NOT NULL,
    titulo TEXT NOT NULL,
    contenido TEXT NOT NULL,
    creado TEXT NOT NULL,
    PRIMARY KEY (student_id, id)
);
CREATE INDEX IF NOT EXISTS ix_circuit_notebooks_student ON circuit_notebooks(student_id, creado);

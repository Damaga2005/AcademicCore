-- 025: F6 engineering (additive): the user component library of a project (CI-4 §7.3).
-- One row per project, the `circuit-library/1` JSON of the pieces the student
-- defined or imported. The built-in "Genéricos de aula" family lives in code and
-- is never stored here. A project without a row has an empty user library.
CREATE TABLE IF NOT EXISTS project_componentes (
    project TEXT PRIMARY KEY,
    biblioteca TEXT NOT NULL DEFAULT ''
);

-- 033: DL-12 §15.1 (additive): proyectos del laboratorio de Diseño Digital, sus diseños y el
-- historial de versiones con notas. Tablas propias (no `engineering_projects`), para no
-- cambiar lo que lista o borra el laboratorio de Circuitos.
-- `contenido` es el JSON `digital-design/1|2` del editor; `sha` es su sha256 (detecta una
-- versión alterada); `ejercicio` es el JSON `digital-exercise/1` asociado al diseño ('' si no
-- hay). `etiqueta`: 'manual', 'autoguardado', 'antes de borrar' o 'restaurada'.
CREATE TABLE IF NOT EXISTS digital_projects (
    name TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL DEFAULT '',
    topic_id TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS digital_designs (
    project TEXT NOT NULL,
    name TEXT NOT NULL,
    contenido TEXT NOT NULL,
    ejercicio TEXT NOT NULL DEFAULT '',
    modificado TEXT NOT NULL,
    PRIMARY KEY (project, name)
);
CREATE TABLE IF NOT EXISTS digital_design_versions (
    project TEXT NOT NULL,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    contenido TEXT NOT NULL,
    sha TEXT NOT NULL,
    etiqueta TEXT NOT NULL,
    nota TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL,
    PRIMARY KEY (project, name, version)
);

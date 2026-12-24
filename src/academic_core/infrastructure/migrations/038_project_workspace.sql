-- 038: proyectos de la asignatura (UI-14, additive). `projects` no cambia: lo nuevo va aparte.
-- La entrega sigue en `deadlines`. `project_labs` dice de qué proyecto son un proyecto de
-- Circuitos o de Lógica digital (cada uno, de uno solo). Los archivos guardan el sha256; los
-- bytes están en el almacén de contenido.
CREATE TABLE IF NOT EXISTS project_details (
    project_id TEXT PRIMARY KEY,
    short TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT '',
    color INTEGER NOT NULL DEFAULT 0,
    cover INTEGER NOT NULL DEFAULT 0,
    members TEXT NOT NULL DEFAULT '[]',
    hidden_tabs TEXT NOT NULL DEFAULT '[]',
    checklist TEXT NOT NULL DEFAULT '[]',
    done_milestones TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS project_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    title TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'todo',
    priority TEXT NOT NULL DEFAULT 'media',
    day TEXT,
    who TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_project_tasks ON project_tasks(project_id);
CREATE TABLE IF NOT EXISTS project_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    size INTEGER NOT NULL,
    sha TEXT NOT NULL,
    added TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    caption TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_project_files ON project_files(project_id);
CREATE TABLE IF NOT EXISTS project_labs (
    lab TEXT NOT NULL,
    name TEXT NOT NULL,
    project_id TEXT NOT NULL,
    PRIMARY KEY (lab, name)
);

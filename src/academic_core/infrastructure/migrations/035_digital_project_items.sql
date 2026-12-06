-- 035: DL-12 §15.1 (additive): otros contenidos de un proyecto digital, además de sus
-- diseños: expresiones, bancos de pruebas, FSM (diagramas `digital-fsm/1`), informes y
-- calculadoras. `contenido` es el texto canónico que valida
-- application/digital_proyectos (por `tipo`); `sha` es su sha256 (se comprueba al abrir).
CREATE TABLE IF NOT EXISTS digital_project_items (
    project TEXT NOT NULL,
    tipo TEXT NOT NULL,
    name TEXT NOT NULL,
    contenido TEXT NOT NULL,
    sha TEXT NOT NULL,
    modificado TEXT NOT NULL,
    PRIMARY KEY (project, tipo, name)
);

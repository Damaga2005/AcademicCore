-- 031: CI-15 §18.1 (additive): etiqueta de laboratorio del proyecto y adjuntos del proyecto.
-- `engineering_projects.lab` lleva la etiqueta del laboratorio ('circuits'); por defecto
-- 'circuits' porque hasta ahora esa tabla solo la escribe el laboratorio de circuitos. Los
-- adjuntos son COPIAS de cuadernos, ejercicios resueltos, informes y bancos de medida, por
-- proyecto; `sha` es el sha256 de `contenido` (detecta alteraciones) y `ref` identifica el
-- adjunto dentro de su clase (el mismo `ref` otra vez lo reemplaza, no lo duplica).
ALTER TABLE engineering_projects ADD COLUMN lab TEXT NOT NULL DEFAULT 'circuits';
CREATE TABLE IF NOT EXISTS circuit_project_items (
    project TEXT NOT NULL,
    kind TEXT NOT NULL,
    ref TEXT NOT NULL,
    titulo TEXT NOT NULL DEFAULT '',
    contenido TEXT NOT NULL,
    sha TEXT NOT NULL,
    creado TEXT NOT NULL,
    PRIMARY KEY (project, kind, ref)
);

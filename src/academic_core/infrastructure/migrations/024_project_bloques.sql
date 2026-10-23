-- 024: F6 engineering (additive): the shared block library of a project (CI-4 §7.7).
-- Each circuit keeps its own copy of the sheets it uses (`circuits.bloques`, 022);
-- this table adds a library the whole project shares, so a sheet can be published
-- once and pulled into any circuit of the project. One row per project, JSON list
-- of `SubSheet.entrada()` like the per-circuit column. A project without a row is
-- treated as an empty library, so nothing changes until the feature is used.
CREATE TABLE IF NOT EXISTS project_bloques (
    project TEXT PRIMARY KEY,
    bloques TEXT NOT NULL DEFAULT '[]'
);

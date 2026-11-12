-- 026: CI-6 §8.11 (additive): el informe de simulación sellado enlazado con
-- el ejercicio del catálogo, el tema y los conceptos (`InformeEnlazado`). La
-- clave es la huella del enlace (sha256 truncada a 16, la de
-- `simulacion_maestria.InformeEnlazado.digest`): guardar dos veces el mismo
-- enlace no duplica. `conceptos` es JSON (lista); `evidencia` el JSON de la
-- predicción comparada (o '' si no la hubo).
CREATE TABLE IF NOT EXISTS simulation_links (
    digest TEXT PRIMARY KEY,
    informe_digest TEXT NOT NULL,
    circuit_hash TEXT NOT NULL,
    analisis TEXT NOT NULL,
    ejercicio TEXT NOT NULL,
    tema TEXT NOT NULL,
    conceptos TEXT NOT NULL,
    project TEXT NOT NULL DEFAULT '',
    circuit TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL,
    evidencia TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_simulation_links_circuit ON simulation_links(project, circuit);

-- 030: CI-15 §18.1/§18.4 (additive): resultados de análisis guardados con su digest para
-- comprobar la reproducibilidad al reabrir el proyecto. `digest` es el `ResultadoSim.digest`
-- (clave: guardar dos veces el mismo resultado no duplica); `analisis` es el JSON etiquetado
-- del `Analisis` (tipo y parámetros) con el que se reejecuta; `circuit_hash` es la huella del
-- circuito al correrlo; `payload` el JSON de lo guardado (tipo, etiquetas, puntos en CSV,
-- segundo camino) y `payload_sha` su sha256, que se recalcula al leer (fila alterada → se
-- rehúsa). Ninguna migración borra datos.
CREATE TABLE IF NOT EXISTS circuit_results (
    digest TEXT PRIMARY KEY,
    project TEXT NOT NULL,
    circuit TEXT NOT NULL,
    analisis TEXT NOT NULL,
    circuit_hash TEXT NOT NULL,
    payload TEXT NOT NULL,
    payload_sha TEXT NOT NULL,
    creado TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_circuit_results_circuit ON circuit_results(project, circuit);

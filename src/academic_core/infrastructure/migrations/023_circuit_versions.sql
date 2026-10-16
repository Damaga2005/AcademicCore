-- 023: F6 engineering (additive): lightweight version history of a circuit
-- (CI-4 §7.12). Each row is a complete snapshot — netlist text, notes and the
-- block library — so a change can be looked at, compared and undone without a
-- full document store. History is bounded (the newest N are kept) and belongs
-- to the circuit: deleting a circuit leaves its versions behind, harmless.
CREATE TABLE IF NOT EXISTS circuit_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project TEXT NOT NULL,
  name TEXT NOT NULL,
  version INTEGER NOT NULL,
  netlist TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  bloques TEXT NOT NULL DEFAULT '[]',
  label TEXT NOT NULL DEFAULT '',
  timestamp TEXT NOT NULL,
  UNIQUE (project, name, version)
);

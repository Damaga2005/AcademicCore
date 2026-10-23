-- 022: F6 engineering (additive): the block library of a circuit (CI-4 §7.7).
-- A circuit's block instances name their sheets; this column keeps those
-- sheets (interface + netlist of each) as JSON so the hierarchy survives a
-- reload. It defaults to an empty list, so a circuit without blocks is
-- unchanged.
ALTER TABLE circuits ADD COLUMN bloques TEXT NOT NULL DEFAULT '[]';

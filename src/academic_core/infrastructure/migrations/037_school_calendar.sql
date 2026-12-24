-- 037: calendario académico (UI-3, additive): periodos sin clase, exámenes y
-- cambios de horario; tipo de cada día (A/B) y de cada clase que depende de él.
CREATE TABLE IF NOT EXISTS calendar_periods (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    first_day TEXT NOT NULL,
    last_day TEXT NOT NULL,
    follows INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS calendar_day_types (
    day TEXT PRIMARY KEY,
    type TEXT NOT NULL
);
ALTER TABLE schedule_series ADD COLUMN day_type TEXT NOT NULL DEFAULT '';

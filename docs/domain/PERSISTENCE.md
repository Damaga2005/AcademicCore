# Persistence model (Phase 1)

- Engine: stdlib `sqlite3` only (ADR-0012). No ORM anywhere in the repo.
- `Database` applies forward-only migrations `001_academic → 002_grading →
  `003_planning → 004_study`, tracked in `schema_version`; re-open is a no-op.
- Stable IDs are TEXT PRIMARY KEYs; Decimal money-like values (weights,
  scores, finals) travel as TEXT to stay exact; dates as ISO strings.
- Large blobs NEVER in SQLite (gated by Phase 0 CAS test); JSON lists
  (resources/files/milestones/links/refs) stored as TEXT arrays.
- Repositories map rows ↔ domain dataclasses explicitly; domain never sees
  a row object. `test_persistence.py` proves create → close → reopen →
  identical recovery, including id counters.

## Current state (2026-12-07)

The list above describes Phase 1. `Database` now applies **32** forward-only migrations, in
order (`infrastructure/database.py::_MIGRATIONS`), each one additive and tracked in
`schema_version`. A migration that fails leaves no partial schema: it runs inside one
explicit transaction.

| # | File | Concern |
|---|---|---|
| 001 | `001_academic.sql` | academic hierarchy |
| 002 | `002_grading.sql` | grading records (Decimal as TEXT) |
| 003 | `003_planning.sql` | assignments, exams, projects, labs, tasks, deadlines |
| 004 | `004_study.sql` | study marks, sessions, notifications |
| 005 | `005_resources.sql` | resources: metadata, append-only versions, provenance |
| 006 | `006_fts.sql` | FTS5 derived index (rebuildable, never canonical) |
| 007 | `007_documents.sql` | document derivations (Resource → Document AST) |
| 008 | `008_academic_f4.sql` | F4 academic management |
| 009 | `009_authoring.sql` | F5 authoring lifecycle and academic links |
| 010 | `010_engineering.sql` | F6 engineering: projects, circuits (netlist), calculations |
| 011 | `011_assessment.sql` | F9 assessments |
| 012 | `012_academic_f41.sql` | F4.1 academic management |
| 013 | `013_legacy_payload_version.sql` | F4.1 legacy payload migrator version |
| 014 | `014_f42_search_history.sql` | F4.2 search history |
| 015 | `015_sync_log.sql` | F13-ext sync log and state |
| 016 | `016_qbank_ingest.sql` | D7 question-bank ingestion |
| 017 | `017_f9_attempt_evidence.sql` | F9 attempt snapshots and correction evidence |
| 018 | `018_f10_mastery.sql` | F10 mastery states and observations |
| 019 | `019_f11_adaptive.sql` | F11 adaptive plans |
| 020 | `020_f12_tutor.sql` | F12 Socratic tutor turns |
| 021 | `021_cloud_sync.sql` | F13 cloud sync status |
| 022 | `022_engineering_bloques.sql` | block library of a circuit (Circuits CI-4 §7.7) |
| 023 | `023_circuit_versions.sql` | version history of a circuit (CI-4 §7.12) |
| 024 | `024_project_bloques.sql` | shared block library of a project (CI-4 §7.7) |
| 025 | `025_project_componentes.sql` | user component library of a project (CI-4 §7.3) |
| 026 | `026_simulation_links.sql` | simulation reports linked to an exercise, topic and concepts (Circuits CI-6 §8.11). The key is the link digest, which `simulacion_maestria.enlaces` recomputes on read; a row that does not match is refused |
| 027 | `027_circuit_exercises_delivered.sql` | generated circuit exercises delivered to a student (Circuits CI-13 §15.3.6). The key is (student, exercise digest); the generator reads the digests to avoid repeating one |
| 028 | `028_circuit_exercise_attempts.sql` | corrected attempts of generated circuit exercises (Circuits CI-13 §15.3.5), read to pick the next exercise from recent failures |
| 029 | `029_circuit_tutor.sql` | circuit tutor explanation level per user/question and student notebooks (Circuits CI-14 §16.2, §16.7) |
| 030 | `030_circuit_results.sql` | stored circuit simulation results (Circuits CI-15) |
| 031 | `031_circuit_project_lab.sql` | `engineering_projects.lab` + `circuit_project_items` attachments (Circuits CI-15 §18.1) |
| 032 | `032_circuit_exercises_own.sql` | circuit exercises created or imported by the student, saved as user data keyed by (student, exercise digest) (Circuits CI-15 §18.3) |

`tests/test_migration.py` checks the count, the order and that every file splits into
statements; `tests/test_circuits_ci6_enlaces_bd.py` covers 026; `tests/test_circuits_ci13_servicio.py` and `tests/test_circuits_ci13_adaptativo.py` cover 027 and 028; CI-15 adds tests for the 029–032 schema (`tests/test_circuits_ci15_ejercicios_propios.py` covers 032).

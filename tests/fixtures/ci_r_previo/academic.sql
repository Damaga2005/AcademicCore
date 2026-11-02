BEGIN TRANSACTION;
CREATE TABLE academic_years (
  stable_id TEXT PRIMARY KEY, label TEXT NOT NULL, degree_id TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pendiente');
CREATE TABLE activity_days (
  day TEXT PRIMARY KEY);
CREATE TABLE adaptive_plans (
    plan_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL,
    subject_id TEXT NOT NULL DEFAULT '',
    config_version INTEGER NOT NULL,
    model_version TEXT NOT NULL,
    bank_digest TEXT NOT NULL,
    selections_json TEXT NOT NULL,
    rationale_json TEXT NOT NULL,
    mastery_snapshot_json TEXT NOT NULL,
    context_json TEXT NOT NULL,
    plan_digest TEXT NOT NULL,
    created_at_ms INTEGER NOT NULL
);
CREATE TABLE annotations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, target_id TEXT NOT NULL,
  body TEXT NOT NULL, color TEXT NOT NULL DEFAULT 'yellow',
  locator TEXT NOT NULL DEFAULT '', created TEXT);
CREATE TABLE app_settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL);
INSERT INTO "app_settings" VALUES('sync.device_id','957f8525842bab78464fbf76bed51168');
CREATE TABLE assessment_blocks (
  stable_id TEXT PRIMARY KEY,
  scheme_id TEXT NOT NULL REFERENCES assessment_schemes(stable_id),
  name TEXT NOT NULL,
  weight TEXT NOT NULL,
  ord INTEGER NOT NULL DEFAULT 0);
CREATE TABLE assessment_components (
  stable_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  scheme_id TEXT NOT NULL REFERENCES assessment_schemes(stable_id),
  block_id TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'otro',
  weight TEXT NOT NULL,
  score TEXT,
  min_grade TEXT,
  ord INTEGER NOT NULL DEFAULT 0);
CREATE TABLE assessment_evidence (
    session_id TEXT NOT NULL REFERENCES assessment_sessions(stable_id),
    item_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    qtype TEXT NOT NULL,
    is_correct INTEGER NULL,
    ratio TEXT NULL,
    score TEXT NOT NULL,
    reason TEXT NOT NULL,
    engine TEXT NOT NULL,
    given_normalized TEXT NOT NULL,
    evaluated_at TEXT NOT NULL,
    PRIMARY KEY (session_id, item_id)
);
CREATE TABLE assessment_item_snapshots (
    session_id TEXT NOT NULL REFERENCES assessment_sessions(stable_id),
    item_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    content_version INTEGER NOT NULL,
    question_digest TEXT NOT NULL,
    canonical_json TEXT NOT NULL,
    provenance TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (session_id, item_id)
);
CREATE TABLE assessment_responses (
  session_id TEXT NOT NULL REFERENCES assessment_sessions(stable_id) ON DELETE CASCADE,
  item_id TEXT NOT NULL,
  answer TEXT NOT NULL,
  submitted_at TEXT NOT NULL,
  PRIMARY KEY (session_id, item_id)
);
CREATE TABLE assessment_results (
  session_id TEXT PRIMARY KEY REFERENCES assessment_sessions(stable_id) ON DELETE CASCADE,
  assessment_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  total_score TEXT NOT NULL,
  max_possible TEXT NOT NULL,
  percentage TEXT NOT NULL,
  passed INTEGER NOT NULL,
  item_scores_json TEXT NOT NULL,
  evaluated_at TEXT NOT NULL
);
CREATE TABLE assessment_schemes (
  stable_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  name TEXT NOT NULL,
  ord INTEGER NOT NULL DEFAULT 0);
CREATE TABLE assessment_sessions (
  stable_id TEXT PRIMARY KEY,
  assessment_id TEXT NOT NULL REFERENCES assessments(stable_id),
  student_id TEXT NOT NULL,
  attempt_number INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL,
  duration_seconds INTEGER NOT NULL DEFAULT 0,
  started_at TEXT,
  expires_at TEXT,
  submitted_at TEXT,
  item_order_json TEXT NOT NULL,
  seed_used INTEGER,
  updated_at TEXT NOT NULL
);
CREATE TABLE assessments (
  stable_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  items_json TEXT NOT NULL,
  duration_min INTEGER NOT NULL DEFAULT 0,
  attempts_allowed INTEGER NOT NULL DEFAULT 1,
  policy_json TEXT NOT NULL,
  shuffle_items INTEGER NOT NULL DEFAULT 0,
  master_seed INTEGER,
  created_at TEXT NOT NULL
);
CREATE TABLE assignments (
  stable_id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, title TEXT NOT NULL,
  requirements TEXT NOT NULL DEFAULT '', resources TEXT NOT NULL DEFAULT '[]',
  workspace TEXT NOT NULL DEFAULT '', files TEXT NOT NULL DEFAULT '[]',
  report_ref TEXT NOT NULL DEFAULT '', rubric TEXT NOT NULL DEFAULT '',
  submission TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'draft');
CREATE TABLE authored (
  resource_id TEXT PRIMARY KEY,
  lifecycle TEXT NOT NULL DEFAULT 'DRAFT',
  template TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL DEFAULT '');
CREATE TABLE bookmarks (
  id INTEGER PRIMARY KEY AUTOINCREMENT, target_id TEXT NOT NULL,
  title TEXT NOT NULL, locator TEXT NOT NULL DEFAULT '');
CREATE TABLE calculations (
  digest TEXT PRIMARY KEY,
  project TEXT NOT NULL DEFAULT '',
  circuit TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL,
  equation TEXT NOT NULL,
  inputs TEXT NOT NULL,
  value TEXT NOT NULL,
  unit TEXT NOT NULL,
  engine TEXT NOT NULL,
  timestamp TEXT NOT NULL);
INSERT INTO "calculations" VALUES('55f407e9fe65244d0536ef465f8f3bfa05720b69c6ddc9dbeec363180c8cb80c','ci_r_previo','','I','I = V / R','{"V": {"value": "5", "unit": "V"}, "R": {"value": "1", "unit": "k\u03a9"}}','0.005','A','engcalc/6.2','2026-11-02T17:06:11.512911+00:00');
CREATE TABLE circuit_versions (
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
INSERT INTO "circuit_versions" VALUES(1,'ci_r_previo','divisor',1,'* divisor [engcircuit/6.0]
R1 IN OUT 10kohm
R2 OUT 0 10kohm
V1 IN 0 5V
.end
','','[]','v1','2026-11-02T17:06:11+00:00');
CREATE TABLE circuits (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  project TEXT NOT NULL,
  name TEXT NOT NULL,
  netlist TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '', bloques TEXT NOT NULL DEFAULT '[]',
  UNIQUE (project, name));
INSERT INTO "circuits" VALUES(1,'ci_r_previo','divisor','* divisor [engcircuit/6.0]
R1 IN OUT 10kohm
R2 OUT 0 10kohm
V1 IN 0 5V
.end
','nota previa','[]');
CREATE TABLE cloud_sync_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE course_documents (
  subject_id TEXT NOT NULL,
  resource_id TEXT NOT NULL REFERENCES resources(stable_id),
  category TEXT NOT NULL DEFAULT 'otros',
  group_id TEXT NOT NULL DEFAULT '',
  filename TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '[]',
  added_at TEXT NOT NULL DEFAULT '',
  legacy TEXT NOT NULL DEFAULT '{}',
  PRIMARY KEY (subject_id, resource_id));
CREATE TABLE deadlines (
  id INTEGER PRIMARY KEY AUTOINCREMENT, target_id TEXT NOT NULL,
  due TEXT NOT NULL, label TEXT NOT NULL DEFAULT '');
CREATE TABLE degrees (
  stable_id TEXT PRIMARY KEY, name TEXT NOT NULL, university_id TEXT NOT NULL);
CREATE TABLE doc_links (
  resource_id TEXT NOT NULL,
  target_kind TEXT NOT NULL,
  target_id TEXT NOT NULL,
  PRIMARY KEY (resource_id, target_kind, target_id));
CREATE TABLE document_groups (
  stable_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  category TEXT NOT NULL,
  name TEXT NOT NULL,
  ord INTEGER NOT NULL DEFAULT 0,
  UNIQUE (subject_id, category, name));
CREATE TABLE document_pages (
  resource_id TEXT NOT NULL,
  page INTEGER NOT NULL,
  text TEXT NOT NULL,
  PRIMARY KEY (resource_id, page));
CREATE TABLE documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  resource_id TEXT NOT NULL,
  resource_version INTEGER NOT NULL,
  parser TEXT NOT NULL,
  parser_version TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  ast_json TEXT NOT NULL,
  warnings TEXT NOT NULL DEFAULT '[]',
  UNIQUE (resource_id, resource_version, parser));
CREATE TABLE engineering_projects (
  name TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL DEFAULT '',
  topic_id TEXT NOT NULL DEFAULT '',
  description TEXT NOT NULL DEFAULT '');
INSERT INTO "engineering_projects" VALUES('ci_r_previo','','','guardado antes de CI-R');
CREATE TABLE exams (
  stable_id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, title TEXT NOT NULL,
  day TEXT, duration_min INTEGER NOT NULL DEFAULT 0, session TEXT NOT NULL DEFAULT '',
  allowed_resources TEXT NOT NULL DEFAULT '', result TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'planned', weight TEXT, score TEXT, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE external_resources (
  stable_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  name TEXT NOT NULL,
  url TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT '',
  provider TEXT NOT NULL DEFAULT 'other',
  ord INTEGER NOT NULL DEFAULT 0,
  provenance TEXT NOT NULL DEFAULT '{}');
CREATE TABLE formulas (
    stable_id TEXT PRIMARY KEY,
    topic_id TEXT NOT NULL DEFAULT '',
    latex TEXT NOT NULL,
    source_latex TEXT NOT NULL,
    concept_ids TEXT NOT NULL DEFAULT '[]',
    variables TEXT NOT NULL DEFAULT '[]',
    units TEXT NOT NULL DEFAULT '[]',
    provenance TEXT NOT NULL DEFAULT '{}',
    version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE grade_components (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject_id TEXT NOT NULL,
  scheme TEXT NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL,
  weight TEXT NOT NULL, score TEXT, block TEXT);
CREATE TABLE grade_schemes (
  subject_id TEXT NOT NULL, scheme TEXT NOT NULL, final TEXT,
  PRIMARY KEY (subject_id, scheme));
CREATE TABLE gradebook (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  subject_id TEXT NOT NULL,
  key TEXT NOT NULL,
  value TEXT NOT NULL,
  scale_kind TEXT NOT NULL,
  scale_low TEXT NOT NULL DEFAULT '0',
  scale_high TEXT NOT NULL DEFAULT '10',
  letters TEXT NOT NULL DEFAULT '[]',
  weight TEXT NOT NULL,
  optional INTEGER NOT NULL DEFAULT 0,
  date TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  UNIQUE (subject_id, key));
CREATE TABLE id_counters (
  kind TEXT PRIMARY KEY, last_n INTEGER NOT NULL DEFAULT 0);
CREATE TABLE labs (
  stable_id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '', day TEXT, status TEXT NOT NULL DEFAULT 'planned', score TEXT, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE legacy_map (
  source_system TEXT NOT NULL,
  source_table TEXT NOT NULL,
  source_id TEXT NOT NULL,
  target_id TEXT NOT NULL,
  PRIMARY KEY (source_system, source_table, source_id));
CREATE TABLE legacy_payloads (
  source_system TEXT NOT NULL,
  source_table TEXT NOT NULL,
  source_id TEXT NOT NULL,
  target_id TEXT NOT NULL DEFAULT '',
  deferred_to TEXT NOT NULL DEFAULT '',
  reason TEXT NOT NULL DEFAULT '',
  payload TEXT NOT NULL, migration_version TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (source_system, source_table, source_id));
CREATE TABLE mastery_observations (
    student_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    concept_ref TEXT NOT NULL,
    topic_ref TEXT NOT NULL,
    subject_id TEXT NOT NULL,
    alpha_delta TEXT NOT NULL,
    beta_delta TEXT NOT NULL,
    obs_digest TEXT NOT NULL,
    question_digest TEXT NOT NULL,
    engine TEXT NOT NULL,
    applied_at_ms INTEGER NOT NULL,
    PRIMARY KEY (student_id, session_id, item_id, concept_ref)
);
CREATE TABLE mastery_states (
    student_id TEXT NOT NULL,
    level TEXT NOT NULL,
    ref_id TEXT NOT NULL,
    alpha TEXT NOT NULL,
    beta TEXT NOT NULL,
    model_version TEXT NOT NULL,
    config_version INTEGER NOT NULL,
    obs_count INTEGER NOT NULL,
    members_json TEXT NOT NULL DEFAULT '[]',
    updated_at_ms INTEGER NOT NULL,
    PRIMARY KEY (student_id, level, ref_id)
);
CREATE TABLE migration_runs (
  run_id TEXT PRIMARY KEY,
  source_system TEXT NOT NULL,
  source_digest TEXT NOT NULL,
  report_digest TEXT NOT NULL,
  mode TEXT NOT NULL,
  started TEXT NOT NULL,
  finished TEXT NOT NULL,
  report TEXT NOT NULL);
CREATE TABLE milestones (
  stable_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'pendiente',
  day TEXT,
  ord INTEGER NOT NULL DEFAULT 0,
  subject_id TEXT NOT NULL DEFAULT '');
CREATE TABLE notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '', due TEXT, read INTEGER NOT NULL DEFAULT 0);
CREATE TABLE prerequisites (
  subject_id TEXT NOT NULL,
  requires_id TEXT NOT NULL,
  PRIMARY KEY (subject_id, requires_id));
CREATE TABLE professors (
  stable_id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL DEFAULT '',
  office TEXT NOT NULL DEFAULT '', virtual_classroom TEXT NOT NULL DEFAULT '');
CREATE TABLE project_bloques (
    project TEXT PRIMARY KEY,
    bloques TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE projects (
  stable_id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '', milestones TEXT NOT NULL DEFAULT '[]',
  links TEXT NOT NULL DEFAULT '[]', status TEXT NOT NULL DEFAULT 'planned', weight TEXT, score TEXT, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE qbank_banks (
    bank_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    content_version INTEGER NOT NULL,
    digest TEXT NOT NULL,
    question_count INTEGER NOT NULL,
    provenance TEXT NOT NULL DEFAULT '{}',
    ingested_at_ms INTEGER NOT NULL,
    updated_at_ms INTEGER NOT NULL
);
CREATE TABLE qbank_questions (
    question_id TEXT PRIMARY KEY,
    bank_id TEXT NOT NULL REFERENCES qbank_banks(bank_id),
    content_version INTEGER NOT NULL,
    digest TEXT NOT NULL,
    qtype TEXT NOT NULL,
    canonical_json TEXT NOT NULL,
    provenance TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE quick_notes (
  stable_id TEXT PRIMARY KEY,
  text TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT '');
CREATE TABLE reading_progress (
  resource_id TEXT PRIMARY KEY,
  last_page INTEGER,
  percent TEXT,
  zoom TEXT NOT NULL DEFAULT '',
  view_mode TEXT NOT NULL DEFAULT '',
  scroll TEXT,
  first_opened TEXT NOT NULL DEFAULT '',
  last_opened TEXT NOT NULL DEFAULT '',
  total_seconds INTEGER NOT NULL DEFAULT 0,
  sessions INTEGER NOT NULL DEFAULT 0);
CREATE TABLE recent_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    ref TEXT NOT NULL,
    label TEXT NOT NULL,
    url TEXT NOT NULL,
    accessed TEXT NOT NULL,
    UNIQUE(kind, ref)
);
CREATE TABLE resource_refs (
  resource_id TEXT NOT NULL, subject_id TEXT NOT NULL,
  relationship TEXT NOT NULL DEFAULT 'material', title TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '', PRIMARY KEY (resource_id, subject_id));
CREATE TABLE resource_versions (
  stable_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  content_hash TEXT NOT NULL,
  size INTEGER NOT NULL,
  origin TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT '',
  original_filename TEXT NOT NULL DEFAULT '',
  imported_at TEXT NOT NULL,
  adapter TEXT NOT NULL DEFAULT '',
  adapter_version TEXT NOT NULL DEFAULT '',
  extraction_status TEXT NOT NULL DEFAULT 'ok',
  parent_version INTEGER NOT NULL DEFAULT 0,
  note TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (stable_id, version));
CREATE TABLE resources (
  stable_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  title TEXT NOT NULL DEFAULT '',
  current_version INTEGER NOT NULL DEFAULT 1);
PRAGMA writable_schema=ON;
INSERT INTO sqlite_master(type,name,tbl_name,rootpage,sql)VALUES('table','resources_fts','resources_fts',0,'CREATE VIRTUAL TABLE resources_fts USING fts5(
  stable_id UNINDEXED, kind UNINDEXED, title, body, tokenize=''unicode61'')');
CREATE TABLE 'resources_fts_config'(k PRIMARY KEY, v) WITHOUT ROWID;
INSERT INTO "resources_fts_config" VALUES('version',4);
CREATE TABLE 'resources_fts_content'(id INTEGER PRIMARY KEY, c0, c1, c2, c3);
CREATE TABLE 'resources_fts_data'(id INTEGER PRIMARY KEY, block BLOB);
INSERT INTO "resources_fts_data" VALUES(1,X'');
INSERT INTO "resources_fts_data" VALUES(10,X'00000000000000');
CREATE TABLE 'resources_fts_docsize'(id INTEGER PRIMARY KEY, sz BLOB);
CREATE TABLE 'resources_fts_idx'(segid, term, pgno, PRIMARY KEY(segid, term)) WITHOUT ROWID;
CREATE TABLE saved_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    ref TEXT NOT NULL,
    title TEXT NOT NULL,
    created TEXT NOT NULL,
    UNIQUE(kind, ref)
);
CREATE TABLE schedule_series (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject_id TEXT NOT NULL,
  kind TEXT NOT NULL, weekday INTEGER NOT NULL, start TEXT NOT NULL,
  end TEXT NOT NULL, first_day TEXT NOT NULL, last_day TEXT NOT NULL,
  interval_weeks INTEGER NOT NULL DEFAULT 1, room TEXT NOT NULL DEFAULT '', stable_id TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '');
CREATE TABLE schema_version (version INTEGER PRIMARY KEY);
INSERT INTO "schema_version" VALUES(1);
INSERT INTO "schema_version" VALUES(2);
INSERT INTO "schema_version" VALUES(3);
INSERT INTO "schema_version" VALUES(4);
INSERT INTO "schema_version" VALUES(5);
INSERT INTO "schema_version" VALUES(6);
INSERT INTO "schema_version" VALUES(7);
INSERT INTO "schema_version" VALUES(8);
INSERT INTO "schema_version" VALUES(9);
INSERT INTO "schema_version" VALUES(10);
INSERT INTO "schema_version" VALUES(11);
INSERT INTO "schema_version" VALUES(12);
INSERT INTO "schema_version" VALUES(13);
INSERT INTO "schema_version" VALUES(14);
INSERT INTO "schema_version" VALUES(15);
INSERT INTO "schema_version" VALUES(16);
INSERT INTO "schema_version" VALUES(17);
INSERT INTO "schema_version" VALUES(18);
INSERT INTO "schema_version" VALUES(19);
INSERT INTO "schema_version" VALUES(20);
INSERT INTO "schema_version" VALUES(21);
INSERT INTO "schema_version" VALUES(22);
INSERT INTO "schema_version" VALUES(23);
INSERT INTO "schema_version" VALUES(24);
CREATE TABLE study_concepts (
  stable_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  name TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'no_visto',
  last_review TEXT,
  next_review TEXT);
CREATE TABLE study_sessions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject_id TEXT NOT NULL,
  day TEXT NOT NULL, minutes INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '');
CREATE TABLE study_space_documents (
  space_id TEXT NOT NULL,
  resource_id TEXT NOT NULL,
  section TEXT NOT NULL,
  read INTEGER NOT NULL DEFAULT 0,
  highlighted INTEGER NOT NULL DEFAULT 0,
  ord INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (space_id, resource_id));
CREATE TABLE study_space_goals (
  space_id TEXT NOT NULL,
  ord INTEGER NOT NULL,
  text TEXT NOT NULL,
  done INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (space_id, ord));
CREATE TABLE study_spaces (
  id INTEGER PRIMARY KEY AUTOINCREMENT, subject_id TEXT NOT NULL,
  exam_task_id TEXT NOT NULL, title TEXT NOT NULL, refs TEXT NOT NULL DEFAULT '[]', stable_id TEXT NOT NULL DEFAULT '', created TEXT NOT NULL DEFAULT '');
CREATE TABLE subject_staff (
  subject_id TEXT NOT NULL, professor_id TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'docente',
  groups TEXT NOT NULL DEFAULT '', ord INTEGER NOT NULL DEFAULT 0, email TEXT NOT NULL DEFAULT '', office TEXT NOT NULL DEFAULT '', virtual_url TEXT NOT NULL DEFAULT '', PRIMARY KEY (subject_id, professor_id));
CREATE TABLE subjects (
  stable_id TEXT PRIMARY KEY, code TEXT NOT NULL DEFAULT '', name TEXT NOT NULL,
  acronym TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
  credits REAL NOT NULL DEFAULT 0, kind TEXT NOT NULL DEFAULT 'obligatoria',
  course INTEGER NOT NULL DEFAULT 0, term_id TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT 'pendiente', final_grade TEXT, catalog_origin INTEGER NOT NULL DEFAULT 0, scheme_rule TEXT NOT NULL DEFAULT 'maximo', notes TEXT NOT NULL DEFAULT '', notes_updated_at TEXT NOT NULL DEFAULT '', virtual_classroom TEXT NOT NULL DEFAULT '', extra TEXT NOT NULL DEFAULT '{}');
CREATE TABLE sync_log (
    event_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT '',
    operation TEXT NOT NULL,
    local_version TEXT NOT NULL,
    remote_version TEXT NOT NULL,
    winner TEXT NOT NULL,
    conflict INTEGER NOT NULL,
    result TEXT NOT NULL,
    timestamp_ms INTEGER NOT NULL,
    digest_before TEXT NOT NULL DEFAULT '',
    digest_after TEXT NOT NULL DEFAULT '',
    protocol_version TEXT NOT NULL
);
CREATE TABLE sync_state (
    resource_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    version_ms INTEGER NOT NULL,
    version_device TEXT NOT NULL,
    digest TEXT NOT NULL,
    updated_ms INTEGER NOT NULL
);
CREATE TABLE sync_status (
    resource_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    updated_ms INTEGER NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);
CREATE TABLE tags (
  stable_id TEXT PRIMARY KEY, label TEXT NOT NULL);
CREATE TABLE tasks (
  stable_id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, title TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'tarea_general', day TEXT, start TEXT NOT NULL DEFAULT '',
  end TEXT NOT NULL DEFAULT '', priority TEXT NOT NULL DEFAULT 'media',
  state TEXT NOT NULL DEFAULT 'pendiente', notes TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '', location TEXT NOT NULL DEFAULT '', link TEXT NOT NULL DEFAULT '', reminder_days INTEGER, room TEXT NOT NULL DEFAULT '', document_id TEXT NOT NULL DEFAULT '');
CREATE TABLE terms (
  stable_id TEXT PRIMARY KEY, label TEXT NOT NULL, kind TEXT NOT NULL,
  idx INTEGER NOT NULL, academic_year_id TEXT NOT NULL,
  start TEXT, end TEXT, state TEXT NOT NULL DEFAULT 'pendiente');
CREATE TABLE topics (
  stable_id TEXT PRIMARY KEY, subject_id TEXT NOT NULL,
  idx TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL DEFAULT '');
CREATE TABLE tutor_turns (
    turn_id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL,
    question_digest TEXT NOT NULL,
    turn_index INTEGER NOT NULL,
    response_type TEXT NOT NULL,
    status TEXT NOT NULL,
    solver_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    provider_name TEXT NOT NULL,
    provider_model TEXT NOT NULL DEFAULT '',
    provider_error TEXT NOT NULL DEFAULT '',
    created_at_ms INTEGER NOT NULL
);
CREATE TABLE universities (
  stable_id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE INDEX idx_versions_hash ON resource_versions(content_hash);
CREATE INDEX idx_assessments_subject ON assessments(subject_id);
CREATE INDEX idx_sessions_assessment ON assessment_sessions(assessment_id);
CREATE INDEX idx_sessions_student ON assessment_sessions(student_id);
CREATE TRIGGER trg_prevent_response_on_terminal_session
BEFORE INSERT ON assessment_responses
FOR EACH ROW
WHEN (SELECT status FROM assessment_sessions WHERE stable_id = NEW.session_id) IN ('SUBMITTED', 'EXPIRED', 'CANCELLED')
BEGIN
  SELECT RAISE(ABORT, 'Cannot record response: session is in terminal status');
END;
CREATE TRIGGER trg_response_immutable
BEFORE UPDATE ON assessment_responses
FOR EACH ROW
BEGIN
  SELECT RAISE(ABORT, 'StudentResponse is immutable and cannot be updated');
END;
CREATE TRIGGER trg_result_immutable
BEFORE UPDATE ON assessment_results
FOR EACH ROW
BEGIN
  SELECT RAISE(ABORT, 'AssessmentResult is immutable and cannot be updated');
END;
CREATE INDEX idx_subjects_term ON subjects(term_id);
CREATE INDEX idx_subjects_state ON subjects(state);
CREATE INDEX idx_tasks_day ON tasks(day);
CREATE INDEX idx_tasks_subject ON tasks(subject_id);
CREATE INDEX idx_series_stable ON schedule_series(stable_id);
CREATE INDEX idx_spaces_stable ON study_spaces(stable_id);
CREATE INDEX idx_refs_subject ON resource_refs(subject_id);
CREATE INDEX idx_schemes_subject ON assessment_schemes(subject_id);
CREATE INDEX idx_components_scheme ON assessment_components(scheme_id);
CREATE INDEX idx_course_documents_resource ON course_documents(resource_id);
CREATE INDEX idx_external_subject ON external_resources(subject_id);
CREATE INDEX idx_legacy_target ON legacy_map(target_id);
CREATE INDEX idx_recent_searches_accessed
    ON recent_searches(accessed DESC, kind ASC, ref ASC);
CREATE INDEX idx_sync_log_resource
    ON sync_log(resource_id, timestamp_ms);
CREATE INDEX idx_qbank_questions_bank
    ON qbank_questions(bank_id, question_id);
CREATE INDEX idx_assessment_evidence_session
    ON assessment_evidence(session_id, item_id);
CREATE TRIGGER trg_snapshot_immutable
BEFORE UPDATE ON assessment_item_snapshots
BEGIN
    SELECT RAISE(ABORT, 'assessment snapshots are immutable');
END;
CREATE TRIGGER trg_evidence_immutable
BEFORE UPDATE ON assessment_evidence
BEGIN
    SELECT RAISE(ABORT, 'assessment evidence is immutable');
END;
CREATE INDEX idx_mastery_obs_concept
    ON mastery_observations(student_id, concept_ref);
CREATE INDEX idx_adaptive_plans_student
    ON adaptive_plans(student_id, created_at_ms);
CREATE INDEX idx_tutor_turns_student
    ON tutor_turns(student_id, question_digest, turn_index);
CREATE TRIGGER trg_tutor_turns_immutable
BEFORE UPDATE ON tutor_turns
BEGIN
    SELECT RAISE(ABORT, 'tutor turns are immutable');
END;
PRAGMA writable_schema=OFF;
DELETE FROM "sqlite_sequence";
INSERT INTO "sqlite_sequence" VALUES('circuits',1);
INSERT INTO "sqlite_sequence" VALUES('circuit_versions',1);
COMMIT;

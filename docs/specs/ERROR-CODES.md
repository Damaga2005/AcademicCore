# SPDX-License-Identifier: MIT
# AcademicCore Error Code Registry (D2 implementation, F15)

Format `AC-<AREA>-<NNN>`. Codes are unique and stable across releases;
message text may change. Codes are the consumer API, messages are prose.

Areas: `VAL` validation, `DOM` domain, `CFG` configuration, `UNS`
unsupported, `SER` serialization, `VER` version, `SEC` security, `APP`
application, `ADP` adapter, `INF` infrastructure, `INT` integration,
`OK` success milestones; F4.1: `ACD` academic management, `MIG` legacy
data migration, `ICS` calendar interchange; CI-16: `LIM` size limits.

| Code | Meaning | Severity | Recoverability | Public | Since |
|:---|:---|:---:|:---:|:---:|:---:|
| AC-VAL-001 | invalid input value | WARNING | RECOVER | yes | F15 |
| AC-DOM-001 | domain invariant violation | ERROR | RECOVER | yes | F15 |
| AC-CFG-001 | bad settings / wiring | ERROR | CONFIG_CHANGE | yes | F15 |
| AC-UNS-001 | out-of-scope request | WARNING | CONFIG_CHANGE | yes | F15 |
| AC-SER-001 | invalid serialization payload | ERROR | NONE | yes | F15 |
| AC-SER-002 | schema mismatch (unrecognized format) | ERROR | CONFIG_CHANGE | yes | F15 |
| AC-VER-001 | version mismatch (different engine version) | ERROR | CONFIG_CHANGE | yes | F15 |
| AC-SEC-001 | rejected payload / policy denial (private detail) | ERROR | NONE | generic only | F15 |
| AC-APP-000 | generic application failure (fallback) | ERROR | RECOVER | yes | F15 |
| AC-APP-001 | orchestration failure | ERROR | RECOVER | yes | F15 |
| AC-ADP-001 | external tool / adapter failure | ERROR | RETRY | yes | F15 |
| AC-INF-001 | storage / spawner / IO failure | ERROR | RETRY | yes | F15 |
| AC-INT-001 | internal invariant violated (bug) | ERROR | NONE | yes | F15 |
| AC-OK-001 | operation completed | INFO | NONE | yes | F15 |
| AC-ACD-001 | academic management operation refused | ERROR | RECOVER | yes | F4.1 |
| AC-ACD-002 | unknown academic entity (subject, term, task, space...) | WARNING | RECOVER | yes | F4.1 |
| AC-ACD-003 | integrity guard (duplicate / still referenced); also storage guards that refuse to delete an entity with dependent content (e.g. a Circuits project with circuits/calculations/attachments) | WARNING | RECOVER | yes | F4.1, F15 |
| AC-ACD-004 | invalid academic value (state, category, weight, URL...) | WARNING | RECOVER | yes | F4.1 |
| AC-MIG-001 | migration failed; target left unchanged (rolled back) | ERROR | RETRY | yes | F4.1 |
| AC-MIG-002 | legacy source is not a valid/consistent SQLite database | ERROR | CONFIG_CHANGE | yes | F4.1 |
| AC-MIG-003 | legacy schema revision not supported | ERROR | CONFIG_CHANGE | yes | F4.1 |
| AC-MIG-004 | snapshot of the target required before applying | ERROR | CONFIG_CHANGE | yes | F4.1 |
| AC-MIG-005 | migration cancelled; target left unchanged | INFO | RETRY | yes | F4.1 |
| AC-MIG-006 | post-migration validation failed | ERROR | NONE | yes | F4.1 |
| AC-SEC-002 | path escapes the allowed root (refused) | ERROR | NONE | generic only | F4.1 |
| AC-SEC-003 | archive rejected (zip slip / bomb / limits / hash) | ERROR | NONE | generic only | F4.1 |
| AC-ICS-001 | calendar file rejected (format or limits) | WARNING | CONFIG_CHANGE | yes | F4.1 |
| AC-SYN-001 | sync snapshot/resource rejected (schema, hash, limits) | ERROR | NONE | generic only | F13-ext |
| AC-SYN-002 | cloud unavailable/offline (retry, local intact) | ERROR | RETRY | generic only | F13 |
| AC-SYN-003 | cloud auth/permission refused (no secrets in logs) | ERROR | CONFIG_CHANGE | generic only | F13 |
| AC-SYN-004 | cloud write conflict (remote changed since read) | ERROR | RETRY | generic only | F13 |
| AC-TUT-001 | invalid LLM output (not parseable JSON) | ERROR | NONE | yes | F12 |
| AC-TUT-002 | schema validation failed | ERROR | NONE | yes | F12 |
| AC-TUT-003 | claim unverified or rejected by the solver | WARNING | RECOVER | yes | F12 |
| AC-TUT-004 | policy rejected (socratic reveal too early) | WARNING | RECOVER | yes | F12 |
| AC-TUT-005 | LLM unavailable (LLM=OFF or no provider) | INFO | RETRY | yes | F12 |
| AC-TUT-006 | provider error or timeout | ERROR | RETRY | yes | F12 |
| AC-SIM-001 | circuit has no unique solution in this analysis (singular/inconsistent; causes from the electrical DRC); proposes, from the DRC, a 1 GΩ resistor to ground or a 1 mΩ series resistor (`arreglos`, never applied automatically) | ERROR | RECOVER | yes | CI-6 |
| AC-SIM-002 | Newton does not converge for the operating point, not even with pnjlim, .nodeset, GMIN stepping or source stepping; proposes a 4× longer Newton plus the DRC fixes (`arreglos`) | ERROR | RECOVER | yes | CI-6 |
| AC-SIM-003 | simulation time budget exhausted (timeout); suggests fewer samples/points or ngspice; TRAN, extended MC, exact AC, WORST and PARAM families can be resumed from the saved state | ERROR | RETRY | yes | CI-6 |
| AC-SIM-004 | simulation cancelled by the user (resumable like AC-SIM-003 when the analysis keeps state) | INFO | NONE | yes | CI-6 |
| AC-SIM-005 | transient minimum time step reached without meeting the tolerance (discontinuities, switches with Ron = 0); proposes Gear/BE or a smaller maximum step (`arreglos`) | ERROR | RECOVER | yes | CI-6 |
| AC-SIM-006 | numerical (trapezoidal) oscillation in the transient: raised when the second path fails, or (2026-12-02) when the fixed-step TR Newton diverges in a chunk that BE integrates (a diode turning off, discontinuous conduction); otherwise returned as a warning in `medidas["avisos"]`; proposes BE/Gear or a smaller step (`arreglos`) | ERROR | RECOVER | yes | CI-6 |
| AC-SIM-007 | electro-thermal coupling `Tj = Ta + Rθ·P` (OP `acoplo_termico`) has no reachable solution: with every relaxation ω the junction temperature exceeds `t_max` (possible thermal runaway or an operating point above the cap; neither is asserted, nor that no point exists), or no ω converges (model invalid on the path, OP not converging, iterations exhausted; no runaway claimed) | ERROR | RECOVER | yes | CI-7 |
| AC-LIM-001 | a size limit was reached (components, nodes, sweep points, samples, iterations, file bytes, JSON or block depth, expression length); the message names the limit and what to do (only the program's own text, marked with `errors.limite_superado`; path-like tokens removed, 400 characters at most) | WARNING | CONFIG_CHANGE | yes | CI-16 |

Engine status enums map to sub-codes: `AC-DOM-…` + `status.value`
(e.g. `ControlStatus.DIVERGED`, `ACStatus.SINGULAR`, replay
`EQUIVALENT / RESULT_DIFFERS / VERSION_MISMATCH / SCHEMA_MISMATCH /
INVALID_SERIALIZATION`). Solver math outcomes stay typed statuses in
result objects, never bare raises (D2 §7–§8).

Wire form: schema `d2-error/1` (closed keys `error_code, category,
message, severity, recoverability, context, cause_code?, schema_version`;
no tracebacks, exception objects, class paths, or private-code internals).

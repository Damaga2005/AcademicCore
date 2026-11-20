# Quality Gate: F8-N — Netlist parameter envelopes (opt-in `engcircuit/8.0`)

- **Phase**: F8-N (incremental, after F8-E/F8-G), 2026-11-19.
- **Scope**: close the documentation gap of `GATE-F8E.md` §26 (a plain netlist
  dropped the control parameters of the E/G/H/F dependent sources) with an
  **opt-in** writer/reader that carries exactly the `*@` envelopes already
  defined by `to_storage()`. NO change to the default netlist bytes, NO change
  to `version_de()` / `TIPOS_7`, NO change to the certified solver math
  (`mna`, `ac`, `newton.py .param`), NO new component type, NO inference.
- **Files (tracked modifications)**: `src/academic_core/domain/circuits/
  circuit.py`, `docs/labs/CIRCUITS_LAB.md`.
- **Files (new)**: `tests/test_f8e_netlist_parameters.py` (30 tests),
  this doc.
- **Explicitly out of scope / untouched**: `GATE-F8E.md`, other gates, other
  source files, other tests, `CHANGELOG`, git history. `test_f8e_netlist_limitation.py`
  stays true and unmodified.
- **Status**: VERIFIED locally on the targeted suites below. Committed in
  `5924a1d2` and pushed; the full suite was intentionally not run.
- **Post-commit fix (2026-11-20)**: the version token is now the **last**
  bracket of the header, not the first. A circuit named `a[1]]b` previously
  made `from_netlist()` read `1` as a version and fail closed; regression
  pinned in `test_f8e_netlist_parameters.py`. No default-format bytes changed.

---

## 1. The gap and the contract

`GATE-F8E.md` §26 declared that no netlist import/export format for
dependent-source control parameters was designed, and that a parser meeting
a dependent source without its control data had no defined behavior (no
inference, no silent acceptance). F8-E's own
`tests/test_f8e_netlist_limitation.py` asserts that E/G/H/F lose their
`parameters` through the plain netlist.

F8-N closes **only** the representation half of that gap:

> A caller may opt in to a netlist that round-trips every component's
> `parameters` / `metadata` and the circuit's global `parametros`, using the
> very `*@` comment envelopes that `to_storage()` has always emitted, and
> `from_netlist()` reads them back with strict, fail-closed validation.

The solver-side behavior for a *parameterless* dependent remains unchanged:
`build_mna_problem` still raises `InvalidCircuitError`. The gap in solver
acceptance is not papered over — the new mode simply makes it possible to
carry the data that the solver requires.

## 2. Design decisions (and why)

1. **Default bytes are sacred (H3).** `to_netlist()` gained an optional
   `include_parameters: bool = False`. With the default argument its output is
   byte-for-byte the historical deck: `version_de()` header (`6.0`/`7.0`),
   no `*@` lines. The golden strings in `test_eng_circuit.py:21`,
   `test_circuits_ci6_linea_ideal.py:481,486` and
   `test_circuits_ci15_migracion_backup.py:297` are unchanged and pass.
2. **New constant, no auto-selection.** `CIRCUIT_VERSION_8 = "engcircuit/8.0"`
   is added beside `6.0`/`7.0`. `TIPOS_7` and `version_de()` are NOT touched:
   the 8.0 header appears only when the caller explicitly asks for it. This
   keeps every stored digest and every `engcircuit/6.0` document stable.
3. **One envelope writer.** `_storage_extras()` is the single source of truth
   for the `*@ <REF> {...}` / `*@param {...}` lines. Both `to_storage()` and
   `to_netlist(include_parameters=True)` call it, so the two writers cannot
   drift. The only difference between their outputs is the header version
   token; all envelope lines are byte-identical.
4. **`from_netlist()` captures the version** that was formerly discarded from
   the `* name [engcircuit/X.0]` header. Accepted: `6.0`, `7.0`, `8.0`, and
   **no tag** (treated as legacy `6.0`). Any other token raises `CircuitError`.
5. **Legacy behavior is frozen.** For `6.0`/`7.0` decks (including a storage
   text handed directly to `from_netlist`), every `*` line is skipped exactly
   as before; envelope decoding remains `from_storage`'s job. That is why the
   limitation test file needs no edit.
6. **Strict 8.0 mode fails closed, without inference.** Only for header `8.0`,
   the reader decodes `*@` envelopes with the existing `_dec()` and supplies
   `parameters` / `metadata` to `Component`. It raises `CircuitError` when:
   - an E/G lacks a non-empty string `cp` and `cn`, or an H/F lacks a
     non-empty string `control_ref`;
   - an envelope's JSON is malformed (or not the `{"p":…,"m":…}` shape);
   - two envelopes name the same ref;
   - an envelope names a ref with no component in the deck;
   - `*@param` is malformed.
   A dependent source with no envelope is a missing-envelope error — never a
   guessed parameter set.
7. **Control strings are opaque and verbatim.** `control_ref` is preserved
   exactly (including `T1:1` / `T1:2` transformer legs and letter case), and
   `cp` / `cn` are arbitrary net-name strings. The parser does not uppercase,
   resolve or validate them against topology; the MNA engines decide what a
   control means (they already do their own `.upper()` lookups and leg
   handling). This is deliberate: validating `"T1:1"` as if it were a plain
   component ref would incorrectly reject a supported F8-G case.
8. **Solver math untouched.** No file under `mna/`, `ac/` or `newton.py` was
   modified; the `.param` text format is unchanged.

## 3. Scope / evidence matrix

| Scope item | Implementation | Domain / assumption | Tests | Independent evidence | Result |
|---|---|---|---|---|---|
| Default netlist bytes unchanged | `to_netlist(False)` keeps `version_de()` header, no `*@` | H3; goldens | `test_default_netlist_byte_identical_and_parameter_free`, `test_default_version_is_still_6_or_7_not_8`, `test_storage_output_still_byte_compatible` | golden strings in 3 pre-existing files | PASS |
| Opt-in 8.0 header + envelopes | `to_netlist(True)` | `CIRCUIT_VERSION_8`, only on explicit call | `test_envelope_bytes_identical_to_storage`, `test_repeated_write_is_deterministic` | byte-diff against `to_storage()` (same helper) | PASS |
| E/G/H/F parameter roundtrip | `from_netlist` strict decode | `cp`/`cn` or `control_ref` | `test_dependent_parameters_roundtrip_all_four_kinds`, `test_control_ref_verbatim_including_transformer_leg_and_case`, `test_cp_cn_are_arbitrary_net_names` | re-write equals original (metamorphic) | PASS |
| Diode / Z / global params | same envelope path | `Quantity` via `_enc`/`_dec` | `test_diode_and_z_parameters_roundtrip_in_new_mode`, `test_global_parametros_roundtrip_in_new_mode`, `test_from_storage_still_works_for_legacy_6_deck` | re-write equals original | PASS |
| Fail-closed rejections | strict validation | CircuitError, no inference | 12 rejection cases (missing envelope, 5 control-data variants, malformed JSON, non-object `p`, duplicate, unknown ref, unknown version, malformed `*@param`) | negative tests produce typed errors | PASS |
| Legacy limitation preserved | strict = 8.0 only | legacy `6.0`/`7.0` skip `*` | `test_legacy_6_deck_still_loses_parameters_and_solver_rejects`, `test_legacy_deck_ignores_stray_envelope_line`, `test_no_tag_is_legacy_6_and_header_name_is_preserved` | `InvalidCircuitError` from `build_mna_problem` | PASS |
| Solver math unchanged | no solver files touched | DC/AC accept E/G/H/F | `test_solver_behaviour_unchanged_for_mna_and_ac` | original vs 8.0-roundtripped circuit give identical node voltages/phasors | PASS |

## 4. Verification actually executed

Environment: Windows / PowerShell, `PYTHONPATH=src`, `QT_QPA_PLATFORM=offscreen`.

New file alone:
```
python -m pytest tests/test_f8e_netlist_parameters.py -q -p no:cacheprovider -o addopts=''
30 passed in 0.64s
```

Targeted suite (exact command from the change mandate):
```
python -m pytest tests/test_f8e_netlist_parameters.py tests/test_eng_circuit.py `
  tests/test_eng_security.py tests/test_labs_functional.py `
  tests/test_circuits_ci4_parametros.py tests/test_circuits_ci6_linea_ideal.py `
  tests/test_circuits_ci15_migracion_backup.py tests/test_f8e_netlist_limitation.py `
  tests/test_f8f_ideal_opamp.py tests/test_f8g_twoport_transformer.py `
  tests/test_eng_persist.py tests/test_reproducibility.py `
  -q -p no:cacheprovider -o addopts=''
359 passed in 295.42s (0:04:55)
```

No default-format golden was changed. No commit, no push, no full-suite run.

## 5. What remains declared / not proven

- The new mode is **opt-in**: existing callers (UI, services, digests,
  `newton.py`) keep writing/reading the old deck and see no behavioral change.
- Only the targeted suites above were executed; the rest of the repository's
  test suite was not run in this slice. No claim of whole-suite passing is made.
- Roundtrip equality is proven for the named component kinds (E/G/H/F, D, Z),
  global `parametros`, `Quantity`-valued parameters and the tested
  transformers-leg / case strings. Other `metadata` shapes ride the same
  generic `_enc`/`_dec` path but are not individually enumerated here.
- `control_ref` target validity (which component/winding a control refers to)
  is intentionally **not** checked at parse time; it remains the MNA engines'
  responsibility (with their existing T/D/Q/M/J rules). A malformed control
  therefore fails at analysis time, not at netlist parse time.
- No external solver (ngspice) was involved; the "no solver behavior change"
  evidence is differential between the original in-memory circuit and its
  8.0-roundtripped copy through the certified `mna` and `ac` entry points.

# Global rules for AI coding agents

These rules apply to every change in AcademicCore, across all Labs, modules, tests, documentation, and tooling.
## Evidence before claims

1. **A passing example is evidence for that example, not proof of the whole feature.** Never infer exhaustive coverage, general correctness, or production readiness from a handful of passing tests, the number of tests, module count, line coverage, or the mere existence of an implementation.
2. **Bound every claim to its evidence.** Distinguish explicitly between implemented, partially implemented, tested on named cases, verified under stated assumptions, exhaustively enumerated within a defined finite scope, and not verified. Never label a feature "complete", "certified", "fully covered", or "100% solid" unless the scope and evidence actually justify that exact claim.
3. **Inventory the scope before claiming coverage.** For each feature, enumerate relevant operations, modes/modalities, public entry points, input classes, assumptions, and known limitations. Compare the inventory against implementation, tests, documentation, and CI. Missing or unclassified items remain gaps; do not silently omit them.
4. **Test the domain, not just the happy path.** Where applicable, cover normal cases, boundaries, invalid inputs, singularities, domain restrictions, assumptions, degeneracies, precision/rounding, numerical stability, and error/fallback paths. State which dimensions do not apply and why.
5. **Use independent evidence when correctness matters.** Do not validate an algorithm only with the same algorithm or assumptions that produced its answer. Choose appropriate independent oracles, mathematical identities/invariants, property-based or metamorphic tests, generated cases, differential tests, and mutation tests. Explain the limits of each technique; none alone proves universal correctness. These techniques complement, and never replace, the engine-vs-official-solution validation required by rule 11.
6. **Fail closed when verification is inconclusive.** A verifier must not turn sampling, plausible output, or an exception into proof. If a property cannot be established, report it as unverified or fail conservatively; never silently upgrade uncertainty to success.
7. **Make coverage gates honest.** A certification/audit gate must fail when required inventory items lack tests/evidence, when checks fail, or when relevant CI has not passed. Report counts separately: in-scope, tested, passed, failed, untested/unverified, and excluded (with rationale). A historical gate or a passing subset is not evidence for newly added scope.
8. **Keep documentation synchronized with reality.** Update the canonical inventory/coverage catalogue, roadmap, feature docs, and test evidence when scope or status changes. Do not change documentation to make an incomplete implementation appear complete. Preserve explicit partial, pending, blocked, and unverified states.
9. **Run and report reproducible checks.** State exact commands and actual results. Do not claim tests or CI passed unless they were executed and their results observed. Distinguish local checks from CI, and passing checks from failed, cancelled, skipped, or unavailable checks.
10. **Audit the claim as well as the code.** For each completion claim, ask: "What precisely is included? What evidence would falsify this? Which cases are still untested? Is the verifier independent? What do we not know?" Narrow the claim or add evidence accordingly.
11. **Validate the engine against official solved problems, run through the engine itself.** Every Lab's engine must be validated with real exercises/exams that have an official solution (official exam papers, textbook or course solutions, published answer keys). The validation tests must:
    - feed each exercise to the engine (its public entry points, not a re-implementation, hand-computed shortcut, or mocked result) and let the engine produce the answer;
    - compare the engine's output with the official answer and fail on any mismatch, within a documented tolerance for numeric results (state the tolerance and why);
    - record for each case the source (exam/paper/edition/year/exercise number), the official answer, the engine's answer, and pass/fail, in a traceable catalogue;
    - never copy the official answer into the engine, special-case an exercise, or generate the expected value with the engine under test (the expected value must come from the official source);
    - **the engine solves the exam; the test only checks it.** The test may only transcribe the statement (the circuit/figure as drawn, the given data in their units, what is asked) and the official answer, then compare. It must not do any part of the solution: no derived inputs (areas from dimensions, constants from other data, temperatures deduced from kT/q, differences of given voltages), no equations written by hand for the engine to solve, no arithmetic on the engine's outputs to reach the asked quantity, no searches/bisections/sweeps, and no numeric values chosen to stand in for a symbolic answer. If the engine cannot produce the asked quantity from the statement, extend the engine or catalogue the item as **partial** (the test still does part of the work) or **unsupported**; partial items never count as solved by the engine;
    - report exercises the engine cannot solve or gets wrong as failed/unsupported gaps, never skip, drop, or reword them to pass; count them separately (in-scope, solved and matching, mismatching, unsupported, excluded with rationale);
    - not be described as proving general correctness: a matching set validates only those named exercises (see rules 1-2).

## Required workflow

- Inspect the existing architecture, canonical scope catalogue, relevant implementation, tests, docs, and CI before editing.
- Create or update a traceable matrix: scope item → implementation → assumptions/domain → tests → independent evidence (where applicable) → latest result → status/gap.
- Implement one coherent slice at a time; add regression tests for the discovered defect and tests for relevant boundaries and counterexamples.
- Run only the tests affected by the change. Do not run the full suite locally (it takes about 8 h); CI (`ci.yml`) runs it only on pushes to `main` and PRs to `main`, without the `external` tests, and not at all for commits marked `[skip ci]`; do not cite CI for a commit whose run you have not seen. If any required check cannot be run or fails, say so plainly and leave certification unresolved.
- For engine work, add or update official-solution validation cases (rule 11) and run them through the engine; report matches and mismatches against the official answers.
- Review changes for unintended cross-Lab edits. Do not modify another Lab's documentation or behavior without explicit scope.
- Finish with a concise evidence-based report: changes, exact checks and outcomes, remaining gaps, and what is **not** proven.

## New interface (QML)

The QML app lives on `ui/qml-base`. Before touching it read `docs/ux/ESTADO_APP_QML.md` (what exists, gaps, branch state) and `docs/ux/COMO_SE_TRABAJA_QML.md` (architecture, step-by-step workflow, pitfalls, test commands).

## Commands

PowerShell, from the repository root:

```powershell
$env:PYTHONPATH='src'; $env:QT_QPA_PLATFORM='offscreen'
python -m pytest tests/<affected_file>.py -q   # affected tests
python -m pytest tests/test_architecture.py -q # architecture boundaries
python -m compileall -q src
python tools/signals_cert_gate.py              # SignalsLab gate
```

CI definition: `.github/workflows/ci.yml` and `digital.yml`. More pytest markers: `docs/testing/TEST-SUITE.md`.

## Module organization (all Labs)

- Name new engine/UI modules after the topic they implement (e.g. `contact_scheduling.py`, `aero_orbit_geometry.py`), never after waves/layers ("oleadas") or implementation order. Wave/layer provenance goes only in comments/docstrings inside the file and in docs/commits, never in filenames.
- One coherent topic per file. When a file mixes unrelated subsystems, split it into topic modules instead of growing a catch-all mega-file.
- When splitting an existing file, leave a compatibility shim in the original module re-exporting the names other code and tests import, update internal imports in the same change, and verify with the affected test suites and the affected Lab's certification gates (`tools/*_cert_gate*.py`), where it has any.
- This applies to every Lab/subject, not only AerospaceLab.

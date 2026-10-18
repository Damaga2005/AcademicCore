# Global rules for AI coding agents

These rules apply to every change in AcademicCore, across all Labs, modules, tests, documentation, and tooling. Read and follow them before coding, reviewing, testing, or declaring work complete.

## Evidence before claims

1. **A passing example is evidence for that example, not proof of the whole feature.** Never infer exhaustive coverage, general correctness, or production readiness from a handful of passing tests, the number of tests, module count, line coverage, or the mere existence of an implementation.
2. **Bound every claim to its evidence.** Distinguish explicitly between implemented, partially implemented, tested on named cases, verified under stated assumptions, exhaustively enumerated within a defined finite scope, and not verified. Never label a feature "complete", "certified", "fully covered", or "100% solid" unless the scope and evidence actually justify that exact claim.
3. **Inventory the scope before claiming coverage.** For each feature, enumerate relevant operations, modes/modalities, public entry points, input classes, assumptions, and known limitations. Compare the inventory against implementation, tests, documentation, and CI. Missing or unclassified items remain gaps; do not silently omit them.
4. **Test the domain, not just the happy path.** Where applicable, cover normal cases, boundaries, invalid inputs, singularities, domain restrictions, assumptions, degeneracies, precision/rounding, numerical stability, and error/fallback paths. State which dimensions do not apply and why.
5. **Use independent evidence when correctness matters.** Do not validate an algorithm only with the same algorithm or assumptions that produced its answer. Choose appropriate independent oracles, mathematical identities/invariants, property-based or metamorphic tests, generated cases, differential tests, and mutation tests. Explain the limits of each technique; none alone proves universal correctness.
6. **Fail closed when verification is inconclusive.** A verifier must not turn sampling, plausible output, or an exception into proof. If a property cannot be established, report it as unverified or fail conservatively; never silently upgrade uncertainty to success.
7. **Make coverage gates honest.** A certification/audit gate must fail when required inventory items lack tests/evidence, when checks fail, or when relevant CI has not passed. Report counts separately: in-scope, tested, passed, failed, untested/unverified, and excluded (with rationale). A historical gate or a passing subset is not evidence for newly added scope.
8. **Keep documentation synchronized with reality.** Update the canonical inventory/coverage catalogue, roadmap, feature docs, and test evidence when scope or status changes. Do not change documentation to make an incomplete implementation appear complete. Preserve explicit partial, pending, blocked, and unverified states.
9. **Run and report reproducible checks.** State exact commands and actual results. Do not claim tests or CI passed unless they were executed and their results observed. Distinguish local checks from CI, and passing checks from failed, cancelled, skipped, or unavailable checks.
10. **Audit the claim as well as the code.** For each completion claim, ask: "What precisely is included? What evidence would falsify this? Which cases are still untested? Is the verifier independent? What do we not know?" Narrow the claim or add evidence accordingly.

## Required workflow

- Inspect the existing architecture, canonical scope catalogue, relevant implementation, tests, docs, and CI before editing.
- Create or update a traceable matrix: scope item → implementation → assumptions/domain → tests → independent evidence (where applicable) → latest result → status/gap.
- Implement one coherent slice at a time; add regression tests for the discovered defect and tests for relevant boundaries and counterexamples.
- Run targeted tests, then the applicable broader suite and CI. If any required check cannot be run or fails, say so plainly and leave certification unresolved.
- Review changes for unintended cross-Lab edits. Do not modify another Lab's documentation or behavior without explicit scope.
- Finish with a concise evidence-based report: changes, exact checks and outcomes, remaining gaps, and what is **not** proven.

**Default rule:** no evidence, no claim. Passing tests prove only what they actually exercise.

# POLICY-PRECISION-BENCHMARK — Standing rule for precision asserts and wall-clock benchmarks

> **Status**: standing policy (documentation/control slice; no engine or test-body changes).
> **Scope**: every gate that records a precision tolerance or a wall-clock timing number.
> **Authority**: this document records policy only. It does not create, weaken, or re-baseline any
> certified tolerance, and it does not change any engine. Historical gate verdicts stay intact.

## 1. Standing rule

1. **Wall-clock numbers are diagnostics, never certification gates.** A timing printed or recorded in
   a gate is evidence about one run on one machine. It is not a correctness proof, not a coverage
   proof, and not a release condition. A slow run never, by itself, makes a gate fail.
2. **Thresholds are never relaxed to green.** If a timed test has a wall-clock assert, the assert is
   either (a) an explicitly diagnostic, runner-sensitive test marked `perf` (registered in
   `pyproject.toml` as "timed, runner-sensitive; explicit runs, thresholds never relaxed to green"),
   or (b) outstanding debt recorded as such. Nobody edits a `timings[...] < X` bound downward/upward
   to make a red run pass. To retire a wall-clock assert, remove it from the certification path —
   do not loosen it.
3. **Precision asserts are a separate, immutable class here.** Absolute/relative numeric tolerances
   (for example `1E-28` backward error, `1E-40`/`1E-45` power identities, PSD/tolerance pins) certify
   numerical correctness and are **not** performance thresholds. This policy slice must not touch,
   relax, or re-baseline any of them. They are governed by their own gates and by rule 11 of
   `AGENTS.md` (official-solution validation through the engine).
4. **New timing thresholds must declare hardware and stay non-normative.** Any newly introduced
   timing number must be accompanied by the exact hardware/runtime context (CPU, OS, Python/runtime
   version) and an explicit `diagnostic — not a gate` label. It may never be promoted into a
   pass/fail certification condition by a later edit without a new, separately justified slice.

`pyproject.toml` (`[tool.pytest.ini_options]`, lines 34-46) registers `perf` and `slow`. `perf` marks
runner-sensitive timed tests; `slow` marks minutes-long tests. Neither registration implies a
relaxation of any numeric tolerance.

## 2. Inventory — resolved items

These were raised as precision/benchmark debt in earlier gates and are **already resolved** upstream.
They are recorded here for completeness; no further action is taken in this slice.

| Item | Original concern | Resolution / evidence | Status |
|:---|:---|:---|:---|
| F8-D4 trig precision | Two `pf == 1` / metamorphic asserts at `1E-28` reported as pre-existing in `GATE-F8K.md` §10/§14 | Fixed upstream; `GATE-F8L.md:169-170` records "two pre-existing F8-D4 precision asserts were already fixed upstream (verified passing)". `tests/test_f8d4_ac_power.py` now uses `1E-40`/`1E-45`. | RESOLVED (upstream) |
| F8-J scalability bench | `test_scalability_benchmark` timing | Already diagnostic: no wall-clock assert. Timing is printed/recorded only. | RESOLVED (diagnostic) |
| F8-G perf scaling | `test_perf_f8g_scales` timing | Already diagnostic: no wall-clock assert; load-sensitivity documented, passes in isolation. | RESOLVED (diagnostic) |

## 3. Inventory — remaining wall-clock asserts (3)

These are the only remaining timed tests with wall-clock bounds in the audited set. They are all
`perf`-classified runner-sensitive tests; their thresholds are left numerically intact.

| # | Test | Location | Wall-clock assert | Marker before slice | Marker after slice |
|:-:|:---|:---|:---|:---|:---|
| 1 | `test_sweep_n_scales` | `tests/test_f8d5_impedance.py:686-701` | `assert timings[64] < 120` | none (unmarked) | `@pytest.mark.perf` (added in this slice) |
| 2 | `test_performance_split_scales` | `tests/test_f8d7_ac_thevenin_norton.py:699-712` | `assert timings[64] < 120` | none (unmarked) | `@pytest.mark.perf` (added in this slice) |
| 3 | `test_generality_sweep_both_modes` | `tests/test_f8d2_complex_solver.py:797-818` | `assert timings[("exact",64)] < 90` and `timings[("hp",64)] < 90` | already `@pytest.mark.perf` | unchanged |

Note on item 3: the `backward_error <= Decimal("1E-28")` assert inside the same function is a
**precision** assert, not a wall-clock assert. It is explicitly out of scope and untouched by this
slice. The `perf` marker classifies the runner sensitivity of the timing, not the numeric pin.

**Marker-control note.** The marker is applied as a per-test decorator to items 1 and 2 only (not as a
module-wide `pytestmark`), because these two files contain 90 and 46 tests respectively and the
other tests are not timed. `test_d5_contracts.py::test_perf_tests_carry_perf_marker` requires a
module-level `pytestmark = pytest.mark.perf` string in each file it lists in `PERF_FILES`; extending
that list with these two files would therefore either fail that contract (per-test decorators only)
or over-mark every test in both files as `perf` (module-level marker). Neither outcome is acceptable,
so `PERF_FILES` is intentionally left unchanged. Registration of the `perf` marker is already
verified by `test_d5_contracts.py::test_all_used_marks_are_registered`. If a future slice wants these
files in `PERF_FILES`, it must first generalize that contract to accept per-test decorators — a
separate, declared change, not a side effect of this policy slice.

## 4. Precision asserts — explicitly out of scope and immutable

The following numeric pins are *not* performance thresholds and are untouched here:

- `tests/test_f8d2_complex_solver.py:816` — `backward_error <= Decimal("1E-28")` (HP solver pin).
- `tests/test_f8d4_ac_power.py` — `1E-40` / `1E-45` power/trig identities (upstream fix).
- `GATE-F8O.md` certified pins — `uc = 0.22360679774997896`, `k = 1.959964`, `t₅ = 2.570582`,
  `ν_eff = 125`, divider `c = -0.0025`, pole FD `4E+18`, negative-variance `-6E-9`.

Any change to these requires its own precision-upgrade slice with official-oracle evidence and
explicit re-baselining, not a benchmark/marker edit.

## 5. Consequences for gates

- A gate that records a wall-clock number must label it diagnostic and cite this policy.
- A gate may not cite a timing to block certification, nor silently drop a timing that failed.
- This policy closes the INFO item recorded in `GATE-F8K.md` §14 (lines 240-242); the historical
  finding itself is preserved in that gate.

## 6. Cross-references

- `docs/gates/POLICY-GUM-FLOAT-BOUNDARY.md` — float-kernel boundary policy (F8-O / gum.py).
- `docs/gates/GATE-F8K.md` §11 (diagnostic benchmarks) and §14 (INFO finding).
- `docs/gates/GATE-F8L.md:169-170` (F8-D4 precision asserts resolved upstream).
- `docs/gates/GATE-F8O.md` (diagnostic performance section, registered markers).
- `pyproject.toml` lines 34-46 (marker registry); `tests/test_d5_contracts.py` (marker contracts).

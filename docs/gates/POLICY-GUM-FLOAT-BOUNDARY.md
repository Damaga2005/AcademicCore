# POLICY-GUM-FLOAT-BOUNDARY — float kernels inside the wrapped GUM engine

> **Status**: standing policy (documentation/control slice; no changes to `gum.py` or `metrology/`).
> **Authority**: this document records and constrains the existing D-R2 boundary. It does not replace,
> re-implement, or re-baseline any kernel. Historical gate verdicts stay intact.

## 1. Restated boundary (F8-O D-R2)

The certified design rule for the GUM engine (`src/academic_core/domain/circuits/gum.py`) and its F8-O
metrology wrapper is:

1. **`Decimal` at every public boundary.** All measurement values entering or leaving the engine and
   the `metrology/` wrapper are `Decimal`.
2. **float is confined to kernels.** Binary floating point is permitted only inside the numerical
   kernels enumerated in §2, never on measurement values at the public interface.
3. **Wrapped, not copied.** `metrology/o2_propagate.py` wraps `gum.evaluate_gum`; it never duplicates a
   second GUM implementation. There is exactly **one** engine (F7-B7 closure kept).
4. **Single source of truth.** No new GUM/solver/Student-t implementation may be introduced in
   `metrology/`, `lab/`, or elsewhere; a change belongs inside `gum.py` only.

F8-O's `GATE-F8O.md` (Known Limitations) declares these kernels "explicit future work, not hidden
debt". This policy makes that boundary explicit and sets the conditions under which a future kernel
change could be attempted. It does not authorize such a change.

## 2. Kernel-family inventory (exact `gum.py` sites)

Six float kernel families remain inside `gum.py`. Line references are to the file as of this slice.

| # | Family | `gum.py` lines | What uses float here |
|:-:|:---|:---|:---|
| 1 | Jacobi eigensolver | `47-120` (`jacobi_eigenvalues`) | `matrix: list[list[float]]`, `tol: float = 1e-15`, 50 sweeps; eigenvalues returned as floats. |
| 2 | betacf / ibeta / Student-t / NormalDist | `141-254` | `betacf` (141-178, Lentz, `eps=1e-15`); `ibeta` (181-198, `lgamma`/`exp`/`log`); `student_t_cdf` (201-210); `student_t_quantile` (213-248, Newton polish, `dt < 1e-12`); `_normal_inv_cdf` (251-254) delegates to `statistics.NormalDist().inv_cdf(p)`. |
| 3 | 6-dp coverage-factor display rounding | `277` | `calculate_coverage_factor` returns `Decimal(str(round(k_flt, 6)))` — `t₅ = 2.570582`, normal limit `1.959964`. |
| 4 | `math.sqrt` sites | `305-306`, `316`, `325`, `339`, `1298` | Type A `s = sqrt(var)` and `u = s/sqrt(n)` (305-306); Type B `√3` (316), `√6` (325), `√2` (339); combined standard uncertainty `uc = Decimal(str(math.sqrt(float(total_var))))` (1298). Each converts `Decimal → float → Decimal`. |
| 5 | PSD tolerance / eigenvalue validation | `730-767` (`CorrelationMatrix.validate_psd`) | Correlations converted with `float(...)` (758), Jacobi eigenvalues (759), `tol: float = 1e-7` (730, 735-741, 762-766). Non-PSD is rejected with `ValueError`, never clamped. |
| 6 | Welch–Satterthwaite accumulation / infinite dof | `1302-1316` (and serialization at `1098`, `1158`, `1172`, `1181`, `1215`, `1396`, `1407`) | `ws_denom` accumulated in float, `ui_flt`/`uc_flt` conversions, `all_infinite → float("inf")` (1312-1313), `nu_eff = uc_flt**4 / ws_denom` (1316); infinite dof serializes to the canonical string `"inf"`. |

Family 6 also includes the negative-total-variance guard at `1293-1296`, which fails closed
(`ValueError`) rather than clamping — a behavior any replacement must preserve.

## 3. Honest classification of scope

| Scope class | What it covers | This slice |
|:---|:---|:---|
| **SMALL** | Documentation and test-marker changes that leave every numeric value, engine, and assertion byte-identical. | **This slice is SMALL**: two new policy docs, one stale INFO line refreshed in `GATE-F8K.md`, one cross-reference in `GATE-F8O.md`, and two `@pytest.mark.perf` markers. No engine code, kernel, tolerance, or assert is changed. |
| **MEDIUM** | Replacing a single float kernel inside `gum.py` while keeping all public pins and display conventions, with re-validation against the official oracles in §4. | Not performed here. Would be a separate declared slice gated by §4/§5. |
| **LARGE** | A full `Decimal`-native rewrite of all six families, or any change that re-baselines certified numeric pins. | Not performed; explicitly out of scope and not claimed. |

This classification is intentionally conservative: the presence of a policy document does **not**
make any kernel replacement tolerance-neutral. Replacing any family changes rounding and therefore
changes certified pins (§5), so no code swap is a "trivial" or "neutral" edit.

## 4. Oracles and tolerances for any future replacement

A kernel change is only admissible if it is validated against **independent** references through the
engine's public entry points, with a stated, frozen tolerance:

- **F7-B7 Table G.2** (ISO/IEC Guide 98-3 coverage factors): Student-t quantiles `k` for the table
  rows; must match to the table's stated precision. Certified pins `t₅ = 2.570582`, `k = 1.959964`
  (`GATE-F8O.md` §Evidence) are included.
- **Closed-form Welch–Satterthwaite** (hand reference `ν_eff = 125` for the mixed fixture in
  `GATE-F8O.md`), plus finite/infinite/degenerate/zero-denominator branches.
- **Closed-form Type A/B identities** (`u² = 1/2, 1/3, 1/6` within `1e-15`; divider `<1e-30`/`1e-12`)
  for the `√` family.
- **PSD boundary**: an eigenvalue below `-tol` must still raise `ValueError` (no `abs()`, no clamp).

Expected values must come from the official/closed-form source, never be generated by the engine
under test (rule 11 of `AGENTS.md`). A matching set validates only those named cases.

## 5. Decision rule for any future kernel replacement

All of the following must hold; a change that fails any clause is rejected:

1. **Location**: the replacement stays inside `gum.py`. No second implementation in `metrology/`,
   `lab/`, or elsewhere; the wrapper keeps wrapping, not copying.
2. **Domain and fail-closed behavior preserved**: `total_var < 0` → `ValueError`; non-PSD → `ValueError`;
   `p ∉ (0,1)`, `ν ≤ 0`, NaN/Inf inputs → the existing INVALID/ValueError paths; `inf` dof stays
   `inf` (never a clamped large float).
3. **Re-validation**: re-run §4 oracles through the public API, record source/official/engine/pass per
   case, and state the numeric tolerance and why it is chosen. Do not relax a tolerance to pass.
4. **Conventions preserved unless explicitly changed**: `inf` degrees of freedom must keep
   serializing to the canonical string `"inf"`, and `k` must keep the single 6-decimal-place display
   rounding, unless a new slice states the convention change explicitly and updates all pins.
5. **Certified pins**: may be re-baselined **only** as a declared precision upgrade — a separate slice
   that states the new value, the official oracle, the tolerance, and the affected gates. A kernel
   swap is never "tolerance-neutral"; any pin movement is an upgrade, not a cleanup.
6. **Tolerances and wall-clock**: numeric tolerances are immutable under the precision/benchmark
   policy (`POLICY-PRECISION-BENCHMARK.md`); timing numbers remain diagnostics, never gates.

## 6. Cross-references

- `docs/gates/POLICY-PRECISION-BENCHMARK.md` — precision asserts vs. wall-clock diagnostics.
- `docs/gates/GATE-F8O.md` — §Known Limitations (D-R2 boundary), §Evidence (pins), §Architecture.
- `docs/gates/GATE-F8K.md` §11/§14 — diagnostic benchmarks and the closed INFO finding.
- `src/academic_core/domain/circuits/gum.py` — the single wrapped engine (kernel sites in §2).

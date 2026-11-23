# GATE F7-A — Simulation Runtime + Backend Foundation

## Result: PASS

- [x] Backend abstraction and NgSpiceBackend
- [x] Runtime discovery and configuration
- [x] Version/availability verification path
- [x] Isolated workspace and safe structured process arguments
- [x] stdout/stderr/exit capture
- [x] timeout and cancellation control
- [x] cleanup on normal/error/timeout paths
- [x] unit tests without ngspice
- [x] separated external integration tests
- [x] real ngspice health check: **PASS**
- [x] real failure handling: **PASS**
- [x] real timeout handling: **PASS**
- [x] real cancellation handling: **PASS**
- [x] no orphaned processes: **PASS**
- [x] F0–F6 regression remains green: **PASS**

All gates verified against real ngspice-47 Windows runtime (`ngspice_con.exe`).
F7-A is certified PASS. F7-B has not started.

## Addendum 2026-11-23 (CI-16 D4): `run()` filters the deck

A demonstrated defect: a net name with line breaks went through `Circuit.to_netlist()` into the
deck and a `.control … shell … .endc` block made ngspice 42 run a system command. `NgSpiceBackend.run`
now rejects (`deck_prohibido`, `ValueError`) control characters and any line whose first word is
`.control`, `.endc`, `.include`, `.inc`, `.lib` or `.exec`; `HEALTH_NETLIST` (a program constant)
is accepted. The unfiltered body moved to the internal `_ejecuta`, used by `health_check`.
- **Test change:** `test_real_ngspice_timeout` and `test_real_ngspice_cancellation` run their own
  `.control` loop through `_ejecuta`. What they check (timeout, cancellation, no orphan process,
  workspace removed) is the same code, unchanged.
- `test_real_ngspice_version_and_detection` and `test_real_ngspice_health_check` fail in the
  current container because it has ngspice 42 and they expect 47; they failed before this change too.
- Tests: `tests/test_circuits_ci16_ngspice_inyeccion.py`.

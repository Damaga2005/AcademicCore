# SPDX-License-Identifier: MIT
"""F9 opt-in exact linear-DC circuit answer verifier (domain, pure).

This is NOT a general circuit-grading engine. It is a deliberately narrow,
fail-closed oracle for **one** modality: a flat, linear, DC network of ideal
``R``/``V``/``I`` elements, with an answer that names quantities whose expected
values are exact node voltages / source branch currents produced by the
certified MNA solver. It is activated only by the namespaced D6 question
extension ``x-f9-sim-verify`` (no D6 schema bump, no new ``answer_spec`` keys).

Contract::

    verify_circuit_answer(
        *, netlist_ref, quantities_spec, answer_quantities,
           verification_ext, unit_of,
    ) -> SimulationOutcome

Hard rules (binding):

- Pure and deterministic: no clock, random, network, filesystem or dynamic
  execution. The solver's own provenance timestamp is never consumed; the
  trace is built only from the netlist digest, the exact MNA system, the exact
  rational solution and the exact-fraction comparison.
- Parse through the certified ``spice.parse_spice`` after prepending a title
  comment, because SPICE swallows the first non-comment line as a title.
- Fail closed: anything outside the declared domain (prohibited directives,
  ignored lines, subcircuits, non-R/V/I elements, missing ``0`` reference,
  singular/inconsistent/ill-posed systems, unmapped or malformed quantities,
  any internal exception) yields ``verdict="unsupported"`` -- never a match.
- Exact rational equality only: ``Fraction`` vs ``Fraction``; no invented
  tolerance and no float rounding. The student value is converted from its
  stated unit to base SI exactly via ``unit_of`` before comparison.
- D6 quantity names are opaque labels, not net names: the extension carries
  an explicit **flat string** ``map`` of ``name=label`` pairs separated by
  ``|`` (e.g. ``"vout=V(o)|i=I(V1)"``). The strict grammar is defined by
  ``_parse_flat_map``; duplicate names, structural whitespace and malformed
  pairs fail closed. A flat string keeps the whole extension inside D6's
  ``MAX_DEPTH=6`` canonical-bank serialization envelope.

What stays UNSUPPORTED (explicit non-goals): AC, transient, nonlinear or
dependent sources, hierarchy (``.subckt``/``X``), tolerances, and persistence
of this trace. This module does not change scored correctness for any question
that does not opt in.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.domain.circuits.circuits.spice import parse_spice
from academic_core.domain.circuits.mna.result import SolveStatus
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.units import Quantity

#: Identity of this verifier (distinct from ``f9-correct/1``).
VERIFY_ENGINE = "f9-sim-verify/1"
#: Namespaced D6 Question extension that opts a circuit question in.
EXT_KEY = "x-f9-sim-verify"

_ALLOWED_TYPES = frozenset({"R", "V", "I"})
_PROHIBITED_PREFIXES = (".INCLUDE", ".LIB", ".SUBCKT", ".ENDS", ".CONTROL")

#: Strict flat-map grammar. Names follow D6's quantity identifier shape;
#: labels are exactly ``V(<net>)`` or ``I(<ref>)``. Whitespace is admissible
#: only *inside* a label's parentheses (i.e. as part of the label itself).
_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_LABEL_RE = re.compile(r"^(V|I)\(([^()]*)\)$")


def _parse_flat_map(raw) -> dict | None:
    """Parse ``name=label|name=label``; return ``None`` for anything malformed.

    Closed grammar: one or more pairs separated by ``|``; each pair has
    exactly one ``=``; a name is a D6-style identifier; a label is exactly
    ``V(<net>)`` or ``I(<ref>)`` with a non-empty interior. No whitespace is
    stripped -- structural whitespace is rejected, interior label whitespace
    is preserved (and will still fail closed if it is not a solver label).
    Duplicate names are rejected.
    """
    if not isinstance(raw, str) or not raw:
        return None
    out: dict = {}
    for pair in raw.split("|"):
        if not pair or pair.count("=") != 1:
            return None
        name, label = pair.split("=", 1)
        if not _NAME_RE.match(name):
            return None
        m = _LABEL_RE.match(label)
        if m is None or not m.group(2):
            return None
        if name in out:
            return None
        out[name] = label
    return out or None


@dataclass(frozen=True)
class SimulationOutcome:
    """Result of one opt-in verification (all fields immutable/deterministic).

    ``verdict`` is one of ``"match"``, ``"mismatch"``, ``"unsupported"``.
    ``expected`` holds ``(name, label, exact_fraction_str, given_fraction_str,
    matched)`` tuples in sorted name order; it is empty when unsupported.
    ``trace`` holds ordered ``(step, detail)`` pairs suitable for an evidence
    record; it is never persisted by this slice.
    """

    verdict: str
    expected: tuple = ()
    mismatches: tuple = ()
    trace: tuple = ()
    diagnostics: tuple = ()
    engine: str = VERIFY_ENGINE


class _ExactObserver:
    """Captures the exact MNA system and rational solution via the public API."""

    __slots__ = ("labels", "matrix", "rhs", "status", "rank", "solution")

    def __init__(self) -> None:
        self.labels = None
        self.matrix = None
        self.rhs = None
        self.status = None
        self.rank = None
        self.solution = None

    def mna_system(self, labels, matrix, rhs) -> None:
        self.labels = tuple(labels)
        self.matrix = tuple(tuple(row) for row in matrix)
        self.rhs = tuple(rhs)

    def linear_outcome(self, status, rank, solution) -> None:
        self.status = status
        self.rank = rank
        self.solution = None if solution is None else tuple(solution)


def _unsupported(reason: str, trace: list) -> SimulationOutcome:
    steps = list(trace) + [("verdict", "unsupported")]
    return SimulationOutcome(
        "unsupported", (), (), tuple(steps), (reason,))


def _matrix_detail(obs: _ExactObserver) -> str:
    """Deterministic exact rendering of the MNA system (no floats)."""
    labels = obs.labels or ()
    matrix = obs.matrix or ()
    rhs = obs.rhs or ()
    rows = []
    for i, label in enumerate(labels):
        row = matrix[i] if i < len(matrix) else ()
        b = rhs[i] if i < len(rhs) else Fraction(0)
        cells = ",".join(str(x) for x in row)
        rows.append(f"{label}:[{cells}]={b}")
    return ";".join(rows)


def _label_dimension(label: str, unit_of):
    """Base unit matching an MNA label: node voltages in V, branch currents in A."""
    if label.startswith("V(") and label.endswith(")"):
        return unit_of("V")
    if label.startswith("I(") and label.endswith(")"):
        return unit_of("A")
    return None


def _verify(netlist_ref, quantities_spec, answer_quantities, verification_ext,
            unit_of, trace: list) -> SimulationOutcome:
    # --- extension: strict, closed shape ------------------------------------
    if not isinstance(verification_ext, dict):
        return _unsupported("extension must be a dict", trace)
    if verification_ext.get("v") != 1:
        return _unsupported("unsupported extension version", trace)
    if verification_ext.get("analysis") != "dc_op":
        return _unsupported("unsupported analysis", trace)
    mapping = _parse_flat_map(verification_ext.get("map"))
    if mapping is None:
        return _unsupported("malformed extension map", trace)
    if not isinstance(netlist_ref, str) or not netlist_ref.strip():
        return _unsupported("netlist_ref must be non-empty text", trace)
    if not isinstance(quantities_spec, (list, tuple)):
        return _unsupported("bad quantities spec", trace)
    if not isinstance(answer_quantities, dict) or not answer_quantities:
        return _unsupported("answer quantities must be a non-empty dict", trace)
    if set(mapping) != set(answer_quantities):
        return _unsupported("map keys must match answer quantity names", trace)

    # --- netlist digest (deterministic, input-only) --------------------------
    digest_src = json.dumps(
        {"netlist_ref": netlist_ref, "ext": verification_ext},
        sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(digest_src.encode("utf-8")).hexdigest()
    trace.append(("netlist_digest", digest))

    # --- reject hierarchy / file-reading directives before parsing ----------
    # parse_spice expands .subckt/X into a flat circuit, so those must be
    # rejected on the raw text, not just via InformeSpice.ignoradas.
    for raw in netlist_ref.replace("\r\n", "\n").splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        line = line.split(";", 1)[0].strip()
        if not line:
            continue
        head = line.split()[0].upper()
        if head.startswith(_PROHIBITED_PREFIXES):
            return _unsupported(f"prohibited directive: {head}", trace)
        if head.startswith("X"):
            return _unsupported("subcircuit instance not allowed", trace)

    # --- parse through the certified reader ---------------------------------
    circuit, report = parse_spice("* title\n" + netlist_ref, "f9sim")
    comps = tuple(circuit.components)
    trace.append((
        "parse",
        "components=" + ",".join(sorted(
            f"{c.ref}:{c.type.upper()}" for c in comps))
        + f"; ignored={len(report.ignoradas)}; renamed={len(report.renombrados)}"))
    if report.ignoradas:
        return _unsupported("netlist has ignored lines", trace)
    if report.renombrados:
        return _unsupported("netlist references were renamed", trace)
    if not comps:
        return _unsupported("empty circuit", trace)

    # --- restrict to flat R/V/I with a real reference -----------------------
    bad_types = sorted({c.type.upper() for c in comps} - _ALLOWED_TYPES)
    if bad_types:
        return _unsupported(
            "unsupported element types: " + ",".join(bad_types), trace)
    if "0" not in circuit.nets:
        return _unsupported("no reference net 0", trace)

    # --- solve through the public API, keeping exact fractions --------------
    obs = _ExactObserver()
    result = solve_linear_dc(circuit, observer=obs)
    trace.append(("mna_system", _matrix_detail(obs)))
    trace.append(("solve", f"status={result.status.value}; rank={obs.rank}"))
    if result.status is not SolveStatus.SOLVED:
        return _unsupported(f"solver status {result.status.value}", trace)
    if obs.labels is None or obs.solution is None:
        return _unsupported("solver produced no exact solution", trace)

    # --- exact per-quantity comparison --------------------------------------
    expected = []
    mismatches = []
    for name in sorted(answer_quantities):
        label = mapping[name]
        dim = _label_dimension(label, unit_of)
        if dim is None or label not in obs.labels:
            return _unsupported(f"unknown solver label: {label}", trace)
        exact = obs.solution[obs.labels.index(label)]
        entry = answer_quantities[name]
        if (not isinstance(entry, dict) or set(entry) - {"value", "unit"}
                or "value" not in entry):
            return _unsupported(f"bad quantity entry: {name}", trace)
        try:
            given_dec = Decimal(str(entry["value"]).strip())
        except (InvalidOperation, ValueError, AttributeError):
            return _unsupported(f"bad quantity value: {name}", trace)
        if not given_dec.is_finite():
            return _unsupported(f"non-finite quantity value: {name}", trace)
        unit = entry.get("unit", "")
        if not isinstance(unit, str):
            return _unsupported(f"bad quantity unit: {name}", trace)
        if unit and unit_of(unit).dimension != dim.dimension:
            return _unsupported(f"dimension mismatch: {name}", trace)
        given_base = Quantity(
            given_dec, unit_of(unit) if unit else dim).to_base()
        given_frac = Fraction(given_base)
        matched = (given_frac == exact)
        expected.append((name, label, str(exact), str(given_frac), matched))
        if not matched:
            mismatches.append(name)
        trace.append((
            "quantity",
            f"{name}: {label} exact={exact} given={given_frac} "
            f"match={matched}"))

    verdict = "mismatch" if mismatches else "match"
    trace.append(("verdict", verdict))
    return SimulationOutcome(
        verdict, tuple(expected), tuple(mismatches), tuple(trace), ())


def verify_circuit_answer(*, netlist_ref, quantities_spec, answer_quantities,
                          verification_ext, unit_of) -> SimulationOutcome:
    """Verify one opt-in circuit answer; fail closed on anything uncertain.

    All keyword-only. ``unit_of`` is injected (a ``parse_unit``-compatible
    callable) so the domain layer does not re-implement unit parsing. Any
    unexpected internal failure is reported as ``unsupported`` -- never as a
    match -- so a verifier defect can never be scored as a correct answer.
    """
    trace: list = []
    try:
        return _verify(netlist_ref, quantities_spec, answer_quantities,
                       verification_ext, unit_of, trace)
    except Exception as exc:  # fail closed, never a fabricated match
        return _unsupported(f"internal:{type(exc).__name__}", trace)

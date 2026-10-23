"""F8-P1 CI-12 bridge: circuit -> control transfer function.

Golden checks for the circuit-to-control transfer function bridge.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.control import plots as PLOTS
from academic_core.domain.engineering.control import stability as STAB
from academic_core.domain.engineering.control.tf import TransferFunctionTF, make_tf, tf_to_zpk
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.units import parse_quantity as q
from academic_core.domain.engineering.circuits.control_bridge import (
    ControlBridgeReport,
    circuito_a_transferencia,
)

BRIDGE_PATH = (
    Path(__file__).resolve().parents[1]
    / "src" / "academic_core" / "domain" / "engineering" / "circuits"
    / "control_bridge.py"
)


def _c(*comps):
    c = Circuit("red")
    for comp in comps:
        c.add(comp)
    return c


def _r(ref, valor, a, b):
    return Component(ref, "R", q(valor), {"1": a, "2": b})


def _l(ref, valor, a, b):
    return Component(ref, "L", q(valor), {"1": a, "2": b})


def _cap(ref, valor, a, b):
    return Component(ref, "C", q(valor), {"1": a, "2": b})


def _v(ref, valor, p, n):
    return Component(ref, "V", q(valor), {"+": p, "-": n})


def test_rc_golden():
    circ = _c(
        _v("V1", "1 V", "in", "0"),
        _r("R1", "1 ohm", "in", "out"),
        _cap("C1", "1 F", "out", "0"),
    )
    rep = circuito_a_transferencia(circ, "in", "out", "0")
    assert rep.estado == "SOLVED"
    assert rep.loop is not None
    assert isinstance(rep.loop, TransferFunctionTF)
    assert rep.loop.num.degree == 0
    assert rep.loop.den.degree == 1
    zpk = tf_to_zpk(rep.loop)
    assert len(zpk.poles) == 1
    assert abs(zpk.poles[0].re - Decimal("-1")) < Decimal("1e-9")
    # steady-state gain 1
    val = rep.loop.evaluate(Decimal(0))
    assert abs(val.re - Decimal(1)) < Decimal("1e-9")


def test_rl_divider():
    circ = _c(
        _v("V1", "1 V", "in", "0"),
        _l("L1", "1 H", "in", "out"),
        _r("R1", "2 ohm", "out", "0"),
    )
    rep = circuito_a_transferencia(circ, "in", "out", "0")
    assert rep.estado == "SOLVED"
    assert rep.loop is not None
    assert rep.loop.num.degree == 0
    assert rep.loop.den.degree == 1
    zpk = tf_to_zpk(rep.loop)
    assert abs(zpk.poles[0].re - Decimal("-2")) < Decimal("1e-9")


def test_declared_symbolic():
    circ = _c(
        Component("R1", "R", None, {"1": "in", "2": "out"}),
        _v("V1", "1 V", "in", "0"),
    )
    rep = circuito_a_transferencia(circ, "in", "out", "0")
    assert rep.estado in ("UNSUPPORTED", "INVALID_INPUT", "INVALID")
    assert rep.loop is None


def test_invalid_input():
    circ = _c(_r("R1", "1 ohm", "in", "out"))
    rep = circuito_a_transferencia(circ, "in", "out", "GND")
    assert rep.estado == "INVALID_INPUT"
    assert rep.loop is None


def test_no_float_ast():
    src = BRIDGE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            bad.append(node.value)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float":
            bad.append("float()")
    assert bad == [], bad


def test_integration_locus_routh():
    circ = _c(
        _v("V1", "1 V", "in", "0"),
        _r("R1", "1 ohm", "in", "out"),
        _cap("C1", "1 F", "out", "0"),
    )
    rep = circuito_a_transferencia(circ, "in", "out", "0")
    assert rep.loop is not None
    # routh
    rr = STAB.routh_of_tf(rep.loop)
    assert rr is not None
    # sample_locus
    sr = PLOTS.sample_locus(rep.loop)
    assert sr is not None

"""F8-P1 CI-CT-03: steady-state error due to a step disturbance at the plant
input (spec 13.3.3, "Perturbaciones").

Golden checks:
    * type 0 ``L = K/(s+1)`` -> step disturbance ``e_ss = -1/(1+K)``
      (e.g. K = 1 -> -1/2).
    * type 1 ``L = K/(s(s+1))`` -> step disturbance ``e_ss = 0``.
    * type 1 ``L = K/(s(s+1)(s+2))`` -> step disturbance ``e_ss = 0``
      (and K_v = K/2 still holds).
    * unstable closed loop ``L = K/(s(s+1)(s+2))`` with K > 6 ->
      declared, ``applicable=False``, ``e_ss=""``.

Everything is exact (Decimal/Fraction); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import steady_state as SS
from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.stability import routh_of_tf
from academic_core.domain.engineering.math import make_context

D = Decimal
CTX = make_context()
INF = "inf"
DIST_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
               / "domain" / "engineering" / "control" / "steady_state.py")


def TF_of(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def ND(value):
    f = Fraction(value)
    return CTX.divide(D(f.numerator), D(f.denominator))


# --------------------------------------------------------------------------
# Golden type 0: L = K/(s+1)
# --------------------------------------------------------------------------

class TestGoldenType0Disturbance:
    def test_step_disturbance_k1(self):
        loop = TF_of([1], [1, 1])
        r = SS.disturbance_error(loop, "escalon")
        assert r.kind == "step"
        assert r.applicable is True
        assert r.closed_loop_stable is True
        assert r.status == ControlStatus.COMPLETED
        assert r.system_type == 0
        assert r.e_ss == str(ND(Fraction(-1, 2))), r.e_ss

    def test_step_disturbance_formula(self):
        # K = 4 -> -1/(1+4) = -1/5.
        loop = TF_of([4], [1, 1])
        r = SS.disturbance_error(loop, "step")
        assert r.e_ss == str(ND(Fraction(-1, 5))), r.e_ss


# --------------------------------------------------------------------------
# Golden type 1: L = K/(s(s+1))
# --------------------------------------------------------------------------

class TestGoldenType1aDisturbance:
    def test_step_disturbance_zero(self):
        loop = TF_of([1], [1, 1, 0])
        r = SS.disturbance_error(loop, "escalon")
        assert r.applicable is True
        assert r.closed_loop_stable is True
        assert r.e_ss == "0", r.e_ss
        assert r.system_type == 1


# --------------------------------------------------------------------------
# Golden type 1: L = K/(s(s+1)(s+2))
# --------------------------------------------------------------------------

class TestGoldenType1bDisturbance:
    def test_step_disturbance_zero(self):
        loop = TF_of([1], [1, 3, 2, 0])
        r = SS.disturbance_error(loop, "escalon")
        assert r.applicable is True
        assert r.closed_loop_stable is True
        assert r.e_ss == "0", r.e_ss
        assert r.system_type == 1

    def test_kv_still_holds(self):
        loop = TF_of([1], [1, 3, 2, 0])
        c = SS.error_constants(loop)
        assert c.kv == D("0.5"), c.kv   # K/2 at K = 1

    def test_unstable_K_greater_than_6_declared(self):
        loop = TF_of([10], [1, 3, 2, 0])
        r = SS.disturbance_error(loop, "escalon")
        assert r.applicable is False
        assert r.e_ss == ""
        assert r.closed_loop_stable is False
        assert r.status == ControlStatus.UNSUPPORTED

    def test_stability_cross_checked_with_routh(self):
        for k in (1, 3, 5):
            loop = TF_of([k], [1, 3, 2, 0])
            r = SS.disturbance_error(loop, "escalon")
            verdict = routh_of_tf(TF.feedback(loop)).verdict
            assert r.closed_loop_stable == (verdict == "STABLE"), k
            assert r.applicable is True, k
        for k in (6, 7, 8, 9):
            loop = TF_of([k], [1, 3, 2, 0])
            r = SS.disturbance_error(loop, "escalon")
            verdict = routh_of_tf(TF.feedback(loop)).verdict
            assert r.closed_loop_stable == (verdict == "STABLE"), k
            assert r.applicable is False, k


# --------------------------------------------------------------------------
# Ramp disturbance declared unsupported
# --------------------------------------------------------------------------

class TestRampDisturbanceUnsupported:
    def test_ramp_declared(self):
        loop = TF_of([1], [1, 1])
        r = SS.disturbance_error(loop, "rampa")
        assert r.applicable is False
        assert r.e_ss == ""
        assert r.status == ControlStatus.UNSUPPORTED


# --------------------------------------------------------------------------
# Input validation (ControlStatus.INVALID)
# --------------------------------------------------------------------------

class TestInvalidDisturbance:
    def test_non_tf_loop(self):
        for bad in (None, "x", D(1), [1, 0]):
            with pytest.raises(ControlError) as exc:
                SS.disturbance_error(bad, "escalon")
            assert exc.value.status == ControlStatus.INVALID

    def test_bad_kind(self):
        loop = TF_of([1], [1, 1])
        for bad in ("sawtooth", "", "  ", 3, None, "parabola", "parabola"):
            with pytest.raises(ControlError) as exc:
                SS.disturbance_error(loop, bad)
            assert exc.value.status == ControlStatus.INVALID

    def test_kind_aliases(self):
        loop = TF_of([1], [1, 1])
        assert SS.disturbance_error(loop, "STEP").kind == "step"
        assert SS.disturbance_error(loop, " rampa ").kind == "ramp"


# --------------------------------------------------------------------------
# Exactness: no float anywhere (module + this test file)
# --------------------------------------------------------------------------

def _float_violations(path: Path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            out.append("float literal " + repr(node.value))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "float"):
            out.append("float() call")
    return out


class TestExactnessDisturbance:
    def test_steady_state_module_no_float(self):
        assert _float_violations(DIST_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []
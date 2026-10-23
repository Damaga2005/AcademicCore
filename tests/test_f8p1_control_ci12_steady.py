"""F8-P1 CI-CT-03: steady-state errors and static error constants (spec 13.3.3).

Golden systems:
    * type 1 ``L = K/(s(s+1)(s+2))`` -> ``K_v = K/2``, ramp ``e_ss = 2/K``,
      step ``e_ss = 0`` (ramp value taken at a STABLE gain: ``K = 6`` is the
      marginal stability boundary of this very loop, so the final-value
      theorem does not apply there and the error is declared, not faked).
    * type 0 ``L = K/(s+1)`` -> ``K_p = K``, step ``e_ss = 1/(1+K)``,
      ramp/parabola infinite.
    * type 2: ``K_a = K`` for ``L = K/(s^2(s+1))`` (declared non-applicable
      because that loop is unstable) and ``e_ss = 1/K`` for the stable
      ``L = K(s+1)/s^2``.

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
STEADY_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                 / "domain" / "engineering" / "control" / "steady_state.py")


def TF_of(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def ND(value: object) -> Decimal:
    """Independent Fraction reference -> Decimal under the working context."""
    f = Fraction(value)
    return CTX.divide(D(f.numerator), D(f.denominator))


def golden_type1(k: int):
    return TF_of([k], [1, 3, 2, 0])  # K / (s(s+1)(s+2))


# --------------------------------------------------------------------------
# Golden type 1: L = K/(s(s+1)(s+2))
# --------------------------------------------------------------------------

class TestGoldenType1:
    def test_system_type_and_constants(self):
        loop = golden_type1(6)
        assert SS.system_type(loop) == 1
        c = SS.error_constants(loop)
        assert c.status == ControlStatus.COMPLETED
        assert c.system_type == 1
        assert c.kp == INF, c.kp
        assert c.kv == D(3), c.kv            # K/2 at K = 6
        assert c.ka == D(0), c.ka

    def test_ramp_error_at_stable_gain(self):
        # K = 3 is inside the 0 < K < 6 stability range: ramp e_ss = 2/K = 2/3.
        r = SS.steady_state_error(golden_type1(3), "rampa")
        assert r.applicable is True
        assert r.closed_loop_stable is True
        assert r.status == ControlStatus.COMPLETED
        assert r.e_ss == ND(Fraction(2, 3)), r.e_ss
        # kv = K/2 = 3/2 and e_ss = 1/kv.
        assert r.constants.kv == D("1.5"), r.constants.kv
        assert r.e_ss == CTX.divide(D(1), D("1.5"))
        assert r.input_kind == "ramp"

    def test_ramp_error_second_gain(self):
        # K = 2 -> e_ss = 2/K = 1 exactly.
        r = SS.steady_state_error(golden_type1(2), "ramp")
        assert r.applicable is True
        assert r.e_ss == D(1), r.e_ss

    def test_step_error_zero(self):
        r = SS.steady_state_error(golden_type1(3), "escalon")
        assert r.applicable is True
        assert r.e_ss == D(0), r.e_ss
        assert r.constants.kp == INF

    def test_parabola_error_infinite(self):
        # Type 1: K_a = 0 -> parabola e_ss = 1/K_a = inf (still applicable).
        r = SS.steady_state_error(golden_type1(3), "parabola")
        assert r.applicable is True
        assert r.e_ss == INF, r.e_ss
        assert r.constants.ka == D(0), r.constants.ka

    def test_boundary_gain_marginal_is_declared(self):
        # K = 6 is the stability boundary (j-omega poles at +/-j sqrt(2)):
        # kv = K/2 still holds but the FVT does NOT apply -> no e_ss.
        loop = golden_type1(6)
        c = SS.error_constants(loop)
        assert c.kv == D(3), c.kv            # the "K = 6 -> 1/3" arithmetic
        r = SS.steady_state_error(loop, "ramp")
        assert r.applicable is False
        assert r.e_ss is None
        assert r.closed_loop_stable is False
        assert r.status == ControlStatus.UNSUPPORTED
        assert "stable" in r.detail


# --------------------------------------------------------------------------
# Golden type 0: L = K/(s+1)
# --------------------------------------------------------------------------

class TestGoldenType0:
    def test_constants(self):
        loop = TF_of([4], [1, 1])
        assert SS.system_type(loop) == 0
        c = SS.error_constants(loop)
        assert c.kp == D(4), c.kp
        assert c.kv == D(0), c.kv
        assert c.ka == D(0), c.ka
        assert c.system_type == 0

    def test_step_error(self):
        r = SS.steady_state_error(TF_of([4], [1, 1]), "step")
        assert r.applicable is True
        assert r.closed_loop_stable is True
        assert r.e_ss == ND(Fraction(1, 5)), r.e_ss

    def test_ramp_and_parabola_infinite(self):
        ramp = SS.steady_state_error(TF_of([4], [1, 1]), "rampa")
        assert ramp.applicable is True
        assert ramp.e_ss == INF, ramp.e_ss
        para = SS.steady_state_error(TF_of([4], [1, 1]), "parabola")
        assert para.applicable is True
        assert para.e_ss == INF, para.e_ss


# --------------------------------------------------------------------------
# Type 2 examples
# --------------------------------------------------------------------------

class TestType2:
    def test_ka_equals_k(self):
        # L = K/(s^2(s+1)) is type 2 with K_a = K (the task's example).
        loop = TF_of([5], [1, 1, 0, 0])
        assert SS.system_type(loop) == 2
        c = SS.error_constants(loop)
        assert c.system_type == 2
        assert c.kp == INF, c.kp
        assert c.kv == INF, c.kv
        assert c.ka == D(5), c.ka

    def test_ka_example_unstable_declared(self):
        # That same loop is unstable in unity feedback -> declared, no e_ss.
        r = SS.steady_state_error(TF_of([5], [1, 1, 0, 0]), "parabola")
        assert r.applicable is False
        assert r.e_ss is None
        assert r.status == ControlStatus.UNSUPPORTED

    def test_stable_type2_parabola_error(self):
        # Stable type 2: L = K(s+1)/s^2 -> K_a = K, parabola e_ss = 1/K.
        loop = TF_of([6, 6], [1, 0, 0])
        assert SS.system_type(loop) == 2
        c = SS.error_constants(loop)
        assert c.ka == D(6), c.ka
        r = SS.steady_state_error(loop, "parabola")
        assert r.applicable is True
        assert r.closed_loop_stable is True
        assert r.e_ss == ND(Fraction(1, 6)), r.e_ss


# --------------------------------------------------------------------------
# Unstable / marginal closed loops are declared non-applicable
# --------------------------------------------------------------------------

class TestUnstableDeclared:
    def test_unstable_K_greater_than_6(self):
        r = SS.steady_state_error(golden_type1(8), "ramp")
        assert r.applicable is False
        assert r.e_ss is None
        assert r.closed_loop_stable is False
        assert r.status == ControlStatus.UNSUPPORTED
        assert "e_ss" not in str(r.e_ss)  # sanity: nothing fabricated

    def test_stability_cross_checked_with_routh(self):
        # closed_loop_stable must match routh_of_tf(feedback(loop)).
        for k in (1, 3, 5):
            loop = golden_type1(k)
            r = SS.steady_state_error(loop, "ramp")
            verdict = routh_of_tf(TF.feedback(loop)).verdict
            assert r.closed_loop_stable == (verdict == "STABLE"), k
            assert r.applicable is True, k
        for k in (6, 7, 8, 9):
            loop = golden_type1(k)
            r = SS.steady_state_error(loop, "ramp")
            verdict = routh_of_tf(TF.feedback(loop)).verdict
            assert r.closed_loop_stable == (verdict == "STABLE"), k
            assert r.applicable is False, k


# --------------------------------------------------------------------------
# Input validation (ControlStatus.INVALID)
# --------------------------------------------------------------------------

class TestInvalid:
    def test_non_tf_loop(self):
        for bad in (None, "x", D(1), [1, 0]):
            with pytest.raises(ControlError) as exc:
                SS.steady_state_error(bad, "step")
            assert exc.value.status == ControlStatus.INVALID
            with pytest.raises(ControlError) as exc2:
                SS.error_constants(bad)
            assert exc2.value.status == ControlStatus.INVALID
            with pytest.raises(ControlError) as exc3:
                SS.system_type(bad)
            assert exc3.value.status == ControlStatus.INVALID

    def test_bad_input_kind(self):
        loop = golden_type1(3)
        for bad in ("sawtooth", "", "  ", 3, None):
            with pytest.raises(ControlError) as exc:
                SS.steady_state_error(loop, bad)
            assert exc.value.status == ControlStatus.INVALID

    def test_kind_aliases(self):
        loop = golden_type1(3)
        assert SS.steady_state_error(loop, "STEP").input_kind == "step"
        assert SS.steady_state_error(loop, " rampa ").input_kind == "ramp"
        assert SS.steady_state_error(loop, "escalón").input_kind == "step"
        assert SS.steady_state_error(loop, "parábola").input_kind == "parabola"


# --------------------------------------------------------------------------
# Derivation steps are exposed
# --------------------------------------------------------------------------

class TestSteps:
    def test_steps_content(self):
        r = SS.steady_state_error(golden_type1(3), "ramp")
        joined = " | ".join(r.steps)
        assert "system type = 1" in joined, r.steps
        assert "K_v = 3/2" in joined, r.steps
        assert "e_ss = 1/K_v" in joined, r.steps
        assert any(s.startswith("e_ss =") for s in r.steps)

    def test_steps_declare_failed_hypothesis(self):
        r = SS.steady_state_error(golden_type1(8), "ramp")
        assert any("FAILED" in s for s in r.steps), r.steps


# --------------------------------------------------------------------------
# Exactness: no float anywhere (module + this test file)
# --------------------------------------------------------------------------

def _float_violations(path: Path) -> list:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out: list = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            out.append("float literal " + repr(node.value))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "float"):
            out.append("float() call")
    return out


class TestExactness:
    def test_steady_state_module_no_float(self):
        assert _float_violations(STEADY_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []

"""F8-P1 CI-CT-13: discrete steady-state errors and step response (spec 13.3.9).

Golden checks:
    * type = multiplicity of the ``z = 1`` pole; ``K_p``, ``K_v = (z-1)/T G``,
      ``K_a = (z-1)^2/T^2 G``.
    * ``e_ss``: step ``1/(1+K_p)``, ramp ``1/K_v``, parabola ``1/K_a``.
    * Tustin of ``1/(s+1)``: ``K_p = 1`` and a step error of ``1/2``; the exact
      step response is ``(1/4, 1/2, 1/2, ...)``.
    * ZOH of ``1/(s+1)``: monotone step response reaching ``e_ss = 1/2``.
    * an unstable closed loop declares ``applicable=False`` (no fabricated error).

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import discrete as DI
from academic_core.domain.engineering.control import discrete_analysis as DA
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.response import decimal_exp
from academic_core.domain.engineering.control.statespace import tf_to_ss
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math import make_context

D = Decimal
CTX = make_context()
TOL = D("1e-15")
ANALYSIS_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                   / "domain" / "engineering" / "control" / "discrete_analysis.py")


def tustin_loop(num, den, t=D(1)):
    return DI.tustin(make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den)), t).tf


def approx(a, b, eps=TOL):
    return abs(a - b) <= eps


# --------------------------------------------------------------------------
# System type and error constants
# --------------------------------------------------------------------------

class TestConstants:
    def test_type_zero(self):
        assert DA.system_type(tustin_loop((1,), (1, 1))) == 0

    def test_type_one(self):
        assert DA.system_type(tustin_loop((1,), (1, 0))) == 1

    def test_type_two_direct(self):
        assert DA.system_type(make_tf((D(1),), (D(1), D(-2), D(1)))) == 2

    def test_constants_type_zero(self):
        c = DA.error_constants(tustin_loop((1,), (1, 1)), D(1))
        assert c.system_type == 0
        assert c.kp == D(1)
        assert c.kv == D(0)
        assert c.ka == D(0)
        assert c.status == ControlStatus.COMPLETED

    def test_constants_type_one(self):
        c = DA.error_constants(tustin_loop((1,), (1, 0)), D(1))
        assert c.system_type == 1
        assert c.kp == DA.INF
        assert c.kv == D(1)          # T = 1
        assert c.ka == D(0)

    def test_constants_type_two(self):
        c = DA.error_constants(tustin_loop((1,), (1, 0, 0)), D(1))
        assert c.system_type == 2
        assert c.kp == DA.INF
        assert c.kv == DA.INF
        assert c.ka == D(1)          # (z+1)^2 / c^2 at z=1, c=2

    def test_rejects_bad_period(self):
        with pytest.raises(ControlError) as exc:
            DA.error_constants(tustin_loop((1,), (1, 1)), 0)
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Steady-state errors (discrete final-value theorem)
# --------------------------------------------------------------------------

class TestSteadyStateError:
    def test_step_type_zero(self):
        e = DA.steady_state_error(tustin_loop((1,), (1, 1)), "step", D(1))
        assert e.applicable is True
        assert e.closed_loop_stable is True
        assert e.e_ss == D("0.5")
        assert e.input_kind == "step"

    def test_ramp_type_one(self):
        e = DA.steady_state_error(tustin_loop((1,), (1, 0)), "ramp", D(1))
        assert e.applicable is True
        assert e.e_ss == D(1)

    def test_parabola_type_two(self):
        # Pure double integrator: type 2, but the closed loop is unstable, so no
        # finite error is claimed.
        e = DA.steady_state_error(tustin_loop((1,), (1, 0, 0)), "parabola", D(1))
        assert e.applicable is False
        assert e.e_ss is None

    def test_parabola_stable_type_two(self):
        # G(z) = (z - 0.5)/(z - 1)^2: type 2, closed-loop poles |z| = sqrt(1/2).
        g = make_tf((D(1), D("-0.5")), (D(1), D(-2), D(1)))
        assert DA.system_type(g) == 2
        e = DA.steady_state_error(g, "parabola", D(1))
        assert e.applicable is True
        assert e.constants.ka == D("0.5")
        assert e.e_ss == D(2)

    def test_ramp_type_zero_is_infinite(self):
        e = DA.steady_state_error(tustin_loop((1,), (1, 1)), "ramp", D(1))
        assert e.applicable is True
        assert e.e_ss == DA.INF

    def test_unstable_loop_declared(self):
        e = DA.steady_state_error(tustin_loop((1,), (1, -1)), "step", D(1))
        assert e.applicable is False
        assert e.closed_loop_stable is False
        assert e.e_ss is None
        assert e.status == ControlStatus.UNSUPPORTED
        assert any("final-value" in step for step in e.steps)

    def test_spanish_aliases(self):
        e = DA.steady_state_error(tustin_loop((1,), (1, 1)), "escalón", D(1))
        assert e.input_kind == "step"

    def test_rejects_unknown_kind(self):
        with pytest.raises(ControlError) as exc:
            DA.steady_state_error(tustin_loop((1,), (1, 1)), "step2", D(1))
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Exact discrete step response
# --------------------------------------------------------------------------

class TestStepResponse:
    def test_tustin_first_order_exact(self):
        y = DA.step_response(tustin_loop((1,), (1, 1)), 5)
        assert y[0] == D("0.25")
        assert all(v == D("0.5") for v in y[1:])

    def test_zoh_first_order_converges_to_ess(self):
        h = make_tf((D(1),), (D(1), D(1)))
        ss = tf_to_ss(h)
        z = DI.zoh(ss.a, ss.b, D(1))
        g = make_tf((z.gamma[0][0],), (D(1), -z.phi[0][0]))
        y = DA.step_response(g, 40)
        assert y[0] == D(0)                       # one-step delay from the relative degree
        assert approx(y[1], D(1) - decimal_exp(D(-1), CTX))
        assert approx(y[-1], D("0.5"), D("1e-12"))  # converges to the steady-state error
        # negative discrete pole -> alternating approach around e_ss
        assert y[1] > D("0.5") and y[2] < D("0.5")

    def test_rejects_bad_count(self):
        with pytest.raises(ControlError) as exc:
            DA.step_response(tustin_loop((1,), (1, 1)), -1)
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Exactness and public surface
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


class TestExactness:
    def test_module_no_float(self):
        assert _float_violations(ANALYSIS_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.discrete_system_type is DA.system_type
        assert CT.discrete_error_constants is DA.error_constants
        assert CT.discrete_steady_state_error is DA.steady_state_error
        assert CT.discrete_step_response is DA.step_response

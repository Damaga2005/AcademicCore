"""F8-P1 CI-CT-10/13: matrix exponential, ZOH and Tustin (spec 13.3.8-9).

Golden checks:
    * ``e^{A·0} = I`` and ``det e^{At} = e^{tr(A) t}``.
    * ZOH of ``1/(s+1)`` -> ``Phi = e^{-T}``, ``Gamma = 1 - e^{-T}``.
    * Tustin of ``1/(s+1)`` at ``T = 1`` -> ``(z+1)/(3z-1)``.
    * prewarping matches ``H(j omega_p)`` exactly at the sample grid.
    * ``|z| < 1`` by Jury (odd degree included).

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import discrete as DI
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.response import decimal_exp
from academic_core.domain.engineering.control.statespace import (
    StateSpace,
    make_statespace,
    ss_eigenvalues,
    tf_to_ss,
)
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math import (
    DecimalComplex,
    decimal_cos,
    decimal_sin,
    make_context,
)

D = Decimal
CTX = make_context()
EPS = D("1e-20")
DISCRETE_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                   / "domain" / "engineering" / "control" / "discrete.py")


def approx(a, b, eps=EPS):
    return abs(a - b) <= eps


def _det2(m):
    return CTX.subtract(CTX.multiply(m[0][0], m[1][1]), CTX.multiply(m[0][1], m[1][0]))


def _eigs(a):
    n = len(a)
    ss = make_statespace(a, [[0] for _ in range(n)], [[1] + [0] * (n - 1)], [[0]])
    return sorted((z.re for z in ss_eigenvalues(ss)), key=lambda v: v)


# --------------------------------------------------------------------------
# Matrix exponential (CI-CT-10)
# --------------------------------------------------------------------------

class TestMatrixExponential:
    def test_identity_at_zero(self):
        phi = DI.matrix_exponential([[0, 1], [-2, -3]], 0)
        assert phi == ((D(1), D(0)), (D(0), D(1)))

    def test_scalar_exponential(self):
        phi = DI.matrix_exponential([[-1]], D(1))
        assert approx(phi[0][0], decimal_exp(D(-1), CTX))

    def test_determinant_is_exponential_of_trace(self):
        phi = DI.matrix_exponential([[0, 1], [-2, -3]], D(1))
        assert approx(_det2(phi), decimal_exp(D(-3), CTX))

    def test_repeated_eigenvalues_declared(self):
        with pytest.raises(ControlError) as exc:
            DI.matrix_exponential([[0, 1], [0, 0]], D(1))
        assert exc.value.status == ControlStatus.UNSUPPORTED

    def test_complex_eigenvalues_declared(self):
        with pytest.raises(ControlError) as exc:
            DI.matrix_exponential([[0, 1], [-1, 0]], D(1))
        assert exc.value.status == ControlStatus.UNSUPPORTED


# --------------------------------------------------------------------------
# Zero-order hold (CI-CT-13)
# --------------------------------------------------------------------------

class TestZoh:
    def test_golden_first_order(self):
        h = make_tf((D(1),), (D(1), D(1)))
        ss = tf_to_ss(h)
        z = DI.zoh(ss.a, ss.b, D(1))
        assert z.status == ControlStatus.COMPLETED
        assert approx(z.phi[0][0], decimal_exp(D(-1), CTX))
        assert approx(z.gamma[0][0], CTX.subtract(D(1), decimal_exp(D(-1), CTX)))

    def test_poles_map_by_exponential(self):
        h = make_tf((D(1),), (D(1), D(3), D(2)))  # 1/((s+1)(s+2))
        ss = tf_to_ss(h)
        z = DI.zoh(ss.a, ss.b, D(1))
        mapped = _eigs(z.phi)
        assert approx(mapped[0], decimal_exp(D(-2), CTX))
        assert approx(mapped[1], decimal_exp(D(-1), CTX))

    def test_rejects_bad_time(self):
        with pytest.raises(ControlError) as exc:
            DI.zoh([[-1]], [[1]], 0)
        assert exc.value.status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Tustin / bilinear (CI-CT-13)
# --------------------------------------------------------------------------

class TestTustin:
    def test_golden_first_order(self):
        h = make_tf((D(1),), (D(1), D(1)))
        r = DI.tustin(h, D(1))
        assert r.tf.num.coeffs == (D(1), D(1))
        assert r.tf.den.coeffs == (D(3), D(-1))
        assert r.c == D(2)

    def test_prewarp_matches_continuous_at_omega(self):
        h = make_tf((D(1),), (D(1), D(1)))
        t = D(1)
        wp = D(1)
        r = DI.tustin(h, t, prewarp=wp)
        z = DecimalComplex(decimal_cos(wp * t, CTX), decimal_sin(wp * t, CTX))
        discrete = r.tf.evaluate(z)
        continuous = h.evaluate(DecimalComplex(D(0), wp))
        assert approx(discrete.modulus(), continuous.modulus(), D("1e-18"))
        assert approx(discrete.phase(), continuous.phase(), D("1e-18"))

    def test_stable_and_unstable_mapping(self):
        stable = DI.tustin(make_tf((D(1),), (D(1), D(1))), D(1))
        assert DI.is_discrete_stable(stable.tf.den.coeffs) is True
        unstable = DI.tustin(make_tf((D(1),), (D(1), D(-1))), D(1))
        assert DI.is_discrete_stable(unstable.tf.den.coeffs) is False

    def test_rejects_bad_inputs(self):
        h = make_tf((D(1),), (D(1), D(1)))
        with pytest.raises(ControlError):
            DI.tustin(h, 0)
        with pytest.raises(ControlError):
            DI.tustin(h, D(1), prewarp=0)


# --------------------------------------------------------------------------
# Discrete stability + Jury odd-degree regression
# --------------------------------------------------------------------------

class TestDiscreteStability:
    def test_stable_denominator(self):
        assert DI.is_discrete_stable((D(1), D("-0.5"))) is True

    def test_pole_on_unit_circle_is_not_stable(self):
        assert DI.is_discrete_stable((D(1), D(1))) is False

    def test_odd_degree_regression(self):
        # z^3 + 0.125 has |z| = 0.5: the Jury sign must not flip for odd n.
        assert DI.is_discrete_stable((D(1), D(0), D(0), D("0.125"))) is True
        # z^3: a triple pole at the origin is stable.
        assert DI.is_discrete_stable((D(1), D(0), D(0), D(0))) is True

    def test_rejects_bad_denominator(self):
        with pytest.raises(ControlError):
            DI.is_discrete_stable((D(0), D(1)))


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
    def test_discrete_module_no_float(self):
        assert _float_violations(DISCRETE_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.matrix_exponential is DI.matrix_exponential
        assert CT.zoh is DI.zoh
        assert CT.tustin is DI.tustin
        assert CT.is_discrete_stable is DI.is_discrete_stable

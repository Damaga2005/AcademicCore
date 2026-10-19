"""F8-P1 CI-CT-14: ARX regression (exact least squares, spec 13.3.9).

Golden checks:
    * a first-order plant (ZOH of ``1/(s+1)``) is recovered exactly, ``tau = 1``;
    * a second-order difference equation ``y[k] = 0.5 y[k-1] + 0.2 y[k-2] + 0.3 u[k-1]``
      is recovered exactly;
    * singular (non-exciting) data is declared, not fitted.

Exact (Fraction/Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import discrete as DI
from academic_core.domain.engineering.control import identification as ID
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.math import make_context

D = Decimal
CTX = make_context()
TOL = D("1e-30")


def approx(a, b, eps=TOL):
    return abs(a - b) <= eps


def simulate(a, b, inputs, order):
    """Exact ARX recurrence ``y[k] = sum a_i y[k-i] + sum b_j u[k-j]``."""
    n = len(inputs)
    y = [D(0)] * n
    for k in range(order, n):
        acc = D(0)
        for i, ai in enumerate(a):
            acc = CTX.add(acc, CTX.multiply(ai, y[k - 1 - i]))
        for j, bj in enumerate(b):
            acc = CTX.add(acc, CTX.multiply(bj, inputs[k - 1 - j]))
        y[k] = acc
    return y


# --------------------------------------------------------------------------
# ARX regression
# --------------------------------------------------------------------------

class TestArx:
    def test_first_order_recovers_zoh_plant(self):
        z = DI.zoh([[-1]], [[1]], D("0.5"))
        a1 = z.phi[0][0]
        b1 = z.gamma[0][0]
        inputs = [D(1)] * 40
        outputs = simulate([a1], [b1], inputs, 1)
        fit = ID.arx_fit(inputs, outputs, na=1, nb=1)
        assert fit.status == ControlStatus.COMPLETED
        assert approx(fit.a[0], a1)
        assert approx(fit.b[0], b1)
        assert fit.residual_rms < D("1e-40")
        assert fit.rows == 39

    def test_first_order_gain_and_tau(self):
        z = DI.zoh([[-1]], [[1]], D("0.5"))
        inputs = [D(1)] * 40
        outputs = simulate([z.phi[0][0]], [z.gamma[0][0]], inputs, 1)
        fit = ID.arx_fit(inputs, outputs, na=1, nb=1)
        gain, tau = fit.first_order_gain_tau(D("0.5"))
        assert approx(gain, D(1), D("1e-20"))
        assert approx(tau, D(1), D("1e-20"))

    def test_discrete_tf_matches_plant(self):
        z = DI.zoh([[-1]], [[1]], D("0.5"))
        inputs = [D(1)] * 40
        outputs = simulate([z.phi[0][0]], [z.gamma[0][0]], inputs, 1)
        fit = ID.arx_fit(inputs, outputs, na=1, nb=1)
        tf = fit.discrete_tf()
        assert approx(tf.num.coeffs[0], z.gamma[0][0])
        assert tf.den.coeffs[0] == D(1)
        assert approx(tf.den.coeffs[1], -z.phi[0][0])
        assert DI.is_discrete_stable(tf.den.coeffs) is True

    def test_second_order_exact(self):
        a = [D("0.5"), D("0.2")]
        b = [D("0.3")]
        inputs = [D(1)] * 40
        outputs = simulate(a, b, inputs, 2)
        fit = ID.arx_fit(inputs, outputs, na=2, nb=1)
        assert approx(fit.a[0], D("0.5"), D("1e-40"))
        assert approx(fit.a[1], D("0.2"), D("1e-40"))
        assert approx(fit.b[0], D("0.3"), D("1e-40"))
        assert fit.residual_rms == D(0)

    def test_discrete_tf_second_order(self):
        # G(z) = 0.3 z / (z^2 - 0.5 z - 0.2): descending num (0.3, 0), den (1, -0.5, -0.2).
        a = [D("0.5"), D("0.2")]
        b = [D("0.3")]
        inputs = [D(1)] * 40
        outputs = simulate(a, b, inputs, 2)
        fit = ID.arx_fit(inputs, outputs, na=2, nb=1)
        tf = fit.discrete_tf()
        assert approx(tf.num.coeffs[0], D("0.3"), D("1e-40"))
        assert tf.num.coeffs[1] == D(0)
        assert tf.den.coeffs == (D(1), D("-0.5"), D("-0.2"))
        assert DI.is_discrete_stable(tf.den.coeffs) is True

    def test_singular_data_declared(self):
        inputs = [D(0)] * 10
        outputs = [D(0)] * 10
        with pytest.raises(ControlError) as exc:
            ID.arx_fit(inputs, outputs, na=1, nb=1)
        assert exc.value.status == ControlStatus.UNSUPPORTED

    def test_first_order_gain_tau_requires_first_order(self):
        a = [D("0.5"), D("0.2")]
        inputs = [D(1)] * 40
        outputs = simulate(a, [D("0.3")], inputs, 2)
        fit = ID.arx_fit(inputs, outputs, na=2, nb=1)
        with pytest.raises(ControlError) as exc:
            fit.first_order_gain_tau(D(1))
        assert exc.value.status == ControlStatus.UNSUPPORTED

    def test_validation(self):
        with pytest.raises(ControlError) as exc:
            ID.arx_fit([D(1), D(2)], [D(1)], na=1, nb=1)
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError):
            ID.arx_fit([D(1)] * 5, [D(1)] * 5, na=0, nb=1)
        with pytest.raises(ControlError) as exc:
            ID.arx_fit([D(1)] * 3, [D(1)] * 3, na=2, nb=2)  # 3 rows < 4 params
        assert exc.value.status == ControlStatus.UNSUPPORTED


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
    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.arx_fit is ID.arx_fit
        assert CT.ArxFit is ID.ArxFit

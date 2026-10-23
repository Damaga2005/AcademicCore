"""F8-P1 CI-CT-13: matched pole-zero (MPZ) discretisation (spec 13.3.9).

Golden checks:
    * poles/zeros map by ``z = e^{sT}``; the relative degree adds zeros at
      ``z = -1``; the gain matches ``H(0)`` at ``z = 1``.
    * ``1/(s+1)``, ``T = 1`` -> gain ``(1 - e^{-1})/2``, pole ``e^{-1}``, zero ``-1``.
    * ``1/((s+1)(s+2))`` -> poles ``e^{-T}, e^{-2T}`` and two zeros at ``-1``.
    * a pole at ``s = 0`` requires an explicit ``match_at`` frequency.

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
from academic_core.domain.engineering.control.tf import make_tf
from academic_core.domain.engineering.math import (
    DecimalComplex,
    decimal_cos,
    decimal_sin,
    make_context,
)

D = Decimal
CTX = make_context()
TOL = D("1e-30")
MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
          / "domain" / "engineering" / "control" / "discrete.py")


def approx(a, b, eps=TOL):
    return abs(a - b) <= eps


# --------------------------------------------------------------------------
# Matched pole-zero
# --------------------------------------------------------------------------

class TestMatchedPoleZero:
    def test_first_order_golden(self):
        h = make_tf((D(1),), (D(1), D(1)))
        r = DI.matched_pole_zero(h, D(1))
        assert r.status == ControlStatus.COMPLETED
        assert r.poles == (decimal_exp(D(-1), CTX),)
        assert r.zeros == (D(-1),)
        expected_gain = CTX.divide(CTX.subtract(D(1), decimal_exp(D(-1), CTX)), D(2))
        assert approx(r.gain, expected_gain)
        # DC gain equals H(0) = 1.
        dc = CTX.divide(sum(r.tf.num.coeffs), sum(r.tf.den.coeffs))
        assert approx(dc, D(1))

    def test_second_order_golden(self):
        h = make_tf((D(1),), (D(1), D(3), D(2)))
        r = DI.matched_pole_zero(h, D(1))
        assert approx(r.poles[0], decimal_exp(D(-1), CTX))
        assert approx(r.poles[1], decimal_exp(D(-2), CTX))
        assert r.zeros == (D(-1), D(-1))
        dc = CTX.divide(sum(r.tf.num.coeffs), sum(r.tf.den.coeffs))
        assert approx(dc, D("0.5"), D("1e-25"))

    def test_stable_system_maps_inside_unit_circle(self):
        h = make_tf((D(1),), (D(1), D(3), D(2)))
        r = DI.matched_pole_zero(h, D("0.5"))
        assert DI.is_discrete_stable(r.tf.den.coeffs) is True

    def test_integrator_needs_match_at(self):
        h = make_tf((D(1),), (D(1), D(0)))
        with pytest.raises(ControlError) as exc:
            DI.matched_pole_zero(h, D(1))
        assert exc.value.status == ControlStatus.INVALID

    def test_integrator_frequency_match(self):
        h = make_tf((D(1),), (D(1), D(0)))
        r = DI.matched_pole_zero(h, D(1), match_at=D(1))
        assert r.poles == (D(1),)
        assert r.zeros == (D(-1),)
        z = DecimalComplex(decimal_cos(D(1), CTX), decimal_sin(D(1), CTX))
        assert approx(r.tf.evaluate(z).modulus(), h.evaluate(
            DecimalComplex(D(0), D(1))).modulus(), D("1e-25"))

    def test_complex_poles_supported(self):
        # 1/(s^2 + 2 s + 2): poles -1 +- j. den(z) = z^2 - 2 e^{-T} cos T z + e^{-2T}.
        h = make_tf((D(1),), (D(1), D(2), D(2)))
        r = DI.matched_pole_zero(h, D(1))
        assert r.status == ControlStatus.COMPLETED
        two = CTX.multiply(D(2), CTX.multiply(decimal_exp(D(-1), CTX),
                                              decimal_cos(D(1), CTX)))
        mag = CTX.multiply(decimal_exp(D(-1), CTX), decimal_exp(D(-1), CTX))
        assert r.tf.den.coeffs == (D(1), CTX.minus(two), mag)
        assert len(r.poles) == 2
        assert all(isinstance(p, DecimalComplex) for p in r.poles)
        assert approx(r.poles[0].re, r.poles[1].re)
        assert approx(r.poles[0].im, CTX.minus(r.poles[1].im))
        dc = CTX.divide(sum(r.tf.num.coeffs), sum(r.tf.den.coeffs))
        assert approx(dc, D("0.5"), D("1e-25"))       # H(0) = 1/2
        assert DI.is_discrete_stable(r.tf.den.coeffs) is True

    def test_complex_zeros_supported(self):
        # (s + 1)/(s^2 + 2 s + 2): a real zero at -1 and complex poles.
        h = make_tf((D(1), D(1)), (D(1), D(2), D(2)))
        r = DI.matched_pole_zero(h, D(1))
        assert r.status == ControlStatus.COMPLETED
        dc = CTX.divide(sum(r.tf.num.coeffs), sum(r.tf.den.coeffs))
        assert approx(dc, D("0.5"), D("1e-25"))       # H(0) = 1/2
        assert r.tf.num.degree == 2 and r.tf.den.degree == 2

    def test_unpaired_complex_root_declared(self):
        ctx = make_context()
        with pytest.raises(ControlError) as exc:
            DI._poly_from_complex_roots([DecimalComplex(D(1), D(1))], ctx)
        assert exc.value.status == ControlStatus.UNSUPPORTED

    def test_rejects_bad_time(self):
        h = make_tf((D(1),), (D(1), D(1)))
        with pytest.raises(ControlError) as exc:
            DI.matched_pole_zero(h, D(0))
        assert exc.value.status == ControlStatus.INVALID

    def test_rejects_non_tf(self):
        with pytest.raises(ControlError) as exc:
            DI.matched_pole_zero("nope", D(1))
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
        assert _float_violations(MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.matched_pole_zero is DI.matched_pole_zero
        assert CT.MatchedPoleZeroResult is DI.MatchedPoleZeroResult

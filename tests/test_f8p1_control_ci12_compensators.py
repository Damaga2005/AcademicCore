"""F8-P1 CI-CT-08: lead / lag compensators (spec 13.3.7).

Golden checks:
    * lead with ``phi_m = 45 deg`` -> ``alpha = 0,1716`` (spec example).
    * phase maximum: ``|C(j omega_m)| = 1/sqrt(alpha)`` and
      ``arg C(j omega_m) = phi_m``.
    * lag ``beta = 10``: DC gain 1, high-frequency gain ``1/beta``.
    * a lead and a lag cascade into a proper rational product.

Everything is exact (Decimal); no ``float`` anywhere.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import compensators as CMP
from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.math import DecimalComplex, decimal_pi, make_context

EPS = Decimal("1e-24")
CTX = make_context()
COMP_MODULE = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
               / "domain" / "engineering" / "control" / "compensators.py")


def approx(a: Decimal, b: Decimal, eps: Decimal = EPS) -> bool:
    return abs(a - b) <= eps


def rad(deg: Decimal) -> Decimal:
    return CTX.divide(CTX.multiply(deg, decimal_pi(CTX)), Decimal(180))


def deg(value: Decimal) -> Decimal:
    return CTX.divide(CTX.multiply(value, Decimal(180)), decimal_pi(CTX))


# --------------------------------------------------------------------------
# Lead: phi_m = 45 deg (spec example, alpha = 0,1716)
# --------------------------------------------------------------------------

class TestLeadGolden:
    def test_alpha_matches_spec_example(self):
        d = CMP.lead_compensator(45, omega_m=Decimal(1))
        assert d.kind == "lead"
        assert d.status == ControlStatus.COMPLETED
        assert approx(d.alpha, Decimal("0.1716"), Decimal("1e-4"))
        assert approx(d.alpha, Decimal("0.1715728752538099"), Decimal("1e-15"))

    def test_phase_maximum_identities(self):
        d = CMP.lead_compensator(45, omega_m=Decimal(1))
        assert approx(d.omega_m, Decimal(1))
        assert approx(d.T, CTX.divide(Decimal(1), CMP.decimal_sqrt(d.alpha, CTX)))
        assert approx(d.gain_at_m, CTX.divide(Decimal(1), CMP.decimal_sqrt(d.alpha, CTX)))
        assert approx(d.zero, CTX.divide(Decimal(-1), d.T))
        assert approx(d.pole, CTX.divide(Decimal(-1), CTX.multiply(d.alpha, d.T)))

    def test_modulus_and_phase_at_omega_m(self):
        d = CMP.lead_compensator(45, omega_m=Decimal(1))
        value = d.tf.evaluate(DecimalComplex(Decimal(0), d.omega_m))
        assert approx(value.modulus(), d.gain_at_m, Decimal("1e-22"))
        assert approx(deg(value.phase()), Decimal(45), Decimal("1e-22"))

    def test_dc_gain_is_one(self):
        d = CMP.lead_compensator(45, omega_m=Decimal(1))
        dc = d.tf.evaluate(Decimal(0))
        assert approx(dc.re, Decimal(1))

    def test_zpk_matches_design(self):
        d = CMP.lead_compensator(45, omega_m=Decimal(1))
        zpk = TF.tf_to_zpk(d.tf)
        assert len(zpk.zeros) == 1 and len(zpk.poles) == 1
        assert approx(zpk.zeros[0].re, d.zero)
        assert approx(zpk.poles[0].re, d.pole)
        assert approx(zpk.zeros[0].im, Decimal(0))
        assert approx(zpk.poles[0].im, Decimal(0))

    def test_omega_from_T_matches_omega_from_omega(self):
        by_w = CMP.lead_compensator(45, omega_m=Decimal(2))
        by_t = CMP.lead_compensator(45, T=by_w.T)
        assert approx(by_t.omega_m, by_w.omega_m)
        assert approx(by_t.T, by_w.T)


# --------------------------------------------------------------------------
# Lag: beta = 10
# --------------------------------------------------------------------------

class TestLagGolden:
    def test_zero_pole_and_gains(self):
        d = CMP.lag_compensator(10, Decimal(1))
        assert d.kind == "lag"
        assert approx(d.zero, Decimal("-1"))
        assert approx(d.pole, Decimal("-0.1"))
        dc = d.tf.evaluate(Decimal(0))
        assert approx(dc.re, Decimal(1))
        high = d.tf.evaluate(Decimal(1000))
        assert approx(high.re, Decimal("0.1"), Decimal("1e-3"))

    def test_modulus_and_phase_are_lagging(self):
        d = CMP.lag_compensator(10, Decimal(1))
        value = d.tf.evaluate(DecimalComplex(Decimal(0), Decimal(1)))
        assert value.modulus() < Decimal(1)
        assert value.phase() < Decimal(0)

    def test_zpk_matches_design(self):
        d = CMP.lag_compensator(10, Decimal(1))
        zpk = TF.tf_to_zpk(d.tf)
        assert approx(zpk.zeros[0].re, d.zero)
        assert approx(zpk.poles[0].re, d.pole)


# --------------------------------------------------------------------------
# Lead + lag cascade (composed exactly with tf.series)
# --------------------------------------------------------------------------

class TestLeadLagCascade:
    def test_product_is_proper_second_order_with_lag_phase(self):
        lead = CMP.lead_compensator(45, omega_m=Decimal(1))
        lag = CMP.lag_compensator(10, Decimal(1))
        h = TF.series(lead.tf, lag.tf)
        assert h.den.degree == 2
        assert h.num.degree == 2
        dc = h.evaluate(Decimal(0))
        assert approx(dc.re, Decimal(1))


# --------------------------------------------------------------------------
# Declared invalid inputs
# --------------------------------------------------------------------------

class TestInvalid:
    @pytest.mark.parametrize("phi", [0, 90, -5, 120])
    def test_lead_phi_out_of_range(self, phi):
        with pytest.raises(ControlError) as exc:
            CMP.lead_compensator(phi, omega_m=Decimal(1))
        assert exc.value.status == ControlStatus.INVALID

    def test_lead_requires_exactly_one_scale(self):
        with pytest.raises(ControlError):
            CMP.lead_compensator(30)
        with pytest.raises(ControlError):
            CMP.lead_compensator(30, omega_m=Decimal(1), T=Decimal(1))

    def test_lead_scale_must_be_positive(self):
        with pytest.raises(ControlError):
            CMP.lead_compensator(30, omega_m=Decimal(0))
        with pytest.raises(ControlError):
            CMP.lead_compensator(30, T=Decimal("-1"))

    def test_lag_rejects_beta_le_one_and_T_le_zero(self):
        with pytest.raises(ControlError):
            CMP.lag_compensator(1, Decimal(1))
        with pytest.raises(ControlError):
            CMP.lag_compensator(2, Decimal(0))

    def test_bool_is_not_a_number(self):
        with pytest.raises(ControlError):
            CMP.lag_compensator(True, Decimal(1))

    def test_strings_are_accepted(self):
        d = CMP.lag_compensator("10", "1")
        assert approx(d.beta, Decimal(10))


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


class TestExactnessCompensators:
    def test_compensators_module_no_float(self):
        assert _float_violations(COMP_MODULE) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []


# --------------------------------------------------------------------------
# Public surface
# --------------------------------------------------------------------------

class TestExports:
    def test_control_package_reexports(self):
        import academic_core.domain.engineering.control as CT
        assert CT.lead_compensator is CMP.lead_compensator
        assert CT.lag_compensator is CMP.lag_compensator
        assert CT.CompensatorDesign is CMP.CompensatorDesign

"""F8-P1 CI-CT-04: parametric Routh-Hurwitz + Hurwitz determinants + Jury.

Golden (spec 13.10.4): L(s) = K/(s(s+1)(s+2)), characteristic
s^3 + 3s^2 + 2s + K -> first column [1, 3, (6-K)/3, K], stable for
0 < K < 6, K_crit = 6, A(s) = 3s^2 + 6 -> roots +/- j sqrt(2).

Everything is exact (Fraction/Decimal); no float anywhere. Reference
hierarchy: ANALYTICAL (closed forms / exact minors) > INDEPENDENT
(second (den, num) pair, second sign route) > PROPERTY > REGRESSION.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import stability as STAB
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.control.poly import make_polynomial
from academic_core.domain.engineering.math import make_context

D = Decimal
CONTROL_STABILITY = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
                     / "domain" / "engineering" / "control" / "stability.py")


def P(*coeffs: object):
    return make_polynomial(tuple(D(c) for c in coeffs))


def rel(actual: Decimal, ref: Decimal) -> Decimal:
    base = ref.copy_abs()
    if base == 0:
        base = Decimal("1e-30")
    return (actual - ref).copy_abs() / base


def _indep_sqrt(x: Decimal) -> Decimal:
    return make_context().sqrt(x)


# --------------------------------------------------------------------------
# Golden CI-CT-04 (spec 13.10.4)
# --------------------------------------------------------------------------

class TestGoldenGainRange:
    def _result(self):
        den = P(1, 3, 2, 0)  # s^3 + 3 s^2 + 2 s = s(s+1)(s+2)
        num = P(1)
        return STAB.routh_gain_range(den, num)

    def test_ranges_and_kcrit(self):
        r = self._result()
        assert r.status == ControlStatus.COMPLETED
        assert r.stable is True
        assert r.ranges == ((Fraction(0), Fraction(6)),), r.ranges
        assert r.k_crit == Fraction(6), r.k_crit

    def test_first_column_exact_strings(self):
        r = self._result()
        assert r.first_column == ("1", "3", "(6 - K)/3", "K"), r.first_column

    def test_auxiliary_polynomial(self):
        r = self._result()
        assert r.aux_poly.coeffs == (D(3), D(0), D(6)), r.aux_poly.coeffs
        assert len(r.aux_roots) == 2, r.aux_roots
        sqrt2 = _indep_sqrt(D(2))
        for z in r.aux_roots:
            assert z.re.copy_abs() < D("1e-30"), z
            assert rel(z.im.copy_abs(), sqrt2) < D("1e-24"), z

    def test_steps_mention_rows_and_conditions(self):
        r = self._result()
        assert any(s.startswith("s^3:") for s in r.steps)
        assert any(s.startswith("s^0:") for s in r.steps)
        assert any("first column" in s for s in r.steps)
        assert any("K < 6" in s for s in r.steps)
        assert any("K > 0" in s for s in r.steps)
        assert any("0 < K < 6" in s for s in r.steps)

    def test_boundary_matches_routh_verdict(self):
        # At K = 6 the closed loop is marginal (j-omega crossing).
        marginal = STAB.routh_of_poly(P(1, 3, 2, 6))
        assert marginal.verdict == "MARGINAL", marginal
        stable = STAB.routh_of_poly(P(1, 3, 2, 5))
        assert stable.verdict == "STABLE", stable
        unstable = STAB.routh_of_poly(P(1, 3, 2, 7))
        assert unstable.verdict == "UNSTABLE", unstable


# --------------------------------------------------------------------------
# Hurwitz determinants (exact Fraction)
# --------------------------------------------------------------------------

class TestHurwitz:
    def test_K1_all_positive(self):
        # s^3 + 3 s^2 + 2 s + 1: Delta_1 = 3, Delta_2 = 3*2 - 1*1 = 5,
        # Delta_3 = K(6-K) at K = 1 -> 5.
        h = STAB.hurwitz_determinants(P(1, 3, 2, 1))
        assert h.status == ControlStatus.COMPLETED
        assert h.determinants == (Fraction(3), Fraction(5), Fraction(5)), h.determinants
        assert h.leading_positive is True
        assert h.all_positive is True
        assert h.verdict == "STABLE"

    def test_K7_not_all_positive(self):
        h = STAB.hurwitz_determinants(P(1, 3, 2, 7))
        assert h.determinants == (Fraction(3), Fraction(-1), Fraction(-7)), h.determinants
        assert h.all_positive is False
        assert h.verdict == "UNSTABLE"

    def test_matrix_shape_and_known_minors(self):
        # Direct 3x3 determinant check of the classical Hurwitz matrix.
        poly = P(2, 3, 4, 5)  # 2 s^3 + 3 s^2 + 4 s + 5
        h = STAB.hurwitz_determinants(poly)
        assert h.matrix == (
            (Fraction(3), Fraction(5), Fraction(0)),
            (Fraction(2), Fraction(4), Fraction(0)),
            (Fraction(0), Fraction(3), Fraction(5)),
        ), h.matrix
        # Delta_1 = 3 ; Delta_2 = 3*4 - 5*2 = 2 ; Delta_3 = 5*Delta_2 = 10.
        assert h.determinants == (Fraction(3), Fraction(2), Fraction(10)), h.determinants

    def test_agrees_with_routh_verdict(self):
        for coeffs in ((1, 6, 11, 6), (1, 0, -7, 6), (1, 2, 1, 2), (1, 3, 2, 7)):
            h = STAB.hurwitz_determinants(P(*coeffs))
            r = STAB.routh_of_poly(P(*coeffs))
            assert h.all_positive == (r.verdict == "STABLE"), coeffs


# --------------------------------------------------------------------------
# Second independent (den, num) example + unbounded range
# --------------------------------------------------------------------------

class TestSecondExample:
    def test_bounded_range(self):
        # den = s(s+2)(s+3) = s^3 + 5 s^2 + 6 s, num = 1.
        r = STAB.routh_gain_range(P(1, 5, 6, 0), P(1))
        assert r.stable is True
        assert r.ranges == ((Fraction(0), Fraction(30)),), r.ranges
        assert r.k_crit == Fraction(30), r.k_crit
        assert r.first_column == ("1", "5", "(30 - K)/5", "K"), r.first_column
        assert r.aux_poly.coeffs == (D(5), D(0), D(30)), r.aux_poly.coeffs
        sqrt6 = _indep_sqrt(D(6))
        for z in r.aux_roots:
            assert z.re.copy_abs() < D("1e-30"), z
            assert rel(z.im.copy_abs(), sqrt6) < D("1e-24"), z

    def test_unbounded_range(self):
        # den = s(s+1)(s+3) = s^3 + 4 s^2 + 3 s, num = s + 2
        # characteristic s^3 + 4 s^2 + (3+K) s + 2K -> stable for K > 0.
        r = STAB.routh_gain_range(P(1, 4, 3, 0), P(1, 2))
        assert r.stable is True
        assert r.ranges == ((Fraction(0), "inf"),), r.ranges
        assert r.k_crit is None
        assert r.first_column == ("1", "4", "(6 + K)/2", "2K"), r.first_column


# --------------------------------------------------------------------------
# Jury discrete test (|z| < 1)
# --------------------------------------------------------------------------

class TestJury:
    def test_degree2_stable(self):
        # z^2 + 0.5 z + 0.5: poles at |z| = sqrt(0.5) < 1.
        j = STAB.jury_of_poly(P(1, "0.5", "0.5"))
        assert j.status == ControlStatus.COMPLETED
        assert j.degree == 2
        assert j.stable is True
        joined = " | ".join(j.conditions)
        assert "F(1) = 2 > 0" in joined, j.conditions
        assert "(-1)^n F(-1) = 1 > 0" in joined, j.conditions
        assert "|a_n| = 1/2 < a_0 = 1" in joined, j.conditions

    def test_degree2_unstable_modulus(self):
        # z^2 + 2: |a_0| = 2 is not < 1.
        j = STAB.jury_of_poly(P(1, 0, 2))
        assert j.stable is False
        assert j.status == ControlStatus.COMPLETED

    def test_degree2_boundary_pole_at_one(self):
        # z^2 - 1.5 z + 0.5 = (z-1)(z-0.5): F(1) = 0 -> not > 0.
        j = STAB.jury_of_poly(P(1, "-1.5", "0.5"))
        assert j.stable is False

    def test_general_table_present(self):
        j = STAB.jury_of_poly(P(1, 0, 0, "0.125"))  # z^3 + 0.125
        assert len(j.table) >= 3
        assert j.degree == 3

    def test_unsupported_beyond_ceiling(self):
        poly = P(*([1] * (STAB.JURY_MAX_DEGREE + 2)))  # degree 11
        j = STAB.jury_of_poly(poly)
        assert j.status == ControlStatus.UNSUPPORTED
        assert j.stable is False
        assert j.degree == STAB.JURY_MAX_DEGREE + 1


# --------------------------------------------------------------------------
# Invalid / degenerate input
# --------------------------------------------------------------------------

class TestHostile:
    def test_gain_range_invalid(self):
        for bad in (None, "x", D(1)):
            with pytest.raises(ControlError) as exc:
                STAB.routh_gain_range(bad, P(1))
            assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc:
            STAB.routh_gain_range(P(1, 1), None)
        assert exc.value.status == ControlStatus.INVALID

    def test_hurwitz_invalid(self):
        with pytest.raises(ControlError) as exc:
            STAB.hurwitz_determinants(None)
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc:
            STAB.hurwitz_determinants(P(0))
        assert exc.value.status == ControlStatus.INVALID

    def test_jury_invalid(self):
        with pytest.raises(ControlError) as exc:
            STAB.jury_of_poly(None)
        assert exc.value.status == ControlStatus.INVALID
        with pytest.raises(ControlError) as exc:
            STAB.jury_of_poly(P(0))
        assert exc.value.status == ControlStatus.INVALID

    def test_degenerate_first_column_unsupported(self):
        # num = s^3 with den = s(s+1)(s+2): the closed loop keeps a pole
        # at the origin for every K -> a zero row for all K, declared.
        r = STAB.routh_gain_range(P(1, 3, 2, 0), P(1, 0, 0, 0))
        assert r.status == ControlStatus.UNSUPPORTED
        assert r.stable is False
        assert r.ranges == ()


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
    def test_stability_module_no_float(self):
        assert _float_violations(CONTROL_STABILITY) == []

    def test_test_file_no_float(self):
        assert _float_violations(Path(__file__)) == []

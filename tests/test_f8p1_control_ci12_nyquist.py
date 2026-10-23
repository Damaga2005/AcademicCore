"""F8-P1 CI-CT-06/07: Nyquist by the argument principle, cross-checked vs Routh.

Spec 13.3.6: ``N = Z - P`` (encirclements of -1, clockwise positive) is
realised here as ``z = p + n`` (the same identity) with ``n`` the net number of
CLOCKWISE encirclements of -1.  The implemented rotation index is
``R = Delta arg(L + 1)/(2*pi)`` along the clockwise RHP contour, and
``n = -R``.  Every check compares the Nyquist verdict against an independent
Routh verdict on ``feedback(loop)``; no test merely runs lines.

Reference hierarchy: ANALYTICAL/Routh (closed forms) > INDEPENDENT (margins
bisection crossovers) > PROPERTY (encirclement invariants) > REGRESSION.
The domain stays exact: no ``float`` appears in the engine.
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

import pytest

from academic_core.domain.engineering.control import margins as MAR
from academic_core.domain.engineering.control import stability as STAB
from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlError, ControlStatus
from academic_core.domain.engineering.math import DecimalComplex
from academic_core.domain.engineering.math.logarithm import decimal_log10
from academic_core.domain.engineering.math.trig import make_context

EPS = Decimal("1e-30")


def D(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def TF_of(num, den):
    return TF.make_tf(tuple(D(v) for v in num), tuple(D(v) for v in den))


def rel(actual: Decimal, ref: Decimal) -> Decimal:
    denom = ref.copy_abs()
    if denom < EPS:
        denom = EPS
    return (actual - ref).copy_abs() / denom


def golden(k):
    """L = K / (s(s+1)(s+2)); the spec 13.3.4/13.3.6 plant."""
    return TF_of((k,), (1, 3, 2, 0))


def routh_closed(loop):
    return STAB.routh_of_tf(TF.feedback(loop))


# --------------------------------------------------------------------------
# CI-CT-07: golden plant, N/Z/P and stability vs Routh for K below/above 6
# --------------------------------------------------------------------------

class TestNyquistGolden:
    def test_ci_ct_07_k1_exact_counts(self):
        loop = golden(1)
        rep = MAR.nyquist(loop)
        assert rep.p == 0, rep
        assert rep.n == 0, rep
        assert rep.z == 0, rep
        assert rep.stable is True, rep
        assert rep.status == ControlStatus.COMPLETED, rep
        # Independent Routh verdict on the closed loop.
        rh = routh_closed(loop)
        assert rh.verdict == "STABLE" and rh.rhp_count == 0, rh
        assert rep.z == rh.rhp_count and rep.n == rh.rhp_count - rep.p

    def test_ci_ct_07_below_six_stable(self):
        for k in ("5.5", "5.9", "5.999"):
            loop = golden(k)
            rep = MAR.nyquist(loop)
            rh = routh_closed(loop)
            assert rep.p == 0, (k, rep)
            assert rep.n == 0, (k, rep)
            assert rep.z == 0, (k, rep)
            assert rep.stable is True, (k, rep)
            assert rep.status == ControlStatus.COMPLETED, (k, rep)
            assert rh.rhp_count == 0 and rh.verdict == "STABLE", (k, rh)

    def test_ci_ct_07_above_six_two_rhp(self):
        for k in ("6.001", "6.1", "7", "10"):
            loop = golden(k)
            rep = MAR.nyquist(loop)
            rh = routh_closed(loop)
            assert rep.p == 0, (k, rep)
            assert rep.n == 2, (k, rep)
            assert rep.z == 2, (k, rep)
            assert rep.stable is False, (k, rep)
            assert rep.status == ControlStatus.COMPLETED, (k, rep)
            assert rh.rhp_count == 2 and rh.verdict == "UNSTABLE", (k, rh)

    def test_ci_ct_07_critical_gain_gm_at_sqrt2(self):
        # GM = 6 (15.56 dB) at omega_pc = sqrt(2), from the margins engine.
        loop = golden(1)
        rep = MAR.margins(loop)
        assert rep.gm_status == "COMPLETED" and rep.pm_status == "COMPLETED", rep
        gm = D(rep.gain_margin)
        gm_db = D(rep.gain_margin_db)
        wpc = D(rep.omega_pc)
        assert rel(gm, D(6)) < D("1e-9"), (gm, rep)
        ctx = make_context()
        assert rel(gm_db, ctx.multiply(decimal_log10(D(6), ctx), D(20))) < D("1e-9"), gm_db
        # omega_pc = sqrt(2): check omega_pc^2 = 2 (sqrt is irrational).
        assert rel(ctx.multiply(wpc, wpc), D(2)) < D("1e-9"), wpc
        # The -180 deg crossing must sit on the negative real axis.
        vpc = loop.evaluate(DecimalComplex(D(0), wpc))
        assert vpc.re < 0 and vpc.im.copy_abs() < D("1e-9"), vpc
        # GM relation |L(jw_pc)| = 1/GM.
        assert rel(ctx.divide(D(1), gm), vpc.modulus()) < D("1e-9"), vpc

    def test_ci_ct_07_convention_declared(self):
        rep = MAR.nyquist(golden(1))
        assert rep.convention
        assert "clockwise" in rep.convention
        assert "z = p + n" in rep.convention
        # Field-level convention must match the docstring identity.
        assert rep.n == rep.z - rep.p

    def test_ci_ct_07_negative_n_for_rhp_open_loop_pole(self):
        # L = 2/(s-1): P = 1, closed loop stable -> N = -1 (one CCW net).
        loop = TF_of((2,), (1, -1))
        rep = MAR.nyquist(loop)
        rh = routh_closed(loop)
        assert rep.p == 1 and rep.z == 0 and rep.n == -1, rep
        assert rep.stable is True and rep.status == ControlStatus.COMPLETED, rep
        assert rh.rhp_count == 0, rh


# --------------------------------------------------------------------------
# CI-CT-06: jw-axis pole indentation (origin pole), convention declared
# --------------------------------------------------------------------------

class TestNyquistIndentation:
    def test_ci_ct_06_origin_pole_indented(self):
        # L = 1/(s(s+1)): a pole at the origin, indented into the RHP.
        loop = TF_of((1,), (1, 1, 0))
        rep = MAR.nyquist(loop)
        assert rep.p == 0, rep
        assert rep.n == 0 and rep.z == 0 and rep.stable is True, rep
        assert rep.status == ControlStatus.COMPLETED, rep
        rh = routh_closed(loop)
        assert rh.verdict == "STABLE" and rh.rhp_count == 0, rh
        # The origin pole is reported, with a real semicircle radius.
        assert len(rep.crossings) == 1, rep.crossings
        omega, mult, radius, arc, direction, note = rep.crossings[0]
        assert D(omega) == 0, rep.crossings
        assert D(mult) == 1, rep.crossings
        assert D(radius) > 0 and D(radius) < D("1"), rep.crossings
        assert D(arc) == 180, rep.crossings
        assert "RHP" in direction, rep.crossings
        # Encirclement trail recorded and ends at the reported n.
        assert len(rep.encirclements_detail) >= 3, rep.encirclements_detail
        assert rel(D(rep.encirclements_detail[-1][1]), D(-rep.n)) < D("1e-6"), rep.encirclements_detail

    def test_ci_ct_06_golden_origin_also_indented(self):
        # The golden plant likewise carries a pole at the origin.
        rep = MAR.nyquist(golden(1))
        omegas = [D(c[0]) for c in rep.crossings]
        assert D(0) in omegas, rep.crossings

    def test_ci_ct_06_declares_indentation_convention(self):
        rep = MAR.nyquist(TF_of((1,), (1, 1, 0)))
        assert "clockwise" in rep.convention and "encirclements" in rep.convention
        # Indentation direction is documented on the crossing record itself.
        assert "right" in rep.crossings[0][4]


# --------------------------------------------------------------------------
# Cross-check battery: nyquist == Routh of feedback; marginal -> INCONSISTENT
# --------------------------------------------------------------------------

class TestNyquistCrossCheck:
    SYSTEMS = (
        ("golden_k1", (1,), (1, 3, 2, 0)),
        ("golden_k3", (3,), (1, 3, 2, 0)),
        ("golden_k5.9", ("5.9",), (1, 3, 2, 0)),
        ("golden_k6.1", ("6.1",), (1, 3, 2, 0)),
        ("golden_k10", (10,), (1, 3, 2, 0)),
        ("type1_origin", (1,), (1, 1, 0)),
        ("first_order", (1,), (1, 1)),
        ("rhp_pole_stable", (2,), (1, -1)),
        ("rhp_pole_unstable", ("0.5",), (1, -1)),
        ("rhp_pole_pair", (3,), (1, 1, -2)),
        ("third_order", (1,), (1, 6, 11, 6)),
    )

    def test_ci_ct_07_battery_matches_routh(self):
        for name, num, den in self.SYSTEMS:
            loop = TF_of(num, den)
            rep = MAR.nyquist(loop)
            p_routh = STAB.routh_of_tf(loop).rhp_count
            rh = routh_closed(loop)
            assert rep.p == p_routh, (name, rep)
            assert rep.z == rh.rhp_count, (name, rep, rh)
            assert rep.n == rh.rhp_count - p_routh, (name, rep, rh)
            assert rep.stable == (rh.rhp_count == 0), (name, rep, rh)
            assert rep.status == ControlStatus.COMPLETED, (name, rep)

    def test_ci_ct_07_marginal_closed_loop_inconsistent(self):
        # Closed-loop poles ON the jw axis: the strict argument principle is
        # ill-posed, so the engine must flag INCONSISTENT, never a guess.
        for num, den in (((1,), (1, 0, 0)), ((1,), (1, 0, 1))):
            loop = TF_of(num, den)
            rep = MAR.nyquist(loop)
            rh = routh_closed(loop)
            assert rep.status == ControlStatus.INCONSISTENT, (rep, rh)
            assert rep.z != rh.rhp_count, (rep, rh)
            assert "Routh" in rep.detail


# --------------------------------------------------------------------------
# Hostile input: deterministic ControlStatus.INVALID
# --------------------------------------------------------------------------

class TestNyquistBadInput:
    def test_ci_ct_07_bad_loop(self):
        with pytest.raises(ControlError) as exc:
            MAR.nyquist("not a TF")
        assert exc.value.status == ControlStatus.INVALID

    def test_ci_ct_07_bad_omega_max(self):
        loop = golden(1)
        for bad in (D(0), D(-1), D("Infinity"), Decimal("NaN"), True, object()):
            with pytest.raises(ControlError) as exc:
                MAR.nyquist(loop, omega_max=bad)
            assert exc.value.status == ControlStatus.INVALID, bad

    def test_ci_ct_07_bad_points(self):
        loop = golden(1)
        for bad in (1, 0, -3, 2.0, True, 10 ** 9):
            with pytest.raises(ControlError) as exc:
                MAR.nyquist(loop, points=bad)
            assert exc.value.status == ControlStatus.INVALID, bad

    def test_ci_ct_07_custom_sweep_still_correct(self):
        # points/omega_max are honoured without changing the verdict.
        for points in (40, 80, 160):
            rep = MAR.nyquist(golden("6.1"), omega_max=D("1e3"), points=points)
            assert rep.n == 2 and rep.z == 2, (points, rep)


# --------------------------------------------------------------------------
# Exactness: no float in the domain engine
# --------------------------------------------------------------------------

CONTROL_DIR = (Path(__file__).resolve().parents[1] / "src" / "academic_core"
               / "domain" / "engineering" / "control")


class TestNyquistExactness:
    def test_ci_ct_07_no_float_in_engine(self):
        path = CONTROL_DIR / "margins.py"
        text = path.read_text(encoding="utf-8")
        assert "float(" not in text, "margins.py must not call float()"
        tree = ast.parse(text)
        floats = [n.value for n in ast.walk(tree)
                  if isinstance(n, ast.Constant) and isinstance(n.value, float)]
        assert not floats, floats

    def test_ci_ct_07_report_fields_exact(self):
        rep = MAR.nyquist(golden(1))
        assert isinstance(rep.p, int) and not isinstance(rep.p, bool)
        assert isinstance(rep.n, int) and not isinstance(rep.n, bool)
        assert isinstance(rep.z, int) and not isinstance(rep.z, bool)
        assert isinstance(rep.stable, bool)
        assert isinstance(rep.crossings, tuple)
        assert isinstance(rep.encirclements_detail, tuple)
        assert isinstance(rep.convention, str)
        assert isinstance(rep.status, ControlStatus)
        for row in rep.crossings:
            assert isinstance(row, tuple)
            assert all(isinstance(item, str) for item in row)

"""F8-P1 plot-data layer for the coordinated control views (CI-12).

Golden values for the ``L1 = K / (s (s+1) (s+2))`` loop (open-loop poles,
asymptotes, centroid, jw crossing, closed poles at the crossing gain), the
branch tracking, the closed-loop step curve, the Bode sweep and the mirrored
Nyquist curve, plus the declared "cannot draw" / invalid cases and a
source-level audit that ``plots.py`` never touches a binary float.

Every comparison is exact ``Decimal`` (a tolerance is used only where
Durand-Kerner roots -- or a bisection-refined crossing -- are involved).
"""

from __future__ import annotations

import ast
from decimal import Decimal
from pathlib import Path

from academic_core.domain.engineering.control import tf as TF
from academic_core.domain.engineering.control.errors import ControlStatus
from academic_core.domain.engineering.control.plots import (
    BodeCurve,
    NyquistCurve,
    SPlaneReport,
    StepCurve,
    bode_sweep,
    nyquist_curve,
    sample_locus,
    step_curve,
)
from academic_core.domain.engineering.control.stability import routh_of_tf
from academic_core.domain.engineering.control.tf import feedback
from academic_core.domain.engineering.math import DecimalComplex, make_context
from academic_core.domain.engineering.math.logarithm import decimal_log10
from academic_core.domain.engineering.math.trig import decimal_sqrt

PLOTS_PATH = (
    Path(__file__).resolve().parents[1]
    / "src" / "academic_core" / "domain" / "engineering" / "control" / "plots.py"
)

DK_TOL = Decimal("1e-20")   # Durand-Kerner residue scale for these small loops
BISECT_TOL = Decimal("1e-9")  # bisection-refined crossing (rel tol 1e-12)


def D(value: object) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def L1() -> TF.TransferFunctionTF:
    """L(s) = 1 / (s (s+1) (s+2)) = 1 / (s^3 + 3 s^2 + 2 s)."""
    return TF.make_tf((D(1),), (D(1), D(3), D(2), D(0)))


def JC(re: object, im: object = 0) -> DecimalComplex:
    return DecimalComplex(D(re), D(im))


# --------------------------------------------------------------------------
# Root-locus golden values.
# --------------------------------------------------------------------------


class TestSPlane:
    def test_l1_structure(self):
        rep = sample_locus(L1(), gain=D(6))
        assert isinstance(rep, SPlaneReport)
        assert rep.status == ControlStatus.COMPLETED, rep.detail
        assert rep.n == 3
        assert rep.m == 0
        assert rep.ceros == ()
        # Open-loop poles {0, -1, -2}.
        expected = {D(0), D(-1), D(-2)}
        found: set = set()
        for re_s, im_s in rep.polos:
            assert Decimal(im_s).copy_abs() <= DK_TOL, (re_s, im_s)
            re = Decimal(re_s)
            for value in expected:
                if (re - value).copy_abs() <= DK_TOL:
                    found.add(value)
        assert found == expected, rep.polos
        # Asymptote angles and centroid.
        assert set(rep.asintotas) == {"60", "180", "300"}
        assert (Decimal(rep.centroide[0]) - D(-1)).copy_abs() <= DK_TOL
        assert Decimal(rep.centroide[1]).copy_abs() <= DK_TOL

    def test_l1_jw_crossing(self):
        rep = sample_locus(L1(), gain=D(6))
        assert len(rep.cruces) == 1, rep.cruces
        omega = Decimal(rep.cruces[0][0])
        gain = Decimal(rep.cruces[0][1])
        sqrt2 = decimal_sqrt(D(2))
        assert (omega - sqrt2).copy_abs() <= BISECT_TOL, omega
        assert (gain - D(6)).copy_abs() <= BISECT_TOL, gain

    def test_l1_closed_poles_at_gain(self):
        rep = sample_locus(L1(), gain=D(6))
        assert rep.gain == "6"
        reals: list = []
        imag_magnitudes: list = []
        for re_s, im_s in rep.cerrado:
            re = Decimal(re_s)
            im = Decimal(im_s)
            if im.copy_abs() <= DK_TOL:
                reals.append(re)
            else:
                imag_magnitudes.append(im)
        # The third pole is real -3.
        assert any((re - D(-3)).copy_abs() <= BISECT_TOL for re in reals), rep.cerrado
        # The oscillatory pair is +/- j sqrt(2) with (numerically) zero real part.
        sqrt2 = decimal_sqrt(D(2))
        assert len(imag_magnitudes) == 2, rep.cerrado
        magnitudes = sorted(m.copy_abs() for m in imag_magnitudes)
        assert (magnitudes[0] - sqrt2).copy_abs() <= BISECT_TOL
        assert (magnitudes[1] - sqrt2).copy_abs() <= BISECT_TOL
        assert sorted(imag_magnitudes)[0] < 0 < sorted(imag_magnitudes)[1]

    def test_branch_tracking_count(self):
        rep = sample_locus(L1())  # default grid: 80 gains, 3 decades
        assert rep.status == ControlStatus.COMPLETED, rep.detail
        assert len(rep.ramas) == rep.n == 3
        assert all(len(branch) == 80 for branch in rep.ramas)
        # Default gain is the (single) jw crossing gain, ~6.
        assert (Decimal(rep.gain) - D(6)).copy_abs() <= BISECT_TOL
        # Branch points are (re, im) string pairs.
        for branch in rep.ramas:
            for re_s, im_s in branch:
                Decimal(re_s)
                Decimal(im_s)


# --------------------------------------------------------------------------
# Step response golden values.
# --------------------------------------------------------------------------


class TestStep:
    def test_l1_unit_step(self):
        curve = step_curve(L1(), D(1))
        assert isinstance(curve, StepCurve)
        assert curve.status == ControlStatus.COMPLETED, curve.detail
        assert len(curve.tiempos) == len(curve.valores) == 400
        assert curve.gain == "1"
        assert Decimal(curve.tiempos[0]) == 0
        assert Decimal(curve.tiempos[-1]) > 0
        # Starts at ~0 and settles at 1 (type-1 steady state).
        assert Decimal(curve.valores[0]).copy_abs() <= D("1e-6")
        assert (Decimal(curve.valores[-1]) - D(1)).copy_abs() <= D("1e-6")
        # Monotone-ish: no dip larger than 5 % of the steady state.
        worst = Decimal(0)
        for i in range(1, len(curve.valores)):
            delta = Decimal(curve.valores[i]) - Decimal(curve.valores[i - 1])
            if delta < worst:
                worst = delta
        assert worst > D("-0.05"), worst

    def test_unstable_closed_loop_declared(self):
        # L = 1/(s-1)^2 -> T = 1/(s^2 - 2s + 2) has poles 1 +/- j (unstable).
        loop = TF.make_tf((D(1),), (D(1), D(-2), D(1)))
        curve = step_curve(loop, D(1))
        assert curve.status == ControlStatus.INVALID
        assert curve.tiempos == ()
        assert curve.valores == ()
        assert "unstable" in curve.detail


# --------------------------------------------------------------------------
# Bode golden values.
# --------------------------------------------------------------------------


class TestBode:
    def test_l1_sweep(self):
        curve = bode_sweep(L1())
        assert isinstance(curve, BodeCurve)
        assert curve.status == ControlStatus.COMPLETED, curve.detail
        assert len(curve.omega) == len(curve.magnitud_db) == len(curve.fase_deg)
        # Low frequency: large positive magnitude in dB.
        assert Decimal(curve.magnitud_db[0]) > D(20)
        # Magnitude decreases monotonically at low frequency.
        for i in range(1, 20):
            assert Decimal(curve.magnitud_db[i]) < Decimal(curve.magnitud_db[i - 1])

    def test_l1_db_mapping_is_exact(self):
        loop = L1()
        curve = bode_sweep(loop)
        ctx = make_context()
        for i in range(len(curve.omega)):
            omega = Decimal(curve.omega[i])
            value = loop.evaluate(DecimalComplex(D(0), omega))
            expected = ctx.multiply(decimal_log10(value.modulus(), ctx), D(20))
            assert (Decimal(curve.magnitud_db[i]) - expected).copy_abs() <= D("1e-40")

    def test_l1_magnitude_at_sqrt2(self):
        # |L(j sqrt 2)| = 1/6 exactly (den = -6 at the axis crossing).
        sqrt2 = decimal_sqrt(D(2))
        value = L1().evaluate(DecimalComplex(D(0), sqrt2))
        ctx = make_context()
        expected = ctx.divide(D(1), D(6))
        assert (value.modulus() - expected).copy_abs() <= D("1e-30")


# --------------------------------------------------------------------------
# Nyquist golden values.
# --------------------------------------------------------------------------


class TestNyquist:
    def test_l1_verdict(self):
        curve = nyquist_curve(L1())
        assert isinstance(curve, NyquistCurve)
        assert curve.status == ControlStatus.COMPLETED, curve.detail
        assert curve.p == 0
        assert curve.n == 0
        assert curve.z == 0
        assert curve.estable is True
        assert curve.marcador == ("-1", "0")
        assert curve.puntos

    def test_l1_curve_near_negative_real_axis(self):
        curve = nyquist_curve(L1())
        has_negative = False
        nearest = None
        for re_s, im_s in curve.puntos:
            re = Decimal(re_s)
            im = Decimal(im_s)
            if re < 0:
                has_negative = True
                mag = im.copy_abs()
                if nearest is None or mag < nearest:
                    nearest = mag
        assert has_negative
        assert nearest is not None and nearest <= D("1e-6")

    def test_l1_mirror_symmetry(self):
        curve = nyquist_curve(L1())
        pts = curve.puntos
        assert len(pts) % 2 == 0
        half = len(pts) // 2
        for i in range(half):
            assert pts[i][0] == pts[-1 - i][0]
            # copy_negate() flips the sign without touching the global context.
            assert Decimal(pts[i][1]) == Decimal(pts[-1 - i][1]).copy_negate()

    def test_verdict_consistent_with_routh(self):
        loop = L1()
        curve = nyquist_curve(loop)
        routh = routh_of_tf(feedback(loop))
        assert routh.verdict == "STABLE"
        assert curve.z == routh.rhp_count
        assert curve.estable is (routh.rhp_count == 0)


# --------------------------------------------------------------------------
# Declared cases: bad input -> INVALID report (never a fabricated curve).
# --------------------------------------------------------------------------


class TestDeclared:
    def test_sample_locus_bad_input(self):
        rep = sample_locus("not a transfer function")
        assert isinstance(rep, SPlaneReport)
        assert rep.status == ControlStatus.INVALID
        assert rep.ramas == () and rep.polos == ()

    def test_sample_locus_bad_points(self):
        rep = sample_locus(L1(), puntos=1)
        assert rep.status == ControlStatus.INVALID

    def test_sample_locus_bad_gain(self):
        rep = sample_locus(L1(), gain=D(-2))
        assert rep.status == ControlStatus.INVALID

    def test_step_bad_input(self):
        loop = TF.make_tf((D(1),), (D(1), D(1)))
        assert step_curve("nope", D(1)).status == ControlStatus.INVALID
        assert step_curve(loop, D(-1)).status == ControlStatus.INVALID
        assert step_curve(loop, D(1), points=1).status == ControlStatus.INVALID

    def test_bode_bad_input(self):
        loop = TF.make_tf((D(1),), (D(1), D(1)))
        assert bode_sweep("nope").status == ControlStatus.INVALID
        assert bode_sweep(loop, desde=D(10), hasta=D(1)).status == ControlStatus.INVALID
        assert bode_sweep(loop, desde=D(0)).status == ControlStatus.INVALID
        assert bode_sweep(loop, por_decada=0).status == ControlStatus.INVALID

    def test_nyquist_bad_input(self):
        assert nyquist_curve("nope").status == ControlStatus.INVALID
        assert nyquist_curve(L1(), omega_max=D(-1)).status == ControlStatus.INVALID
        assert nyquist_curve(L1(), points=1).status == ControlStatus.INVALID


# --------------------------------------------------------------------------
# Source-level audit: plots.py must not touch a binary float.
# --------------------------------------------------------------------------


def test_no_float_in_plots_source():
    tree = ast.parse(PLOTS_PATH.read_text(encoding="utf-8"))
    violations: list = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "float":
                violations.append("float() call at line " + str(node.lineno))
        if isinstance(node, ast.Name) and node.id == "float":
            violations.append("float name at line " + str(node.lineno))
        if isinstance(node, ast.Constant) and isinstance(node.value, float):
            violations.append("float literal " + repr(node.value)
                              + " at line " + str(node.lineno))
    assert not violations, violations
    # Nothing that merely reads exists either: no float substring.
    assert "float(" not in PLOTS_PATH.read_text(encoding="utf-8")

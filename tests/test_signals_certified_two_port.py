"""Fourth round of SIG-GAP-07 residual limits (2026-12-21): two-port conversions, elements, stubs, Γ angle and link
budget return the correctly rounded value of the exact formula.

Oracle: mpmath at 120 digits (400 for extreme cases), rounded through an exact Fraction by CPython's int/int
division, compared bit for bit.  Where possible the oracle uses another formula than the code: S ↔ Z through
the matrix identity Z = F⁻¹(I − S)⁻¹(S·G + G*)F instead of Frickey's entries, the stub through the
quadratic in tan βd instead of reflection angles, and the second stub through the admittance transformed
along the line.  The samples are seeded; they are evidence for those inputs, not a proof of the transcription.
"""
from __future__ import annotations

import math
import random
from fractions import Fraction as F

import pytest

mp = pytest.importorskip("mpmath")

from academic_core.domain.circuits.certified import rf_matching as cm
from academic_core.domain.circuits.certified import rf_two_port as tp
from academic_core.domain.circuits.certified.rigorous_interval import (
    Iv,
    atan2_turns_iv,
    atan_iv,
    _atan_series_fixed,
    attenuation_iv,
    sin_cos_pi_iv,
)
from academic_core.domain.circuits.certified.satcom_link import link_budget
from academic_core.domain.signals import s_parameters as sp
from academic_core.domain.signals import touchstone_io as ts
from academic_core.domain.signals import transmission_lines as tl
from academic_core.domain.signals import trs_noise_link as tn


@pytest.fixture(autouse=True)
def _digits():
    with mp.workdps(120):
        yield


def frac(x) -> F:
    sign, man, exp, _ = mp.mpf(x)._mpf_
    v = F(man) * F(2) ** exp
    return -v if sign else v


def rn(x) -> float:
    q = frac(x)
    return q.numerator / q.denominator


def rc(z) -> complex:
    z = mp.mpc(z)
    return complex(rn(z.real), rn(z.imag))


def cx(rng, scale=1.0) -> complex:
    return complex(rng.uniform(-scale, scale), rng.uniform(-scale, scale))


# ----------------------------------------------------------------- kernel

@pytest.mark.parametrize("p", [1, 5, 30, 120])
def test_atan_and_exact_angle_enclosures_contain_the_value(p):
    rng = random.Random(p)
    qs = [F(1), F(-1), F(1, 3), F(10) ** 300, F(1, 10 ** 300), F(2) ** -1074]
    qs += [F(rng.uniform(-1, 1) * 10 ** rng.randint(-40, 40)) for _ in range(60)]
    with mp.workdps(400):
        for q in qs:
            v = atan_iv(Iv(q), p)
            assert v.lo <= frac(mp.atan(mp.mpf(q.numerator) / q.denominator)) <= v.hi
            w = atan_iv(Iv(min(q, q * 2), max(q, q * 2)), p)
            assert w.lo <= v.hi and v.lo <= w.hi
            a, b = F(rng.uniform(-9, 9)), F(rng.uniform(-9, 9))
            t = atan2_turns_iv(a, b, p)
            assert t.lo <= frac(mp.atan2(mp.mpf(float(a)), mp.mpf(float(b))) / (2 * mp.pi)) <= t.hi
            r = F(rng.uniform(-1e6, 1e6))
            s, c = sin_cos_pi_iv(r, p)
            assert s.lo <= frac(mp.sinpi(mp.mpf(float(r)))) <= s.hi
            assert c.lo <= frac(mp.cospi(mp.mpf(float(r)))) <= c.hi


def test_atan_series_error_bound_at_low_scales():
    """At 4 to 12 bits the truncations are visible: the tracked error must cover them for every argument."""
    for scale in range(4, 13):
        for zf in range(0, (1 << scale) // 4 + 1):
            s, e = _atan_series_fixed(zf, scale)
            assert abs(s - frac(mp.atan(mp.mpf(zf) / (1 << scale))) * (1 << scale)) <= e


def test_atan_keeps_relative_accuracy_for_tiny_arguments():
    for q in (F(2) ** -1074, F(1, 10 ** 600)):
        v = atan_iv(Iv(q), 30)
        assert (v.hi - v.lo) / q < F(1, 10 ** 28)


def test_abcd_from_s_with_complex_references_on_both_ports():
    rng = random.Random(40)
    for _ in range(20):
        s = [cx(rng) for _ in range(4)]
        r1, r2 = (complex(rng.uniform(1, 90), rng.uniform(-60, 60)) for _ in range(2))
        m = tp.abcd_from_s(*s, r1, r2)
        z = z_from_s(s, r1, r2)
        assert tp.to_z(m) == flat(z) and tp.to_abcd(m) == flat(abcd_from_z(z))


def test_exact_points_of_the_kernel():
    assert [tuple(float(v.lo) for v in sin_cos_pi_iv(F(k, 2), 30)) for k in range(4)] == \
        [(0, 1), (1, 0), (0, -1), (-1, 0)]
    assert all(v.is_point for k in range(-9, 9) for v in sin_cos_pi_iv(F(k, 2), 1))
    for y, x, t in ((0, 1, 0), (0, -1, F(1, 2)), (1, 0, F(1, 4)), (-1, 0, F(-1, 4))):
        v = atan2_turns_iv(F(y), F(x), 5)
        assert v.is_point and v.lo == t
    assert attenuation_iv(F(10) ** 9, 30).hi < F(1, 10 ** 2200)


# ----------------------------------------------------------------- two-port conversions

def z_from_s(s, r1, r2):
    """Z = F⁻¹(I − S)⁻¹(S·G + G*)F, F = diag(1/(2√Re Z_k)) (Kurokawa), as mpmath matrices."""
    m = mp.matrix([[s[0], s[1]], [s[2], s[3]]])
    g = mp.diag([mp.mpc(r1), mp.mpc(r2)])
    f = mp.diag([1 / (2 * mp.sqrt(mp.mpc(r1).real)), 1 / (2 * mp.sqrt(mp.mpc(r2).real))])
    return f ** -1 * (mp.eye(2) - m) ** -1 * (m * g + g.apply(mp.conj)) * f


def s_from_z(z, r1, r2):
    """S = F(Z − G*)(Z + G)⁻¹F⁻¹."""
    g = mp.diag([mp.mpc(r1), mp.mpc(r2)])
    f = mp.diag([1 / (2 * mp.sqrt(mp.mpc(r1).real)), 1 / (2 * mp.sqrt(mp.mpc(r2).real))])
    return f * (z - g.apply(mp.conj)) * (z + g) ** -1 * f ** -1


def abcd_from_z(z):
    d = z[0, 0] * z[1, 1] - z[0, 1] * z[1, 0]
    return mp.matrix([[z[0, 0] / z[1, 0], d / z[1, 0]], [1 / z[1, 0], z[1, 1] / z[1, 0]]])


def flat(m):
    return tuple(rc(m[i, j]) for i in (0, 1) for j in (0, 1))


def entries(s):
    return s.s11, s.s12, s.s21, s.s22


def test_conversions_are_correctly_rounded_end_to_end():
    rng = random.Random(41)
    for i in range(60):
        r2 = None if i % 2 else complex(rng.uniform(1, 200), rng.uniform(-80, 80))
        s = sp.SMatrix(cx(rng), cx(rng), cx(rng), cx(rng), rng.choice([50.0, 75.0, 0.1]), r2)
        z = z_from_s(entries(s), s.z0, s.z0 if r2 is None else r2)
        ab = abcd_from_z(z)
        assert sp.s_to_z(s) == flat(z)
        assert sp.s_to_y(s) == flat(z ** -1)
        assert sp.s_to_abcd(s) == flat(ab)
        assert entries(s.renormalized(33.0)) == flat(s_from_z(z, 33, 33))
        zf = [cx(rng, 100) for _ in range(4)]
        zm = mp.matrix([[zf[0], zf[1]], [zf[2], zf[3]]])
        assert entries(sp.z_to_s(*zf, z0=50.0)) == flat(s_from_z(zm, 50, 50))
        yf = [cx(rng, 0.1) for _ in range(4)]
        ym = mp.matrix([[yf[0], yf[1]], [yf[2], yf[3]]])
        assert entries(sp.y_to_s(*yf, z0=50.0)) == flat(s_from_z(ym ** -1, 50, 50))
        m2 = tuple(cx(rng, 5) for _ in range(4))
        ab2 = mp.matrix([[m2[0], m2[1]], [m2[2], m2[3]]])
        got = sp.cascade_abcd(m2, m2)
        assert got == flat(ab2 * ab2)
        det = ab2[0, 0] * ab2[1, 1] - ab2[0, 1] * ab2[1, 0]
        z2 = mp.matrix([[ab2[0, 0], det], [1, ab2[1, 1]]]) / ab2[1, 0]
        assert entries(sp.abcd_to_s(*m2, z0=50.0)) == flat(s_from_z(z2, 50, 50))
        # cascade of S with mixed references
        t = sp.SMatrix(cx(rng), cx(rng), cx(rng), cx(rng), 75.0)
        tot = ab * abcd_from_z(z_from_s(entries(t), 75, 75))
        det = tot[0, 0] * tot[1, 1] - tot[0, 1] * tot[1, 0]
        z3 = mp.matrix([[tot[0, 0], det], [1, tot[1, 1]]]) / tot[1, 0]
        assert entries(sp.cascade_s_matrices(s, t)) == flat(s_from_z(z3, s.z0, s.z0))


def test_smatrix_scalars_are_correctly_rounded():
    rng = random.Random(42)
    for i in range(80):
        a, b, c, d = (cx(rng) for _ in range(4))
        r2 = complex(rng.uniform(1, 90), rng.uniform(-40, 40)) if i % 4 == 0 else None
        s = sp.SMatrix(a, b, c, d, 50.0, r2)  # s11, s21, s12, s22
        assert s.delta == rc(mp.mpc(a) * mp.mpc(d) - mp.mpc(c) * mp.mpc(b))
        w = mp.matrix([[a, c], [b, d]]) if r2 is None else s_from_z(z_from_s(entries(s), 50, r2), 50, 50)
        dl = w[0, 0] * w[1, 1] - w[0, 1] * w[1, 0]
        k = (1 - abs(w[0, 0]) ** 2 - abs(w[1, 1]) ** 2 + abs(dl) ** 2) / (2 * abs(w[0, 1] * w[1, 0]))
        assert s.stability_k_factor == rn(k)
    assert math.isnan(sp.SMatrix(0.1, 0.9, 0.0, 0.1).stability_k_factor)


def test_exact_zeros_and_singularities():
    # series 25 ohm: no Z matrix, but a Y matrix (the canonical detour through Z rejected it until 2026-12-21)
    s = sp.SMatrix(0.2, 0.8, 0.8, 0.2, 50.0)
    m = tp.abcd_from_floats(1, 25, 0, 1)
    assert tp.to_y(m) == (0.04, -0.04, -0.04, 0.04)
    with pytest.raises(ZeroDivisionError):
        tp.to_z(m)
    y = sp.y_to_s(0.0625, -0.0625, -0.0625, 0.0625, z0=16.0)  # det Y = 0, exact binary data: series 16 ohm
    assert entries(y) == tuple(rn(mp.mpf(v) / 3) for v in (1, 2, 2, 1))
    assert sp.cascade_abcd((1, 25, 0, 1), (1, 25, 0, 1)) == (1, 50, 0, 1)
    with pytest.raises(ZeroDivisionError):
        sp.s_to_y(sp.SMatrix(-0.5, 0.5, 0.5, -0.5))  # shunt element: B = 0 exactly
    assert sp.s_to_abcd(sp.SMatrix(-0.5, 0.5, 0.5, -0.5))[1] == 0
    for fn in (sp.s_to_abcd, sp.s_to_z, sp.s_to_y):
        with pytest.raises(ZeroDivisionError):
            fn(sp.SMatrix(0.1, 0.0, 0.5, 0.1))
    assert s.is_symmetric and s.is_reciprocal


def test_canonical_y_abcd_conversions_accept_a_series_element():
    from decimal import Decimal as D
    from academic_core.domain.circuits.control.errors import ControlError
    from academic_core.domain.circuits.math import DecimalComplex as DC
    from academic_core.domain.circuits.rf import networks as nw
    c = lambda v: DC(D(v), D(0))
    y = nw.abcd_to_y(nw.make_abcd(c(1), c(25), c(0), c(1)))
    assert [v.re for v in (y.a11, y.a12, y.a21, y.a22)] == [D("0.04"), D("-0.04"), D("-0.04"), D("0.04")]
    back = nw.y_to_abcd(y)
    assert [v.re for v in (back.a11, back.a12, back.a21, back.a22)] == [1, 25, 0, 1]
    with pytest.raises(ControlError):
        nw.abcd_to_y(nw.make_abcd(c(1), c(0), c("0.1"), c(1)))
    # and the general case agrees with the old route through Z
    m = nw.make_abcd(c(2), c(30), c("0.1"), c(2))
    a, b = nw.abcd_to_y(m), nw.z_to_y(nw.abcd_to_z(m))
    assert all(abs(getattr(a, k).re - getattr(b, k).re) < D("1e-45") for k in ("a11", "a12", "a21", "a22"))


def test_tolerance_predicates_decide_on_exact_values():
    t = 1e-4
    assert not sp.SMatrix(0, t, 0.0, 0).is_reciprocal  # |S12 - S21| == tol is not < tol
    assert sp.SMatrix(0, math.nextafter(t, 0), 0.0, 0).is_reciprocal
    assert not sp.SMatrix(0.5, 0, 0, 0.5 + 2 * t).is_symmetric
    assert sp.SMatrix(0.6, 0.8j, 0.8j, 0.6).is_lossless
    assert not sp.SMatrix(0.6, 0.8, 0.8, 0.6).is_lossless  # not orthogonal columns


# ----------------------------------------------------------------- elements

def test_line_stub_and_sweep_are_correctly_rounded():
    rng = random.Random(43)
    for i in range(40):
        f, l, zc, vp, z0 = rng.uniform(1e8, 5e9), rng.uniform(0, 0.4), rng.uniform(5, 200), rng.uniform(1e8, 3e8), 50.0
        al = [0.0, 1e-9, 0.7, 40.0][i % 4]
        g = mp.mpc(mp.mpf(al) * mp.log(10) / 20, 2 * mp.pi * mp.mpf(f) / mp.mpf(vp)) * mp.mpf(l)
        m = mp.matrix([[mp.cosh(g), mp.mpf(zc) * mp.sinh(g)], [mp.sinh(g) / mp.mpf(zc), mp.cosh(g)]])
        z = mp.matrix([[m[0, 0], 1], [1, m[1, 1]]]) / m[1, 0]
        want = flat(s_from_z(z, 50, 50))
        got = sp.s_matrix_transmission_line(f, l, zc, vp, al, z0)
        assert (got.s11, got.s21) == (want[0], want[2])
        b = 2 * mp.pi * mp.mpf(f) * mp.mpf(l) / mp.mpf(vp)
        for top in ("shunt", "series"):
            for st in ("short", "open"):
                x = mp.mpc(0, mp.mpf(zc) * mp.tan(b)) if st == "short" else mp.mpc(0, -mp.mpf(zc) * mp.cot(b))
                q = x / 50 if top == "series" else 50 / x
                got = sp.s_matrix_stub(f, l, top, st, zc, vp, z0)
                assert got.s11 == rc((q if top == "series" else -q) / (2 + q))
                assert got.s21 == rc(2 / (2 + q))
    for top in ("shunt", "series"):
        for st in ("short", "open"):
            zl = complex(rng.uniform(5, 200), rng.uniform(-90, 90))
            sol = tl.solve_single_stub_matching(zl, 50.0, 1e9, 2e8, top, st).solutions[0]
            sw = ts.simulate_stub_matched_network(3e8, 2.9e9, 9, zl, 50.0, 2e8, sol, top, st)
            for f, s in zip(sw.frequencies_hz, sw.s_matrices):
                bs, bl = (2 * mp.pi * mp.mpf(f) * mp.mpf(v) / 2e8 for v in (sol.stub_length_m, sol.distance_m))
                x = mp.mpc(0, 50 * mp.tan(bs)) if st == "short" else mp.mpc(0, -50 * mp.cot(bs))
                el = mp.matrix([[1, 0], [1 / x, 1]]) if top == "shunt" else mp.matrix([[1, x], [0, 1]])
                m = el * mp.matrix([[mp.cos(bl), mp.mpc(0, 50 * mp.sin(bl))], [mp.mpc(0, mp.sin(bl) / 50), mp.cos(bl)]])
                z = mp.matrix([[m[0, 0], 1], [1, m[1, 1]]]) / m[1, 0]
                assert entries(s) == flat(s_from_z(z, 50, zl))


def test_exact_quarter_and_half_wave_elements():
    # f·l/vp = 1/4 and 1/2 exactly in binary: the tangent poles are exact, no 1e50 stand-ins
    q, h = dict(f=2.0 ** 30, vp=2.0 ** 28, length=2.0 ** -4), dict(f=2.0 ** 30, vp=2.0 ** 28, length=2.0 ** -3)

    def st(k, top, kind):
        s = sp.s_matrix_stub(k["f"], k["length"], top, kind, 50.0, k["vp"], 50.0)
        return s.s11, s.s21

    assert st(q, "shunt", "short") == (0, 1) == st(h, "shunt", "open") == st(h, "series", "short")
    assert st(q, "shunt", "open") == (-1, 0) == st(h, "shunt", "short")
    assert st(q, "series", "short") == (1, 0) == st(h, "series", "open")
    line = sp.s_matrix_transmission_line(h["f"], h["length"], 75.0, h["vp"])
    assert (line.s11, line.s21) == (0, -1)
    sol = tl.StubSolution(1, 0.0, 0.03, 0.0, h["length"], 0.0, 1 + 0j, 50 + 0j)
    sw = ts.simulate_stub_matched_network(h["f"], 2 * h["f"], 2, 30 + 20j, 50.0, h["vp"], sol, "shunt", "short")
    s = sw.s_matrices[0]
    assert (s.s11, s.s21, s.s12) == (-1, 0, 0) and abs(s.s22) == pytest.approx(1.0, abs=1e-15)


def test_extreme_loss_does_not_overflow():
    s = sp.s_matrix_transmission_line(1e9, 1e4, 75.0, 2e8, 1e3)
    assert s.s21 == 0 and s.s11 == rn(mp.mpf(1) / 5)
    assert sp.s_matrix_attenuator(1e12).s21 == 0


def test_attenuators_are_correctly_rounded():
    for a in (1e-12, 0.1, 3.0, 10.0, 20.0, 61.7, 200.0):
        for z0 in (50.0, 75.3):
            with mp.workdps(400):
                k = mp.power(10, -mp.mpf(a) / 20)
                z = mp.mpf(z0)
                assert sp.s_matrix_attenuator(a, z0).s21 == rn(k)
                assert sp.design_t_attenuator(a, z0) == (rn(z * (1 - k) / (1 + k)), rn(2 * z * k / (1 - k * k)))
                assert sp.design_pi_attenuator(a, z0) == (rn(z * (1 + k) / (1 - k)), rn(z * (1 - k * k) / (2 * k)))
    assert sp.design_t_attenuator(0.0) == (0.0, math.inf) and sp.design_pi_attenuator(0.0) == (math.inf, 0.0)


# ----------------------------------------------------------------- matching

def _mod(x, m=mp.mpf(1) / 2):
    return x - m * mp.floor(x / m)


def _length(b, tangent):
    t = b if tangent else -1 / b
    return _mod(mp.atan(t) / (2 * mp.pi))


def test_single_stub_is_correctly_rounded():
    rng = random.Random(44)
    loads = [complex(rng.uniform(0.5, 400), rng.uniform(-300, 300)) for _ in range(25)]
    loads += [100 + 0j, 25 + 0j, 50 + 1e-3j, complex(1e-10, 20), complex(50.00001, 0)]
    loads += [complex(50 * (1 + 2.0 ** -s), k * 5e31) for s in (50, 52) for k in (1, -1)]  # d or λ/2 − d ~ 1e-46
    f, vp, z0 = 1.3e9, 2.1e8, 50.0
    lam = mp.mpf(vp) / mp.mpf(f)
    for zl in loads:
        for top in ("shunt", "series"):
            w = mp.mpc(zl) / z0
            w = 1 / w if top == "shunt" else w
            g, b = w.real, w.imag
            # immittance along the line w(t) = (w + jt)/(1 + jwt), Re = 1: t²(g² + b² − g) − 2bt + (1 − g) = 0
            qa, qb, qc = g * g + b * b - g, -2 * b, 1 - g
            if abs(qa) < mp.mpf(10) ** -100:
                continue
            root = mp.sqrt(qb * qb - 4 * qa * qc)
            sols = []
            for t in ((-qb + root) / (2 * qa), (-qb - root) / (2 * qa)):
                wd = (w + mp.mpc(0, t)) / (1 + mp.mpc(0, 1) * w * t)
                sols.append((_mod(mp.atan(t) / (2 * mp.pi)), wd))
            sols.sort(key=lambda q: -q[1].imag if top == "shunt" else q[1].imag)
            for st in ("short", "open"):
                rep = tl.solve_single_stub_matching(zl, z0, f, vp, top, st)
                assert len(rep.solutions) == 2
                for got, (d, wd) in zip(rep.solutions, sols):
                    ln = _length(-wd.imag, (st == "open") == (top == "shunt"))
                    assert (got.distance_lambda, got.distance_m) == (rn(d), rn(d * lam))
                    assert (got.stub_length_lambda, got.stub_length_m) == (rn(ln), rn(ln * lam))
                    assert got.stub_susceptance == rn(-wd.imag)
                    y = wd if top == "shunt" else 1 / wd
                    assert got.transformed_admittance == complex(rn(mp.mpf(1) if top == "shunt" else y.real), rn(y.imag))


def test_single_stub_exact_tap_at_the_load_and_at_a_quarter_wave():
    """r = 1: the load (series) or its λ/4 inverse (shunt) already has unit real part.  The canonical engine lost the
    λ/4 root (tan βd = ∞) until 2026-12-21 and gave a single solution."""
    rep = tl.solve_single_stub_matching(50 + 50j, 50.0, 1e9, 2e8, "series", "short")
    assert sorted(s.distance_lambda for s in rep.solutions)[0] == 0.0 and len(rep.solutions) == 2
    rep = tl.solve_single_stub_matching(50 + 50j, 50.0, 1e9, 2e8, "shunt", "open")
    assert 0.25 in [s.distance_lambda for s in rep.solutions] and len(rep.solutions) == 2
    quarter = next(s for s in rep.solutions if s.distance_lambda == 0.25)
    assert quarter.transformed_admittance == 1 + 1j and quarter.stub_length_lambda == 0.375
    y = (1 - 1j) / 2  # y_L = 1/z_L with z = 1 + j; y_L -> z after λ/4
    assert 1 / y == quarter.transformed_admittance
    from decimal import Decimal as D
    from academic_core.domain.circuits.math import DecimalComplex as DC, decimal_pi
    from academic_core.domain.circuits.rf import matching as M
    for fn in (M.single_stub_shunt_match, M.single_stub_series_match):
        zl = DC(D(50), D(50)) if fn is M.single_stub_shunt_match else DC(D(25), D(25))
        c = fn(zl, D(50), 2 * decimal_pi())
        assert 0.25 in {float(s.tap_distance) for s in c} and len(c) == 4


def test_matching_bands_are_gone():
    near = tl.solve_single_stub_matching(complex(50.0001, 0), 50.0, 1e9, 2e8)  # |Γ| = 1e-6: a real, tiny mismatch
    assert len(near.solutions) == 2 and near.vswr_unmatched == rn(mp.mpf(50.0001) / 50)
    exact = tl.solve_single_stub_matching(50 + 0j, 50.0, 1e9, 2e8)
    assert len(exact.solutions) == 1 and exact.solutions[0].stub_length_lambda == 0.25
    assert len(tl.solve_single_stub_matching(complex(1e-12, 5), 50.0, 1e9, 2e8).solutions) == 2
    with pytest.raises(ValueError):
        tl.solve_single_stub_matching(5j, 50.0, 1e9, 2e8)
    assert tl.solve_double_stub_matching(100 + 0j, 50.0, 1e9, 2e8, 1e-6).forbidden_conductance_limit == \
        rn(1 / mp.sin(2 * mp.pi * mp.mpf(1e-6)) ** 2)
    with pytest.raises(ValueError):
        tl.solve_double_stub_matching(100 + 0j, 50.0, 1e9, 2e8, 0.5)


def test_double_stub_is_correctly_rounded():
    rng = random.Random(45)
    loads = [complex(rng.uniform(5, 400), rng.uniform(-300, 300)) for _ in range(20)] + [25 + 25j, 10 + 0j]
    seen = set()
    for zl in loads:
        for d in (0.125, 0.375, 0.2, 0.45, 1.3, 0.0625):
            y = 50 / mp.mpc(zl)
            t = mp.tan(2 * mp.pi * mp.mpf(d))
            gmax = 1 / mp.sin(2 * mp.pi * mp.mpf(d)) ** 2
            for st in ("short", "open"):
                rep = tl.solve_double_stub_matching(zl, 50.0, 1e9, 2e8, d, st)
                assert rep.forbidden_conductance_limit == rn(gmax)
                assert rep.is_matchable == (y.real <= gmax)
                seen.add(rep.is_matchable)
                if not rep.is_matchable:
                    assert rep.solutions == []
                    continue
                g, b = y.real, y.imag
                root = mp.sqrt(g * (1 + t * t) - g * g * t * t)
                want = []
                for sg in (1, -1):
                    bp = (1 - sg * root) / t
                    y1 = mp.mpc(g, bp)
                    b2 = -((y1 + mp.mpc(0, t)) / (1 + mp.mpc(0, t) * y1)).imag
                    if abs(b2) < mp.mpf(10) ** -100:
                        b2 = mp.mpf(0)
                    l2 = (mp.mpf(0) if st == "open" else mp.mpf(1) / 4) if b2 == 0 else _length(b2, st == "open")
                    want.append((bp - b, rn(_length(bp - b, st == "open")), rn(l2)))
                want.sort(key=lambda q: q[0])
                assert rep.solutions == [q[1:] for q in want]
    assert seen == {True, False}


def test_double_stub_exact_edge_of_the_forbidden_region():
    """g = 2 = 1/sin²(3π/4) exactly is still matchable; the 50-digit engine put it on the wrong side of the tie."""
    rep = tl.solve_double_stub_matching(25 + 0j, 50.0, 1e9, 2e8, 0.375, "short")
    assert rep.is_matchable and rep.forbidden_conductance_limit == 2.0 and set(rep.solutions) == {(0.125, 0.125)}


# ----------------------------------------------------------------- angle, percentage, link budget

def test_angle_and_percentage():
    rng = random.Random(46)
    for _ in range(200):
        g = cx(rng) * 10 ** rng.randint(-200, 0)
        with mp.workdps(400):
            assert tl.reflection_polar_deg(g)[1] == rn(mp.atan2(g.imag, g.real) * 180 / mp.pi)
        b, f0 = rng.uniform(0, 1e8), rng.uniform(1e8, 1e10)
        assert tl.fractional_bandwidth_pct(b, f0) == rn(100 * mp.mpf(b) / mp.mpf(f0))
    axes = {1: 0.0, 1j: 90.0, -1: 180.0, -1j: -90.0, 1 + 1j: 45.0, -1 - 1j: -135.0, 0: 0.0, complex(-1, -0.0): 180.0}
    for g, a in axes.items():
        assert tl.reflection_polar_deg(g)[1] == a
    assert tl.reflection_polar_deg(complex(1e-300, 5e-324))[1] == rn(mp.atan(mp.mpf(5e-324) / mp.mpf(1e-300)) * 180 / mp.pi)


def _budget(rng, **kw):
    v = dict(ptx_dbm=rng.uniform(-10, 60), gtx_dbi=rng.uniform(0, 50), tx_losses_db=rng.uniform(0, 5),
             distance_km=rng.uniform(0.01, 4e4), frequency_mhz=rng.uniform(100, 3e4), grx_dbi=rng.uniform(0, 50),
             rx_losses_db=rng.uniform(0, 5), bandwidth_hz=rng.uniform(1e3, 1e9), rx_noise_figure_db=rng.uniform(0, 12),
             required_snr_db=rng.uniform(-5, 30), antenna_temp_k=rng.uniform(3, 400), misc_losses_db=rng.uniform(0, 9))
    v.update(kw)
    return tn.LinkBudgetParameters(**v)


def test_link_budget_is_correctly_rounded():
    rng = random.Random(47)
    cases = [_budget(rng) for _ in range(60)]
    cases += [_budget(rng, rx_noise_figure_db=1e-13, antenna_temp_k=0.0), _budget(rng, rx_noise_figure_db=0.0),
              _budget(rng, misc_losses_db=0.0, rx_noise_figure_db=10.0)]
    for p in cases:
        r = tn.compute_link_budget(p)
        m = mp.mpf
        fspl = 20 * mp.log10(4 * mp.pi * m(p.distance_km) * 1000 * m(p.frequency_mhz) * 10 ** 6 / 299792458)
        tsys = m(p.antenna_temp_k) + 290 * mp.expm1(m(p.rx_noise_figure_db) * mp.log(10) / 10)
        k = mp.mpf(1380649) / mp.mpf(10) ** 29
        noise = 10 * mp.log10(k * tsys * m(p.bandwidth_hz) * 1000)
        eirp = m(p.ptx_dbm) - m(p.tx_losses_db) + m(p.gtx_dbi)
        prx = eirp - fspl - m(p.misc_losses_db) + m(p.grx_dbi) - m(p.rx_losses_db)
        sens = noise + m(p.required_snr_db)
        assert r.eirp_dbm == rn(eirp) and r.free_space_loss_db == rn(fspl) and r.prx_dbm == rn(prx)
        assert r.wavelength_m == rn(m(299792458) / (m(p.frequency_mhz) * 10 ** 6))
        assert r.system_temp_k == rn(tsys) and r.thermal_noise_floor_dbm == rn(noise)
        assert r.g_over_t_dbk == rn(m(p.grx_dbi) - m(p.rx_losses_db) - 10 * mp.log10(tsys))
        assert r.receiver_sensitivity_dbm == rn(sens) and r.fade_margin_db == rn(prx - sens)
        assert r.link_viable == (prx >= sens)
        assert [v for _, v in r.level_waterfall] == [
            p.ptx_dbm, rn(m(p.ptx_dbm) - m(p.tx_losses_db)), r.eirp_dbm, rn(eirp - fspl),
            rn(eirp - fspl + m(p.grx_dbi)), r.prx_dbm, r.receiver_sensitivity_dbm]


def test_link_viability_uses_the_exact_margin_sign():
    """Move the required SNR to the doubles around the margin's zero: the decision follows the exact sign."""
    rng = random.Random(48)
    for _ in range(10):
        p = _budget(rng, required_snr_db=0.0)
        m0 = tn.compute_link_budget(p).fade_margin_db
        for snr in (math.nextafter(m0, -math.inf), math.nextafter(m0, math.inf)):
            q = tn.LinkBudgetParameters(**{**p.__dict__, "required_snr_db": snr})
            assert tn.compute_link_budget(q).link_viable == (snr < m0)


def test_domain_rejections_of_the_evaluators():
    for call in (lambda: tp.abcd_from_s(0, 1, 1, 0, 5j, 50), lambda: tp.to_s(tp.abcd_from_floats(1, 0, 0, 1), -50),
                 lambda: tp.pad("T", -1, 50), lambda: tp.attenuator_k(-1), lambda: tp.line_s(1e9, 1, 50, 2e8, -1, 50),
                 lambda: tp.stub_line_s(1e9, 1, 1, "shunt", "short", 5j, 50, 2e8),
                 lambda: cm.single_stub(50, 50, 1e9, 2e8, "shunt", "short"),
                 lambda: cm.single_stub(-5, 50, 1e9, 2e8, "shunt", "short"),
                 lambda: cm.double_stub(-5, 50, 0.2, "short"), lambda: cm.forbidden_conductance(1.0),
                 lambda: link_budget(ptx_dbm=0, gtx_dbi=0, ltx_db=0, distance_km=1, frequency_mhz=1, grx_dbi=0, lrx_db=0,
                                     misc_db=0, bandwidth_hz=1, nf_db=0, snr_db=0, ta_k=0, t0=290),
                 lambda: tp.abcd_from_floats(math.nan, 0, 0, 1)):
        with pytest.raises(ValueError):
            call()


def test_atan_series_error_bound_holds_exhaustively_at_small_scales():
    """|sum − atan(z)·2^s| <= err for every fixed-point z in [0, 1/4] with s <= 14 (2026-12-22).

    The bound is loose: mutants that drop one error term also satisfy it, so this checks
    soundness on a finite domain, not that each term is needed."""
    import mpmath

    from academic_core.domain.circuits.certified import rigorous_interval as ri

    with mpmath.workprec(200):
        for scale in range(3, 15):
            for zf in range(0, (1 << scale) // 4 + 1):
                total, err = ri._atan_series_fixed(zf, scale)
                assert abs(total - mpmath.atan(mpmath.mpf(zf) / 2 ** scale) * 2 ** scale) <= err, (zf, scale)

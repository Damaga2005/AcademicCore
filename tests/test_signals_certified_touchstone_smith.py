"""Certified Smith paths, sweep grid and Touchstone values against mpmath (SIG-GAP-07).

Oracles are written here from the textbook formulas in 60-digit mpmath; equality is bit for bit.
"""
from __future__ import annotations

import random
from fractions import Fraction

import pytest

mpmath = pytest.importorskip("mpmath")
from mpmath import mp, mpc, mpf  # noqa: E402

from academic_core.domain.circuits.certified import smith_paths, touchstone_values  # noqa: E402
from academic_core.domain.signals.touchstone_io import (  # noqa: E402
    export_touchstone_s2p, parse_touchstone_s2p, simulate_stub_matched_network,
)
from academic_core.domain.signals.transmission_lines import solve_single_stub_matching  # noqa: E402

mp.dps = 60


def _bits(z):
    return (float(z.real), float(z.imag))


def _oracle_path(g, d, y, series, n):
    out = []
    g, d = mpc(g.real, g.imag), mpf(d)
    for k in range(n):
        s = mpf(k) / (n - 1) * d
        out.append(g * mpmath.expjpi(-4 * s))
    y = mpc(y.real, y.imag)
    b = (1 / y).imag if series and abs(y) > mpf("1e-12") else (mpf(0) if series else y.imag)
    for k in range(1, n):
        v = mpc(1, b * (1 - mpf(k) / (n - 1)))
        out.append((v - 1) / (v + 1) if series else (1 - v) / (1 + v))
    return out


@pytest.mark.parametrize("series", [False, True])
def test_paths_are_correctly_rounded(series):
    rnd = random.Random(7)
    for _ in range(12):
        g = complex(rnd.uniform(-0.9, 0.9), rnd.uniform(-0.9, 0.9))
        d = rnd.uniform(0.0, 0.5)
        y = complex(rnd.uniform(0.1, 4), rnd.uniform(-4, 4))
        got = smith_paths.matching_path(g, d, y, series, 9)
        want = _oracle_path(g, d, y, series, 9)
        assert len(got) == len(want) == 17
        for a, b in zip(got, want):
            assert _bits(a) == (float(b.real), float(b.imag))


def test_paths_exact_axes_and_degenerate_admittance():
    path = smith_paths.matching_path(0.5 + 0j, 0.5, 0j, True, 3)
    assert path[1] == complex(-0.5, 0.0) and path[2] == 0.5  # s = 1/4 and 1/2 turn exactly
    assert all(z == 0 for z in path[3:])                      # y_d = 0 is read as z = 1 + j0


def test_stub_report_paths_start_at_the_load():
    r = solve_single_stub_matching(complex(30, 40), 50.0, 1e9)
    for t in (r.trajectory_solution1, r.trajectory_solution2):
        assert t[0] == r.gamma_load and abs(t[-1]) < 1e-9


def test_sweep_grid_is_the_exact_grid_rounded_once():
    sol = solve_single_stub_matching(complex(30, 40), 50.0, 1e9).solutions[0]
    sweep = simulate_stub_matched_network(0.1e9, 3.0e9, 77, complex(30, 40), 50.0, 3e8, sol)
    a, b = Fraction(0.1e9), Fraction(3.0e9)
    assert sweep.frequencies_hz == [float(a + (b - a) * i / 76) for i in range(77)]
    assert sweep.frequencies_hz[0] == 0.1e9 and sweep.frequencies_hz[-1] == 3.0e9


def _mp_value(a: str, b: str, fmt: str):
    a, b = mpf(a), mpf(b)
    if fmt == "RI":
        return mpc(a, b)
    mag = a if fmt == "MA" else mpf(10) ** (a / 20)
    return mag * mpmath.expjpi(b / 180)


@pytest.mark.parametrize("fmt", ["MA", "DB"])
def test_reading_ma_db_is_correctly_rounded(fmt):
    rnd = random.Random(11)
    for _ in range(25):
        nums = []
        for _k in range(4):
            a = rnd.uniform(0, 1.2) if fmt == "MA" else rnd.uniform(-60, 6)
            nums.append((f"{a:.{rnd.randint(2, 12)}f}", f"{rnd.uniform(-180, 180):.{rnd.randint(0, 9)}f}"))
        line = "1.5 " + " ".join(f"{x} {y}" for x, y in nums)
        m = parse_touchstone_s2p(f"! c\n# GHZ S {fmt} R 50 ! trailing\n{line}\n").s_matrices[0]
        for got, (x, y) in zip((m.s11, m.s21, m.s12, m.s22), nums):
            w = _mp_value(x, y, fmt)
            assert _bits(got) == (float(w.real), float(w.imag))


def test_exact_angles_and_default_format():
    m = parse_touchstone_s2p("# GHZ S\n1 1 90 0.5 -90 0.5 180 1 0\n").s_matrices[0]  # default MA
    assert (m.s11, m.s21, m.s12, m.s22) == (1j, -0.5j, -0.5 + 0j, 1 + 0j)


def _mp_s(p, param, r):
    """Kurokawa matrix formulas with mpmath matrices."""
    m = mpmath.matrix([[p[0], p[1]], [p[2], p[3]]])
    if param == "G":
        m = m ** -1
    if param in ("H", "G"):
        h = m
        det = h[0, 0] * h[1, 1] - h[0, 1] * h[1, 0]
        m = mpmath.matrix([[det, h[0, 1]], [-h[1, 0], 1]]) / h[1, 1]
    z = m ** -1 if param == "Y" else m
    eye = mpmath.eye(2)
    return (z / r - eye) * (z / r + eye) ** -1


@pytest.mark.parametrize("param", ["Z", "Y", "H", "G"])
@pytest.mark.parametrize("fmt", ["RI", "MA"])
def test_reading_immittance_files_is_correctly_rounded(param, fmt):
    rnd = random.Random(5)
    r = 75
    for _ in range(8):
        nums = [(f"{rnd.uniform(0.2, 3):.4f}", f"{rnd.uniform(-2, 2) if fmt == 'RI' else rnd.uniform(-90, 90):.4f}")
                for _k in range(4)]
        a, b, c, d = (_mp_value(x, y, fmt) for x, y in nums)       # file order 11 21 12 22
        line = "1 " + " ".join(f"{x} {y}" for x, y in nums)
        got = parse_touchstone_s2p(f"# GHZ {param} {fmt} R {r}\n{line}\n").s_matrices[0]
        # v1: normalised values -> real ones
        real = [a, c, b, d]
        scale = {"Z": (r, r, r, r), "Y": (mpf(1) / r,) * 4, "H": (r, 1, 1, mpf(1) / r),
                 "G": (mpf(1) / r, 1, 1, r)}[param]
        s = _mp_s([v * k for v, k in zip(real, scale)], param, r)
        for g, w in zip((got.s11, got.s12, got.s21, got.s22), (s[0, 0], s[0, 1], s[1, 0], s[1, 1])):
            assert _bits(g) == (float(w.real), float(w.imag))


@pytest.mark.parametrize("fmt", ["MA", "DB"])
def test_written_numbers_are_the_20_digit_roundings(fmt):
    rnd = random.Random(3)
    for _ in range(60):
        z = complex(rnd.uniform(-2, 2), rnd.uniform(-2, 2))
        level, angle = touchstone_values.pair_decimals(z, fmt, 20)
        mag = abs(mpc(z.real, z.imag))
        want = mag if fmt == "MA" else 20 * mpmath.log10(mag)
        assert abs(mpf(str(level)) - want) <= mpf(10) ** (int(mpmath.floor(mpmath.log10(abs(want)))) - 19) / 2
        ang = mpmath.atan2(z.imag, z.real) * 180 / mpmath.pi
        assert abs(mpf(str(angle)) - ang) <= mpf(10) ** (int(mpmath.floor(mpmath.log10(abs(ang)))) - 19) / 2
        assert len(level.as_tuple().digits) <= 20


def test_zero_values():
    assert touchstone_values.pair_decimals(0j, "MA", 20) == (0, 0)
    with pytest.raises(ValueError):
        touchstone_values.pair_decimals(0j, "DB", 20)


@pytest.mark.parametrize("fmt", ["MA", "DB", "RI"])
def test_export_then_import_returns_the_same_doubles(fmt):
    sol = solve_single_stub_matching(complex(30, 40), 50.0, 1e9).solutions[0]
    sweep = simulate_stub_matched_network(0.5e9, 1.5e9, 11, complex(30, 40), 50.0, 3e8, sol)
    first = parse_touchstone_s2p(export_touchstone_s2p(sweep, "GHZ", fmt))
    again = parse_touchstone_s2p(export_touchstone_s2p(first, "GHZ", fmt))
    assert [m.s11 for m in first.s_matrices] == [m.s11 for m in again.s_matrices]
    assert [m.s21 for m in first.s_matrices] == [m.s21 for m in again.s_matrices]


@pytest.mark.parametrize("name", ["ln", "log10"])
@pytest.mark.parametrize("offset", [-40, -33, 0, 33, 40])
def test_logarithm_enclosure_of_values_next_to_one(name, offset):
    """An argument within one ulp of 1 used to fail closed: its logarithm rounds to 0 and the
    neighbour of 0 is out of range (found by the UI audit through the DB Touchstone writer)."""
    from academic_core.domain.circuits.certified import rigorous_interval as ri

    q = 1 + (Fraction(1, 10 ** abs(offset)) * (1 if offset > 0 else -1) if offset else 0)
    enclose = ri.ln_iv if name == "ln" else ri.log10_iv
    with mpmath.workprec(600):
        true = (mpmath.log if name == "ln" else mpmath.log10)(mpmath.mpf(q.numerator) / q.denominator)
        for digits in (30, 60):
            iv = enclose(ri.Iv(q), digits)
            lo = mpmath.mpf(iv.lo.numerator) / iv.lo.denominator
            hi = mpmath.mpf(iv.hi.numerator) / iv.hi.denominator
            assert lo <= true <= hi


@pytest.mark.parametrize("z", [complex(0.6, 0.8), complex(1.0, 2.0 ** -55), complex(1.0, 0.0)])
def test_db_pair_of_a_unit_modulus_value_is_certified(z):
    from academic_core.domain.circuits.certified import touchstone_values as tv

    level, _angle = tv.pair_decimals(z, "DB", 20)
    with mpmath.workprec(600):
        true = 20 * mpmath.log10(abs(mpmath.mpc(z.real, z.imag)))
        assert abs(mpmath.mpf(str(level)) - true) <= abs(true) * mpmath.mpf(10) ** -19

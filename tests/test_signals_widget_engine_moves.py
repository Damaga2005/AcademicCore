"""SIG-GAP-03 (2026-12-20): subject computations moved out of the Signals widgets.

Each function below was computed inside a widget (or its SVG exporter / data
table) and now lives in the engine, reached through SignalsService. Oracles
are closed forms written here, brute-force enumeration, or metamorphic
relations; none reuses the engine code under test.
"""
from __future__ import annotations

import cmath
import math
import random

import numpy as np
import pytest

from academic_core.application.signals_service import SignalsService as S
from academic_core.domain.signals.errors import SignalsError

NAN = float("nan")


# --- Smith chart: Γ, |Γ|, ∠Γ, VSWR and Z = z·Z0 --------------------------------

@pytest.mark.parametrize("z,gamma,vswr", [
    (2.0, 1 / 3, 2.0), (0.5, -1 / 3, 2.0), (1.0, 0.0, 1.0), (1j, 1j, math.inf), (0.0, -1.0, math.inf),
    (-0.5, -3.0, NAN), (complex(1.5, 0.8), None, None),
])
def test_reflection_summary_closed_form(z, gamma, vswr):
    r = S.load_reflection_summary(z)
    g = (complex(z) - 1) / (complex(z) + 1) if gamma is None else gamma  # written out, not the engine
    assert r.gamma == pytest.approx(g)
    assert r.magnitude == pytest.approx(abs(g))
    assert r.angle_deg == pytest.approx(math.degrees(cmath.phase(g)))
    expected = (1 + abs(g)) / (1 - abs(g)) if vswr is None else vswr
    if isinstance(expected, float) and math.isnan(expected):
        assert math.isnan(r.vswr)
    else:
        assert r.vswr == pytest.approx(expected)


@pytest.mark.parametrize("z", [-1.0, complex(NAN, 0), complex(0, math.inf)])
def test_reflection_summary_undefined(z):
    r = S.load_reflection_summary(z)
    assert r.gamma is None and math.isnan(r.magnitude) and math.isnan(r.vswr)


def test_impedance_from_normalized_inverts_normalization():
    from academic_core.domain.signals.transmission_lines import normalized_impedance

    rng = random.Random(7)
    for _ in range(50):
        Z = complex(rng.uniform(-200, 200), rng.uniform(-200, 200))
        z0 = rng.uniform(1, 300)
        assert S.impedance_from_normalized(normalized_impedance(Z, z0), z0) == pytest.approx(Z)
    for bad in ((1.0, 0.0), (1.0, -50.0), (complex(NAN, 0), 50.0)):
        with pytest.raises(ValueError):
            S.impedance_from_normalized(*bad)


# --- constellation decision boundaries ---------------------------------------

def _region_by_boundaries(kind, bnd, pt):
    if kind == "grid":
        return (sum(pt[0] > c for c in bnd[0]), sum(pt[1] > c for c in bnd[1]))
    ang = math.atan2(pt[1], pt[0]) % (2 * math.pi)
    return sum(ang > b for b in sorted(bnd[0])) % len(bnd[0])


def _square_qam(m):
    side = int(round(math.sqrt(m)))
    lv = [2 * k - (side - 1) for k in range(side)]
    return [(f"s{i}{q}", float(i), float(q)) for i in lv for q in lv]


@pytest.mark.parametrize("points", [
    _square_qam(4), _square_qam(16), _square_qam(64),
    [("a", -1.0, 0.0), ("b", 1.0, 0.0)],
    [(f"p{k}", math.cos(2 * math.pi * k / 8), math.sin(2 * math.pi * k / 8)) for k in range(8)],
    [(f"p{k}", 2 * math.cos(2 * math.pi * k / 3 + 0.3), 2 * math.sin(2 * math.pi * k / 3 + 0.3)) for k in range(3)],
])
def test_decision_regions_match_brute_force_nearest_symbol(points):
    """Oracle: for random received points, the region the boundaries assign
    must contain exactly the symbols nearest to the point (argmin distance)."""
    res = S.constellation_decision_boundaries(points)
    kind = res[0]
    assert kind in ("grid", "psk")
    rng = random.Random(11)
    span = 1.5 * max(max(abs(i), abs(q)) for _, i, q in points)
    region_of = {}
    for _, i, q in points:
        region_of.setdefault(_region_by_boundaries(kind, res[1:], (i, q)), []).append((i, q))
    assert len(region_of) == len(points)  # one symbol per region
    for _ in range(2000):
        pt = (rng.uniform(-span, span), rng.uniform(-span, span))
        if kind == "psk" and math.hypot(*pt) < 1e-6:
            continue
        nearest = min(points, key=lambda s: (s[1] - pt[0]) ** 2 + (s[2] - pt[1]) ** 2)
        d_near = math.dist(pt, nearest[1:])
        sym = region_of[_region_by_boundaries(kind, res[1:], pt)][0]
        assert math.dist(pt, sym) <= d_near + 1e-9, (pt, sym, nearest)


def test_decision_boundaries_refuse_irregular_sets():
    apsk = [(f"a{k}", math.cos(k), math.sin(k)) for k in range(4)] + [("b", 2.5, 0.0)]
    assert S.constellation_decision_boundaries(apsk) == ("none",)
    assert S.constellation_decision_boundaries([("x", 1.0, 1.0)]) == ("none",)
    assert S.constellation_decision_boundaries([("x", NAN, 0.0), ("y", 1.0, 0.0)]) == ("none",)
    # widget shim returns the engine's answer
    from academic_core.ui.iq_constellation_plots import constellation_decision_boundaries as shim

    assert shim(_square_qam(16)) == S.constellation_decision_boundaries(_square_qam(16))


# --- root multiplicities and pole stability ----------------------------------

def test_root_multiplicities_cluster_numerical_repeated_roots():
    # (z - 0.5)^3 (z + 0.2)(z - 0.9j)(z + 0.9j): numpy's roots split the
    # triple root by ~1e-5, which the old 1e-9 exporter rule kept apart
    poly = np.poly([0.5, 0.5, 0.5, -0.2, 0.9j, -0.9j])
    roots = list(np.roots(poly))
    assert max(abs(r - 0.5) for r in roots if abs(r - 0.5) < 0.1) > 1e-9  # the spread is real
    groups = S.root_multiplicities(roots)
    mult = sorted(m for _, m in groups)
    assert mult == [1, 1, 1, 3]
    triple = next(r for r, m in groups if m == 3)
    assert abs(triple - 0.5) < 1e-4


def test_root_multiplicities_keep_distinct_and_nonfinite_roots_apart():
    assert [m for _, m in S.root_multiplicities([0.5, 0.51, complex(NAN, 0), complex(NAN, 0)])] == [1, 1, 1, 1]
    assert S.root_multiplicities([]) == []
    assert [m for _, m in S.root_multiplicities([10.0, 10.005, 10.009])] == [3]  # relative tolerance 1e-3·|z|


@pytest.mark.parametrize("poles,z_plane,stable", [
    ([0.5, 0.9j, -0.9j], True, True), ([1.0], True, False), ([1.0 - 1e-12], True, False), ([], True, True),
    ([complex(NAN, 0)], True, False), ([-1.0, complex(-0.1, 5)], False, True), ([-1e-12], False, False),
    ([0.5], False, False), ([complex(0, 2)], False, False),
])
def test_pole_stability_regions(poles, z_plane, stable):
    assert S.poles_are_stable(poles, z_plane) is stable


# --- sampling replicas and Nyquist verdict -----------------------------------

@pytest.mark.parametrize("fs,fm", [(8000.0, 3000.0), (5000.0, 3000.0), (1000.0, 4000.0), (6000.0, 3000.0)])
def test_replicas_match_brute_force_enumeration(fs, fm):
    span = max(fs * 1.8, fm * 2.5)
    rep = S.sampled_spectrum_replicas(fs, fm, span)
    brute = [(k, k * fs, k * fs - fm, k * fs + fm) for k in range(-1000, 1001)
             if k * fs - fm < span and k * fs + fm > -span]
    assert list(rep.bands) == brute
    assert rep.has_aliasing is (fs < 2 * fm)
    assert rep.nyquist_rate_hz == 2 * fm
    assert rep.alias_overlap == ((fs - fm, fm) if fs < 2 * fm else None)


def test_replicas_touching_the_span_edge_are_out_and_bad_input_raises():
    rep = S.sampled_spectrum_replicas(10.0, 2.0, 12.0)  # k = ±1 bands end at 12 exactly... k=±2 start at 18
    assert all(lo < 12.0 and hi > -12.0 for _, _, lo, hi in rep.bands)
    rep2 = S.sampled_spectrum_replicas(10.0, 2.0, 8.0)  # band of k = 1 is [8, 12]: touches 8 only
    assert [k for k, *_ in rep2.bands] == [0]
    for bad in ((0.0, 1.0, 1.0), (1.0, NAN, 1.0), (1.0, 1.0, -1.0)):
        with pytest.raises(SignalsError):
            S.sampled_spectrum_replicas(*bad)


def test_sampling_widget_table_uses_engine_replicas(qapp):
    from academic_core.ui.plot_data_tables import widget_data_table
    from academic_core.ui.sampling_spectrum_plots import SamplingSpectrumPlotWidget

    w = SamplingSpectrumPlotWidget()
    w.fs, w.f_max = 5000.0, 3000.0
    t = widget_data_table(w)
    rows, notes = t.rows, t.notes
    rep = S.sampled_spectrum_replicas(5000.0, 3000.0, max(5000.0 * 1.8, 3000.0 * 2.5))
    assert len(rows) == len(rep.bands) > 0
    assert [tuple(float(v) for v in r[1:]) for r in rows] == [tuple(b[1:]) for b in rep.bands]
    assert notes[0].endswith("aliasing") and "sin aliasing" not in notes[0]


# --- quantizer badge, Gibbs bound and convolution axis -------------------------

@pytest.mark.parametrize("bits,vmax", [(1, 1.0), (3, 2.5), (8, 1.0)])
def test_quantizer_parameters_closed_form(bits, vmax):
    qp = S.quantizer_parameters(bits, -vmax, vmax)
    assert qp.step_size_delta == pytest.approx(2 * vmax / 2 ** bits)
    assert qp.theoretical_sqnr_db == pytest.approx(6.02 * bits + 1.76)


def test_gibbs_bound_level_closed_form():
    from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer as F, WaveformPreset, SmoothingWindow

    rep = F.analyze_gibbs(WaveformPreset.SQUARE, f0=1.0, num_harmonics_K=15, amplitude=1.0,
                          smoothing=SmoothingWindow.NONE)
    assert rep.theoretical_bound_level == pytest.approx(
        rep.nominal_plateau + rep.theoretical_overshoot_pct / 100 * rep.step_jump)
    assert rep.theoretical_bound_level == pytest.approx(1 + 2 * 0.0894898, abs=1e-5)  # Wilbraham-Gibbs, A = 1
    tri = F.analyze_gibbs(WaveformPreset.TRIANGLE, f0=1.0, num_harmonics_K=15, amplitude=1.0,
                          smoothing=SmoothingWindow.NONE)
    if not tri.has_discontinuity:
        assert tri.theoretical_bound_level is None


def test_convolution_output_axis_starts_at_the_sum_of_origins():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    def sig(origin, vals):
        return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=float(origin), step=1.0, count=len(vals), unit="n"),
                      values=tuple(vals))
    res = S.linear_convolve(sig(2, [1, 2, 3]), sig(-1, [1, 1]))
    assert res.n_axis == [1, 2, 3, 4]  # n_x0 + n_h0 = 1, length Lx + Lh - 1 = 4
    assert len(res.n_axis) == len(res.signal.values)

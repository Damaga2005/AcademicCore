"""Shaded P_FA / P_D under the conditional pdfs of the detector statistic
(SIG-GAP-01, §19.2 «áreas sombreadas»).

Evidence:
* engine laws z|H0 ~ N(−d², 4σ²d²), z|H1 ~ N(+d², 4σ²d²) and the shaded areas
  against two independent oracles: trapezoidal integration of the Gaussian pdf
  above the threshold, and a seeded Monte Carlo of the real detector
  (``binary_known_signal_detector`` on noisy observations), within 4 binomial
  standard deviations;
* the threshold moves with the prior as ln((1−P1)/P1)·σ²;
* the exported SVG fill starts at the threshold and follows the pdf,
  read back through the axis labels;
* tab 13 shows the page with the engine values in the legend.

Not validated against an official solved exam (rule 11 gap: no official
statement with this figure is in the corpus).
"""
from __future__ import annotations

import math
import random
import xml.etree.ElementTree as ET

import pytest

from academic_core.domain.signals.signal_detection import (
    binary_known_signal_detector,
    binary_performance_analytic,
    binary_statistic_densities,
)
from academic_core.domain.signals.errors import SignalsError
from academic_core.ui.signals_curve_specs import detection_densities_spec
from academic_core.ui.xy_curve_plots import export_xy_curves_svg

from test_signals_svg_renderer_contract import axis_map

SVGNS = "{http://www.w3.org/2000/svg}"


def _pdf(x, m, v):
    return math.exp(-(x - m) ** 2 / (2 * v)) / math.sqrt(2 * math.pi * v)


def _tail_area(m, s, thr, n=20000):
    hi = max(thr, m) + 12 * s
    h = (hi - thr) / n
    ys = [_pdf(thr + k * h, m, s * s) for k in range(n + 1)]
    return h * (sum(ys) - (ys[0] + ys[-1]) / 2)


@pytest.mark.parametrize("s0,s1,sigma,p1", [
    ([0.0] * 8, [1.0] * 8, 0.7, 0.5),
    ([0.0] * 8, [1.0] * 8, 1.5, 0.2),
    ([1.0, -1.0, 0.5], [-1.0, 1.0, 0.0], 0.9, 0.8),
])
def test_laws_and_areas_match_integration(s0, s1, sigma, p1):
    d = binary_statistic_densities(s0, s1, sigma, p1)
    d2 = sum((a - b) ** 2 for a, b in zip(s0, s1))
    assert d.mean_h0 == pytest.approx(-d2) and d.mean_h1 == pytest.approx(d2)
    assert d.std == pytest.approx(2 * sigma * math.sqrt(d2))
    assert d.threshold_z == pytest.approx(math.log((1 - p1) / p1) * sigma ** 2)
    assert d.pfa == pytest.approx(_tail_area(d.mean_h0, d.std, d.threshold_z), abs=1e-7)
    assert d.pd == pytest.approx(_tail_area(d.mean_h1, d.std, d.threshold_z), abs=1e-7)
    rep = binary_performance_analytic(s0, s1, sigma, p1)
    assert (d.pfa, d.pd) == pytest.approx((rep.pfa, rep.pd), abs=1e-12)


def test_areas_match_a_monte_carlo_of_the_detector():
    s0, s1, sigma = [0.0] * 4, [0.6] * 4, 1.0
    d = binary_statistic_densities(s0, s1, sigma)
    rng = random.Random(20261219)
    n = 20000
    fa = sum(binary_known_signal_detector([v + rng.gauss(0, sigma) for v in s0], s0, s1, sigma).decision
             for _ in range(n)) / n
    det = sum(binary_known_signal_detector([v + rng.gauss(0, sigma) for v in s1], s0, s1, sigma).decision
              for _ in range(n)) / n
    for est, p in ((fa, d.pfa), (det, d.pd)):
        assert abs(est - p) <= 4 * math.sqrt(p * (1 - p) / n), (est, p)


def test_invalid_input_fails_closed():
    with pytest.raises(SignalsError):
        binary_statistic_densities([1.0], [1.0], 1.0)
    with pytest.raises(SignalsError):
        binary_statistic_densities([0.0], [1.0], 0.0)
    with pytest.raises(SignalsError):
        binary_statistic_densities([0.0], [1.0], 1.0, prior1=1.0)


def test_spec_tails_start_at_the_threshold_and_are_shaded():
    d = binary_statistic_densities([0.0] * 8, [1.0] * 8, 0.7, 0.3)
    spec = detection_densities_spec(d, _pdf)
    h0, h1, fa, pd = spec.series
    assert not h0.fill and not h1.fill and fa.fill and pd.fill
    assert fa.xs[0] == d.threshold_z == pd.xs[0] and all(x > d.threshold_z for x in fa.xs[1:])
    assert fa.ys[0] == pytest.approx(_pdf(d.threshold_z, d.mean_h0, d.std ** 2))
    assert f"{d.pfa:.4g}" in fa.name and f"{d.pd:.4g}" in pd.name
    assert [r.value for r in spec.ref_lines] == [d.threshold_z]


def test_svg_fill_inverts_to_the_tail_of_the_pdf():
    d = binary_statistic_densities([0.0] * 8, [1.0] * 8, 0.7)
    root = ET.fromstring(export_xy_curves_svg(detection_densities_spec(d, _pdf)))
    _, xv, kx = axis_map(root, "tick-x", "x")
    _, yv, ky = axis_map(root, "tick-y", "y")
    polys = [p for p in root.iter(f"{SVGNS}polygon") if p.get("class") == "data-fill"]
    assert sorted(p.get("data-slot") for p in polys) == ["2", "3"]
    for p in polys:
        mean = d.mean_h0 if p.get("data-slot") == "2" else d.mean_h1
        pts = [tuple(map(float, q.split(","))) for q in p.get("points").split()]
        run = pts[:-2]  # then the two baseline corners
        assert abs(xv(run[0][0]) - d.threshold_z) <= 1 / kx
        for px, py in run:
            assert abs(yv(py) - _pdf(xv(px), mean, d.std ** 2)) <= 2 / ky + 1e-4
        assert all(abs(yv(py)) <= 1 / ky for _, py in pts[-2:])


def test_tab13_page_shows_engine_values():
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.signals_lab import SignalsLabPanel

    QApplication.instance() or QApplication([])
    p = SignalsLabPanel()
    sigma = p.spin_stoch_sigma.value()
    d = binary_statistic_densities([0.0] * 8, [1.0] * 8, sigma)
    spec = p.plot_stochastic_pdfs.spec
    assert spec.series[2].fill and spec.series[3].fill
    assert f"{d.pfa:.4g}" in spec.series[2].name and f"{d.pd:.4g}" in spec.series[3].name
    assert "σ=" in spec.status and "umbral" in spec.status
    tabs = p.graph_tabs_stochastic
    assert any(tabs.tabText(i) == "Pfa y Pd" for i in range(tabs.count()))


def test_histogram_equalization_properties_and_invalid_input():
    """Mapping is monotone non-decreasing, ends at L-1, p sums to 1, and the
    equalized values are the mapping applied pointwise; invalid inputs raise."""
    from academic_core.domain.signals.empirical_distribution import histogram_equalization
    from academic_core.domain.signals.errors import SignalsError

    vals = [0, 0, 1, 3, 3, 3, 2, 7, 5, 5, 4, 0]
    eq = histogram_equalization(vals, 8)
    assert sum(eq.p) == pytest.approx(1.0, abs=1e-12)
    assert all(a <= b for a, b in zip(eq.mapping, eq.mapping[1:])) and eq.mapping[-1] == 7
    assert eq.equalized == [eq.mapping[v] for v in vals]
    for bad, L in (([], 8), ([8], 8), ([-1], 8), ([1.5], 8), ([float("nan")], 8), ([0], 1)):
        with pytest.raises(SignalsError):
            histogram_equalization(bad, L)

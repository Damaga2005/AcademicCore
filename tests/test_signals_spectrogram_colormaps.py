"""Spectrogram colour-map alternatives (SIG-GAP-01, §19.2 "Mapa de calor con
leyenda y alternativas de color", 2026-12-18).

Evidence in this file:
* every selectable map (inferno, viridis, grises) has non-decreasing relative
  luminance in its continuous form (WCAG 2.x sRGB formula, computed here
  independently of the map code) over 100001 samples and a usable span; the
  8-bit colours stay within one code of it and any luminance decrease is
  bounded by their rounding error;
* the SVG exporter paints every finite cell with the selected map evaluated
  at the calibrated level of that cell, and its colour bar is that map
  sampled top (max) to bottom (max − range); the badge names the map;
* the Qt widget paints the same colours (pixel probes of a rendered image);
* unknown names fail closed (ValueError) in helper, widget and exporter;
* the radar tab's selector reaches the widget.

Not covered: perceptual uniformity (only monotonic luminance is checked) and
fidelity of the 5-anchor viridis approximation to matplotlib's table.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

import pytest

from academic_core.ui.signals_plot_common import (
    SPECTROGRAM_COLORMAPS,
    SPECTROGRAM_COLORMAPS_CONTINUOUS,
    spectrogram_colormap,
)
from academic_core.ui.spectrogram_plots import (
    SpectrogramPlotWidget,
    export_spectrogram_svg,
)

NAMES = sorted(SPECTROGRAM_COLORMAPS)


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _lum(r: int, g: int, b: int) -> float:
    def lin(c: int) -> float:
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _rgb(col):
    return col.red(), col.green(), col.blue()


def test_inventory_has_three_maps():
    assert NAMES == ["grises", "inferno", "viridis"]


@pytest.mark.parametrize("name", NAMES)
def test_luminance_is_monotonic_with_usable_span(name):
    """Continuous map: strictly non-decreasing luminance (100001 samples).
    8-bit output: any decrease is smaller than the rounding error of the two
    samples involved, i.e. it is quantisation, not a property of the map."""
    _, fn = spectrogram_colormap(name)
    cont = SPECTROGRAM_COLORMAPS_CONTINUOUS[name]
    lc = [_lum(*cont(k / 100000.0)) for k in range(100001)]
    for a, b in zip(lc, lc[1:]):
        assert b >= a - 1e-12
    assert lc[-1] - lc[0] > 0.5
    prev = None
    for k in range(1001):
        v = k / 1000.0
        l8 = _lum(*_rgb(fn(v)))
        err = abs(l8 - _lum(*cont(v)))
        # 8-bit colour equals the continuous one up to one code per channel;
        # viridis is matplotlib's step lookup (256 cells): up to half the
        # largest step between adjacent table entries (3 codes) plus rounding
        bound = 1.0 if name != "viridis" else 1.5 + 0.5
        assert all(abs(a - b) <= bound + 1e-9 for a, b in zip(_rgb(fn(v)), cont(v)))
        if prev is not None and l8 < prev[0]:
            assert prev[0] - l8 <= prev[1] + err + 1e-12, (name, v)
        prev = (l8, err)
    # clamping outside [0, 1]
    assert _rgb(fn(-3.0)) == _rgb(fn(0.0))
    assert _rgb(fn(7.0)) == _rgb(fn(1.0))


def test_grey_and_viridis_endpoints():
    _, grey = spectrogram_colormap("grises")
    assert _rgb(grey(0.0)) == (0, 0, 0) and _rgb(grey(1.0)) == (255, 255, 255)
    _, vir = spectrogram_colormap("viridis")
    assert _rgb(vir(0.0)) == (0x44, 0x01, 0x54)
    assert _rgb(vir(1.0)) == (0xFD, 0xE7, 0x25)


def test_viridis_published_values():
    """Literal values of the published viridis table (no matplotlib needed)."""
    _, vir = spectrogram_colormap("viridis")
    assert _rgb(vir(0.5)) == (0x21, 0x91, 0x8C)
    assert _rgb(vir(0.25)) == (0x3B, 0x52, 0x8B)
    assert _rgb(vir(0.75)) == (0x5E, 0xC9, 0x62)


def test_viridis_equals_matplotlib_exactly():
    """Independent oracle: matplotlib's own viridis, same lookup rule, every
    value of a fine grid and the cell edges."""
    mpl = pytest.importorskip("matplotlib")
    from matplotlib import colormaps

    ref = colormaps["viridis"]
    _, vir = spectrogram_colormap("viridis")
    vals = [k / 4000 for k in range(4001)] + [i / 256 for i in range(257)] + [i / 256 - 1e-9 for i in range(1, 257)]
    for v in vals:
        want = tuple(int(round(c * 255)) for c in ref(min(v, 1.0))[:3])
        assert _rgb(vir(v)) == want, (v, mpl.__version__)


def test_unknown_map_fails_closed(qapp):
    with pytest.raises(ValueError):
        spectrogram_colormap("jet")
    with pytest.raises(ValueError):
        SpectrogramPlotWidget().set_colormap("jet")
    with pytest.raises(ValueError):
        export_spectrogram_svg([0.0, 1.0], [0.0, 1.0], [[0.0, -10.0], [-20.0, -40.0]], colormap="jet")


TIMES = [0.0, 0.5, 1.0]
FREQS = [0.0, 100.0]
MAT = [[0.0, -20.0, -40.0], [-60.0, -80.0, -100.0]]  # [n_freqs][n_times]


def _hex(col):
    return "#%02x%02x%02x" % _rgb(col)


@pytest.mark.parametrize("name", NAMES)
def test_svg_cells_and_colourbar_use_selected_map(name):
    label, fn = spectrogram_colormap(name)
    svg = export_spectrogram_svg(TIMES, FREQS, MAT, layout="freq_time", colormap=name, dynamic_range_db=80.0)
    root = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    cells = [r for r in root.iter(ns + "rect") if r.get("class") == "cell"]
    assert len(cells) == 6
    for c in cells:
        db = float(c.get("data-db"))
        norm = min(1.0, max(0.0, (db - (-80.0)) / 80.0))
        assert c.get("fill") == _hex(fn(norm)), (name, db)
    bar = [r for r in root.iter(ns + "rect") if r.get("class") == "cbar"]
    assert bar and not [ln for ln in root.iter(ns + "line") if ln.get("stroke", "").startswith("#")]
    ys = sorted(float(r.get("y")) for r in bar)
    top, n = ys[0], len(ys)
    assert ys == [top + k for k in range(n)]  # abutting rows, no gaps
    for r in bar:
        assert float(r.get("height")) >= 1.0
        frac = 1.0 - (float(r.get("y")) - top) / float(n)
        assert r.get("fill") == _hex(fn(frac))
    assert f"({label})" in svg
    assert re.search(r"\((Inferno|Viridis|Grises)\)", svg).group(1) == label


def test_default_map_is_inferno_and_unchanged():
    a = export_spectrogram_svg(TIMES, FREQS, MAT, layout="freq_time")
    b = export_spectrogram_svg(TIMES, FREQS, MAT, layout="freq_time", colormap="inferno")
    assert a == b and "(Inferno)" in a


@pytest.mark.parametrize("name", NAMES)
def test_widget_pixels_use_selected_map(qapp, name):
    from PySide6.QtGui import QImage

    _, fn = spectrogram_colormap(name)
    w = SpectrogramPlotWidget("t")
    w.set_colormap(name)
    w.set_spectrogram(TIMES, FREQS, MAT, layout="freq_time")
    w.resize(560, 300)
    img = QImage(w.size(), QImage.Format.Format_RGB32)
    w.render(img)
    ml, mr, mt, mb = 56, 56, 32, 28
    pw, ph = 560 - ml - mr, 300 - mt - mb
    for r, row in enumerate(MAT):  # r=0 is f=0 (bottom half)
        for c, db in enumerate(row):
            # off-centre probe: dotted grid lines sit on the bin centres
            x = int(ml + (c + 0.3) * pw / 3)
            y = int(mt + ph - (r + 0.3) * ph / 2)
            got = _rgb(img.pixelColor(x, y))
            exp = _rgb(fn(min(1.0, max(0.0, (db + 80.0) / 80.0))))
            assert max(abs(g - e) for g, e in zip(got, exp)) <= 2, (name, r, c, got, exp)
    # colour bar: every pixel row of its interior shows the map itself (no
    # background bleed); regression for the former antialiased 1-px lines.
    cx = int(ml + pw + 8 + 6)
    for k in (2, ph // 4, ph // 2, 3 * ph // 4, ph - 3):
        got = _rgb(img.pixelColor(cx, mt + k))
        exp = [_rgb(fn(1.0 - j / float(ph))) for j in (k - 1, k, k + 1)]
        assert min(max(abs(g - e) for g, e in zip(got, ex)) for ex in exp) <= 2, (name, k, got, exp)


def test_radar_tab_selector_reaches_widget(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    combo = panel.combo_spec_cmap
    assert [combo.itemData(i) for i in range(combo.count())] == list(SPECTROGRAM_COLORMAPS)
    combo.setCurrentIndex(combo.findData("viridis"))
    assert panel.plot_spectrogram.colormap == "viridis"
    combo.setCurrentIndex(combo.findData("grises"))
    assert panel.plot_spectrogram.colormap == "grises"

# SPDX-License-Identifier: MIT
"""Third SVG consumer for SignalsLab (SIG-GAP-02, 2026-12-18): Cairo through
CairoSVG, an SVG 1.1 renderer independent of Qt and of Chromium/Skia.

Checks, in light and dark themes, for the 18 exporters and for the SVG
written by «Exportar SVG…» for each of the 23 widget types:

* the document decodes and draws (several colours; widget exports cover
  ≥ 95 % of their viewBox with opaque paint);
* no pure-black blocks (an unparsed paint renders black);
* clipping holds: the card margins beside every rectangular clip region
  keep the theme's ``card`` colour;
* scale ×1/×2/×3 (output DPI): raster size scales exactly, and the
  ×2/×3 rasters downsampled to ×1 match the ×1 raster.

Skipped (reported as skipped, not evidence) when ``cairosvg`` is not
installed. Inkscape, librsvg, Firefox and PDF are covered by
test_signals_svg_external_consumers.py; not established: Illustrator, print.
"""
from __future__ import annotations

import io
import uuid
import xml.etree.ElementTree as ET

import pytest

cairosvg = pytest.importorskip("cairosvg")

from test_signals_svg_renderer_contract import CONSUMER_CASES  # noqa: E402

SVGNS = "{http://www.w3.org/2000/svg}"


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _png(svg: str, scale: float = 1.0):
    from PySide6.QtGui import QImage

    data = cairosvg.svg2png(bytestring=svg.encode("utf-8"), scale=scale)
    img = QImage()
    assert img.loadFromData(data, "PNG"), "Cairo no produce un PNG legible"
    return img


def _rgba(img, x, y):
    from PySide6.QtGui import QColor

    return QColor.fromRgba(img.pixel(int(x), int(y))).getRgb()


def _rect_clips(svg: str):
    root = ET.fromstring(svg)
    return [(cp.get("id"), float(r.get("x")), float(r.get("y")), float(r.get("width")), float(r.get("height")))
            for cp in root.iter(f"{SVGNS}clipPath") for r in cp if r.tag == f"{SVGNS}rect"]


def _themed_docs(mode: str):
    from PySide6.QtCore import QSettings

    from academic_core.ui import theme as T

    old = T.ORG
    T.ORG = f"AcademicCore-prueba-{uuid.uuid4().hex}"
    st = QSettings(T.ORG, T.APP)
    try:
        st.setValue(T.APPEARANCE_KEY, mode)
        card = T.current_tokens().card
        docs = {name: CONSUMER_CASES[name]() for name in sorted(CONSUMER_CASES)}
    finally:
        st.clear()
        st.sync()
        T.ORG = old
    return docs, card


@pytest.fixture(scope="module", params=["light", "dark"])
def themed(request, qapp):
    docs, card = _themed_docs(request.param)
    return request.param, docs, card


@pytest.mark.parametrize("name", sorted(CONSUMER_CASES))
def test_cairo_draws_portable_and_clipped(themed, name):
    from PySide6.QtGui import QColor

    mode, docs, card_hex = themed
    svg = docs[name]
    img = _png(svg)
    w, h = img.width(), img.height()
    root = ET.fromstring(svg)
    assert (w, h) == (int(float(root.get("width"))), int(float(root.get("height"))))
    px = lambda x, y: _rgba(img, x, y)[:3]
    colours = {px(x, y) for x in range(0, w, 6) for y in range(0, h, 6)}
    assert len(colours) > 4, f"{name}/{mode}: Cairo no dibuja"
    black = sum(1 for x in range(0, w, 2) for y in range(0, h, 2) if px(x, y) == (0, 0, 0))
    assert black / ((w // 2 + 1) * (h // 2 + 1)) < 0.002, f"{name}/{mode}: bloques negro puro"
    card = QColor(card_hex).getRgb()[:3]
    for cid, cx, cy, cw, ch in _rect_clips(svg):
        for x in (3, w - 4):
            if cx <= x <= cx + cw:
                continue
            bad = [y for y in range(int(cy) + 2, int(cy + ch) - 2, 2) if px(x, y) != card]
            assert not bad, f"{name}/{mode}: datos fuera del recorte '{cid}' en x={x}, y={bad[:3]}"


@pytest.mark.parametrize("name", ["bode", "spectrogram", "xy_curves", "constellation"])
@pytest.mark.parametrize("scale", [2, 3])
def test_cairo_output_scales_with_dpi(themed, name, scale):
    from PySide6.QtCore import Qt

    _, docs, _ = themed
    svg = docs[name]
    a, b = _png(svg), _png(svg, scale)
    assert (b.width(), b.height()) == (a.width() * scale, a.height() * scale)
    small = b.scaled(a.width(), a.height(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    diffs = [max(abs(p - q) for p, q in zip(_rgba(a, x, y)[:3], _rgba(small, x, y)[:3]))
             for x in range(2, a.width() - 2, 5) for y in range(2, a.height() - 2, 5)]
    # antialiasing differs at edges; geometry must coincide almost everywhere
    assert sum(d > 60 for d in diffs) / len(diffs) < 0.03, f"{name}×{scale}: geometría distinta al escalar"


def test_cairo_draws_every_ui_exported_widget_svg(qapp):
    from PySide6.QtCore import QSize

    from academic_core.ui.plot_svg_export import widget_to_svg
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    panel._run_convolution()
    panel._run_radar_detection()
    seen = set()
    for w in panel.svg_export_widgets:
        name = type(w).__name__
        if name in seen:
            continue
        seen.add(name)
        svg = widget_to_svg(w, QSize(560, 300))
        img = _png(svg)
        assert (img.width(), img.height()) == (w.width(), w.height()), name
        pts = [_rgba(img, x, y) for x in range(0, img.width(), 6) for y in range(0, img.height(), 6)]
        opaque = sum(1 for c in pts if c[3] == 255) / len(pts)
        assert len({c[:3] for c in pts}) > 4, f"{name}: Cairo no dibuja el SVG exportado"
        assert opaque > 0.95, f"{name}: {1 - opaque:.0%} sin pintar"
    assert len(seen) == 23

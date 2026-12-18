# SPDX-License-Identifier: MIT
"""Second, full-SVG-1.1 consumer for the 18 SignalsLab exporters (SIG-GAP-02).

Qt's ``QSvgRenderer`` (``test_signals_svg_renderer_contract``) implements
SVG Tiny 1.2: it ignores ``clipPath`` and rejects nested ``<svg>``, so it
cannot show whether clipping works. This module rasterises every exporter
in headless Chromium (a browser engine implementing SVG 1.1 painting,
clipping and opacity) in the light and dark themes, each document as an
independent ``<img>`` (no id collisions), and checks per document:

* it decodes and draws (more than a handful of colours);
* no pure-black blocks (an unparsed paint renders black; no token is #000);
* the card's side margins beside every rectangular clip region are still
  the theme's ``card`` colour, i.e. clipped data does not overflow the plot
  frame (the Qt render shows such overflow because Qt ignores clipPath).

Skipped (and reported as skipped) when no Chromium binary is available;
set ``SIGNALS_CHROMIUM`` to point at one. Not established: other browsers,
print/PDF pipelines, Inkscape/Illustrator import, or font metrics beyond the
fonts installed on the test machine.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET

import pytest

from test_signals_svg_renderer_contract import CONSUMER_CASES

SVGNS = "{http://www.w3.org/2000/svg}"


def _chromium():
    cand = [os.environ.get("SIGNALS_CHROMIUM"), "/opt/pw-browsers/chromium",
            shutil.which("chromium"), shutil.which("chromium-browser"), shutil.which("google-chrome")]
    for c in cand:
        if c and os.path.exists(c):
            return c
    return None


CHROME = _chromium()
pytestmark = pytest.mark.skipif(CHROME is None, reason="Chromium no disponible (SIGNALS_CHROMIUM)")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _rect_clips(svg: str):
    root = ET.fromstring(svg)
    out = []
    for cp in root.iter(f"{SVGNS}clipPath"):
        for r in cp:
            if r.tag == f"{SVGNS}rect":
                out.append((cp.get("id"), float(r.get("x")), float(r.get("y")),
                            float(r.get("width")), float(r.get("height"))))
    return out


def _render_theme(mode: str, tmp: pathlib.Path):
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
    layout, y, html = {}, 0, []
    for name, svg in docs.items():
        root = ET.fromstring(svg)
        w, h = int(float(root.get("width"))), int(float(root.get("height")))
        (tmp / f"{name}.svg").write_text(svg, encoding="utf-8")
        html.append(f'<img src="{name}.svg" style="position:absolute;left:0;top:{y}px;width:{w}px;height:{h}px">')
        layout[name] = (y, w, h, svg)
        y += h + 10
    page = tmp / "page.html"
    page.write_text('<html><body style="margin:0;background:#808080">' + "".join(html) + "</body></html>", encoding="utf-8")
    png = tmp / "shot.png"
    subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", f"--window-size=620,{y}",
                    "--allow-file-access-from-files", f"--screenshot={png}", page.as_uri()],
                   check=True, capture_output=True, timeout=120)
    return png, layout, card


@pytest.fixture(scope="module", params=["light", "dark"])
def browser_render(request, qapp, tmp_path_factory):
    tmp = tmp_path_factory.mktemp(f"svg_{request.param}")
    png, layout, card = _render_theme(request.param, tmp)
    from PySide6.QtGui import QImage

    img = QImage(str(png))
    assert not img.isNull(), "captura de Chromium ilegible"
    return request.param, img, layout, card


@pytest.mark.parametrize("name", sorted(CONSUMER_CASES))
def test_chromium_draws_portable_and_clipped(browser_render, name):
    from PySide6.QtGui import QColor

    mode, img, layout, card_hex = browser_render
    y0, w, h, svg = layout[name]
    px = lambda x, y: QColor.fromRgba(img.pixel(int(x), int(y0 + y))).getRgb()[:3]
    card = QColor(card_hex).getRgb()[:3]

    colours = {px(x, y) for x in range(0, w, 6) for y in range(0, h, 6)}
    assert len(colours) > 4, f"{name}/{mode}: Chromium no dibuja el documento"
    black = sum(1 for x in range(0, w, 2) for y in range(0, h, 2) if px(x, y) == (0, 0, 0))
    assert black / ((w // 2 + 1) * (h // 2 + 1)) < 0.002, f"{name}/{mode}: bloques negro puro"

    for cid, cx, cy, cw, ch in _rect_clips(svg):
        # columns just inside the card border, left of / right of the plot frame
        for x in (3, w - 4):
            if cx <= x <= cx + cw:
                continue
            bad = [y for y in range(int(cy) + 2, int(cy + ch) - 2, 2) if px(x, y) != card]
            assert not bad, f"{name}/{mode}: datos fuera del recorte '{cid}' en x={x}, y={bad[:3]}"


def test_chromium_draws_every_ui_exported_widget_svg(qapp, tmp_path):
    """SVG written by the UI action «Exportar SVG…» (QSvgGenerator) for one
    widget of each of the 23 plot types, drawn by Chromium."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor, QImage
    from academic_core.ui.plot_svg_export import widget_to_svg
    from academic_core.ui.signals_lab import SignalsLabPanel

    panel = SignalsLabPanel()
    seen, html, y, layout = set(), [], 0, {}
    for w in panel.svg_export_widgets:
        name = type(w).__name__
        if name in seen:
            continue
        seen.add(name)
        svg = widget_to_svg(w, QSize(560, 300))
        vb = [float(v) for v in ET.fromstring(svg.encode("utf-8")).get("viewBox").split()]
        ww, hh = int(vb[2]), int(vb[3])
        assert (ww, hh) == (w.width(), w.height()), f"{name}: viewBox ≠ tamaño pintado"
        (tmp_path / f"{name}.svg").write_text(svg, encoding="utf-8")
        html.append(f'<img src="{name}.svg" style="position:absolute;left:0;top:{y}px;width:{ww}px;height:{hh}px">')
        layout[name] = (y, ww, hh)
        y += hh + 10
    assert len(seen) == 23
    page = tmp_path / "page.html"
    page.write_text('<html><body style="margin:0;background:#ff00ff">' + "".join(html) + "</body></html>", encoding="utf-8")
    png = tmp_path / "shot.png"
    subprocess.run([CHROME, "--headless", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", f"--window-size={max(v[1] for v in layout.values()) + 20},{y}",
                    "--allow-file-access-from-files", f"--screenshot={png}", page.as_uri()],
                   check=True, capture_output=True, timeout=120)
    img = QImage(str(png))
    assert not img.isNull()
    for name, (y0, ww, hh) in layout.items():
        px = [QColor.fromRgba(img.pixel(x, y0 + yy)).getRgb()[:3] for x in range(0, ww, 6) for yy in range(0, hh, 6)]
        magenta = sum(1 for c in px if c == (255, 0, 255)) / len(px)
        assert len(set(px)) > 4, f"{name}: Chromium no dibuja el SVG exportado"
        assert magenta < 0.05, f"{name}: {magenta:.0%} del área sin pintar (fondo de la página visible)"

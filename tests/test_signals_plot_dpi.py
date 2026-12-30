"""Device-pixel-ratio (DPI) sweep of the 23 SignalsLab plot widgets
(SIG-GAP-02, 2026-12-18).

Each widget (normal case of the render audit) is painted into an image with
device pixel ratio 1, 1.5, 2 and 3 (HiDPI screens and the 2× PNG export).
The high-DPI raster has exactly r× the logical size and, smoothed back to
1×, is aligned with the 1× raster: the best shift between their mean
lightness profiles (columns of the left and right halves, rows of the top
and bottom halves) is 0 px, so nothing moves or changes scale with the DPI
(a 2 px offset is detected: negative control below). The share of strongly
different pixels (antialiasing/hinting aside) also stays bounded.

Not covered: real HiDPI screens and OS font scaling.
"""
from __future__ import annotations

import pytest

from test_signals_widget_render_audit import CASE_NAMES, _cases

RATIOS = [1.5, 2.0, 3.0]
SIZE = (560, 300)


@pytest.fixture(scope="module")
def cases():
    from PySide6.QtWidgets import QApplication

    QApplication.instance() or QApplication([])
    return _cases()


def _paint(w, ratio):
    from PySide6.QtGui import QImage

    img = QImage(int(SIZE[0] * ratio), int(SIZE[1] * ratio), QImage.Format.Format_RGB32)
    img.setDevicePixelRatio(ratio)
    img.fill(0)
    w.render(img)
    return img


@pytest.mark.parametrize("ratio", RATIOS)
@pytest.mark.parametrize("name", CASE_NAMES)
def test_widget_geometry_is_dpi_independent(cases, name, ratio):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor

    factory, variants = cases[name]
    w = factory()
    w.resize(*SIZE)
    variants["normal"](w)
    base, hi = _paint(w, 1.0), _paint(w, ratio)
    assert (hi.width(), hi.height()) == (int(SIZE[0] * ratio), int(SIZE[1] * ratio))
    hi.setDevicePixelRatio(1.0)
    small = hi.scaled(SIZE[0], SIZE[1], Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)

    def px(img, x, y):
        return QColor.fromRgb(img.pixel(x, y)).getRgb()[:3]

    diffs = [max(abs(a - b) for a, b in zip(px(base, x, y), px(small, x, y)))
             for x in range(1, SIZE[0] - 1, 4) for y in range(1, SIZE[1] - 1, 4)]
    strong = sum(d > 80 for d in diffs) / len(diffs)
    assert strong < 0.04, f"{name} ×{ratio}: {strong:.1%} de píxeles muy distintos"
    al = _alignment(base, small)
    assert max(abs(v) for v in al) <= 1, f"{name} ×{ratio}: desalineado {al}"


def _profiles(img):
    from PySide6.QtGui import QColor

    W, H = img.width(), img.height()
    g = [[QColor.fromRgb(img.pixel(x, y)).lightness() for x in range(W)] for y in range(H)]
    left = [sum(g[y][x] for y in range(H)) for x in range(W // 2)]
    right = [sum(g[y][x] for y in range(H)) for x in range(W // 2, W)]
    top = [sum(g[y]) for y in range(H // 2)]
    bottom = [sum(g[y]) for y in range(H // 2, H)]
    return left, right, top, bottom


def _best_shift(a, b, m=6):
    return min(range(-m, m + 1), key=lambda s: sum((a[i] - b[i + s]) ** 2 for i in range(m, len(a) - m)))


def _alignment(base, other):
    return tuple(_best_shift(a, b) for a, b in zip(_profiles(base), _profiles(other)))


def test_alignment_metric_detects_a_two_pixel_offset(cases):
    """Negative control: the metric is not blind to small displacements."""
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage

    factory, variants = cases["Bode"]
    w = factory()
    w.resize(*SIZE)
    variants["normal"](w)
    base = _paint(w, 1.0)
    moved = QImage(SIZE[0], SIZE[1], QImage.Format.Format_RGB32)
    moved.fill(0)
    w.render(moved, QPoint(2, 0))
    al = _alignment(base, moved)
    assert al[0] == 2 and al[1] == 2

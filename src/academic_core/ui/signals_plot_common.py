"""Utilidades comunes de dibujo para los widgets de SignalsLab (tokens, color)."""
from __future__ import annotations
from PySide6.QtGui import (
    QColor,
)
from academic_core.ui.theme import live as _C

# ---------------------------------------------------------------------------
# Helper Utilities
# ---------------------------------------------------------------------------

def _tok(name: str, alpha: float | int | None = None) -> QColor:
    """A colour from the live theme tokens (spec §7.11, D11), optionally translucent.

    Read at draw time, so the plots follow the light/dark switch. ``name`` is a ``Tokens``
    field or ``seriesN``; ``alpha`` is 0-255 and is clamped.
    """
    c = QColor(getattr(_C, name))
    if alpha is not None:
        c.setAlpha(max(0, min(255, int(alpha))))
    return c


def _rgba(name: str, alpha: float) -> str:
    """CSS/SVG ``rgba(...)`` of a theme token with opacity ``alpha`` (0-1)."""
    c = QColor(getattr(_C, name))
    return f"rgba({c.red()},{c.green()},{c.blue()},{alpha:g})"


def _colormap_inferno(val: float) -> QColor:
    """Perceptual thermal colormap (val in [0.0, 1.0])."""
    v = max(0.0, min(1.0, val))
    if v < 0.25:
        t = v / 0.25
        return QColor(int(15 + 40 * t), int(10 + 20 * t), int(50 + 120 * t))
    elif v < 0.5:
        t = (v - 0.25) / 0.25
        return QColor(int(55 + 130 * t), int(30 + 30 * t), int(170 - 70 * t))
    elif v < 0.75:
        t = (v - 0.5) / 0.25
        return QColor(int(185 + 50 * t), int(60 + 80 * t), int(100 - 80 * t))
    else:
        t = (v - 0.75) / 0.25
        return QColor(int(235 + 20 * t), int(140 + 100 * t), int(20 + 180 * t))




# ---------------------------------------------------------------------------
# SVG export helpers (SIG-GAP-02, 2026-12-18)
# ---------------------------------------------------------------------------
# Shared by every ``export_*_svg`` of SignalsLab so that all exporters
# escape user/label text, never emit ``nan``/``inf`` coordinates and keep the
# data marks inside the plot area through an explicit clip path.

import math as _math
from xml.sax.saxutils import escape as _xml_escape


def svg_text(value: object) -> str:
    """XML-escape text placed inside an SVG element or attribute value."""
    return _xml_escape(str(value), {'"': "&quot;", "'": "&#x27;"})


def is_finite(value: object) -> bool:
    """True when ``value`` is a real finite number."""
    try:
        return _math.isfinite(float(value))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def finite_values(values) -> list:
    """Finite entries of ``values`` (used to compute axis ranges)."""
    return [float(v) for v in values if is_finite(v)]


def finite_runs(xs, ys) -> list:
    """Split paired data into runs of consecutive finite (x, y) points.

    A non-finite sample (NaN, ±inf, e.g. ``20·log10(0)``) breaks the trace
    instead of producing an invalid coordinate: the gap is visible.
    """
    runs: list = []
    cur: list = []
    for x, y in zip(xs, ys):
        if is_finite(x) and is_finite(y):
            cur.append((float(x), float(y)))
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def svg_polylines(runs, sx, sy, attrs: str) -> list:
    """One ``<polyline>`` per finite run, mapped with ``sx``/``sy``."""
    out = []
    for run in runs:
        if len(run) < 2:
            continue
        pts = " ".join(f"{sx(x):.1f},{sy(y):.1f}" for x, y in run)
        out.append(f'<polyline points="{pts}" {attrs}/>')
    return out


def svg_clip_def(clip_id: str, x: float, y: float, w: float, h: float) -> str:
    """``<defs>`` with a rectangular clip path for the plot area."""
    return (
        f'<defs><clipPath id="{clip_id}"><rect x="{x:.1f}" y="{y:.1f}" '
        f'width="{max(0.0, w):.1f}" height="{max(0.0, h):.1f}"/></clipPath></defs>'
    )


def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp ``value`` to [lo, hi] (lo <= hi)."""
    return lo if value < lo else hi if value > hi else value


def nice_ticks(lo: float, hi: float, target: int = 5) -> list:
    """Round tick values (1/2/5·10^k steps) inside [lo, hi]; at least the ends.

    Degenerate or non-finite ranges return the finite endpoints only.
    """
    if not (is_finite(lo) and is_finite(hi)):
        return [v for v in (lo, hi) if is_finite(v)]
    lo, hi = float(lo), float(hi)
    if hi < lo:
        lo, hi = hi, lo
    span = hi - lo
    if span <= 0.0:
        return [lo]
    raw = span / max(1, target)
    mag = 10.0 ** _math.floor(_math.log10(raw))
    step = mag
    for m in (1.0, 2.0, 2.5, 5.0, 10.0):
        if m * mag >= raw:
            step = m * mag
            break
    start = _math.ceil(lo / step - 1e-9) * step
    ticks = []
    k = 0
    while True:
        v = start + k * step
        if v > hi + step * 1e-9:
            break
        ticks.append(0.0 if abs(v) < step * 1e-9 else round(v, 12))
        k += 1
        if k > 1000:
            break
    return ticks or [lo, hi]


def fmt_tick(value: float) -> str:
    """Compact, parseable tick label (``float(label)`` recovers the value)."""
    if value == 0.0:
        return "0"
    a = abs(value)
    if a >= 1e5 or a < 1e-3:
        return f"{value:.3g}"
    return f"{value:.6g}"


def svg_y_ticks(ticks, sy, x_left: float, x_right: float, *, axis: str = "y",
                color: str = "", grid_color: str = "", labels=None) -> list:
    """Horizontal grid lines and left labels; labels carry ``class="tick-<axis>"``."""
    out = []
    for i, t in enumerate(ticks):
        yp = sy(t)
        lbl = labels[i] if labels is not None else fmt_tick(t)
        out.append(f'<line x1="{x_left:.1f}" y1="{yp:.1f}" x2="{x_right:.1f}" y2="{yp:.1f}" stroke="{grid_color}" stroke-dasharray="2,2" stroke-width="0.7"/>')
        out.append(f'<text class="tick-{axis}" x="{x_left - 5:.1f}" y="{yp + 3:.1f}" fill="{color}" font-size="8" text-anchor="end">{svg_text(lbl)}</text>')
    return out


def svg_x_ticks(ticks, sx, y_top: float, y_bottom: float, *, axis: str = "x",
                color: str = "", grid_color: str = "", labels=None,
                grid: bool = True) -> list:
    """Vertical grid lines and bottom labels; labels carry ``class="tick-<axis>"``."""
    out = []
    for i, t in enumerate(ticks):
        xp = sx(t)
        lbl = labels[i] if labels is not None else fmt_tick(t)
        if grid:
            out.append(f'<line x1="{xp:.1f}" y1="{y_top:.1f}" x2="{xp:.1f}" y2="{y_bottom:.1f}" stroke="{grid_color}" stroke-dasharray="2,2" stroke-width="0.7"/>')
        out.append(f'<text class="tick-{axis}" x="{xp:.1f}" y="{y_bottom + 12:.1f}" fill="{color}" font-size="8" text-anchor="middle">{svg_text(lbl)}</text>')
    return out


def svg_empty(width: int, height: int, message: str = "Sin datos") -> str:
    """Well-formed placeholder SVG (root with viewBox) for empty input."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}"><text x="20" y="30" fill="{_C.secondary}">'
        f'{svg_text(message)}</text></svg>'
    )


_RGBA_ATTR = __import__("re").compile(
    r'(fill|stroke)="rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.eE+-]+)\s*\)"')


def svg_portable(svg: str) -> str:
    """Rewrite CSS ``rgba()`` paints as SVG 1.1 ``#rrggbb`` + ``*-opacity``.

    ``rgba()`` is CSS Color 3, not SVG 1.1/Tiny 1.2: browsers accept it but
    Qt's ``QSvgRenderer`` (and other SVG-Tiny consumers) paint it black — the
    SIG-GAP-02 gallery showed the convolution regime bands as solid black.
    Every exporter passes its document through this function.
    """
    def _sub(m):
        attr, r, g, b, a = m.groups()
        alpha = max(0.0, min(1.0, float(a)))
        return f'{attr}="#{int(r):02x}{int(g):02x}{int(b):02x}" {attr}-opacity="{alpha:g}"'

    return _RGBA_ATTR.sub(_sub, svg)

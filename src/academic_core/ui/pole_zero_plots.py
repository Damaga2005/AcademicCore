"""Widget de polos/ceros y su exportador SVG."""
from __future__ import annotations
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QWidget
from academic_core.ui.theme import live as _C
from academic_core.ui.signals_plot_common import svg_portable
from academic_core.ui.theme import current_tokens
from academic_core.ui.signals_plot_common import (
    _rgba, _tok, svg_text, is_finite, svg_clip_def, nice_ticks, fmt_tick,
)

# ---------------------------------------------------------------------------
# 1. PoleZeroPlotWidget (Z-Plane and s-Plane with Multiplicity & General ROC)
# ---------------------------------------------------------------------------

class PoleZeroPlotWidget(QWidget):
    """High-fidelity Z-plane and s-plane pole-zero diagram widget."""

    pole_zero_changed = Signal(object, object)  # emits (poles: list[complex], zeros: list[complex])

    def __init__(self, title: str = "Diagrama de Polos y Ceros (Plano Z)", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.title = title
        self.poles: List[complex] = []
        self.zeros: List[complex] = []
        self.roc_radius: float = 0.0
        self.roc_type: str = "causal"  # 'causal', 'anticausal', 'annular', 'none'
        self.roc_inner: float = 0.0
        self.is_z_plane: bool = True
        self.sigma_cut: float = 0.0  # s-plane: Re(s) > sigma_cut
        self.interactive: bool = True
        # §19.3 animation: a point on the unit circle with its zero/pole vectors
        self.probe: Optional[complex] = None
        self.probe_label: str = ""
        self.conjugate_lock: bool = True
        self._dragged_kind: Optional[str] = None  # 'pole' or 'zero'
        self._dragged_idx: Optional[int] = None
        self._dragged_conj_idx: Optional[int] = None
        self._last_cx: float = 120.0
        self._last_cy: float = 120.0
        self._last_scale: float = 50.0
        self.setMinimumSize(240, 240)
        self.setAccessibleName(title)
        self.setMouseTracking(True)

    def set_data(
        self,
        poles: Sequence[complex],
        zeros: Sequence[complex],
        roc_radius: float = 0.0,
        roc_type: str = "causal",
        roc_inner: float = 0.0,
        is_z_plane: bool = True,
        sigma_cut: float = 0.0,
    ) -> None:
        """Update poles, zeros, and general Region of Convergence (ROC)."""
        self.poles = list(poles)
        self.zeros = list(zeros)
        self.roc_radius = float(roc_radius)
        self.roc_type = roc_type
        self.roc_inner = float(roc_inner)
        self.is_z_plane = is_z_plane
        self.sigma_cut = float(sigma_cut)
        self.update()

    def set_probe(self, z: Optional[complex], label: str = "") -> None:
        """Mark ``z`` (e.g. e^{j2πF}) with the vectors from every zero and pole."""
        self.probe = None if z is None else complex(z)
        self.probe_label = label
        self.update()

    def _screen_to_complex(self, pt: QPointF) -> complex:
        re = (pt.x() - self._last_cx) / max(1e-4, self._last_scale)
        im = -(pt.y() - self._last_cy) / max(1e-4, self._last_scale)
        return complex(re, im)

    def mousePressEvent(self, event: Any) -> None:
        if not self.interactive:
            super().mousePressEvent(event)
            return

        pos = event.position() if hasattr(event, "position") else event.pos()
        best_dist = 12.0
        best_kind = None
        best_idx = None

        for i, p in enumerate(self.poles):
            sp = QPointF(self._last_cx + p.real * self._last_scale, self._last_cy - p.imag * self._last_scale)
            d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
            if d < best_dist:
                best_dist = d
                best_kind = "pole"
                best_idx = i

        for i, z in enumerate(self.zeros):
            sp = QPointF(self._last_cx + z.real * self._last_scale, self._last_cy - z.imag * self._last_scale)
            d = math.hypot(pos.x() - sp.x(), pos.y() - sp.y())
            if d < best_dist:
                best_dist = d
                best_kind = "zero"
                best_idx = i

        if best_kind is not None and best_idx is not None:
            self._dragged_kind = best_kind
            self._dragged_idx = best_idx
            root_list = self.poles if best_kind == "pole" else self.zeros
            target = root_list[best_idx]
            self._dragged_conj_idx = None
            if self.conjugate_lock and abs(target.imag) > 1e-4:
                for j, other in enumerate(root_list):
                    if j != best_idx and abs(other - target.conjugate()) < 1e-4:
                        self._dragged_conj_idx = j
                        break
        else:
            self._dragged_kind = None
            self._dragged_idx = None
            self._dragged_conj_idx = None

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: Any) -> None:
        if self._dragged_kind is not None and self._dragged_idx is not None:
            pos = event.position() if hasattr(event, "position") else event.pos()
            c_val = self._screen_to_complex(pos)

            re = c_val.real
            im = c_val.imag
            if abs(im) < 0.04:
                im = 0.0

            if self.is_z_plane:
                rad = math.hypot(re, im)
                if abs(rad - 1.0) < 0.04:
                    ang = math.atan2(im, re)
                    re = math.cos(ang)
                    im = math.sin(ang)

            new_root = complex(round(re, 4), round(im, 4))
            root_list = self.poles if self._dragged_kind == "pole" else self.zeros
            if self._dragged_idx < len(root_list):
                root_list[self._dragged_idx] = new_root

            if self._dragged_conj_idx is not None and self._dragged_conj_idx < len(root_list):
                root_list[self._dragged_conj_idx] = new_root.conjugate()

            if self.poles:
                self.roc_radius = max(abs(p) for p in self.poles)

            self.pole_zero_changed.emit(list(self.poles), list(self.zeros))
            self.update()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:
        self._dragged_kind = None
        self._dragged_idx = None
        self._dragged_conj_idx = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: Any) -> None:
        if not self.interactive:
            super().mouseDoubleClickEvent(event)
            return

        pos = event.position() if hasattr(event, "position") else event.pos()
        c_val = self._screen_to_complex(pos)
        re = round(c_val.real, 4)
        im = round(c_val.imag, 4)
        if abs(im) < 0.04:
            im = 0.0

        is_shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        if is_shift:
            self.zeros.append(complex(re, im))
            if abs(im) > 0.04:
                self.zeros.append(complex(re, -im))
        else:
            self.poles.append(complex(re, im))
            if abs(im) > 0.04:
                self.poles.append(complex(re, -im))

        if self.poles:
            self.roc_radius = max(abs(p) for p in self.poles)

        self.pole_zero_changed.emit(list(self.poles), list(self.zeros))
        self.update()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, _event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        tk = current_tokens()

        w, h = self.width(), self.height()
        side = min(w, h) - 44
        cx, cy = w / 2.0, h / 2.0 + 6.0
        plot_rect = QRectF(cx - side / 2.0, cy - side / 2.0, side, side)

        # Outer Card with rounded corners and hairline border
        p.fillRect(QRectF(0, 0, w, h), QColor(tk.card))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 6, 6)

        # Inner Plot Canvas (Double-Bezel Architecture)
        p.fillRect(plot_rect, QColor(tk.field))
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.drawRoundedRect(plot_rect, 4, 4)

        # Header Title
        p.setFont(QFont(p.font().family(), 9, QFont.Weight.Bold))
        p.setPen(QColor(tk.ink))
        p.drawText(QRectF(12, 8, w - 24, 18), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)
        if self.interactive:
            p.setFont(QFont(p.font().family(), 6.5))
            p.setPen(QColor(tk.secondary))
            p.drawText(QRectF(w - 200, 8, 188, 18), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), "Doble-clic: añade | Arrastra raíz")

        max_coord = 1.6
        all_pts = [abs(z) for z in self.poles + self.zeros]
        if all_pts:
            max_coord = max(max_coord, max(all_pts) * 1.25)
        scale = (side / 2.0) / max_coord
        self._last_cx = cx
        self._last_cy = cy
        self._last_scale = scale

        def to_screen(z: complex) -> QPointF:
            return QPointF(cx + z.real * scale, cy - z.imag * scale)

        # Concentric grid circles
        p.setPen(QPen(QColor(tk.hairline), 1, Qt.PenStyle.DashLine))
        for r_grid in (0.5, 1.0, 1.5):
            if r_grid * scale <= side / 2.0:
                p.drawEllipse(QPointF(cx, cy), r_grid * scale, r_grid * scale)

        # ROC Shading
        if self.is_z_plane:
            outer_px = max_coord * scale
            if self.roc_type == "causal" and self.roc_radius > 0:
                roc_px = self.roc_radius * scale
                path = QPainterPath()
                path.addRect(QRectF(cx - outer_px, cy - outer_px, 2 * outer_px, 2 * outer_px))
                inner = QPainterPath()
                inner.addEllipse(QPointF(cx, cy), roc_px, roc_px)
                p.fillPath(path.subtracted(inner), QBrush(_tok("success_ink", 35)))
            elif self.roc_type == "anticausal" and self.roc_radius > 0:
                p.setBrush(QBrush(_tok("success_ink", 35)))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(cx, cy), self.roc_radius * scale, self.roc_radius * scale)
            elif self.roc_type == "annular" and self.roc_radius > self.roc_inner > 0:
                path = QPainterPath()
                path.addEllipse(QPointF(cx, cy), self.roc_radius * scale, self.roc_radius * scale)
                inner = QPainterPath()
                inner.addEllipse(QPointF(cx, cy), self.roc_inner * scale, self.roc_inner * scale)
                p.fillPath(path.subtracted(inner), QBrush(_tok("success_ink", 35)))
        else:
            # Continuous s-plane right/left half plane
            x_sigma = cx + self.sigma_cut * scale
            p.fillRect(QRectF(x_sigma, cy - side / 2.0, cx + side / 2.0 - x_sigma, side), _tok("success_ink", 35))

        # Unit Circle |z| = 1.0
        if self.is_z_plane:
            p.setPen(QPen(QColor(tk.accent), 1.8, Qt.PenStyle.SolidLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), 1.0 * scale, 1.0 * scale)

        # Axes
        p.setPen(QPen(QColor(tk.secondary), 1))
        p.drawLine(QPointF(cx - side / 2.0, cy), QPointF(cx + side / 2.0, cy))
        p.drawLine(QPointF(cx, cy - side / 2.0), QPointF(cx, cy + side / 2.0))

        p.setFont(QFont(p.font().family(), 8))
        p.setPen(QColor(tk.secondary))
        p.drawText(QPointF(cx + side / 2.0 - 18, cy - 6), "Re" if self.is_z_plane else "σ")
        p.drawText(QPointF(cx + 6, cy - side / 2.0 + 14), "Im" if self.is_z_plane else "jω")

        # Zeros 'O' with multiplicity detection
        zero_counts: Dict[Tuple[float, float], int] = {}
        for z in self.zeros:
            key = (round(z.real, 3), round(z.imag, 3))
            zero_counts[key] = zero_counts.get(key, 0) + 1

        zero_pen = QPen(_tok("series0"), 2.2)
        p.setPen(zero_pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for (zr, zi), mult in zero_counts.items():
            pt = to_screen(complex(zr, zi))
            p.drawEllipse(pt, 5.0, 5.0)
            if mult > 1:
                p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
                p.drawText(QPointF(pt.x() + 6, pt.y() - 4), f"({mult})")

        # Poles 'X' with multiplicity detection
        pole_counts: Dict[Tuple[float, float], int] = {}
        for pol in self.poles:
            key = (round(pol.real, 3), round(pol.imag, 3))
            pole_counts[key] = pole_counts.get(key, 0) + 1

        pole_pen = QPen(_tok("error_ink"), 2.5)
        p.setPen(pole_pen)
        for (pr, pi), mult in pole_counts.items():
            pt = to_screen(complex(pr, pi))
            d = 5.0
            p.drawLine(QPointF(pt.x() - d, pt.y() - d), QPointF(pt.x() + d, pt.y() + d))
            p.drawLine(QPointF(pt.x() - d, pt.y() + d), QPointF(pt.x() + d, pt.y() - d))
            if mult > 1:
                p.setFont(QFont(p.font().family(), 7, QFont.Weight.Bold))
                p.drawText(QPointF(pt.x() + 6, pt.y() - 4), f"({mult})")

        # Probe on the unit circle: vectors z − z_i (zeros) and z − p_k (poles)
        if self.probe is not None:
            pz = to_screen(self.probe)
            p.setPen(QPen(_tok("series0"), 1.2, Qt.PenStyle.DashLine))
            for z in self.zeros:
                p.drawLine(to_screen(z), pz)
            p.setPen(QPen(_tok("error_ink"), 1.2, Qt.PenStyle.DotLine))
            for pol in self.poles:
                p.drawLine(to_screen(pol), pz)
            p.setPen(QPen(QColor(tk.ink), 1.2))
            p.setBrush(QBrush(QColor(tk.accent)))
            p.drawEllipse(pz, 4.5, 4.5)
            if self.probe_label:
                p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
                fm = p.fontMetrics()
                tw = fm.horizontalAdvance(self.probe_label)
                tx = pz.x() + 8 if pz.x() + 8 + tw < plot_rect.right() - 4 else pz.x() - 8 - tw
                ty = pz.y() - 8 if pz.y() - 8 - fm.ascent() > plot_rect.top() + 2 else pz.y() + 8 + fm.ascent()
                p.setPen(QColor(tk.ink))
                p.drawText(QPointF(tx, ty), self.probe_label)

        # Status badge
        leg_rect = QRectF(12, h - 25, w - 24, 20)
        p.setPen(QPen(QColor(tk.hairline), 1))
        p.setBrush(QBrush(QColor(tk.field)))
        p.drawRoundedRect(leg_rect, 4, 4)
        p.setFont(QFont(p.font().family(), 7.5, QFont.Weight.Bold))
        if self.is_z_plane:
            is_stable = all(abs(p_val) < 1.0 for p_val in self.poles)
            status = "Estable BIBO (|p| < 1)" if is_stable else "Inestable (|p| >= 1)"
            status_col = QColor(tk.success_ink) if is_stable else QColor(tk.error_ink)
        else:
            is_stable = all(p_val.real < 0.0 for p_val in self.poles)
            status = "Estable Hurwitz (Re(p) < 0)" if is_stable else "Inestable (Re(p) >= 0)"
            status_col = QColor(tk.success_ink) if is_stable else QColor(tk.error_ink)
        p.setPen(status_col)
        p.drawText(leg_rect, int(Qt.AlignmentFlag.AlignCenter),
                   f"x Polos ({len(self.poles)})  o Ceros ({len(self.zeros)})  —  |z|=1  •  {status}")


# ---------------------------------------------------------------------------
# Standalone Vector SVG Generators (Pure-Python, Zero-Dependency)
# ---------------------------------------------------------------------------

def export_pole_zero_svg(
    poles: Sequence[complex | Tuple[float, float]],
    zeros: Sequence[complex | Tuple[float, float]],
    roc_radius: float = 0.0,
    is_z_plane: bool = True,
    title: str = "Diagrama de Polos y Ceros (Plano Z)",
    width: int = 400,
    height: int = 400,
) -> str:
    """Generate scalable vector SVG for pole-zero plot.

    Contract (SIG-GAP-02): square axes with the same scale on Re and Im,
    labelled ticks (``class="tick-x"``/``"tick-y"``); zeros are
    ``class="data-zero"`` circles and poles ``class="data-pole"`` groups
    centred on the root; coincident roots (|Δ| < 1e-9) are drawn once with a
    ``class="multiplicity"`` label; the unit circle (z-plane) has
    ``class="unit-circle"``; non-finite roots are omitted with a visible
    note; the ROC shading is clipped to the plot square. Stability uses
    |p| < 1 − 1e-9 (z) or Re(p) < −1e-9 (s).
    """
    cx = width / 2.0
    cy = height / 2.0 + 8.0
    side = min(width, height) - 40

    def _to_c(pt: complex | Tuple[float, float]) -> complex:
        if isinstance(pt, (tuple, list)) and len(pt) >= 2:
            return complex(pt[0], pt[1])
        return complex(pt)

    def _ok(z: complex) -> bool:
        return is_finite(z.real) and is_finite(z.imag)

    poles_all = [_to_c(p) for p in poles]
    zeros_all = [_to_c(z) for z in zeros]
    poles_c = [p for p in poles_all if _ok(p)]
    zeros_c = [z for z in zeros_all if _ok(z)]
    dropped = len(poles_all) + len(zeros_all) - len(poles_c) - len(zeros_c)

    max_coord = 1.6
    all_pts = [abs(z) for z in poles_c + zeros_c]
    if all_pts:
        max_coord = max(max_coord, max(all_pts) * 1.25)
    scale = (side / 2.0) / max_coord

    def sx(re: float) -> float:
        return cx + re * scale

    def sy(im: float) -> float:
        return cy - im * scale

    def _groups(pts: List[complex]) -> List[Tuple[complex, int]]:
        out: List[Tuple[complex, int]] = []
        for z in pts:
            for k, (ref, m) in enumerate(out):
                if abs(z - ref) < 1e-9:
                    out[k] = (ref, m + 1)
                    break
            else:
                out.append((z, 1))
        return out

    if is_z_plane:
        is_stable = all(abs(p) < 1.0 - 1e-9 for p in poles_c)
        stab_text = "BIBO Estable (|p| &lt; 1)" if is_stable else "Inestable (|p| &#x2265; 1)"
    else:
        is_stable = all(p.real < -1e-9 for p in poles_c)
        stab_text = "Hurwitz Estable (Re &lt; 0)" if is_stable else "Inestable (Re &#x2265; 0)"
    stab_col = f"{_C.success_ink}" if is_stable else f"{_C.error_ink}"

    x0, y0 = cx - side / 2.0, cy - side / 2.0
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" style="background:{_C.card}; font-family:sans-serif;">',
        svg_clip_def("pz-clip", x0, y0, side, side),
        f'<rect x="0.5" y="0.5" width="{width - 1.0:.1f}" height="{height - 1.0:.1f}" rx="6" fill="{_C.card}" stroke="{_C.hairline}"/>',
        f'<text x="12" y="22" fill="{_C.ink}" font-size="12" font-weight="bold">{svg_text(title)}</text>',
        f'<rect x="{width - 165}" y="8" width="155" height="18" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
        f'<text class="stability" x="{width - 87}" y="21" fill="{stab_col}" font-size="9" font-weight="bold" text-anchor="middle">{stab_text}</text>',
        f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{side:.1f}" height="{side:.1f}" rx="4" fill="{_C.ground}" stroke="{_C.hairline}"/>',
    ]
    ticks = [t for t in nice_ticks(-max_coord, max_coord, 6)]
    svg.append('<g clip-path="url(#pz-clip)">')
    if is_z_plane and roc_radius > 0 and is_finite(roc_radius):
        svg.append(f'<circle class="roc" cx="{cx:.1f}" cy="{cy:.1f}" r="{side:.1f}" fill="{_rgba("success_ink", 0.18)}"/>')
        svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{roc_radius * scale:.1f}" fill="{_C.ground}"/>')
    for r in (0.5, 1.5):
        if r * scale <= side / 2.0:
            svg.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * scale:.1f}" fill="none" stroke="{_C.hairline}" stroke-dasharray="3,3" stroke-width="0.8"/>')
    if is_z_plane:
        svg.append(f'<circle class="unit-circle" cx="{cx:.1f}" cy="{cy:.1f}" r="{1.0 * scale:.1f}" fill="none" stroke="{_C.accent}" stroke-width="1.8"/>')
    svg.append(f'<line x1="{x0:.1f}" y1="{cy:.1f}" x2="{x0 + side:.1f}" y2="{cy:.1f}" stroke="{_C.secondary}" stroke-width="1"/>')
    svg.append(f'<line x1="{cx:.1f}" y1="{y0:.1f}" x2="{cx:.1f}" y2="{y0 + side:.1f}" stroke="{_C.secondary}" stroke-width="1"/>')
    for z, m in _groups(zeros_c):
        zx, zy = sx(z.real), sy(z.imag)
        svg.append(f'<circle class="data-zero" cx="{zx:.1f}" cy="{zy:.1f}" r="5.5" fill="none" stroke="{_C.accent}" stroke-width="2.2"/>')
        if m > 1:
            svg.append(f'<text class="multiplicity" x="{zx + 7:.1f}" y="{zy - 6:.1f}" fill="{_C.accent}" font-size="9" font-weight="bold">{m}</text>')
    for p, m in _groups(poles_c):
        px, py = sx(p.real), sy(p.imag)
        svg.append(f'<g class="data-pole"><line x1="{px - 5:.1f}" y1="{py - 5:.1f}" x2="{px + 5:.1f}" y2="{py + 5:.1f}" stroke="{_C.error_ink}" stroke-width="2.5"/>'
                   f'<line x1="{px - 5:.1f}" y1="{py + 5:.1f}" x2="{px + 5:.1f}" y2="{py - 5:.1f}" stroke="{_C.error_ink}" stroke-width="2.5"/></g>')
        if m > 1:
            svg.append(f'<text class="multiplicity" x="{px + 7:.1f}" y="{py - 6:.1f}" fill="{_C.error_ink}" font-size="9" font-weight="bold">{m}</text>')
    svg.append('</g>')
    # Axis labels outside the square: Re below, Im on the left.
    for t in ticks:
        svg.append(f'<text class="tick-x" x="{sx(t):.1f}" y="{y0 + side + 11:.1f}" fill="{_C.secondary}" font-size="7" text-anchor="middle">{fmt_tick(t)}</text>')
        svg.append(f'<text class="tick-y" x="{x0 - 3:.1f}" y="{sy(t) + 3:.1f}" fill="{_C.secondary}" font-size="7" text-anchor="end">{fmt_tick(t)}</text>')
    if dropped:
        svg.append(f'<text class="note" x="12" y="36" fill="{_C.error_ink}" font-size="8">{dropped} raíz(ces) no finitas omitidas</text>')

    svg.append("</svg>")
    return svg_portable("\n".join(svg))

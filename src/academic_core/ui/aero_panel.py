"""Panel avanzado AerospaceLab: render, historial, plots y páginas de solvers.

Capa 224: módulo extraído de aero_advanced.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

from academic_core.ui import theme
import ast
import dataclasses
import importlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal, InvalidOperation
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QStackedWidget, QTabWidget, QTextEdit, QVBoxLayout, QWidget
from academic_core.ui.state import UiState
from academic_core.ui.theme import apply_status_style
from academic_core.ui.workspace import Panel
from .aero_globe_widget import _GlobeWidget
from .aero_globe_texture import Globe3DWidget
from .aero_solvers import _PRESETS, _SOLVERS


def _fmt(value) -> str:
    if isinstance(value, bool):
        return "sí" if value else "no"
    if isinstance(value, Decimal):
        return f"{value:.6E}"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return f"{value:.6E}"
    if isinstance(value, str):
        return value
    if isinstance(value, (tuple, list)):
        if not value:
            return "()"
        if all(isinstance(v, (Decimal, int, float)) and not isinstance(v, bool) for v in value):
            body = ", ".join(_fmt(v) for v in value[:6])
            suffix = ", …" if len(value) > 6 else ""
            return f"({body}{suffix})" if len(value) <= 6 else f"({body}{suffix}) ×{len(value)}"
        return f"({len(value)} elementos)"
    return str(value)

def _render(result) -> str:
    if dataclasses.is_dataclass(result) and not isinstance(result, type):
        lines = []
        for f in dataclasses.fields(result):
            v = getattr(result, f.name)
            if isinstance(v, tuple) and v and dataclasses.is_dataclass(v[0]):
                lines.append(f"{f.name}: ({len(v)} elementos)")
            else:
                lines.append(f"{f.name}: {_fmt(v)}")
        return "\n".join(lines)
    return _fmt(result)

def _history_file():
    env = os.environ.get("ACORE_DATA_DIR")
    if env:
        base = Path(env)
        base.mkdir(parents=True, exist_ok=True)
        return base / "aero_advanced_history.jsonl"
    from academic_core.config.settings import Settings
    base = Path(Settings.load().storage.location)
    return base / "aero_advanced_history.jsonl" if base.is_dir() else None

def _append_history(sid: str, text: str) -> None:
    path = _history_file()
    if path is None:
        return
    record = {"ts": datetime.now(timezone.utc).isoformat(), "solver": sid,
              "result": text[:4000]}
    try:
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass

def _read_history() -> list:
    path = _history_file()
    if path is None or not path.is_file():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records

def _to_decimal_tree(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, str):
        try:
            return Decimal(value)
        except InvalidOperation:
            return value
    if isinstance(value, (list, tuple)):
        return tuple(_to_decimal_tree(v) for v in value)
    return value

def _fmt_num(v):
    return repr(float(v))

_TAB_LABELS = {
    "moc_planar": "MoC planar",
    "moc_axi": "MoC axi.",
    "moc_conserved": "MoC conservado",
    "moc_axi_diag": "MoC diag.",
    "ber_ebno": "BER",
    "req_ebno": "Eb/N0 req.",
    "repetition_ber": "Repetición",
    "shannon_dbm": "Shannon dBm",
    "shannon_max": "Shannon máx",
    "shannon_req_cn": "Shannon inv.",
    "decoder_fail": "Decod. fallo",
    "decoder_ok": "Decod. ok",
    "dmin": "dmin",
    "linear_codeword": "Cód. lineal",
    "rice_ber": "BER Rice",
    "loo_ber": "BER Loo",
    "efield": "Campo E",
    "sun_temp": "Tª Sol",
    "solar_flux": "Flujo RJ",
    "f107_flux": "F10.7",
    "sun_temp_f107": "Tª Sol F10.7",
    "paris": "Paris",
    "paris_variable": "Paris Y(a)",
    "walker": "Walker",
    "critical_crack": "Grieta crít.",
    "y_center": "Y centrada",
    "shell_buckling": "Pandeo cil.",
    "weld_torsion": "Sold. torsor",
    "weld_bending": "Sold. flexión",
    "bolt_tension": "Atorn. tracción",
    "bolt_shear": "Atorn. cortante",
    "bolt_prying": "Palanca",
    "preloaded_joint": "Pretensada",
    "bolt_preload": "Precarga",
    "roc_cstar": "c*",
    "ramjet_isp": "Ramjet",
    "propellant_burned": "Propelente",
    "mass_flow": "Gasto",
    "delta_v_burnout": "Δv quemado",
    "injector": "Inyectores",
    "conical_cf": "Cf cónica",
    "frame3d": "Pórtico 3D",
    "truss3d": "Cercha 3D",
    "tet4": "Tet4",
    "tet10": "Tet10",
    "hex20": "Hex20",
    "axisym": "Axisimétrico",
    "buckling": "Pandeo viga",
}

class _PlotWidget(QWidget):
    """Dibujo simple de polilíneas (x,y) con caja de ejes y etiquetas min/max."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(160)
        self.setAccessibleName("Gráfico del resultado")
        self.data = None  # (polilíneas, xlabel, ylabel); polilínea = (puntos, estilo)

    def set_data(self, data) -> None:
        self.data = data
        self.update()

    def paintEvent(self, event):  # noqa: N802 (qt)
        from academic_core.ui.theme import current_tokens

        p = QPainter(self)
        tokens = current_tokens()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.data or not any(pts for pts, _s in self.data[0]):
            p.setPen(QColor(tokens.secondary))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter),
                       "Sin datos para dibujar.")
            p.end()
            return
        polylines, xlabel, ylabel = self.data
        all_pts = [pt for pts, _s in polylines for pt in pts]
        xmin = min(x for x, _y in all_pts)
        xmax = max(x for x, _y in all_pts)
        ymin = min(y for _x, y in all_pts)
        ymax = max(y for _x, y in all_pts)
        if xmax == xmin:
            xmax = xmin + 1.0
        if ymax == ymin:
            ymax = ymin + 1.0
        pad_x = 0.05 * (xmax - xmin)
        pad_y = 0.05 * (ymax - ymin)
        xmin -= pad_x
        xmax += pad_x
        ymin -= pad_y
        ymax += pad_y
        left, right, top, bottom = 52, self.width() - 10, 10, self.height() - 24
        if right <= left or bottom <= top:
            p.end()
            return

        def to_px(x, y):
            return QPointF(left + (x - xmin) / (xmax - xmin) * (right - left),
                           bottom - (y - ymin) / (ymax - ymin) * (bottom - top))

        p.setPen(QColor(tokens.secondary))
        p.drawRect(int(left), int(top), int(right - left), int(bottom - top))
        p.drawText(int(left), int(bottom + 16), f"{xmin:.4g}")
        p.drawText(int(right - 52), int(bottom + 16), f"{xmax:.4g}")
        p.drawText(int(left - 48), int(bottom - 4), f"{ymin:.4g}")
        p.drawText(int(left - 48), int(top + 10), f"{ymax:.4g}")
        p.drawText(int((left + right) / 2 - 30), int(bottom + 16), xlabel)
        for pts, style in polylines:
            if len(pts) < 2:
                continue
            if style == "primary":
                color = getattr(tokens, "accent", None) or theme.AERO_CURVE
                pen = QPen(QColor(color), 2)
            else:
                pen = QPen(QColor(tokens.secondary), 1)
            p.setPen(pen)
            px_pts = [to_px(x, y) for x, y in pts]
            path = QPainterPath()
            path.moveTo(px_pts[0])
            for pt in px_pts[1:]:
                path.lineTo(pt)
            p.drawPath(path)
        p.end()

def _plot_moc(_page, result, _kwargs):
    pts = [(float(p.x_m), float(p.y_m)) for p in result.wall_points]
    axis = [(pts[0][0], 0.0), (pts[-1][0], 0.0)] if pts else []
    lines = [(pts, "primary")]
    if axis:
        lines.append((axis, "secondary"))
    return lines, "x (m)", "y = radio/altura (m)"

def _plot_deformed(_page, result, kwargs):
    nodes = [(float(p[0]), float(p[1]), float(p[2])) for p in kwargs["nodes"]]
    elements = kwargs["elements"]
    disps = result.displacements
    if len(disps[0]) >= 6:
        disp = [(float(d[0]), float(d[1]), float(d[2])) for d in disps]
    else:
        disp = [(float(d[0]), float(d[1]), float(d[2])) for d in disps]
    # Ejes 2D: los dos de mayor rango entre nodos+desplazamientos.
    combined = [tuple(nodes[i][a] + disp[i][a] for a in range(3)) for i in range(len(nodes))]
    ranges = []
    for a in range(3):
        vals = [p[a] for p in nodes] + [p[a] for p in combined]
        ranges.append(max(vals) - min(vals))
    axes = sorted(range(3), key=lambda a: -ranges[a])[:2]
    span = max(ranges[a] for a in axes) or 1.0
    max_disp = max((math.sqrt(sum(v * v for v in d)) for d in disp), default=0.0)
    scale = (0.25 * span / max_disp) if max_disp > 0 else 1.0
    undeformed = []
    deformed = []
    for el in elements:
        ni, nj = int(el[0]), int(el[1])
        undeformed.append([(nodes[ni][axes[0]], nodes[ni][axes[1]]),
                           (nodes[nj][axes[0]], nodes[nj][axes[1]])])
        deformed.append([(nodes[ni][axes[0]] + scale * disp[ni][axes[0]],
                          nodes[ni][axes[1]] + scale * disp[ni][axes[1]]),
                         (nodes[nj][axes[0]] + scale * disp[nj][axes[0]],
                          nodes[nj][axes[1]] + scale * disp[nj][axes[1]])])
    lines = [(pts, "secondary") for pts in undeformed]
    lines += [(pts, "primary") for pts in deformed]
    names = ("x", "y", "z")
    return lines, names[axes[0]], names[axes[1]]

def _plot_axisym(_page, result, kwargs):
    nodes = [(float(p[0]), float(p[1])) for p in kwargs["nodes"]]
    elements = kwargs["elements"]
    disps = [(float(d[0]), float(d[1])) for d in result.displacements]
    max_disp = max((math.hypot(*d) for d in disps), default=0.0)
    span = max(max(p[0] for p in nodes) - min(p[0] for p in nodes),
               max(p[1] for p in nodes) - min(p[1] for p in nodes)) or 1.0
    scale = (0.25 * span / max_disp) if max_disp > 0 else 1.0
    lines = []
    for style, factor in (("secondary", 0.0), ("primary", scale)):
        for el in elements:
            idx = [int(el[0]), int(el[1]), int(el[2]), int(el[3]), int(el[0])]
            pts = [(nodes[i][0] + factor * disps[i][0],
                    nodes[i][1] + factor * disps[i][1]) for i in idx]
            lines.append((pts, style))
    return lines, "r (m)", "z (m)"

def _plot_sgp4(page, _result, _kwargs):
    from academic_core.domain.circuits.orbital.advanced_orbit import (
        sgp4_propagate_tle_lines,
    )

    line1 = page._field_text("line1")
    line2 = page._field_text("line2")
    whichconst = page._field_text("whichconst") or "wgs72"
    pts = []
    for t_min in range(0, 5401, 300):
        res = sgp4_propagate_tle_lines(line1=line1, line2=line2,
                                       dt_s=Decimal(t_min * 60), whichconst=whichconst)
        if res.decayed:
            break
        pts.append((float(res.position_m[0]) / 1000.0,
                    float(res.position_m[1]) / 1000.0))
    return [(pts, "primary")], "x inercial (km)", "y inercial (km)"

_PLOTTERS = {
    "moc_planar": _plot_moc,
    "moc_axi": _plot_moc,
    "moc_conserved": _plot_moc,
    "moc_axi_diag": _plot_moc,
    "frame3d": _plot_deformed,
    "truss3d": _plot_deformed,
    "axisym": _plot_axisym,
    "sgp4_tle": _plot_sgp4,
}

class _SolverPage(QWidget):
    """Formulario + cálculo + resultado de un solver (una mini-pestaña)."""

    def __init__(self, spec, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.history_callback = None
        self.globe_callback = None
        self.last_result = None
        self._fields = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        preset = _PRESETS.get(spec.sid, lambda: {})()
        params = spec.params if isinstance(spec.params, tuple) else (spec.params,)
        for param in params:
            label = QLabel(param.label + (f" ({param.unit})" if param.unit else ""))
            label.setProperty("role", "key")
            default = preset.get(param.name, param.default)
            if param.kind in ("mesh", "rows", "pairs"):
                edit = QPlainTextEdit(default)
                edit.setMinimumHeight(64)
                edit.setAccessibleName(param.label)
            else:
                edit = QLineEdit(default)
                edit.setAccessibleName(param.label)
                edit.returnPressed.connect(self.calculate)
            label.setBuddy(edit)
            form.addRow(label, edit)
            self._fields[param.name] = edit
        layout.addLayout(form)
        self.btn_calc = QPushButton("Calcular")
        self.btn_calc.setProperty("class", "subtle")
        self.btn_calc.setAccessibleName(f"Calcular {spec.title}")
        self.btn_calc.clicked.connect(self.calculate)
        layout.addWidget(self.btn_calc)
        self.status = QLabel("EN ESPERA")
        self.status.setAccessibleName("Estado del cálculo avanzado")
        apply_status_style(self.status, UiState.IDLE)
        layout.addWidget(self.status)
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        self.result_text.setMinimumHeight(110)
        self.result_text.setAccessibleName(f"Resultado de {spec.title}")
        self.result_text.setPlaceholderText("El resultado del motor aparecerá aquí.")
        layout.addWidget(self.result_text)
        self.plot_widget = _PlotWidget()
        self.plot_widget.setVisible(spec.sid in _PLOTTERS)
        layout.addWidget(self.plot_widget)
        self.plot_data = None

    def _field_text(self, name: str) -> str:
        edit = self._fields[name]
        if isinstance(edit, QPlainTextEdit):
            return edit.toPlainText()
        return edit.text()

    @staticmethod
    def _convert(param, text: str):
        text = text.strip()
        if param.optional and text == "":
            return () if param.kind == "mesh" else None
        if param.kind == "decimal":
            try:
                return Decimal(text)
            except InvalidOperation as exc:
                raise ValueError(f"{param.label}: número no válido") from exc
        if param.kind == "int":
            try:
                return int(text)
            except ValueError as exc:
                raise ValueError(f"{param.label}: entero no válido") from exc
        if param.kind == "text":
            return text
        if param.kind == "bool":
            low = text.lower()
            if low in ("true", "1", "sí", "si", "yes"):
                return True
            if low in ("false", "0", "no"):
                return False
            raise ValueError(f"{param.label}: escribe true/false")
        if param.kind == "rows":
            return tuple(text.replace(",", " ").split())
        if param.kind == "pairs":
            pairs = []
            for line in text.replace(";", "\n").splitlines():
                line = line.strip()
                if not line:
                    continue
                if ":" not in line:
                    raise ValueError(f"{param.label}: formato mensaje:código por línea")
                msg, code = line.split(":", 1)
                pairs.append((msg.strip(), code.strip()))
            return tuple(pairs)
        return _to_decimal_tree(ast.literal_eval(text))

    def calculate(self) -> None:
        try:
            kwargs = {p.name: self._convert(p, self._field_text(p.name))
                      for p in self.spec.params}
            func = getattr(importlib.import_module(self.spec.module), self.spec.attr)
            result = func(**kwargs)
        except Exception as exc:
            self.last_result = None
            self.result_text.setText(f"error: {exc}")
            apply_status_style(self.status, UiState.ERROR)
            self.status.setText("ERROR")
            return
        self.last_result = result
        rendered = _render(result)
        self.result_text.setText(rendered)
        if self.history_callback is not None:
            try:
                self.history_callback(self.spec.sid, rendered)
            except Exception:
                pass
        if self.spec.sid == "sgp4_tle" and self.globe_callback is not None:
            try:
                self.globe_callback(result)
            except Exception:
                pass
        plotter = _PLOTTERS.get(self.spec.sid)
        if plotter is not None:
            try:
                self.plot_data = plotter(self, result, kwargs)
            except Exception:
                self.plot_data = None
            self.plot_widget.set_data(self.plot_data)
        apply_status_style(self.status, UiState.SUCCESS)
        self.status.setText("ÉXITO")

_GROUPS = (
    ("MoC", ("moc_planar", "moc_axi", "moc_conserved", "moc_axi_diag")),
    ("Enlace y BER", ("ber_ebno", "req_ebno", "repetition_ber", "decoder_fail",
                     "decoder_ok", "dmin", "linear_codeword", "rice_ber", "loo_ber")),
    ("Shannon", ("shannon_dbm", "shannon_max", "shannon_req_cn")),
    ("Antena y Sol", ("efield", "sun_temp", "solar_flux", "f107_flux", "sun_temp_f107")),
    ("Fatiga", ("paris", "paris_variable", "walker", "critical_crack", "y_center")),
    ("Estructuras y uniones", ("plastic_bar", "shell_buckling", "weld_torsion", "weld_bending",
                               "bolt_tension", "bolt_shear", "bolt_prying", "bolt_prying_flex",
                               "preloaded_joint", "bolt_preload")),
    ("Propulsión", ("roc_cstar", "ramjet_isp", "propellant_burned", "mass_flow",
                    "delta_v_burnout", "injector", "conical_cf", "launch_ascent", "launch_mc", "ascent_events", "ascent_wind")),
    ("Órbita avanzada", ("sgp4_tle", "edelbaum", "low_thrust", "cw_state", "mc_orbit",
                     "cr3bp_points", "cr3bp_prop", "cr3bp_halo", "cr3bp_richardson", "seq_od",
                     "cw_rendezvous", "walker_const", "lvdt", "avoidance", "bielliptic_opt", "traj_opt", "porkchop", "fidelity_benchmark", "fit_ballistic", "thermal_plate2d", "thermal_plate2d_bc", "thermal_plate2d_tr", "material_lib", "performance_benchmark", "sgp4_benchmark")),
    ("Misión y sistemas", ("gnc_loop", "eps_profile", "thermal_transient", "thermal_steady",
                     "fem_modal", "rel_series", "fault_cuts", "fault_prob",
                     "radiation_dose", "solar_wind", "hinge", "mission_rollup_ui",
                     "mission_fleet_ui", "mission_report_ui", "mission_full_report", "fine_rollup", "gnc_ekf", "attitude_decimal", "attitude_pd_decimal", "attitude_mekf_decimal", "eps_dist", "fmea", "fmea_crit", "trapped_dose", "regen_budget", "contact_sched", "contact_opt", "contact_deadline_opt", "dtn_route", "dtn_priority", "dtn_preemptive", "dtn_guaranteed", "optical_pat", "pat_fine", "pat_dynamics", "pat_fading", "gnss_ins", "gnss_ins_3d", "ins_strapdown", "ins_strapdown_gnss", "ins_strapdown_attitude", "ins_observability", "ci_budget", "acm_profile_select", "mission_ops", "cosim_ops", "cosim_ops_eps", "cosim_ops_att_link", "mission_mc", "monte_carlo_sensitivity")),
    ("FEM (mallas)", ("frame3d", "truss3d", "tet4", "tet10", "hex20", "axisym", "buckling")),
)

class _GroupPage(QWidget):
    """Selector de solver dentro de una familia + sus páginas apiladas."""

    def __init__(self, specs, pages, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        self.combo = QComboBox()
        self.combo.setAccessibleName("Solver del grupo")
        for spec in specs:
            self.combo.addItem(spec.title, spec.sid)
        self.stack = QStackedWidget()
        for spec in specs:
            self.stack.addWidget(pages[spec.sid])
        self.combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        layout.addWidget(self.combo)
        layout.addWidget(self.stack, 1)

    @property
    def current_page(self):
        return self.stack.currentWidget()

    def select_solver(self, sid: str) -> None:
        idx = self.combo.findData(sid)
        if idx >= 0:
            self.combo.setCurrentIndex(idx)

class AeroAdvancedPanel(Panel):
    """Una mini-pestaña por familia de solvers (MoC, Enlace, Fatiga, FEM…)."""

    def __init__(self, parent=None):
        super().__init__("Aeroespacial avanzado", parent)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Familias de solvers aeroespaciales")
        self._pages = {}
        self._groups = {}
        specs_by_id = {s.sid: s for s in _SOLVERS}
        for group_title, sids in _GROUPS:
            specs = [specs_by_id[sid] for sid in sids]
            pages = {}
            for spec in specs:
                page = _SolverPage(spec)
                page.history_callback = _append_history
                pages[spec.sid] = page
                self._pages[spec.sid] = page
            group_page = _GroupPage(specs, pages)
            self._groups[group_title] = group_page
            self.tabs.addTab(group_page, group_title)
        self.globe_widget = _GlobeWidget()
        self.globe3d_widget = None
        globe_page = QWidget()
        globe_layout = QVBoxLayout(globe_page)
        globe_layout.setContentsMargins(0, 0, 0, 0)
        self.globe_toggle_btn = QPushButton("Vista 3D texturizada")
        self.globe_toggle_btn.setAccessibleName("Vista 3D texturizada")
        self.globe_toggle_btn.setCheckable(True)
        self.globe_toggle_btn.toggled.connect(self._toggle_globe3d)
        globe_layout.addWidget(self.globe_toggle_btn)
        self.globe_stack = QStackedWidget()
        self.globe_stack.addWidget(self.globe_widget)
        globe_layout.addWidget(self.globe_stack)
        self.tabs.addTab(globe_page, "Globo 3D")
        for _page in self._pages.values():
            _page.globe_callback = self.globe_widget.set_track_from_result
        self.add(self.tabs)

    def _toggle_globe3d(self, checked):
        if checked:
            if self.globe3d_widget is None:
                self.globe3d_widget = Globe3DWidget()
                self.globe_stack.addWidget(self.globe3d_widget)
            self.globe_stack.setCurrentWidget(self.globe3d_widget)
            if self.globe_widget.track_points:
                self.globe3d_widget.set_track(
                    self.globe_widget.track_points,
                    self.globe_widget._track_radii)
        else:
            self.globe_stack.setCurrentWidget(self.globe_widget)

    @property
    def _current_page(self):
        widget = self.tabs.currentWidget()
        page = getattr(widget, "current_page", None)
        return page if page is not None else self._pages["sgp4_tle"]

    @property
    def _fields(self):
        return self._current_page._fields

    @property
    def last_result(self):
        return self._current_page.last_result

    @last_result.setter
    def last_result(self, value):
        self._current_page.last_result = value

    @property
    def result_text(self):
        return self._current_page.result_text

    def history_records(self) -> list:
        """Historial persistente de cálculos del panel avanzado (JSONL)."""
        return _read_history()

    def select_solver(self, sid: str) -> None:
        for group_page in self._groups.values():
            if sid in {spec.sid for spec in _SOLVERS
                       if self._pages[spec.sid] in group_page.stack.children()}:
                self.tabs.setCurrentWidget(group_page)
                group_page.select_solver(sid)
                return
        # Respaldo: buscar por las páginas registradas.
        page = self._pages.get(sid)
        if page is not None:
            for group_page in self._groups.values():
                if group_page.stack.currentWidget() is page or page in group_page.stack.children():
                    self.tabs.setCurrentWidget(group_page)
                    group_page.select_solver(sid)
                    return

    def calculate(self) -> None:
        self._current_page.calculate()

# SPDX-License-Identifier: MIT
"""Value tables, CSV and PNG export of the SignalsLab plot widgets.

SIG-GAP-01, §19.3 (export PNG/CSV) and §19.7 (navigable value table),
2026-12-18.

:func:`widget_data_table` returns the data a plot widget is drawing, read
from the state its ``set_*`` method stored (never recomputed from pixels and
never re-derived by the UI): one adapter per widget class (23). Values keep
full ``float`` precision, so a CSV written by :func:`table_to_csv` and read
back reproduces the plotted numbers exactly; its header carries the plot's
title and accessible description (parameters, fs, window, seed when the
producer states them) for reproducibility.

:class:`ValueTableDialog` shows the same table in a read-only
``QTableWidget``: keyboard-navigable (arrows, Home/End, PgUp/PgDn) and
exposed through Qt's accessibility API (named table, header cells).
"""
from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Sequence, Tuple

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

Cell = object  # float | int | str


@dataclass(frozen=True)
class DataTable:
    title: str
    columns: Tuple[str, ...]
    rows: Tuple[Tuple[Cell, ...], ...]
    notes: Tuple[str, ...] = field(default_factory=tuple)


def _f(v) -> Cell:
    """Cell value: numbers as float (NaN/inf kept), everything else as str."""
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return v
    try:
        return float(v)
    except (TypeError, ValueError):
        return "" if v is None else str(v)


def _zip_cols(*cols: Sequence) -> List[Tuple[Cell, ...]]:
    n = min((len(c) for c in cols), default=0)
    return [tuple(_f(c[i]) for c in cols) for i in range(n)]


def _title(w: QWidget) -> str:
    return str(getattr(w, "title", "") or w.accessibleName() or type(w).__name__)


# ---------------------------------------------------------------------------
# Adapters (one per widget class)
# ---------------------------------------------------------------------------

def _pole_zero(w):
    rows = [("polo", _f(complex(p).real), _f(complex(p).imag)) for p in w.poles]
    rows += [("cero", _f(complex(z).real), _f(complex(z).imag)) for z in w.zeros]
    plane = "z" if getattr(w, "is_z_plane", True) else "s"
    notes = (f"plano {plane}; ROC: {getattr(w, 'roc_type', '')} radio {getattr(w, 'roc_radius', '')}",)
    return ("tipo", "Re", "Im"), rows, notes


def _stem(w):
    rows = []
    for name, ns, ys, _c in w.series:
        rows += [(str(name),) + r for r in _zip_cols(ns, ys)]
    return ("serie", "n", "valor"), rows, ()


def _freq_resp(w):
    notes = (f"plantilla (Fp, Fa, ap, aa) = {w.template_bounds}; tipo {w.filter_kind}",) if w.template_bounds else ()
    return ("F [ciclos/muestra]", "|H| [dB]"), _zip_cols(w.freqs_F, w.mag_db), notes


def _sampling(w):
    fs, fm = w.fs, w.f_max
    if not (math.isfinite(fs) and math.isfinite(fm) and fs > 0 and fm > 0):
        return ("k", "f_c [Hz]", "f_inf [Hz]", "f_sup [Hz]"), [], ("parámetros no válidos",)
    # same visible span as the widget; replicas and verdict from the engine
    from academic_core.application.signals_service import SignalsService

    rep = SignalsService.sampled_spectrum_replicas(fs, fm, max(fs * 1.8, fm * 2.5))
    rows = [(k, float(fc), float(lo), float(hi)) for k, fc, lo, hi in rep.bands]
    notes = (f"fs = {fs!r} Hz, f_max = {fm!r} Hz, reconstructor {w.reconstructor}; "
             f"{'aliasing' if rep.has_aliasing else 'sin aliasing'}",)
    return ("k", "f_c [Hz]", "f_inf [Hz]", "f_sup [Hz]"), rows, notes


def _bode(w):
    gd = w.group_delay_samples
    if gd is not None:
        return ("f", "|H| [dB]", "fase [°]", "τ_g [muestras]"), _zip_cols(w.freqs, w.mag_db, w.phase_deg, gd), ()
    return ("f", "|H| [dB]", "fase [°]"), _zip_cols(w.freqs, w.mag_db, w.phase_deg), ()


def _windowed(w):
    return ("F [ciclos/muestra]", "|W| [dB]"), _zip_cols(w.freqs_F, w.mag_db), (f"ventana {w.window_name}",)


def _quant(w):
    from academic_core.ui.quantization_plots import quantizer_staircase

    if not (math.isfinite(w.v_max) and w.v_max > 0):
        return ("x_inf", "x_sup", "nivel"), [], ("parámetros no válidos",)
    delta, steps = quantizer_staircase(w.num_bits, w.v_max, w.mid_tread)
    notes = (f"{w.num_bits} bits, V_max = {w.v_max!r}, {'mid-tread' if w.mid_tread else 'mid-rise'}, Δ = {delta!r}",)
    return ("x_inf", "x_sup", "nivel"), [tuple(_f(v) for v in s) for s in steps], notes


def _fdm(w):
    from academic_core.ui.fdm_spectrum_plots import fdm_band_layout

    bands, overlaps = fdm_band_layout(w.channels)
    rows = [(str(n), _f(fc), _f(lo), _f(hi)) for n, lo, hi, fc in bands]
    notes = tuple(f"solape [{lo!r}, {hi!r}] Hz" for lo, hi in overlaps)
    return ("canal", "f_c [Hz]", "f_inf [Hz]", "f_sup [Hz]"), rows, notes


def _radar(w):
    notes = (f"retardo de pico {w.peak_delay}, umbral {w.threshold}",)
    return ("τ [muestras]", "r_xy"), _zip_cols(w.tau_samples, w.corr_values), notes


def _spectrogram(w):
    rows = []
    for r, f in enumerate(w.freqs):
        if r >= len(w.matrix_db):
            break
        for c, t in enumerate(w.times):
            rows.append((_f(t), _f(f), _f(w.matrix_db[r][c])))
    return ("t [s]", "f [Hz]", "nivel [dB]"), rows, (f"mapa de color {getattr(w, 'colormap', 'inferno')}",)


def _constellation(w):
    rows = [("ideal", str(b), _f(i), _f(q)) for b, i, q in w.ideal_points]
    rows += [("recibido", "", _f(i), _f(q)) for i, q in w.noisy_points]
    return ("tipo", "bits", "I", "Q"), rows, (f"{w.modulation_kind}, mapeo {w.mapping_scheme}",)


def _eye(w):
    pd = getattr(w, "persistence_data", None)
    if pd is not None and getattr(pd, "density_matrix", None) is not None:
        rows = [(r, c, _f(v)) for r, row in enumerate(pd.density_matrix) for c, v in enumerate(row)]
        return ("fila", "columna", "densidad"), rows, ("persistencia",)
    rows = []
    for k, tr in enumerate(w.traces):
        rows += [(k,) + r for r in _zip_cols(w.t_trace, tr)]
    notes = (f"apertura vertical {w.eye_height!r}, horizontal {w.eye_width!r}",)
    return ("traza", "t [T_b]", "amplitud"), rows, notes


def _ber(w):
    rows = []
    for name, (eb, ber, _c) in w.curves.items():
        rows += [(str(name),) + r for r in _zip_cols(eb, ber)]
    return ("curva", "Eb/N0 [dB]", "BER"), rows, ()


def _smith(w):
    z = complex(w.z_load_norm)
    rows = [("carga z_norm", "", _f(z.real), _f(z.imag))]
    rows += [("trayectoria", "", _f(complex(v).real), _f(complex(v).imag)) for v in w.matching_trajectory]
    fr = list(w.sweep_frequencies) + [""] * max(0, len(w.sweep_gamma) - len(w.sweep_frequencies))
    rows += [("barrido Γ", _f(f), _f(complex(g).real), _f(complex(g).imag)) for f, g in zip(fr, w.sweep_gamma)]
    return ("tipo", "f [Hz]", "Re", "Im"), rows, ()


def _sparam(w):
    return ("f [Hz]", "S11 [dB]", "S21 [dB]"), _zip_cols(w.frequencies_hz, w.s11_db, w.s21_db), ()


def _link(w):
    rows = [(str(n), _f(v)) for n, v in w.waterfall_levels]
    notes = (f"suelo de ruido {w.noise_floor_dbm} dBm, sensibilidad {w.sensitivity_dbm} dBm, margen {w.fade_margin_db} dB",)
    return ("etapa", "nivel [dBm]"), rows, notes


def _audio_osc(w):
    fs = float(w.sample_rate)
    n = len(w.orig_samples)
    proc = list(w.proc_samples) + [""] * max(0, n - len(w.proc_samples))
    rows = [(k, k / fs, _f(w.orig_samples[k]), _f(proc[k]) if proc[k] != "" else "") for k in range(n)]
    return ("n", "t [s]", "original", "procesada"), rows, (f"fs = {fs!r} Hz",)


def _audio_spec(w):
    return ("f [Hz]", "nivel [dBFS]"), _zip_cols(w.freqs, w.mags_db), (f"fs = {float(w.sample_rate)!r} Hz",)


def _harmonics(w):
    rows = [(int(k), _f(f), _f(m)) for k, f, m in w.harmonics]
    return ("k", "f [Hz]", "|c_k|"), rows, (f"a0 = {w.a0!r}, f0 = {w.f0!r} Hz",)


def _conv_regimes(w):
    def g(r, k):  # regimes arrive as dicts (tests) or ConvolutionRegime objects (tab)
        return r.get(k, "") if isinstance(r, dict) else getattr(r, k, "")

    notes = tuple(f"régimen {g(r, 'name')}: índices {g(r, 'start_idx')}–{g(r, 'end_idx')}" for r in w.regimes)
    return ("t", "y"), _zip_cols(w.t_vals, w.y_vals), notes


def _dtmf(w):
    rows = [("baja", _f(f), _f(p)) for f, p in sorted(w.low_powers.items())]
    rows += [("alta", _f(f), _f(p)) for f, p in sorted(w.high_powers.items())]
    notes = (f"tecla {w.detected_key}, twist {w.twist_db} dB, umbral {w.threshold}, válida {w.is_valid}",)
    return ("grupo", "f [Hz]", "potencia"), rows, notes


def _gibbs(w):
    n = len(w.t_points)

    def col(v):
        return list(v) + [""] * max(0, n - len(v))

    rows = [tuple(_f(c) if c != "" else "" for c in r)
            for r in zip(w.t_points, col(w.y_truncated), col(w.y_smoothed), col(w.y_ideal))]
    return ("t", "truncada", "suavizada", "ideal"), rows, ()


def _xy(w):
    rows = []
    for s in w.spec.series:
        rows += [(s.name,) + r for r in _zip_cols(s.xs, s.ys)]
    notes = tuple(f"{r.axis} = {r.value!r}: {r.label}" for r in w.spec.ref_lines)
    if w.spec.status:
        notes += (w.spec.status,)
    return ("serie", w.spec.x_label or "x", w.spec.y_label or "y"), rows, notes


ADAPTERS: Dict[str, Callable] = {
    "PoleZeroPlotWidget": _pole_zero,
    "StemPlotWidget": _stem,
    "FrequencyResponsePlotWidget": _freq_resp,
    "SamplingSpectrumPlotWidget": _sampling,
    "BodePlotWidget": _bode,
    "WindowedSpectrumPlotWidget": _windowed,
    "QuantizationPlotWidget": _quant,
    "FDMSpectrumPlotWidget": _fdm,
    "CorrelationRadarPlotWidget": _radar,
    "SpectrogramPlotWidget": _spectrogram,
    "ConstellationPlotWidget": _constellation,
    "EyeDiagramPlotWidget": _eye,
    "BERWaterfallPlotWidget": _ber,
    "SmithChartPlotWidget": _smith,
    "SParameterPlotWidget": _sparam,
    "LinkBudgetPlotWidget": _link,
    "AudioOscilloscopeWidget": _audio_osc,
    "AudioSpectrumPlotWidget": _audio_spec,
    "HarmonicBarPlotWidget": _harmonics,
    "ConvolutionRegimesPlotWidget": _conv_regimes,
    "DTMFPowerPlotWidget": _dtmf,
    "GibbsOscilloscopeWidget": _gibbs,
    "XYCurvePlotWidget": _xy,
}


def widget_data_table(widget: QWidget) -> DataTable:
    """The data ``widget`` is plotting, as a table. KeyError for unknown classes."""
    for cls in type(widget).__mro__:
        if cls.__name__ in ADAPTERS:
            cols, rows, notes = ADAPTERS[cls.__name__](widget)
            return DataTable(_title(widget), tuple(cols), tuple(tuple(r) for r in rows), tuple(notes))
    raise KeyError(f"sin adaptador de tabla para {type(widget).__name__}")


# ---------------------------------------------------------------------------
# CSV / PNG
# ---------------------------------------------------------------------------

def _csv_cell(v: Cell) -> str:
    if isinstance(v, float):
        return repr(v)  # shortest round-trip repr; 'nan', 'inf', '-inf' kept
    return str(v)


def table_to_csv(table: DataTable, provenance: str = "", record=None) -> str:
    """CSV text: '#' comment lines (title, provenance, notes, then the engine's
    provenance lines: version, SHA-256 of the header-and-rows text and, when given,
    the one-line JSON experiment record), header, rows (SIG-GAP-05, 2026-12-20)."""
    from academic_core.application.signals_service import SignalsService

    body = io.StringIO()
    wr = csv.writer(body, lineterminator="\n")
    wr.writerow(table.columns)
    for r in table.rows:
        wr.writerow([_csv_cell(v) for v in r])
    out = io.StringIO()
    out.write(f"# {table.title}\n")
    if provenance:
        for line in provenance.splitlines():
            out.write(f"# {line}\n")
    for n in table.notes:
        out.write(f"# {n}\n")
    out.write("# AcademicCore · SignalsLab\n")
    for line in SignalsService.export_provenance_lines(body.getvalue(), record):
        out.write(f"# {line}\n")
    out.write(body.getvalue())
    return out.getvalue()


def attach_record(widget: QWidget, record) -> None:
    """Attach an ExperimentRecord to a plot widget: its CSV, SVG and PNG exports
    then embed it (None detaches)."""
    widget._signals_experiment_record = record


def widget_record(widget: QWidget):
    return getattr(widget, "_signals_experiment_record", None)


def parse_csv(text: str) -> Tuple[Tuple[str, ...], List[Tuple[str, ...]]]:
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    rd = list(csv.reader(lines))
    return tuple(rd[0]), [tuple(r) for r in rd[1:]]


def widget_to_csv(widget: QWidget) -> str:
    return table_to_csv(widget_data_table(widget), widget.accessibleDescription(), widget_record(widget))


def save_widget_csv(widget: QWidget, path: str) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(widget_to_csv(widget))


def save_widget_png(widget: QWidget, path: str, scale: float = 2.0) -> bool:
    """Raster export at ``scale`` × the widget's logical size (default 2×)."""
    from PySide6.QtGui import QImage

    w, h = max(1, widget.width()), max(1, widget.height())
    img = QImage(int(w * scale), int(h * scale), QImage.Format.Format_ARGB32)
    img.setDevicePixelRatio(scale)
    img.fill(0)
    from academic_core.ui.plot_magnifier import refresh_if_magnified

    refresh_if_magnified(widget)  # export what is shown (magnifier view)
    widget.render(img)
    # SIG-GAP-05: PNG text chunks (engine version and record, title, description)
    from academic_core.application.signals_service import SignalsService

    info = SignalsService.export_description(widget_record(widget)).split("\n")
    img.setText("Software", info[0])
    img.setText("ExperimentRecord", "\n".join(info[1:]))
    img.setText("Title", widget.accessibleName())
    img.setText("Description", widget.accessibleDescription())
    return img.save(path, "PNG")


# ---------------------------------------------------------------------------
# Navigable value table
# ---------------------------------------------------------------------------

def _display(v: Cell) -> str:
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


class ValueTableDialog(QDialog):
    """Read-only, keyboard-navigable table of the plotted values."""

    def __init__(self, widget: QWidget, parent: QWidget | None = None):
        super().__init__(parent or widget)
        t = widget_data_table(widget)
        self.data_table = t
        self.setWindowTitle(f"Tabla de valores — {t.title}")
        lay = QVBoxLayout(self)
        desc = widget.accessibleDescription()
        if desc or t.notes:
            lbl = QLabel("\n".join(([desc] if desc else []) + list(t.notes)))
            lbl.setWordWrap(True)
            lay.addWidget(lbl)
        tw = QTableWidget(len(t.rows), len(t.columns), self)
        tw.setHorizontalHeaderLabels(list(t.columns))
        tw.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tw.setAccessibleName(f"Valores de {t.title}")
        tw.setAccessibleDescription(f"{len(t.rows)} filas × {len(t.columns)} columnas: {', '.join(t.columns)}")
        for r, row in enumerate(t.rows):
            for c, v in enumerate(row):
                it = QTableWidgetItem(_display(v))
                it.setToolTip(_csv_cell(v))  # full precision
                tw.setItem(r, c, it)
        tw.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        if t.rows:
            tw.setCurrentCell(0, 0)
        self.table = tw
        lay.addWidget(tw)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        tw.setFocus()
        self.resize(560, 420)

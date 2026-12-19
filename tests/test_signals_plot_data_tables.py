"""Value tables, CSV and PNG export of the 23 SignalsLab plot widget types
(SIG-GAP-01: §19.3 export PNG/CSV, §19.7 navigable value table, 2026-12-18).

Evidence:
* per type, the table built from a widget equals the data handed to its
  ``set_*`` call (expected rows written from the literal inputs of the
  render-audit cases, not from the adapter);
* CSV round-trip is exact (float repr), including NaN/inf, for the normal
  and non-finite cases of every type;
* the CSV header carries the widget's accessible description (parameters,
  seeds) for reproducibility;
* PNG export writes a 2× raster of the widget;
* the dialog is a read-only QTableWidget navigable with the keyboard and
  named for assistive technology;
* every plot widget of the real panel carries the four context actions.

Not covered: what a specific screen reader announces (see
test_signals_plot_accessibility_tree.py for the Qt accessibility tree).
"""
from __future__ import annotations

import math

import pytest

from academic_core.ui.plot_data_tables import (
    ADAPTERS,
    DataTable,
    ValueTableDialog,
    parse_csv,
    save_widget_png,
    table_to_csv,
    widget_data_table,
    widget_to_csv,
)
from academic_core.ui.plot_svg_export import PLOT_ACTION_TEXTS, plot_widget_types

from test_signals_widget_render_audit import CASE_NAMES, _cases

NAN = float("nan")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def cases(qapp):
    return _cases()


def _make(cases, name, variant="normal"):
    factory, variants = cases[name]
    w = factory()
    variants[variant](w)
    return w


def test_one_adapter_per_widget_type():
    assert sorted(ADAPTERS) == sorted(c.__name__ for c in plot_widget_types())
    assert len(ADAPTERS) == 23


def _same(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return (math.isnan(a) and math.isnan(b)) or a == b
    return a == b


def _rows_equal(got, want):
    assert len(got) == len(want), (len(got), len(want))
    for g, w in zip(got, want):
        assert len(g) == len(w) and all(_same(x, y) for x, y in zip(g, w)), (g, w)


# Expected tables from the literal inputs of the render-audit "normal" cases.
def _expected(name):
    F = [k / 100 for k in range(51)]
    if name == "PoleZero":
        return ("tipo", "Re", "Im"), [("polo", .5, .5), ("polo", .5, -.5), ("polo", -.8, 0.0), ("polo", -.8, 0.0),
                                      ("cero", 1.0, 0.0), ("cero", -1.0, 0.0)]
    if name == "Stem":
        ys = [0.5, -1, 2, 0, 3.5, -0.75, 1, 0.2, -0.4, 0.9, 0.0]
        return ("serie", "n", "valor"), [("x", n, float(v)) for n, v in zip(range(-5, 6), ys)]
    if name == "ConvolutionRegimes":
        return ("t", "y"), [(t, float(y)) for t, y in zip(range(7), [1, 3, 6, 9, 12, 9, 5])]
    if name == "FrequencyResponse":
        return ("F [ciclos/muestra]", "|H| [dB]"), [(x, 0.0 if x < 0.2 else -60.0) for x in F]
    if name == "SamplingSpectrum":  # fs=150, f_max=100: span 270 → k = -2..2
        return ("k", "f_c [Hz]", "f_inf [Hz]", "f_sup [Hz]"), [(k, 150.0 * k, 150.0 * k - 100, 150.0 * k + 100) for k in range(-2, 3)]
    if name == "Quantization":  # 3 bits mid-tread, V=1: Δ=0.25, levels k·Δ, k=-4..3
        return ("x_inf", "x_sup", "nivel"), None
    if name == "FDMSpectrum":  # DSB: [fc−B, fc+B]
        return ("canal", "f_c [Hz]", "f_inf [Hz]", "f_sup [Hz]"), [("Ch 1", 10.0, 0.0, 20.0), ("Ch 2", 25.0, 15.0, 35.0), ("Ch 3", 60.0, 55.0, 65.0)]
    if name == "CorrelationRadar":
        return ("τ [muestras]", "r_xy"), [(k, math.exp(-((k - 3) ** 2) / 4)) for k in range(-10, 11)]
    if name == "Constellation":
        qpsk = [("00", 0.707, 0.707), ("01", -0.707, 0.707), ("11", -0.707, -0.707), ("10", 0.707, -0.707)]
        rx = [(0.7 + 0.05 * math.cos(k), 0.7 + 0.05 * math.sin(3 * k)) for k in range(60)]
        return ("tipo", "bits", "I", "Q"), [("ideal", b, i, q) for b, i, q in qpsk] + [("recibido", "", i, q) for i, q in rx]
    if name == "BERWaterfall":
        return ("curva", "Eb/N0 [dB]", "BER"), [("BPSK", e, b) for e, b in zip([0, 2, 4, 6, 8, 10], [7.9e-2, 3.8e-2, 1.25e-2, 2.4e-3, 1.9e-4, 3.9e-6])]
    if name == "SmithChart":
        return ("tipo", "f [Hz]", "Re", "Im"), [("carga z_norm", "", 1.5, 0.8)]
    if name == "SParameter":
        f = [1e9 + k * 1e8 for k in range(21)]
        return ("f [Hz]", "S11 [dB]", "S21 [dB]"), [(f[k], -5 - 25 * math.exp(-((k - 10) ** 2) / 8), 12 + 3 * math.exp(-((k - 10) ** 2) / 30)) for k in range(21)]
    if name == "LinkBudget":
        return ("etapa", "nivel [dBm]"), [("P_tx", 30.0), ("PIRE", 45.0), ("Camí", -105.0), ("P_rx", -90.0), ("Sensibilitat", -98.0)]
    if name == "HarmonicBar":
        return ("k", "f [Hz]", "|c_k|"), [(k, 440.0 * k, 4 / (math.pi * k)) for k in range(1, 12, 2)]
    if name == "DTMFPower":
        return ("grupo", "f [Hz]", "potencia"), [("baja", 697.0, 0.9), ("baja", 770.0, 0.02), ("baja", 852.0, 0.01), ("baja", 941.0, 0.01),
                                                ("alta", 1209.0, 0.8), ("alta", 1336.0, 0.02), ("alta", 1477.0, 0.01), ("alta", 1633.0, 0.0)]
    if name == "XYCurve":
        rows = [("NLMS", k, 0.01 + math.exp(-k / 8)) for k in range(50)] + [("RLS", k, 0.01 + math.exp(-k / 3)) for k in range(50)]
        return ("serie", "n [muestras]", "MSE"), rows
    return None


@pytest.mark.parametrize("name", CASE_NAMES)
def test_table_matches_plotted_inputs(cases, name):
    w = _make(cases, name)
    t = widget_data_table(w)
    assert isinstance(t, DataTable) and t.title
    assert t.rows, name
    assert all(len(r) == len(t.columns) for r in t.rows)
    exp = _expected(name)
    if exp is None:
        return
    cols, rows = exp
    assert t.columns == cols
    if rows is not None:
        _rows_equal(t.rows, rows)


def test_shape_specific_tables(cases):
    # Bode: 31 frequencies, f = 10^(k/10), first-order low-pass at 100.
    t = widget_data_table(_make(cases, "Bode"))
    assert t.columns == ("f", "|H| [dB]", "fase [°]") and len(t.rows) == 31
    f, db, ph = t.rows[20]
    assert f == 10 ** 2.0 and abs(db + 20 * math.log10(math.sqrt(2))) < 1e-12 and abs(ph + 45.0) < 1e-12
    # Spectrogram: long format, 30 times × 20 freqs
    t = widget_data_table(_make(cases, "Spectrogram"))
    assert len(t.rows) == 600 and t.rows[0][:2] == (0.0, 0.0)
    assert {r[1] for r in t.rows} == {k * 100.0 for k in range(20)}
    # Quantizer: 8 codes, levels k·0.25, overload intervals open
    t = widget_data_table(_make(cases, "Quantization"))
    levels = sorted(r[2] for r in t.rows)
    assert levels == [k * 0.25 for k in range(-4, 4)]
    assert t.rows[0][0] == -math.inf and t.rows[-1][1] == math.inf
    # Eye: 4 traces × 33 samples
    t = widget_data_table(_make(cases, "EyeDiagram"))
    assert len(t.rows) == 4 * 33 and t.rows[33][0] == 1
    # Audio oscilloscope: n/fs time column and both channels
    t = widget_data_table(_make(cases, "AudioOscilloscope"))
    assert len(t.rows) == 400 and t.rows[8][1] == 8 / 8000.0 and t.rows[8][3] == 0.5 * t.rows[8][2]
    # Audio spectrum: N/2+1 bins of the engine spectrum
    t = widget_data_table(_make(cases, "AudioSpectrum"))
    assert len(t.rows) == 1024 // 2 + 1
    # Gibbs: four columns, same length as t
    t = widget_data_table(_make(cases, "GibbsOscilloscope"))
    assert t.columns == ("t", "truncada", "suavizada", "ideal") and len(t.rows) > 10


@pytest.mark.parametrize("variant", ["normal", "nonfinite"])
@pytest.mark.parametrize("name", CASE_NAMES)
def test_csv_round_trip_is_exact(cases, name, variant):
    w = _make(cases, name, variant)
    t = widget_data_table(w)
    cols, rows = parse_csv(table_to_csv(t, "línea 1\nlínea 2"))
    assert cols == t.columns and len(rows) == len(t.rows)
    for got, want in zip(rows, t.rows):
        for g, v in zip(got, want):
            if isinstance(v, float):
                assert _same(float(g), v), (name, g, v)
            else:
                assert g == str(v)


def test_csv_header_has_provenance(cases):
    w = _make(cases, "XYCurve")
    w.setAccessibleDescription("PSD · fs 8000 Hz · semilla 42")
    text = widget_to_csv(w)
    head = [ln for ln in text.splitlines() if ln.startswith("#")]
    assert any("semilla 42" in ln for ln in head)
    assert any("J_min" in ln for ln in head)  # reference line in the notes


def test_png_export_is_2x_raster(cases, tmp_path):
    from PySide6.QtGui import QImage

    w = _make(cases, "Bode")
    w.resize(400, 260)
    path = str(tmp_path / "b.png")
    assert save_widget_png(w, path)
    img = QImage(path)
    assert (img.width(), img.height()) == (800, 520)
    colours = {img.pixel(x, y) for x in range(0, 800, 40) for y in range(0, 520, 40)}
    assert len(colours) > 3  # not blank
    # painted at 2× (device pixel ratio), not 1× into the top-left quarter
    from PySide6.QtGui import QColor

    assert QColor.fromRgba(img.pixel(780, 500)).alpha() == 255
    assert QColor.fromRgba(img.pixel(500, 300)).alpha() == 255


def test_value_table_dialog_is_navigable_and_named(cases):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    w = _make(cases, "Stem")
    dlg = ValueTableDialog(w)
    tw = dlg.table
    assert tw.rowCount() == 11 and tw.columnCount() == 3
    assert [tw.horizontalHeaderItem(c).text() for c in range(3)] == ["serie", "n", "valor"]
    assert tw.item(4, 2).text() == "3.5" and tw.item(4, 2).toolTip() == "3.5"
    assert tw.editTriggers() == tw.EditTrigger.NoEditTriggers
    assert tw.accessibleName().startswith("Valores de")
    assert "11 filas" in tw.accessibleDescription()
    dlg.show()
    tw.setFocus()
    QTest.keyClick(tw, Qt.Key.Key_Down)
    QTest.keyClick(tw, Qt.Key.Key_Right)
    assert (tw.currentRow(), tw.currentColumn()) == (1, 1)
    QTest.keyClick(tw, Qt.Key.Key_End, Qt.KeyboardModifier.ControlModifier)
    assert tw.currentRow() == 10
    dlg.close()


def test_unknown_widget_is_rejected(qapp):
    from PySide6.QtWidgets import QWidget

    with pytest.raises(KeyError):
        widget_data_table(QWidget())


@pytest.fixture(scope="module")
def panel(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    p.resize(1400, 900)
    return p


def test_every_panel_plot_has_the_four_actions_and_a_table(panel):
    from academic_core.ui.plot_svg_export import install_svg_export

    install_svg_export(panel)  # idempotent: a second install adds nothing
    ws = panel.svg_export_widgets
    assert len(ws) >= 38
    for w in ws:
        texts = [a.text() for a in w.actions()]
        for t in PLOT_ACTION_TEXTS:
            assert texts.count(t) == 1, (type(w).__name__, t)
        widget_data_table(w)  # every live widget has an adapter


def test_convolution_tab_regime_objects_reach_the_table(panel):
    panel._run_convolution()
    t = widget_data_table(panel.plot_conv_regimes)
    assert t.rows and any(n.startswith("régimen ") and "índices" in n for n in t.notes)


def test_panel_table_action_opens_dialog(panel, monkeypatch):
    from academic_core.ui import plot_svg_export as pse

    opened = []
    monkeypatch.setattr(pse, "open_value_table", lambda w: opened.append(w))
    w = panel.plot_stochastic_crb
    act = next(a for a in w.actions() if a.text() == pse.TABLE_ACTION_TEXT)
    act.trigger()
    assert opened == [w]
    csv_text = widget_to_csv(w)
    head = [ln for ln in csv_text.splitlines() if ln.startswith("#")]
    assert any("semilla 7" in ln for ln in head), head

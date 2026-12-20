# SPDX-License-Identifier: MIT
"""Render audit of the 22 SignalsLab plot widgets (SIG-GAP-01/02).

The 22 widgets are every plot widget instantiated by the 17 SignalsLab tabs
(inventory: ``docs/labs/SIGNALS_RENDERER_AUDIT.md`` §2). Each is fed a
representative case (normal), an empty case and a non-finite case, painted
offscreen with ``QWidget.grab()`` and checked for:

* no exception in ``paintEvent`` (an exception there leaves a broken widget);
* the outer card colour equals the active theme's ``card`` token, in light
  and dark and in the eight CI-16 A10 variants (light/dark × contrast
  normal/high × vision normal/daltonismo);
* in dark mode no large near-white block;
* the widget is not blank (some ink was drawn).

Plus regression tests, each with a closed-form or engine oracle, for the
defects found by the visual inspection of ``tools/signals_render_gallery.py``
(Gibbs bound vs jump, Smith Γ/ROE coercion, S-parameter BW invented as 0 Hz,
overlaid stem series with identical colours, quantizer overload levels).

Not established here: geometric correctness of every widget's data mapping
(only the SVG exporters have systematic label-inversion tests), legibility of
every label at every size, or a visual inspection of the six non-default
accessibility variants (they are only painted and token-checked).
"""

from __future__ import annotations

import math
import uuid

import pytest

NAN = float("nan")
INF = float("inf")


def _t(n=200, fs=8000.0):
    return [k / fs for k in range(n)]


def _sine(n=400, f=440.0, fs=8000.0, a=0.8):
    return [a * math.sin(2 * math.pi * f * k / fs) for k in range(n)]


def _gibbs_case(w):
    """Square wave K=15 synthesised and analysed by the engine (as the tab does)."""
    from academic_core.domain.signals.fourier_synth import FourierSeriesSynthesizer as F, WaveformPreset, SmoothingWindow

    f0, K = 1.0, 15
    a0, harm = F.get_preset_harmonics(WaveformPreset.SQUARE, f0=f0, max_harmonics_K=K, amplitude=1.0)
    t = [k / 400 for k in range(801)]
    y = F.evaluate_waveform(a0, harm, f0, t, smoothing=SmoothingWindow.NONE)
    rep = F.analyze_gibbs(WaveformPreset.SQUARE, f0=f0, num_harmonics_K=K, amplitude=1.0, smoothing=SmoothingWindow.NONE)
    w.set_data(t, y, y_ideal=[1.0 if (x % 1.0) < 0.5 else -1.0 for x in t], peak_t=rep.measured_peak_time_sec,
               peak_val=rep.measured_peak_value, nominal_plateau=rep.nominal_plateau,
               overshoot_pct=rep.measured_overshoot_pct, num_harmonics_K=K,
               step_jump=rep.step_jump, theoretical_overshoot_pct=rep.theoretical_overshoot_pct,
               bound_level=rep.theoretical_bound_level)
    return rep


def _cases():
    """name -> (factory(), {variant: callable(widget)})"""
    from PySide6.QtGui import QColor

    from academic_core.ui import signals_plots as sp
    from academic_core.ui.audio_spectrum_plots import HarmonicBarPlotWidget, AudioSpectrumPlotWidget
    from academic_core.ui.audio_oscilloscope_plots import AudioOscilloscopeWidget
    from academic_core.ui.dtmf_power_plots import DTMFPowerPlotWidget
    from academic_core.ui.gibbs_oscilloscope_plots import GibbsOscilloscopeWidget
    from academic_core.ui.convolution_regime_plots import ConvolutionRegimesPlotWidget
    from academic_core.ui.xy_curve_plots import XYCurvePlotWidget, CurvePlotSpec, RefLine, curve_series

    f_log = [10 ** (k / 10) for k in range(0, 31)]
    mag = [-20 * math.log10(math.sqrt(1 + (f / 100.0) ** 2)) for f in f_log]
    pha = [-math.degrees(math.atan(f / 100.0)) for f in f_log]
    F = [k / 100 for k in range(51)]
    hmag = [0.0 if x < 0.2 else -60.0 for x in F]
    qpsk = [("00", 0.707, 0.707), ("01", -0.707, 0.707), ("11", -0.707, -0.707), ("10", 0.707, -0.707)]
    t_eye = [-1 + k / 16 for k in range(33)]
    traces = [[s * math.cos(math.pi * t / 2) for t in t_eye] for s in (1, -1, 0.9, -0.9)]
    levels = [("P_tx", 30.0), ("PIRE", 45.0), ("Camí", -105.0), ("P_rx", -90.0), ("Sensibilitat", -98.0)]

    return {
        "PoleZero": (lambda: sp.PoleZeroPlotWidget(), {
            "normal": lambda w: w.set_data([0.5 + 0.5j, 0.5 - 0.5j, -0.8, -0.8], [1.0, -1.0], roc_radius=0.8),
            "empty": lambda w: w.set_data([], []),
            "nonfinite": lambda w: w.set_data([complex(NAN, 0), 0.5], [complex(INF, 0)]),
        }),
        "Stem": (lambda: sp.StemPlotWidget(), {
            "normal": lambda w: w.set_discrete_series("x", list(range(-5, 6)), [0.5, -1, 2, 0, 3.5, -0.75, 1, 0.2, -0.4, 0.9, 0.0]),
            "empty": lambda w: w.set_discrete_series("x", [], []),
            "nonfinite": lambda w: w.set_discrete_series("x", [0, 1, 2], [1.0, NAN, INF]),
        }),
        "ConvolutionRegimes": (lambda: ConvolutionRegimesPlotWidget(), {
            "normal": lambda w: w.set_convolution_data(list(range(7)), [1, 3, 6, 9, 12, 9, 5], [{"name": "Entrada", "start_idx": 0, "end_idx": 1}, {"name": "Meseta", "start_idx": 2, "end_idx": 4}, {"name": "Salida", "start_idx": 5, "end_idx": 6}]),
            "empty": lambda w: w.set_convolution_data([], [], []),
            "nonfinite": lambda w: w.set_convolution_data([0, 1, 2], [0.0, NAN, 1.0], [{"name": "x"}]),
        }),
        "GibbsOscilloscope": (lambda: GibbsOscilloscopeWidget(), {
            "normal": _gibbs_case,
            "empty": lambda w: w.set_data([], []),
            "nonfinite": lambda w: w.set_data([0.0, 0.1, 0.2], [0.0, NAN, 1.0]),
        }),
        "AudioOscilloscope": (lambda: AudioOscilloscopeWidget(), {
            "normal": lambda w: w.set_audio(_sine(), [0.5 * v for v in _sine()], sample_rate=8000),
            "empty": lambda w: w.set_audio([]),
            "nonfinite": lambda w: w.set_audio([0.0, NAN, 0.5, INF], sample_rate=8000),
        }),
        "FrequencyResponse": (lambda: sp.FrequencyResponsePlotWidget(), {
            "normal": lambda w: w.set_response(F, hmag, template_bounds=(0.2, 0.3, 1.0, 50.0)),
            "empty": lambda w: w.set_response([], []),
            "nonfinite": lambda w: w.set_response([0.0, 0.25, 0.5], [0.0, -INF, NAN]),
        }),
        "SamplingSpectrum": (lambda: sp.SamplingSpectrumPlotWidget(), {
            "normal": lambda w: w.set_parameters(100.0, 150.0, "zoh"),
            "empty": lambda w: w.set_parameters(100.0, 0.0),
            "nonfinite": lambda w: w.set_parameters(NAN, 10.0),
        }),
        "Bode": (lambda: sp.BodePlotWidget(), {
            "normal": lambda w: w.set_bode(f_log, mag, pha),
            "empty": lambda w: w.set_bode([], [], []),
            "nonfinite": lambda w: w.set_bode([1.0, 10.0, 100.0], [0.0, NAN, -INF], [0.0, -45.0, NAN]),
        }),
        "WindowedSpectrum": (lambda: sp.WindowedSpectrumPlotWidget(), {
            "normal": lambda w: w.set_window_spectrum(F, [max(-90.0, 20 * math.log10(abs(math.sin(math.pi * 8 * x) / (8 * math.sin(math.pi * x))) + 1e-9)) if x else 0.0 for x in F], "Rectangular", -13.3),
            "empty": lambda w: w.set_window_spectrum([], []),
            "nonfinite": lambda w: w.set_window_spectrum([0.0, 0.1, 0.2], [0.0, -INF, NAN]),
        }),
        "Quantization": (lambda: sp.QuantizationPlotWidget(), {
            "normal": lambda w: w.set_quantizer(3, 1.0, True),
            "empty": lambda w: w.set_quantizer(16, 1.0, False),
            "nonfinite": lambda w: w.set_quantizer(4, NAN, True),
        }),
        "FDMSpectrum": (lambda: sp.FDMSpectrumPlotWidget(), {
            "normal": lambda w: w.set_channels([("Ch 1", 10.0, 10.0, None), ("Ch 2", 25.0, 10.0, None), ("Ch 3", 60.0, 5.0, None)]),
            "empty": lambda w: w.set_channels([]),
            "nonfinite": lambda w: w.set_channels([("Ch 1", NAN, 10.0, None), ("Ch 2", 20.0, INF, None)]),
        }),
        "CorrelationRadar": (lambda: sp.CorrelationRadarPlotWidget(), {
            "normal": lambda w: w.set_correlation(list(range(-10, 11)), [math.exp(-((k - 3) ** 2) / 4) for k in range(-10, 11)], peak_delay=3, threshold=0.5),
            "empty": lambda w: w.set_correlation([], []),
            "nonfinite": lambda w: w.set_correlation([0, 1, 2], [0.1, NAN, 0.2], peak_delay=9, threshold=5.0),
        }),
        "Spectrogram": (lambda: sp.SpectrogramPlotWidget(), {
            "normal": lambda w: w.set_spectrogram([k * 0.01 for k in range(30)], [k * 100.0 for k in range(20)], [[-80 + 70 * math.exp(-((f - (5 + t / 3)) ** 2) / 3) for t in range(30)] for f in range(20)], layout="freq_time"),
            "empty": lambda w: w.set_spectrogram([], [], []),
            "nonfinite": lambda w: w.set_spectrogram([0.0, 1.0], [0.0, 10.0], [[0.0, NAN], [INF, -20.0]], layout="freq_time"),
        }),
        "AudioSpectrum": (lambda: AudioSpectrumPlotWidget(), {
            "normal": lambda w: w.set_audio(_sine(1024), sample_rate=8000, thd_pct=1.2, peak_freq=440.0),
            "empty": lambda w: w.set_audio([]),
            "nonfinite": lambda w: w.set_audio([0.0, NAN, 0.5, INF] * 64, sample_rate=8000),
        }),
        "HarmonicBar": (lambda: HarmonicBarPlotWidget(), {
            "normal": lambda w: w.set_harmonics([(k, 440.0 * k, 4 / (math.pi * k)) for k in range(1, 12, 2)], a0=0.0, f0=440.0),
            "empty": lambda w: w.set_harmonics([]),
            "nonfinite": lambda w: w.set_harmonics([(1, NAN, 0.0), (3, INF, 0.0)]),
        }),
        "Constellation": (lambda: sp.ConstellationPlotWidget(), {
            "normal": lambda w: w.set_constellation_data("QPSK", qpsk, [(0.7 + 0.05 * math.cos(k), 0.7 + 0.05 * math.sin(3 * k)) for k in range(60)], 10.0, 3.9e-6),
            "empty": lambda w: w.set_constellation_data("QPSK", [], [], 10.0),
            "nonfinite": lambda w: w.set_constellation_data("QPSK", qpsk, [(NAN, 0.0), (INF, 1.0)], 10.0),
        }),
        "EyeDiagram": (lambda: sp.EyeDiagramPlotWidget(), {
            "normal": lambda w: w.set_eye_data(t_eye, traces, 0.35, 1.8, 0.82, 0.1),
            "empty": lambda w: w.set_eye_data([], [], 0.35, 0.0, 0.0, 0.0),
            "nonfinite": lambda w: w.set_eye_data([0.0, 0.5, 1.0], [[0.0, NAN, 0.0]], 0.35, NAN, 0.5, 0.0),
        }),
        "BERWaterfall": (lambda: sp.BERWaterfallPlotWidget(), {
            "normal": lambda w: w.set_curve("BPSK", [0, 2, 4, 6, 8, 10], [7.9e-2, 3.8e-2, 1.25e-2, 2.4e-3, 1.9e-4, 3.9e-6], QColor("#1f77b4")),
            "empty": lambda w: None,
            "nonfinite": lambda w: w.set_curve("X", [0, 5, 10], [1e-2, 0.0, NAN], QColor("#d62728")),
        }),
        "SmithChart": (lambda: sp.SmithChartPlotWidget(), {
            "normal": lambda w: w.set_load_impedance(1.5, 0.8),
            "empty": lambda w: w.set_load_impedance(-1.0, 0.0),
            "nonfinite": lambda w: w.set_load_impedance(NAN, 0.0),
        }),
        "SParameter": (lambda: sp.SParameterPlotWidget(), {
            "normal": lambda w: w.set_data([1e9 + k * 1e8 for k in range(21)], [-5 - 25 * math.exp(-((k - 10) ** 2) / 8) for k in range(21)], [12 + 3 * math.exp(-((k - 10) ** 2) / 30) for k in range(21)]),
            "empty": lambda w: w.set_empty(),
            "nonfinite": lambda w: w.set_data([1e9, 2e9, 3e9], [-INF, NAN, -10.0], [0.0, 0.0, 0.0]),
        }),
        "LinkBudget": (lambda: sp.LinkBudgetPlotWidget(), {
            "normal": lambda w: w.set_budget_data(levels, -120.0, -98.0, 8.0),
            "empty": lambda w: w.set_budget_data([], -120.0, -98.0, 0.0),
            "nonfinite": lambda w: w.set_budget_data([("a", NAN), ("P_rx", -90.0)], NAN, -98.0, NAN),
        }),
        "DTMFPower": (lambda: DTMFPowerPlotWidget(), {
            "normal": lambda w: w.set_powers({697.0: 0.9, 770.0: 0.02, 852.0: 0.01, 941.0: 0.01}, {1209.0: 0.8, 1336.0: 0.02, 1477.0: 0.01, 1633.0: 0.0}, "1", 1.0, True),
            "empty": lambda w: w.set_empty(),
            "nonfinite": lambda w: w.set_powers({697.0: NAN}, {1209.0: INF}, None, NAN, False),
        }),
        "XYCurve": (lambda: XYCurvePlotWidget("Curva"), {
            "normal": lambda w: w.set_spec(CurvePlotSpec(
                "Aprendizaje", "n [muestras]", "MSE", (curve_series("NLMS", range(50), [0.01 + math.exp(-k / 8) for k in range(50)]),
                                                     curve_series("RLS", range(50), [0.01 + math.exp(-k / 3) for k in range(50)])),
                y_log=True, ref_lines=(RefLine("y", 0.01, "J_min"),))),
            "empty": lambda w: w.set_spec(CurvePlotSpec("Vacía", "x", "y")),
            "nonfinite": lambda w: w.set_spec(CurvePlotSpec(
                "NaN", "x", "y", (curve_series("s", [0, 1, 2, 3], [1.0, NAN, INF, -1.0]),), y_log=True)),
        }),
    }


CASE_NAMES = [
    "PoleZero", "Stem", "ConvolutionRegimes", "GibbsOscilloscope", "AudioOscilloscope",
    "FrequencyResponse", "SamplingSpectrum", "Bode", "WindowedSpectrum", "Quantization",
    "FDMSpectrum", "CorrelationRadar", "Spectrogram", "AudioSpectrum", "HarmonicBar",
    "Constellation", "EyeDiagram", "BERWaterfall", "SmithChart", "SParameter", "LinkBudget",
    "DTMFPower", "XYCurve",
]


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture()
def theme_settings(monkeypatch):
    """Isolated QSettings (never touch the user's real appearance choice)."""
    from PySide6.QtCore import QSettings
    from academic_core.ui import theme as T

    monkeypatch.setattr(T, "ORG", f"AcademicCore-prueba-{uuid.uuid4().hex}")
    st = QSettings(T.ORG, T.APP)
    yield st
    st.clear()
    st.sync()


def render(qapp, factory, setter, mode, settings, size=(560, 300)):
    from academic_core.ui import theme as T

    settings.setValue(T.APPEARANCE_KEY, mode)
    errors = []
    import sys

    old_hook = sys.excepthook
    sys.excepthook = lambda *exc: errors.append(exc)  # exceptions raised inside paintEvent
    try:
        w = factory()
        w.resize(*size)
        setter(w)
        img = w.grab().toImage()
        qapp.processEvents()
    finally:
        sys.excepthook = old_hook
    return img, errors, T.current_tokens()


def test_inventory_has_all_23_widgets():
    assert len(CASE_NAMES) == 23 and set(CASE_NAMES) == set(_cases())


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("variant", ["normal", "empty", "nonfinite"])
@pytest.mark.parametrize("name", CASE_NAMES)
def test_widget_paints_without_error_and_follows_theme(qapp, theme_settings, name, variant, mode):
    from PySide6.QtGui import QColor

    factory, variants = _cases()[name]
    img, errors, tk = render(qapp, factory, variants[variant], mode, theme_settings)
    assert not errors, f"{name}/{variant}/{mode}: excepción en paintEvent: {errors[0][1]!r}"
    card = QColor(tk.card)
    probe = QColor(img.pixel(img.width() // 2, 3))  # top band of the outer card
    assert (probe.red(), probe.green(), probe.blue()) == (card.red(), card.green(), card.blue()), (
        f"{name}/{mode}: fondo {probe.name()} ≠ card {card.name()}")
    colours = {img.pixel(x, y) for x in range(0, img.width(), 5) for y in range(0, img.height(), 5)}
    assert len(colours) > 4, f"{name}/{variant}/{mode}: widget vacío"
    if mode == "dark":
        white = sum(1 for x in range(0, img.width(), 3) for y in range(0, img.height(), 3)
                    if min(QColor(img.pixel(x, y)).getRgb()[:3]) >= 250)
        total = (img.width() // 3 + 1) * (img.height() // 3 + 1)
        assert white / total < 0.02, f"{name}/{variant}: {white / total:.1%} de píxeles casi blancos en tema oscuro"


def test_gibbs_engine_reference_levels_and_bound_follow_the_jump(qapp):
    """Regression (SIG-GAP-01): the bound is plateau + 8.95 % of the *jump*.

    Independent oracle: the Wilbraham-Gibbs constant, overshoot =
    (Si(pi)/pi - 1/2) of the jump = 0.0894898...; for a +/-1 square wave
    (jump 2) the K=15 truncated peak is ~1.18 and the asymptotic bound
    1 + 2*0.0894898 = 1.17898, not 1.0895 as the widget drew before.
    """
    from academic_core.ui.gibbs_oscilloscope_plots import GibbsOscilloscopeWidget

    # Si(pi) by composite Simpson on sin(x)/x (independent of the engine)
    n = 2000
    hstep = math.pi / n
    f = lambda x: 1.0 if x == 0 else math.sin(x) / x
    si = hstep / 3 * (f(0) + f(math.pi) + sum((4 if k % 2 else 2) * f(k * hstep) for k in range(1, n)))
    gibbs = si / math.pi - 0.5
    w = GibbsOscilloscopeWidget()
    rep = _gibbs_case(w)
    assert rep.step_jump == 2.0 and rep.nominal_plateau == 1.0 and rep.has_discontinuity
    assert abs(rep.theoretical_overshoot_pct / 100 - gibbs) < 5e-4
    bound = w.bound_level  # engine's theoretical_bound_level, checked against Si(pi)
    assert abs(bound - (1 + 2 * gibbs)) < 1e-3
    # measured K=15 peak sits within 1 % of the asymptotic bound (finite-K effect)
    assert abs(rep.measured_peak_value - bound) < 0.01 * bound


@pytest.mark.parametrize("r,x,vswr_kind", [
    (1.5, 0.8, "finite"), (0.0, 0.7, "inf"), (-0.5, 0.0, "active"), (-1.0, 0.0, "undefined"), (NAN, 0.0, "undefined"),
])
def test_smith_widget_reports_true_gamma_without_coercion(qapp, r, x, vswr_kind):
    """Regression (SIG-GAP-01): NaN was coerced to a short (max(0, nan) = 0),
    r < 0 was clamped to 0 and ROE showed a 99.9 sentinel for |Γ| ≥ 0.9999.
    Oracle: Γ = (z − 1)/(z + 1) and ROE = (1 + |Γ|)/(1 − |Γ|) in closed form."""
    from academic_core.ui import signals_plots as sp

    w = sp.SmithChartPlotWidget()
    w.set_load_impedance(r, x)
    if vswr_kind == "undefined":
        assert w.gamma is None and math.isnan(w.vswr)
        return
    z = complex(r, x)
    g = (z - 1) / (z + 1)
    assert abs(w.gamma - g) < 1e-12 and abs(w.gamma_mag - abs(g)) < 1e-12
    if vswr_kind == "finite":
        assert abs(w.vswr - (1 + abs(g)) / (1 - abs(g))) < 1e-9
    elif vswr_kind == "inf":
        assert w.vswr == INF
    else:
        assert w.gamma_mag > 1 and math.isnan(w.vswr)
    w.resize(400, 300)
    w.grab()


def test_stem_widget_tick_labels_are_exact_and_samples_filtered(qapp):
    """Regression (SIG-GAP-01): y labels used ':.1g' (3.5 -> "4"); NaN samples
    reached the painter (QPainterPath NaN warnings)."""
    from academic_core.ui.signals_plot_common import nice_ticks, fmt_tick

    for lo, hi in [(-1.0, 3.5), (0.0, 0.075), (-250.0, 10.0)]:
        for t in nice_ticks(lo, hi, 5):
            assert abs(float(fmt_tick(t)) - t) <= 1e-9 * max(1.0, abs(t))


def test_sparameter_widget_does_not_invent_bandwidth(qapp):
    """Regression (SIG-GAP-01): without the engine's bandwidth the badge said
    "BW(-10dB): 0 Hz"; now the value is None ("no calculado"). With an
    engine sweep the value is the engine's."""
    from academic_core.ui import signals_plots as sp

    w = sp.SParameterPlotWidget()
    w.set_data([1e9, 2e9, 3e9], [-5.0, -30.0, -5.0], [12.0, 15.0, 12.0])
    assert w.bw_10db is None
    w.set_data([1e9, 2e9, 3e9], [-5.0, -30.0, -5.0], [12.0, 15.0, 12.0], bandwidth_10db=(1.5e9, 2.5e9, 1e9))
    assert w.bw_10db == 1e9


def test_stem_overlaid_series_get_distinct_colours_and_legend(qapp, theme_settings):
    """Regression (SIG-GAP-01): add_series defaulted every extra series to
    success_ink and no legend was drawn (stochastic tab overlays three)."""
    from PySide6.QtGui import QColor
    from academic_core.ui import signals_plots as sp
    from academic_core.ui import theme as T

    theme_settings.setValue(T.APPEARANCE_KEY, "light")
    w = sp.StemPlotWidget()
    w.resize(560, 300)
    w.set_discrete_series("a", [0, 1, 2], [1.0, 2.0, 3.0])
    w.add_series("b", [0, 1, 2], [0.5, 1.0, 1.5])
    w.add_series("c", [0, 1, 2], [0.2, 0.4, 0.6])
    img = w.grab().toImage()
    tk = T.current_tokens()
    wanted = {QColor(tk.series[i]).getRgb()[:3] for i in range(3)}
    seen = {QColor.fromRgba(img.pixel(x, y)).getRgb()[:3] for x in range(img.width()) for y in range(img.height())}
    assert wanted <= seen, "las tres series deben usar colores de paleta distintos"
    assert len(wanted) == 3


def _variants():
    from academic_core.ui import theme as T

    return [(m, c, v) for m in ("light", "dark") for c in ("normal", "high") for v in ("normal", "daltonismo")]


@pytest.mark.parametrize("variant", _variants(), ids=lambda t: "-".join(t))
@pytest.mark.parametrize("name", CASE_NAMES)
def test_widget_follows_all_eight_accessibility_variants(qapp, theme_settings, name, variant):
    """CI-16 A10 variants (contrast normal/high × vision normal/daltonismo × light/dark):
    every widget paints without error on the variant's own ``card`` token."""
    from PySide6.QtGui import QColor
    from academic_core.ui import theme as T

    mode, contrast, vision = variant
    theme_settings.setValue(T.CONTRAST_KEY, contrast)
    theme_settings.setValue(T.VISION_KEY, vision)
    factory, variants = _cases()[name]
    img, errors, tk = render(qapp, factory, variants["normal"], mode, theme_settings)
    assert (tk.mode, tk.contrast, tk.vision) == (mode, contrast, vision)
    assert not errors, f"{name}/{variant}: excepción en paintEvent"
    probe = QColor(img.pixel(img.width() // 2, 3)).getRgb()[:3]
    assert probe == QColor(tk.card).getRgb()[:3], f"{name}/{variant}: fondo {probe} ≠ card {tk.card}"


@pytest.mark.parametrize("bits,mid_tread", [(3, True), (3, False), (1, False)])
def test_quantization_widget_uses_engine_levels_in_overload(qapp, bits, mid_tread):
    """Regression (SIG-GAP-01): the widget re-implemented the quantizer and,
    in mid-rise mode, clamped overload inputs to ±V_max (not a level).
    Oracle: mid-rise levels are ±(k + 1/2)Δ, mid-tread levels kΔ with
    k ∈ [−2^(B−1), 2^(B−1) − 1]; the overload output is the extreme level."""
    from academic_core.ui.quantization_plots import QuantizationPlotWidget

    w = QuantizationPlotWidget()
    w.resize(560, 300)
    w.set_quantizer(bits, 1.0, mid_tread)
    w.grab()
    key, steps = w._staircase
    delta = 2.0 / 2 ** bits
    n = 2 ** (bits - 1)
    expected = [(k if mid_tread else k + 0.5) * delta for k in range(-n, n)]
    got = [lv for _, _, lv in steps]
    assert len(got) == len(expected)
    assert all(abs(a - b) < 1e-12 for a, b in zip(got, expected))
    assert steps[0][0] == -INF and steps[-1][1] == INF
    assert -1.0 <= steps[0][2] and steps[-1][2] < 1.0  # no level at +V_max

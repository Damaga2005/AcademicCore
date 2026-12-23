"""§19.3 animations besides the convolution: the f_m sweep (tab 1) and F around
the unit circle of H(z) (tab 2) (SIG-GAP-01).

Evidence:
* f_m frames: geometric grid with the Nyquist rate exactly in it, verdict
  equal to f_max ≤ f_m/2, apparent frequency against the independent folding
  formula |f − f_m·round(f/f_m)|, rounding to the spin-box step;
* unit-circle frames: H(e^{j2πF}) against an independent evaluation with numpy
  (``polyval`` of b and a in z⁻¹), and the geometric identity
  |H| = |b0/a0|·Π|z−z_i| / Π|z−p_k|; a zero on the circle gives |H| at
  rounding level (≈ −300 dB, not exactly −∞), clipped and announced by the
  renderer;
* the painted probe sits on the painted unit circle at angle 2πF (read back
  from the exported SVG), with one vector per zero and per pole;
* the tabs drive the frames through the shared animator buttons.

Not validated against an official solved exam (rule 11 gap for these figures).
"""
from __future__ import annotations

import cmath
import math

import numpy as np
import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.sampling import fm_sweep_frames
from academic_core.domain.signals.unit_circle_sweep import unit_circle_sweep

from test_signals_widget_label_inversion import Doc


@pytest.fixture(scope="module")
def panel():
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.signals_lab import SignalsLabPanel

    QApplication.instance() or QApplication([])
    p = SignalsLabPanel()
    p.resize(1400, 900)
    return p


# ------------------------------------------------------------------ f_m sweep (engine)

def test_fm_frames_grid_verdict_and_folding():
    fr = fm_sweep_frames([100.0, 250.0], n_frames=41)
    nyq = 500.0
    fms = [f.fm_hz for f in fr]
    assert fms == sorted(fms) and fms[0] == pytest.approx(0.6 * nyq) and fms[-1] == pytest.approx(3.0 * nyq)
    assert nyq in fms  # the boundary case is a frame
    ratios = [b / a for a, b in zip(fms, fms[1:])]
    assert max(ratios) / min(ratios) < 1.3  # geometric apart from the snapped frame
    for f in fr:
        assert f.is_clean == (250.0 <= f.fm_hz / 2 + 1e-12)
        for orig, app in f.apparent:
            assert app == pytest.approx(abs(orig - f.fm_hz * round(orig / f.fm_hz)), abs=1e-9)
            assert 0 <= app <= f.fm_hz / 2 + 1e-9


def test_fm_frames_rounding_and_invalid_input():
    fr = fm_sweep_frames([123.456], n_frames=11, resolution_hz=0.01)
    for f in fr:
        assert abs(f.fm_hz * 100 - round(f.fm_hz * 100)) < 1e-6
    for bad in (dict(signal_frequencies=[]), dict(signal_frequencies=[0.0]),
                dict(signal_frequencies=[float("nan")]), dict(signal_frequencies=[1.0], n_frames=1),
                dict(signal_frequencies=[1.0], lo_ratio=1.2), dict(signal_frequencies=[1.0], resolution_hz=0.0)):
        with pytest.raises(SignalsError):
            fm_sweep_frames(**bad)


# ------------------------------------------------------------------ unit circle (engine)

def _h_numpy(b, a, F):
    zi = np.exp(-2j * np.pi * F)  # z^-1
    return np.polyval(b[::-1], zi) / np.polyval(a[::-1], zi)


@pytest.mark.parametrize("b,a", [
    ([1.0, 0.0, -0.6], [1.0, -0.8]),
    ([0.2, 0.4, 0.2], [1.0, -0.37, 0.2]),
    ([1.0, -1.2, 0.9], [1.0, 0.5, 0.25, 0.1]),
])
def test_frames_match_numpy_and_the_geometric_identity(b, a):
    sw = unit_circle_sweep(b, a, n_frames=61)
    assert len(sw.frames) == 61 and sw.frames[0].F == 0.0 and sw.frames[-1].F == pytest.approx(0.5)
    g = abs(b[0] / a[0])
    for f in sw.frames:
        assert f.z == pytest.approx(cmath.exp(2j * math.pi * f.F))
        assert f.H == pytest.approx(complex(_h_numpy(b, a, f.F)), rel=1e-9, abs=1e-12)
        geo = g * math.prod(f.zero_distances) / math.prod(f.pole_distances)
        assert abs(f.H) == pytest.approx(geo, rel=1e-7, abs=1e-12)
        if abs(f.H) > 1e-12:
            assert f.mag_db == pytest.approx(20 * math.log10(abs(f.H)))
        else:  # a zero on the circle: rounding leaves ~1e-16, far below any floor
            assert f.mag_db < -200
        assert len(f.zero_distances) == len(sw.zeros) and len(f.pole_distances) == len(sw.poles)


def test_whole_circle_and_invalid_input():
    sw = unit_circle_sweep([1.0, 0.5], [1.0], n_frames=8, whole=True)
    assert [f.F for f in sw.frames] == pytest.approx([k / 8 for k in range(8)])
    with pytest.raises(SignalsError):
        unit_circle_sweep([1.0], [1.0], n_frames=1)
    with pytest.raises(SignalsError):
        unit_circle_sweep([float("inf")], [1.0])
    with pytest.raises(SignalsError):
        unit_circle_sweep([1.0], [0.0, 1.0])


def test_zero_on_the_circle_is_clipped_and_announced():
    from academic_core.ui.signals_curve_specs import unit_circle_sweep_spec
    from academic_core.ui.xy_curve_plots import xy_curve_layout

    sw = unit_circle_sweep([1.0, 1.0], [1.0], n_frames=11)  # zero at z = −1 (F = 0.5)
    assert sw.frames[-1].mag_db < -200  # |H| ≈ 1e-16 from rounding
    spec = unit_circle_sweep_spec(sw, 10)
    lay = xy_curve_layout(spec, 560, 300)
    assert any("no finit" in n or "fuera" in n for n in lay.notes), lay.notes


def test_sweep_spec_traces_up_to_the_frame():
    from academic_core.ui.signals_curve_specs import unit_circle_sweep_spec

    sw = unit_circle_sweep([1.0, 0.0, -0.6], [1.0, -0.8], n_frames=21)
    spec = unit_circle_sweep_spec(sw, 7)
    (s,) = spec.series
    assert list(s.xs) == [f.F for f in sw.frames[:8]] and list(s.ys) == [f.mag_db for f in sw.frames[:8]]
    assert [r.value for r in spec.ref_lines] == [sw.frames[7].F]
    assert spec.x_range == (0.0, 0.5)
    assert unit_circle_sweep_spec(sw, 0).y_range == spec.y_range  # fixed axes


# ------------------------------------------------------------------ tabs

def test_tab1_sweep_frames_drive_the_analysis(panel):
    from academic_core.domain.signals.conv import apparent_frequency

    panel.spin_f1.setValue(100.0); panel.spin_f2.setValue(250.0)
    panel.btn_fm_sweep.click()
    an = panel.fm_controls.animator
    assert an.n_frames == 41 and an.index == 0
    for i in (0, 7, 20, 40):
        an.go_to(i)
        fr = panel.fm_sweep[i]
        assert panel.spin_fs.value() == pytest.approx(fr.fm_hz, abs=1e-9)
        assert panel.plot_sampling_spec.fs == pytest.approx(fr.fm_hz)
        lbl = panel.fm_controls.label.text()
        assert ("sin aliasing" in lbl) == fr.is_clean and f"({i + 1}/41)" in lbl
        assert f"250 → {apparent_frequency(250.0, fr.fm_hz):.4g} Hz" in lbl
        assert f"fs = {fr.fm_hz:.1f} Hz" in panel.txt_sampling_res.toPlainText().replace("fs = ", "fs = ")
    for b in (panel.fm_controls.back, panel.fm_controls.play, panel.fm_controls.fwd):
        assert b.text() in ("Paso atrás", "Reproducir", "Paso adelante") and "barrido de f_m" in b.accessibleName()


def test_tab2_probe_is_painted_on_the_unit_circle(panel):
    from academic_core.ui.plot_svg_export import widget_to_svg
    from academic_core.ui.theme import current_tokens

    panel.edit_b.setText("1.0, 0.0, -0.6"); panel.edit_a.setText("1.0, -0.8")
    panel._run_lti_analysis()
    an = panel.circle_controls.animator
    assert an.n_frames == 61
    an.go_to(20)
    f = panel.circle_sweep.frames[20]
    w = panel.plot_lti_circle
    assert w.probe == f.z
    w.resize(460, 420)
    d = Doc(widget_to_svg(w))
    acc = current_tokens().accent.lower()
    ring = max((c for c, s in zip(d.circles, d.circle_strokes) if s == acc and c[0] in ("none", "")),
               key=lambda c: c[2])
    (cx, cy), r = ring[1], ring[2]
    probes = [c for c in d.circles if c[0] == acc and 3 < c[2] < 6]
    assert len(probes) == 1
    (px, py) = probes[0][1]
    assert math.hypot(px - cx, py - cy) == pytest.approx(r, abs=1.0)  # on |z| = 1
    ang = math.atan2(-(py - cy), px - cx) % (2 * math.pi)
    assert ang == pytest.approx(2 * math.pi * f.F, abs=1.5 / r)  # at angle 2πF
    lbl = panel.circle_controls.label.text()
    assert f"F = {f.F:.3f} (21/61)" in lbl and f"{f.mag_db:.4g} dB" in lbl
    spec = panel.plot_lti_circle_mag.spec
    assert len(spec.series[0].xs) == 21


def test_tab2_probe_vectors_one_per_root(panel):
    from academic_core.ui.plot_svg_export import widget_to_svg

    w = panel.plot_lti_circle
    w.set_probe(None)
    n0 = len(Doc(widget_to_svg(w)).polys)
    w.set_probe(1j, "F = 0.250")
    d = Doc(widget_to_svg(w))
    assert len(d.polys) - n0 == len(w.zeros) + len(w.poles)
    assert any("F = 0.250" in t for t, *_ in d.texts)


def test_fm_values_explicit_grid_and_invalid_values():
    from academic_core.domain.signals.errors import SignalsError
    from academic_core.domain.signals.sampling import fm_sweep_frames

    frames = fm_sweep_frames([100.0], fm_values=[150.0, 200.0, 250.0])
    assert [f.fm_hz for f in frames] == [150.0, 200.0, 250.0]
    assert [f.is_clean for f in frames] == [False, True, True]
    for bad in ([], [0.0], [-1.0], [float("inf")]):
        with pytest.raises(SignalsError):
            fm_sweep_frames([100.0], fm_values=bad)

"""Animated convolution (§19.2 "Convolución animada", §19.3 play/pause/step;
SIG-GAP-01, 2026-12-18).

Evidence:
* every frame's Σ x[k]·h[n−k] equals y[n] of the engine's
  ``linear_convolve_discrete`` and of ``numpy.convolve`` (independent
  oracle), for several lengths and non-zero origins;
* h[n−k] is the flipped, shifted h (checked index by index);
* breakpoints follow the closed form {n_ini, n_ini+min−1, n_ini+max−1, n_fin};
* panel specs keep fixed axes over all frames and only reshape the frame;
* the animator plays to the end and stops, pauses, steps and restarts;
* tab 3: the buttons drive the painted panels, whose labels read back the
  frame values (label inversion of the recorded paintEvent).
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from academic_core.domain.signals.conv_view import convolution_frames, linear_convolve_discrete
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.model import Axis, Signal, SignalKind
from academic_core.ui.plot_animation import FrameAnimator
from academic_core.ui.signals_curve_specs import convolution_animation_specs

from test_signals_widget_label_inversion import Doc, axis

CASES = [
    ([1.0, 2.0, 3.0, 2.0, 1.0], [0.5, 0.5], 0, 0),
    ([1.0, -1.0, 2.0], [3.0, 0.0, -2.0, 1.0], 0, 0),
    ([0.25], [4.0, 1.0], 0, 0),
    ([1.0, 2.0, 3.0], [1.0, 1.0, 1.0], -2, 3),
]


def _sig(vals, origin):
    return Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=float(origin), step=1.0, count=len(vals), unit="sample"),
                  values=tuple(vals))


@pytest.mark.parametrize("x,h,ox,oh", CASES)
def test_frames_sum_to_engine_and_numpy_convolution(x, h, ox, oh):
    frames = convolution_frames(x, h, ox, oh)
    ref = np.convolve(x, h)
    eng = linear_convolve_discrete(_sig(x, ox), _sig(h, oh))
    assert len(frames) == len(ref) == eng.length
    assert frames[0].n == ox + oh == eng.n_ini and frames[-1].n == eng.n_fin
    for i, fr in enumerate(frames):
        assert math.isclose(fr.y_n, ref[i], abs_tol=1e-12)
        assert math.isclose(fr.y_n, float(eng.signal.values[i]), abs_tol=1e-12)
        assert math.isclose(sum(fr.product), fr.y_n, abs_tol=1e-12)
        assert fr.y_partial == tuple(f.y_n for f in frames[: i + 1])
        assert fr.n_out == tuple(range(frames[0].n, fr.n + 1))


@pytest.mark.parametrize("x,h,ox,oh", CASES)
def test_flipped_kernel_and_supports(x, h, ox, oh):
    for fr in convolution_frames(x, h, ox, oh):
        for k, xk, hf, pr in zip(fr.k, fr.x_k, fr.h_flip, fr.product):
            ix, ih = k - ox, fr.n - k - oh
            assert xk == (x[ix] if 0 <= ix < len(x) else 0.0)
            assert hf == (h[ih] if 0 <= ih < len(h) else 0.0)
            assert pr == xk * hf
        assert fr.k == tuple(range(fr.k[0], fr.k[-1] + 1))
        # both supports are inside the drawn k range
        assert fr.k[0] <= ox and fr.k[-1] >= ox + len(x) - 1
        assert fr.k[0] <= fr.n - (oh + len(h) - 1) and fr.k[-1] >= fr.n - oh


def test_breakpoints_closed_form():
    fr = convolution_frames([1.0] * 5, [1.0] * 2)[0]
    assert fr.breakpoints == (0, 1, 4, 5)
    fr = convolution_frames([1.0] * 3, [1.0] * 3, -2, 3)[0]
    assert fr.breakpoints == (1, 3, 5)


@pytest.mark.parametrize("x,h", [([], [1.0]), ([1.0], []), ([1.0, float("nan")], [1.0]), ([1.0], [float("inf")])])
def test_invalid_inputs_fail_closed(x, h):
    with pytest.raises(SignalsError):
        convolution_frames(x, h)


def test_specs_reshape_frames_with_fixed_axes():
    frames = convolution_frames([1.0, 2.0, 3.0, 2.0, 1.0], [0.5, 0.5])
    tops, bots = zip(*(convolution_animation_specs(frames, i) for i in range(len(frames))))
    assert len({t.x_range for t in tops}) == 1 and len({t.y_range for t in tops}) == 1
    assert len({b.x_range for b in bots}) == 1 and len({b.y_range for b in bots}) == 1
    for i, (t, b) in enumerate(zip(tops, bots)):
        fr = frames[i]
        xk, hf, pr = t.series
        assert xk.xs == tuple(float(k) for k in fr.k) and xk.ys == fr.x_k
        assert hf.ys == fr.h_flip and pr.ys == fr.product
        (y,) = b.series
        assert y.ys == fr.y_partial
        assert any(r.axis == "x" and r.value == fr.n and r.label == f"n = {fr.n}" for r in b.ref_lines)
    with pytest.raises(ValueError):
        convolution_animation_specs([], 0)


def _wait_until(cond, timeout_ms):
    from PySide6.QtTest import QTest

    waited = 0
    while not cond() and waited < timeout_ms:
        QTest.qWait(10)
        waited += 10
    assert cond(), "timeout"


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def test_animator_play_pause_step(qapp):
    from PySide6.QtTest import QTest

    seen = []
    a = FrameAnimator(seen.append, interval_ms=5)
    states = []
    a.state_changed.connect(states.append)
    a.set_frame_count(4)
    assert seen == [0]
    a.step(1)
    a.step(1)
    a.step(-1)
    assert a.index == 1
    a.step(-5)
    assert a.index == 0
    a.play()
    _wait_until(lambda: not a.playing, 2000)
    assert a.index == 3 and seen[-3:] == [1, 2, 3] and states == [True, False]
    a.play()  # from the end: restarts at 0
    assert a.index == 0 and a.playing
    a.pause()
    assert not a.playing and states[-1] is False
    a.set_frame_count(0)
    a.play()
    assert not a.playing


@pytest.fixture(scope="module")
def panel(qapp):
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    p.resize(1400, 900)
    return p


def test_tab_buttons_drive_painted_panels(panel):
    from PySide6.QtTest import QTest

    from academic_core.ui.plot_svg_export import widget_to_svg

    panel.edit_conv_x.setText("1.0, 2.0, 3.0, 2.0, 1.0")
    panel.edit_conv_h.setText("0.5, 0.5")
    panel._run_convolution()
    assert len(panel.conv_frames) == 6 and panel.conv_animator.index == 0
    panel.btn_conv_fwd.click()
    panel.btn_conv_fwd.click()
    assert panel.conv_animator.index == 2
    assert panel.lbl_conv_frame.text().startswith("n = 2 (3/6) · y[n] = 2.5")
    fr = panel.conv_frames[2]
    w = panel.plot_conv_anim_k
    w.resize(560, 300)
    d = Doc(widget_to_svg(w))
    xv, _, sx = axis(d, "x")
    yv, _, sy = axis(d, "y")
    # product series markers (3rd series colour) read back as x[k]·h[2−k]
    from academic_core.ui.theme import current_tokens

    col = current_tokens().series[2].lower()
    marks = sorted((round(xv(c[0])), yv(c[1])) for f, c, r in d.circles if f == col)
    want = sorted(zip(fr.k, fr.product))
    assert [m[0] for m in marks] == [k for k, _ in want]
    for (_, got), (_, exp) in zip(marks, want):
        assert abs(got - exp) <= 1.5 / sy
    panel.btn_conv_back.click()
    assert panel.conv_animator.index == 1
    panel.conv_animator._timer.setInterval(5)
    panel.btn_conv_play.click()
    assert panel.btn_conv_play.text() == "Pausa"
    _wait_until(lambda: not panel.conv_animator.playing, 3000)
    assert panel.conv_animator.index == 5 and panel.btn_conv_play.text() == "Reproducir"
    assert all(not any(ord(ch) > 0x2000 and not ch.isalpha() for ch in b.text())
               for b in (panel.btn_conv_back, panel.btn_conv_play, panel.btn_conv_fwd))


def test_animator_stops_on_the_tick_that_reaches_the_last_frame(qapp):
    """Not one interval later: the play button must read «Reproducir» while
    the last frame is shown (interval 300 ms ≫ event-loop latency)."""
    from PySide6.QtCore import QTimer

    a = FrameAnimator(interval_ms=300)
    a.set_frame_count(2)
    after_last = []
    a.frame_changed.connect(lambda i: i == 1 and QTimer.singleShot(0, lambda: after_last.append(a.playing)))
    a.play()
    _wait_until(lambda: after_last, 2000)
    assert after_last == [False]

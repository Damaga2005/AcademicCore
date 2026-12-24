"""SIG-GAP-03 (2026-12-20, fourth pass): does each tab stimulus show its lesson?

test_signals_ui_value_audit.py checks a property of the *stimulus* for each
EN expression (the DTMF rate is above twice the highest tone, the Pfa grid
lies in (0, 1) ...). This file checks the *outcome*: the tab runs its real
action, the service is wrapped so each engine call and its result are
recorded, and the phenomenon the stimulus is there to show is checked on what
the engine returned, against an expectation that does not come from the
engine under test (the key that was dialled, the delay that was set, the
offset that was injected, the Gabor bound 1/(4π), a numpy DFT ...).

``OUTCOME`` maps every EN expression to the test that checks its outcome
(exact match with the inventory). docs/labs/SIGNALS_STIMULUS_REVIEW.md lists
the same items for a teacher to sign off.

What this does not establish: that the phenomenon shown is the one a teacher
wants for the lesson, at the level and with the emphasis wanted. That stays a
teaching judgement (the review document is marked "pendiente de firma
docente"). The outcomes are checked at the tab defaults and at the settings
named in each test, not over the whole input space (see
test_signals_ui_value_domains.py for the input sweep).
"""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

import signals_ui_audit as A

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("_value_audit_o", ROOT / "tests" / "test_signals_ui_value_audit.py")
VA = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(VA)
isolated_theme = VA.isolated_theme  # pytest fixture

_T = "test_signals_stimulus_outcomes.py::"
#: EN expression -> (phenomenon the stimulus must show, test that checks it)
OUTCOME = {
    ("dtmf_sequence", "1.0 / fm"): ("the dialled sequence decodes back key by key", _T + "test_dtmf_stimulus_decodes"),
    ("dtmf_sequence", "fm * (t_dur / 1000.0 + 0.05)"):
        ("the tail buffer holds the last tone: the detector finds the last key", _T + "test_dtmf_stimulus_decodes"),
    ("filter_design", "i * 0.5 / (num_eval - 1)"):
        ("the grid shows the template: pass band within αp, stop band below -αa", _T + "test_filter_grid_shows_the_template"),
    ("fourier_synth", "-0.5 * ((i - 32) / 10.0) ** 2"):
        ("the Gaussian reaches the Gabor bound Δt·Δf = 1/(4π)", _T + "test_gaussian_reaches_the_gabor_bound"),
    ("radar", "1.0 / fs_hz"): ("the delay in samples converts to the range set", _T + "test_radar_detects_the_delay_set"),
    ("radar", "[0.0] * D + [alpha * v for v in s_vals] + [0.0] * 20"):
        ("the correlation peak sits at the delay D set, with height α·energy", _T + "test_radar_detects_the_delay_set"),
    ("radar", "len(rx_vals) // 2"): ("Welch averages several segments", _T + "test_radar_detects_the_delay_set"),
    ("sampling", "10.0 ** -self.spin_fs.decimals()"):
        ("fs can be set exactly at the Nyquist rate 2·f_max", _T + "test_sampling_reference_passes_through_the_samples"),
    ("sampling", "i * (n_pts - 1) / 200.0"):
        ("the continuous reference passes through the samples", _T + "test_sampling_reference_passes_through_the_samples"),
    ("stochastic", "-half + 2 * half * k / 200"):
        ("the ±4σ grid holds the mass of the pdf", _T + "test_stochastic_grid_holds_the_mass_and_roc_is_proper"),
    ("stochastic", "4.0 * var ** 0.5"):
        ("±4σ holds all but ~6e-5 of the samples", _T + "test_stochastic_grid_holds_the_mass_and_roc_is_proper"),
    ("stochastic", "[10 ** (-4 + 4 * k / 40) for k in range(40)] + [0.5 + 0.49 * k / 10 for k in range(1, 11)]"):
        ("the ROC is increasing, above chance and spans the Pfa decades",
         _T + "test_stochastic_grid_holds_the_mass_and_roc_is_proper"),
    ("sync_sensors", "1.0 / 8000.0"): ("the beamformer output keeps the 440 Hz tone", _T + "test_beamformer_keeps_the_tone"),
    ("sync_sensors", "1.0 / dt"): ("the beamformer output keeps the 440 Hz tone", _T + "test_beamformer_keeps_the_tone"),
    ("sync_sensors", "cmath.exp(complex(0, 2 * math.pi * cfo_true * n + 0.5)) + complex(rng.gauss(0, 0.03), rng.gauss(0, 0.03))"):
        ("the estimator recovers the injected frequency offset", _T + "test_cfo_estimator_recovers_the_injected_offset"),
    ("transforms", "(r * 4 + c * 2 + (30 if (r // 8 + c // 8) % 2 else 0)) % 256"):
        ("the block image compresses with high PSNR (energy compaction)", _T + "test_test_image_shows_energy_compaction"),
    ("trs_constellation", "-2.0 + 0.5 * k"):
        ("the grid shows the whole BER waterfall", _T + "test_ebn0_grid_shows_the_waterfall"),
    ("trs_stub_matching", "0.5 * f_hz"): ("the sweep shows the match at f and its loss off f", _T + "test_stub_sweep_shows_the_match"),
    ("trs_stub_matching", "1.5 * f_hz"): ("the sweep shows the match at f and its loss off f", _T + "test_stub_sweep_shows_the_match"),
    ("wiener", "surf0.j_min * f"):
        ("contours enclose w_opt and LMS walks down them", _T + "test_wiener_contours_and_lms_descend_to_the_optimum"),
    ("wiener", "v + rng.gauss(0, 0.5)"):
        ("the Wiener filter lowers the error below the observation noise",
         _T + "test_wiener_contours_and_lms_descend_to_the_optimum"),
}


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class Spy:
    """Wraps the panel's SignalsService: every call is recorded with its result."""

    def __init__(self, real):
        self._real = real
        self.calls = []

    def __getattr__(self, name):
        f = getattr(self._real, name)
        if not callable(f):
            return f

        def wrapped(*a, **k):
            out = f(*a, **k)
            self.calls.append((name, a, k, out))
            return out
        return wrapped

    def of(self, name):
        return [(a, k, out) for n, a, k, out in self.calls if n == name]


@pytest.fixture
def panel(qapp, isolated_theme, monkeypatch, tmp_path):
    A._patch_io(monkeypatch, tmp_path, [])
    from academic_core.ui.signals_lab import SignalsLabPanel

    p = SignalsLabPanel()
    p.resize(1200, 800)
    p.show()
    qapp.processEvents()
    p.svc = Spy(p.svc)
    yield p
    p.close()
    p.deleteLater()


def run(panel, action, **settings):
    for name, v in settings.items():
        w = getattr(panel, name)
        (w.setText if hasattr(w, "setText") and not hasattr(w, "setValue") else w.setValue)(v)
    panel.svc.calls.clear()
    getattr(panel, action)()
    return panel.svc


def test_every_en_stimulus_has_an_outcome_check():
    assert set(OUTCOME) == set(VA.EN_INTENT)
    mod = Path(__file__).read_text(encoding="utf-8")
    for key, (what, ev) in OUTCOME.items():
        assert what.strip() and ev.startswith(_T), key
        assert f"def {ev[len(_T):]}(" in mod, ev


@pytest.mark.parametrize("seq", ["159#", "0*7D", "2A8"])
def test_dtmf_stimulus_decodes(panel, seq):
    svc = run(panel, "_run_dtmf_sequence_analysis", edit_dtmf_seq=seq)
    ((_a, _k, bursts),) = svc.of("decode_dtmf_stream")
    assert "".join(b.symbol for b in bursts) == seq
    ((_a, _k, det),) = svc.of("detect_dtmf")
    assert det.is_valid and det.detected_key == seq[-1]  # the tail buffer holds the last tone


@pytest.mark.parametrize("fp,fa,ap,aa", [(0.15, 0.25, 0.5, 40.0), (0.1, 0.15, 1.0, 50.0), (0.3, 0.4, 0.1, 30.0)])
def test_filter_grid_shows_the_template(panel, fp, fa, ap, aa):
    """Found by this audit (2026-12-20): the tab used to size the Hamming FIR
    with the Parks-McClellan length (L = 15 at the defaults, -15.6 dB in the
    stop band against 40 dB asked). It now uses the engine's window-method
    design for the template, and the grid shows both bands meeting it."""
    svc = run(panel, "_run_filter_design", spin_fp=fp, spin_fa=fa, spin_ap=ap, spin_aa=aa)
    ((_a, _k, tmpl),) = svc.of("filter_template_from_db")
    ((a, _k, mag),) = svc.of("fir_magnitude_db")
    grid = a[1]
    assert grid[0] == 0.0 and grid[-1] == 0.5
    passband = [m for F, m in zip(grid, mag) if F <= tmpl.Fp]
    stopband = [m for F, m in zip(grid, mag) if F >= tmpl.Fa]
    assert len(passband) >= 10 and len(stopband) >= 10  # the grid resolves both bands
    # relative to the band peak, as the template is stated (|H| within αp of its maximum)
    ref = max(passband)
    assert min(passband) >= ref - tmpl.alpha_p_db - 0.05
    assert max(stopband) <= ref - tmpl.alpha_a_db + 0.5


def test_filter_tab_refuses_a_template_hamming_cannot_reach(panel):
    svc = run(panel, "_run_filter_design", spin_fp=0.15, spin_fa=0.25, spin_ap=0.5, spin_aa=80.0)
    assert svc.of("fir_magnitude_db") == []  # no FIR curve is drawn
    assert panel.plot_filter.mag_db == [] and panel.plot_filter.template_bounds == (0.15, 0.25, 0.5, 80.0)
    body = panel.txt_filter_res.toPlainText()
    assert "Sin diseño FIR" in body and "53 dB" in body and "79.8 dB" in body  # what Hamming reaches vs what is asked


def test_gaussian_reaches_the_gabor_bound(panel):
    svc = run(panel, "_run_fourier_synth_analysis")
    ((a, _k, rep),) = svc.of("gabor_uncertainty")
    assert rep.uncertainty_product == pytest.approx(1 / (4 * math.pi), rel=2e-3)
    # independent: second moments of the sampled window in time and of |DFT|² in frequency
    w = np.asarray(a[0], dtype=float)
    fs = 44100.0
    t = np.arange(len(w)) / fs
    e = w ** 2 / np.sum(w ** 2)
    dt = math.sqrt(np.sum(e * (t - np.sum(e * t)) ** 2))
    W = np.fft.fftshift(np.fft.fft(w, 1 << 16))
    f = np.fft.fftshift(np.fft.fftfreq(1 << 16, 1 / fs))
    s = np.abs(W) ** 2 / np.sum(np.abs(W) ** 2)
    df = math.sqrt(np.sum(s * (f - np.sum(s * f)) ** 2))
    assert dt * df == pytest.approx(1 / (4 * math.pi), rel=2e-3)


@pytest.mark.parametrize("delay,plen", [(35, 16), (0, 4), (120, 64), (200, 128)])
def test_radar_detects_the_delay_set(panel, delay, plen):
    svc = run(panel, "_run_radar_detection", spin_delay=delay, spin_pulse_len=plen)
    ((_a, k, rep),) = svc.of("estimate_radar")
    tx, rx = k["transmitted"], k["received"]
    assert rep.sample_delay == delay
    assert rep.time_delay_seconds == pytest.approx(delay * tx.axis.step)
    assert rep.distance_meters == pytest.approx(3e8 * delay * tx.axis.step / 2, rel=1e-6)
    alpha = max(abs(v) for v in rx.values) / max(abs(v) for v in tx.values)
    assert rep.correlation_peak == pytest.approx(alpha * sum(v * v for v in tx.values), rel=1e-9)
    ((_a, _k, psd),) = svc.of("estimate_psd_welch")
    assert psd.num_segments >= 2


def test_sampling_reference_passes_through_the_samples(panel):
    svc = run(panel, "_run_sampling_analysis")
    ((a, _k, sig),) = svc.of("sample_tones")
    ((b, _k, y),) = svc.of("evaluate_tones")
    tones = a[0]
    t = b[2]
    hits = [(i, round(tc)) for i, tc in enumerate(t) if abs(tc - round(tc)) < 1e-12]
    assert len(hits) >= 5
    for i, n in hits:
        assert y[i] == pytest.approx(sig.values[n], abs=1e-12)
    step = 10.0 ** -panel.spin_fs.decimals()
    f_max = max(tn.freq_hz for tn in tones)
    nyq = 2 * f_max
    assert abs(nyq / step - round(nyq / step)) < 1e-9 and panel.spin_fs.minimum() <= nyq <= panel.spin_fs.maximum()


def test_stochastic_grid_holds_the_mass_and_roc_is_proper(panel):
    svc = run(panel, "_run_stochastic")
    ((a, _k, hist),) = svc.of("histogram_density")
    n = hist.n_in + hist.n_out_of_range + hist.n_nonfinite
    assert hist.n_out_of_range / n <= 1e-3  # P(|x| > 4σ) ≈ 6.3e-5 for a Gaussian
    lo, hi = a[2], a[3]
    xs = np.linspace(lo, hi, 2001)
    var = (hi / 4.0) ** 2
    pdf = np.exp(-xs ** 2 / (2 * var)) / math.sqrt(2 * math.pi * var)
    assert np.trapezoid(pdf, xs) == pytest.approx(math.erf(4 / math.sqrt(2)), abs=1e-6)
    ((ra, _k, roc),) = svc.of("roc_binary")
    pfa = ra[3]
    pd = [p.pd if hasattr(p, "pd") else p[1] for p in roc]
    assert min(pfa) <= 1e-4 * 1.0001 and max(pfa) >= 0.98
    assert all(b >= a - 1e-12 for a, b in zip(pd, pd[1:]))
    assert all(d >= f for d, f in zip(pd, sorted(pfa)))


@pytest.mark.parametrize("cfo", [0.01, -0.03, 0.05, -0.05, 0.0])
def test_cfo_estimator_recovers_the_injected_offset(panel, cfo):
    svc = run(panel, "_run_sync_sensors", spin_sync_cfo=cfo)
    ((a, _k, est),) = svc.of("estimate_cfo_kay")
    assert est == pytest.approx(cfo, abs=1e-3)
    tone = np.asarray(a[0])
    peak = np.fft.fftfreq(1 << 16)[np.argmax(np.abs(np.fft.fft(tone, 1 << 16)))]
    assert peak == pytest.approx(cfo, abs=1e-4)  # independent: DFT peak of the stimulus


def test_beamformer_keeps_the_tone(panel):
    svc = run(panel, "_run_sync_sensors")
    ((a, _k, sig),) = svc.of("sample_tones")
    ((b, _k, y),) = svc.of("delay_and_sum_beamform")
    fs = 1.0 / b[4]
    assert fs == pytest.approx(8000.0)
    y = np.asarray(y)
    f = np.fft.rfftfreq(1 << 14, 1 / fs)[np.argmax(np.abs(np.fft.rfft(y, 1 << 14)))]
    assert f == pytest.approx(440.0, abs=fs / (1 << 14) + 1e-9)
    x = np.asarray(sig.values)
    tail = slice(64, None)  # past the array fill-in
    c = np.dot(x[tail], y[tail]) / math.sqrt(np.dot(x[tail], x[tail]) * np.dot(y[tail], y[tail]))
    assert c > 0.95  # steered to the true angle: the output is the tone


def test_test_image_shows_energy_compaction(panel):
    svc = run(panel, "_run_transforms")
    ((a, _k, comp),) = svc.of("compress_image_grayscale")
    img = np.asarray(a[0], dtype=float)
    assert img.min() >= 0 and img.max() <= 255 and len(np.unique(img)) > 2
    rec = np.asarray(comp.reconstructed, dtype=float)
    mse = float(np.mean((img - rec) ** 2))
    assert comp.mse == pytest.approx(mse, rel=1e-9)
    assert 10 * math.log10(255 ** 2 / mse) == pytest.approx(comp.psnr_db, rel=1e-9)
    assert comp.psnr_db > 30 and comp.compression_ratio > 4 and comp.nonzero_fraction < 0.25


def test_ebn0_grid_shows_the_waterfall(panel):
    from scipy.special import erfc

    svc = run(panel, "_run_trs_constellation")
    curves = {a[0].name: (a[1], out) for a, _k, out in svc.of("trs_ber_curve")}
    grid, ber = curves["BPSK"]
    ref = [0.5 * erfc(math.sqrt(10 ** (g / 10))) for g in grid]  # BPSK: Q(√(2Eb/N0))
    assert ber == pytest.approx(ref, rel=1e-6)
    assert ber[0] > 1e-1 and ber[-1] < 1e-9  # from near chance to deep in the waterfall
    for _name, (_g, b) in curves.items():
        assert all(y < x for x, y in zip(b, b[1:]))


def test_stub_sweep_shows_the_match(panel):
    svc = run(panel, "_run_trs_stub_sweep")
    ((_a, k, sweep),) = svc.of("trs_rf_simulate_stub_network")
    fr = list(sweep.frequencies_hz)
    g = [abs(s.s11) for s in sweep.s_matrices]
    f0 = (k["f_start_hz"] + k["f_stop_hz"]) / 2
    i0 = min(range(len(fr)), key=lambda i: abs(fr[i] - f0))
    assert g[i0] < 1e-9 and min(range(len(g)), key=g.__getitem__) == i0  # matched at f, best there
    assert g[0] > 0.3 and g[-1] > 0.3  # the edges of the sweep show the mismatch
    # independent: shunt short stub at distance d from Z_L, at the design frequency
    sol, zl, z0 = k["solution"], k["z_load"], k["z0"]
    beta_d = 2 * math.pi * sol.distance_lambda
    beta_l = 2 * math.pi * sol.stub_length_lambda
    zin = z0 * (zl + 1j * z0 * math.tan(beta_d)) / (z0 + 1j * zl * math.tan(beta_d))
    y = 1 / zin + 1 / (1j * z0 * math.tan(beta_l))
    assert abs((1 / y - z0) / (1 / y + z0)) < 1e-9


def test_wiener_contours_and_lms_descend_to_the_optimum(panel):
    svc = run(panel, "_run_wiener")
    ((_a, _k, wien),) = svc.of("design_wiener")
    assert wien.mmse_empirical < 0.25  # below the raw observation's noise power σ² = 0.25
    ((_a, _k, (R, p, rdd)),) = svc.of("sample_mse_statistics")
    R, p = np.asarray(R, dtype=float), np.asarray(p, dtype=float)

    def J(w):
        w = np.asarray(w, dtype=float)
        return rdd - 2 * p @ w + w @ R @ w
    surfaces = [out for _a, _k, out in svc.of("error_surface") if out.contours]
    (surf,) = surfaces
    w_opt = np.linalg.solve(R, p)
    assert np.allclose(surf.w_opt, w_opt) and J(w_opt) == pytest.approx(surf.j_min, rel=1e-9)
    for c in surf.contours:
        assert c.level > surf.j_min
        pts = np.asarray(c.points)
        assert all(J(q) == pytest.approx(c.level, rel=1e-6) for q in pts)
        ang = np.unwrap(np.arctan2(pts[:, 1] - w_opt[1], pts[:, 0] - w_opt[0]))
        assert abs(ang[-1] - ang[0]) > 1.9 * math.pi  # the contour goes round w_opt
    ((_a, _k, traj),) = svc.of("adaptive_lms_trajectory")
    js = [J(w) for w in traj.weight_snapshots]
    assert js[-1] < min(c.level for c in surf.contours)  # ends inside the innermost contour
    assert js[-1] < js[0]


# --- Observation A (radar Welch 20.8 %), closed with evidence -----------------
# The engine reports |∫S df - mean(x²)| / mean(x²). The tests below show the
# gap is the definition of the Welch estimate, not an engine error:
#  1. the engine PSD equals scipy.signal.welch with the same window, segment,
#     hop and FFT size (independent implementation);
#  2. ∫S df equals, exactly, the average over segments of Σ w²x² / Σ w²
#     (window-weighted segment power; Parseval, minus the trapezoid's half
#     end bins), so the 20.8 % is that weighted power vs the plain mean;
#  3. on a stationary stimulus (long white noise) the same estimator agrees
#     with the time power within a few percent.
def _scipy_welch(x, fs, seg, res):
    from scipy.signal import welch
    from academic_core.domain.signals.windows import WindowKind, get_window_samples
    w = np.asarray(get_window_samples(kind=WindowKind.HANN, L=seg, symmetric=True))
    hop = max(1, int(round(seg * 0.5)))
    n_fft = len(res.freqs_hz) * 2 - 2
    f, p = welch(x, fs=fs, window=w, nperseg=seg, noverlap=seg - hop, nfft=n_fft,
                 detrend=False, return_onesided=True, scaling="density")
    return w, hop, n_fft, f, p


def _weighted_segment_power(x, w, hop):
    seg = len(w)
    starts = range(0, len(x) - seg + 1, hop)
    return float(np.mean([np.sum((w * x[s:s + seg]) ** 2) / np.sum(w ** 2) for s in starts]))


@pytest.mark.parametrize("delay,plen", [(35, 16), (0, 4), (120, 64), (200, 128)])
def test_radar_welch_gap_is_the_window_weighting_not_an_engine_error(panel, delay, plen):
    svc = run(panel, "_run_radar_detection", spin_delay=delay, spin_pulse_len=plen)
    ((a, k, psd),) = svc.of("estimate_psd_welch")
    x = np.asarray(a[0].values, dtype=float)
    seg = k.get("segment_length", psd.segment_length)
    w, hop, n_fft, f, p = _scipy_welch(x, psd.fm_hz, seg, psd)
    assert np.allclose(psd.freqs_hz, f, rtol=1e-12)
    assert np.allclose(psd.psd_v2_per_hz, p, rtol=1e-9, atol=1e-15 * max(p))
    df = psd.fm_hz / n_fft
    rect = float(np.sum(p) * df)
    # Parseval: every bin whole (2026-12-24; the trapezoid halved DC and Nyquist, which are not doubled)
    # and the sum is the window-weighted segment power.
    assert psd.integrated_power == pytest.approx(rect, rel=1e-9)
    assert rect == pytest.approx(_weighted_segment_power(x, w, hop), rel=1e-9)
    assert psd.time_domain_power == pytest.approx(float(np.mean(x ** 2)), rel=1e-12)


@pytest.mark.parametrize("seed", range(4))
def test_welch_matches_time_power_on_a_stationary_stimulus(seed):
    from academic_core.application.signals_service import SignalsService
    from academic_core.domain.signals.model import Axis, Signal, SignalKind
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(1 << 15)
    sig = Signal(kind=SignalKind.DIGITAL, axis=Axis(origin=0.0, step=1e-3, count=len(x), unit="s"),
                 values=tuple(float(v) for v in x), fm=1000.0)
    res = SignalsService().estimate_psd_welch(sig, segment_length=32)
    assert res.num_segments > 1000
    assert res.power_discrepancy_percent < 5.0

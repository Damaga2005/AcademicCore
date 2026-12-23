"""Exact returned values of small accessors, serialisers and report texts (found by return perturbation)."""

import dataclasses
import hashlib
import json
import sys
import types
from decimal import Decimal as D

import numpy as np
import pytest

from academic_core.domain.signals.dsp import dft, report, sampling, sequences, ztrans


def test_dsp_sampling_and_bins():
    assert sampling.alias_of(D(1300), D(1000)) == D(300)
    assert sampling.alias_of(D(800), D(1000)) == D(200)
    assert sampling.sample_times(D("0.5"), 3) == (D(0), D("0.5"), D("1.0"))
    seq = sampling.to_sequence_uniform(((D(0), D("0.5")), (D(3), D(4))), D("0.5"))
    assert seq.values == (D(3), D(4)) and seq.period == D("0.5")
    assert dft.frequency_bins(D(1000), 4) == (D(0), D(250), D(500), D(750))


def test_dsp_serialised_forms():
    h = ztrans.make_hz((D(1), D("0.5")), (D(1), D("-0.25")))
    assert h.num_w == (D(1), D("0.5")) and h.den_w == (D(1), D("-0.25"))
    assert h.to_dict() == {"num_w": ["1", "0.5"], "den_w": ["1", "-0.25"], "roc_radius": ""}
    seq = sequences.Sequence.create((D(1), D("2.5")), D("0.1"))
    assert seq.to_dict() == {"length": 2, "period_s": "0.1", "values": ["1", "2.5"]}
    doc = report.DspDocument(kind="probe", payload=(("a", D("1.5")),))
    text = report.dumps(doc)
    assert json.loads(text)["kind"] == "probe"
    assert doc.digest() == report.DspDocument(kind="probe", payload=(("a", D("1.5")),)).digest()
    other = report.DspDocument(kind="probe", payload=(("a", D("1.6")),))
    assert doc.digest() != other.digest() and len(doc.digest()) == 64 and int(doc.digest(), 16) >= 0


def test_digest_is_the_sha256_of_the_canonical_encoding():
    from academic_core.domain.signals import experiment_record as er

    value = {"b": [1, 2], "a": 1}
    text = json.dumps(er.encode(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert er.data_digest(value) == hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_result_accessors():
    from academic_core.domain.signals.backend import BackendAdapter
    from academic_core.domain.signals.fir_design import FilterType, FIRDesignResult
    from academic_core.domain.signals.fir_parks_mcclellan import ParksMcClellanResult
    from academic_core.domain.signals.model import Axis

    r = FIRDesignResult(b_coefficients=[1.0, 2.0, 1.0], order_M=2, length_L=3, is_linear_phase=True,
                        is_causal=True, group_delay_samples=1.0, filter_type=FilterType.LOWPASS)
    assert r.h == [1.0, 2.0, 1.0] and r.M == 2
    pm = ParksMcClellanResult(**{f.name: ([0.25, 0.5] if f.name == "b_coefficients" else 0)
                                 for f in dataclasses.fields(ParksMcClellanResult)})
    assert pm.h == [0.25, 0.5]
    assert Axis(origin=-2.0, step=0.5, count=3, unit="s").start == -2.0
    assert BackendAdapter().abs([3 + 4j, -2.0]) == pytest.approx([5.0, 2.0])


def test_ber_curve_is_one_value_per_point():
    from academic_core.domain.signals.trs_digital import ModulationKind, compute_ber, compute_ber_curve

    got = compute_ber_curve(ModulationKind.BPSK, [0.0, 4.0, 8.0])
    assert got == [compute_ber(ModulationKind.BPSK, v) for v in (0.0, 4.0, 8.0)]
    assert got[0] == pytest.approx(0.078649603525143, rel=1e-12)


def test_playback_stop_purges(monkeypatch):
    from academic_core.domain.signals.audio_playback import AudioPlaybackService

    calls = []
    fake = types.SimpleNamespace(PlaySound=lambda *a: calls.append(a), SND_PURGE=64)
    monkeypatch.setitem(sys.modules, "winsound", fake)
    monkeypatch.setattr(AudioPlaybackService, "_is_playing", True)
    AudioPlaybackService.stop()
    assert calls == [(None, 64)] and AudioPlaybackService._is_playing is False


def test_yule_walker_solves_the_normal_equations():
    from academic_core.domain.signals.parameter_estimation import estimate_ar_yule_walker

    x = np.random.default_rng(3).normal(size=64)
    res = estimate_ar_yule_walker(list(x), 2)
    xc = x - x.mean()
    r = [float(xc[k:] @ xc[:64 - k]) / 64 for k in range(3)]
    a = np.linalg.solve([[r[0], r[1]], [r[1], r[0]]], [r[1], r[2]])
    got = np.array(res.predictor_coeffs, dtype=float)[-2:]
    assert np.allclose(got, a) or np.allclose(got, -a)
    assert res.residual_variance == pytest.approx(r[0] - a @ r[1:])


def test_report_texts():
    from academic_core.domain.signals import audio_wav_io as wav
    from academic_core.domain.signals import biquad_sos as bq
    from academic_core.domain.signals import measurement_uncertainty as mu
    from academic_core.domain.signals import sampling as smp

    w = wav.WavEncodeReport(sample_rate=8000, n_samples=10, bits=16, channels=1, normalized=True, gain=0.5,
                            peak_in=2.0, clipped_samples=3, quantization_step=2 ** -15)
    assert w.summary() == "8000 Hz, 10 muestras, PCM 16 bits mono; ganancia aplicada ×0.5; muestras recortadas: 3"
    casc = bq.BiquadCascade(sections=[bq.BiquadSection(b0=1.0, b1=2.0, b2=3.0, a1=-0.5, a2=0.25)], gain=0.125)
    text = bq.CodeGenerator.generate_matlab(casc)
    assert "1.00000000e+00 2.00000000e+00 3.00000000e+00 1.0 -5.00000000e-01 2.50000000e-01;" in text
    assert "G = 1.25000000e-01;" in text
    assert text.endswith("title('Group Delay');\n")

    values = {"quantity": "media", "method": "t", "estimate": 1.5, "standard_error": 0.25, "ci_low": 1.0,
              "ci_high": 2.0, "confidence": 0.95, "n": 9}
    u = mu.UncertaintyBudget(**{f.name: values.get(f.name) for f in dataclasses.fields(mu.UncertaintyBudget)})
    assert u.summary() == "media = 1.5 (ruido/aleatorio: ET 0.25, IC95% [1, 2], n=9, t)"
    res = mu.ResidualBudget(n=10, n_params=2, noise_sigma=0.5, rms_residual=0.4, mean_residual=0.0, chi2=6.4,
                            dof=8, p_value=0.6, confidence=0.95, discrepancy_resolved=False)
    assert res.summary() == ("residuo RMS 0.4 frente a ruido σ=0.5; χ²=6.4 con 8 g.l., p=0.6: "
                             "residuo compatible con el ruido")
    crit = smp.SamplingVerdict(True, 100.0, 100.0, 50.0, False, [], critical_tones=(50.0,))
    assert crit.critical_warning.startswith("muestreo crítico") and crit.critical_warning.endswith("(use f_m > 2·f)")
    assert smp.SamplingVerdict(True, 90.0, 100.0, 45.0, False, []).critical_warning is None

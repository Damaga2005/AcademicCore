"""Experiment records, exact reproduction and acquisition (SIG-GAP-05, 2026-12-20).

Evidence:
* every public seeded function of ``academic_core.domain.signals`` (the 22 the
  Monte Carlo inventory discovers by AST) is run twice with the same seed and
  gives a bit-identical result digest; with a different seed the result changes
  where the seed is used (stated per function);
* the 20 whose parameters are data are run through :func:`run_recorded`, the
  record is serialised to JSON, parsed back and :func:`replay` reproduces the
  output digest; the 2 that take a user callable are refused by the recorder
  (fail-closed: a lambda cannot be rebuilt from a file);
* tampering with the output digest, the parameters, the engine version or the
  code digest is detected; non-engine names are refused;
* exact encoding (float.hex): -0.0, NaN, ±inf, subnormals, complex, enums that
  are also str, nested tuples/dicts/dataclasses;
* :class:`AcquisitionInfo` rejects inconsistent duration/quantization.

Not proven: replay compares digests on this interpreter and platform; whether
another CPU/libm produces the same floating-point bits is not tested (a
different result there would be reported as not reproduced, never hidden).
"""
from __future__ import annotations

import dataclasses
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from academic_core.domain.signals import experiment_record as er
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.experiment_record import (
    ENGINE_VERSION,
    AcquisitionInfo,
    ExperimentRecord,
    acquisition_for_signal,
    data_digest,
    decode,
    encode,
    make_acquisition,
    replay,
    run_recorded,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import signals_monte_carlo_inventory as mc_inv  # noqa: E402


def _resolve(name):
    import importlib

    mod, _, qual = name.partition(".")
    obj = importlib.import_module("academic_core.domain.signals." + mod)
    for p in qual.split("."):
        obj = getattr(obj, p)
    return obj


def _impairments():
    from academic_core.domain.signals.channel_impairments import ChannelImpairments

    return ChannelImpairments(eb_n0_db=6.0, phase_jitter_deg=2.0)


# name -> (kwargs builder, seed changes the result?, recordable?)
SPECS = {
    "audio_dither.AudioDitherQuantizer.quantize": (
        lambda: dict(samples=[0.1 * math.sin(0.3 * k) for k in range(64)], bits=4,
                     dither_kind=_resolve("audio_dither.DitherKind").TPDF), True, True),
    "audio_synthesis.AudioSynthesizer.generate_white_noise": (
        lambda: dict(duration_s=0.01, sample_rate=8000), True, True),
    "audio_synthesis.AudioSynthesizer.generate_pink_noise": (
        lambda: dict(duration_s=0.01, sample_rate=8000), True, True),
    "channel_impairments.apply_channel_impairments": (
        lambda: dict(tx_iq=[(0.7071, 0.7071), (-0.7071, 0.7071)] * 8, impairments=_impairments()), True, True),
    "dtmf_sequences.DTMFSequenceDialer.dial_sequence": (
        lambda: dict(sequence="15", tone_duration_ms=20.0, pause_duration_ms=10.0, snr_db=10.0), True, True),
    "exercise_generator.generate_exercise": (lambda: dict(family=_resolve("exercise_generator._FAMILY_IDS")[0]), True, True),
    "eye_pattern.eye": (lambda: dict(count=2, alpha=0.35, noise=0.2, traces=10), True, True),
    "pulse_compression.hits": (
        lambda: dict(s=np.ones(8), delay=20, room=60, sigma=1.5, near=2, runs=200), True, True),
    "ldpc_codes.construct_ldpc_code": (lambda: dict(n=12, dv=3), True, True),
    "lti.verify_discrete_system_properties": (lambda: dict(system_fn=_resolve("discrete_transforms.dct_ii"), test_len=8), True, True),
    "lti.verify_continuous_system_properties": (
        lambda: dict(system=lambda x: (lambda t: x(t) ** 2), trials=2), True, False),
    "mimo_communications.generate_rayleigh_channel": (lambda: dict(n_rx=2, n_tx=2), True, True),
    "mimo_communications.simulate_diversity_ber": (
        lambda: dict(scheme="mrc2", snr_db=4.0, n_symbols=200), True, True),
    "monte_carlo_ber.simulate_monte_carlo_ber": (
        lambda: dict(kind_str="QPSK", impairments=_impairments(), num_symbols=300), True, True),
    "ofdm_modulation.simulate_ofdm_ber": (
        lambda: dict(n_sub=16, cp_len=4, snr_db=4.0, n_symbols=4), True, True),
    "parameter_estimation.estimator_mc": (
        lambda: dict(estimator=lambda s: float(s % 7), true_value=3.0, n_trials=20), True, False),
    "parameter_estimation.amplitude_estimation_mc": (
        lambda: dict(template=[1.0, -1.0, 0.5], amplitude=1.0, sigma=0.5, n_trials=30), True, True),
    "signal_detection.simulate_detection_mc": (
        lambda: dict(signals=[[1.0, 1.0], [-1.0, -1.0]], sigma=1.0, n_trials_per_hypothesis=100), True, True),
    "stochastic_processes.generate_ar1_process": (lambda: dict(a=0.5, sigma=1.0, n_samples=50), True, True),
    "stochastic_processes.generate_ma_process": (lambda: dict(b=[1.0, 0.5], sigma=1.0, n_samples=50), True, True),
    "stochastic_processes.generate_arma_process": (
        lambda: dict(a=[0.5], b=[1.0, 0.3], sigma=1.0, n_samples=50), True, True),
    "stochastic_processes.ergodicity_report": (
        lambda: dict(a=0.5, sigma=1.0, n_samples=64, n_realizations=8), True, True),
    "stochastic_processes.stochastic_scene_ar1": (
        lambda: dict(a=0.5, sigma=1.0, n_samples=256, max_lag=4), True, True),
    "trs_digital.simulate_noisy_constellation": (
        lambda: dict(kind=_resolve("trs_digital.ModulationKind").QPSK, eb_n0_db=6.0, num_symbols=40), True, True),
    "turbo_codes.turbo_interleaver": (lambda: dict(n=32), True, True),
}

# the seed reaches every result: even the property verifiers report the residues of
# their random probes, so a different seed gives a different (equally valid) report
SEED_INSENSITIVE_RESULT: dict = {}


def test_specs_cover_every_seeded_function():
    """The spec table is exactly the AST inventory (no seeded function left out)."""
    assert sorted(SPECS) == sorted(mc_inv.descubrir())
    assert len(SPECS) == 25


@pytest.mark.parametrize("name", sorted(SPECS))
def test_same_seed_bit_identical_different_seed_differs(name):
    func = _resolve(name)
    build, _, _ = SPECS[name]
    a = func(**build(), seed=7)
    b = func(**build(), seed=7)
    assert data_digest(a) == data_digest(b)
    # a short run can coincide for two seeds by chance (simulate_diversity_ber gives 23/400
    # errors for both 7 and 8), so the claim is "some other seed changes the result"
    others = {data_digest(func(**build(), seed=s)) for s in (8, 9, 10)}
    if name in SEED_INSENSITIVE_RESULT:
        assert others == {data_digest(a)}
    else:
        assert others - {data_digest(a)}, name


@pytest.mark.parametrize("name", sorted(n for n, s in SPECS.items() if s[2]))
def test_record_json_replay_reproduces(name):
    func = _resolve(name)
    build, _, _ = SPECS[name]
    result, rec = run_recorded(func, **build(), seed=11)
    assert rec.seed == 11 and rec.engine_version == ENGINE_VERSION
    assert rec.output_digest == data_digest(result)
    back = ExperimentRecord.from_json(rec.to_json())
    assert back == rec
    rep = replay(back)
    assert rep.reproduced and rep.input_digest_matches and rep.engine_version_matches and rep.code_matches
    assert rep.reasons == ()
    assert data_digest(rep.result) == data_digest(result)


@pytest.mark.parametrize("name", sorted(n for n, s in SPECS.items() if not s[2]))
def test_user_callables_are_refused_by_the_recorder(name):
    func = _resolve(name)
    build, _, _ = SPECS[name]
    with pytest.raises(SignalsError):
        run_recorded(func, **build(), seed=3)


def test_default_seed_is_recorded_and_missing_seed_is_refused():
    gen = _resolve("audio_synthesis.AudioSynthesizer.generate_white_noise")
    _, rec = run_recorded(gen, duration_s=0.001, sample_rate=8000)
    assert rec.seed == 42  # the signature default, written into the record
    ar1 = _resolve("stochastic_processes.generate_ar1_process")
    with pytest.raises(SignalsError):  # seed=None would not be reproducible
        run_recorded(_resolve("trs_digital.simulate_noisy_constellation"),
                     kind=_resolve("trs_digital.ModulationKind").QPSK, eb_n0_db=3.0, seed=None)
    with pytest.raises(SignalsError):
        run_recorded(ar1, a=0.5, sigma=1.0, n_samples=4, seed=True)


def _rec():
    return run_recorded(_resolve("stochastic_processes.generate_ar1_process"), a=0.5, sigma=1.0, n_samples=20, seed=5)[1]


def test_tampered_output_digest_is_not_reproduced():
    rec = dataclasses.replace(_rec(), output_digest="0" * 64)
    rep = replay(rec)
    assert not rep.reproduced and any("salida" in r for r in rep.reasons)


def test_tampered_parameters_are_detected():
    rec = _rec()
    params = dict(rec.parameters, seed=6)
    rep = replay(dataclasses.replace(rec, parameters=params))
    assert not rep.reproduced and not rep.input_digest_matches


def test_other_engine_version_and_code_are_reported():
    rec = dataclasses.replace(_rec(), engine_version="academic_core 0.9.0", code_digest="f" * 64)
    rep = replay(rec)
    assert rep.reproduced  # the bits agree ...
    assert not rep.engine_version_matches and not rep.code_matches  # ... and the drift is reported
    assert len(rep.reasons) == 2


@pytest.mark.parametrize("ref", ["os:system", "builtins:eval", "academic_core.domain.signals.experiment_record:_canonical_json",
                                 "academic_core.ui.signals_lab:SignalsLabPanel", "academic_core.domain.signals"])
def test_only_public_engine_names_resolve(ref):
    rec = dataclasses.replace(_rec(), function=ref)
    with pytest.raises(SignalsError):
        replay(rec)


def test_decode_refuses_foreign_dataclasses_and_enums():
    with pytest.raises(SignalsError):
        decode({"__dataclass__": "pathlib:PurePath", "fields": {}})
    with pytest.raises(SignalsError):
        decode({"__enum__": "enum:Enum", "value": 1})
    with pytest.raises(SignalsError):  # an engine name that is not a dataclass
        decode({"__dataclass__": "academic_core.domain.signals.errors:SignalsStatus", "fields": {}})
    with pytest.raises(SignalsError):
        run_recorded(lambda: 1)
    with pytest.raises(SignalsError):
        encode(object())
    with pytest.raises(SignalsError):
        encode({1: 2})


def test_unknown_schema_is_rejected():
    body = json.loads(_rec().to_json())
    body["schema"] = "other/2"
    with pytest.raises(SignalsError):
        ExperimentRecord.from_json(json.dumps(body))


def test_exact_encoding_round_trip():
    DK = _resolve("audio_dither.DitherKind")
    value = {"a": (-0.0, 0.0, 5e-324, float("inf"), -float("inf"), 0.1, 1 + 2j, -0.0j),
             "b": [DK.TPDF, (1, (2, "x")), None, True], "c": _impairments()}
    back = decode(json.loads(json.dumps(encode(value))))
    assert back["b"][0] is DK.TPDF  # a str-valued enum stays an enum
    assert back["c"] == value["c"]
    assert math.copysign(1.0, back["a"][0]) == -1.0
    assert back["a"][2] == 5e-324 and back["a"][6] == 1 + 2j
    assert data_digest(back) == data_digest(value)
    nan = decode(encode(float("nan")))
    assert math.isnan(nan)
    assert data_digest(-0.0) != data_digest(0.0)  # bit-exact: the sign of zero counts
    assert data_digest((1.0,)) != data_digest([1.0])  # tuple vs list
    assert data_digest(0.1) != data_digest(0.1 + 2 ** -56)


def test_numpy_values_digest_like_lists():
    np = pytest.importorskip("numpy")
    assert data_digest(np.array([1.0, 2.5])) == data_digest([1.0, 2.5])


def test_record_carries_acquisition_and_uncertainty():
    from academic_core.domain.signals.measurement_uncertainty import budget_from_counts

    acq = make_acquisition(8000, 160, "simulación", quantization_bits=12, full_scale=1.0,
                           instrument={"ADC": "ideal"}, calibration={"ganancia": "1.0"})
    result, rec = run_recorded(_resolve("audio_synthesis.AudioSynthesizer.generate_white_noise"),
                               acquisition=acq, duration_s=0.02, sample_rate=8000, seed=1)
    rec = er.with_uncertainty(rec, budget_from_counts(3, 100, model_value=0.05))
    back = ExperimentRecord.from_json(rec.to_json())
    assert back.acquisition == acq and back.uncertainty == rec.uncertainty
    assert back.acquisition.duration_s == 0.02 and len(result) == 160


# ---------------------------------------------------------------------------
# Acquisition
# ---------------------------------------------------------------------------

def test_acquisition_derives_duration_and_step():
    a = make_acquisition(44100, 44100, "ADC", quantization_bits=16, full_scale=1.0)
    assert a.duration_s == 1.0 and a.quantization_step == 2.0 / 65536
    assert make_acquisition(1000, 0, "x").duration_s == 0.0


@pytest.mark.parametrize("kwargs", [
    dict(sample_rate_hz=0.0, n_samples=1, duration_s=0.0, source="x"),
    dict(sample_rate_hz=float("nan"), n_samples=1, duration_s=0.0, source="x"),
    dict(sample_rate_hz=True, n_samples=1, duration_s=1.0, source="x"),
    dict(sample_rate_hz=10.0, n_samples=-1, duration_s=-0.1, source="x"),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.5, source="x"),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source=" "),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source="x", channels=0),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source="x", quantization_bits=8),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source="x", quantization_bits=8,
         full_scale=1.0, quantization_step=0.01),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source="x", quantization_bits=0,
         full_scale=1.0, quantization_step=2.0),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source="x", quantization_step=0.1),
    dict(sample_rate_hz=10.0, n_samples=10, duration_s=1.0, source="x", instrument=(("a", 1),)),
])
def test_inconsistent_acquisition_is_rejected(kwargs):
    with pytest.raises(SignalsError):
        AcquisitionInfo(**kwargs)


def test_acquisition_for_signal_uses_fm_or_axis_seconds():
    from academic_core.domain.signals.model import Axis, Signal, SignalKind

    s = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1 / 500, 25), values=(0.0,) * 25, fm=500.0)
    a = acquisition_for_signal(s, instrument={"generador": "motor"})
    assert (a.sample_rate_hz, a.n_samples, a.duration_s) == (500.0, 25, 0.05)
    s2 = Signal(kind=SignalKind.ANALOG_MODEL, axis=Axis(0, 0.25, 4, unit="s"), values=(1.0,) * 4)
    assert acquisition_for_signal(s2).sample_rate_hz == 4.0
    s3 = Signal(kind=SignalKind.DIGITAL, axis=Axis(0, 1, 4, unit="n"), values=(1.0,) * 4)
    with pytest.raises(SignalsError):
        acquisition_for_signal(s3)


def test_record_result_is_checked_not_trusted():
    from academic_core.application.signals_service import SignalsService

    gen = _resolve("stochastic_processes.generate_ar1_process")
    real = gen(a=0.3, sigma=1.0, n_samples=10, seed=2)
    ok = SignalsService.experiment_record("stochastic_processes.generate_ar1_process", real,
                                          a=0.3, sigma=1.0, n_samples=10, seed=2)
    assert replay(ok).reproduced
    fake = er.record_result(gen, [0.0] * 10, a=0.3, sigma=1.0, n_samples=10, seed=2)
    rep = replay(fake)
    assert not rep.reproduced and rep.input_digest_matches  # a wrong claimed result is caught
    with pytest.raises(SignalsError):
        SignalsService.experiment_record("os.system", None)
    with pytest.raises(SignalsError):
        er.resolve_engine_name("lti._private_helper")
    with pytest.raises(SignalsError):
        er.resolve_engine_name("lti.no_such_function")


def test_tab_seeded_single_call_plots_carry_a_replayable_record():
    """Wiener output, OFDM waveform and DAS output: the stimulus seeded by the tab is stored
    in the record itself, so replay does not depend on the tab (2026-12-22)."""
    from PySide6.QtWidgets import QApplication

    from academic_core.ui.plot_data_tables import widget_record
    from academic_core.ui.signals_lab import SignalsLabPanel

    app = QApplication.instance() or QApplication([])
    assert app
    panel = SignalsLabPanel()   # runs the primary action of every tab on construction
    for name in ("plot_wiener", "plot_ofdm", "plot_ofdm_iq", "plot_sync"):
        record = widget_record(getattr(panel, name))
        assert record is not None, name
        again = replay(type(record).from_json(record.to_json()))
        assert again.reproduced, (name, again.reasons)
    panel.deleteLater()


def test_the_saved_record_has_one_stable_layout():
    # Records are kept as files and inside CSV headers: the same record must give the same text.
    text = dataclasses.replace(_rec(), note="señal").to_json()
    assert text == json.dumps(json.loads(text), sort_keys=True, ensure_ascii=False, indent=1)

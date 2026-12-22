"""Funciones que ningún test ejecutaba (cobertura medida el 2026-12-22), contrastadas con numpy/scipy o a mano."""

import cmath
import json
import math
from decimal import Decimal

import pytest

np = pytest.importorskip("numpy")
signal = pytest.importorskip("scipy.signal")

from academic_core.domain.circuits.math import DecimalComplex
from academic_core.domain.signals.backend import BackendAdapter
from academic_core.domain.signals.dsp import dft as DFT
from academic_core.domain.signals.dsp import report as REPORT
from academic_core.domain.signals.dsp import sampling as SAMPLING
from academic_core.domain.signals.dsp import ztrans as Z
from academic_core.domain.signals.dsp.sequences import sample_signal as dsp_sample
from academic_core.domain.signals.library import sample_signal, unit_step_t
from academic_core.domain.signals.lti import EchoFIR

D = Decimal


def c(values):
    return [complex(float(v.re), float(v.im)) for v in values]


@pytest.mark.parametrize("use_numpy", [True, False])
def test_backend_zeros_and_ones(monkeypatch, use_numpy):
    backend = BackendAdapter()
    if not use_numpy:
        monkeypatch.setattr(type(backend), "has_numpy", False, raising=False)
        monkeypatch.setattr(backend, "has_numpy", False, raising=False)
    for dtype in (float, complex):
        assert list(backend.zeros(3, dtype)) == [0, 0, 0] and type(backend.zeros(3, dtype)[0] + 0).__name__ != "int"
        assert list(backend.ones(3, dtype)) == [1, 1, 1]
        assert isinstance(complex(backend.zeros(1, dtype)[0]), complex)
    assert isinstance(backend.zeros(2, complex)[0], (complex, np.complexfloating))
    assert isinstance(backend.ones(2, float)[0], (float, np.floating))


@pytest.mark.parametrize("n", [1, 2, 8, 16])
def test_decimal_fft_against_numpy(n):
    x = [(3 * k * k + 1) % 11 - 5 for k in range(n)]
    assert c(DFT.fft(x)) == pytest.approx(list(np.fft.fft(x)), abs=1e-10)


def test_nyquist_bin():
    assert DFT.nyquist_index(8) == 4 and DFT.nyquist_index(2) == 1
    assert DFT.nyquist_index(7) is None and DFT.nyquist_index(1) is None


def test_nyquist_rate_frequency_and_verdict():
    assert SAMPLING.nyquist_rate(D(300)) == 600 and SAMPLING.nyquist_frequency(D(1000)) == 500
    assert [SAMPLING.nyquist_verdict(D(f), D(1000)) for f in (499, 500, 501)] == ["CLEAN", "MARGINAL", "ALIASED"]


def test_sinc_reconstruction_against_numpy():
    seq = dsp_sample("sine", {"amplitude": D(1), "freq_hz": D("0.1")}, D(1), 40)
    values = np.array([float(v) for v in seq.values])
    t = 13.25
    for lobes, window in ((64, range(40)), (4, range(9, 18))):
        report = SAMPLING.reconstruct(seq, D("13.25"), lobes=lobes)
        ref = sum(values[n] * np.sinc(t - n) for n in window)
        assert float(report.value) == pytest.approx(ref, abs=1e-9)
        assert report.lobes_used == len(window) and report.truncated == (lobes == 4)
    node = SAMPLING.reconstruct(seq, D(7))
    assert node.node_exact and float(node.value) == pytest.approx(values[7])
    assert float(SAMPLING.reconstruct(seq, D("13.25"), lobes=1).value) == pytest.approx(
        sum(values[n] * np.sinc(t - n) for n in range(12, 15)), abs=1e-9)


def _loop():
    return Z.TransferFunctionZ(num_w=(D(0), D("0.5")), den_w=(D(1), D("-0.5"), D("0.06")), roc_radius=None)


def test_sensitivity_and_complementary_of_a_loop():
    w = np.linspace(0.1, 3.0, 7)
    loop = _loop()

    def resp(h):
        return signal.freqz([float(v) for v in h.num_w], [float(v) for v in h.den_w], worN=w)[1]

    ref = resp(loop)
    assert resp(Z.sensitivity_z(loop)) == pytest.approx(1 / (1 + ref))
    assert resp(Z.complementary_z(loop)) == pytest.approx(ref / (1 + ref))
    assert loop.order == 2


def test_z_pairs_match_their_sequences():
    a = 0.5
    n = np.arange(60)
    cases = {"delta": (n == 0).astype(float), "step": np.ones(60), "geometric": a ** n, "ramp": n * a ** n}
    for name, sequence in cases.items():
        h = Z.z_pair(name, {"a": D("0.5")})
        got = signal.lfilter([float(v) for v in h.num_w], [float(v) for v in h.den_w], (n == 0).astype(float))
        assert got == pytest.approx(sequence, abs=1e-9), name
    with pytest.raises(Exception):
        Z.z_pair("cosh")


def test_document_round_trip_and_verdicts():
    doc = REPORT.DspDocument.create("spectrum", {"b": 2, "a": [1, "x"]}, {"z": 1, "y": "k"})
    other = REPORT.DspDocument.create("spectrum", {"b": 3, "a": [1, "x"]}, {"z": 1, "y": "k"})
    assert [k for k, _ in doc.payload] == ["a", "b"] and doc.provenance == (("y", "k"), ("z", "1"))
    text = json.dumps(doc.to_dict())
    assert REPORT.loads(text).digest() == doc.digest()
    assert REPORT.replay(text) == REPORT.EQUIVALENT
    assert REPORT.compare(text, text) == REPORT.EQUIVALENT
    assert REPORT.compare(doc, other) == REPORT.RESULT_DIFFERS
    tampered = dict(doc.to_dict(), kind="other")
    assert REPORT.replay(json.dumps(tampered)) == REPORT.RESULT_DIFFERS
    assert REPORT.replay("{") == REPORT.INVALID_SERIALIZATION
    assert REPORT.compare("{", text) == REPORT.INVALID_SERIALIZATION
    schema = doc.to_dict()["schema"]
    newer = json.dumps(dict(doc.to_dict(), schema=schema.split("/")[0] + "/999"))
    alien = json.dumps(dict(doc.to_dict(), schema="alien/1"))
    assert REPORT.compare(newer, text) == REPORT.VERSION_MISMATCH
    assert REPORT.compare(alien, text) == REPORT.SCHEMA_MISMATCH
    with pytest.raises(Exception, match="unknown document fields: extra"):
        REPORT.loads(json.dumps(dict(doc.to_dict(), extra=1)))


def test_sample_signal_covers_the_requested_interval():
    s = unit_step_t(t_start=-1.0, t_end=1.0, dt=0.01)
    out = sample_signal(s, fm=10.0, t_start=-0.5, t_end=0.5)
    assert out.axis.origin == -5 and len(out.values) == 11
    assert list(out.values) == pytest.approx([0.0] * 5 + [1.0] * 6) or out.values[5] == pytest.approx(0.5)


def test_echo_impulse_and_frequency_response():
    echo = EchoFIR(L=3, a=0.5)
    h = [float(complex(v).real) for v in echo.impulse_response(6).values]
    assert h == [1.0, 0.0, 0.0, 0.5, 0.0, 0.0]
    assert len(echo.impulse_response(0).values) == 0
    for F in (0.0, 0.07, 0.31):
        assert echo.freq_response(F) == pytest.approx(1 + 0.5 * cmath.exp(-2j * math.pi * 3 * F))

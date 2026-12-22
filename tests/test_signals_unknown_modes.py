"""Un modo desconocido falla cerrado.

Hasta 2026-12-22 estas entradas sustituían en silencio un valor por otro; la más visible: el
simulador de Monte Carlo ejecutaba QPSK al pedir BPSK, 8-PSK o BFSK desde la interfaz.
"""

import math

import pytest

from academic_core.application.signals_service import SignalsService
from academic_core.domain.signals.advanced_constellations import MappingScheme
from academic_core.domain.signals.audio_filtering import AudioFilterEngine
from academic_core.domain.signals.audio_synthesis import AudioSynthesizer
from academic_core.domain.signals.channel_impairments import ChannelImpairments
from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.monte_carlo_ber import simulate_monte_carlo_ber
from academic_core.domain.signals.touchstone_io import export_touchstone_s2p, parse_touchstone_s2p
from academic_core.domain.signals.trs_digital import ModulationKind, generate_eye_diagram_traces

CLEAN = ChannelImpairments(eb_n0_db=6.0)


def _q(x):
    return 0.5 * math.erfc(x / math.sqrt(2.0))


#: BER teórica a 6 dB, escrita aquí aparte del motor (Proakis, cap. 4): BPSK/QPSK Q(sqrt(2 g)),
#: BFSK coherente ortogonal Q(sqrt(g)), 8-PSK Gray (2/3) Q(sqrt(6 g) sin(pi/8)).
_G = 10.0 ** 0.6
THEORY = {
    "BPSK": (1, _q(math.sqrt(2 * _G))),
    "QPSK": (2, _q(math.sqrt(2 * _G))),
    "BFSK": (1, _q(math.sqrt(_G))),
    "8-PSK": (3, 2.0 / 3.0 * _q(math.sqrt(6 * _G) * math.sin(math.pi / 8))),
}


@pytest.mark.parametrize("name", sorted(THEORY))
def test_monte_carlo_simulates_the_requested_modulation(name):
    bits, theory = THEORY[name]
    res = simulate_monte_carlo_ber(name, CLEAN, num_symbols=100000, seed=7)
    assert res.num_bits == bits * res.num_symbols
    sigma = math.sqrt(theory * (1 - theory) / res.num_bits)
    assert abs(res.ber_emp - theory) < 4 * sigma + 0.03 * theory  # 3 %: aproximación de 8-PSK


def test_every_modulation_offered_by_the_service_runs():
    for name in ("QPSK", "BPSK", "8-PSK", "16-QAM", "64-QAM", "256-QAM", "16-APSK", "BFSK"):
        res = SignalsService.advanced_monte_carlo_ber(name, CLEAN, MappingScheme.NATURAL, 600, 1)
        assert res.num_bits == res.num_symbols * SignalsService.bits_per_symbol_by_name(name), name
    assert {k.value for k in ModulationKind} >= {"BPSK", "8-PSK", "BFSK"}


@pytest.mark.parametrize("call", [
    lambda: simulate_monte_carlo_ber("QPSk?", CLEAN, num_symbols=500),
    lambda: simulate_monte_carlo_ber("QPSK", CLEAN, mapping="graycode", num_symbols=500),
    lambda: AudioFilterEngine.filter_audio([0.0, 1.0], "low-pass"),
    lambda: AudioSynthesizer.generate_chirp(duration_s=0.01, method="exponential"),
    lambda: AudioSynthesizer.generate_chirp(0.0, 100.0, duration_s=0.01, method="logarithmic"),
    lambda: AudioSynthesizer.generate_chirp(100.0, 100.0, duration_s=0.01, method="logarithmic"),
    lambda: generate_eye_diagram_traces(pulse_type="gauss"),
])
def test_unknown_mode_is_refused(call):
    with pytest.raises(SignalsError):
        call()


@pytest.mark.parametrize("kwargs", [{"format_type": "XY"}, {"freq_unit": "THZ"}])
def test_touchstone_export_refuses_unknown_format(kwargs):
    sweep = parse_touchstone_s2p("# GHZ S RI R 50\n1 0.1 0 0.9 0 0.9 0 0.2 0\n")
    with pytest.raises(ValueError):
        export_touchstone_s2p(sweep, **kwargs)

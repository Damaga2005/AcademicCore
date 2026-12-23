# SPDX-License-Identifier: MIT
"""Regla 11: FIR por ventanas frente a preguntas de examen resueltas en apuntes de curso.

Fuente (consultada el 2026-12-22): Dr. Manjunatha P. (JNNCE), «UNIT - 7: FIR Filter Design», 25-10-2016,
apuntes con preguntas de examen VTU resueltas; diapositivas 27-29, 31-33, 37-39, 40-42, 49-51 y 52-53.
https://jnnce-ece-manjunath.weebly.com/uploads/1/9/2/0/19204775/fir-filter-design.pdf

El test transcribe el corte, la longitud (la fuente la llama M), la ventana y los coeficientes impresos; el
motor los calcula con ``design_fir_window``. El corte se entrega en la unidad del motor, F = ωc/2π.
Tolerancia: media unidad de la última cifra impresa.

``xfail`` estricto: dos ejercicios imprimen seis decimales calculados con π ≈ 22/7 (1/(2·22/7) = 0,159091;
el valor es 1/(2π) = 0,159155). Se registran como error de la fuente; no se ajusta el motor.
"""
from __future__ import annotations

import math

import pytest

from academic_core.domain.signals.errors import SignalsError
from academic_core.domain.signals.fir_design import design_fir_frequency_sampling
from academic_core.domain.signals.template import FilterTemplate, FilterType as T
from academic_core.domain.signals.fir_design import design_fir_window
from academic_core.domain.signals.windows import WindowKind as W

#: caso -> (F = ωc/2π, longitud, ventana, coeficientes impresos desde h(0) hasta el centro)
CASES = {
    "p31 Hamming, ωc = 3π/4, N=7": (3 / 8, 7, W.HAMMING, ["0.006", "-0.049", "0.173", "0.750"]),
    "p27 rectangular, ωc = π/2, M=11": (1 / 4, 11, W.RECTANGULAR,
                                        ["0.0637", "0", "-0.106", "0", "0.318", "0.5"]),
    "p40 rectangular, ωc = 1 rad, M=7": (1 / (2 * math.pi), 7, W.RECTANGULAR,
                                         ["0.015", "0.1447", "0.2678", "0.3183"]),
    "p42 Hanning, ωc = 1 rad, M=7": (1 / (2 * math.pi), 7, W.HANN, ["0", "0.03618", "0.20089", "0.31831"]),
    "p52 Hanning, ωc = 1 rad, M=9": (1 / (2 * math.pi), 9, W.HANN,
                                     ["0.0000", "0.0022", "0.0724", "0.2286", "0.3183"]),
}
PI_APPROXIMATED = {
    "p37 rectangular, ωc = π/4, M=5": (1 / 8, 5, W.RECTANGULAR, ["0.159091", "0.224989", "0.25"]),
    "p49 rectangular, 200 Hz a 1 kHz, M=7": (200 / 1000, 7, W.RECTANGULAR,
                                            ["-0.062341", "0.093511", "0.302609", "0.4"]),
}


def _matches(F, length, window, printed) -> None:
    h = design_fir_window(F, length, window).b_coefficients
    assert len(h) == length
    for n, text in enumerate(printed):
        decimals = len(text.split(".")[1]) if "." in text else 3
        tolerance = 0.5 * 10.0 ** -decimals
        assert abs(h[n] - float(text)) <= tolerance, (n, h[n], text)
        assert abs(h[length - 1 - n] - float(text)) <= tolerance, (length - 1 - n, h[length - 1 - n], text)


@pytest.mark.parametrize("case", sorted(CASES))
def test_official_window_method_coefficients(case):
    _matches(*CASES[case])


@pytest.mark.xfail(strict=True, reason="la fuente usa π ≈ 22/7 y lo imprime con seis decimales")
@pytest.mark.parametrize("case", sorted(PI_APPROXIMATED))
def test_source_errata_pi_as_22_over_7(case):
    _matches(*PI_APPROXIMATED[case])


#: pp. 55-68: paso alto, paso banda y banda eliminada.  En estas páginas la fuente trunca en lugar de
#: redondear (0,68169 impreso 0,6816; 0,018995 impreso 0,0189): la tolerancia es una unidad de la última cifra.
TWO_PI = 2.0 * math.pi
BANDS = {
    "p55 paso alto Hamming, ωc = 1, M=7": (1 / TWO_PI, 7, W.HAMMING, T.HIGHPASS,
                                          {0: "-0.00119", 2: "-0.2062", 3: "0.6816"}),
    "p63 paso banda Hanning, ωc = 2 y 3, M=7": ((2 / TWO_PI, 3 / TWO_PI), 7, W.HANN, T.BANDPASS,
                                               {0: "0", 1: "0.0189", 2: "-0.1834", 3: "0.3183"}),
    "p66 banda eliminada rectangular, ωc = 2 y 3, M=5": ((2 / TWO_PI, 3 / TWO_PI), 5, W.RECTANGULAR, T.BANDSTOP,
                                                        {0: "-0.0759", 1: "0.2445", 2: "0.6817"}),
}
#: valores impresos que contradicen la propia fórmula de la fuente
BAND_ERRATA = [("p55 paso alto Hamming, ωc = 1, M=7", 1, "-0.00448"),      # falta un cero: es -0.0449
               ("p63 paso banda Hanning, ωc = 2 y 3, M=7", 2, "-0.01834")]  # la misma página escribe -0.1834


def _band_taps(case):
    F, length, window, kind, printed = BANDS[case]
    return design_fir_window(F, length, window, kind).b_coefficients, printed


@pytest.mark.parametrize("case", sorted(BANDS))
def test_official_band_filter_coefficients(case):
    h, printed = _band_taps(case)
    for n, text in printed.items():
        decimals = len(text.split(".")[1]) if "." in text else 3
        for index in (n, len(h) - 1 - n):
            assert abs(h[index] - float(text)) < 10.0 ** -decimals, (index, h[index], text)


@pytest.mark.xfail(strict=True, reason="errata de la fuente")
@pytest.mark.parametrize("case,n,text", BAND_ERRATA)
def test_source_errata_in_band_filters(case, n, text):
    h, _ = _band_taps(case)
    assert abs(h[n] - float(text)) < 10.0 ** -len(text.split(".")[1])


@pytest.mark.parametrize("kind", [T.BANDPASS, T.BANDSTOP])
def test_band_filters_fail_closed_without_two_cutoffs(kind):
    """Until 2026-12-22 they silently returned the low-pass taps labelled with the band type."""
    for cutoff in (0.2, (0.3, 0.2), (0.0, 0.2), (0.2,)):
        with pytest.raises(SignalsError):
            design_fir_window(cutoff, 7, W.RECTANGULAR, kind)
    with pytest.raises(SignalsError):
        design_fir_window(FilterTemplate.from_tolerances(kind, 0.2, 0.3, 0.01, 0.001))
    with pytest.raises(SignalsError):
        design_fir_frequency_sampling(0.2, 9, kind)
    with pytest.raises(SignalsError):
        design_fir_window((0.2, 0.3), 7, W.RECTANGULAR)  # a pair is not a low-pass cut-off


@pytest.mark.parametrize("kind", [T.BANDPASS, T.BANDSTOP])
def test_band_filters_match_scipy_firwin(kind):
    signal = pytest.importorskip("scipy.signal")
    for F1, F2, length, window, name in ((0.1, 0.3, 31, W.HAMMING, "hamming"), (0.2, 0.25, 15, W.HANN, "hann"),
                                         (0.05, 0.45, 21, W.RECTANGULAR, "boxcar")):
        ours = design_fir_window((F1, F2), length, window, kind).b_coefficients
        theirs = signal.firwin(length, [2 * F1, 2 * F2], window=name, pass_zero=kind == T.BANDSTOP, scale=False)
        assert max(abs(a - b) for a, b in zip(ours, theirs)) < 1e-14


@pytest.mark.parametrize("kind", [T.BANDPASS, T.BANDSTOP])
@pytest.mark.parametrize("module,name", [("fir_design", "estimate_firpm_order"),
                                         ("iir_design", "estimate_butterworth_order"),
                                         ("iir_design", "estimate_chebyshev1_order"),
                                         ("iir_design", "estimate_cauer_order"),
                                         ("iir_design", "design_butterworth_iir")])
def test_template_designers_refuse_band_types(module, name, kind):
    """Until 2026-12-22 these computed a low-pass answer for a band-type template."""
    import importlib

    func = getattr(importlib.import_module(f"academic_core.domain.signals.{module}"), name)
    template = FilterTemplate.from_tolerances(kind, 0.2, 0.3, 0.05, 0.01)
    with pytest.raises(SignalsError):
        func(template)


def test_catalogue_counts():
    assert (len(CASES), len(PI_APPROXIMATED), len(BANDS), len(BAND_ERRATA)) == (5, 2, 3, 2)

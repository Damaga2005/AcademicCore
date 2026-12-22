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


def test_catalogue_counts():
    assert (len(CASES), len(PI_APPROXIMATED)) == (5, 2)

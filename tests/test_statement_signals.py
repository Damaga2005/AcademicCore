# SPDX-License-Identifier: MIT
"""Preguntas de Señales con palabras: qué pantalla se abre y con qué datos. Hecho a mano; no son exámenes oficiales."""

from __future__ import annotations

import json

import pytest

from academic_core.application.statement_labs import found


def _asked(text):
    e = next(iter(found(text)), None)
    if e is None:
        return None
    kind, _bar, args = e.go.partition("|")
    return [kind.removeprefix("tell:"), *json.loads(args)]


@pytest.mark.parametrize("text, asked", [
    ("Una señal de 7 kHz se muestrea a 10 kHz, ¿qué alias aparece?", ["alias", "cos(2π·7t)", "10", "kHz"]),
    ("Se muestrea a 8 kHz una señal de 5 kHz. ¿Qué frecuencia aparece?", ["alias", "cos(2π·5t)", "8", "kHz"]),
    ("Un tono de 900 Hz muestreado a 1 kHz, ¿qué frecuencia se ve?", ["alias", "cos(2π·0,9t)", "1", "kHz"]),
    ("¿A qué frecuencia hay que muestrear una señal de audio de 20 kHz?", ["nyquist", "0", "20", "", "kHz"]),
    ("Tasa de bits de audio a 44,1 kHz, 16 bits y 2 canales", ["turns", "2", "22,05", "44,1", "16", "0", "kHz"]),
    ("¿Cuántos bits por segundo salen de muestrear a 8 kHz con 8 bits?", ["turns", "1", "4", "8", "8", "0", "kHz"]),
    ("FM con portadora de 100 MHz, desviación de 75 kHz y moduladora de 15 kHz, ¿ancho de banda por Carson?", ["modulated", "fm", "1", "100000000", "15000", "75000"]),
    ("Señal AM con portadora de 1 MHz y moduladora de 5 kHz, ¿ancho de banda?", ["modulated", "am", "1", "1000000", "5000", "0,5"]),
    ("Transformada de Fourier de un pulso rectangular de anchura 4 y altura 3", ["fourier", "3Π(t/4)"]),
    ("Espectro de un pulso triangular de base 2", ["fourier", "Λ(t/1)"]),
    ("Diseña un filtro paso bajo Butterworth de orden 4 a 1 kHz", ["filter", "paso_bajo", "1000", "10000", "3,0103", "20", "0", "4"]),
    ("Autocorrelación de {1,2,3}", ["corr", "{1,2,3}", "{1,2,3}", "n"]),
    ("Ecuación en diferencias y[n] = 0.5 y[n-1] + x[n], ¿es estable?", ["system", "y[n] = 0.5 y[n-1] + x[n]"]),
    ("¿Es estable H(z) = 1/(1-2z^-1)?", ["system", "H(z) = 1/(1-2z^-1)"]),
    ("Convolución circular de {1,2,3,4} y {1,1,0,0}", ["circular", "{1,2,3,4}", "{1,1,0,0}", "4"]),
    ("Convolución circular de {1,2,3} y {1,1} con N = 5", ["circular", "{1,2,3}", "{1,1}", "5"]),
    ("Potencia media de 3cos(2πt)", ["fourier", "3cos(2πt)"]),
    ("Energía de un pulso rectangular de ancho 2", ["fourier", "Π(t/2)"]),
    ("DFT de [1, 0, 1, 0]", ["dft", "{1, 0, 1, 0}", "4", "4"]),
])
def test_what_it_opens(text, asked):
    assert _asked(text) == asked


@pytest.mark.parametrize("text", [
    "Una señal de 7 kHz se muestrea a 10 kHz con 8 bits y 3 canales, ¿qué alias aparece?",                       # sobran datos
    "Muestreo a 8 kHz", "Velocidad de 5 kHz y 8 bits", "FM con moduladora de 15 kHz, ¿ancho de banda?",          # falta la desviación
    "Diseña un filtro paso bajo Butterworth digital de orden 4 a 1 kHz", "Filtro paso alto Chebyshev de orden 3 a 500 Hz",      # el corte de un Chebyshev no son 3 dB para todos
    "Energía de una pelota de 2 kg a 3 m/s", "Potencia media de e^(-2t)u(t)",                                      # esa no es de potencia
    "Un canal de 3 kHz a 8 bits por segundo",
])
def test_what_is_not_clear_is_not_offered(text):
    assert _asked(text) is None

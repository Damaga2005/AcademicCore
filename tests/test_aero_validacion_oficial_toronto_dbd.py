# SPDX-License-Identifier: MIT
"""Validación oficial dBi<->dBd: Toronto ECE422 nota 06 (referencia dipolo semionda 1,64 dBi).

Fuente: «Antenna Characteristics» (ECE422, Prof. S. V. Hum, Univ. Toronto,
waves.utoronto.ca/prof/svhum/ece422/notes/06-antennachar.pdf, SHA-256
B77C8E6632AC895AEF7370AB81D14B66F9D614679B5F67D22BD4C254C2E4A1A9, descargado 2026-12-10): «a half-wave dipole is often used as a reference …
(1.64 dBi to be exact)». También imprime el ejemplo del dipolo ideal: directividad máxima
1.5 y, con eficiencia del 70%, ganancia 1.05 = 0.21 dBi.

El motor usa el offset definitorio de 2.15 dB (antennas.py). 10·log10(1.64) = 2.148… dB:
se compara con tolerancia ±0.01 dB (1.64 impreso a 3 cifras). El ancho de haz aproximado
70·λ/D queda como EN-03c (sin caso oficial: el ejemplo de Benha trae errores propios).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.antennas import dbd_to_dbi, dbi_to_dbd


def test_toronto_dipolo_referencia_1_64_dbi():
    expected = 10 * math.log10(1.64)
    got = dbd_to_dbi(D(0))
    assert abs(float(got) - expected) <= 0.01


def test_toronto_dipolo_eficiente_70_porciento():
    # Impreso: directividad 1.5, con 70% de eficiencia ganancia 1.05 = 0.21 dBi.
    assert abs(10 * math.log10(1.05) - 0.21) < 0.01  # la aritmética impresa, como control cruzado
    assert dbi_to_dbd(D("0.21")) == D("-1.94")


@pytest.mark.parametrize("call", [
    lambda: dbd_to_dbi(0.0),
    lambda: dbi_to_dbd(True),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()
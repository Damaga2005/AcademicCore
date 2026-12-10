# SPDX-License-Identifier: MIT
"""Validación oficial BER: GATE ECE 2014 Set-1 Q51 (combining) y GATE ECE 2016 Set-1 Q49 (repetición).

Fuentes (papeles y claves oficiales GATE EC, vía espejos Byju's CDN, descargados 2026-12-10):
- GATE 2014 EC Set-1 Q51: BER BPSK Q(√γ) en un canal; con dos canales AWGN idénticos cuya
  salida se suma, BER = Q(b√γ). Clave oficial (GATE 2014 Session-1 Answer keys): b ∈ [1.4, 1.42].
  Papel SHA-256 20090E5DC13F831F384E86A091B4600F4F96B82BCC6B9EE98C2A5BB9331AD040;
  clave SHA-256 62A299DA711C5E0DF7B06C8CE2F44E8DE1757F6187F0D59EB0E3E9A1CC27D8F3.
- GATE 2016 EC Set-1 Q49: código de repetición ×3 con decodificación por mayoría, canal
  binario simétrico p = 0.1. Clave oficial: probabilidad media de error ∈ [0.025, 0.030].
  Papel SHA-256 846D4559B8D44B90D5694D7427A6766F1E9613FBE42075A7C407666881E2B784;
  clave SHA-256 D7C5177201B6BE7EABE62637812BCF63DBAC6681469877464E5FDA8158107181.

El test transcribe enunciado (n canales / n repeticiones y p) y el rango de la clave;
calcula el motor. Sin aritmética del test para llegar a la cantidad pedida.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_gate2014_q51_combining_dos_canales():
    b = LP.coherent_combining_ber_argument_multiplier(n_channels=2)
    assert D("1.4") <= b <= D("1.42")


def test_gate2016_q49_repeticion_triple_p01():
    pb = LP.repetition_code_ber(crossover_probability=D("0.1"), repetitions=3)
    assert D("0.025") <= pb <= D("0.030")


def test_casos_limite_repeticion():
    assert LP.repetition_code_ber(crossover_probability=0, repetitions=3) == 0
    assert LP.repetition_code_ber(crossover_probability=1, repetitions=3) == 1
    assert LP.repetition_code_ber(crossover_probability=D("0.1"), repetitions=1) == D("0.1")


@pytest.mark.parametrize("call", [
    lambda: LP.repetition_code_ber(crossover_probability=D("0.1"), repetitions=2),   # par: sin mayoría
    lambda: LP.repetition_code_ber(crossover_probability=D("0.1"), repetitions=0),
    lambda: LP.repetition_code_ber(crossover_probability=D("1.1"), repetitions=3),
    lambda: LP.repetition_code_ber(crossover_probability=D("-0.1"), repetitions=3),
    lambda: LP.repetition_code_ber(crossover_probability=0.1, repetitions=3),
    lambda: LP.coherent_combining_ber_argument_multiplier(n_channels=0),
    lambda: LP.coherent_combining_ber_argument_multiplier(n_channels=2.0),
    lambda: LP.coherent_combining_ber_argument_multiplier(n_channels=True),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()
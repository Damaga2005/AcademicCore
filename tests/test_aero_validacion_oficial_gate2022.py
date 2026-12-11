# SPDX-License-Identifier: MIT
"""Validación oficial GATE 2022 (EC): caso corrido por el motor.

Fuentes primarias oficiales (archivo en el portal GATE 2026 de IIT Guwahati:
``gate2026.iitg.ac.in/doc/download/2022/`` y ``.../Answer_keys2022/``),
descargadas el 2026-12-11:
- EC2022.pdf SHA256 890D52A60173AEE6A8A5E01FC057CCF53BC1969E47324A25B219825DEE2B709D
- EC2022_Keys.pdf SHA256 C06771669161B1268352C9D1F8B5B17CDC36445FDC6DD2ADF8B027B97DA53B96
- AE2022.pdf SHA256 44C54C53EB5C5630842E3266F7B1E50BDDAD8405DEAB0B971C7E9CBF9314EA42

El test transcribe el enunciado y contrasta con la clave (regla 11)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom.link_problems import (
    block_decoder_success_probability,
)


def test_gate2022_ec_q62_hamming_correcta():
    # EC Q62: BSC con (7,4) Hamming, decodificación por distancia mínima,
    # correcta si y solo si hay a lo sumo un error; ε = 0.1.
    # P(correcta) pedida (NAT a 2 decimales). Clave oficial: rango 0.84 a 0.86.
    p_ok = block_decoder_success_probability(
        block_length=7, correction_capability=1, crossover_probability=D("0.1"))
    assert 0.84 <= float(p_ok) <= 0.86
    assert abs(float(p_ok) - 0.85) < 0.005


def test_gate2022_dominio():
    with pytest.raises(ControlError):  # t fuera de rango
        block_decoder_success_probability(
            block_length=7, correction_capability=7, crossover_probability=D("0.1"))
    with pytest.raises(ControlError):  # p > 1
        block_decoder_success_probability(
            block_length=7, correction_capability=1, crossover_probability=D("1.5"))
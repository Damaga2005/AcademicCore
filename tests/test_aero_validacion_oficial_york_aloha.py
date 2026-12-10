# SPDX-License-Identifier: MIT
"""Validación oficial ALOHA: York University CSE3213 Winter 2010, Assignment #5 (soluciones).

Fuente: «Winter 2010 CSE3213 Communication Networks — Assignment #5» (Instructor: Foroozan
Foroozan), PDF de soluciones del archivo del curso (wiki.eecs.yorku.ca/course_archive/
2009-10/W/3213/_media/assignments:assignment5_w2010_solutions.pdf, 3 páginas, descargado
2026-12-10). El test solo transcribe el enunciado y la respuesta impresa; el cálculo lo hace
el motor (``satcom.link_problems.aloha_*``).

Q1 (puro): canal satélite ALOHA de 56 kbps, tramas de 1000 bits. Impreso: Smax de eficiencia
0.184 y ≈10,304 tramas/s («approximately 10 frames/sec»). El motor da 0,1839397… y
10,3006… tramas/s: la diferencia viene del 0.184 ya redondeado en la fuente, así que la
tolerancia de tramas/s (±0,03) es la propagación de ese redondeo (56 tramas/s ofrecidas
máximas × ±0,0005 de la eficiencia impresa), declarada aquí y no ajustada al resultado.

Q2 (ranurado): proporción de slots vacíos = e^−G; en el máximo throughput (G = 1 impreso),
e^−1 = 0.368.
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def test_york_q1_maximo_puro():
    # Eficiencia máxima impresa: 0.184 (3 cifras). Tolerancia: ±0.001 (una unidad de la última cifra).
    eff = LP.aloha_max_throughput(slotted=False)
    assert abs(eff - D("0.184")) <= D("0.001")
    # Tramas/s impreso: 10.304 (desde la eficiencia ya redondeada). Tolerancia ±0.03 (ver docstring).
    fps = LP.aloha_max_throughput_frames_per_s(channel_bit_rate_bps=56000, frame_bits=1000, slotted=False)
    assert abs(fps - D("10.304")) <= D("0.03")


def test_york_q2_slots_vacios_en_el_maximo():
    # G = 1 en el máximo throughput ranurado (dato impreso en la solución). Impreso: 0.368.
    p0 = LP.aloha_empty_slot_probability(offered_load=1)
    assert abs(p0 - D("0.368")) <= D("0.001")
    # Y el máximo ranurado del motor coincide con el 0.368 impreso en la misma solución.
    assert abs(LP.aloha_max_throughput(slotted=True) - D("0.368")) <= D("0.001")


@pytest.mark.parametrize("call", [
    lambda: LP.aloha_max_throughput_frames_per_s(channel_bit_rate_bps=0, frame_bits=1000, slotted=True),
    lambda: LP.aloha_max_throughput_frames_per_s(channel_bit_rate_bps=56000, frame_bits=0, slotted=False),
    lambda: LP.aloha_max_throughput_frames_per_s(channel_bit_rate_bps=56000, frame_bits=1000, slotted=1),
    lambda: LP.aloha_empty_slot_probability(offered_load=D("-0.5")),
    lambda: LP.aloha_empty_slot_probability(offered_load=1.0),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()
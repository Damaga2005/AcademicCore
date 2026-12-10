# SPDX-License-Identifier: MIT
"""Validación oficial Friis: Univ. Trento (DISI), Examples_Noise_Figure, Example #2 (3 etapas).

Fuente: «Examples_Noise_Figure.pdf» (G. Sacchi, Univ. Trento — DISI), descargado 2026-12-10
de disi.unitn.it/~sacchi/Examples_Noise_Figure.pdf (SHA-256
C171C38863B2B05A154DCF0DB059CF200D37F380283B4B263CCF5AED34FF7DBF).

Enunciado (Example #2): receptor de 3 etapas con G1 = 10 dB, F1 = 4 dB; G2 = 13 dB, F2 = 10 dB;
G3 = 3 dB, F3 = 13 dB. Impreso: FQ = 2.5 + (10−1)/10 + (20−1)/(20·10) = 3.495 y
TQ = 290·(3.495−1) = 720.65 K.

La fuente redondea cada F a 2-3 cifras antes de combinar (2.5 desde 4 dB, 20 desde 13 dB);
el motor, sin redondear, da FQ ≈ 3.507 y TQ ≈ 727 K. Tolerancias declaradas desde ese
redondeo impreso: ±0.02 en FQ (el F1 impreso 2.5 ya arrastra ±0.05) y ±15 K en TQ
(290 × ±0.05). El test solo transcribe G/F en dB; calcula friis_cascade_from_db.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

from academic_core.domain.circuits.satcom import link_problems as LP


def test_unitn_ej2_tres_etapas():
    r = LP.friis_cascade_from_db(stages=((10, 4), (13, 10), (3, 13)))
    assert abs(r.factor_linear - D("3.495")) <= D("0.02")
    assert abs(r.equivalent_temperature_k - D("720.65")) <= D("15")
    # La misma cascada en la convención lineal (sin redondear) difiere solo por el redondeo citado.
    assert abs(float(r.factor_db) - 10 * math.log10(3.495)) < 0.03
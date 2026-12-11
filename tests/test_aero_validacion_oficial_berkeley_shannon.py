# SPDX-License-Identifier: MIT
"""Validación oficial del límite de Shannon: Rabaey et al., Low Energy Wireless Communication (vía Berkeley EECS).

Fuente: capítulo de Cook/Rabaey en «Low Energy Wireless Communication» (PDF del curso
EE290Q, UC Berkeley EECS, people.eecs.berkeley.edu/~pister/290Q/Papers/Cook chapter6.pdf,
SHA-256 A66D62B078AF8CA8E83570F6CC97410BE4EBF4C1B03E40852C33157D3C8F6B7A, descargado
2026-12-10). Ecuación (1.5) impresa: (Eb/N0)min = ln 2 ≈ −1.6 dB («the noise power density
is no more than 1.6 dB greater than the energy per bit»).

El motor evalúa el límite η→0 de su propia inversa de Shannon; tolerancia ±0.1 dB
(una unidad de la última cifra impresa). Como control cruzado, la Eb/N0 requerida por la
inversa general se acerca al límite desde arriba al bajar η.
"""

from __future__ import annotations

import math
from decimal import Decimal as D

from academic_core.domain.circuits.satcom import link_problems as LP


def test_berkeley_limite_shannon_menos_1_6_db():
    got = LP.shannon_min_ebno_db()
    assert abs(got - D("-1.6")) <= D("0.1")


def test_inversa_se_acerca_al_limite_desde_arriba():
    limit = float(LP.shannon_min_ebno_db())
    prev = None
    for eta in ("1", "0.1", "0.01", "0.001"):
        cn = float(LP.shannon_required_cn_db(spectral_efficiency=D(eta)))
        ebno_req = cn - 10 * math.log10(float(eta))
        assert ebno_req > limit
        if prev is not None:
            assert ebno_req < prev
        prev = ebno_req
    assert abs(prev - limit) < 0.01
# SPDX-License-Identifier: MIT
"""BER media Rice: la serie del motor contra integración numérica directa de la pdf Rice.

Oráculo independiente: integración adaptativa (quad) sobre t = γ/γbar de
∫ p_Rice(γ)·Q(√(2γ)) dγ con p_Rice(t) = (1+K)·exp(−K−(1+K)t)·I0(2√(K(1+K)t)) (scipy i0e
escalada para estabilidad) y Q(√(2γ)) = ½·erfc(√γ). Casos K = 0 (Rayleigh, además con su
forma cerrada), K intermedio y K grande. Sin caso oficial: EN-15 sigue PARCIAL (Rice sí;
Loo no, y sin ejercicio oficial).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest
from scipy.special import i0e

from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.satcom import link_problems as LP


def _rice_ber_numeric(ebno_db: float, k_rice: float) -> float:
    # Integración adaptativa (quad) sobre t = γ/γbar de p_Rice(t)·Q(√(2γ)) dt.
    from scipy.integrate import quad
    gbar = 10 ** (ebno_db / 10)

    def integrand(t: float) -> float:
        z = 2 * math.sqrt(k_rice * (1 + k_rice) * t) if k_rice > 0 else 0.0
        pdf_t = (1 + k_rice) * math.exp(-k_rice - (1 + k_rice) * t + z) * float(i0e(z))
        return pdf_t * 0.5 * math.erfc(math.sqrt(t * gbar))

    value, _err = quad(integrand, 0, math.inf, epsabs=1e-13, epsrel=1e-11, limit=300)
    return value


@pytest.mark.parametrize("ebno_db,k_rice", [(0, 0), (10, 0), (10, 1), (10, 10), (20, 100), (-5, 2), (5, D("0.5"))])
def test_rice_contra_integracion_numerica(ebno_db, k_rice):
    got = float(LP.rice_average_ber_bpsk(average_ebno_db=ebno_db, rice_k=k_rice))
    expected = _rice_ber_numeric(float(ebno_db), float(k_rice))
    assert abs(got - expected) <= 1e-7 + 1e-5 * expected, (ebno_db, k_rice, got, expected)


def test_limite_rayleigh_forma_cerrada():
    for ebno_db in (0, 10):
        gbar = 10 ** (ebno_db / 10)
        expected = 0.5 * (1 - math.sqrt(gbar / (1 + gbar)))
        got = float(LP.rice_average_ber_bpsk(average_ebno_db=ebno_db, rice_k=0))
        assert abs(got - expected) < 1e-15


@pytest.mark.parametrize("call", [
    lambda: LP.rice_average_ber_bpsk(average_ebno_db=10, rice_k=D("-1")),
    lambda: LP.rice_average_ber_bpsk(average_ebno_db=10.0, rice_k=1),
    lambda: LP.rice_average_ber_bpsk(average_ebno_db=10, rice_k=True),
])
def test_dominio(call):
    with pytest.raises(ControlError):
        call()
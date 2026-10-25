# SPDX-License-Identifier: MIT
"""CI-AN-44: la etapa MFB de `filtros.py` contra el circuito real.

Oráculo independiente: el circuito (R1, R2, R3, C1, C2 y op-amp ideal, con la
topología MFB paso bajo de ganancia inversora) se arma como `Circuit` y lo
resuelve el motor AC (`ac.solver.solve_ac`), que no comparte código con
`filtros._etapa_mfb`. Se compara `V(out)/V(in)` con `etapa.tf` en varias
frecuencias, incluidos `f0` y una década a cada lado.

Alcance: solo la etapa MFB paso bajo con R1 = R2 = R3 y op-amp ideal; no cubre
op-amp real, tolerancias ni el biquad de estado (CI-AN-44 sigue parcial).
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.engineering.ac.solver import solve_ac
from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.filtros import disena_filtro
from academic_core.domain.engineering.math.decimal_complex import DecimalComplex
from academic_core.domain.engineering.units import parse_quantity as q


def _circuito_mfb(etapa) -> Circuit:
    m = etapa.magnitudes
    c = Circuit("mfb")
    c.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q(f"{m['R1']} ohm"), {"1": "in", "2": "a"}))
    c.add(Component("R2", "R", q(f"{m['R2']} ohm"), {"1": "a", "2": "out"}))
    c.add(Component("R3", "R", q(f"{m['R3']} ohm"), {"1": "a", "2": "n"}))
    c.add(Component("C1", "C", q(f"{m['C1']} F"), {"1": "a", "2": "0"}))
    c.add(Component("C2", "C", q(f"{m['C2']} F"), {"1": "n", "2": "out"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    return c


def _etapa_mfb():
    filtro = disena_filtro("chebyshev1", "1000", "1", "2000", "40", n=8)
    mfb = [e for e in filtro.etapas if e.topologia == "mfb"]
    assert len(mfb) == 1
    return mfb[0]


@pytest.mark.parametrize("factor", ["0.1", "0.5", "1", "2", "10"])
def test_la_etapa_mfb_coincide_con_el_circuito_resuelto_por_el_motor_ac(factor):
    etapa = _etapa_mfb()
    f = etapa.f0 * Decimal(factor)
    sol = solve_ac(_circuito_mfb(etapa), f"{f} Hz")
    assert sol.status.value == "solved", sol.status
    vout = sol.voltage_of("out")
    vin = sol.voltage_of("in")
    assert vout is not None and vin is not None
    omega = 2 * Decimal("3.14159265358979323846264338327950288") * f
    esperado = etapa.tf.evaluate(DecimalComplex(Decimal(0), omega))
    obtenido_re, obtenido_im = _re_im(vout, vin)
    # tolerancia relativa al módulo: el motor AC puede ir en coma flotante
    mod = abs(complex(float(esperado.re), float(esperado.im)))
    err = abs(complex(obtenido_re, obtenido_im)
              - complex(float(esperado.re), float(esperado.im)))
    assert err <= 1e-6 * max(mod, 1e-12), (factor, err, mod)


def _re_im(vout, vin):
    zo = _como_complejo(vout)
    zi = _como_complejo(vin)
    z = zo / zi
    return z.real, z.imag


def _como_complejo(fasor) -> complex:
    return complex(float(fasor.re), float(fasor.im))


def _h_del_circuito(etapa, f: Decimal) -> complex:
    sol = solve_ac(_circuito_mfb(etapa), f"{f} Hz")
    assert sol.status.value == "solved", sol.status
    return _como_complejo(sol.voltage_of("out")) / _como_complejo(sol.voltage_of("in"))


def test_el_circuito_mfb_cumple_f0_y_q_pedidas_sin_pasar_por_la_tf_del_motor():
    # Paso bajo de 2.º orden con G = -1: H(0) = -1 y H(j·w0) = j·Q (módulo Q,
    # fase +90°). Esto compara el circuito con el *diseño pedido* (f0, Q), no
    # con la tf que genera el propio módulo: sin esta prueba, un error de
    # fórmula en C1 o R movería circuito y tf a la vez y nada fallaría.
    etapa = _etapa_mfb()
    q_pedida = float(etapa.q)
    h0 = _h_del_circuito(etapa, etapa.f0 / Decimal(1000000))
    assert h0 == pytest.approx(-1.0, rel=1e-6)
    h_f0 = _h_del_circuito(etapa, etapa.f0)
    assert abs(h_f0) == pytest.approx(q_pedida, rel=1e-6)
    assert h_f0.real == pytest.approx(0.0, abs=1e-6 * q_pedida)
    assert h_f0.imag > 0

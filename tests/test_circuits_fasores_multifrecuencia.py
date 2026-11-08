# SPDX-License-Identifier: MIT
"""L2 (2026-11-08): RPS con fuentes de varias frecuencias a la vez.

Antes, `solve_fasorial` resolvía una sola ω y la superposición se hacía a mano.
`solve_fasorial_multi` agrupa las fuentes por frecuencia, resuelve cada grupo con las
demás anuladas (0 Hz como DC: C abiertas, L en corto) y suma en el tiempo; el eficaz y
la potencia media se suman por frecuencias (son distintas).

Oráculos: la forma cerrada de un RC serie con tres fuentes (DC, 50 Hz y 150 Hz con
fase) y un RLC con dos fuentes en ramas distintas resuelto por un MNA complejo propio
en `complex` por frecuencia (no usa `solve_ac`); el eficaz por la integral numérica de
v² en un periodo común; la potencia media por la de R·i². Contra todo esto, el motor a
10⁻¹².

No cubre: no lineales (CI-9), acoplos `K` (van por su equivalente), la UI.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.fasores import solve_fasorial_multi
from academic_core.domain.circuits.units import parse_quantity as q


def _rc():
    c = Circuit("rc3")
    c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}, {"phase": "0"}))
    c.add(Component("V2", "V", q("3 V"), {"+": "b", "-": "a"}, {"phase": "30"}))
    c.add(Component("V3", "V", q("2 V"), {"+": "s", "-": "b"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "s", "2": "o"}))
    c.add(Component("C1", "C", q("1 uF"), {"1": "o", "2": "0"}))
    return c


FRS = {"V1": "50 Hz", "V2": "150 Hz", "V3": "0 Hz"}


def _vc(t):
    """A mano: H(jω) = 1/(1 + jωRC); DC pasa entero (C abierta)."""
    v = 2.0
    for a, f, ph in ((10, 50, 0), (3, 150, math.radians(30))):
        h = 1 / (1 + 1j * 2 * math.pi * f * 1e-3)
        v += a * abs(h) * math.cos(2 * math.pi * f * t + ph + cmath.phase(h))
    return v


def test_rc_con_dc_50_y_150_hz_contra_la_forma_cerrada():
    r = solve_fasorial_multi(_rc(), FRS)
    assert r.frecuencias == (Decimal(0), Decimal(50), Decimal(150))
    for t in ("0", "0.0013", "0.0071", "0.0199"):
        assert abs(float(r.tension("o", Decimal(t))) - _vc(float(t))) < 1e-12, t


def test_eficaz_y_potencia_media_contra_la_integral_en_un_periodo_comun():
    """Periodo común 20 ms; regla del trapecio con 20000 pasos (exacta para senos de
    frecuencia < 10 kHz salvo el redondeo)."""
    r = solve_fasorial_multi(_rc(), FRS)
    n, T = 20000, 0.02
    v2 = sum(_vc(k * T / n) ** 2 for k in range(n)) / n
    assert abs(float(r.eficaz("o")) - math.sqrt(v2)) < 1e-10
    # P(R1) = media de (v_s − v_o)²/R: la corriente es C·dv_o/dt (sin DC)
    def i(t):
        s = 0.0
        for a, f, ph in ((10, 50, 0), (3, 150, math.radians(30))):
            h = 1 / (1 + 1j * 2 * math.pi * f * 1e-3)
            s += a * abs(h * 1j * 2 * math.pi * f * 1e-6) * math.cos(
                2 * math.pi * f * t + ph + cmath.phase(h * 1j * 2 * math.pi * f * 1e-6))
        return s
    p = sum(1000 * i(k * T / n) ** 2 for k in range(n)) / n
    assert abs(float(r.potencia_media("R1")) - p) < 1e-10 * p


def _mna(f, fuentes):
    """MNA complejo propio en `complex` para el RLC de abajo (no usa `solve_ac`)."""
    w = 2 * math.pi * f
    # nudos a, b, o; ramas V1 (a), V2 (b)
    G = [[0j] * 5 for _ in range(5)]
    rhs = [0j] * 5
    def y(i, j, val):
        for (p, s) in ((i, 1), (j, -1)):
            for (r, t) in ((i, 1), (j, -1)):
                if p is not None and r is not None:
                    G[p][r] += s * t * val
    a, b, o = 0, 1, 2
    y(a, o, 1 / 100)                       # R1 a–o
    y(o, None, 1j * w * 10e-6)             # C1 o–0
    y(b, o, 1 / (1j * w * 0.1))            # L1 b–o
    y(o, None, 1 / 330)                    # R2 o–0
    for k, (nodo, val) in enumerate(((a, fuentes.get("V1", 0)), (b, fuentes.get("V2", 0)))):
        G[nodo][3 + k] += 1
        G[3 + k][nodo] += 1
        rhs[3 + k] = val
    import numpy as np
    return np.linalg.solve(np.array(G), np.array(rhs))


def test_rlc_con_dos_fuentes_en_ramas_distintas_contra_un_mna_propio():
    c = Circuit("rlc2")
    c.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}, {"phase": "0"}))
    c.add(Component("R1", "R", q("100 ohm"), {"1": "a", "2": "o"}))
    c.add(Component("C1", "C", q("10 uF"), {"1": "o", "2": "0"}))
    c.add(Component("V2", "V", q("2 V"), {"+": "b", "-": "0"}, {"phase": "-45"}))
    c.add(Component("L1", "L", q("100 mH"), {"1": "b", "2": "o"}))
    c.add(Component("R2", "R", q("330 ohm"), {"1": "o", "2": "0"}))
    r = solve_fasorial_multi(c, {"V1": "60 Hz", "V2": "400 Hz"})
    x60 = _mna(60, {"V1": 5})
    x400 = _mna(400, {"V2": 2 * cmath.exp(-1j * math.pi / 4)})
    for t in (0.0, 0.0011, 0.0173):
        v = (x60[2] * cmath.exp(1j * 2 * math.pi * 60 * t)).real \
            + (x400[2] * cmath.exp(1j * 2 * math.pi * 400 * t)).real
        assert abs(float(r.tension("o", Decimal(repr(t)))) - v) < 1e-12, t


def test_misma_frecuencia_va_junta_y_sin_frecuencia_se_rehusa():
    r = solve_fasorial_multi(_rc(), {"V1": "50 Hz", "V2": "50 Hz", "V3": "0 Hz"})
    assert r.fuentes[Decimal(50)] == ["V1", "V2"]
    with pytest.raises(EntradaInvalida, match="sin frecuencia para V3"):
        solve_fasorial_multi(_rc(), {"V1": "50 Hz", "V2": "150 Hz"})

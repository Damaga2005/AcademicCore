# SPDX-License-Identifier: MIT
"""CI-AN-45 / CI-AN-44: secciones con GIC de Antoniou (notch, paso alto, paso banda) de ``disena_etapa``.

Oráculo independiente: el circuito completo con el GIC de Antoniou resuelto **a mano** en
``mpmath`` (op-amps ideales: corriente de entrada nula y cortocircuito virtual), con la red de
cinco impedancias en cadena (puerto–Z1–2–Z2–3–Z3–4–Z4–5–Z5–masa) y los nudos 2 y 4 como salidas
de los op-amps. **No** usa la impedancia de entrada cerrada ``Z = Z1·Z3·Z5/(Z2·Z4)`` ni la ``H(s)``
del módulo, ni el MNA del motor (la prueba que ya existía, ``test_gic_notch_solo_con_wz_igual_a_w0``,
compara con el MNA del motor en dos frecuencias). Se mide sobre la respuesta: el cero del notch en
ω₀, los bordes a −3 dB (``Q``) y la ganancia lejos de la banda.

Alcance: op-amps ideales. El modelo ideal no distingue la polaridad estable del GIC (la de
``GIC_POLARIDAD``); eso lo cubren las pruebas de estabilidad con op-amp real del módulo, no esta.
"""

from __future__ import annotations

from decimal import Decimal

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuits.contrato import con_precision
from academic_core.domain.circuits.circuits.filtros_topologias import _w, disena_etapa

mp.mp.dps = 40


def m(x):
    return mp.mpf(str(x))


def h_gic(v: dict, topologia: str, s):
    """V_salida/V_in. Incógnitas: V_a (nudo del seguidor), V_1 (puerto), V_2, V_4; V_3 = V_5 = V_1."""
    R, C = m(v["R"]), m(v["C"])
    z1, z2, z3, z4, z5 = m(v["Rg1"]), 1 / (s * m(v["Cg2"])), m(v["Rg3"]), m(v["Rg4"]), m(v["Rg5"])
    A = mp.matrix(4, 4)
    b = mp.matrix(4, 1)
    # x = [Va, V1, V2, V4]; entrada 1 V
    if topologia == "gic-notch":           # Vin–R–a–C–1, el GIC en 1
        A[0, 0], A[0, 1], b[0] = -(1 / R + s * C), s * C, -1 / R
        A[1, 0], A[1, 1], A[1, 2] = s * C, -(s * C + 1 / z1), 1 / z1
    elif topologia == "gic-pbanda":        # Vin–R–a, en a: C a masa y el GIC (a = 1)
        A[0, 0], A[0, 1] = 1, -1
        A[1, 1], A[1, 2], b[1] = -(1 / R + s * C + 1 / z1), 1 / z1, -1 / R
    else:                                  # gic-pa: Vin–C–a, en a: R a masa y el GIC
        A[0, 0], A[0, 1] = 1, -1
        A[1, 1], A[1, 2], b[1] = -(s * C + 1 / R + 1 / z1), 1 / z1, -s * C
    # nudo 3 (= V1): (V2 − V1)/Z2 + (V4 − V1)/Z3 = 0
    A[2, 1], A[2, 2], A[2, 3] = -(1 / z2 + 1 / z3), 1 / z2, 1 / z3
    # nudo 5 (= V1): (V4 − V1)/Z4 − V1/Z5 = 0
    A[3, 1], A[3, 3] = -(1 / z4 + 1 / z5), 1 / z4
    return mp.lu_solve(A, b)[0]


CASOS = [("notch", "1000", "2"), ("notch", "50", "0.4"), ("notch", "120000", "25"),
         ("pbanda", "1000", "3"), ("pbanda", "7000", "0.7"), ("pa", "1000", "3"), ("pa", "300", "0.8")]


def _etapa(forma, f0, q):
    with con_precision():
        F0, Q, C = Decimal(f0), Decimal(q), Decimal("10e-9")
        kw = {}
        if forma == "notch":
            w0 = _w(F0)
            kw = dict(numerador=(1, 0, w0 * w0), fz=F0)
        return disena_etapa(forma, F0, Q, C, tecnologia="gic", **kw)


@pytest.mark.parametrize("forma,f0,q", CASOS)
def test_gic_resuelto_a_mano_coincide_con_la_especificacion(forma, f0, q):
    e = _etapa(forma, f0, q)
    assert e.topologia == f"gic-{forma}"
    v = e.magnitudes
    w0, Q = 2 * mp.pi * m(f0), m(q)
    H = lambda x: h_gic(v, e.topologia, mp.mpc(0, w0 * x))
    a = 1 / (2 * Q)
    bordes = (mp.sqrt(1 + a * a) - a, mp.sqrt(1 + a * a) + a)   # |H| = 1/√2 de la normalizada
    if forma == "notch":
        assert abs(H(1)) < mp.mpf("1e-28")                         # cero en ω₀
        for x in bordes:
            assert abs(abs(H(x)) - 1 / mp.sqrt(2)) < mp.mpf("1e-25")
        assert abs(abs(H(mp.mpf("1e-5"))) - 1) < mp.mpf("1e-9")  # ganancia 1 fuera de la banda
        assert abs(abs(H(mp.mpf("1e5"))) - 1) < mp.mpf("1e-9")
    elif forma == "pbanda":
        assert abs(H(1) - 1) < mp.mpf("1e-28")                     # pico real de ganancia 1 en ω₀
        for x in bordes:
            assert abs(abs(H(x)) - 1 / mp.sqrt(2)) < mp.mpf("1e-25")
    else:                                                          # paso alto de 2.º orden
        assert abs(abs(H(1)) - Q) < mp.mpf("1e-25") * Q            # |H(jω₀)| = Q
        assert abs(abs(H(mp.mpf("1e4"))) - 1) < mp.mpf("1e-7")
        assert abs(abs(H(mp.mpf("1e-3"))) / mp.mpf("1e-6") - 1) < mp.mpf("1e-5")   # 40 dB/déc


@pytest.mark.parametrize("forma,f0,q", CASOS)
def test_gic_a_mano_es_la_h_declarada(forma, f0, q):
    e = _etapa(forma, f0, q)
    num = [m(c) for c in e.tf.num.coeffs]
    den = [m(c) for c in e.tf.den.coeffs]
    w0 = 2 * mp.pi * m(f0)
    for x in ("0.02", "0.9", "1.1", "30"):
        s = mp.mpc(0, w0 * m(x))
        hd = mp.polyval(num, s) / mp.polyval(den, s)
        assert abs(h_gic(e.magnitudes, e.topologia, s) - hd) <= mp.mpf("1e-25") * max(1, abs(hd))

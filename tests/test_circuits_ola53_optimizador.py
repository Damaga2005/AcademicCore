# SPDX-License-Identifier: MIT
"""Ola 53: verificación del optimizador opcional de §8.7.1 contra el spec.

«**optimizador** opcional (minimizar ``|fc - f_obj|`` con límites)». Había
código (``sim_parametrico.optimiza``) y dos pruebas con ``V(n2)`` en OP y un
solo parámetro. Aquí, el caso del spec: la ``fc`` de una RC medida con el
motor de CA (``metricas.fc``), contra la fórmula ``fc = 1/(2πRC)`` (otro
camino, analítico). También dos parámetros y las entradas malas.

``metricas.fc`` es el cruce a **−3,000 dB** exactos (§8.6 «fc (−3 dB)»), no el
de media potencia (−3,0103 dB): en una RC queda en ``fc·√(10^0,3 − 1)``, un
0,24 % por debajo de ``1/(2πRC)``. El oráculo usa esa misma definición, deducida
a mano de ``|H| = 1/√(1 + (f/fc)²)``.

Lo que no promete ni se prueba: el óptimo global (el aviso del resultado lo
dice: mínimo local por sección áurea por coordenada).
"""

from __future__ import annotations

import math
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_parametrico as P
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q

AC = Analisis("AC", {"f1": 1, "f2": 100000, "n": 11, "fuente": "V1",
                     "entrada": "in", "salida": "out"})


K3DB = math.sqrt(10 ** 0.3 - 1)        # f(−3,000 dB) / fc de una RC de primer orden


def rc(r="1 kohm", c="1 uF"):
    k = Circuit("rc")
    k.add(Component("V1", "V", q("1 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q(r), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q(c), {"1": "out", "2": "0"}))
    return k


def test_fc_objetivo_con_un_parametro():
    f_obj = 500
    r = P.optimiza(rc(), {"R1": (100, 100000)}, P.medidor(AC, "metricas.fc"), f_obj)
    esperado = K3DB / (2 * math.pi * f_obj * 1e-6)                 # 317,56 Ω
    assert abs(float(r["valores"]["R1"]) - esperado) / esperado < 1e-4
    assert r["coste"] < D("0.5")                                    # |fc − 500| en Hz
    assert "no es un óptimo certificado" in r["aviso"]


def test_fc_objetivo_con_dos_parametros_queda_en_la_curva():
    f_obj = 2000
    lim = {"R1": (D(200), D(20000)), "C1": (D("1e-9"), D("1e-6"))}
    r = P.optimiza(rc(), lim, P.medidor(AC, "metricas.fc"), f_obj)
    R, C = float(r["valores"]["R1"]), float(r["valores"]["C1"])
    for k, (a, b) in lim.items():
        assert a <= r["valores"][k] <= b
    assert abs(K3DB / (2 * math.pi * R * C) - f_obj) / f_obj < 1e-3


def test_fc_inalcanzable_queda_en_el_limite():
    # con R en [10 k, 100 k] y 1 µF, fc va de 1,6 Hz a 15,9 Hz: 500 Hz pide R menor
    r = P.optimiza(rc(), {"R1": (10000, 100000)}, P.medidor(AC, "metricas.fc"), 500)
    assert abs(float(r["valores"]["R1"]) - 10000) / 10000 < 1e-4


@pytest.mark.parametrize(("lim", "msg"), [
    ({"R1": (10, 10)}, "a < b"),
    ({"R1": (20, 10)}, "a < b"),
    ({}, "de 1 a"),
    ({"R1": (1, 2), "C1": (1, 2), "V1": (1, 2), "R2": (1, 2)}, "de 1 a"),
])
def test_entradas_malas(lim, msg):
    with pytest.raises(EntradaInvalida, match=msg):
        P.optimiza(rc(), lim, P.medidor(AC, "metricas.fc"), 500)


def test_limite_negativo_usa_escala_lineal():
    """Con límites que no son positivos no hay logaritmo: la búsqueda es lineal."""
    def medida(c):
        v = next(x for x in c.components if x.ref == "V1").value.value
        return abs(v - D(3))
    r = P.optimiza(rc(), {"V1": (-10, 10)}, medida, 0)
    assert abs(r["valores"]["V1"] - 3) < D("1e-5")

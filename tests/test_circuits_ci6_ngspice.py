# SPDX-License-Identifier: MIT
"""CI-6 §8.1/§8.13: el contraste del simulador nativo con ngspice **real**.

`external`: se lanza con ``pytest -m external``. ngspice es una
implementación independiente; un `match` es evidencia para estos circuitos,
dentro de las tolerancias de `application/simulacion_contraste.py`.
"""

from __future__ import annotations

import shutil
from decimal import Decimal as D

import pytest

from academic_core.application.simulacion_contraste import simula
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = [
    pytest.mark.external,
    pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado"),
]


def rc(onda=None, v="1 V"):
    k = Circuit("rc")
    k.add(Component("V1", "V", q(v), {"+": "in", "-": "0"}, {"wave": onda} if onda else {}, {}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    return k


def test_op_nativo_contra_ngspice():
    k = Circuit("d")
    k.add(Component("V1", "V", q("5 V"), {"+": "a", "-": "0"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    k.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("0.025852 V")}))
    r = simula(k, Analisis("OP"), "contraste")
    assert r.contraste.estado == "match", r.contraste.detalle
    assert r.sello == "Contrastado con ngspice"


def test_ac_nativo_contra_ngspice():
    r = simula(rc(), Analisis("AC", {"f1": 10, "f2": 10000, "n": 5, "fuente": "V1",
                                     "entrada": "in", "salida": "out"}), "contraste")
    assert r.contraste.estado == "match", r.contraste.detalle
    assert r.contraste.comparados >= 15


@pytest.mark.parametrize("onda", [
    {"type": "pulse", "v1": q("0 V"), "v2": q("5 V"), "td": D("0.0003333"), "tr": D("0.0001"),
     "width": D("0.001"), "tf": D("0.0002"), "period": D(0)},
    {"type": "sine", "vo": q("1 V"), "va": q("2 V"), "freq": D(500), "td": D(0)},
    {"type": "exp", "v1": q("0 V"), "v2": q("4 V"), "td1": D("0.0002"), "tau1": D("0.0005"),
     "td2": D("0.002"), "tau2": D("0.0003")},
])
def test_tran_nativo_contra_ngspice(onda):
    r = simula(rc(onda), Analisis("TRAN", {"mira": "out", "tstop": "0.003", "h": "0.000005",
                                           "inicio": "op"}), "contraste")
    assert r.contraste.estado == "match", r.contraste.detalle


def test_contraste_sin_ngspice_es_no_disponible():
    class Falso:
        def detect(self):
            class I:
                available = False
            return I()
    r = simula(rc(), Analisis("OP"), "contraste", ngspice=Falso())
    assert r.contraste.estado == "unavailable" and r.sello != "Contrastado con ngspice"


@pytest.mark.parametrize("tipo", ["OP", "TRAN"])
def test_si_el_nativo_miente_el_contraste_lo_ve(monkeypatch, tipo):
    from academic_core.domain.circuits.circuits import simulacion as SIM
    real = SIM.corre

    def miente(c, a, traza=None):
        r = real(c, a, traza)
        r.puntos = [(x, y * D("1.01")) for x, y in r.puntos]
        return r
    monkeypatch.setattr(SIM, "corre", miente)
    k = Circuit("div")
    k.add(Component("V1", "V", q("10 V"), {"+": "in", "-": "0"}))
    k.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}))
    k.add(Component("R2", "R", q("3 kohm"), {"1": "out", "2": "0"}))
    k.add(Component("C1", "C", q("1 uF"), {"1": "out", "2": "0"}))
    a = Analisis("OP") if tipo == "OP" else Analisis(
        "TRAN", {"mira": "out", "tstop": "0.002", "inicio": "op"})
    r = simula(k, a, "contraste")
    assert r.contraste.estado == "differs", r.contraste.detalle

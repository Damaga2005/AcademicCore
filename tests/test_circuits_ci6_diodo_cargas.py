# SPDX-License-Identifier: MIT
"""CI-6: cargas del diodo (TT + deplexion CJO) en el transitorio.

Oráculos: ngspice real (`external`, vía el contraste de aplicación) y el
motor rápido en flotante frente al exacto.
"""

from __future__ import annotations

import shutil
from decimal import Decimal as D

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.external


def _diode_cargas():
    c = Circuit("dcarg")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("5 V"),
                              "td": D("1e-6"), "tr": D("1e-9"), "tf": D("1e-9"),
                              "width": D("5e-6"), "period": D("1e-5")}}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "out"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV"),
                     "Tt": q("10 ns"), "Cjo": q("10 pF"), "Vj": q("0.75 V"),
                     "M": q("0.5")}))
    c.add(Component("C1", "C", q("1 nF"), {"1": "out", "2": "0"}))
    return c


@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_tran_diodo_cargas_contra_ngspice():
    from academic_core.application.simulacion_contraste import simula
    r = simula(_diode_cargas(),
               Analisis("TRAN", {"mira": "out", "tstop": "20e-6", "h": "10e-9",
                                 "inicio": "op"}),
               "contraste")
    assert r.contraste.estado == "match", r.contraste.detalle
    assert r.contraste.comparados >= 9


def test_tran_diodo_cargas_rapido_contra_exacto():
    c = _diode_cargas()
    rap = corre(c, Analisis("TRAN", {"mira": "out", "tstop": "20e-6", "h": "2e-9",
                                     "motor": "rapido", "inicio": "op"}))
    ex = corre(c, Analisis("TRAN", {"mira": "out", "tstop": "20e-6", "h": "2e-9",
                                    "motor": "exacto", "inicio": "op"}))
    assert len(rap.puntos) == len(ex.puntos)
    peor = max(abs(float(a[1]) - float(b[1])) for a, b in zip(rap.puntos, ex.puntos))
    assert peor <= 1e-3, f"difieren hasta {peor} V"
# SPDX-License-Identifier: MIT
"""CI-6 §8.13/§9: cargas del BJT (Gummel-Poon) en el transitorio.

Oráculos independientes:

- las fórmulas de carga de deplexión contra integración numérica de C(V)
  con mpmath (la integral no usa la fórmula cerrada bajo prueba);
- el transitorio completo contra **ngspice real** (`external`, vía
  `application.simulacion_contraste`) y contra el motor rápido en flotante
  (`mna.rapido_no_lineal`), que discretiza las mismas cargas por otro camino.
"""

from __future__ import annotations

import shutil
from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

pytestmark = pytest.mark.external


def _params_cargas():
    return {"polarity": "NPN", "Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"),
            "Nf": q("1"), "Nr": q("1"), "Vt": q("25.85 mV"),
            "Cje": q("10 pF"), "Vje": q("0.75 V"), "Mje": q("0.33"),
            "Cjc": q("5 pF"), "Vjc": q("0.75 V"), "Mjc": q("0.33"),
            "Tf": q("0.3 ns"), "Tr": q("10 ns")}


def _ec_cargas():
    c = Circuit("ecgp")
    c.add(Component("V1", "V", q("10 V"), {"+": "vcc", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "bin", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("0.8 V"),
                              "td": D("1e-6"), "tr": D("1e-9"), "tf": D("1e-9"),
                              "width": D("5e-6"), "period": D("1e-5")}}))
    c.add(Component("R1", "R", q("200 kohm"), {"1": "vcc", "2": "b"}))
    c.add(Component("R2", "R", q("50 kohm"), {"1": "b", "2": "0"}))
    c.add(Component("R3", "R", q("2 kohm"), {"1": "vcc", "2": "c"}))
    c.add(Component("R4", "R", q("1 kohm"), {"1": "e", "2": "0"}))
    c.add(Component("R5", "R", q("10 kohm"), {"1": "bin", "2": "b"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "e"},
                    _params_cargas()))
    return c


def test_carga_deplexion_contra_integracion_mpmath():
    from academic_core.domain.circuits.mna.bjt import depletion_charge
    from academic_core.domain.circuits.math.trig import make_context
    ctx = make_context()
    mp.mp.dps = 40
    cjo, vj, m, fc = mp.mpf("10e-12"), mp.mpf("0.75"), mp.mpf("0.33"), mp.mpf("0.5")

    def cap(u):
        if u < fc * vj:
            return cjo * (1 - u / vj) ** (-m)
        return cjo / (1 - fc) ** (1 + m) * (1 - fc * (1 + m) + m * u / vj)

    for vs in ("-5", "-0.5", "0", "0.3", "0.6", "0.9"):
        v = D(vs)
        q_dec, c_dec = depletion_charge(v, D("10e-12"), D("0.75"), D("0.33"),
                                        D("0.5"), ctx)
        esperado = mp.quad(cap, [0, fc * vj, mp.mpf(vs)]) if mp.mpf(vs) > fc * vj else mp.quad(cap, [0, mp.mpf(vs)])
        assert abs(mp.mpf(str(q_dec)) - esperado) <= mp.mpf("1e-30") + abs(
            esperado) * mp.mpf("1e-12"), (vs, q_dec, esperado)
        c_esp = cap(mp.mpf(vs))
        assert abs(mp.mpf(str(c_dec)) - c_esp) <= abs(c_esp) * mp.mpf("1e-12"), (
            vs, c_dec, c_esp)


@pytest.mark.skipif(shutil.which("ngspice") is None, reason="ngspice no está instalado")
def test_tran_bjt_cargas_contra_ngspice():
    from academic_core.application.simulacion_contraste import simula
    r = simula(_ec_cargas(),
               Analisis("TRAN", {"mira": "c", "tstop": "20e-6", "h": "10e-9",
                                 "inicio": "op"}),
               "contraste")
    assert r.contraste.estado == "match", r.contraste.detalle
    assert r.contraste.comparados >= 9


def test_tran_bjt_cargas_rapido_contra_exacto():
    c = _ec_cargas()
    rap = corre(c, Analisis("TRAN", {"mira": "c", "tstop": "20e-6", "h": "10e-9",
                                     "motor": "rapido"}))
    ex = corre(c, Analisis("TRAN", {"mira": "c", "tstop": "20e-6", "h": "10e-9",
                                    "motor": "exacto"}))
    assert len(rap.puntos) == len(ex.puntos)
    peor = max(abs(float(a[1]) - float(b[1])) for a, b in zip(rap.puntos, ex.puntos))
    assert peor <= 1e-3, f"difieren hasta {peor} V"

def test_ac_bjt_cargas_rapido_contra_exacto():
    c = _ec_cargas()
    params = {"f1": "1e3", "f2": "1e8", "n": 6, "fuente": "V2",
              "entrada": "b", "salida": "c"}
    rap = corre(c, Analisis("AC", dict(params, motor="rapido")))
    ex = corre(c, Analisis("AC", dict(params, motor="exacto")))
    assert len(rap.puntos) == len(ex.puntos)
    for (fr, mr), (_fe, me) in zip(rap.puntos, ex.puntos):
        assert abs(float(mr) - float(me)) <= 0.05, (
            f"a {fr} Hz: rápido {mr} dB frente a exacto {me} dB")

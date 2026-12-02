# SPDX-License-Identifier: MIT
"""CI-6 §8.4: barrido DC de un circuito **no lineal** por `corre("DC")`.

Defecto hallado el 2026-12-02 al probar la reanudación: el segundo camino del
barrido DC comparaba los extremos con el OP sellado de CI-1, que solo admite
circuitos lineales, así que `corre("DC")` rehusaba cualquier circuito con un
diodo o un transistor (`UnsupportedElementError`). Ahora, con no lineales, los
extremos se contrastan con el OP no lineal de §8.3 en frío (Newton con
rescates y KCL con ensamblado propio).

Oráculos:
- diodo en serie con R: la forma cerrada con la W de Lambert (mpmath, 40
  cifras), en **cada** punto del barrido, no solo en los extremos;
- MOSFET saturado: la ley cuadrática a mano;
- un OP en frío que cae en otra solución (forzado) hace **rehusar** el barrido
  (no se elige una rama en silencio).

Límites: dos circuitos; el barrido no lineal sigue una rama por arranque en
caliente y no busca otras soluciones (eso es `OP` con `buscar_soluciones`).
"""

from __future__ import annotations

from decimal import Decimal as D

import mpmath as mp
import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_op
from academic_core.domain.circuits.circuits.invariantes import InvarianteRota
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.mna.mosfet import KP_DIM, LAMBDA_DIM
from academic_core.domain.circuits.units import Quantity, parse_quantity as q
from academic_core.domain.circuits.mna.analysis import _unit1

VT = "25.85 mV"


def serie_diodo() -> Circuit:
    c = Circuit("d")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "k"}))
    c.add(Component("D1", "D", None, {"A": "k", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q(VT)}))
    return c


def lambert_vd(V, R=1000, Is="1e-14", n=1):
    mp.mp.dps = 40
    nvt = mp.mpf(n) * mp.mpf("0.02585")
    V, R, Is = mp.mpf(str(V)), mp.mpf(R), mp.mpf(Is)
    i = nvt / R * mp.lambertw(Is * R / nvt * mp.exp((V + Is * R) / nvt)).real - Is
    return V - i * R


def test_diodo_cada_punto_contra_lambert():
    r = corre(serie_diodo(), Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 3,
                                             "paso": "0.25", "mira": ["k"]}))
    assert len(r.puntos) == 13
    for x, y in r.puntos:
        ref = lambert_vd(x)
        assert abs(mp.mpf(str(y)) - ref) <= mp.mpf("1e-9"), (x, y, ref)
    assert "OP no lineal" in r.segundo
    assert any("no lineal en frío" in p.regla for p in r.traza.pasos if p.fase == "VERIFY")


def test_mosfet_saturado_ley_cuadratica():
    c = Circuit("m")
    c.add(Component("V2", "V", q("10 V"), {"+": "dd", "-": "0"}))
    c.add(Component("V3", "V", q("2 V"), {"+": "g", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "dd", "2": "d"}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                    {"polarity": "NMOS", "Kp": Quantity(D("1e-3"), _unit1(KP_DIM)),
                     "Vto": q("1 V"), "Lambda": Quantity(D(0), _unit1(LAMBDA_DIM)),
                     "Phi": q("0.6 V"), "Gamma": q("0")}))
    r = corre(c, Analisis("DC", {"barre": "V3", "desde": "1.5", "hasta": "3", "paso": "0.5",
                                 "mira": ["d"]}))
    for vg, vd in r.puntos:
        idd = D("1e-3") / 2 * (vg - 1) ** 2          # saturado (VDS > VGS − VT en todos)
        assert vd > vg - 1
        assert abs(vd - (10 - 1000 * idd)) < D("1e-9"), (vg, vd)


def test_parametrico_de_rejilla_con_diodo_contra_lambert():
    """El paramétrico de rejilla tenía el mismo defecto (extremos contra CI-1)."""
    r = corre(serie_diodo(), Analisis("PARAM", {"barre": "R1", "desde": 500, "hasta": 2500,
                                                "paso": 500, "mira": ["k"]}))
    assert len(r.puntos) == 5 and "OP no lineal" in r.segundo
    for rr, y in r.puntos:
        ref = lambert_vd(1, R=mp.mpf(str(rr)))
        assert abs(mp.mpf(str(y)) - ref) <= mp.mpf("1e-9"), (rr, y, ref)


def test_otra_solucion_en_frio_hace_rehusar(monkeypatch):
    real = sim_op.op_no_lineal

    def otra(circuito, params, traza):
        sols = real(circuito, params, traza)
        s = sols[0]
        s.tensiones = {k: v + D("0.001") for k, v in s.tensiones.items()}
        return sols
    monkeypatch.setattr(sim_op, "op_no_lineal", otra)
    with pytest.raises(InvarianteRota, match="varias soluciones"):
        corre(serie_diodo(), Analisis("DC", {"barre": "V1", "desde": 0, "hasta": 1,
                                             "paso": "0.5", "mira": ["k"]}))

# SPDX-License-Identifier: MIT
"""CI-6 §8.13: régimen permanente periódico con **líneas ideales** (2026-12-02;
antes se rehusaba: «su estado es toda la historia de TD»).

El disparo añade al estado la historia de cada línea en una rejilla fija de
paso h que cubre el último TD (cuatro valores por instante: v1, i1, v2, i2).
Con los dos motores (el exacto por Branin, desde el 2026-12-02); con un
circuito lineal Φ es afín y Newton acaba en una iteración.

Oráculos (otro camino que el disparo):

- **fasores con la matriz ABCD exacta** de la línea sin pérdidas
  (A = D = cos θ, B = jZ0·sen θ, C = j·sen θ/Z0, θ = ωTD) para una fuente
  senoidal con carga RC: la salida en régimen permanente es
  ``V0·RL/(Rg + RL) + |H|·sen(ωt + ∠H)``. El error que queda es el del
  trapecio, O(h²);
- **fuerza bruta**: con un pulso periódico y terminaciones desadaptadas, 200
  periodos desde reposo con el mismo motor y paso (los rebotes se apagan como
  (Γg·ΓL)^k) dan el mismo estado de la línea y de la salida.

Límites: dos circuitos; si TD no es múltiplo de h, la historia se interpola
(como en el propio motor) y TR contra TR/2 acota ese error.
"""

from __future__ import annotations

import cmath
import math
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import sim_transitorio as ST
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
from academic_core.domain.circuits.units import parse_quantity as q

sys.path.insert(0, str(Path(__file__).parent))
from test_circuits_ci6_linea_ideal import _u  # noqa: E402

F = D(25_000_000)
T = 1 / F                      # 40 ns: ocho veces TD
TD = "5e-9"


def senoidal(con_c=True) -> Circuit:
    c = Circuit("linea-seno")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "sine", "vo": q("2 V"), "va": q("1 V"), "freq": F,
                              "td": D(0)}}, {}))
    c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "b", "0", 50, TD))
    c.add(Component("R2", "R", q("100 ohm"), {"1": "b", "2": "0"}))
    if con_c:
        c.add(Component("C1", "C", q("10 pF"), {"1": "b", "2": "0"}))
    return c


def pulso() -> Circuit:
    c = Circuit("linea-pulso")
    c.add(Component("V1", "V", q("0 V"), {"+": "s", "-": "0"},
                    {"wave": {"type": "pulse", "v1": q("0 V"), "v2": q("1 V"), "td": D(0),
                              "tr": D("1e-9"), "tf": D("1e-9"), "width": D("1.5e-8"),
                              "period": T}}, {}))
    c.add(Component("R1", "R", q("25 ohm"), {"1": "s", "2": "a"}))
    c.add(_u("Z1", "a", "0", "b", "0", 50, TD))
    c.add(Component("R2", "R", q("200 ohm"), {"1": "b", "2": "0"}))
    return c


def test_senoidal_con_carga_rc_contra_fasores_abcd():
    r = corre(senoidal(), Analisis("TRAN", {"mira": "b", "estacionario": str(T), "h": "1e-10"}))
    e = r.medidas["estacionario"]
    assert e["iteraciones"] <= 1 and e["lineas"] == ["Z1"]
    assert e["dimension"] == 1 + 4 * (50 + 2)        # C1 y 52 instantes de la línea
    assert e["residuo"] <= ST.TOL_PERIODICO and e["cierre"] <= ST.TOL_PERIODICO * 10
    assert r.medidas["motor"] == "rapido" and r.segundo == "TR contra TR/2"
    w = 2 * math.pi * float(F)
    th, z0 = w * float(D(TD)), 50.0
    a_, b_ = math.cos(th), 1j * z0 * math.sin(th)
    c_, d_ = 1j * math.sin(th) / z0, math.cos(th)
    zl = 1 / (1 / 100 + 1j * w * 10e-12)
    h = 1 / ((a_ + b_ / zl) + 25 * (c_ + d_ / zl))
    peor = max(abs(float(v) - (2 * 100 / 125 + abs(h) * math.sin(w * float(t) + cmath.phase(h))))
               for t, v in r.puntos)
    assert peor < 5e-6, peor                          # error del trapecio con h = T/400


def test_pulso_periodico_contra_fuerza_bruta():
    c = pulso()
    h = D("1e-10")
    p = ST.estacionario(c, T, h=h, motor="rapido")
    assert p["iteraciones"] <= 1 and set(p["lineas"]) == {"Z1"}
    # Γg = −1/3, ΓL = 3/5: (Γg·ΓL)^k = 0,2^k; 200 periodos son 1600 viajes de ida y vuelta
    bruta = ST.integra(c, tstop=T * 200, h=h, motor="rapido")
    plant = ST._plantillas_lineas(c, h)
    xb = ST._vector(bruta["estado_final"], [], plant, T * 200)
    xp = ST._vector(p["lineas"], [], plant, D(0))
    assert len(xb) == len(xp) > 0
    assert max(abs(a - b) for a, b in zip(xp, xb)) < D("1e-9")


def test_sin_condensador_el_estado_es_solo_la_linea():
    p = ST.estacionario(senoidal(con_c=False), T, h=D("1e-10"), motor="rapido")
    assert p["estado"] == {} and p["dimension"] == 4 * 52 and p["iteraciones"] <= 1


def test_motor_exacto_igual_que_el_rapido():
    """2026-12-02: antes se rehusaba con el exacto; ahora la línea va por Branin."""
    a = ST.estacionario(senoidal(), T, h=D("1e-10"), motor="exacto")
    b = ST.estacionario(senoidal(), T, h=D("1e-10"), motor="rapido")
    assert abs(a["estado"]["C1"] - b["estado"]["C1"]) < D("1e-9")


def test_historia_de_linea_mal_formada_se_rehusa():
    with pytest.raises(EntradaInvalida, match="historia de una línea"):
        ST.integra(senoidal(), tstop=T, h=D("1e-10"), motor="rapido",
                   ic={"Z1": ((0.0, -1.0), (1.0,), (0.0,), (0.0,), (0.0,))})

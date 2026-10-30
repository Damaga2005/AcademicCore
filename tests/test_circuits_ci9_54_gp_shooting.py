# SPDX-License-Identifier: MIT
"""Gummel–Poon en más circuitos y contra el shooting (gate CI9-54).

CI9-53 §3 contrastó el GP con ngspice en **un** Colpitts. Aquí, tres: ese (`base`) y dos
nuevos (`A`, `B`: otros L, C1, C2, R, I, β y parámetros GP: TF, CJE, CJC, RB, RBM, IRB). Se
comparan el Floquet GP del dominio (balance armónico, 12 armónicos) y el shooting en el
tiempo (`circuits_shooting.colpitts_gp`, que escribe las ecuaciones de ngspice, no las del
dominio: sin truncación) y, en régimen, ngspice 42 con el `.model` nativo
(`test_circuits_ci9_54_ngspice`).

Los valores del dominio y del shooting son medidos (comandos y tiempos en
`GATE-CIRCUITS-LAB-CI9-54.md` §2); aquí se repite el cálculo (`slow`) y se afirma contra
ellos y contra la otra vía.

Umbral lineal del squegging, CE crítico (F):

| circuito | dominio 12 arm.     | dominio 16 arm.     | shooting, ctes. ngspice | shooting, CODATA     |
|----------|---------------------|---------------------|-------------------------|----------------------|
| base     | 5,06416851756112e-7 | 5,064264610825336e-7| 5,06424062039347e-7     | 5,064252123141803e-7 |
| A        | 4,931014215109954e-7| 4,930997008584701e-7| 4,93096226654077e-7     | 4,930972866477945e-7 |
| B        | 6,956961264160812e-7| (no medido)         | 6,956922161173978e-7    | 6,956960860244399e-7 |

El dominio frente al shooting con CODATA: 12 arm. −1,65e-5 (base), +8,4e-6 (A), +5,7e-8 (B);
16 arm. +2,5e-6 (base), +4,9e-6 (A). El error cae al subir K (truncación), sin cota.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_shooting as S  # noqa: E402

from academic_core.domain.engineering.circuits import osciladores_rf_gp as G  # noqa: E402
from academic_core.domain.engineering.circuits.contrato import con_precision  # noqa: E402
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts  # noqa: E402

CASOS = {
    "base": dict(c=dict(l=10e-6, c1=1e-9, c2=4e-9, rc=1000.0, i=1e-3, beta=100.0), vcb="14.01",
                 par=dict(is_=1e-15, tf=0.4e-9, cje=20e-12, cjc=8e-12, rb=100.0, rbm=10.0, irb=1e-4),
                 dominio=5.06416851756112e-07, camino=(2e-7, 4e-7)),
    "A": dict(c=dict(l=10e-6, c1=1e-9, c2=4e-9, rc=1000.0, i=1e-3, beta=150.0),
              vcb="14.00666666666667",
              par=dict(is_=1e-15, tf=0.8e-9, cje=10e-12, cjc=4e-12, rb=50.0, rbm=5.0, irb=5e-5),
              dominio=4.931014215109954e-07, camino=(2e-7, 4e-7)),
    "B": dict(c=dict(l=6.322e-6, c1=0.8732e-9, c2=3.839e-9, rc=778.2, i=0.6866e-3, beta=100.0),
              vcb="14.47253",
              par=dict(is_=1e-15, tf=0.3e-9, cje=15e-12, cjc=6e-12, rb=80.0, rbm=8.0, irb=2e-4),
              dominio=6.956961264160812e-07, camino=(2e-7, 5e-7)),
}
# shooting (Radau 1e-10) con las constantes CODATA del dominio
_SHOOTING_CODATA = {"A": 4.930972866477945e-07, "B": 6.956960860244399e-07}
# base (5,064252123141803e-7) no se repite aquí: ~17 min por órbita de continuación.


def _pasos_gp(k: dict, camino: tuple, *, ngspice: bool):
    """Devuelve `paso(ce)`: σ del exponente dominante (sin el de fase), con la órbita de
    cada CE por continuación (primero se recorre `camino` desde un transitorio en CE₀)."""
    c, par = k["c"], k["par"]
    per = 2 * math.pi * math.sqrt(c["l"] * c["c1"] * c["c2"] / (c["c1"] + c["c2"]))
    x = S.asienta(S.colpitts_gp(**c, ce=camino[0], par=par, ngspice=ngspice),
                  S.punto_inicial_colpitts_gp(i=c["i"], beta=c["beta"], rc=c["rc"], par=par,
                                              ngspice=ngspice), 800 * per)
    est = {"x": x, "T": per}

    def paso(ce_):
        s = S.colpitts_gp(**c, ce=ce_, par=par, ngspice=ngspice)
        xx, t, phi = S.orbita(s, est["x"], est["T"], escala=np.maximum(np.abs(est["x"]), 1e-3),
                              tol=1e-8, metodo="Radau", rtol=1e-10, atol=1e-14)
        est["x"], est["T"] = xx, t
        return S.mayor_sin_fase(S.exponentes(phi, t)).real
    for ce_ in camino:
        paso(ce_)
    return paso


@pytest.mark.slow
@pytest.mark.parametrize("nombre", ["A", "B"])
def test_floquet_gp_umbral_del_dominio_en_circuito_nuevo(nombre):
    k = CASOS[nombre]
    c, par = k["c"], k["par"]
    with con_precision():
        osc = disena_colpitts(repr(c["l"]), repr(c["c1"]), repr(c["c2"]))
    e = G.floquet_gummel_poon(osc, repr(c["rc"]), repr(c["i"]), "4.7e-7",
                              modelo=G.ModeloGP(vcb=k["vcb"], **{a: repr(v) for a, v in par.items()}),
                              beta=repr(c["beta"]), r_base="1000", cb="100e-9",
                              armonicos=12, puntos=256)
    malas = [t for t, ok, _d in e.verificacion if not ok]
    assert not malas, malas
    assert e.estable is True
    assert abs(float(e.ce_critica) / k["dominio"] - 1) < 1e-9


@pytest.mark.slow
@pytest.mark.parametrize("nombre", ["A", "B"])
def test_shooting_gp_umbral_frente_al_dominio(nombre):
    """El umbral del dominio (12 armónicos) frente al del shooting con las mismas constantes
    (CODATA): σ cambia de signo entre CE·(1 − 5e-5) y CE·(1 + 5e-5) del shooting y el dominio
    queda a < 2·10⁻⁵ de él (A: +8,4·10⁻⁶; B: +5,7·10⁻⁸)."""
    k = CASOS[nombre]
    ref = _SHOOTING_CODATA[nombre]
    paso = _pasos_gp(k, k["camino"] + (0.9 * ref,), ngspice=False)
    s_bajo, s_alto = paso(ref * (1 - 5e-5)), paso(ref * (1 + 5e-5))
    assert s_bajo < 0 < s_alto, (s_bajo, s_alto)
    # secante en ± 5e-5: el cruce
    cruce = ref * (1 - 5e-5) + (-s_bajo) * (2 * 5e-5 * ref) / (s_alto - s_bajo)
    assert abs(cruce / ref - 1) < 2e-6, cruce / ref - 1          # el valor guardado es ése
    assert abs(k["dominio"] / cruce - 1) < 2e-5, k["dominio"] / cruce - 1

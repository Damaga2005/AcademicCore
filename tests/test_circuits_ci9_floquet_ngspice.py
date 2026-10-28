# SPDX-License-Identifier: MIT
"""Floquet y el umbral lineal contra ngspice 42 (gate CI9-50, ``external``).

* Hartley: con el paso de ngspice más fino, la tasa de la envolvente a
  8,3 nF converge a la de Floquet (−7190,4 1/s), no a la del promediado
  (−8233 1/s): la causa del desfase del CI9-49 es el promediado de primer
  orden (más ~60 1/s del paso de 100 puntos por ciclo de ngspice).
* Pierce: el umbral lineal (polo de la envolvente tras una rampa de CE,
  `circuits_umbral_lineal_ngspice.polo_pierce`) frente a Floquet.
* El umbral lineal en cinco circuitos más (Colpitts con 0,5 y 2 mA, Pierce
  con C1 = C2 = 150 pF y con 60 µA, Hartley con 0,13 mA).
* El Colpitts con C1 = C2 = 2 nF, que Floquet (12 armónicos) da inestable
  con CE = 0,4 µF: ngspice deja el ciclo límite.

Los umbrales de ngspice se interpolan linealmente entre dos CE a ambos lados
(±1 %): el error de esa interpolación es del orden de 2·10⁻⁴ (con Floquet,
interpolar entre 37 y 38 nF en el Pierce da +0,018 %).
"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import (
    disena_colpitts,
    disena_cristal,
    disena_hartley,
)

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_umbral_lineal_ngspice as U  # noqa: E402

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]

# Floquet del Hartley a 8,3 nF (afirmado contra el dominio en test_circuits_ci9_floquet).
_SIGMA_F, _FENV_F = -7190.4413750547, 42701.809751
_SIGMA_PROMEDIADO = -8233.0


def test_hartley_la_tasa_converge_a_floquet():
    errores = []
    for ppc in (100, 800, 3200):
        s, f, r, pre = U.polo_hartley(8.3e-9, ppc=ppc)
        assert r < 0.02 and pre < 1e-3, (ppc, r, pre)
        errores.append((s / _SIGMA_F - 1, f / _FENV_F - 1))
        print(f"ppc {ppc}: σ {s:.6g} 1/s ({s / _SIGMA_F - 1:+.3%}), f {f:.7g} Hz "
              f"({f / _FENV_F - 1:+.2e})")
    # 100: +0,85 %; 800: +0,10 %; 3200: +0,05 % (y la frecuencia, −2,8e-4 → −2,5e-5)
    assert abs(errores[2][0]) < abs(errores[1][0]) < abs(errores[0][0])
    assert abs(errores[2][0]) < 1.5e-3 and abs(errores[2][1]) < 5e-5
    # el promediado queda un 14 % por debajo: no es error del paso
    assert _SIGMA_PROMEDIADO / s - 1 > 0.13


def _pierce(ce, i="4e-5", c="100e-12", **kw):
    with con_precision():
        osc = disena_cristal("25e-3", "1e-12", "5e-12", "160")
    return R.estabilidad_amplitud(osc, "2000", i, ce, beta="1e5", r_base="1e6",
                                  temperatura="300.15", modelo="floquet",
                                  cristal=(c, c, "160"), **kw)


def test_pierce_umbral_lineal_y_envolvente():
    # ngspice (exploración): σ = −685, −231, +183, +609 1/s en 36, 37, 38 y
    # 39 nF; cruce 37,557 nF. Floquet 37,521 nF; promediado 38,33 nF.
    s_a, f_a, r_a = U.polo_pierce(3.7e-8)
    s_b, f_b, r_b = U.polo_pierce(3.8e-8)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(3.7e-8, s_a, 3.8e-8, s_b)
    e = _pierce("3.6e-8")
    assert all(ok for _t, ok, _d in e.verificacion)
    fl, prom = float(e.ce_critica), float(e.ce_critica_promediado)
    print(f"Pierce: umbral ngspice {ng:.6e}; Floquet {fl / ng - 1:+.3%}; promediado "
          f"{prom / ng - 1:+.3%}")
    assert abs(fl / ng - 1) < 2e-3
    assert prom / ng - 1 > 0.015
    s_c, f_c, r_c = U.polo_pierce(3.6e-8)
    p = max((p for p in e.polos if p.im > 0), key=lambda z: z.re)
    sf, ff = float(p.re), float(p.im) / (2 * math.pi)
    print(f"36 nF: ngspice σ {s_c:.5g} 1/s, {f_c:.6g} Hz; Floquet {sf:.5g} 1/s, {ff:.6g} Hz")
    assert r_c < 0.02 and abs(s_c / sf - 1) < 0.02 and abs(f_c / ff - 1) < 1e-3


def _colpitts(i, ce, **kw):
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
    return R.estabilidad_amplitud(osc, "1000", i, ce, cb="100e-9", r_base="1000", beta="1e5",
                                  temperatura="300.15", modelo="floquet", **kw)


def _hartley(i, ce):
    with con_precision():
        osc = disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")
    return R.estabilidad_amplitud(osc, "1000", i, ce, beta="1e5", temperatura="300.15",
                                  modelo="floquet", barrido_ce=("1e-9", "1e-6"),
                                  armonicos=12, puntos=256)


# (nombre, Floquet, (CE_a, CE_b), polo de ngspice). Exploración (ngspice frente
# a Floquet): +0,023 %, +0,037 %, +0,037 %, +0,038 %, +0,015 %.
_CASOS = [
    ("colpitts_0.5mA", lambda: _colpitts("5e-4", "5.1e-7"), (5.10e-7, 5.25e-7),
     lambda ce: U.polo_colpitts(ce, 1700, i=5e-4)[:3]),
    ("colpitts_2mA", lambda: _colpitts("2e-3", "4.47e-7", armonicos=10), (4.47e-7, 4.61e-7),
     lambda ce: U.polo_colpitts(ce, 2500, i=2e-3, patada=1e-4, salto=200)[:3]),
    ("pierce_150pF", lambda: _pierce("6.36e-8", c="150e-12"), (6.36e-8, 6.55e-8),
     lambda ce: U.polo_pierce(ce, 2500, c1=150e-12, c2=150e-12)),
    ("pierce_60uA", lambda: _pierce("3.11e-8", i="6e-5", armonicos=8), (3.11e-8, 3.20e-8),
     lambda ce: U.polo_pierce(ce, 4300, i=6e-5)),
    ("hartley_0.13mA", lambda: _hartley("1.3e-4", "7.5e-9"), (7.5e-9, 7.55e-9),
     lambda ce: U.polo_hartley(ce, 50e3, i=1.3e-4, patada=5e-6)[:3]),
]


@pytest.mark.parametrize("nombre, floquet, ces, polo", _CASOS, ids=[c[0] for c in _CASOS])
def test_umbral_lineal_en_mas_circuitos(nombre, floquet, ces, polo):
    s_a, _f, r_a = polo(ces[0])
    s_b, _f, r_b = polo(ces[1])
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(ces[0], s_a, ces[1], s_b)
    e = floquet()
    malas = [t for t, ok, _d in e.verificacion if not ok]
    assert not malas, malas
    fl, prom = float(e.ce_critica), float(e.ce_critica_promediado)
    print(f"{nombre}: σ {s_a:.4g}, {s_b:.4g} 1/s; umbral ngspice {ng:.6e}; Floquet "
          f"{fl / ng - 1:+.3%}; promediado {prom / ng - 1:+.3%}")
    assert abs(fl / ng - 1) < 2e-3


def test_colpitts_c1_igual_c2_deja_el_ciclo_limite():
    with con_precision():
        osc = disena_colpitts("10e-6", "2e-9", "2e-9")
    e = R.estabilidad_amplitud(osc, "1000", "1e-3", "4e-7", cb="100e-9", r_base="1000",
                               beta="1e5", temperatura="300.15", modelo="floquet",
                               armonicos=12, puntos=256)
    assert all(ok for _t, ok, _d in e.verificacion)
    assert e.estable is False
    assert max(p.re for p in e.polos) > 1e5          # exponente real rápido
    # ngspice: con 0,4 µF el colector baja de 0 V (fuera del ciclo del balance,
    # amplitud de base de ~1 V con 10 nF); con 10 nF la oscilación es regular.
    _t, vb, vc = U.colpitts(4e-7, i=1e-3, c1=2e-9, c2=2e-9, ce_fijo=True, tk=3000, ciclos=3600)
    _t2, vb2, vc2 = U.colpitts(1e-8, i=1e-3, c1=2e-9, c2=2e-9, ce_fijo=True, tk=3000, ciclos=3600)
    print(f"0,4 µF: vb {vb.min():.3g}…{vb.max():.3g} V, vc mín {vc.min():.3g} V; "
          f"10 nF: vb {vb2.min():.3g}…{vb2.max():.3g} V")
    assert vc.min() < 0 and vb.min() < -5
    assert vc2.min() > 10 and abs(vb2.max() + vb2.min()) < 0.1

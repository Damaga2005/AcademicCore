# SPDX-License-Identifier: MIT
"""Gate CI9-53 contra ngspice 42 (``external``).

1. **Gummel–Poon nativo** (`circuits_gp_ngspice`: `RB`, `RBM`, `IRB`, `CJE`,
   `CJC`, `TF` en el `.model`, β = 100) frente a `osciladores_rf_gp`:
   amplitud y frecuencia de `v(b) − v(e)` en régimen (1600 puntos por ciclo)
   y umbral lineal del squegging.
2. **rbb en el promediado con β = 100**: el factor de banda base
   `1/(1 + c_v·rbb/β)` frente al umbral de ngspice (RB del modelo y CJE, CJC
   con MJ = 0, que en ngspice son constantes).
3. **Familia muestreada** (`random.Random(53)`; CI9-53 §4): umbral lineal de
   Floquet frente a ngspice en circuitos que no estaban entre los 11 medidos.

Exploración (100 puntos por ciclo salvo donde se dice):
* GP, CE = 0,2 µF: |V1| 0,451800 / 0,451942 / 0,451960 V y f 1777726,5 /
  1777773,4 / 1777806,1 Hz con 100 / 400 / 1600 ppc; el balance GP
  (12 armónicos) 0,451961 V y 1777808,8 Hz.
* GP: σ = −116,3 y +117,0 1/s en 0,50135 y 0,51148 µF: umbral 0,506401 µF;
  Floquet GP 0,506417 µF (+0,003 %).
* rbb 100 Ω, Cπ 20 pF, Cμ 2 pF, β = 100: σ = −114,1 y +107,4 1/s en 0,5046 y
  0,5148 µF: umbral 0,509856 µF.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("numpy")
pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_gp_ngspice as N  # noqa: E402
import circuits_umbral_lineal_ngspice as U  # noqa: E402

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]

_P = dict(is_="1e-15", tf="0.4e-9", cje="20e-12", cjc="8e-12", rb="100", rbm="10", irb="1e-4")
# Del dominio (afirmados en test_circuits_ci9_53_gp y test_circuits_ci9_53_rbb).
# `floquet` con rbb y β = 100 falla cerrado en este circuito (dos filas: un
# exponente que sigue a un polo rápido del promediado): solo informativo.
_GP_V1, _GP_F = 0.4519612240461256, 1777808.7725963176
_GP_UMBRAL = 5.06416851756112e-7
_RBB100 = dict(floquet=5.09717101490594e-7, balance=5.09508784924402e-7,
               balance_sin_factor=5.08299215912617e-7, descriptiva=4.97023872524681e-7)


def test_gp_amplitud_y_frecuencia():
    t, vb, ve, _vc = N.colpitts(2e-7, par=_P, beta=100, ciclos=8000, desde=7000, ppc=1600)
    v1, f, _m, deriva = N.fundamental(t, vb - ve)
    print(f"GP 1600 ppc: |V1| = {v1:.7f} V, f = {f:.2f} Hz; dominio {_GP_V1 / v1 - 1:+.2e}, "
          f"{_GP_F / f - 1:+.2e}")
    assert deriva < 1e-6                                   # en régimen
    assert abs(_GP_V1 / v1 - 1) < 1e-5 and abs(_GP_F / f - 1) < 1e-5


def test_gp_umbral_del_squegging():
    s_a, _fa, r_a = N.polo(5.0135e-7, 1755, par=_P, beta=100, ce0=3e-7)
    s_b, _fb, r_b = N.polo(5.1148e-7, 1755, par=_P, beta=100, ce0=3e-7)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(5.0135e-7, s_a, 5.1148e-7, s_b)
    print(f"GP: σ {s_a:.4g}, {s_b:.4g} 1/s; umbral ngspice {ng:.6e}; Floquet GP "
          f"{_GP_UMBRAL / ng - 1:+.3%}")
    assert abs(_GP_UMBRAL / ng - 1) < 1e-3


def test_rbb_beta_100_factor_de_banda_base():
    par = dict(rb="100", cje="20e-12", mje="0", cjc="2e-12", mjc="0")
    s_a, _fa, r_a = N.polo(5.046e-7, 1755, par=par, beta=100, ce0=3e-7)
    s_b, _fb, r_b = N.polo(5.148e-7, 1755, par=par, beta=100, ce0=3e-7)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(5.046e-7, s_a, 5.148e-7, s_b)
    err = {k: v / ng - 1 for k, v in _RBB100.items()}
    print(f"rbb β = 100: umbral ngspice {ng:.6e}; " + ", ".join(f"{k} {v:+.3%}" for k, v in err.items()))
    assert abs(err["balance"]) < 1e-3
    assert abs(err["balance_sin_factor"]) > 2 * abs(err["balance"])


# -- 3. familia muestreada (random.Random(53); los que este método mide) ---------------
# Sin medida: nº 0 (ngspice aborta: «timestep too small» en el multiplicador de
# capacidad), nº 2 y nº 4 (el modo que manda es real y rápido, ~1e4 1/s: tras la
# rampa ya decayó y la envolvente es ruido; residuo del ajuste ~1).
_FAMILIA = [
    (1, dict(tipo="colpitts", l=1.029e-05, c1=1.255e-09, c2=4.685e-09, i=0.001643, rc=725.4),
     6, 5.153331776447312e-07),
    (3, dict(tipo="colpitts", l=6.322e-06, c1=8.732e-10, c2=3.839e-09, i=0.0006866, rc=778.2),
     6, 6.409490521764327e-07),
    (5, dict(tipo="colpitts", l=5.397e-06, c1=8.064e-10, c2=3.012e-09, i=0.001279, rc=941.2),
     10, 4.452108611214583e-07),
    (6, dict(tipo="pierce", c1=9.509e-11, c2=8.103e-11, i=5.037e-05), 6, 3.594102672105543e-08),
    (7, dict(tipo="pierce", c1=1.24e-10, c2=9.572e-11, i=5.241e-05), 6, 4.562031619121633e-08),
    (8, dict(tipo="pierce", c1=7.996e-11, c2=8.785e-11, i=5.853e-05), 10, 2.609162312561263e-08),
]


@pytest.mark.parametrize("idx, c, armonicos, umbral", _FAMILIA, ids=[str(f[0]) for f in _FAMILIA])
def test_familia_umbral_floquet_frente_a_ngspice(idx, c, armonicos, umbral):
    import math

    from academic_core.domain.engineering.circuits import osciladores_rf_real as R
    from academic_core.domain.engineering.circuits.contrato import con_precision
    from academic_core.domain.engineering.circuits.osciladores import (
        disena_colpitts,
        disena_cristal,
    )
    with con_precision():
        if c["tipo"] == "colpitts":
            osc = disena_colpitts(repr(c["l"]), repr(c["c1"]), repr(c["c2"]))
        else:
            osc = disena_cristal("25e-3", "1e-12", "5e-12", "160")
    if c["tipo"] == "colpitts":
        e = R.estabilidad_amplitud(osc, repr(c["rc"]), repr(c["i"]), "4.7e-7", cb="100e-9",
                                   r_base="1000", beta="1e5", temperatura="300.15",
                                   modelo="floquet", armonicos=armonicos,
                                   puntos=128 if armonicos == 6 else 256)
    else:
        e = R.estabilidad_amplitud(osc, "2000", repr(c["i"]), "3.6e-8", r_base="1e6", beta="1e5",
                                   temperatura="300.15", modelo="floquet",
                                   cristal=(repr(c["c1"]), repr(c["c2"]), "160"),
                                   armonicos=armonicos, puntos=128 if armonicos == 6 else 256)
    assert e.estable is not None, [t for t, ok, _d in e.verificacion if not ok]
    assert abs(float(e.ce_critica) / umbral - 1) < 1e-9
    dom = max(e.polos, key=lambda z: z.re)
    f_env = abs(float(dom.im)) / (2 * math.pi)
    ca, cb = umbral * 0.99, umbral * 1.01
    if c["tipo"] == "colpitts":
        kw = dict(i=c["i"], l=c["l"], c1=c["c1"], c2=c["c2"], rc=c["rc"], ce0=0.6 * umbral)
        s_a, _f, r_a, _i = U.polo_colpitts(ca, f_env, **kw)
        s_b, _f, r_b, _i = U.polo_colpitts(cb, f_env, **kw)
    else:
        kw = dict(i=c["i"], c1=c["c1"], c2=c["c2"], ce0=0.6 * umbral)
        s_a, _f, r_a = U.polo_pierce(ca, f_env, **kw)
        s_b, _f, r_b = U.polo_pierce(cb, f_env, **kw)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(ca, s_a, cb, s_b)
    print(f"familia {idx}: umbral ngspice {ng:.6e}; Floquet {umbral / ng - 1:+.3%}")
    assert abs(umbral / ng - 1) < 2e-3

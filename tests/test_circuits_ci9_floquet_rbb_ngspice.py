# SPDX-License-Identifier: MIT
"""Floquet con rbb, Cπ y Cμ contra ngspice 42 (gate CI9-52, ``external``).

ngspice con los mismos parásitos (`circuits_umbral_lineal_ngspice.transistor`):
resistencia `RBB` explícita de la base a la base interna y Cπ, Cμ lineales
en ella (no CJE/CJC, que dependen de la tensión). El umbral lineal se mide
como en el CI9-50 (polo de la envolvente tras la rampa de CE, interpolado
entre dos CE a ambos lados).

Exploración (100 puntos por ciclo):
* Colpitts 1 mA, rbb 100 Ω, Cπ 20 pF, Cμ 2 pF: σ = −220,6, −83,3, +67,1,
  +221,5 1/s en 0,47…0,485 µF; cruce 0,47777 µF. Floquet (12 armónicos)
  0,477632 µF; sin rbb (solo Cπ, Cμ) 0,474993 µF.
* Pierce 40 µA, rbb 200 Ω, Cπ 10 pF, Cμ 1 pF: σ = −410,2, −77,3, +239,1,
  +532,8 1/s en 40…43 nF; cruce 41,244 nF. Floquet 41,2334 nF; sin rbb
  42,1047 nF.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts, disena_cristal

pytest.importorskip("numpy")
pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_umbral_lineal_ngspice as U  # noqa: E402

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]

_PC = dict(rbb=100, cpi=20e-12, cmu=2e-12)
_PP = dict(rbb=200, cpi=10e-12, cmu=1e-12)
# Floquet del dominio (afirmados en test_circuits_ci9_floquet_rbb y aquí abajo).
_COLPITTS_RBB, _COLPITTS_SIN = 4.77632135190028e-7, 4.74993062017828e-7
_PIERCE_RBB, _PIERCE_SIN = 4.12334289533525e-8, 4.21047027433029e-8


def test_colpitts_con_rbb_cpi_cmu():
    s_a, f_a, r_a, _i = U.polo_colpitts(4.75e-7, 2000, i=1e-3, par=_PC)
    s_b, f_b, r_b, _i = U.polo_colpitts(4.8e-7, 2000, i=1e-3, par=_PC)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(4.75e-7, s_a, 4.8e-7, s_b)
    print(f"Colpitts: σ {s_a:.4g}, {s_b:.4g} 1/s; umbral ngspice {ng:.6e}; Floquet "
          f"{_COLPITTS_RBB / ng - 1:+.3%}; sin rbb {_COLPITTS_SIN / ng - 1:+.3%}")
    assert abs(_COLPITTS_RBB / ng - 1) < 1e-3
    assert _COLPITTS_SIN / ng - 1 < -4e-3               # sin rbb queda fuera
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
    sin = R.estabilidad_amplitud(osc, "1000", "1e-3", "4.7e-7", cb="100e-9", r_base="1000",
                                 beta="1e5", cpi="20e-12", cmu="2e-12", temperatura="300.15",
                                 modelo="floquet")
    assert all(ok for _t, ok, _d in sin.verificacion)
    assert abs(float(sin.ce_critica) / _COLPITTS_SIN - 1) < 1e-9


def test_colpitts_con_rbb_paso_de_ngspice():
    # 400 puntos por ciclo frente a 100: el umbral se mueve −2,7e-4 (exploración).
    cruces = []
    for ppc in (100, 400):
        s_a, _f, r_a, _i = U.polo_colpitts(4.75e-7, 2000, i=1e-3, par=_PC, ppc=ppc)
        s_b, _f, r_b, _i = U.polo_colpitts(4.8e-7, 2000, i=1e-3, par=_PC, ppc=ppc)
        assert r_a < 0.05 and r_b < 0.05, (ppc, r_a, r_b)
        cruces.append(U.cruce_cero(4.75e-7, s_a, 4.8e-7, s_b))
    print(f"Colpitts con rbb: umbral 100 ppc {cruces[0]:.6e}, 400 ppc {cruces[1]:.6e} "
          f"({cruces[1] / cruces[0] - 1:+.2e}); Floquet {_COLPITTS_RBB / cruces[1] - 1:+.3%}")
    assert abs(cruces[1] / cruces[0] - 1) < 5e-4
    assert abs(_COLPITTS_RBB / cruces[1] - 1) < 1e-3


def test_pierce_con_rbb_cpi_cmu():
    s_a, f_a, r_a = U.polo_pierce(4.1e-8, 3000, par=_PP)
    s_b, f_b, r_b = U.polo_pierce(4.2e-8, 3000, par=_PP)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(4.1e-8, s_a, 4.2e-8, s_b)
    print(f"Pierce: σ {s_a:.4g}, {s_b:.4g} 1/s; umbral ngspice {ng:.6e}; Floquet "
          f"{_PIERCE_RBB / ng - 1:+.3%}; sin rbb {_PIERCE_SIN / ng - 1:+.3%}")
    assert abs(_PIERCE_RBB / ng - 1) < 1e-3
    assert _PIERCE_SIN / ng - 1 > 1e-2                  # sin rbb queda fuera
    with con_precision():
        cr = disena_cristal("25e-3", "1e-12", "5e-12", "160")
    sin = R.estabilidad_amplitud(cr, "2000", "4e-5", "3.6e-8", r_base="1e6", beta="1e5",
                                 cpi="10e-12", cmu="1e-12", temperatura="300.15",
                                 modelo="floquet", cristal=("100e-12", "100e-12", "160"))
    assert all(ok for _t, ok, _d in sin.verificacion)
    assert abs(float(sin.ce_critica) / _PIERCE_SIN - 1) < 1e-9

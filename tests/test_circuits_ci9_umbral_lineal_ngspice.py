# SPDX-License-Identifier: MIT
"""El umbral **lineal** del squegging del Colpitts en ngspice 42 (gate CI9-49, ``external``).

Hasta el CI9-48 solo había horquillas medidas desde el arranque (frontera de
la cuenca). Aquí se mide el polo lento de la envolvente en el régimen con un
CE que sube despacio desde un valor estable (`circuits_umbral_lineal_ngspice`)
y se interpola dónde su parte real cruza cero. Se contrasta con
`estabilidad_amplitud` (balance y descriptiva): el umbral, la tasa y la
frecuencia de la envolvente. Con RE = 600 Ω el umbral lineal queda por encima
de la horquilla del arranque: entre ambos, el régimen es estable y el arranque
acaba en ráfagas (coexistencia: bifurcación subcrítica).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts

np = pytest.importorskip("numpy")
pytest.importorskip("scipy")
sys.path.insert(0, str(Path(__file__).parent))
import circuits_umbral_lineal_ngspice as U  # noqa: E402

_NGSPICE = shutil.which("ngspice_con") or shutil.which("ngspice")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_NGSPICE is None, reason="ngspice no está instalado")]


def _e(i, ce, modelo, re=None):
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
    return R.estabilidad_amplitud(osc, "1000", i, ce, cb="100e-9", r_base="1000", beta="1e5",
                                  r_emisor=re, temperatura="300.15", modelo=modelo)


def _par(e):
    p = max((p for p in e.polos if p.im != 0), key=lambda z: z.re)
    return float(p.re), abs(float(p.im)) / (2 * np.pi)


def test_el_multiplicador_de_capacidad_es_un_condensador():
    # El mismo Colpitts con CE = 0,45 µF real o 0,3 µF + multiplicador (k
    # fijo desde t = 0), desde el arranque: el polo de la envolvente y la
    # amplitud coinciden (las formas de onda no se comparan punto a punto: un
    # desfase mínimo del arranque se arrastra).
    s_f, f_f, r_f, i_f = U.polo_colpitts(4.5e-7, 2000, i=1e-3, ce_fijo=True)
    s_m, f_m, r_m, i_m = U.polo_colpitts(4.5e-7, 2000, i=1e-3, rampa=0)
    print(f"fijo σ {s_f:.5g} 1/s, {f_f:.6g} Hz; multiplicador σ {s_m:.5g} 1/s, {f_m:.6g} Hz")
    assert r_f < 0.3 and r_m < 0.3
    assert abs(s_m / s_f - 1) < 5e-3 and abs(f_m / f_f - 1) < 1e-3
    assert abs(i_m / i_f - 1) < 1e-4


def test_umbral_lineal_con_fuente_de_corriente():
    # I = 1 mA. ngspice (exploración): σ = −411, −85, +78, +246 1/s en 0,46,
    # 0,47, 0,475 y 0,48 µF; cruce en 0,4726 µF. Balance 0,47247 µF (−0,03 %),
    # descriptiva 0,47462 µF (+0,43 %).
    s_a, f_a, r_a, i_a = U.polo_colpitts(4.7e-7, 2000, i=1e-3)
    s_b, f_b, r_b, _i = U.polo_colpitts(4.75e-7, 2000, i=1e-3)
    assert r_a < 0.05 and r_b < 0.05, (r_a, r_b)
    ng = U.cruce_cero(4.7e-7, s_a, 4.75e-7, s_b)
    bal = float(_e("1e-3", "4.7e-7", "balance").ce_critica)
    desc = float(_e("1e-3", "4.7e-7", "descriptiva").ce_critica)
    print(f"σ {s_a:.4g}, {s_b:.4g} 1/s; umbral ngspice {ng:.5e}; balance {bal / ng - 1:+.3%}; "
          f"descriptiva {desc / ng - 1:+.3%}")
    assert abs(bal / ng - 1) < 1.5e-3
    assert desc / ng - 1 > 3e-3
    # Floquet (CI9-50): 0,472597 µF (−0,003 %)
    flq = float(_e("1e-3", "4.7e-7", "floquet").ce_critica)
    print(f"Floquet {flq / ng - 1:+.4%}")
    assert abs(flq / ng - 1) < 1e-3
    # tasa y frecuencia de la envolvente a 0,47 µF
    sb, fb = _par(_e("1e-3", "4.7e-7", "balance"))
    print(f"0,47 µF: ngspice σ {s_a:.4g} 1/s, {f_a:.5g} Hz; balance {sb:.4g} 1/s, {fb:.5g} Hz")
    assert abs(fb / f_a - 1) < 5e-3 and abs(sb - s_a) < 60


def test_umbral_lineal_con_re_y_coexistencia():
    # RE = 600 Ω a −0,83 V. ngspice (exploración): σ = −334, −167, −6,6, +149
    # 1/s en 0,58…0,61 µF; cruce en 0,6004 µF. Balance +0,04 %, descriptiva
    # +0,7 %. La horquilla del arranque (CI9-48: 0,980–0,985 × descriptiva)
    # queda por debajo: a 0,988 × la descriptiva el régimen es estable
    # (σ < 0 desde la rampa) y el arranque da ráfagas.
    from test_circuits_ci9_cierre_squegging_ngspice import _amplitudes, _rafagas
    kw = dict(re=600, vee=-0.83)
    s_a, f_a, r_a, i_med = U.polo_colpitts(6.0e-7, 830, **kw)
    s_b, f_b, r_b, _i = U.polo_colpitts(6.1e-7, 830, **kw)
    assert r_a < 0.08 and r_b < 0.08, (r_a, r_b)
    ng = U.cruce_cero(6.0e-7, s_a, 6.1e-7, s_b)
    i = repr(i_med)
    bal = float(_e(i, "6e-7", "balance", re="600").ce_critica)
    desc = float(_e(i, "6e-7", "descriptiva", re="600").ce_critica)
    print(f"I {i_med:.6g} A; σ {s_a:.4g}, {s_b:.4g}; umbral ngspice {ng:.5e}; "
          f"balance {bal / ng - 1:+.3%}; descriptiva {desc / ng - 1:+.3%}")
    assert abs(bal / ng - 1) < 1.5e-3
    assert desc / ng - 1 > 4e-3
    # Floquet (CI9-50): 0,600408 µF (−0,002 %)
    flq = float(_e(i, "6e-7", "floquet", re="600").ce_critica)
    print(f"Floquet {flq / ng - 1:+.4%}")
    assert abs(flq / ng - 1) < 1e-3
    ce = 0.988 * desc
    assert ce < ng
    s_c, _f, r_c, _i = U.polo_colpitts(ce, 830, **kw)
    assert s_c < 0 and r_c < 0.2, (s_c, r_c)
    with con_precision():
        osc = disena_colpitts("10e-6", "1e-9", "4e-9")
        v_base = float(R.amplitud_estabilizada(osc, "1000", i, r_base="1000", beta="1e5",
                                               temperatura="300.15").v_base)
    _p, a = _amplitudes(None, ce, 100e-9, 1000, 20000, re=600, vee=-0.83)
    assert _rafagas(a, v_base), (a.min(), a.max())

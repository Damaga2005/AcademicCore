# SPDX-License-Identifier: MIT
"""Squegging del Hartley (gate CI9-49).

En banda base L1 y L2 ponen la base y el colector a la toma: el promediado
queda en dos estados (ve, x), con la forma cerrada del umbral. Los armónicos
del Hartley (h2 ≈ 6 %) invalidan la descriptiva, que falla cerrada; el modo
balance usa la portadora del balance armónico con el CE de cada punto (aquí
1/(ωCE) es del orden de re/20 y CE sí mueve la portadora). Contra ngspice 42
(``external``): el umbral lineal (polo de la envolvente tras una rampa de CE,
`circuits_umbral_lineal_ngspice`) y la tasa y la frecuencia de la envolvente.
"""

from __future__ import annotations

import math
import shutil
import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_cristal, disena_hartley


def _hartley():
    with con_precision():
        return disena_hartley("10e-6", "5e-6", "1e-9", "2e-6")


def _e(ce, modelo="balance", **kw):
    extra = dict(armonicos=12, puntos=256) if modelo != "descriptiva" else {}
    return R.estabilidad_amplitud(_hartley(), "1000", "1e-4", ce, beta="1e5",
                                  temperatura="300.15", modelo=modelo,
                                  barrido_ce=("1e-9", "1e-7"), **extra, **kw)


def test_balance_se_comprueba_y_da_el_umbral():
    e = _e("8e-9")
    filas = {t: ok for t, ok, _d in e.verificacion}
    assert all(filas.values()), [t for t, ok in filas.items() if not ok]
    assert filas["sin CB, el umbral de la bisección es el de la forma cerrada"]
    assert filas["con la portadora de cada CE, la estabilidad cambia en CE_crít (±1e-6)"]
    assert filas["balance (amplitud): truncación: con 4 armónicos más, x y f cambian < 1e-4"]
    assert e.estable is True and len(e.polos) == 2
    assert 8.5e-9 < float(e.ce_critica) < 8.8e-9
    otro = _e("1e-8")
    assert otro.estable is False
    assert abs(otro.ce_critica / e.ce_critica - 1) < 1e-9


def test_la_descriptiva_falla_cerrada_por_los_armonicos():
    d = _e("8e-9", "descriptiva")
    assert d.estable is None
    malas = [t for t, ok, _d in d.verificacion if not ok]
    assert malas == ["la aproximación de primer armónico vale (armónicos en la base ≤ 5 %)"]


def test_dominio():
    with pytest.raises(EntradaInvalida):
        _e("8e-9", "descriptiva", cb="1e-6")
    with con_precision():
        cristal = disena_cristal("10e-3", "25e-15", "5e-12", "20")
    with pytest.raises(EntradaInvalida):
        R.estabilidad_amplitud(cristal, "1000", "1e-4", "1e-8")


@pytest.mark.external
def test_contra_el_umbral_lineal_de_ngspice():
    # ngspice (exploración): σ = −15 200, −7 250, −2 280, +119 1/s en 8,0, 8,3,
    # 8,5 y 8,6 nF; cruce en 8,595 nF. Balance 8,631 nF (+0,4 %); descriptiva
    # 7,739 nF (−10 %). Desde el arranque: 8 nF converge, 9 nF squegging.
    pytest.importorskip("numpy")
    pytest.importorskip("scipy")
    if shutil.which("ngspice_con") is None and shutil.which("ngspice") is None:
        pytest.skip("ngspice no está instalado")
    sys.path.insert(0, str(Path(__file__).parent))
    import circuits_umbral_lineal_ngspice as U
    s_a, f_a, r_a, pre_a = U.polo_hartley(8.5e-9)
    s_b, f_b, r_b, pre_b = U.polo_hartley(8.6e-9)
    assert r_a < 0.02 and r_b < 0.02 and pre_a < 1e-3 and pre_b < 1e-3, (r_a, r_b, pre_a, pre_b)
    ng = U.cruce_cero(8.5e-9, s_a, 8.6e-9, s_b)
    e = _e("8.3e-9")
    bal = float(e.ce_critica)
    desc = float(_e("8.3e-9", "descriptiva").ce_critica)
    print(f"umbral ngspice {ng:.5e}; balance {bal / ng - 1:+.3%}; descriptiva {desc / ng - 1:+.3%}")
    assert abs(bal / ng - 1) < 1e-2
    assert desc / ng - 1 < -0.05
    # Floquet (CI9-50): 8,5925 nF (−0,03 %), sin el promediado de primer orden
    flq = float(_e("8.3e-9", "floquet").ce_critica)
    print(f"Floquet {flq / ng - 1:+.3%}")
    assert abs(flq / ng - 1) < 1e-3
    # la envolvente a 8,3 nF: tasa y frecuencia
    s_c, f_c, r_c, _p = U.polo_hartley(8.3e-9)
    p = max(e.polos, key=lambda z: z.re)
    sb, fb = float(p.re), abs(float(p.im)) / (2 * math.pi)
    print(f"8,3 nF: ngspice σ {s_c:.5g} 1/s, {f_c:.5g} Hz; balance {sb:.5g} 1/s, {fb:.5g} Hz")
    assert r_c < 0.02 and abs(sb / s_c - 1) < 0.2 and abs(fb / f_c - 1) < 1e-2

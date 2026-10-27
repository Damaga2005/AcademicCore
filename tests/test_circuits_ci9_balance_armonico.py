# SPDX-License-Identifier: MIT
"""Balance armónico del Colpitts (gate CI9-47 §2).

`amplitud_balance_armonico` resuelve la amplitud y la frecuencia con los
armónicos de vbe, que la función descriptiva no ve (efecto Groszkowski,
gate CI9-46). Pruebas sin ngspice (cierre, aliasing, N = 1 = descriptiva,
dominio) y contra ngspice 42 (`external`): la amplitud y la frecuencia de
ngspice con CB = 10 µF quedan más cerca del balance que de la descriptiva.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts, disena_hartley


def _osc():
    with con_precision():
        return disena_colpitts("10e-6", "1e-9", "4e-9")


@pytest.mark.parametrize("i", ["3e-4", "5.5e-4"])
def test_cierra_y_se_comprueba(i):
    b = R.amplitud_balance_armonico(_osc(), "1000", i, r_base="1000", beta="1e5",
                                    temperatura="300.15")
    assert all(ok for _t, ok, _d in b.verificacion), b.verificacion
    # la cuadratura existe y baja la frecuencia; la amplitud sube
    assert b.g_compleja[1] < 0
    assert b.f < b.f_descriptiva and b.x > b.x_descriptiva
    # h2 de ~1 %, como mide ngspice
    assert 0.005 < float(b.armonicos[0][2]) < 0.02


def test_un_armonico_es_la_descriptiva():
    b = R.amplitud_balance_armonico(_osc(), "1000", "3e-4", r_base="1000", beta="1e5",
                                    temperatura="300.15", armonicos=1, puntos=64)
    assert abs(b.x / b.x_descriptiva - 1) < 1e-20 and abs(b.f / b.f_descriptiva - 1) < 1e-20
    assert b.armonicos == () and abs(b.g_compleja[1] / b.g_compleja[0]) < 1e-20


def test_dominio():
    with con_precision():
        hartley = disena_hartley("10e-6", "10e-6", "1e-9")
    for kw in ({"armonicos": 0}, {"armonicos": 13}, {"puntos": 31}, {"puntos": 20}):
        with pytest.raises(EntradaInvalida):
            R.amplitud_balance_armonico(_osc(), "1000", "3e-4", r_base="1000", beta="1e5", **kw)
    with pytest.raises(EntradaInvalida):
        R.amplitud_balance_armonico(hartley, "1000", "3e-4")


@pytest.mark.external
def test_contra_ngspice():
    sys.path.insert(0, str(Path(__file__).parent))
    import math

    import numpy as np
    from test_circuits_ci9_cierre_squegging_ngspice import _NGSPICE, _onda_vbe_ic
    if _NGSPICE is None:
        pytest.skip("ngspice no está instalado")
    vt = 1.380649e-23 * 300.15 / 1.602176634e-19
    for i in (3e-4, 5.5e-4):
        t, vbe, _ic = _onda_vbe_ic(i, 10e-6)
        y = vbe - vbe.mean()
        k = np.where((y[:-1] < 0) & (y[1:] >= 0))[0]
        tc = t[k] - y[k] * (t[k + 1] - t[k]) / (y[k + 1] - y[k])
        sel = (t >= tc[1]) & (t < tc[-1])
        f_ng = (len(tc) - 2) / (tc[-1] - tc[1])
        w = 2 * math.pi * f_ng
        tt, v = t[sel], y[sel]
        x_ng = math.hypot(2 * np.mean(v * np.cos(w * tt)), 2 * np.mean(v * np.sin(w * tt))) / vt
        b = R.amplitud_balance_armonico(_osc(), "1000", repr(i), r_base="1000", beta="1e5",
                                        temperatura="300.15")
        ex_b, ex_d = x_ng / float(b.x) - 1, x_ng / float(b.x_descriptiva) - 1
        ef_b, ef_d = f_ng / float(b.f) - 1, f_ng / float(b.f_descriptiva) - 1
        print(f"I {i}: x {ex_b:+.4%} (descriptiva {ex_d:+.4%}); f {ef_b:+.4%} (descriptiva {ef_d:+.4%})")
        assert abs(ex_b) < 5e-4 and abs(ef_b) < 3e-4, (ex_b, ef_b)
        assert abs(ex_d) > 4 * abs(ex_b) and abs(ef_d) > 2 * abs(ef_b)

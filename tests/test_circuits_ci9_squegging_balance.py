# SPDX-License-Identifier: MIT
"""Squegging con el balance armónico (`estabilidad_amplitud(..., modelo="balance")`, gate CI9-48).

El promediado usa, en vez de la función descriptiva: x del balance armónico
(portadora con CB y, desde el CI9-49, con el CE de cada punto), γ(x, I) = Ic1·VT/(I·V1) y K(x, I) = ⟨e^{vbe_ac/VT}⟩ de la
forma de onda resuelta (con sus derivadas en x e I) y S = dp/dG = −H/(G·H')
complejo (δx'/x = Re(S·δG)). Con un armónico y la portadora sin CB es la
descriptiva (comprobación interna). Contra ngspice: el pliegue con RE = 400 Ω
(medida limpia) y la horquilla del umbral con RE = 600 Ω.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from academic_core.domain.engineering.circuits import osciladores_rf_real as R
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.circuits.osciladores import disena_colpitts


def _osc():
    with con_precision():
        return disena_colpitts("10e-6", "1e-9", "4e-9")


def _e(i, ce, modelo, **kw):
    return R.estabilidad_amplitud(_osc(), "1000", i, ce, r_base=kw.pop("rb", "1000"), beta="1e5",
                                  temperatura="300.15", modelo=modelo, **kw)


def test_se_comprueba_y_un_armonico_es_la_descriptiva():
    e = _e("1e-3", "4e-7", "balance", cb="100e-9")
    filas = {t: (ok, d) for t, ok, d in e.verificacion}
    assert all(ok for ok, _d in filas.values()), [t for t, (ok, _d) in filas.items() if not ok]
    assert filas["balance con un armónico y la portadora sin CB ni CE = descriptiva"][0]
    assert e.modelo == "balance" and len(e.sensibilidad) == 2


def test_el_umbral_no_depende_del_ce_de_la_llamada():
    # La portadora lleva el CE de cada punto (CI9-49): la secante parte de
    # piezas distintas según el CE de la llamada y llega al mismo umbral.
    a = _e("1e-3", "1e-7", "balance", cb="100e-9")
    b = _e("1e-3", "4e-7", "balance", cb="100e-9")
    assert abs(a.ce_critica / b.ce_critica - 1) < 1e-9
    fila = "con la portadora de cada CE, la estabilidad cambia en CE_crít (±1e-6)"
    assert {t: ok for t, ok, _d in a.verificacion}[fila]


@pytest.mark.parametrize("i, cb, rb", [("2e-3", "100e-9", "1000"), ("5e-4", "100e-9", "2200"),
                                       ("1e-3", "1e-6", "1000"), ("1e-3", "100e-9", "1000")])
def test_el_balance_baja_el_umbral_unas_milesimas(i, cb, rb):
    d = _e(i, "1e-7", "descriptiva", cb=cb, rb=rb).ce_critica
    b = _e(i, "1e-7", "balance", cb=cb, rb=rb).ce_critica
    assert 0.99 < float(b / d) < 0.999, float(b / d)


def test_modelo_desconocido():
    with pytest.raises(EntradaInvalida):
        _e("1e-3", "4e-7", "armonico", cb="100e-9")


def _inicio_silla(modelo):
    lo, hi = 5.0e-4, 6.0e-4
    for _ in range(18):
        m = (lo + hi) / 2
        e = _e(repr(m), "3e-7", modelo, cb="100e-9", r_emisor="400")
        lo, hi = (m, hi) if e.estable is True else (lo, m)
    return lo


@pytest.mark.external
def test_pliegue_re_400_contra_ngspice():
    # ngspice: mínimo de VEE(I) con fuente de corriente (gate CI9-44 §2):
    # 0,544–0,547 mA. Descriptiva 0,5585 mA (+2,4 %); balance, dentro de ±0,5 %.
    sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_ci9_cierre_squegging_ngspice import _NGSPICE, _minimo_cubico, _ve_media
    if _NGSPICE is None:
        pytest.skip("ngspice no está instalado")
    alfa = 1e5 / (1e5 + 1)
    corrientes = [4.5e-4 + 2.5e-5 * k for k in range(9)]
    pliegue_ng = _minimo_cubico(corrientes, [_ve_media(i) - i * 400 / alfa for i in corrientes])
    bal, desc = _inicio_silla("balance"), _inicio_silla("descriptiva")
    print(f"pliegue ngspice {pliegue_ng:.5e}; balance {bal:.5e}; descriptiva {desc:.5e}")
    assert abs(bal / pliegue_ng - 1) < 5e-3
    assert desc / pliegue_ng - 1 > 0.02


@pytest.mark.external
def test_umbral_re_600_dentro_de_la_horquilla_de_ngspice():
    # Horquilla medida desde el arranque (gate CI9-48): 0,980 × converge,
    # 0,985 × no; aquí, con margen, 0,975 × converge y 0,995 × da ráfagas
    # (en unidades del umbral descriptivo). El balance cae dentro; la
    # descriptiva (1,00) fuera. La horquilla depende de la cuenca (arranque
    # con sobreoscilación grande): no es el umbral lineal exacto.
    import numpy as np
    sys.path.insert(0, str(Path(__file__).parent))
    from test_circuits_ci9_cierre_squegging_ngspice import (
        _NGSPICE,
        _amplitud_dominio,
        _amplitudes,
        _rafagas,
    )
    if _NGSPICE is None:
        pytest.skip("ngspice no está instalado")
    re_, vee, cb, rb = 600, -0.83, 100e-9, 1000
    _p, _a, i_media = _amplitudes(None, 3e-7, cb, rb, 9000, re=re_, vee=vee, corriente=True)
    i = repr(i_media)
    desc = float(_e(i, "1e-7", "descriptiva", cb=str(cb), r_emisor=str(re_)).ce_critica)
    bal = float(_e(i, "1e-7", "balance", cb=str(cb), r_emisor=str(re_)).ce_critica)
    print(f"balance/descriptiva = {bal / desc:.4f}")
    assert 0.975 < bal / desc < 0.995
    v_base = _amplitud_dominio(i, rb)
    _p, a = _amplitudes(None, 0.975 * desc, cb, rb, 20000, re=re_, vee=vee)
    w = len(a) // 10
    tramos = [np.ptp(a[k * w:(k + 1) * w]) for k in range(4, 10)]
    assert tramos[-1] < 0.5 * tramos[0], tramos           # converge (despacio)
    _p, a = _amplitudes(None, 0.995 * desc, cb, rb, 20000, re=re_, vee=vee)
    assert _rafagas(a, v_base), (a.min(), a.max())

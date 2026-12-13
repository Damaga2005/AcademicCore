# SPDX-License-Identifier: MIT
"""Tests de mecanica avanzada: dinamica inversa y tensiones principales. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_tensor_3d_uniaxial_y_cortante_puro():
    def tens(sxx=0.0, syy=0.0, szz=0.0, sxy=0.0, sxz=0.0, syz=0.0):
        return _calc("tensor_tensiones_3d_principales", {
            "sxx_Pa": sxx, "syy_Pa": syy, "szz_Pa": szz,
            "sxy_Pa": sxy, "sxz_Pa": sxz, "syz_Pa": syz})

    uni = tens(sxx=100e6)
    assert uni.ok
    assert uni.valores["tension_principal_max_Pa"] == pytest.approx(100e6, rel=1e-12)
    assert uni.valores["tension_principal_min_Pa"] == pytest.approx(0.0, abs=1.0)
    assert uni.valores["tension_von_mises_Pa"] == pytest.approx(100e6, rel=1e-12)
    assert uni.valores["criterio_tresca_Pa"] == pytest.approx(100e6, rel=1e-12)

    cort = tens(sxy=50e6)  # cortante puro: principales +/-tau, von Mises = sqrt(3)*tau
    assert cort.ok
    assert cort.valores["tension_principal_max_Pa"] == pytest.approx(50e6, rel=1e-9)
    assert cort.valores["tension_principal_min_Pa"] == pytest.approx(-50e6, rel=1e-9)
    assert cort.valores["tension_von_mises_Pa"] == pytest.approx(
        math.sqrt(3.0) * 50e6, rel=1e-9)

    diag = tens(sxx=-10.0, syy=30.0, szz=20.0)  # diagonal: ordena descendente
    assert diag.valores["tension_principal_max_Pa"] == pytest.approx(30.0)
    assert diag.valores["tension_principal_media_Pa"] == pytest.approx(20.0)
    assert diag.valores["tension_principal_min_Pa"] == pytest.approx(-10.0)
    assert diag.valores["presion_hidrostatica_Pa"] == pytest.approx(-40.0 / 3.0)


def test_dinamica_inversa_parabola_exacta():
    # x = t^2 -> a = 2 constante; diferencias centradas exactas en parabolas
    r = _calc("dinamica_inversa_fuerza_variable")
    assert r.ok
    assert r.valores["aceleracion_maxima_abs_m_s2"] == pytest.approx(2.0, rel=1e-9)
    assert r.valores["fuerza_maxima_abs_N"] == pytest.approx(4.0, rel=1e-9)
    # Trabajo = F * dx total entre interiores = 4*(x(0.9)-x(0.1)) = 4*(0.81-0.01)
    assert r.valores["trabajo_neto_J"] == pytest.approx(4.0 * 0.8, rel=1e-9)
    assert r.valores["trabajo_neto_J"] == pytest.approx(
        r.valores["delta_energia_cinetica_J"], rel=1e-9)


def test_dinamica_inversa_analitica_cuadratica_y_cubica():
    r = _calc("dinamica_inversa_analitica")
    assert r.ok
    # x = t^2+3t+5 en t=2: x=15, v=7, a=2, F=2*2=4, Ec=0.5*2*49=49
    assert r.valores["posicion_m"] == pytest.approx(15.0)
    assert r.valores["velocidad_m_s"] == pytest.approx(7.0)
    assert r.valores["fuerza_N"] == pytest.approx(4.0)
    assert r.valores["energia_cinetica_J"] == pytest.approx(49.0)
    # Cubica x = t^3-2t en t=1.5: v=3t^2-2=4.75, a=6t=9, F=3*9=27 (m=3)
    r3 = _calc("dinamica_inversa_analitica", {
        "coeficientes_posicion": [0.0, -2.0, 0.0, 1.0], "masa_kg": 3.0,
        "t_evaluacion_s": 1.5})
    assert r3.ok
    assert r3.valores["velocidad_m_s"] == pytest.approx(4.75)
    assert r3.valores["fuerza_N"] == pytest.approx(27.0)

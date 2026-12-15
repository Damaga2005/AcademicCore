# SPDX-License-Identifier: MIT
"""Oleada 4 (experimentacion y simulacion §9.13-§9.14): regresion con
residuos e incertidumbre, calibracion, integrador EDO con convergencia
y FTCS del calor 1D; mas recomendacion del enunciador.
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.enunciado import proponer_borrador


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_regresion_experimental_pendiente_r2_y_prediccion():
    r = _calc("regresion_experimental")
    assert r.ok
    # Recta exacta de los datos con ruido pequeno: pendiente ~2, intercepto ~1
    assert r.valores["pendiente"] == pytest.approx(2.0, rel=0.05)
    assert r.valores["intercepto"] == pytest.approx(1.0, rel=0.1)
    assert r.valores["r_cuadrado"] > 0.99
    assert r.valores["prediccion_en_x"] == pytest.approx(
        r.valores["intercepto"] + r.valores["pendiente"] * 5.0)
    assert r.grafica is not None
    # PHY-VIS-007: datos + ajuste con banda ±1σ + residuos
    assert [s.name for s in r.grafica.series] == [
        "datos", "ajuste", "ajuste +1σ", "ajuste -1σ", "residuos"]
    assert r.tipo_solucion == "experimental"
    with pytest.raises(Exception):
        _calc("regresion_experimental", {
            "x_datos": [1.0, 1.0], "y_datos": [2.0, 3.0], "x_evaluacion": 1.0})


def test_calibracion_sesgo_correccion_y_tolerancia():
    r = _calc("calibracion_instrumento")
    assert r.ok
    # errores: +0.2, -0.2, +0.3 -> sesgo 0.1
    assert r.valores["sesgo_medio"] == pytest.approx(0.1)
    assert r.valores["correccion_recomendada"] == pytest.approx(-0.1)
    assert r.valores["cumple_tolerancia"] == "si"
    assert r.incertidumbre["sesgo_medio"] > 0


def test_integrador_rk4_orden_y_euler():
    r = _calc("integrador_edo_convergencia")
    assert r.ok
    w0 = 2 * math.pi
    assert r.valores["x_final_exacto"] == pytest.approx(math.cos(w0 * 1.0), abs=1e-12)
    assert r.valores["error_absoluto_final"] < 1e-6
    # En t=1 (periodo completo) el orden aparente supera 4 por superconvergencia en el extremo
    assert r.valores["orden_observado"] > 3.5
    re_ = _calc("integrador_edo_convergencia", {
        "modo": "oscilador_armonico", "metodo": "euler", "omega0_rad_s": w0,
        "x0": 1.0, "v0": 0.0, "t_final_s": 1.0, "n_pasos": 1000})
    assert 0.8 < re_.valores["orden_observado"] < 1.3
    rd = _calc("integrador_edo_convergencia", {
        "modo": "decaimiento_exponencial", "metodo": "rk4", "k_1_s": 0.5,
        "x0": 2.0, "t_final_s": 3.0, "n_pasos": 100})
    assert rd.valores["x_final_exacto"] == pytest.approx(2 * math.exp(-1.5))


def test_simulacion_calor_1d_convergencia_y_perfil_lineal():
    r = _calc("simulacion_calor_1d_explicita")
    assert r.ok
    # Fo = alpha*t/L^2 = 1: el centro ya esta cerca del perfil lineal (300 K)
    assert r.valores["T_centro_K"] == pytest.approx(300.0, abs=3.0)
    assert r.valores["diferencia_convergencia_K"] < 1.0
    assert r.valores["T_min_K"] >= 250.0 and r.valores["T_max_K"] <= 350.0


@pytest.mark.parametrize("texto,esperado", [
    ("Ajusta por regresion lineal los datos experimentales y predice el "
     "valor en x=5 con su incertidumbre.", "regresion_experimental"),
    ("Simula la ecuacion del calor en una barra con extremos fijos "
     "mediante un esquema explicito y estudia la convergencia.",
     "simulacion_calor_1d_explicita"),
])
def test_enunciado_recomienda_oleada4(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado
# SPDX-License-Identifier: MIT
"""Pruebas unitarias para Cristalografía (Ley de Bragg) y Fiabilidad de Sistemas (§17)."""

import math
import pytest
from academic_core.domain.circuits.mathlab import cristalografia
from academic_core.domain.circuits.mathlab import fiabilidad
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.calculators import C


def test_bragg_cubica_y_angulos():
    # Cúbica: a=4.0 Å, plano (1, 0, 0), Cu-Kα λ=1.54 Å
    res = cristalografia.bragg(longitud_onda=1.54, h=1, k=0, l=0, a=4.0, tipo_red="cubica")
    assert res.sello.verdict == V.VERIFIED
    assert abs(res.distancia_interplanar_d - 4.0) < 1e-9

    # sin(θ) = 1.54 / 8.0 = 0.1925 -> θ ~ 11.099°, 2θ ~ 22.198°
    theta_esperado_rad = math.asin(1.54 / 8.0)
    assert abs(res.angulo_theta_rad - theta_esperado_rad) < 1e-7
    assert abs(res.angulo_dos_theta_deg - 2.0 * math.degrees(theta_esperado_rad)) < 1e-4


def test_bragg_reglas_extincion():
    # BCC: h+k+l debe ser par
    res_bcc_ext = cristalografia.bragg(longitud_onda=1.54, h=1, k=0, l=0, a=4.0, tipo_red="bcc")
    assert not res_bcc_ext.permitido_por_red

    res_bcc_ok = cristalografia.bragg(longitud_onda=1.54, h=1, k=1, l=0, a=4.0, tipo_red="bcc")
    assert res_bcc_ok.permitido_por_red

    # FCC: todos pares o todos impares (unmixed)
    res_fcc_111 = cristalografia.bragg(longitud_onda=1.54, h=1, k=1, l=1, a=4.0, tipo_red="fcc")
    assert res_fcc_111.permitido_por_red

    res_fcc_200 = cristalografia.bragg(longitud_onda=1.54, h=2, k=0, l=0, a=4.0, tipo_red="fcc")
    assert res_fcc_200.permitido_por_red

    res_fcc_mix = cristalografia.bragg(longitud_onda=1.54, h=1, k=1, l=0, a=4.0, tipo_red="fcc")
    assert not res_fcc_mix.permitido_por_red


def test_fiabilidad_serie_y_paralelo():
    # Serie: R1=0.9, R2=0.8 -> R_sys = 0.72
    comps = [{"r": 0.9}, {"r": 0.8}]
    res_s = fiabilidad.fiabilidad_sistema(topologia="serie", componentes=comps, tiempo=100.0)
    assert res_s.sello.verdict == V.VERIFIED
    assert abs(res_s.fiabilidad_r - 0.72) < 1e-9
    assert abs(res_s.infiabilidad_f - 0.28) < 1e-9

    # Paralelo: R1=0.9, R2=0.8 -> F = 0.1 * 0.2 = 0.02 -> R_sys = 0.98
    res_p = fiabilidad.fiabilidad_sistema(topologia="paralelo", componentes=comps, tiempo=100.0)
    assert res_p.sello.verdict == V.VERIFIED
    assert abs(res_p.fiabilidad_r - 0.98) < 1e-9


def test_fiabilidad_k_de_n_y_standby():
    # 2 de 3 con R=0.9 -> 3*(0.9)^2*0.1 + (0.9)^3 = 0.243 + 0.729 = 0.972
    comps = [{"r": 0.9}, {"r": 0.9}, {"r": 0.9}]
    res_k = fiabilidad.fiabilidad_sistema(topologia="k_de_n", componentes=comps, tiempo=10.0, k_min=2)
    assert res_k.sello.verdict == V.VERIFIED
    assert abs(res_k.fiabilidad_r - 0.972) < 1e-7

    # Standby pasivo con 2 componentes y λ=0.01 a t=10:
    # R(t) = exp(-0.1) * (1 + 0.1) = 1.1 * exp(-0.1) ~ 0.99532
    comps_lam = [{"lambda": 0.01}, {"lambda": 0.01}]
    res_sb = fiabilidad.fiabilidad_sistema(topologia="standby", componentes=comps_lam, tiempo=10.0)
    assert res_sb.sello.verdict == V.VERIFIED
    esperado_sb = 1.1 * math.exp(-0.1)
    assert abs(res_sb.fiabilidad_r - esperado_sb) < 1e-6


def test_calculadora_fiabilidad_dispatch():
    res_bragg = C.calcular(C.Peticion(operacion="bragg", entrada={
        "h": 1, "k": 1, "l": 0, "a": 4.0, "lambda": 1.54, "red": "bcc"
    }))
    assert res_bragg.sello.verdict == V.VERIFIED
    assert "Difracción de Bragg" in res_bragg.exacto

    res_fiab = C.calcular(C.Peticion(operacion="fiabilidad", entrada={
        "topologia": "serie", "tiempo": 10, "componentes": [{"r": 0.9}, {"r": 0.8}]
    }))
    assert res_fiab.sello.verdict == V.VERIFIED
    assert "0.720000" in res_fiab.exacto

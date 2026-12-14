# SPDX-License-Identifier: MIT
"""ML-16 (§4.18): modo evanescente de la guía rectangular en corte (ω ≤ ωc).

Oráculo independiente: α y la identidad de dispersión se calculan a mano con
constantes y fórmulas del enunciado, sin reutilizar el β que produce el motor.
Solo se comprueban los casos nombrados aquí; no se afirma cobertura general.
"""

from __future__ import annotations

import math

import pytest

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import campos_base
from academic_core.domain.circuits.mathlab import campos_maxwell_guia
from academic_core.domain.circuits.mathlab import contrato as C
from academic_core.domain.circuits.mathlab.trace import Trace


def _pedir(entrada):
    r = ML.calcular(ML.Peticion("campos", entrada))
    assert C.validar_forma(r) == [], C.validar_forma(r)
    return r


# ---------------------------------------------------------------------------
# borde y régimen evanescente
# ---------------------------------------------------------------------------

def test_corte_exacto_omega_igual_omega_c():
    a = 0.1
    wc = math.pi * campos_base.C0 / a
    r = campos_maxwell_guia.maxwell_guia(1, a, wc)
    assert r["modo"] == "evanescente" and r["en_corte"] is True
    assert r["alpha"] == pytest.approx(0.0, abs=1e-8)
    assert abs(r["beta"]) == pytest.approx(0.0, abs=1e-8)
    assert r["L_decay"] == math.inf
    assert r["Sz_prom"] == 0.0 and r["P"] == 0.0


def test_bien_debajo_del_corte_alpha_y_beta():
    a, w = 0.1, 1e9
    r = campos_maxwell_guia.maxwell_guia(1, a, w)
    # oráculo a mano: α = √((πc/a)² − ω²)/c
    al = math.sqrt((math.pi * campos_base.C0 / a) ** 2 - w ** 2) / campos_base.C0
    assert al == pytest.approx(31.23834085780484, rel=1e-12)
    assert r["alpha"] == pytest.approx(al, rel=1e-12)
    assert r["beta"].real == 0.0 and r["beta"].imag > 0.0
    assert abs(r["beta"] - 1j * al) < 1e-12
    assert r["modo"] == "evanescente"
    assert r["omega_c"] == pytest.approx(math.pi * campos_base.C0 / a)


def test_caso_nombrado_wr90_5ghz():
    # guía WR-90 (a = 22,86 mm) a 5 GHz: por debajo de fc ≈ 6,56 GHz
    a, w = 0.02286, 2 * math.pi * 5e9
    r = campos_maxwell_guia.maxwell_guia(1, a, w)
    al = math.sqrt((math.pi * campos_base.C0 / a) ** 2 - w ** 2) / campos_base.C0
    assert al == pytest.approx(88.90951529117918, rel=1e-9)
    assert r["alpha"] == pytest.approx(al, rel=1e-9)
    assert abs(r["beta"] - 1j * al) < 1e-9


@pytest.mark.parametrize("a,w", [(0.1, 1e9), (0.02286, 2 * math.pi * 5e9),
                                 (0.5, 1e8)])
def test_longitud_de_decaimiento_formula(a, w):
    r = campos_maxwell_guia.maxwell_guia(1, a, w)
    L = campos_base.C0 / math.sqrt((math.pi * campos_base.C0 / a) ** 2 - w ** 2)  # oráculo a mano
    assert r["L_decay"] == pytest.approx(L, rel=1e-12)
    assert r["L_decay"] == pytest.approx(1.0 / r["alpha"], rel=1e-12)
    assert math.isfinite(r["L_decay"]) and r["L_decay"] > 0.0


@pytest.mark.parametrize("factor", [0.5, 0.999, 1.001, 1.5])
def test_identidad_dispersion_a_ambos_lados(factor):
    a = 0.1
    w = (math.pi * campos_base.C0 / a) * factor
    kc = math.pi / a
    r = campos_maxwell_guia.maxwell_guia(1, a, w)
    esperado = (w / campos_base.C0) ** 2  # oráculo: π/a y ω/c, sin usar r["beta"]
    assert abs(r["beta"] ** 2 + kc ** 2 - esperado) < 1e-8 * esperado


def test_continuidad_al_corte_por_ambos_lados():
    a = 0.1
    wc = math.pi * campos_base.C0 / a
    abajo = campos_maxwell_guia.maxwell_guia(1, a, wc * (1 - 1e-9))
    arriba = campos_maxwell_guia.maxwell_guia(1, a, wc * (1 + 1e-9))
    assert abajo["alpha"] > 0.0 and arriba["beta"] > 0.0
    b_abajo, b_arriba = abs(abajo["beta"]), abs(arriba["beta"])
    assert b_abajo == pytest.approx(b_arriba, rel=1e-5)
    assert b_abajo < 1e-2 and b_arriba < 1e-2
    # al acercarse más, la magnitud sigue tendiendo a cero desde cada lado
    for d in (1e-10, 1e-11):
        assert abs(campos_maxwell_guia.maxwell_guia(1, a, wc * (1 - d))["beta"]) < b_abajo
        assert abs(campos_maxwell_guia.maxwell_guia(1, a, wc * (1 + d))["beta"]) < b_arriba
    assert abs(abs(abajo["Hx_amp"]) - abs(arriba["Hx_amp"])) < 1e-3 * abs(abajo["Hx_amp"])


# ---------------------------------------------------------------------------
# H, Poynting y ausencia de potencia media
# ---------------------------------------------------------------------------

def test_H_recalculado_en_corte():
    E0, a, w = 2.0, 0.1, 1e9
    r = campos_maxwell_guia.maxwell_guia(E0, a, w)
    al, kc = r["alpha"], math.pi / a
    assert r["Hx_amp"] == pytest.approx(-al * E0 / (campos_base.MU0 * w), rel=1e-12)
    assert r["Hz_amp"] == pytest.approx(-E0 * kc / (campos_base.MU0 * w), rel=1e-12)


def test_poynting_promedio_cero():
    E0, a, w = 2.0, 0.1, 1e9
    r = campos_maxwell_guia.maxwell_guia(E0, a, w)
    assert r["Sz_prom"] == 0.0 and r["P"] == 0.0
    # cuadratura independiente del promedio temporal de Sz = −Ey·Hx
    x, z, n = a / 3, 0.01, 4096
    env = E0 * math.sin(math.pi * x / a) * math.exp(-r["alpha"] * z)
    media = sum(-(env * math.cos(2 * math.pi * i / n))
                * (r["Hx_amp"] * math.sin(math.pi * x / a)
                   * math.exp(-r["alpha"] * z) * math.sin(2 * math.pi * i / n))
                for i in range(n)) / n
    assert abs(media) < 1e-12


def test_traza_anota_modo_evanescente_y_sin_potencia():
    tr = Trace()
    campos_maxwell_guia.maxwell_guia(1, 0.1, 1e9, tr)
    etiquetas = " || ".join(paso.label for paso in tr.steps)
    assert "evanescente" in etiquetas
    assert "⟨Sz⟩ = 0" in etiquetas
    assert "potencia media" in etiquetas


# ---------------------------------------------------------------------------
# propagante sin regresiones, entradas y contrato
# ---------------------------------------------------------------------------

def test_caso_propagante_no_cambia():
    E0, a, w = 1.0, 0.1, 2e10
    r = campos_maxwell_guia.maxwell_guia(E0, a, w)
    beta = math.sqrt((w / campos_base.C0) ** 2 - (math.pi / a) ** 2)
    assert beta == pytest.approx(58.852695640093984, rel=1e-12)
    assert isinstance(r["beta"], float)
    assert r["beta"] == pytest.approx(beta, rel=1e-12)
    assert r["P"] == pytest.approx(E0 ** 2 * beta * a / (4 * campos_base.MU0 * w), rel=1e-12)
    assert "alpha" not in r and "modo" not in r


@pytest.mark.parametrize("a,w", [(0, 1e9), (-0.1, 1e9), (0.1, 0),
                                 (0.1, -1e9), (0, 0)])
def test_entradas_invalidas_fallan_cerrado(a, w):
    with pytest.raises(Exception):
        campos_maxwell_guia.maxwell_guia(1, a, w)


@pytest.mark.parametrize("entrada", [
    {"calculo": "guia", "E0": 1, "a": "0.1", "omega": "1e9"},
    {"calculo": "guia", "E0": 1, "a": "0.1", "omega": "2e10"},
])
def test_calculadora_cumple_contrato(entrada):
    assert C.validar_forma(_pedir(entrada)) == []

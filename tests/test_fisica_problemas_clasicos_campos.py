# SPDX-License-Identifier: MIT
"""Cierre oleada 2 (tanda final): contorno, campo cercano/lejano,
transmisibilidad, membrana, volumen de control, numeros adimensionales,
tensor de tensiones e histeresis magnetica.

Valores recomputados desde las formulas declaradas; regresiones.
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


def test_contorno_interfaz_residuos_nulos():
    r = _calc("verificacion_contorno_interfaz")
    assert r.ok
    assert r.valores["residuo_E_tangencial_V_m"] < 1e-9
    assert abs(r.valores["residuo_D_normal_C_m2"]) < 1e-18


def test_campo_cercano_lejano_regimenes():
    r = _calc("campo_cercano_lejano_dipolo")
    assert r.ok
    assert r.valores["kr"] == pytest.approx(2 * math.pi * 100.0)
    assert r.valores["regimen"].startswith("campo lejano")
    rc = _calc("campo_cercano_lejano_dipolo", {
        "lambda_m": 0.1, "distancia_m": 0.01, "tamano_apertura_m": 0.5})
    assert rc.valores["regimen"].startswith("campo reactivo")


def test_transmisibilidad_aislamiento():
    r = _calc("transmisibilidad_vibracion")
    assert r.ok
    r_coc, zeta = 3.0, 0.1
    esperado = math.sqrt(1 + (2 * zeta * r_coc) ** 2) / math.sqrt((1 - r_coc ** 2) ** 2 + (2 * zeta * r_coc) ** 2)
    assert r.valores["transmisibilidad"] == pytest.approx(esperado)
    assert "aislamiento" in r.valores["zona"]


def test_membrana_circular_modo_11():
    r = _calc("membrana_circular_modos")
    assert r.ok
    c = math.sqrt(100.0 / 0.1)
    assert r.valores["frecuencia_Hz"] == pytest.approx(3.8317059702 * c / (2 * math.pi * 0.2))
    with pytest.raises(Exception):
        _calc("membrana_circular_modos", {
            "tension_superficial_N_m": 100.0, "densidad_superficial_kg_m2": 0.1,
            "radio_m": 0.2, "modo_angular": 7, "modo_radial": 0})


def test_ceros_de_bessel_contra_scipy():
    """El modo (3,1) usaba 8,5363, que es un cero de J1′; el suyo es 6,3802."""
    from academic_core.domain.circuits.physics.bessel import cero_bessel
    ceros = pytest.importorskip("scipy.special").jn_zeros
    for m in (0, 1, 2, 3, 7, 20, 50):
        for n, z in enumerate(ceros(m, 18), 1):              # más allá, los de scipy pierden cifras con m = 50
            assert cero_bessel(m, n) == pytest.approx(z, rel=1e-12)
    r = _calc("membrana_circular_modos", {"tension_superficial_N_m": 100.0, "densidad_superficial_kg_m2": 0.1, "radio_m": 0.2, "modo_angular": 3, "modo_radial": 1})
    assert r.ok and r.valores["cero_de_bessel"] == pytest.approx(6.3801619)
    assert _calc("membrana_circular_modos", {"tension_superficial_N_m": 100.0, "densidad_superficial_kg_m2": 0.1, "radio_m": 0.2, "modo_angular": 50, "modo_radial": 50}).ok


def test_balance_volumen_control():
    r = _calc("balance_volumen_control")
    assert r.ok
    assert r.valores["h_out_J_kg"] == pytest.approx(5950.0)
    with pytest.raises(Exception):
        _calc("balance_volumen_control", {
            "mdot_in_kg_s": 2.0, "mdot_out_kg_s": 1.0, "h_in_J_kg": 1000.0,
            "ke_in_J_kg": 0.0, "pe_in_J_kg": 0.0, "ke_out_J_kg": 50.0,
            "pe_out_J_kg": 0.0, "Q_dot_W": 0.0, "W_dot_W": 0.0})


def test_numeros_adimensionales_identidades():
    r = _calc("numeros_adimensionales")
    assert r.ok
    assert r.valores["Biot"] == pytest.approx(50.0 * 0.1 / 200.0)
    assert r.valores["Nusselt"] == pytest.approx(50.0 * 0.1 / 0.6)
    assert r.valores["Reynolds"] == pytest.approx(100000.0)
    assert r.valores["Prandtl"] == pytest.approx(0.001 * 4180.0 / 0.6)
    assert r.valores["Peclet"] == pytest.approx(
        r.valores["Reynolds"] * r.valores["Prandtl"])


def test_tensor_tensiones_mohr_von_mises():
    r = _calc("tensor_tensiones_2d")
    assert r.ok
    s1_esp = 75e6 + math.hypot(25e6, 20e6)
    s2_esp = 75e6 - math.hypot(25e6, 20e6)
    assert r.valores["sigma1_Pa"] == pytest.approx(s1_esp)
    assert r.valores["sigma2_Pa"] == pytest.approx(s2_esp)
    vm_esp = math.sqrt(0.5 * ((s1_esp - s2_esp) ** 2 + s2_esp ** 2 + s1_esp ** 2))
    assert r.valores["sigma_von_mises_Pa"] == pytest.approx(vm_esp)
    assert "elastico" in r.valores["estado"]


def test_histeresis_puntos_br_hc_perdida():
    r = _calc("histeresis_magnetica_puntos")
    assert r.ok
    assert r.valores["remanencia_Br_T"] == pytest.approx(1.0)
    assert r.valores["coercitividad_Hc_A_m"] == pytest.approx(100.0)
    assert r.valores["perdida_por_ciclo_J_m3"] == pytest.approx(400.0)


@pytest.mark.parametrize("texto,esperado", [
    ("Verifica las condiciones de contorno en una interfaz dielectrica "
     "con carga superficial libre.", "verificacion_contorno_interfaz"),
    ("Modos propios de una membrana circular tensa de radio 20 cm.",
     "membrana_circular_modos"),
    ("Transmisibilidad de vibraciones en regimen de aislamiento con "
     "amortiguamiento.", "transmisibilidad_vibracion"),
    ("Circulo de Mohr y tension de von Mises para un estado de tensiones "
     "con coeficiente de Poisson.", "tensor_tensiones_2d"),
])
def test_enunciado_recomienda_cierre_final(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado


def test_membrana_rectangular_modos():
    r = _calc("membrana_rectangular_modos")
    assert r.ok
    c = math.sqrt(100.0 / 0.1)
    assert r.valores["frecuencia_Hz"] == pytest.approx(
        0.5 * c * math.sqrt((1 / 0.4) ** 2 + (1 / 0.3) ** 2))


def test_plasticidad_endurecimiento_puntos():
    r = _calc("plasticidad_endurecimiento_puntos")
    assert r.ok
    assert r.valores["deformacion_fluencia"] == pytest.approx(0.00125)
    assert r.valores["modulo_tangente_postfluencia_Pa"] == pytest.approx(50e6 / 0.00075)
    assert r.valores["energia_por_unidad_volumen_J_m3"] == pytest.approx(3162500.0)


def test_aberracion_cromatica_lente():
    r = _calc("aberracion_cromatica_lente")
    assert r.ok
    assert r.valores["focal_azul_m"] == pytest.approx(0.1 / 0.52)
    assert r.valores["focal_roja_m"] == pytest.approx(0.1 / 0.51)
    assert r.valores["delta_focal_m"] > 0


def test_espectro_ruido_acustico_suma_incoherente():
    r = _calc("espectro_ruido_acustico")
    assert r.ok
    esperado = 10.0 * math.log10(10 ** 7.0 + 10 ** 7.2 + 10 ** 6.8)
    assert r.valores["nivel_total_dB"] == pytest.approx(esperado)
    assert r.valores["nivel_coherente_cota_dB"] > r.valores["nivel_total_dB"]


def test_rotacion_libre_euler_general_conserva():
    r = _calc("rotacion_libre_euler_general")
    assert r.ok
    assert r.valores["energia_rotacional_J"] == pytest.approx(6.75)


def test_potencial_efectivo_orbita_bound():
    r = _calc("potencial_efectivo_orbita")
    assert r.ok
    assert r.valores["tipo_orbita"] == "bound"
    assert r.valores["r_periapsis_m"] > 0
    assert r.valores["r_apoapsis_m"] >= r.valores["r_periapsis_m"]


def test_tension_superficial_gota_y_burbuja():
    r = _calc("tension_superficial_presion")
    assert r.ok
    assert r.valores["presion_interior_exceso_Pa"] == pytest.approx(144.0)
    rb = _calc("tension_superficial_presion", {
        "modo": "burbuja_jabon", "gamma_N_m": 0.072, "radio_m": 0.001})
    assert rb.valores["presion_interior_exceso_Pa"] == pytest.approx(288.0)
# SPDX-License-Identifier: MIT
"""Oleada 2 ampliada: estado solido canonico y fotonica de enlace.

Valores esperados recomputados desde las formulas declaradas en cada
operacion (regresiones de comportamiento, no validacion oficial).
"""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics import muestras
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.enunciado import proponer_borrador
from academic_core.domain.circuits.physics.materiales import eg_ev


def _calc(op, entrada=None):
    datos = dict(muestras.MUESTRAS[op]) if entrada is None else entrada
    return calcular({"operacion": op, "entrada": datos})


def test_transporte_canonico_sigma_hall_y_deriva():
    r = _calc("transporte_semiconductor_canonico")
    assert r.ok
    v = r.valores
    sigma_esp = _cte("e") * (v["n_m3"] * 0.135 + v["p_m3"] * 0.045)
    assert v["conductividad_S_m"] == pytest.approx(sigma_esp)
    assert v["resistividad_ohm_m"] == pytest.approx(1.0 / sigma_esp)
    assert v["coeficiente_hall_m3_C"] < 0  # tipo n dominante
    assert v["voltaje_hall_V"] == pytest.approx(
        v["coeficiente_hall_m3_C"] * 0.01 * 0.5 / 0.001)
    assert v["velocidad_deriva_electrones_m_s"] == pytest.approx(-0.135 * 1000.0)


def test_union_pn_canonica_vbi_y_anchura():
    r = _calc("union_pn_canonica")
    assert r.ok
    ni = r.valores["ni_m3"]
    kt_ev = _cte("k_B") / _cte("e") * 300.0
    vbi_esp = kt_ev * math.log(1e22 * 1e22 / (ni * ni))
    assert r.valores["Vbi_V"] == pytest.approx(vbi_esp)
    assert r.valores["xn_m"] + r.valores["xp_m"] == pytest.approx(r.valores["anchura_W_m"])
    with pytest.raises(Exception):
        _calc("union_pn_canonica", {
            "material_id": "Si", "T_K": 300.0, "Nd_m3": 0.0,
            "Na_m3": 1e22, "V_aplicada_V": 1.0})


def test_heterounion_anderson_tipos():
    r = _calc("heterounion_bandas")
    assert r.ok
    eg1, eg2 = eg_ev("GaAs", 300.0), eg_ev("Si", 300.0)
    assert r.valores["dEc_eV"] == pytest.approx(4.07 - 4.05)
    assert r.valores["dEv2_menos_Ev1_eV"] == pytest.approx((4.07 - 4.05) - (eg2 - eg1))
    assert r.valores["tipo_alineamiento"].startswith("Tipo II")
    r3 = _calc("heterounion_bandas", {
        "material1_id": "Si", "material2_id": "GaAs", "T_K": 300.0,
        "afinidad1_eV": 1.0, "afinidad2_eV": 4.2})
    assert r3.valores["tipo_alineamiento"].startswith("Tipo III")


def test_recombinacion_srh_y_equilibrio():
    r = _calc("recombinacion_srh")
    assert r.ok
    denom = 2e-6 * (1e20 + 1e16) + 1e-6 * (1e14 + 1e16)
    assert r.valores["recombinacion_neta_m3_s"] == pytest.approx(
        (1e20 * 1e14 - 1e32) / denom)
    req = _calc("recombinacion_srh", {
        "ni_m3": 1e16, "n_m3": 1e16, "p_m3": 1e16, "tau_n_s": 1e-6, "tau_p_s": 2e-6})
    assert req.valores["recombinacion_neta_m3_s"] == pytest.approx(0.0, abs=1e-30)


def test_contacto_schottky_mott_n_y_p():
    r = _calc("contacto_metal_semiconductor")
    assert r.ok
    assert r.valores["barrera_n_eV"] == pytest.approx(0.25)
    assert r.valores["tension_incorporada_Vbi_eV"] == pytest.approx(0.05)
    assert "Schottky" in r.valores["clasificacion"]
    rp = _calc("contacto_metal_semiconductor", {
        "trabajo_metal_eV": 4.3, "afinidad_electronica_eV": 4.05, "Eg_eV": 1.12,
        "tipo": "p", "posicion_fermi_desde_banda_eV": 0.2})
    assert rp.valores["barrera_p_eV"] == pytest.approx(0.87)
    assert rp.valores["tension_incorporada_Vbi_eV"] == pytest.approx(0.67)


def test_fibra_dispersion_modal_y_cromatica():
    r = _calc("fibra_dispersion_modal")
    tau_modal = 10000.0 * 1.46 * ((1.46 - 1.45) / 1.46) / _cte("c")
    tau_crom = 17.0 * 0.1 * 10.0 * 1e-12
    assert r.valores["tau_modal_s"] == pytest.approx(tau_modal)
    assert r.valores["tau_cromatica_s"] == pytest.approx(tau_crom)
    assert r.valores["tau_total_s"] == pytest.approx(math.hypot(tau_modal, tau_crom))
    assert r.valores["tasa_maxima_Hz"] == pytest.approx(
        1.0 / (2.0 * math.hypot(tau_modal, tau_crom)))


def test_enlace_optico_modulado_presupuesto_y_corriente():
    r = _calc("enlace_optico_modulado")
    assert r.ok
    p_out_mw = 10.0 ** (-3.5 / 10.0)
    assert r.valores["potencia_salida_dBm"] == pytest.approx(-3.5)
    assert r.valores["potencia_salida_mW"] == pytest.approx(p_out_mw)
    i_media = p_out_mw / 1000.0 * 0.9
    assert r.valores["corriente_media_A"] == pytest.approx(i_media)
    assert r.valores["corriente_pico_A"] == pytest.approx(1.5 * i_media)
    assert r.valores["corriente_valle_A"] == pytest.approx(0.5 * i_media)


@pytest.mark.parametrize("texto,esperado", [
    ("Calcula la conductividad y el coeficiente Hall de un semiconductor "
     "con las movilidades de electrones y huecos.", "transporte_semiconductor_canonico"),
    ("Calcula Vbi y la anchura de depletion de una union pn de silicio "
     "con polarizacion inversa.", "union_pn_canonica"),
    ("Dispersion modal y cromatica en 10 km de fibra optica: ensanchamiento "
     "del pulso y tasa maxima.", "fibra_dispersion_modal"),
    ("Presupuesto de potencia de un enlace optico modulado con fotodetector: "
     "corriente de salida.", "enlace_optico_modulado"),
])
def test_enunciado_recomienda_estado_solido_y_fotonica(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado
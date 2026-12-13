# SPDX-License-Identifier: MIT
"""Oleada 5 (fisica moderna y materiales): cristalografia, difusion,
vacantes, palanca, masas efectivas, cuasi-Fermi, litografia, guia canal,
niveles atomicos y colision relativista.
"""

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


def test_cristalografia_fcc():
    r = _calc("cristalografia_reticular")
    assert r.ok
    a = 3.61e-10
    assert r.valores["espaciado_d_hkl_m"] == pytest.approx(a / math.sqrt(3))
    assert r.valores["densidad_atomica_m3"] == pytest.approx(4.0 / a ** 3)
    assert r.valores["factor_empaquetamiento"] == pytest.approx(
        math.pi / (3 * math.sqrt(2)))


def test_difusion_arrhenius_y_perfil():
    r = _calc("difusion_arrhenius")
    assert r.ok
    d_esp = 1e-4 * math.exp(-80000.0 / (_cte("R") * 600.0))
    assert r.valores["D_m2_s"] == pytest.approx(d_esp)
    assert r.valores["longitud_difusion_m"] == pytest.approx(math.sqrt(d_esp * 3600.0))
    assert 0.0 < r.valores["concentracion_relativa_en_x"] < 1.0


def test_vacantes_concentracion():
    r = _calc("vacantes_concentracion")
    assert r.ok
    kt_ev = _cte("k_B") / _cte("e") * 1000.0
    esp = math.exp(0.0001 / (_cte("k_B") / _cte("e"))) * math.exp(-1.0 / kt_ev)
    assert r.valores["fraccion_vacantes"] == pytest.approx(esp)


def test_fracciones_palanca():
    r = _calc("fracciones_fase_palanca")
    assert r.ok
    assert r.valores["fraccion_alfa"] == pytest.approx((0.8 - 0.3) / 0.7)
    assert r.valores["fraccion_beta"] == pytest.approx(1 - (0.8 - 0.3) / 0.7)
    with pytest.raises(Exception):
        _calc("fracciones_fase_palanca", {
            "composicion_global": 0.05, "composicion_fase_alfa": 0.1,
            "composicion_fase_beta": 0.8})


def test_masas_efectivas_dos_desde_nc():
    r = _calc("masas_efectivas_dos")
    assert r.ok
    hpl = _cte("h")
    m_esp = (hpl * hpl / (2 * math.pi * _cte("k_B") * 300.0)) * (2.8e25 / 2.0) ** (2.0 / 3.0)
    assert r.valores["masa_dos_kg"] == pytest.approx(m_esp)


def test_cuasi_fermi_no_equilibrio():
    r = _calc("cuasi_fermi_no_equilibrio")
    assert r.ok
    kt_ev = _cte("k_B") / _cte("e") * 300.0
    assert r.valores["delta_EF_eV"] == pytest.approx(kt_ev * math.log(100.0))
    assert r.valores["EF_n_menos_Ei_eV"] + r.valores["Ei_menos_EF_p_eV"] == pytest.approx(
        r.valores["delta_EF_eV"])


def test_litografia_duv_resolucion_dof_dosis():
    r = _calc("litografia_resolucion_dosis")
    assert r.ok
    assert r.valores["CD_min_nm"] == pytest.approx(0.35 * 193.0 / 0.85)
    assert r.valores["DOF_total_nm"] == pytest.approx(193.0 / 0.85 ** 2)
    assert r.valores["margen_dosis"] == pytest.approx(1.2)
    assert r.valores["regimen"] == "DUV"


def test_guia_canal_efectivo_te0():
    r = _calc("guia_canal_efectivo")
    assert r.ok
    assert 1.44 < r.valores["indice_efectivo_TE0"] < 1.5
    assert r.valores["parametro_V"] == pytest.approx(
        (2 * math.pi / 1.55e-6) * 2e-6 * math.sqrt(1.5 ** 2 - 1.44 ** 2))
    assert r.valores["modos_aprox_total"] == 3.0


def test_niveles_atomicos_hidrogenoides_lyman():
    r = _calc("niveles_atomicos_hidrogenoides")
    assert r.ok
    assert r.valores["lambda_transicion_m"] == pytest.approx(1.215e-7, rel=1e-3)
    assert r.valores["delta_E_eV"] == pytest.approx(10.198, rel=1e-3)


def test_colision_relativista_protones_iguales():
    r = _calc("colision_relativista_conservacion")
    assert r.ok
    # Masas iguales, blanco en reposo: en la elástica intercambian velocidades
    assert r.valores["v1_final_m_s"] == pytest.approx(0.0, abs=1.0)
    assert r.valores["v2_final_m_s"] == pytest.approx(1.5e8, rel=1e-9)


@pytest.mark.parametrize("texto,esperado", [
    ("Calcula el espaciado entre planos de Miller (111) de una red fcc por "
     "cristalografia de rayos X.", "cristalografia_reticular"),
    ("Resolucion litografica DUV y profundidad de foco con NA 0.85 y dosis "
     "sobre el umbral del resist.", "litografia_resolucion_dosis"),
    ("Calcu la longitud de onda de la transicion n=2 a n=1 del hidrogeno "
     "con la constante de Rydberg.", "niveles_atomicos_hidrogenoides"),
])
def test_enunciado_recomienda_oleada5(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado
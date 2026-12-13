# SPDX-License-Identifier: MIT
"""Dataset espectroscopico CO (NIST CCCBDB) validado a traves del motor.

El motor (niveles_moleculares_orden_superior) resuelve; el test solo
transcribe la entrada desde el dataset con fuente y el valor oficial de
comparacion (fundamental CCCBDB = 2143 cm-1, entero tabulado; por eso la
tolerancia absoluta es 0.5 cm-1, el redondeo de la fuente).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.physics import datos_espectroscopicos as ds
from academic_core.domain.circuits.physics.calculadoras import calcular


def _calc(op, entrada):
    return calcular({"operacion": op, "entrada": entrada})


def test_co_procedencia_y_valores_transcritos():
    assert ds.PROCEDENCIA_CO["url"].startswith("https://cccbdb.nist.gov/")
    assert ds.PROCEDENCIA_CO["referencia_constantes"] == "2007Iri:389 (segun la tabla CCCBDB)"
    assert ds.CO["omega_e_cm1"] == pytest.approx(2169.756, rel=1e-12)
    assert ds.CO["omega_e_x_e_cm1"] == pytest.approx(13.28803, rel=1e-12)
    assert ds.CO["B_e_cm1"] == pytest.approx(1.931602, rel=1e-12)


def test_co_conversion_a_hz():
    e = ds.entrada_co_orden_superior()
    assert e["frecuencia_vibracion_Hz"] == pytest.approx(2169.756 * 100 * 299792458.0, rel=1e-12)
    assert e["constante_anarmonicidad_xe"] == pytest.approx(13.28803 / 2169.756, rel=1e-12)
    assert e["constante_y_e"] == pytest.approx(0.0104109 / 2169.756, rel=1e-12)
    assert e["constante_rotacional_Hz"] == pytest.approx(1.931602 * 100 * 299792458.0, rel=1e-12)


def test_co_fundamental_vibracional_contra_cccbdb():
    # Intervalo vibracional puro G(1)-G(0) (rotacion anulada, declarado)
    # calculado por el motor frente al fundamental oficial CCCBDB (2143 cm-1).
    r = _calc("niveles_moleculares_orden_superior", ds.entrada_co_orden_superior(incluir_rotacion=False))
    assert r.ok
    n_onda = 1.0 / (r.valores["lambda_m"] * 100.0)
    assert n_onda == pytest.approx(ds.CO["fundamental_cm1"], abs=0.5)


def test_co_rama_r0_con_rotacion_a_mano():
    # Consistencia interna: R(0) completo frente a la formula a mano desde
    # las constantes del dataset (no es el oraculo independiente; lo es el
    # fundamental anterior). d_nu = omega_e(1-2xe+3.25ye) + 2Be - 3alpha_e.
    r = _calc("niveles_moleculares_orden_superior", ds.entrada_co_orden_superior())
    assert r.ok
    xe = ds.CO["omega_e_x_e_cm1"] / ds.CO["omega_e_cm1"]
    ye = ds.CO["omega_e_y_e_cm1"] / ds.CO["omega_e_cm1"]
    esperado = (ds.CO["omega_e_cm1"] * (1.0 - 2.0 * xe + 3.25 * ye)
                + 2.0 * ds.CO["B_e_cm1"] - 3.0 * ds.CO["alpha_e_cm1"])
    n_onda = 1.0 / (r.valores["lambda_m"] * 100.0)
    assert n_onda == pytest.approx(esperado, rel=1e-9)

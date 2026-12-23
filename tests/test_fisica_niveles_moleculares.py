# SPDX-License-Identifier: MIT
"""Tests de niveles moleculares rotovibracionales (Dunham truncado declarado). Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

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


def test_niveles_moleculares_rama_r():
    r = _calc("niveles_moleculares_rotovibracionales")
    assert r.ok
    delta_esp = _cte("h") * (6e13 + 2 * 3e9)  # vib + rot J=0->1 (2*B)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp)
    assert r.valores["numero_onda_cm1"] == pytest.approx(
        delta_esp / (_cte("h") * _cte("c") * 100.0))
    assert r.valores["lambda_m"] == pytest.approx(
        _cte("h") * _cte("c") / delta_esp)


def test_niveles_acoplados_rama_r():
    r = _calc("niveles_moleculares_acoplados")
    assert r.ok
    # R(0): dE = h*(nu + 2B - 3*alpha)  [acopl: -alfa*(1.5*2 - 0.5*0) = -3 alfa]
    delta_esp = _cte("h") * (6e13 + 2 * 3e9 - 3 * 3e7)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp)
    assert r.valores["termino_acoplamiento_J"] == pytest.approx(
        -_cte("h") * 3 * 3e7)


def test_niveles_anarmonicos_rama_r():
    r = _calc("niveles_moleculares_anarmonicos")
    assert r.ok
    # R(0): dE/h = nu*(1 - 2*x_e) + 2*B - 3*alpha (derivacion a mano)
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005) + 2 * 3e9 - 3 * 3e7)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_vibracional_J"] == pytest.approx(
        _cte("h") * 6e13 * (1.0 - 2 * 0.005))


def test_distorsion_centrifuga_rama_r():
    r = _calc("niveles_moleculares_distorsion_centrifuga")
    assert r.ok
    # R(0): dE/h = nu(1-2xe) + 2B - 3alpha - 4D
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005) + 2 * 3e9 - 3 * 3e7 - 4 * 3e4)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_distorsion_centrifuga_J"] == pytest.approx(
        -_cte("h") * 4 * 3e4)


def test_niveles_orden_superior_rama_r():
    r = _calc("niveles_moleculares_orden_superior")
    assert r.ok
    # R(0): dE/h = nu*(1 - 2xe + 3.25*ye) + 2B - 3alpha - 4D - 8H (a mano)
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002))
                              + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_y_e_J"] == pytest.approx(
        _cte("h") * 6e13 * (-0.0002) * (1.5 ** 3 - 0.5 ** 3))
    assert r.valores["termino_H_e_J"] == pytest.approx(-_cte("h") * 0.5 * 8.0)


def test_niveles_tercer_orden_rama_r():
    r = _calc("niveles_moleculares_tercer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze) + 2B - 3alpha - 4D - 8H - 16L
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_z_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-5 * (1.5 ** 4 - 0.5 ** 4), rel=1e-12)
    assert r.valores["termino_L_e_J"] == pytest.approx(-_cte("h") * 0.05 * 16.0, rel=1e-12)
    assert r.valores["termino_y_e_J"] == pytest.approx(
        _cte("h") * 6e13 * (-0.0002) * (1.5 ** 3 - 0.5 ** 3), rel=1e-12)
    # Con ze = Le = 0 se reduce a la op. de segundo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_rotacional_Hz": 3e9,
            "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_tercer_orden",
                  {**base, "constante_z_e": 0.0, "constante_L_e_Hz": 0.0})
    r_seg = _calc("niveles_moleculares_orden_superior", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_seg.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_tercer_orden", {**base, "constante_z_e": float("inf"),
                                                    "constante_L_e_Hz": 0.05})


def test_niveles_cuarto_orden_rama_r():
    r = _calc("niveles_moleculares_cuarto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_f_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-7 * (1.5 ** 5 - 0.5 ** 5), rel=1e-12)
    assert r.valores["termino_M_e_J"] == pytest.approx(-_cte("h") * 0.005 * 32.0, rel=1e-12)
    assert r.valores["termino_z_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-5 * (1.5 ** 4 - 0.5 ** 4), rel=1e-12)
    # Con fe = Me = 0 se reduce a la op. de tercer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuarto_orden",
                  {**base, "constante_f_e": 0.0, "constante_M_e_Hz": 0.0})
    r_ter = _calc("niveles_moleculares_tercer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_ter.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuarto_orden", {**base, "constante_f_e": float("inf"),
                                                    "constante_M_e_Hz": 0.005})


def test_niveles_quinto_orden_rama_r():
    r = _calc("niveles_moleculares_quinto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_g_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-9 * (1.5 ** 6 - 0.5 ** 6), rel=1e-12)
    assert r.valores["termino_N_e_J"] == pytest.approx(-_cte("h") * 0.0005 * 64.0, rel=1e-12)
    assert r.valores["termino_f_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-7 * (1.5 ** 5 - 0.5 ** 5), rel=1e-12)
    # Con ge = Ne = 0 se reduce a la op. de cuarto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quinto_orden",
                  {**base, "constante_g_e": 0.0, "constante_N_e_Hz": 0.0})
    r_cua = _calc("niveles_moleculares_cuarto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_cua.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quinto_orden", {**base, "constante_g_e": float("inf"),
                                                    "constante_N_e_Hz": 0.0005})


def test_niveles_sexto_orden_rama_r():
    r = _calc("niveles_moleculares_sexto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he_vib)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_h_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-11 * (1.5 ** 7 - 0.5 ** 7), rel=1e-12)
    assert r.valores["termino_O_e_J"] == pytest.approx(-_cte("h") * 5e-5 * 128.0, rel=1e-12)
    assert r.valores["termino_g_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-9 * (1.5 ** 6 - 0.5 ** 6), rel=1e-12)
    # Con h_e = O_e = 0 se reduce a la op. de quinto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_sexto_orden",
                  {**base, "constante_h_e_vib": 0.0, "constante_O_e_Hz": 0.0})
    r_qui = _calc("niveles_moleculares_quinto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_qui.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_sexto_orden", {**base, "constante_h_e_vib": float("inf"),
                                                   "constante_O_e_Hz": 5e-5})

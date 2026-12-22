# SPDX-License-Identifier: MIT
"""Ampliaciones del motor para exámenes: comprobaciones independientes y casos de error."""

from __future__ import annotations

import math

import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.errors import ValidationError as AcademicError

ETA0 = 120.0 * math.pi


def _v(operacion, **entrada):
    res = calcular({"operacion": operacion, "entrada": entrada})
    assert res.ok
    return res.valores


def _integral(f, a, b, n=4000):
    h = (b - a) / n
    return (f(a) + f(b) + sum(f(a + i * h) * (4 if i % 2 else 2) for i in range(1, n))) * h / 3.0


def test_energia_del_pulso_sech_por_cuadratura():
    t, u, d = 40e-12, 5e-10, 0.01
    v = _v("incidencia_normal_dielectric_reflexio_transmissio", n1=1.3, n2=2.0, z_interficie_m=1.0, z_sensor_m=0.0,
           pulso={"perfil_campo": "sech", "T_fwhm_s": t, "energia_J": u, "diametro_haz_m": d, "diametro_sensor_m": d})
    s = lambda x: (v["E_inc_pic_V_m"] / math.cosh(x / v["T0_s"])) ** 2 / (ETA0 / 1.3)
    assert _integral(s, -30 * v["T0_s"], 30 * v["T0_s"]) * math.pi * d ** 2 / 4 == pytest.approx(u, rel=1e-6)
    assert v["energia_sensor_J"] == pytest.approx(u * v["transmitancia_T"])


@pytest.mark.parametrize("en_campo", (True, False))
def test_energia_del_pulso_reflejado_por_cuadratura(en_campo):
    s0, area, t = 3.0, 0.02, 5e-9
    v = _v("calculadora_medis_amb_perdues_general", modo="general_semiespacio", c=3e8, frecuencia_hz=1e8,
           epsilon_r=4.0, tan_delta=0.0, conductividad_S_m=0.0, mu_r=1.0, n1=1.0, E0_incidente_V_m=1.0,
           distancia_evaluacion_m=0.1, distancia_sensor_m=0.1,
           pulso_reflejado={"intensidad_pico_W_m2": s0, "area_captacion_m2": area, "T_fwhm_s": t, "fwhm_en_camp": en_campo})
    # potencia gaussiana cuyo FWHM es t (o t/√2 si t es el FWHM del campo)
    fwhm_p = t / math.sqrt(2) if en_campo else t
    p = lambda x: math.exp(-4 * math.log(2) * (x / fwhm_p) ** 2)
    assert v["energia_pulso_reflejado_J"] == pytest.approx((1 / 3) ** 2 * s0 * area * _integral(p, -6 * t, 6 * t), rel=1e-6)


def test_direccion_desde_retardos_invierte_la_operacion_directa():
    sensores = [[0.0, 0.0, 0.0], [2.0, 0.0, 0.0], [0.0, 0.0, 5.0]]
    directa = _v("ona_plana_direccio_arbitraria_i_retards", u_p=[0.6, 0.0, 0.8], u_e=[0.0, 1.0, 0.0], E0=1.0, n=1.0,
                 sensors_pos=sensores)
    inversa = _v("ona_plana_direccio_arbitraria_i_retards", n=1.0, c=299792458.0, retardos_medidos=[
        {"posicion_m": p, "retardo_s": t} for p, t in zip(sensores[1:], directa["retards_sensors_s"][1:])])
    assert inversa["u_p"] == pytest.approx([0.6, 0.0, 0.8])
    with pytest.raises(AcademicError, match="incompatibles"):
        _v("ona_plana_direccio_arbitraria_i_retards", n=1.0, c=3e8,
           retardos_medidos=[{"posicion_m": [3.0, 0.0, 0.0], "retardo_s": 1e-9}])


def test_guia_disenada_para_una_banda_es_monomodo_en_ella():
    base = dict(tipo_guia="rectangular_metalica", c=3e8, epsilon_r=1.0, mu_r=1.0, modo_operacion="TE10", potencia_W=1.0)
    for f, modos in ((2.41e9, 1), (3.69e9, 1), (3.71e9, 2)):
        v = _v("calculadora_guia_ones_rectangular_i_slab", banda_monomodo_hz=[2.4e9, 3.7e9], frecuencia_hz=f, **base)
        assert len(v["modos_propagantes"]) == modos, f
    with pytest.raises(AcademicError):
        _v("calculadora_guia_ones_rectangular_i_slab", banda_monomodo_hz=[2e9, 5e9], frecuencia_hz=3e9, **base)


def test_conductor_por_decaimiento_y_conduccion_equivalente():
    v = _v("calculadora_medis_amb_perdues_general", modo="conductor_por_decaimiento", c=3e8, frecuencia_hz=1e9,
           distancia_m=1e-3, fraccion_residual=0.05, mu_r=1.0)
    # el modo directo, con esa conductividad, tiene que dar el mismo decaimiento (buen conductor)
    directo = _v("calculadora_medis_amb_perdues_general", modo="general_semiespacio", c=3e8, frecuencia_hz=1e9,
                 epsilon_r=1.0, tan_delta=0.0, conductividad_S_m=v["conductividad_S_m"], mu_r=1.0, n1=1.0,
                 E0_incidente_V_m=1.0, distancia_evaluacion_m=1e-3, distancia_sensor_m=1e-3)
    assert math.exp(-directo["alpha_atenuacion_Np_m"] * 1e-3) == pytest.approx(0.05, rel=1e-2)
    with pytest.raises(AcademicError):
        _v("calculadora_medis_amb_perdues_general", modo="conductor_por_decaimiento", c=3e8, frecuencia_hz=1e9,
           distancia_m=1e-3, fraccion_residual=1.0, mu_r=1.0)


def test_elipse_desde_eje_menor_rechaza_potencia_insuficiente():
    with pytest.raises(AcademicError, match="no alcanza"):
        _v("calculadora_polaritzacio_i_cascada_retardadors", u_k=[0, 0, 1], impedancia_intrinseca_ohm=ETA0,
           eje_menor_V_m=5.0, sentido="derechas", potencia_media_W_m2=1e-3)


def test_polarizador_debe_ser_transversal():
    base = dict(c=3e8, epsilon_r=1.0, mu_r=1.0, k_vec=[0, 0, 10.0], campo_E={"Ex": 1.0, "Ey": 1.0, "Ez": 0.0})
    v = _v("calculadora_ona_plana_general", eje_polarizador=[1, 0, 0], **base)
    assert v["densidad_potencia_tras_polarizador_W_m2"] == pytest.approx(v["densidad_potencia_media_W_m2"] / 2)
    with pytest.raises(AcademicError, match="transversal"):
        _v("calculadora_ona_plana_general", eje_polarizador=[0, 0, 1], **base)

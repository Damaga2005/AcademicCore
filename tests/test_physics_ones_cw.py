"""Tests unitarios y de certificación para Análisis Espectral de Ondas Planas (CW).

Basado en el Tema 2 oficial de "Electromagnetismo Aplicado y Sistemas Fotónicos" (ETSETB - UPC):
- P2.1: Transformaciones fasor <-> temporal, Euler y Poynting.
- P2.2: Longitud y número de onda en bandas espectrales (LW, FM, UHF, microondas, óptico).
- P2.3: Onda plana 1D en aire a 100 MHz.
- P2.4: Evaluación continua (Noviembre 2020) en dieléctrico n=1.54 a 5 GHz.
- P2.5: Onda 3D con transversales complejas D = -j sqrt(2) V/m en n=3.
- P2.6: Inversión paramétrica a, b, c y E0 = 336.3 mV/m a 600 MHz.
- P2.7 y P2.8: Ondas en dieléctrico n=2, frecuencias 300 MHz y 150 MHz.
- P2.9: Permitividad eps_r=4 con potencia ajustada a impedancia intrínseca.
- P2.10: Tríada ortogonal u_k = u_E x u_H con H0 = 0.13 A/m a 15 MHz.
- P2.11: Flujo de Poynting en apertura finita y extracción de E0 = 5 V/m.
- P2.12: Restricciones de polarización y ángulo pi/3 con eje Y (E0 = 13.73 V/m).
- P2.13: Condición de contorno instantánea y parámetro complejo A = j 2/sqrt(3).
- Criterios de aproximación de onda plana vs difracción de Huygens.
"""

from __future__ import annotations

import math
import pytest

from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.contrato import VERIFIED


def test_p2_1_conversio_temporal_fasorial():
    """Valida transformaciones directas e inversas fasor-temporal según P2.1."""
    # Fasor a temporal
    res_fasor = calcular({
        "operacion": "conversio_temporal_fasorial_i_poynting",
        "entrada": {
            "modo": "fasor_a_temporal",
            "frecuencia": 1.0e8,
            "Ex_re": 2.0,
            "Ex_im": 1.0,
            "Ey_re": 0.0,
            "Ey_im": -2.0,
            "Ez_re": 0.0,
            "Ez_im": 0.0,
        },
    })
    assert res_fasor.ok
    assert math.isclose(res_fasor.valores["amplitud_Ax"], math.sqrt(5.0), rel_tol=1e-4)
    assert math.isclose(res_fasor.valores["amplitud_Ay"], 2.0, rel_tol=1e-4)

    # Temporal a fasor con cos y sin
    res_temp = calcular({
        "operacion": "conversio_temporal_fasorial_i_poynting",
        "entrada": {
            "modo": "temporal_a_fasor",
            "frecuencia": 1.0e8,
            "terminos": [
                {"amplitud": 2.0, "fase": 0.0, "es_seno": False},
                {"amplitud": 3.0, "fase": 0.0, "es_seno": True},
            ],
        },
    })
    assert res_temp.ok
    # 2 cos(wt) + 3 sin(wt) => fasor = 2 - j 3 => |fasor| = sqrt(4 + 9) = sqrt(13) ~ 3.6055
    assert math.isclose(res_temp.valores["amplitud_fasor"], math.sqrt(13.0), rel_tol=1e-4)


def test_p2_2_espectre_freq_i_bandes():
    """Verifica longitudes y números de onda en el vacío y dieléctrico según P2.2."""
    casos = [
        (270.0e3, 1111.1, 0.00565),
        (92.5e6, 3.243, 1.937),
        (440.0e6, 0.6818, 9.215),
        (2.5e9, 0.12, 52.36),
        (5.0e14, 0.6e-6, 10.47e6),
    ]
    for f, lambda_esp, k_esp in casos:
        res = calcular({
            "operacion": "espectre_freq_i_propagacio_medi",
            "entrada": {"frecuencia": f, "epsilon_r": 1.0, "mu_r": 1.0, "c": 3.0e8},
        })
        assert res.ok
        assert math.isclose(res.valores["lambda_0_m"], lambda_esp, rel_tol=1e-2)
        assert math.isclose(res.valores["k_0_rad_m"], k_esp, rel_tol=1e-2)

    # Caso en dieléctrico eps_r = 9 => n = 3
    res_diel = calcular({
        "operacion": "espectre_freq_i_propagacio_medi",
        "entrada": {"frecuencia": 440.0e6, "epsilon_r": 9.0, "mu_r": 1.0, "c": 300000000.0},
    })
    assert res_diel.ok
    assert math.isclose(res_diel.valores["indice_refraccion"], 3.0, rel_tol=1e-5)
    assert math.isclose(res_diel.valores["lambda_medio_m"], 0.6818 / 3.0, rel_tol=1e-2)
    assert math.isclose(res_diel.valores["k_medio_rad_m"], 9.215 * 3.0, rel_tol=1e-2)


def test_p2_3_ona_plana_aire_100mhz():
    """Verifica onda plana 1D en aire propagating en +z a 100 MHz (P2.3)."""
    res = calcular({
        "operacion": "ona_plana_1d_harmonico_medi",
        "entrada": {
            "direccion": "+z",
            "frecuencia": 100.0e6,
            "H0": 1.0 / math.pi,
            "dir_H": [1.0, 1.0, 0.0],
            "n": 1.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    # k = 2 pi / 3 rad/m
    assert math.isclose(res.valores["numero_onda_k_rad_m"], 2.0 * math.pi / 3.0, rel_tol=1e-4)
    # Pav = 60 / pi W/m^2 ~ 19.1 W/m^2
    assert math.isclose(res.valores["densidad_potencia_media_W_m2"], 60.0 / math.pi, rel_tol=1e-2)


def test_p2_4_examen_evaluacion_continua_dielectrico():
    """Verifica ejercicio de examen de evaluación continua UPC (Nov 2020) P2.4."""
    res = calcular({
        "operacion": "ona_plana_1d_harmonico_medi",
        "entrada": {
            "direccion": "-z",
            "frecuencia": 5.0e9,
            "H0": 12.5e-3,
            "dir_H": [1.0, 1.0, 0.0],
            "n": 1.54,
            "c": 300000000.0,
        },
    })
    assert res.ok
    # lambda = 3.9 cm = 0.039 m
    assert math.isclose(res.valores["longitud_onda_m"], 0.03896, rel_tol=1e-2)
    # k = 161.27 rad/m
    assert math.isclose(res.valores["numero_onda_k_rad_m"], 161.27, rel_tol=1e-2)
    # v_fase = 1.948e8 m/s
    assert math.isclose(res.valores["velocidad_fase_m_s"], 3.0e8 / 1.54, rel_tol=1e-4)


def test_p2_5_ona_3d_complexa_transversalitat():
    """Verifica onda plana 3D con componentes complejas en n=3 (P2.5)."""
    res = calcular({
        "operacion": "ona_plana_3d_complexa_transversalitat",
        "entrada": {
            "n": 3.0,
            "k_vec": [2.0 * math.pi, math.sqrt(3.0) * math.pi, math.sqrt(2.0) * math.pi],
            "Ey_re": math.sqrt(6.0),
            "Ey_im": math.sqrt(6.0),
            "Ez_re": -3.0,
            "Ez_im": -1.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    # D = -j sqrt(2) V/m => Re[D] = 0, Im[D] = -sqrt(2) ~ -1.4142
    assert math.isclose(res.valores["D_re"], 0.0, abs_tol=1e-7)
    assert math.isclose(res.valores["D_im"], -math.sqrt(2.0), rel_tol=1e-4)
    # f = 150 MHz, lambda = 2/3 m, T = 6.67 ns
    assert math.isclose(res.valores["frecuencia_hz"], 150.0e6, rel_tol=1e-4)
    assert math.isclose(res.valores["longitud_onda_m"], 2.0 / 3.0, rel_tol=1e-4)
    assert math.isclose(res.valores["periodo_s"], 1.0 / 150.0e6, rel_tol=1e-4)
    # Pav = 1 / (10 pi) * (2 x + sqrt(3) y + sqrt(2) z) => modulo = 3 / (10 pi) ~ 0.09549 W/m^2
    assert math.isclose(res.valores["densidad_potencia_media_W_m2"], 3.0 / (10.0 * math.pi), rel_tol=1e-3)
    p_vec = res.valores["vector_poynting_medio"]
    assert math.isclose(p_vec[0], 2.0 / (10.0 * math.pi), rel_tol=1e-3)
    assert math.isclose(p_vec[1], math.sqrt(3.0) / (10.0 * math.pi), rel_tol=1e-3)
    assert math.isclose(p_vec[2], math.sqrt(2.0) / (10.0 * math.pi), rel_tol=1e-3)


def test_p2_6_inversio_parametres_potencia():
    """Verifica inversión de coeficientes a, b, c y amplitud E0 en P2.6."""
    res = calcular({
        "operacion": "inversio_parametres_ona_plana_i_potencia",
        "entrada": {
            "frecuencia": 600.0e6,
            "potencia_media": 6.0e-3,
            "campo_fijo": [[2 * math.sqrt(3), -math.sqrt(3)], [2, 4], [0, 1]],
            "campo_por_a": [[0, 0], [0, 0], [-1, 0]],
            "direccion_fija": [0, 0, math.sqrt(3)],
            "direccion_por_c": [1, 0, 0],
            "c": 300000000.0,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["parametro_a"], 2.0, rel_tol=1e-5)
    assert math.isclose(res.valores["parametro_b"], 2.0 * math.pi, rel_tol=1e-4)
    assert math.isclose(res.valores["parametro_c"], 1.0, rel_tol=1e-5)
    # E0 = 336.3 mV/m
    assert math.isclose(res.valores["E0_mV_m"], 336.3, rel_tol=1e-2)


def test_p2_9_ona_plana_ajust_impedancia():
    """Verifica onda plana en dieléctrico eps_r=4 con Pav = eta/2 (P2.9)."""
    res = calcular({
        "operacion": "ona_plana_medi_permetivitat_i_potencia_ajustada",
        "entrada": {
            "epsilon_r": 4.0,
            "k_y": 3.0 * math.pi,
            "campo": [[1, 1], [0, 0], [-1, 1]],
            "potencia_sobre_eta": 0.5,
            "c": 300000000.0,
        },
    })
    assert res.ok
    # f = 225 MHz
    assert math.isclose(res.valores["frecuencia_MHz"], 225.0, rel_tol=1e-4)
    # eta = 60 pi Ohm ~ 188.5 Ohm
    assert math.isclose(res.valores["impedancia_intrinseca_ohm"], 60.0 * math.pi, rel_tol=1e-4)
    # E0 = 30 pi V/m ~ 94.25 V/m
    assert math.isclose(res.valores["E0_V_m"], 30.0 * math.pi, rel_tol=1e-4)


def test_p2_10_triada_ortogonal():
    """Verifica tríada ortogonal u_k = u_E x u_H con H0=0.13 A/m (P2.10)."""
    res = calcular({
        "operacion": "ona_plana_triada_ortogonal_camp_i_propagacio",
        "entrada": {
            "dir_H": [1.0, 3.0, 0.0],
            "dir_E": [3.0, -1.0, math.sqrt(6.0)],
            "H0": 0.13,
            "frecuencia": 15.0e6,
            "c": 300000000.0,
        },
    })
    assert res.ok
    # E0 = eta0 * H0 = 120 pi * 0.13 ~ 49.0 V/m
    assert math.isclose(res.valores["E0_V_m"], 120.0 * math.pi * 0.13, rel_tol=1e-3)
    # Pav = 3.18 W/m^2
    assert math.isclose(res.valores["densidad_potencia_media_W_m2"], 3.18, rel_tol=1e-2)


def test_p2_11_flux_potencia_apertura():
    """Verifica flujo de potencia a través de apertura y extracción de E0 = 5 V/m (P2.11)."""
    res = calcular({
        "operacion": "flux_potencia_superficie_finita_apertura",
        "entrada": {
            "kx": -2.0 * math.sqrt(2.0) * math.pi,
            "ky": 2.0 * math.sqrt(2.0) * math.pi,
            "kz": 0.0,
            "potencia_total_W": 11.7e-3,
            "area_m2": 0.5,
            "normal_superficie": [-1.0, 0.0, 0.0],
            "c": 300000000.0,
        },
    })
    assert res.ok
    # f = 600 MHz, lambda = 0.5 m
    assert math.isclose(res.valores["frecuencia_hz"], 600.0e6, rel_tol=1e-4)
    assert math.isclose(res.valores["longitud_onda_m"], 0.5, rel_tol=1e-4)
    # E0 = 5.0 V/m
    assert math.isclose(res.valores["E0_V_m"], 5.0, rel_tol=1e-2)


def test_p2_12_reconstruccio_polaritzacio_angles():
    """Verifica reconstrucción de onda plana con ángulo pi/3 y componentes nulas (P2.12)."""
    res = calcular({
        "operacion": "reconstruccio_ona_restriccions_geometriches",
        "entrada": {
            "frecuencia": 450.0e6,
            "potencia_media": 1.0,
            "angulo_y_rad": math.pi / 3.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    # Ex = sqrt(60 pi) ~ 13.73 V/m
    assert math.isclose(res.valores["Ex_V_m"], math.sqrt(60.0 * math.pi), rel_tol=1e-3)
    assert math.isclose(res.valores["k0_rad_m"], 3.0 * math.pi, rel_tol=1e-4)
    # u_k = [sqrt(3)/2, 1/2, 0]
    assert math.isclose(res.valores["u_k"][0], math.sqrt(3.0) / 2.0, rel_tol=1e-4)
    assert math.isclose(res.valores["u_k"][1], 0.5, rel_tol=1e-4)
    assert math.isclose(res.valores["u_k"][2], 0.0, abs_tol=1e-7)


def test_p2_13_condicions_contorn_fase_polaritzacio():
    """Verifica parámetro complejo A = j 2/sqrt(3) a partir de contorno temporal (P2.13)."""
    res = calcular({
        "operacion": "ona_plana_condicions_contorn_fase_i_polaritzacio",
        "entrada": {
            "n": 3.0,
            "frecuencia": 300.0e6,
            "E0": 30.0 * math.pi,
            "potencia_media": 60.0 * math.pi,
            "campo_por_A": [[1, 0], [0, 0], [0, 0]],
            "campo_fijo": [[0, 0], [0, math.sqrt(3)], [0, -1]],
            "direccion_propagacion": [0, 1, math.sqrt(3)],
            "contorno_posicion_m": [5, 0, 0],
            "contorno_omega_t_rad": math.pi,
            "c": 300000000.0,
        },
    })
    assert res.ok
    assert math.isclose(res.valores["alpha_rad_m"], 3.0 * math.pi, rel_tol=1e-4)
    assert math.isclose(res.valores["A_re"], 0.0, abs_tol=1e-7)
    assert math.isclose(res.valores["A_im"], 2.0 / math.sqrt(3.0), rel_tol=1e-4)


def test_difraccio_criteri_ona_plana():
    """Verifica criterios de difracción de Huygens y número de Fresnel (Sec. 2.3)."""
    res = calcular({
        "operacion": "difraccio_obertura_i_criteri_ona_plana",
        "entrada": {
            "frecuencia": 1.0e9,
            "diametro_apertura": 1.0,
            "distancia_L": 2.0,
            "c": 300000000.0,
        },
    })
    assert res.ok
    assert res.valores["distancia_rayleigh_m"] > 0
    assert res.valores["numero_fresnel"] > 0


def test_condiciones_contorno_generales():
    # Interfaz z=0, normal +z: E_tangencial continua (0.8), H_tangencial
    # continua con K=0, D/B normales nulas en ambos lados.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.calculadoras import calcular
    def _c(entrada):
        return calcular({"operacion": "condiciones_contorno_em_general", "entrada": entrada})
    base = {
        "normal": [0.0, 0.0, 1.0],
        "E1": [[0.8, 0.0], [0.0, 0.0], [0.0, 0.0]], "E2": [[0.8, 0.0], [0.0, 0.0], [0.0, 0.0]],
        "H1": [[0.0, 0.0], [0.002, 0.0], [0.0, 0.0]], "H2": [[0.0, 0.0], [0.002, 0.0], [0.0, 0.0]],
        "D1": [[1.4169e-11, 0.0], [0.0, 0.0], [0.0, 0.0]], "D2": [[2.8338e-11, 0.0], [0.0, 0.0], [0.0, 0.0]],
        "B1": [[0.0, 0.0], [2.5133e-9, 0.0], [0.0, 0.0]], "B2": [[0.0, 0.0], [2.5133e-9, 0.0], [0.0, 0.0]],
        "corriente_superficial_A_m": [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        "carga_superficial_C_m2": [0.0, 0.0]}
    r = _c(base)
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["cumple_condiciones"] == 1.0
    assert r.valores["residuo_E_tangencial_V_m"] == pytest.approx(0.0, abs=1e-15)
    # Con corriente superficial K = -0.001 xhat, H2y = 0.003 tambien cumple.
    r_k = _c(dict(base, H2=[[0.0, 0.0], [0.003, 0.0], [0.0, 0.0]],
                  corriente_superficial_A_m=[[-0.001, 0.0], [0.0, 0.0], [0.0, 0.0]]))
    assert r_k.ok and r_k.valores["cumple_condiciones"] == 1.0
    # Violacion de E tangencial: residuo 0.1 V/m y sello discrepante.
    r_bad = _c(dict(base, E2=[[0.9, 0.0], [0.0, 0.0], [0.0, 0.0]]))
    assert not r_bad.ok
    assert r_bad.valores["residuo_E_tangencial_V_m"] == pytest.approx(0.1, rel=1e-12)
    assert r_bad.valores["cumple_condiciones"] == 0.0
    with pytest.raises(Exception):
        _c(dict(base, normal=[0.0, 0.0, 2.0]))


def test_inversion_parametrica_con_otros_datos():
    """Los parámetros salen del campo dado, no del enunciado P2.6: otra estructura, otra solución."""
    # E = E0·[(1, 0, -a)], k = b·(c, 0, 1): k·E = c - a = 0 no fija a y c a la vez
    base = {"frecuencia": 3.0e8, "potencia_media": 1.0, "c": 3.0e8, "direccion_fija": [0, 0, 1],
            "direccion_por_c": [1, 0, 0], "campo_por_a": [[0, 0], [0, 0], [-1, 0]]}
    from academic_core.errors import ValidationError

    with pytest.raises(ValidationError, match="única"):
        calcular({"operacion": "inversio_parametres_ona_plana_i_potencia",
                  "entrada": {**base, "campo_fijo": [[1, 0], [0, 0], [0, 0]]}})
    # E = E0·(1+j, 2, -a-3j): k·E = c(1+j) - a - 3j = 0 -> c = 3, a = 3
    v = calcular({"operacion": "inversio_parametres_ona_plana_i_potencia",
                  "entrada": {**base, "campo_fijo": [[1, 1], [2, 0], [0, -3]]}}).valores
    assert v["parametro_a"] == pytest.approx(3.0)
    assert v["parametro_c"] == pytest.approx(3.0)
    assert v["parametro_b"] == pytest.approx(2.0 * math.pi / math.sqrt(10.0))
    assert v["E0_V_m"] == pytest.approx(math.sqrt(2 * 120 * math.pi / (2 + 4 + 18)))


def test_potencia_ajustada_sigue_al_campo_dado():
    base = {"epsilon_r": 4.0, "k_y": 3.0 * math.pi, "c": 3.0e8, "potencia_media": 1.0}
    op = "ona_plana_medi_permetivitat_i_potencia_ajustada"
    uno = calcular({"operacion": op, "entrada": {**base, "campo": [[1, 0], [0, 0], [0, 0]]}}).valores["E0_V_m"]
    dos = calcular({"operacion": op, "entrada": {**base, "campo": [[2, 0], [0, 0], [0, 0]]}}).valores["E0_V_m"]
    assert uno == pytest.approx(math.sqrt(2 * 60 * math.pi)) and dos == pytest.approx(uno / 2)

# SPDX-License-Identifier: MIT
"""Oleada 7 (cierre de huecos de la matriz): calor 2D, magnetizacion de
solidos Langevin/Brillouin, niveles moleculares rotovibracionales,
umbral relativista de produccion y fluencia Kelvin-Voigt."""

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


def test_calor_2d_centro_y_convergencia():
    r = _calc("simulacion_calor_2d_explicita")
    assert r.ok
    # Bordes 350/250/300/300: el centro estacionario es la media de bordes
    assert r.valores["T_centro_K"] == pytest.approx(300.0, abs=2.0)
    assert r.valores["diferencia_convergencia_K"] < 1.0
    assert r.valores["T_min_K"] >= 250.0 and r.valores["T_max_K"] <= 350.0


def test_langevin_alpha_uno_valor_conocido():
    # alpha = mu*B/(kB*T) = 1 eligiendo mu = kB*T/B
    r = _calc("magnetizacion_langevin_brillouin", {
        "modo": "langevin", "momento_magnetico_medio_J_T": _cte("k_B") * 1.0,
        "B_T": 1.0, "T_K": 1.0, "magnetizacion_saturacion_A_m": 100.0})
    assert r.ok
    # L(1) = coth(1) - 1 = 0.3130352855 (valor tabulado)
    assert r.valores["magnetizacion_relativa_M_sobre_Ms"] == pytest.approx(
        0.3130352854993315, rel=1e-9)
    assert r.valores["magnetizacion_A_m"] == pytest.approx(31.30352855, rel=1e-8)


def test_brillouin_espin_mitad_es_tanh():
    # J=1/2: B_J(x) = tanh(x); x=1 eligiendo B = kB*T/(g*muB*J)
    temp, g_factor, j_val = 1.0, 2.0, 0.5
    campo = _cte("k_B") * temp / (g_factor * _cte("mu_B") * j_val)
    r = _calc("magnetizacion_langevin_brillouin", {
        "modo": "brillouin", "J": j_val, "factor_g": g_factor,
        "B_T": campo, "T_K": temp, "magnetizacion_saturacion_A_m": 100.0})
    assert r.ok
    assert r.valores["argumento_alpha"] == pytest.approx(1.0, rel=1e-12)
    assert r.valores["magnetizacion_relativa_M_sobre_Ms"] == pytest.approx(
        math.tanh(1.0), rel=1e-9)


def test_niveles_moleculares_rama_r():
    r = _calc("niveles_moleculares_rotovibracionales")
    assert r.ok
    delta_esp = _cte("h") * (6e13 + 2 * 3e9)  # vib + rot J=0->1 (2*B)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp)
    assert r.valores["numero_onda_cm1"] == pytest.approx(
        delta_esp / (_cte("h") * _cte("c") * 100.0))
    assert r.valores["lambda_m"] == pytest.approx(
        _cte("h") * _cte("c") / delta_esp)


def test_umbral_cuatro_protones():
    r = _calc("umbral_produccion_relativista")
    assert r.ok
    mp = 1.67262192369e-27
    e_esperada_ev = 6.0 * mp * _cte("c") ** 2 / _cte("e")  # kinetica umbral = 6 mp c^2
    assert r.valores["E_umbral_cinetica_eV"] == pytest.approx(e_esperada_ev, rel=1e-9)
    assert r.valores["E_umbral_total_eV"] == pytest.approx(
        7.0 * mp * _cte("c") ** 2 / _cte("e"), rel=1e-9)


def test_kelvin_voigt_en_un_tau():
    r = _calc("viscoelasticidad_kelvin_voigt")
    assert r.ok
    assert r.valores["tau_relajacion_s"] == pytest.approx(100.0)
    assert r.valores["deformacion"] == pytest.approx(
        0.01 * (1.0 - math.exp(-1.0)))


@pytest.mark.parametrize("texto,esperado", [
    ("Calcula la magnetizacion superparamagnetica usando la funcion de "
     "Langevin para las particulas.", "magnetizacion_langevin_brillouin"),
    ("Calcula el umbral de produccion relativista para protones sobre "
     "blanco fijo.", "umbral_produccion_relativista"),
])
def test_enunciado_recomienda_oleada7(texto, esperado):
    assert proponer_borrador(texto).operacion == esperado

def test_tensor_3d_uniaxial_y_cortante_puro():
    def tens(sxx=0.0, syy=0.0, szz=0.0, sxy=0.0, sxz=0.0, syz=0.0):
        return _calc("tensor_tensiones_3d_principales", {
            "sxx_Pa": sxx, "syy_Pa": syy, "szz_Pa": szz,
            "sxy_Pa": sxy, "sxz_Pa": sxz, "syz_Pa": syz})

    uni = tens(sxx=100e6)
    assert uni.ok
    assert uni.valores["tension_principal_max_Pa"] == pytest.approx(100e6, rel=1e-12)
    assert uni.valores["tension_principal_min_Pa"] == pytest.approx(0.0, abs=1.0)
    assert uni.valores["tension_von_mises_Pa"] == pytest.approx(100e6, rel=1e-12)
    assert uni.valores["criterio_tresca_Pa"] == pytest.approx(100e6, rel=1e-12)

    cort = tens(sxy=50e6)  # cortante puro: principales +/-tau, von Mises = sqrt(3)*tau
    assert cort.ok
    assert cort.valores["tension_principal_max_Pa"] == pytest.approx(50e6, rel=1e-9)
    assert cort.valores["tension_principal_min_Pa"] == pytest.approx(-50e6, rel=1e-9)
    assert cort.valores["tension_von_mises_Pa"] == pytest.approx(
        math.sqrt(3.0) * 50e6, rel=1e-9)

    diag = tens(sxx=-10.0, syy=30.0, szz=20.0)  # diagonal: ordena descendente
    assert diag.valores["tension_principal_max_Pa"] == pytest.approx(30.0)
    assert diag.valores["tension_principal_media_Pa"] == pytest.approx(20.0)
    assert diag.valores["tension_principal_min_Pa"] == pytest.approx(-10.0)
    assert diag.valores["presion_hidrostatica_Pa"] == pytest.approx(-40.0 / 3.0)


def test_seidel_terminos_aislados_y_borde():
    base = {"W040_esferica_lambdas": 0.0, "W131_coma_lambdas": 0.0,
            "W222_astigmatismo_lambdas": 0.0, "W220_curvatura_campo_lambdas": 0.0,
            "W311_distorsion_lambdas": 0.0, "altura_campo_relativa": 0.5,
            "longitud_onda_nm": 550.0}
    solo_coma = _calc("aberraciones_seidel_aplicacion",
                      dict(base, W131_coma_lambdas=0.04))
    assert solo_coma.ok
    assert solo_coma.valores["W_borde_theta0_lambdas"] == pytest.approx(0.02)
    assert solo_coma.valores["W_borde_theta90_lambdas"] == pytest.approx(0.0, abs=1e-15)
    assert solo_coma.valores["termino_coma_borde_lambdas"] == pytest.approx(0.02)

    solo_dist = _calc("aberraciones_seidel_aplicacion",
                      dict(base, W311_distorsion_lambdas=0.08))
    assert solo_dist.valores["W_borde_theta0_lambdas"] == pytest.approx(0.08 * 0.125)
    assert solo_dist.valores["W_borde_theta0_nm"] == pytest.approx(0.01 * 550.0)

    mezcla = _calc("aberraciones_seidel_aplicacion", dict(muestras.MUESTRAS[
        "aberraciones_seidel_aplicacion"]))
    assert mezcla.ok
    h = 0.7
    w90_esp = 0.05 + (0.03 + 0.01) * h * h  # esferica + astig(cos90=0-> solo curvatura) en theta90: W040 + W220 h^2
    assert mezcla.valores["W_borde_theta90_lambdas"] == pytest.approx(
        0.05 + 0.01 * h * h)
    assert mezcla.valores["W_borde_theta0_lambdas"] == pytest.approx(
        0.05 + 0.02 * h + 0.03 * h * h + 0.01 * h * h + 0.015 * h ** 3)

def test_oscilador_cuantico_niveles_e_incertidumbres():
    hbar_lit = 1.054571817e-34  # CODATA, literal independiente del catalogo
    masa, frec = 1e-25, 1e12
    omega = 2.0 * math.pi * frec
    r0 = _calc("oscilador_cuantico_armonico",
               {"masa_kg": masa, "frecuencia_Hz": frec, "n": 0})
    assert r0.ok
    assert r0.valores["energia_punto_cero_J"] == pytest.approx(
        0.5 * hbar_lit * omega, rel=1e-9)
    assert r0.valores["producto_incertidumbre_J_s"] == pytest.approx(
        0.5 * hbar_lit, rel=1e-9)
    r2 = _calc("oscilador_cuantico_armonico")
    assert r2.ok
    # E2/E0 = 2.5/0.5 = 5 (identidad de ratios, oraculo independiente)
    assert r2.valores["energia_nivel_J"] / r0.valores["energia_nivel_J"] == pytest.approx(5.0)
    # dx escala como sqrt(n+1/2): dx2/dx0 = sqrt(5)
    assert (r2.valores["incertidumbre_posicion_m"]
            / r0.valores["incertidumbre_posicion_m"]) == pytest.approx(math.sqrt(5.0))
    assert r2.valores["separacion_entre_niveles_J"] == pytest.approx(
        hbar_lit * omega, rel=1e-9)

def test_colision_con_creacion_conserva_e_p():
    r = _calc("colision_relativista_creacion")
    assert r.ok
    mp = 1.67262192369e-27
    c = _cte("c")
    mc2 = mp * c * c
    # s = 2 m^2 + 2 m E_a = 2 m^2 + 16 m^2 = 18 m^2 (unidades mc^2); Q = sqrt(18)-4 en mc^2
    q_esp = (math.sqrt(18.0) - 4.0) * mc2
    assert r.valores["energia_disponible_cm_J"] == pytest.approx(q_esp, rel=1e-9)
    e_tot_esp = 8.0 * mc2 + mc2
    assert (r.valores["energia_producto1_lab_J"]
            + r.valores["energia_producto2_lab_J"]) == pytest.approx(e_tot_esp, rel=1e-12)
    # Por debajo del umbral del canal: error declarado, no resultado inventado
    with pytest.raises(Exception):
        _calc("colision_relativista_creacion", {
            "masa_proyectil_kg": mp, "masa_blanco_kg": mp,
            "masa_producto1_kg": mp, "masa_producto2_kg": 3 * mp,
            "energia_proyectil_total_J": 2.0 * mc2})

def test_preisach_historia_conocida():
    # Historia triangular -0.05 -> +0.05 -> -0.05 -> +0.02 con 3 hysterones
    r = _calc("histeresis_play_preisach_elemental")
    assert r.ok
    # Al final H=0.02: conmutan los de c=0.001/0.005 (0.4+0.35) pero el de
    # c=0.02 no (hace falta H > c estricto) -> M/Ms = 0.75 - 0.25 = 0.5
    assert r.valores["magnetizacion_relativa_final"] == pytest.approx(0.5)
    # Historia corta calculable a mano
    r2 = _calc("histeresis_play_preisach_elemental", {
        "historia_campo_T": [0.006, -0.006, 0.003],
        "anchos_coercitivos_T": [0.005, 0.002],
        "pesos_hysterones": [0.5, 0.5],
        "magnetizacion_saturacion_A_m": 100.0})
    assert r2.ok
    # 0.006: ambos arriba (+1); -0.006: ambos abajo (-1); 0.003: solo el de
    # c=0.002 conmuta arriba -> M/Ms = 0.5*(+1) + 0.5*(-1) = 0
    assert r2.valores["magnetizacion_relativa_final"] == pytest.approx(0.0, abs=1e-15)
    assert r2.valores["numero_conmutaciones"] == 5.0


def test_niveles_acoplados_rama_r():
    r = _calc("niveles_moleculares_acoplados")
    assert r.ok
    # R(0): dE = h*(nu + 2B - 3*alpha)  [acopl: -alfa*(1.5*2 - 0.5*0) = -3 alfa]
    delta_esp = _cte("h") * (6e13 + 2 * 3e9 - 3 * 3e7)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp)
    assert r.valores["termino_acoplamiento_J"] == pytest.approx(
        -_cte("h") * 3 * 3e7)

def test_seccion_eficaz_interp_y_probabilidad():
    r = _calc("secciones_eficaces_reaccion")
    assert r.ok
    # E=0.55 entre (0.1,1) y (1,2) barn: interpolacion lineal -> 1.5 barn
    assert r.valores["seccion_eficaz_barn"] == pytest.approx(1.5, rel=1e-12)
    # n=1e28, sigma=1.5e-28 m2 -> lambda = 2/3 m; grosor = lambda -> P = 1-e^-1
    assert r.valores["camino_libre_medio_m"] == pytest.approx(2.0 / 3.0, rel=1e-9)
    assert r.valores["probabilidad_reaccion"] == pytest.approx(1.0 - math.exp(-1.0), rel=1e-9)
    with pytest.raises(Exception):  # fuera de rango: sin extrapolacion inventada
        _calc("secciones_eficaces_reaccion", {
            "energias_MeV": [0.1, 1.0], "secciones_barn": [1.0, 2.0],
            "energia_incidente_MeV": 5.0, "numero_densidad_m3": 1e28,
            "grosor_blanco_m": 0.1, "masa_proyectil_kg": 1.67e-27})


def test_niveles_anarmonicos_rama_r():
    r = _calc("niveles_moleculares_anarmonicos")
    assert r.ok
    # R(0): dE/h = nu*(1 - 2*x_e) + 2*B - 3*alpha (derivacion a mano)
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005) + 2 * 3e9 - 3 * 3e7)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_vibracional_J"] == pytest.approx(
        _cte("h") * 6e13 * (1.0 - 2 * 0.005))

def test_dinamica_inversa_parabola_exacta():
    # x = t^2 -> a = 2 constante; diferencias centradas exactas en parabolas
    r = _calc("dinamica_inversa_fuerza_variable")
    assert r.ok
    assert r.valores["aceleracion_maxima_abs_m_s2"] == pytest.approx(2.0, rel=1e-9)
    assert r.valores["fuerza_maxima_abs_N"] == pytest.approx(4.0, rel=1e-9)
    # Trabajo = F * dx total entre interiores = 4*(x(0.9)-x(0.1)) = 4*(0.81-0.01)
    assert r.valores["trabajo_neto_J"] == pytest.approx(4.0 * 0.8, rel=1e-9)
    assert r.valores["trabajo_neto_J"] == pytest.approx(
        r.valores["delta_energia_cinetica_J"], rel=1e-9)


def test_seidel_una_superficie_a_mano():
    r = _calc("seidel_desde_traza_paraxial")
    assert r.ok
    # n=1->1.5, R=0.1 (Phi=5/m), y=0.01, ybar=0.005, u=0.01, ubar=0.002
    # u' = (0.01 - 0.01*5)/1.5 = -0.0266667; du/n = u'/1.5 - u = -0.0277778
    du_n = (0.01 - 0.05) / 1.5 / 1.5 - 0.01
    a_marg, a_prin, y = 0.01, 0.002, 0.01
    # ubar' con la misma refraccion: du_p/n usa ubar: (0.002-0.005*5)/1.5/1.5 - 0.002
    du_p = (0.002 - 0.005 * 5) / 1.5 / 1.5 - 0.002
    assert du_n == pytest.approx(-0.027777777777777776)
    assert r.valores["S_I_esferica_m"] == pytest.approx(-a_marg * a_marg * y * du_n)
    assert r.valores["S_III_astigmatismo_m"] == pytest.approx(
        -a_prin * a_prin * y * du_p)
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(5.0 / 1.5)

def test_operadores_escalera_conmutador_y_x2():
    r = _calc("operadores_escalera_armonico")
    assert r.ok
    assert r.valores["coeficiente_bajar"] == pytest.approx(math.sqrt(2.0))
    assert r.valores["coeficiente_subir"] == pytest.approx(math.sqrt(3.0))
    assert r.valores["conmutador_a_ada"] == pytest.approx(1.0, rel=1e-12)
    hbar_lit = 1.054571817e-34
    omega = 2.0 * math.pi * 1e12
    assert r.valores["x2_esperado_m2"] == pytest.approx(
        hbar_lit / (2.0 * 1e-25 * omega) * 5.0, rel=1e-9)
    r0 = _calc("operadores_escalera_armonico",
               {"masa_kg": 1e-25, "frecuencia_Hz": 1e12, "n": 0})
    assert r0.valores["coeficiente_bajar"] == 0.0
    assert r0.valores["conmutador_a_ada"] == pytest.approx(1.0, rel=1e-12)


def test_distorsion_centrifuga_rama_r():
    r = _calc("niveles_moleculares_distorsion_centrifuga")
    assert r.ok
    # R(0): dE/h = nu(1-2xe) + 2B - 3alpha - 4D
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005) + 2 * 3e9 - 3 * 3e7 - 4 * 3e4)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_distorsion_centrifuga_J"] == pytest.approx(
        -_cte("h") * 4 * 3e4)

def test_seidel_desde_geometria_una_superficie():
    # Misma superficie que seidel_desde_traza_paraxial: mismos S_I/S_III/Petzval
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002}
    r = _calc("seidel_desde_geometria", entrada)
    assert r.ok
    rt = _calc("seidel_desde_traza_paraxial")
    assert rt.ok
    assert r.valores["S_I_esferica_m"] == pytest.approx(rt.valores["S_I_esferica_m"])
    assert r.valores["S_III_astigmatismo_m"] == pytest.approx(
        rt.valores["S_III_astigmatismo_m"])
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(5.0 / 1.5)
    # Invariante de Lagrange: H = n*(ybar*u - y*ubar) conservado
    assert r.valores["invariante_lagrange_salida"] == pytest.approx(
        r.valores["invariante_lagrange_entrada"], rel=1e-12)


def test_seidel_desde_geometria_dos_superficies():
    r = _calc("seidel_desde_geometria")
    assert r.ok
    # Oráculo independiente: trazado a mano en el test (2 superficies)
    y, yb, u, ub = 0.01, 0.005, 0.01, 0.002
    s1 = s3 = 0.0
    petz = 0.0
    for (rad, na, nd, d) in ((0.1, 1.0, 1.5, 0.01), (-0.1, 1.5, 1.0, 0.0)):
        phi = (nd - na) / rad
        u2 = (na * u - y * phi) / nd
        ub2 = (na * ub - yb * phi) / nd
        dm = u2 / nd - u / na
        dp = ub2 / nd - ub / na
        s1 -= (na * u) ** 2 * y * dm
        s3 -= (na * ub) ** 2 * y * dp
        petz += phi / nd
        u, ub = u2, ub2
        y += d * u
        yb += d * ub
    assert r.valores["S_I_esferica_m"] == pytest.approx(s1, rel=1e-9)
    assert r.valores["S_III_astigmatismo_m"] == pytest.approx(s3, rel=1e-9)
    assert r.valores["S_IV_petzval_1_m"] == pytest.approx(petz, rel=1e-9)
    assert r.valores["altura_marginal_final_m"] == pytest.approx(y, rel=1e-9)

def test_seidel_sv_superficie_unica():
    # S_V (convencion del codigo) = -Abar^2 * ybar * delta(u_p/n) en una superficie
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002}
    r = _calc("seidel_desde_geometria", entrada)
    assert r.ok
    du_p = (0.002 - 0.005 * 5) / 1.5 / 1.5 - 0.002
    esperado = -(0.002 ** 2) * 0.005 * du_p
    assert r.valores["S_V_distorsion_m"] == pytest.approx(esperado, rel=1e-12)
    assert r.valores["S_V_distorsion_m"] > 0  # du_p < 0 en esta superficie convexa

def test_multicuerpo_tres_protones_lab():
    r = _calc("colision_relativista_multicuerpo")
    assert r.ok
    mp = 1.67262192369e-27
    mc2 = mp * _cte("c") ** 2
    # sqrt(s) = 3*sqrt(2)*mc^2 por construccion de la muestra (p*=mp*c)
    assert r.valores["sqrt_s_J"] == pytest.approx(3.0 * math.sqrt(2.0) * mc2)
    assert r.valores["numero_productos"] == 3.0
    # Conservacion en laboratorio: suma de energias = E_proyectil + m_p c^2
    assert r.valores["suma_energias_lab_J"] == pytest.approx(
        r.valores["energia_total_lab_J"], rel=1e-12)
    # Estado incompatible (momentos que no cierran en el CM): error declarado
    entrada_mala = dict(muestras.MUESTRAS["colision_relativista_multicuerpo"])
    entrada_mala = dict(entrada_mala)
    entrada_mala["momentos_cm_kg_m_s"] = [[mp * _cte("c"), 0.0, 0.0]] * 3
    with pytest.raises(Exception):
        _calc("colision_relativista_multicuerpo", entrada_mala)

def test_seidel_stop_eps_cero_reproduce_sv_cruda():
    base = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
            "espesores_siguientes_m": [],
            "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
            "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002}
    r0 = _calc("seidel_con_stop_desplazado",
               dict(base, desplazamiento_stop_relativo=0.0))
    assert r0.ok
    r_cruda = _calc("seidel_desde_geometria", base)
    assert r_cruda.ok
    # Limite eps=0: S_V (y el resto de sumas) coinciden con la version sin stop
    assert r0.valores["S_V_distorsion_m"] == pytest.approx(
        r_cruda.valores["S_V_distorsion_m"], rel=1e-12)
    assert r0.valores["S_I_esferica_m"] == pytest.approx(
        r_cruda.valores["S_I_esferica_m"], rel=1e-12)
    assert r0.valores["S_IV_petzval_1_m"] == pytest.approx(
        r_cruda.valores["S_IV_petzval_1_m"], rel=1e-12)


def test_seidel_stop_eps_mitad_superficie_unica():
    # Una superficie: ȳ' = 0.005+0.5*0.01=0.01, ū' = 0.002+0.5*0.01=0.007
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002,
               "desplazamiento_stop_relativo": 0.5}
    r = _calc("seidel_con_stop_desplazado", entrada)
    assert r.ok
    phi = (1.5 - 1.0) / 0.1
    ub2 = (0.007 - 0.01 * phi) / 1.5
    delta_p = ub2 / 1.5 - 0.007
    esperado_sv = -(0.007 ** 2) * 0.01 * delta_p
    assert r.valores["S_V_distorsion_m"] == pytest.approx(esperado_sv, rel=1e-12)
    assert r.valores["invariante_lagrange_salida"] == pytest.approx(
        r.valores["invariante_lagrange_entrada"], rel=1e-12)

def test_stop_desde_posicion_eps_cruzado():
    # Una superficie; stop 1 cm tras ella. Trazado a mano en el test.
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002,
               "superficies_antes_del_stop": 1, "distancia_stop_m": 0.01}
    r = _calc("seidel_stop_desde_posicion", entrada)
    assert r.ok
    phi = 5.0
    u_m2 = (0.01 - 0.01 * phi) / 1.5
    u_p2 = (0.002 - 0.005 * phi) / 1.5
    y_stop_m = 0.01 + 0.01 * u_m2
    y_stop_p = 0.005 + 0.01 * u_p2
    eps_esp = -y_stop_p / y_stop_m
    assert r.valores["epsilon_stop"] == pytest.approx(eps_esp, rel=1e-12)
    # Coherencia cruzada: misma S_V que la op. con epsilon suministrado igual
    r_eps = _calc("seidel_con_stop_desplazado",
                  dict(entrada, desplazamiento_stop_relativo=eps_esp,
                       superficies_antes_del_stop=1, distancia_stop_m=0.01) | {
                       k: v for k, v in entrada.items()
                       if k not in ("superficies_antes_del_stop", "distancia_stop_m")})
    # (la entrada de la op. con epsilon no lleva claves de posicion: se quitan arriba)
    assert r_eps.ok
    assert r.valores["S_V_distorsion_m"] == pytest.approx(
        r_eps.valores["S_V_distorsion_m"], rel=1e-12)


def test_stop_en_eje_eps_cero_limit():
    # Rayo principal que ya cruza el eje en el stop (altura inicial 0 con
    # angulo 0 tras la superficie si ybar=0 y ubar=0): epsilon = 0 y S_V cruda
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.0,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.0,
               "superficies_antes_del_stop": 0, "distancia_stop_m": 0.0}
    r = _calc("seidel_stop_desde_posicion", entrada)
    assert r.ok
    assert r.valores["epsilon_stop"] == pytest.approx(0.0, abs=1e-18)
    r_cruda = _calc("seidel_desde_geometria", {
        "radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
        "espesores_siguientes_m": [],
        "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.0,
        "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.0})
    assert r.valores["S_V_distorsion_m"] == pytest.approx(
        r_cruda.valores["S_V_distorsion_m"], rel=1e-12, abs=1e-30)

def test_dinamica_inversa_analitica_cuadratica_y_cubica():
    r = _calc("dinamica_inversa_analitica")
    assert r.ok
    # x = t^2+3t+5 en t=2: x=15, v=7, a=2, F=2*2=4, Ec=0.5*2*49=49
    assert r.valores["posicion_m"] == pytest.approx(15.0)
    assert r.valores["velocidad_m_s"] == pytest.approx(7.0)
    assert r.valores["fuerza_N"] == pytest.approx(4.0)
    assert r.valores["energia_cinetica_J"] == pytest.approx(49.0)
    # Cubica x = t^3-2t en t=1.5: v=3t^2-2=4.75, a=6t=9, F=3*9=27 (m=3)
    r3 = _calc("dinamica_inversa_analitica", {
        "coeficientes_posicion": [0.0, -2.0, 0.0, 1.0], "masa_kg": 3.0,
        "t_evaluacion_s": 1.5})
    assert r3.ok
    assert r3.valores["velocidad_m_s"] == pytest.approx(4.75)
    assert r3.valores["fuerza_N"] == pytest.approx(27.0)

def test_trazado_exacto_una_superficie():
    # Oráculo independiente: intersección recta-esfera resuelta en el test.
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [], "distancia_objeto_m": 0.3,
               "posicion_stop_m": 0.0, "radio_stop_m": 0.01}
    r = _calc("trazado_optico_completo", entrada)
    assert r.ok
    # Rayo marginal: de (-0.3, 0) a (0, 0.01); esfera centro (0.1,0) radio 0.1
    import math as _m
    dz, dy = 0.3, 0.01
    norma = _m.hypot(dz, dy)
    dz, dy = dz / norma, dy / norma
    oz, oy = -0.3, 0.0
    cz = 0.1
    b = dz * (oz - cz) + dy * oy
    c_term = (oz - cz) ** 2 + oy * oy - 0.01
    disc = b * b - c_term
    ts = [t for t in (-b - _m.sqrt(disc), -b + _m.sqrt(disc)) if t > 1e-12]
    y_esp = oy + dy * min(ts)
    assert r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        y_esp, rel=1e-9)
    # El principal pasa por el centro del stop (0,0)=vértice: altura 0 al salir
    # (en esta geometría el stop está en el vértice y el rayo va por el eje)
    assert r.valores["altura_principal_salida_m"] == pytest.approx(0.0, abs=1e-15)

def test_momento_angular_l2_m1():
    r = _calc("operadores_momento_angular")
    assert r.ok
    hbar = 1.054571817e-34
    # l=2,m=1: L2 = 6 hbar^2, Lz = hbar, L+ = hbar*sqrt(6-2)=2 hbar, L- = sqrt(6) hbar
    assert r.valores["L2_valor_propio"] == pytest.approx(6 * hbar ** 2, rel=1e-9)
    assert r.valores["Lz_valor_propio"] == pytest.approx(hbar, rel=1e-9)
    assert r.valores["coeficiente_Lmas"] == pytest.approx(2.0 * hbar, rel=1e-9)
    assert r.valores["coeficiente_Lmenos"] == pytest.approx(math.sqrt(6.0) * hbar, rel=1e-9)
    # Extremos: m=l no sube; |m|>l invalido
    r_top = _calc("operadores_momento_angular", {"l": 3, "m": 3})
    assert r_top.valores["coeficiente_Lmas"] == pytest.approx(0.0, abs=1e-40)
    with pytest.raises(Exception):
        _calc("operadores_momento_angular", {"l": 1, "m": 2})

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

def test_rotor_rigido_niveles_y_degeneracion():
    r = _calc("rotor_rigido_energetico")
    assert r.ok
    hbar = 1.054571817e-34
    # l=1: E = hbar^2/I, degeneracion 3, espaciado al anterior = E misma
    assert r.valores["energia_J"] == pytest.approx(hbar ** 2 / 1e-46, rel=1e-9)
    assert r.valores["degeneracion"] == 3.0
    r0 = _calc("rotor_rigido_energetico", {"momento_inercia_kg_m2": 1e-46, "l": 0})
    assert r0.valores["energia_J"] == 0.0
    assert r0.valores["degeneracion"] == 1.0


def test_caja_3d_energia_y_degeneracion_cubica():
    r = _calc("particula_caja_3d")
    assert r.ok
    hbar = 1.054571817e-34
    m_e, lado = 9.1093837015e-31, 1e-9
    e_esp = (math.pi * hbar) ** 2 / (2 * m_e * lado ** 2) * (4 + 1 + 1)
    assert r.valores["energia_J"] == pytest.approx(e_esp, rel=1e-9)
    # En cubo, (2,1,1) permuta en 3 formas con la misma energia
    assert r.valores["degeneracion_enumerada"] == 3.0
    r111 = _calc("particula_caja_3d", {
        "masa_kg": m_e, "longitud_x_m": lado, "longitud_y_m": lado,
        "longitud_z_m": lado, "nx": 1, "ny": 1, "nz": 1})
    assert r111.valores["degeneracion_enumerada"] == 1.0
    assert r.valores["energia_J"] / r111.valores["energia_J"] == pytest.approx(2.0)

def test_esperanzas_hidrogenoides_1s():
    r = _calc("esperanzas_hidrogenoides")
    assert r.ok
    a0_esp = 5.29177210903e-11  # radio de Bohr literal CODATA
    # 1s: <r> = 3a0/2, <1/r> = 1/a0, <T> = 13.6 eV (virial: -E1)
    assert r.valores["radio_bohr_a0_m"] == pytest.approx(a0_esp, rel=1e-6)
    assert r.valores["r_medio_m"] == pytest.approx(1.5 * a0_esp, rel=1e-6)
    assert r.valores["uno_sobre_r_medio_1_m"] == pytest.approx(1.0 / a0_esp, rel=1e-6)
    assert r.valores["energia_nivel_eV"] == pytest.approx(-13.6057, rel=1e-4)
    assert r.valores["energia_cinetica_media_J"] == pytest.approx(
        -r.valores["energia_nivel_eV"] * _cte("e"), rel=1e-12)
    with pytest.raises(Exception):
        _calc("esperanzas_hidrogenoides", {"Z": 1, "n": 1, "l": 1})

def test_pozo_finito_ligados_residuos_y_limite_infinito():
    hbar = 1.054571817e-34
    m_e = 9.1093837015e-31
    e_lit = 1.602176634e-19
    a = 5e-10
    v0 = 2.0 * e_lit
    base = {"masa_kg": m_e, "semi_ancho_a_m": a, "profundidad_v0_J": v0}
    r = _calc("pozo_finito_1d_enlazados", {**base, "indice_estado_s": 0})
    assert r.ok
    # R ~ 3.62: umbrales pi/2 y pi por debajo de R -> 3 estados ligados
    assert r.valores["numero_estados_ligados"] == 3.0
    assert r.valores["es_par"] == 1.0
    xi, eta = r.valores["xi"], r.valores["eta"]
    assert xi * math.tan(xi) == pytest.approx(eta, rel=1e-6)  # ecuacion par, independiente
    assert r.valores["energia_J"] == pytest.approx(hbar**2 * xi**2 / (2 * m_e * a**2) - v0, rel=1e-9)
    assert r.valores["energia_J"] == pytest.approx(-hbar**2 * eta**2 / (2 * m_e * a**2), rel=1e-6)
    assert -v0 < r.valores["energia_J"] < 0.0
    r1 = _calc("pozo_finito_1d_enlazados", {**base, "indice_estado_s": 1})
    assert r1.valores["es_par"] == 0.0
    xi1, eta1 = r1.valores["xi"], r1.valores["eta"]
    assert -xi1 / math.tan(xi1) == pytest.approx(eta1, rel=1e-6)  # ecuacion impar
    assert r1.valores["energia_J"] > r.valores["energia_J"]
    with pytest.raises(Exception):
        _calc("pozo_finito_1d_enlazados", {**base, "indice_estado_s": 3})
    # Limite de pozo profundo (R=40): (E+V0) se acerca al pozo infinito desde abajo
    a2 = 1e-9
    v0_prof = 1600.0 * hbar**2 / (2 * m_e * a2**2)
    rp = _calc("pozo_finito_1d_enlazados", {"masa_kg": m_e, "semi_ancho_a_m": a2,
                    "profundidad_v0_J": v0_prof, "indice_estado_s": 0})
    e_inf = hbar**2 * math.pi**2 / (8 * m_e * a2**2)
    ratio = rp.valores["energia_desde_fondo_J"] / e_inf
    assert 0.90 < ratio < 1.0


def test_oscilador_3d_isotropo_niveles_y_degeneracion():
    r = _calc("oscilador_3d_isotropo")
    assert r.ok
    hbar = 1.054571817e-34
    m_e = 9.1093837015e-31
    omega = 1e14
    # nr=1, l=1 -> N=3: E = 4.5 hbar omega, degeneracion total 10, a l fijo 3
    assert r.valores["numero_total_N"] == 3.0
    assert r.valores["energia_J"] == pytest.approx(hbar * omega * 4.5, rel=1e-9)
    assert r.valores["degeneracion_total_enumerada"] == 10.0
    assert r.valores["degeneracion_l_fijo_enumerada"] == 3.0
    b_esp = math.sqrt(hbar / (m_e * omega))
    assert r.valores["longitud_oscilador_b_m"] == pytest.approx(b_esp, rel=1e-9)
    assert r.valores["r2_medio_m2"] == pytest.approx(b_esp**2 * 4.5, rel=1e-9)
    r0 = _calc("oscilador_3d_isotropo", {"masa_kg": m_e, "frecuencia_angular_rad_s": omega,
                 "nr": 0, "l": 0})
    assert r0.valores["energia_J"] == pytest.approx(hbar * omega * 1.5, rel=1e-9)
    assert r0.valores["degeneracion_total_enumerada"] == 1.0
    assert r0.valores["r2_medio_m2"] == pytest.approx(b_esp**2 * 1.5, rel=1e-9)

def test_acoplamiento_momento_angular_espectro_y_dimensiones():
    r = _calc("acoplamiento_momento_angular")  # muestra: 1/2 x 1/2 (singlete + triplete)
    assert r.ok
    assert r.valores["J_minimo"] == 0.0
    assert r.valores["J_maximo"] == 1.0
    assert r.valores["numero_valores_J"] == 2.0
    assert r.valores["dimension_total_producto"] == 4.0
    assert r.valores["dimension_suma_comprobada"] == 4.0  # 1 + 3
    assert r.valores["degeneracion_j_maximo"] == 3.0
    r11 = _calc("acoplamiento_momento_angular", {"j1": 1, "j2": 1})
    assert (r11.valores["J_minimo"], r11.valores["J_maximo"],
            r11.valores["numero_valores_J"]) == (0.0, 2.0, 3.0)
    assert r11.valores["dimension_suma_comprobada"] == 9.0  # 1 + 3 + 5
    r32 = _calc("acoplamiento_momento_angular", {"j1": 1.5, "j2": 1})
    assert r32.valores["J_minimo"] == 0.5
    assert r32.valores["J_maximo"] == 2.5
    assert r32.valores["numero_valores_J"] == 3.0
    assert r32.valores["dimension_total_producto"] == 12.0
    assert r32.valores["dimension_suma_comprobada"] == 12.0  # 2 + 4 + 6
    with pytest.raises(Exception):
        _calc("acoplamiento_momento_angular", {"j1": 0.3, "j2": 0.5})

def test_trazado_conico_limite_esferico_y_paraxial():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02}
    r_esf = _calc("trazado_optico_completo", base)
    assert r_esf.ok
    # Limite k=0: la cuadrica degenera en la esfera y debe reproducir el
    # trazado esferico existente (oraculo cruzado entre operaciones).
    r_con0 = _calc("trazado_optico_conico", {**base, "constantes_conicas_k": [0.0, 0.0]})
    assert r_con0.ok
    for clave in ("altura_marginal_primera_superficie_m", "altura_marginal_salida_m",
                  "altura_principal_salida_m"):
        assert r_con0.valores[clave] == pytest.approx(r_esf.valores[clave], rel=1e-9)
    # Paraboloides (k=-1): efecto asferico medible a stop grande...
    r_par = _calc("trazado_optico_conico", {**base, "constantes_conicas_k": [-1.0, -1.0]})
    assert r_par.ok
    assert abs(r_par.valores["altura_marginal_salida_m"]
               - r_esf.valores["altura_marginal_salida_m"]) > 0
    # ...y coincidencia paraxial con la esfera a stop diminuto.
    base_peq = {**base, "radio_stop_m": 0.0002}
    r_esf_p = _calc("trazado_optico_completo", base_peq)
    r_par_p = _calc("trazado_optico_conico", {**base_peq, "constantes_conicas_k": [-1.0, -1.0]})
    assert r_par_p.valores["altura_marginal_salida_m"] == pytest.approx(
        r_esf_p.valores["altura_marginal_salida_m"], rel=1e-3)
    with pytest.raises(Exception):
        _calc("trazado_optico_conico", {**base, "constantes_conicas_k": [-1.0]})

def test_sensibilidad_tolerancias_optica():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0, -1.0]}
    paso = 1e-5
    r = _calc("sensibilidad_tolerancias_optica",
              {**base, "superficie_afectada_j": 0,
               "paso_descentrado_m": paso, "paso_radio_m": paso})
    assert r.ok
    # La nominal reproduce el trazado conico sin perturbar
    r_nom = _calc("trazado_optico_conico", base)
    assert r.valores["altura_marginal_salida_m"] == pytest.approx(
        r_nom.valores["altura_marginal_salida_m"], rel=1e-9)
    assert r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        r_nom.valores["altura_marginal_primera_superficie_m"], rel=1e-9)
    # Derivada en radio: diferencias centradas cruzadas con la operacion conica
    r_mas = _calc("trazado_optico_conico",
                  {**base, "radios_m": [0.1 + paso, -0.08]})
    r_menos = _calc("trazado_optico_conico",
                    {**base, "radios_m": [0.1 - paso, -0.08]})
    deriv_esp = ((r_mas.valores["altura_marginal_salida_m"]
                  - r_menos.valores["altura_marginal_salida_m"]) / (2 * paso))
    assert r.valores["sensibilidad_marginal_salida_radio"] == pytest.approx(deriv_esp, rel=1e-6)
    # Descentrado en la primera superficie: oraculo implicito independiente.
    # Rayo marginal recta objeto(-0.5,0)->stop(-0.1,0.02): y = 0.05*(z+0.5).
    # Paraboloide k=-1 descentrado: (y-off)^2 - 2*R*z = 0 (zeta=z, vertice 0).
    def altura_primera(off: float) -> float:
        m = 0.05
        # (m*(z+0.5)-off)^2 - 0.2*z = 0  ->  a z^2 + b z + c = 0
        a = m * m
        b = 2 * m * (0.5 * m - off) - 0.2
        c = (0.5 * m - off) ** 2
        disc = b * b - 4 * a * c
        z = (-b - math.sqrt(disc)) / (2 * a)
        return m * (z + 0.5)
    deriv_d_esp = (altura_primera(paso) - altura_primera(-paso)) / (2 * paso)
    assert r.valores["sensibilidad_marginal_primera_descentrado"] == pytest.approx(
        deriv_d_esp, rel=1e-6, abs=1e-9)
    with pytest.raises(Exception):
        _calc("sensibilidad_tolerancias_optica",
              {**base, "superficie_afectada_j": 0,
               "paso_descentrado_m": 0.0, "paso_radio_m": paso})
    with pytest.raises(Exception):
        _calc("sensibilidad_tolerancias_optica",
              {**base, "superficie_afectada_j": 5,
               "paso_descentrado_m": paso, "paso_radio_m": paso})

def test_presupuesto_tolerancias_optica_rss():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0, -1.0],
            "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5, "paso_constante_conica": 0.01}
    paso_r = 1e-5
    # Solo sigma de radio en la superficie 0: sigma = |d(altura)/dR| * sigma_R
    # con la derivada por FD cruzada sobre trazado_optico_conico.
    r1 = _calc("presupuesto_tolerancias_optica",
               {**base, "sigmas_descentrado_m": [0.0, 0.0],
                "sigmas_radio_m": [1e-4, 0.0], "sigmas_constante_conica": [0.0, 0.0]})
    assert r1.ok
    rp = _calc("trazado_optico_conico", {**base, "radios_m": [0.1 + paso_r, -0.08]})
    rm = _calc("trazado_optico_conico", {**base, "radios_m": [0.1 - paso_r, -0.08]})
    deriv_r = ((rp.valores["altura_marginal_salida_m"]
                - rm.valores["altura_marginal_salida_m"]) / (2 * paso_r))
    assert r1.valores["sigma_marginal_salida_m"] == pytest.approx(abs(deriv_r) * 1e-4, rel=1e-6)
    assert r1.valores["superficie_dominante_j"] == 0.0
    assert r1.valores["fraccion_varianza_dominante"] == pytest.approx(1.0)
    # Solo sigma de constante conica en la superficie 0 (FD cruzada en k)
    rk = _calc("presupuesto_tolerancias_optica",
               {**base, "sigmas_descentrado_m": [0.0, 0.0],
                "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.05, 0.0]})
    kp = _calc("trazado_optico_conico",
               {**base, "constantes_conicas_k": [-1.0 + 0.01, -1.0]})
    km = _calc("trazado_optico_conico",
               {**base, "constantes_conicas_k": [-1.0 - 0.01, -1.0]})
    deriv_k = ((kp.valores["altura_marginal_salida_m"]
                - km.valores["altura_marginal_salida_m"]) / 0.02)
    assert rk.valores["sigma_marginal_salida_m"] == pytest.approx(abs(deriv_k) * 0.05, rel=1e-6)
    assert rk.valores["sigma_marginal_salida_constante_conica_m"] == pytest.approx(
        rk.valores["sigma_marginal_salida_m"], rel=1e-12)
    # RSS multi-superficie en descentrado contra las derivadas de la op de sensibilidad
    sig_d = [1e-5, 2e-5]
    rmulti = _calc("presupuesto_tolerancias_optica",
                   {**base, "sigmas_descentrado_m": sig_d,
                    "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.0, 0.0]})
    var_esp = 0.0
    for j in (0, 1):
        sens = _calc("sensibilidad_tolerancias_optica",
                     {**base, "superficie_afectada_j": j,
                      "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5})
        var_esp += (sens.valores["sensibilidad_marginal_salida_descentrado"] * sig_d[j]) ** 2
    assert rmulti.valores["sigma_marginal_salida_m"] == pytest.approx(math.sqrt(var_esp), rel=1e-6)
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_optica",
              {**base, "sigmas_descentrado_m": [0.0, 0.0],
               "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.0, 0.0]})
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_optica",
              {**base, "radios_m": [0.1, float("inf")],
               "sigmas_descentrado_m": [0.0, 1e-5],
               "sigmas_radio_m": [0.0, 0.0], "sigmas_constante_conica": [0.0, 0.0]})

def _cov_plana(diag, pares):
    # Orden declarado: descentrados (sup 0..n-1), radios, constantes.
    n = len(diag)
    m = [0.0] * (n * n)
    for i, v in enumerate(diag):
        m[i * n + i] = v
    for (i, j), v in pares.items():
        m[i * n + j] = v
        m[j * n + i] = v
    return m


def test_presupuesto_tolerancias_correlacionado():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0, -1.0],
            "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5, "paso_constante_conica": 0.01}
    diag = [(1e-5) ** 2, (5e-6) ** 2, (1e-4) ** 2, (5e-5) ** 2, 0.05 ** 2, 0.02 ** 2]
    # Diagonal: debe reproducir el presupuesto RSS independiente
    r_diag = _calc("presupuesto_tolerancias_correlacionado",
                   {**base, "matriz_covarianza": _cov_plana(diag, {})})
    assert r_diag.ok
    r_rss = _calc("presupuesto_tolerancias_optica",
                  {**base, "sigmas_descentrado_m": [1e-5, 5e-6],
                   "sigmas_radio_m": [1e-4, 5e-5],
                   "sigmas_constante_conica": [0.05, 0.02]})
    assert r_diag.valores["sigma_marginal_salida_m"] == pytest.approx(
        r_rss.valores["sigma_marginal_salida_m"], rel=1e-6)
    assert r_diag.valores["ratio_correlacionado_independiente"] == pytest.approx(1.0, rel=1e-9)
    # Solo descentrados de ambas superficies, correlacion rho=0.5
    sd0, sd1 = 1e-5, 2e-5
    cov01 = 0.5 * sd0 * sd1
    diag_d = [sd0 ** 2, sd1 ** 2, 0.0, 0.0, 0.0, 0.0]
    r_corr = _calc("presupuesto_tolerancias_correlacionado",
                   {**base, "matriz_covarianza": _cov_plana(diag_d, {(0, 1): cov01})})
    assert r_corr.ok
    derivs = []
    for j in (0, 1):
        sens = _calc("sensibilidad_tolerancias_optica",
                     {**base, "superficie_afectada_j": j,
                      "paso_descentrado_m": 1e-5, "paso_radio_m": 1e-5})
        derivs.append(sens.valores["sensibilidad_marginal_salida_descentrado"])
    var_esp = ((derivs[0] * sd0) ** 2 + (derivs[1] * sd1) ** 2
               + 2 * cov01 * derivs[0] * derivs[1])
    assert r_corr.valores["sigma_marginal_salida_m"] ** 2 == pytest.approx(var_esp, rel=1e-6)
    # Cancelacion rho=-1 con sigmas proporcionales a las inversas de las derivadas
    sd1_canc = abs(derivs[0] / derivs[1]) * sd0
    diag_c = [sd0 ** 2, sd1_canc ** 2, 0.0, 0.0, 0.0, 0.0]
    r_canc = _calc("presupuesto_tolerancias_correlacionado",
                   {**base, "matriz_covarianza": _cov_plana(diag_c, {(0, 1): -sd0 * sd1_canc})})
    assert r_canc.ok
    assert (r_canc.valores["sigma_marginal_salida_m"]
            <= 1e-3 * r_canc.valores["sigma_marginal_salida_independiente_m"])
    # No semidefinida positiva (rho = 3 imposible) y presupuesto nulo
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_correlacionado",
              {**base, "matriz_covarianza": _cov_plana([1e-10, 1e-10, 0.0, 0.0, 0.0, 0.0],
                                                       {(0, 1): 3e-10})})
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_correlacionado",
              {**base, "matriz_covarianza": [0.0] * 36})
    # Sigma en superficie plana (la segunda superficie pasa a infinita)
    diag_plana = [0.0, 1e-10, 0.0, 0.0, 0.0, 0.0]
    with pytest.raises(Exception):
        _calc("presupuesto_tolerancias_correlacionado",
              {**base, "radios_m": [0.1, float("inf")],
               "matriz_covarianza": _cov_plana(diag_plana, {})})

def _altura_stop_implicita_test(y0, u0, z_stop):
    # Oraculo independiente: recta y=y0+u0*z contra paraboloide k=-1
    # (y^2 - 2*R*z = 0, R=0.1), Snell vectorial en el punto, y propagacion.
    R = 0.1
    a = u0 * u0
    b = 2 * y0 * u0 - 2 * R
    c = y0 * y0
    z1 = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    y1 = y0 + u0 * z1
    # Normal del gradiente en orden (z, y): (-2R, 2y1), unitaria contra el rayo
    nz, ny = -2 * R, 2 * y1
    norma = math.hypot(nz, ny)
    nz, ny = nz / norma, ny / norma
    dz, dy = 1.0, u0
    nd = math.hypot(dz, dy)
    dz, dy = dz / nd, dy / nd
    if dz * nz + dy * ny > 0:
        nz, ny = -nz, -ny
    cos_i = -(dz * nz + dy * ny)
    eta = 1.0 / 1.5
    cos_t = math.sqrt(1 - eta * eta * (1 - cos_i * cos_i))
    tz = eta * dz + (eta * cos_i - cos_t) * nz
    ty = eta * dy + (eta * cos_i - cos_t) * ny
    nt = math.hypot(tz, ty)
    return y1 + (ty / nt) / (tz / nt) * (z_stop - z1)


def test_epsilon_stop_trazado_exacto():
    entrada = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
               "espesores_siguientes_m": [], "constantes_conicas_k": [-1.0],
               "altura_marginal_inicial_m": 0.01, "altura_principal_inicial_m": 0.005,
               "angulo_marginal_inicial_rad": 0.01, "angulo_principal_inicial_rad": 0.002,
               "posicion_stop_m": 0.02}
    r = _calc("epsilon_stop_trazado_exacto", entrada)
    assert r.ok
    ym_esp = _altura_stop_implicita_test(0.01, 0.01, 0.02)
    yp_esp = _altura_stop_implicita_test(0.005, 0.002, 0.02)
    assert r.valores["altura_marginal_en_stop_m"] == pytest.approx(ym_esp, rel=1e-9)
    assert r.valores["altura_principal_en_stop_m"] == pytest.approx(yp_esp, rel=1e-9)
    assert r.valores["epsilon_stop_exacto"] == pytest.approx(-yp_esp / ym_esp, rel=1e-9)
    # Limite paraxial: condiciones iniciales diminutas -> epsilon exacto
    # coincide con el companero paraxial y con la op paraxial existente.
    peq = {**entrada, "altura_marginal_inicial_m": 1e-5,
           "altura_principal_inicial_m": 5e-6,
           "angulo_marginal_inicial_rad": 1e-5, "angulo_principal_inicial_rad": 2e-6}
    rp = _calc("epsilon_stop_trazado_exacto", peq)
    assert rp.ok
    assert rp.valores["epsilon_stop_exacto"] == pytest.approx(
        rp.valores["epsilon_stop_paraxial"], rel=1e-4)
    r_par_op = _calc("seidel_stop_desde_posicion", {
        "radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
        "espesores_siguientes_m": [],
        "altura_marginal_inicial_m": 1e-5, "altura_principal_inicial_m": 5e-6,
        "angulo_marginal_inicial_rad": 1e-5, "angulo_principal_inicial_rad": 2e-6,
        "superficies_antes_del_stop": 1, "distancia_stop_m": 0.02})
    assert rp.valores["epsilon_stop_exacto"] == pytest.approx(
        r_par_op.valores["epsilon_stop"], rel=1e-4)
    # Rayo principal axial: epsilon cero exacto
    r0 = _calc("epsilon_stop_trazado_exacto",
               {**entrada, "altura_principal_inicial_m": 0.0,
                "angulo_principal_inicial_rad": 0.0})
    assert r0.ok
    assert r0.valores["epsilon_stop_exacto"] == pytest.approx(0.0, abs=1e-18)
    with pytest.raises(Exception):
        _calc("epsilon_stop_trazado_exacto", {**entrada, "posicion_stop_m": -0.01})

def _altura_primera_asferica_test(y_objeto_stop):
    # Oraculo independiente: recta objeto->stop y(z)=0.05*(z+0.5) contra la
    # sagita asferica explicita por biseccion en z (sin Newton de la op).
    R, a4, a6 = 0.1, 200.0, -500.0
    def sag(y):
        return y * y / (2 * R) + a4 * y ** 4 + a6 * y ** 6  # k=-1: base = c*y^2/2
    def g(z):
        return z - sag(0.05 * (z + 0.5))
    lo, hi = 0.0, 0.02
    glo, ghi = g(lo), g(hi)
    assert glo * ghi < 0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if glo * g(mid) <= 0:
            hi, ghi = mid, g(mid)
        else:
            lo, glo = mid, g(mid)
    return 0.05 * (0.5 * (lo + hi) + 0.5)


def test_trazado_asferico_limite_conico_y_oraculo():
    base = {"radios_m": [0.1], "indices_antes": [1.0], "indices_despues": [1.5],
            "espesores_siguientes_m": [], "distancia_objeto_m": 0.5,
            "posicion_stop_m": -0.1, "radio_stop_m": 0.02,
            "constantes_conicas_k": [-1.0]}
    # Coeficientes cero: reproduce el trazado conico (operacion existente)
    r0 = _calc("trazado_optico_asferico", {**base, "coeficientes_asfericos_m": [[0.0, 0.0]]})
    assert r0.ok
    r_con = _calc("trazado_optico_conico", base)
    assert r0.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        r_con.valores["altura_marginal_primera_superficie_m"], rel=1e-9)
    assert r0.valores["altura_marginal_salida_m"] == pytest.approx(
        r_con.valores["altura_marginal_salida_m"], rel=1e-9)
    # Con terminos asfericos: altura contra la biseccion independiente y
    # efecto medible frente a la cuadrica pura
    r = _calc("trazado_optico_asferico",
              {**base, "coeficientes_asfericos_m": [[200.0, -500.0]]})
    assert r.ok
    assert r.valores["altura_marginal_primera_superficie_m"] == pytest.approx(
        _altura_primera_asferica_test(None), rel=1e-9)
    dif = abs(r.valores["altura_marginal_primera_superficie_m"]
              - r_con.valores["altura_marginal_primera_superficie_m"])
    assert dif > 1e-7
    # Limite paraxial: stop diminuto -> asferico y conico coinciden
    peq = {**base, "radio_stop_m": 0.0002}
    rp_a = _calc("trazado_optico_asferico",
                 {**peq, "coeficientes_asfericos_m": [[200.0, -500.0]]})
    rp_c = _calc("trazado_optico_conico", peq)
    assert rp_a.valores["altura_marginal_salida_m"] == pytest.approx(
        rp_c.valores["altura_marginal_salida_m"], rel=1e-3)
    with pytest.raises(Exception):
        _calc("trazado_optico_asferico",
              {**base, "coeficientes_asfericos_m": []})

def test_trazado_skew_3d_reduccion_meridional_y_simetria():
    base = {"radios_m": [0.1, -0.08], "indices_antes": [1.0, 1.5],
            "indices_despues": [1.5, 1.0], "espesores_siguientes_m": [0.01],
            "distancia_objeto_m": 0.5, "posicion_stop_m": -0.1,
            "radio_stop_m": 0.02, "constantes_conicas_k": [-1.0, -1.0]}
    # (a) Reduccion meridional: objeto en el eje y azimut pi/2 reproduce
    # las alturas radiales de la operacion conica meridional existente.
    r_mer = _calc("trazado_optico_skew_3d",
                  {**base, "desplazamiento_objeto_x_m": 0.0, "desplazamiento_objeto_y_m": 0.0,
                   "angulo_marginal_stop_rad": math.pi / 2})
    assert r_mer.ok
    r_con = _calc("trazado_optico_conico", base)
    assert r_mer.valores["altura_radial_marginal_primera_superficie_m"] == pytest.approx(
        r_con.valores["altura_marginal_primera_superficie_m"], rel=1e-9)
    assert r_mer.valores["altura_radial_marginal_salida_m"] == pytest.approx(
        r_con.valores["altura_marginal_salida_m"], rel=1e-9)
    assert r_mer.valores["altura_radial_principal_salida_m"] == pytest.approx(
        r_con.valores["altura_principal_salida_m"], rel=1e-9, abs=1e-15)
    # (b) Skew genuino: objeto en x y borde en +y -> y de salida no nula
    r_skew = _calc("trazado_optico_skew_3d",
                   {**base, "desplazamiento_objeto_x_m": 0.01, "desplazamiento_objeto_y_m": 0.0,
                    "angulo_marginal_stop_rad": math.pi / 2})
    assert r_skew.ok
    assert abs(r_skew.valores["y_marginal_salida_m"]) > 1e-6
    assert r_skew.valores["residuo_snell_maximo"] <= 1e-12
    # (c) Simetria rotacional: girar objeto+borde por theta conserva las
    # alturas radiales y rota las coordenadas de salida.
    theta = 0.7
    r_rot = _calc("trazado_optico_skew_3d",
                  {**base, "desplazamiento_objeto_x_m": 0.01 * math.cos(theta),
                   "desplazamiento_objeto_y_m": 0.01 * math.sin(theta),
                   "angulo_marginal_stop_rad": math.pi / 2 + theta})
    assert r_rot.ok
    assert r_rot.valores["altura_radial_marginal_salida_m"] == pytest.approx(
        r_skew.valores["altura_radial_marginal_salida_m"], rel=1e-9)
    assert r_rot.valores["altura_radial_principal_salida_m"] == pytest.approx(
        r_skew.valores["altura_radial_principal_salida_m"], rel=1e-9)
    x0, y0 = r_skew.valores["x_marginal_salida_m"], r_skew.valores["y_marginal_salida_m"]
    assert r_rot.valores["x_marginal_salida_m"] == pytest.approx(
        x0 * math.cos(theta) - y0 * math.sin(theta), rel=1e-9, abs=1e-12)
    assert r_rot.valores["y_marginal_salida_m"] == pytest.approx(
        x0 * math.sin(theta) + y0 * math.cos(theta), rel=1e-9, abs=1e-12)
    # (d) Objeto coincidente con el borde del stop: direccion nula
    with pytest.raises(Exception):
        _calc("trazado_optico_skew_3d",
              {**base, "desplazamiento_objeto_x_m": 0.02, "desplazamiento_objeto_y_m": 0.0,
               "posicion_stop_m": -0.5, "angulo_marginal_stop_rad": 0.0})

def test_colision_relativista_dinamica():
    c_luz = 299792458.0
    m_p = 1.67262192369e-27
    e_lit = 1.602176634e-19
    e_a = m_p * c_luz ** 2 + 1e9 * e_lit  # proton con 1 GeV de energia cinetica
    p_a = math.sqrt(e_a ** 2 - (m_p * c_luz ** 2) ** 2) / c_luz
    base = {"masa_proyectil_kg": m_p, "masa_blanco_kg": m_p,
            "energia_proyectil_total_J": e_a}
    # Backscatter CM con masas iguales: el proyectil se para y el blanco
    # se queda con toda la energia/momento del proyectil.
    r_pi = _calc("colision_relativista_dinamica", {**base, "angulo_cm_rad": math.pi})
    assert r_pi.ok
    assert abs(r_pi.valores["momento_producto1_x_kg_m_s"]) <= 1e-6 * p_a
    assert r_pi.valores["energia_producto1_lab_J"] == pytest.approx(m_p * c_luz ** 2, rel=1e-9)
    assert r_pi.valores["energia_producto2_lab_J"] == pytest.approx(e_a, rel=1e-9)
    assert r_pi.valores["momento_producto2_x_kg_m_s"] == pytest.approx(p_a, rel=1e-9)
    # Angulo cero: estado inicial intacto
    r0 = _calc("colision_relativista_dinamica", {**base, "angulo_cm_rad": 0.0})
    assert r0.valores["momento_producto1_x_kg_m_s"] == pytest.approx(p_a, rel=1e-12)
    assert r0.valores["momento_producto2_x_kg_m_s"] == pytest.approx(0.0, abs=1e-30)
    assert r0.valores["energia_producto2_lab_J"] == pytest.approx(m_p * c_luz ** 2, rel=1e-12)
    # Caso general (blanco doble de pesado, theta=pi/2): conservacion,
    # invariante s y angulo CM reconstruidos desde la salida en laboratorio
    # con el boost inverso escrito en el test.
    base2 = {**base, "masa_blanco_kg": 2 * m_p}
    r = _calc("colision_relativista_dinamica", {**base2, "angulo_cm_rad": math.pi / 2})
    assert r.ok
    e_tot = e_a + 2 * m_p * c_luz ** 2
    assert (r.valores["energia_producto1_lab_J"]
            + r.valores["energia_producto2_lab_J"]) == pytest.approx(e_tot, rel=1e-12)
    assert (r.valores["momento_producto1_x_kg_m_s"]
            + r.valores["momento_producto2_x_kg_m_s"]) == pytest.approx(p_a, rel=1e-12, abs=1e-30)
    s_esp = e_tot ** 2 - (p_a * c_luz) ** 2
    s_sal = e_tot ** 2 - c_luz ** 2 * (
        (r.valores["momento_producto1_x_kg_m_s"] + r.valores["momento_producto2_x_kg_m_s"]) ** 2
        + (r.valores["momento_producto1_z_kg_m_s"] + r.valores["momento_producto2_z_kg_m_s"]) ** 2)
    assert s_sal == pytest.approx(s_esp, rel=1e-12)
    beta = p_a * c_luz / e_tot
    gamma = 1.0 / math.sqrt(1 - beta * beta)
    px1_lab = r.valores["momento_producto1_x_kg_m_s"]
    pz1_lab = r.valores["momento_producto1_z_kg_m_s"]
    e1_lab = r.valores["energia_producto1_lab_J"]
    px_cm = gamma * (px1_lab - beta * e1_lab / c_luz)
    assert px_cm == pytest.approx(0.0, abs=1e-24)
    assert pz1_lab == pytest.approx(r.valores["momento_cm_magnitud_kg_m_s"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("colision_relativista_dinamica", {**base, "angulo_cm_rad": 3.5})
    with pytest.raises(Exception):
        _calc("colision_relativista_dinamica",
              {**base, "energia_proyectil_total_J": 0.5 * m_p * c_luz ** 2,
               "angulo_cm_rad": 1.0})

def test_colision_relativista_dinamica_inelastica():
    c_luz = 299792458.0
    m_p = 1.67262192369e-27
    e_lit = 1.602176634e-19
    e_a = m_p * c_luz ** 2 + 1e9 * e_lit  # proton con 1 GeV cinetica
    base = {"masa_proyectil_kg": m_p, "masa_blanco_kg": m_p,
            "energia_proyectil_total_J": e_a}
    # Reduccion elastica: masas finales = iniciales -> misma salida que
    # la op. dinamica elastica para el mismo angulo CM.
    r_inel = _calc("colision_relativista_dinamica_inelastica",
                   {**base, "masa_producto1_kg": m_p, "masa_producto2_kg": m_p,
                    "angulo_cm_rad": 1.0})
    assert r_inel.ok
    r_el = _calc("colision_relativista_dinamica", {**base, "angulo_cm_rad": 1.0})
    for clave in ("energia_producto1_lab_J", "energia_producto2_lab_J",
                  "momento_producto1_x_kg_m_s", "momento_producto1_z_kg_m_s",
                  "momento_producto2_x_kg_m_s", "momento_producto2_z_kg_m_s"):
        assert r_inel.valores[clave] == pytest.approx(r_el.valores[clave], rel=1e-9)
    # Limite hacia adelante contra la op. de creacion (energias lab):
    # proyectil con 4 GeV cinetica, productos p + 2p sobre el umbral.
    e_a4 = m_p * c_luz ** 2 + 4e9 * e_lit
    entrada_c = {"masa_proyectil_kg": m_p, "masa_blanco_kg": m_p,
                 "energia_proyectil_total_J": e_a4,
                 "masa_producto1_kg": m_p, "masa_producto2_kg": 2 * m_p}
    r_fwd = _calc("colision_relativista_dinamica_inelastica",
                  {**entrada_c, "angulo_cm_rad": 0.0})
    r_cre = _calc("colision_relativista_creacion", entrada_c)
    assert r_fwd.ok and r_cre.ok
    assert r_fwd.valores["energia_producto1_lab_J"] == pytest.approx(
        r_cre.valores["energia_producto1_lab_J"], rel=1e-12)
    assert r_fwd.valores["energia_producto2_lab_J"] == pytest.approx(
        r_cre.valores["energia_producto2_lab_J"], rel=1e-12)
    assert r_fwd.valores["momento_cm_magnitud_kg_m_s"] == pytest.approx(
        r_cre.valores["momento_cm_producto_kg_m_s"], rel=1e-12)
    # Conservacion e invariante s desde la salida (theta=pi/2, productos pesados)
    r = _calc("colision_relativista_dinamica_inelastica",
              {**entrada_c, "angulo_cm_rad": math.pi / 2})
    assert r.ok
    e_tot = e_a4 + m_p * c_luz ** 2
    p_a = math.sqrt(e_a4 ** 2 - (m_p * c_luz ** 2) ** 2) / c_luz
    assert (r.valores["energia_producto1_lab_J"]
            + r.valores["energia_producto2_lab_J"]) == pytest.approx(e_tot, rel=1e-12)
    suma_px = (r.valores["momento_producto1_x_kg_m_s"]
               + r.valores["momento_producto2_x_kg_m_s"])
    suma_pz = (r.valores["momento_producto1_z_kg_m_s"]
               + r.valores["momento_producto2_z_kg_m_s"])
    assert suma_px == pytest.approx(p_a, rel=1e-12, abs=1e-30)
    assert suma_pz == pytest.approx(0.0, abs=1e-30)
    s_esp = e_tot ** 2 - (p_a * c_luz) ** 2
    s_sal = e_tot ** 2 - c_luz ** 2 * (suma_px ** 2 + suma_pz ** 2)
    assert s_sal == pytest.approx(s_esp, rel=1e-12)
    assert r.valores["energia_disponible_cm_J"] > 0
    # Rechazos: angulo fuera de [0, pi] y bajo el umbral del canal
    with pytest.raises(Exception):
        _calc("colision_relativista_dinamica_inelastica",
              {**base, "masa_producto1_kg": m_p, "masa_producto2_kg": m_p,
               "angulo_cm_rad": 3.5})
    with pytest.raises(Exception):
        _calc("colision_relativista_dinamica_inelastica",
              {**base, "masa_producto1_kg": 5 * m_p, "masa_producto2_kg": 5 * m_p,
               "angulo_cm_rad": 1.0})

def test_sistema_dos_estados_cuantico():
    hbar = 1.054571817e-34
    base = {"h11_J": -2e-19, "h22_J": 1e-19, "h12_J": 5e-20,
            "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.8, "tiempo_s": 1e-15}
    r = _calc("sistema_dos_estados_cuantico", base)
    assert r.ok
    # Autovalores contra la formula cuadratica escrita en el test
    media = 0.5 * (base["h11_J"] + base["h22_J"])
    radio = math.sqrt(((base["h11_J"] - base["h22_J"]) / 2) ** 2 + base["h12_J"] ** 2)
    assert r.valores["energia_nivel_menos_J"] == pytest.approx(media - radio, rel=1e-12)
    assert r.valores["energia_nivel_mas_J"] == pytest.approx(media + radio, rel=1e-12)
    # Oraculo independiente: serie de Taylor de exp(-iHt/hbar) en complejo
    H = [[complex(base["h11_J"], 0), complex(base["h12_J"], 0)],
         [complex(base["h12_J"], 0), complex(base["h22_J"], 0)]]
    t = base["tiempo_s"]
    # exp(M) con M = -i H t/hbar por serie (phi ~ 1.6 rad en norma: 60 terminos)
    M = [[-1j * H[i][j] * t / hbar for j in range(2)] for i in range(2)]
    E = [[1.0 + 0j, 0j], [0j, 1.0 + 0j]]
    term = [[1.0 + 0j, 0j], [0j, 1.0 + 0j]]
    for k in range(1, 60):
        term = [[(term[i][0] * M[0][j] + term[i][1] * M[1][j]) / k
                 for j in range(2)] for i in range(2)]
        for i in range(2):
            for j in range(2):
                E[i][j] += term[i][j]
    c1_esp = E[0][0] * 0.6 + E[0][1] * 0.8
    c2_esp = E[1][0] * 0.6 + E[1][1] * 0.8
    assert r.valores["amplitud1_real_tiempo"] == pytest.approx(c1_esp.real, rel=1e-9, abs=1e-12)
    assert r.valores["amplitud1_imaginaria_tiempo"] == pytest.approx(c1_esp.imag, rel=1e-9, abs=1e-12)
    assert r.valores["amplitud2_real_tiempo"] == pytest.approx(c2_esp.real, rel=1e-9, abs=1e-12)
    assert r.valores["amplitud2_imaginaria_tiempo"] == pytest.approx(c2_esp.imag, rel=1e-9, abs=1e-12)
    assert r.valores["probabilidad1_tiempo"] + r.valores["probabilidad2_tiempo"] == pytest.approx(1.0)
    # Diagonal (sin acoplo): las probabilidades son las iniciales a todo t
    rd = _calc("sistema_dos_estados_cuantico",
               {**base, "h12_J": 0.0, "tiempo_s": 3e-14})
    assert rd.valores["probabilidad1_tiempo"] == pytest.approx(0.36, rel=1e-12)
    assert rd.valores["probabilidad2_tiempo"] == pytest.approx(0.64, rel=1e-12)
    # Oscilacion completa Rabi en el caso degenerado: P1 = cos^2(H12 t/hbar)
    h12d = -2e-20
    t_full = math.pi * hbar / (2 * abs(h12d))
    rr = _calc("sistema_dos_estados_cuantico",
               {"h11_J": 1e-19, "h22_J": 1e-19, "h12_J": h12d,
                "amplitud1_inicial": 1.0, "amplitud2_inicial": 0.0,
                "tiempo_s": t_full})
    assert rr.valores["probabilidad1_tiempo"] == pytest.approx(0.0, abs=1e-12)
    assert rr.valores["probabilidad2_tiempo"] == pytest.approx(1.0, rel=1e-12)
    with pytest.raises(Exception):
        _calc("sistema_dos_estados_cuantico",
              {**base, "amplitud1_inicial": 0.5, "amplitud2_inicial": 0.5})
    with pytest.raises(Exception):
        _calc("sistema_dos_estados_cuantico", {**base, "tiempo_s": -1e-15})

def test_decaimiento_cascada_tres_cuerpos():
    c_luz = 299792458.0
    c2 = c_luz ** 2
    m_p = 1.67262192369e-27
    base = {"masa_padre_kg": 5 * m_p, "momento_padre_kg_m_s": [3e-18, 0.0, 0.0],
            "masa_producto1_kg": m_p, "masa_intermedia_kg": 3 * m_p,
            "masa_producto2_kg": m_p, "masa_producto3_kg": m_p,
            "angulo1_cm_rad": 1.0, "azimut1_rad": 0.5,
            "angulo2_cm_rad": 0.7, "azimut2_rad": 2.0}
    r = _calc("decaimiento_cascada_tres_cuerpos", base)
    assert r.ok
    def energia(masa, px, py, pz):
        return math.sqrt((masa * c2) ** 2 + (px ** 2 + py ** 2 + pz ** 2) * c2)
    def mom(ref):
        return (r.valores[f"momento_{ref}_x_kg_m_s"],
                r.valores[f"momento_{ref}_y_kg_m_s"],
                r.valores[f"momento_{ref}_z_kg_m_s"])
    p1, p2, p3 = mom("producto1"), mom("producto2"), mom("producto3")
    px_ = mom("intermedio")
    e1, e2, e3 = (r.valores["energia_producto1_lab_J"],
                  r.valores["energia_producto2_lab_J"],
                  r.valores["energia_producto3_lab_J"])
    ex = r.valores["energia_intermedia_lab_J"]
    e_padre = energia(5 * m_p, 3e-18, 0.0, 0.0)
    # Conservacion total en laboratorio frente al padre
    assert e1 + e2 + e3 == pytest.approx(e_padre, rel=1e-12)
    for m in range(3):
        assert p1[m] + p2[m] + p3[m] == pytest.approx(base["momento_padre_kg_m_s"][m],
                                                      rel=1e-12, abs=1e-30)
    # Invariantes de los pares reconstruidos desde las salidas
    def invariante(ea, pa, eb, pb):
        s_e = ea + eb
        return s_e ** 2 - c2 * sum((pa[m] + pb[m]) ** 2 for m in range(3))
    assert invariante(e1, p1, ex, px_) == pytest.approx((5 * m_p * c2) ** 2, rel=1e-12)
    assert invariante(e2, p2, e3, p3) == pytest.approx((3 * m_p * c2) ** 2, rel=1e-12)
    assert r.valores["invariante_p2p3_J2"] == pytest.approx((3 * m_p * c2) ** 2, rel=1e-12)
    # Padre en reposo: |p1| es el p* escalar del primer vertice (formula del test)
    r0 = _calc("decaimiento_cascada_tres_cuerpos", {**base, "momento_padre_kg_m_s": [0.0, 0.0, 0.0]})
    assert r0.ok
    e1s = ((5 * m_p * c2) ** 2 + (m_p * c2) ** 2 - (3 * m_p * c2) ** 2) / (2 * 5 * m_p * c2)
    p1s = math.sqrt(e1s ** 2 - (m_p * c2) ** 2) / c_luz
    mod1 = math.sqrt(sum(r0.valores[f"momento_producto1_{a}_kg_m_s"] ** 2 for a in "xyz"))
    assert mod1 == pytest.approx(p1s, rel=1e-12)
    # Angulo del primer vertice reconstruido con el boost inverso del test
    # (padre a lo largo de +x: frame e_z=x_lab, e_x=y_lab, e_y=z_lab)
    beta = 3e-18 * c_luz / e_padre
    gamma = e_padre / (5 * m_p * c2)
    px_star = gamma * (r.valores["momento_producto1_x_kg_m_s"] - beta * e1 / c_luz)
    py_star = r.valores["momento_producto1_y_kg_m_s"]
    pz_star = r.valores["momento_producto1_z_kg_m_s"]
    theta_rec = math.degrees(math.acos(max(-1.0, min(1.0, px_star / p1s)))) if False else None
    # p* del primer vertice para el angulo: modulo del momento reconstruido
    mod_star = math.sqrt(px_star ** 2 + py_star ** 2 + pz_star ** 2)
    assert mod_star == pytest.approx(p1s, rel=1e-9)
    cos_theta = px_star / mod_star
    assert cos_theta == pytest.approx(math.cos(1.0), rel=1e-9, abs=1e-12)
    assert math.atan2(pz_star, py_star) == pytest.approx(math.atan2(math.sin(0.5), math.cos(0.5)), abs=1e-9)
    with pytest.raises(Exception):
        _calc("decaimiento_cascada_tres_cuerpos", {**base, "masa_intermedia_kg": m_p})
    with pytest.raises(Exception):
        _calc("decaimiento_cascada_tres_cuerpos", {**base, "angulo1_cm_rad": 3.5})

def test_sistema_tres_niveles_cuantico():
    hbar = 1.054571817e-34
    base = {"h11_J": -2e-19, "h22_J": 0.0, "h33_J": 1e-19,
            "h12_J": 5e-20, "h13_J": 2e-20, "h23_J": -3e-20,
            "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.48,
            "amplitud3_inicial": 0.64, "tiempo_s": 2e-15}
    r = _calc("sistema_tres_niveles_cuantico", base)
    assert r.ok
    evals = [r.valores[f"energia_nivel{i}_J"] for i in (1, 2, 3)]
    assert evals[0] <= evals[1] <= evals[2]
    # Invariantes del Hamiltoniano desde los autovalores devueltos
    H = [[base["h11_J"], base["h12_J"], base["h13_J"]],
         [base["h12_J"], base["h22_J"], base["h23_J"]],
         [base["h13_J"], base["h23_J"], base["h33_J"]]]
    traza_esp = H[0][0] + H[1][1] + H[2][2]
    det_esp = (H[0][0] * (H[1][1] * H[2][2] - H[1][2] ** 2)
               - H[0][1] * (H[0][1] * H[2][2] - H[1][2] * H[0][2])
               + H[0][2] * (H[0][1] * H[1][2] - H[1][1] * H[0][2]))
    assert sum(evals) == pytest.approx(traza_esp, rel=1e-12, abs=1e-31)
    assert evals[0] * evals[1] * evals[2] == pytest.approx(det_esp, rel=1e-9, abs=1e-58)
    # Oraculo independiente: serie de Taylor de exp(-iHt/hbar) 3x3 en complejo
    t = base["tiempo_s"]
    M = [[-1j * H[i][j] * t / hbar for j in range(3)] for i in range(3)]
    E = [[1.0 + 0j if i == j else 0j for j in range(3)] for i in range(3)]
    term = [[1.0 + 0j if i == j else 0j for j in range(3)] for i in range(3)]
    for k in range(1, 80):
        term = [[sum(term[i][m] * M[m][j] for m in range(3)) / k
                 for j in range(3)] for i in range(3)]
        for i in range(3):
            for j in range(3):
                E[i][j] += term[i][j]
    amps0 = [0.6, 0.48, 0.64]
    for idx, nombre in enumerate(("1", "2", "3")):
        c_esp = sum(E[idx][j] * amps0[j] for j in range(3))
        assert r.valores[f"amplitud{nombre}_real_tiempo"] == pytest.approx(
            c_esp.real, rel=1e-9, abs=1e-12)
        assert r.valores[f"amplitud{nombre}_imaginaria_tiempo"] == pytest.approx(
            c_esp.imag, rel=1e-9, abs=1e-12)
    assert (r.valores["probabilidad1_tiempo"] + r.valores["probabilidad2_tiempo"]
            + r.valores["probabilidad3_tiempo"]) == pytest.approx(1.0, abs=1e-12)
    # Diagonal: autovalores = diagonales ordenados y probabilidades constantes
    rd = _calc("sistema_tres_niveles_cuantico",
               {**base, "h12_J": 0.0, "h13_J": 0.0, "h23_J": 0.0, "tiempo_s": 5e-15})
    assert [rd.valores[f"energia_nivel{i}_J"] for i in (1, 2, 3)] == pytest.approx(
        [-2e-19, 0.0, 1e-19], rel=1e-12, abs=1e-31)
    assert rd.valores["probabilidad1_tiempo"] == pytest.approx(0.36, rel=1e-12)
    assert rd.valores["probabilidad2_tiempo"] == pytest.approx(0.2304, rel=1e-12)
    assert rd.valores["probabilidad3_tiempo"] == pytest.approx(0.4096, rel=1e-12)
    with pytest.raises(Exception):
        _calc("sistema_tres_niveles_cuantico", {**base, "amplitud1_inicial": 0.5})
    with pytest.raises(Exception):
        _calc("sistema_tres_niveles_cuantico", {**base, "tiempo_s": -1e-15})

def test_sistema_n_niveles_cuantico():
    hbar = 1.054571817e-34
    # Reduccion N=2 contra la op. dedicada de dos estados
    base2 = {"h11_J": -2e-19, "h22_J": 1e-19, "h12_J": 5e-20,
             "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.8, "tiempo_s": 1e-15}
    r2 = _calc("sistema_n_niveles_cuantico",
               {"hamiltoniano_J": [[-2e-19, 5e-20], [5e-20, 1e-19]],
                "amplitudes_iniciales": [0.6, 0.8], "tiempo_s": 1e-15})
    r2_ref = _calc("sistema_dos_estados_cuantico", base2)
    assert r2.ok and r2_ref.ok
    assert r2.valores["energia_nivel1_J"] == pytest.approx(
        r2_ref.valores["energia_nivel_menos_J"], rel=1e-12, abs=1e-31)
    assert r2.valores["energia_nivel2_J"] == pytest.approx(
        r2_ref.valores["energia_nivel_mas_J"], rel=1e-12, abs=1e-31)
    assert r2.valores["probabilidad1_tiempo"] == pytest.approx(
        r2_ref.valores["probabilidad1_tiempo"], rel=1e-9, abs=1e-12)
    # Reduccion N=3 contra la op. dedicada de tres niveles
    base3 = {"h11_J": -2e-19, "h22_J": 0.0, "h33_J": 1e-19,
             "h12_J": 5e-20, "h13_J": 2e-20, "h23_J": -3e-20,
             "amplitud1_inicial": 0.6, "amplitud2_inicial": 0.48,
             "amplitud3_inicial": 0.64, "tiempo_s": 2e-15}
    r3 = _calc("sistema_n_niveles_cuantico",
               {"hamiltoniano_J": [[-2e-19, 5e-20, 2e-20], [5e-20, 0.0, -3e-20], [2e-20, -3e-20, 1e-19]],
                "amplitudes_iniciales": [0.6, 0.48, 0.64], "tiempo_s": 2e-15})
    r3_ref = _calc("sistema_tres_niveles_cuantico", base3)
    assert r3.ok and r3_ref.ok
    for i in (1, 2, 3):
        assert r3.valores[f"energia_nivel{i}_J"] == pytest.approx(
            r3_ref.valores[f"energia_nivel{i}_J"], rel=1e-12, abs=1e-31)
        assert r3.valores[f"probabilidad{i}_tiempo"] == pytest.approx(
            r3_ref.valores[f"probabilidad{i}_tiempo"], rel=1e-9, abs=1e-12)
    # N=4: amplitudes contra la serie de Taylor de exp(-iHt/hbar) en el test
    H4 = [[-2e-19, 5e-20, 2e-20, 0.0], [5e-20, 0.0, -3e-20, 1e-20],
          [2e-20, -3e-20, 1e-19, 4e-20], [0.0, 1e-20, 4e-20, 5e-20]]
    amps0 = [0.5, 0.5, 0.5, 0.5]
    t4 = 2e-15
    r4 = _calc("sistema_n_niveles_cuantico",
               {"hamiltoniano_J": H4, "amplitudes_iniciales": amps0, "tiempo_s": t4})
    assert r4.ok
    M = [[-1j * H4[i][j] * t4 / hbar for j in range(4)] for i in range(4)]
    E = [[1.0 + 0j if i == j else 0j for j in range(4)] for i in range(4)]
    term = [[1.0 + 0j if i == j else 0j for j in range(4)] for i in range(4)]
    for k in range(1, 80):
        term = [[sum(term[i][mm] * M[mm][j] for mm in range(4)) / k
                 for j in range(4)] for i in range(4)]
        for i in range(4):
            for j in range(4):
                E[i][j] += term[i][j]
    for i in range(4):
        c_esp = sum(E[i][j] * amps0[j] for j in range(4))
        assert r4.valores[f"amplitud{i + 1}_real_tiempo"] == pytest.approx(
            c_esp.real, rel=1e-9, abs=1e-12)
        assert r4.valores[f"amplitud{i + 1}_imaginaria_tiempo"] == pytest.approx(
            c_esp.imag, rel=1e-9, abs=1e-12)
    evals4 = [r4.valores[f"energia_nivel{i}_J"] for i in (1, 2, 3, 4)]
    assert evals4 == sorted(evals4)
    assert sum(evals4) == pytest.approx(-2e-19 + 0.0 + 1e-19 + 5e-20, rel=1e-12, abs=1e-31)
    assert sum(r4.valores[f"probabilidad{i}_tiempo"] for i in (1, 2, 3, 4)) == pytest.approx(1.0, abs=1e-12)
    with pytest.raises(Exception):
        _calc("sistema_n_niveles_cuantico",
              {"hamiltoniano_J": [[0.0, 1e-19], [0.0, 0.0]],
               "amplitudes_iniciales": [0.6, 0.8], "tiempo_s": 1e-15})
    with pytest.raises(Exception):
        _calc("sistema_n_niveles_cuantico",
              {"hamiltoniano_J": [[0.0, 0.0]], "amplitudes_iniciales": [1.0],
               "tiempo_s": 1e-15})
    with pytest.raises(Exception):
        _calc("sistema_n_niveles_cuantico",
              {"hamiltoniano_J": H4, "amplitudes_iniciales": [0.5, 0.5, 0.5],
               "tiempo_s": 1e-15})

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

def test_niveles_septimo_orden_rama_r():
    r = _calc("niveles_moleculares_septimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_i_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-13 * (1.5 ** 8 - 0.5 ** 8), rel=1e-12)
    assert r.valores["termino_P_e_J"] == pytest.approx(-_cte("h") * 5e-6 * 256.0, rel=1e-12)
    assert r.valores["termino_h_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-11 * (1.5 ** 7 - 0.5 ** 7), rel=1e-12)
    # Con ie = Pe = 0 se reduce a la op. de sexto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_septimo_orden",
                  {**base, "constante_i_e": 0.0, "constante_P_e_Hz": 0.0})
    r_sex = _calc("niveles_moleculares_sexto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_sex.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_septimo_orden", {**base, "constante_i_e": float("inf"),
                                                     "constante_P_e_Hz": 5e-6})

def test_niveles_octavo_orden_rama_r():
    r = _calc("niveles_moleculares_octavo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P - 512Q
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_j_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-15 * (1.5 ** 9 - 0.5 ** 9), rel=1e-12)
    assert r.valores["termino_Q_e_J"] == pytest.approx(-_cte("h") * 5e-7 * 512.0, rel=1e-12)
    assert r.valores["termino_i_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-13 * (1.5 ** 8 - 0.5 ** 8), rel=1e-12)
    # Con je = Qe = 0 se reduce a la op. de septimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_octavo_orden",
                  {**base, "constante_j_e": 0.0, "constante_Q_e_Hz": 0.0})
    r_sep = _calc("niveles_moleculares_septimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_sep.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_octavo_orden", {**base, "constante_j_e": float("inf"),
                                                    "constante_Q_e_Hz": 5e-7})

def test_niveles_noveno_orden_rama_r():
    r = _calc("niveles_moleculares_noveno_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je + 57.6640625*ke)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_k_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-17 * (1.5 ** 10 - 0.5 ** 10), rel=1e-12)
    assert r.valores["termino_R_e_J"] == pytest.approx(-_cte("h") * 5e-8 * 1024.0, rel=1e-12)
    assert r.valores["termino_j_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-15 * (1.5 ** 9 - 0.5 ** 9), rel=1e-12)
    # Con ke = Re = 0 se reduce a la op. de octavo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_noveno_orden",
                  {**base, "constante_k_e": 0.0, "constante_R_e_Hz": 0.0})
    r_oct = _calc("niveles_moleculares_octavo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_oct.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_noveno_orden", {**base, "constante_k_e": float("inf"),
                                                    "constante_R_e_Hz": 5e-8})

def test_niveles_decimo_orden_rama_r():
    r = _calc("niveles_moleculares_decimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_l_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-19 * (1.5 ** 11 - 0.5 ** 11), rel=1e-12)
    assert r.valores["termino_S_e_J"] == pytest.approx(-_cte("h") * 5e-9 * 2048.0, rel=1e-12)
    assert r.valores["termino_k_e_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-17 * (1.5 ** 10 - 0.5 ** 10), rel=1e-12)
    # Con le = Se = 0 se reduce a la op. de noveno orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimo_orden",
                  {**base, "constante_l_e": 0.0, "constante_S_e_Hz": 0.0})
    r_nov = _calc("niveles_moleculares_noveno_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_nov.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimo_orden", {**base, "constante_l_e": float("inf"),
                                                    "constante_S_e_Hz": 5e-9})

def test_niveles_undecimo_orden_rama_r():
    r = _calc("niveles_moleculares_undecimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_m_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-21 * (1.5 ** 12 - 0.5 ** 12), rel=1e-12)
    assert r.valores["termino_T_e_J"] == pytest.approx(-_cte("h") * 5e-10 * 4096.0, rel=1e-12)
    assert r.valores["termino_l_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-19 * (1.5 ** 11 - 0.5 ** 11), rel=1e-12)
    # Con me = Te = 0 se reduce a la op. de decimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_undecimo_orden",
                  {**base, "constante_m_e_vib": 0.0, "constante_T_e_Hz": 0.0})
    r_dec = _calc("niveles_moleculares_decimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dec.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_undecimo_orden", {**base, "constante_m_e_vib": float("inf"),
                                                      "constante_T_e_Hz": 5e-10})

def test_niveles_duodecimo_orden_rama_r():
    r = _calc("niveles_moleculares_duodecimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_n_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-23 * (1.5 ** 13 - 0.5 ** 13), rel=1e-12)
    assert r.valores["termino_U_e_J"] == pytest.approx(-_cte("h") * 5e-11 * 8192.0, rel=1e-12)
    assert r.valores["termino_m_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-21 * (1.5 ** 12 - 0.5 ** 12), rel=1e-12)
    # Con ne = Ue = 0 se reduce a la op. de undecimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_duodecimo_orden",
                  {**base, "constante_n_e_vib": 0.0, "constante_U_e_Hz": 0.0})
    r_und = _calc("niveles_moleculares_undecimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_und.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_duodecimo_orden", {**base, "constante_n_e_vib": float("inf"),
                                                       "constante_U_e_Hz": 5e-11})

def test_niveles_decimotercero_orden_rama_r():
    r = _calc("niveles_moleculares_decimotercero_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_o_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-25 * (1.5 ** 14 - 0.5 ** 14), rel=1e-12)
    assert r.valores["termino_V_e_J"] == pytest.approx(-_cte("h") * 5e-12 * 16384.0, rel=1e-12)
    assert r.valores["termino_n_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-23 * (1.5 ** 13 - 0.5 ** 13), rel=1e-12)
    # Con oe = Ve = 0 se reduce a la op. de duodecimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimotercero_orden",
                  {**base, "constante_o_e_vib": 0.0, "constante_V_e_Hz": 0.0})
    r_duo = _calc("niveles_moleculares_duodecimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_duo.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimotercero_orden", {**base, "constante_o_e_vib": float("inf"),
                                                           "constante_V_e_Hz": 5e-12})

def test_niveles_decimocuarto_orden_rama_r():
    r = _calc("niveles_moleculares_decimocuarto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_p_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-27 * (1.5 ** 15 - 0.5 ** 15), rel=1e-12)
    assert r.valores["termino_W_e_J"] == pytest.approx(-_cte("h") * 5e-13 * 32768.0, rel=1e-12)
    assert r.valores["termino_o_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-25 * (1.5 ** 14 - 0.5 ** 14), rel=1e-12)
    # Con pe = We = 0 se reduce a la op. de decimotercer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimocuarto_orden",
                  {**base, "constante_p_e_vib": 0.0, "constante_W_e_Hz": 0.0})
    r_dec = _calc("niveles_moleculares_decimotercero_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dec.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimocuarto_orden", {**base, "constante_p_e_vib": float("inf"),
                                                           "constante_W_e_Hz": 5e-13})

def test_niveles_decimoquinto_orden_rama_r():
    r = _calc("niveles_moleculares_decimoquinto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_q_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-29 * (1.5 ** 16 - 0.5 ** 16), rel=1e-12)
    assert r.valores["termino_X_e_J"] == pytest.approx(-_cte("h") * 5e-14 * 65536.0, rel=1e-12)
    assert r.valores["termino_p_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-27 * (1.5 ** 15 - 0.5 ** 15), rel=1e-12)
    # Con qe = Xe = 0 se reduce a la op. de decimocuarto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimoquinto_orden",
                  {**base, "constante_q_e_vib": 0.0, "constante_X_e_Hz": 0.0})
    r_dec = _calc("niveles_moleculares_decimocuarto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dec.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimoquinto_orden", {**base, "constante_q_e_vib": float("inf"),
                                                           "constante_X_e_Hz": 5e-14})

def test_niveles_decimosexto_orden_rama_r():
    r = _calc("niveles_moleculares_decimosexto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_r_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-31 * (1.5 ** 17 - 0.5 ** 17), rel=1e-12)
    assert r.valores["termino_Y_e_J"] == pytest.approx(-_cte("h") * 5e-15 * 131072.0, rel=1e-12)
    assert r.valores["termino_q_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-29 * (1.5 ** 16 - 0.5 ** 16), rel=1e-12)
    # Con re = Ye = 0 se reduce a la op. de decimoquinto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimosexto_orden",
                  {**base, "constante_r_e_vib": 0.0, "constante_Y_e_Hz": 0.0})
    r_dq = _calc("niveles_moleculares_decimoquinto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dq.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimosexto_orden", {**base, "constante_r_e_vib": float("inf"),
                                                         "constante_Y_e_Hz": 5e-15})

def test_niveles_decimoseptimo_orden_rama_r():
    r = _calc("niveles_moleculares_decimoseptimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_s_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-33 * (1.5 ** 18 - 0.5 ** 18), rel=1e-12)
    assert r.valores["termino_Z_e_J"] == pytest.approx(-_cte("h") * 5e-16 * 262144.0, rel=1e-12)
    assert r.valores["termino_r_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-31 * (1.5 ** 17 - 0.5 ** 17), rel=1e-12)
    # Con se = Ze = 0 se reduce a la op. de decimosexto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimoseptimo_orden",
                  {**base, "constante_s_e_vib": 0.0, "constante_Z_e_Hz": 0.0})
    r_dsex = _calc("niveles_moleculares_decimosexto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dsex.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimoseptimo_orden", {**base, "constante_s_e_vib": float("inf"),
                                                           "constante_Z_e_Hz": 5e-16})

def test_niveles_decimoctavo_orden_rama_r():
    r = _calc("niveles_moleculares_decimoctavo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_t_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-35 * (1.5 ** 19 - 0.5 ** 19), rel=1e-12)
    assert r.valores["termino_AA_e_J"] == pytest.approx(-_cte("h") * 5e-17 * 524288.0, rel=1e-12)
    assert r.valores["termino_s_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-33 * (1.5 ** 18 - 0.5 ** 18), rel=1e-12)
    # Con te = AAe = 0 se reduce a la op. de decimoseptimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimoctavo_orden",
                  {**base, "constante_t_e_vib": 0.0, "constante_AA_e_Hz": 0.0})
    r_dsep = _calc("niveles_moleculares_decimoseptimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dsep.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimoctavo_orden", {**base, "constante_t_e_vib": float("inf"),
                                                         "constante_AA_e_Hz": 5e-17})

def test_niveles_decimonoveno_orden_rama_r():
    r = _calc("niveles_moleculares_decimonoveno_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_u_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-37 * (1.5 ** 20 - 0.5 ** 20), rel=1e-12)
    assert r.valores["termino_AB_e_J"] == pytest.approx(-_cte("h") * 5e-18 * 1048576.0, rel=1e-12)
    assert r.valores["termino_t_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-35 * (1.5 ** 19 - 0.5 ** 19), rel=1e-12)
    # Con ue = ABe = 0 se reduce a la op. de decimoctavo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_decimonoveno_orden",
                  {**base, "constante_u_e_vib": 0.0, "constante_AB_e_Hz": 0.0})
    r_doct = _calc("niveles_moleculares_decimoctavo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_doct.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_decimonoveno_orden", {**base, "constante_u_e_vib": float("inf"),
                                                           "constante_AB_e_Hz": 5e-18})

def test_niveles_vigesimo_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_v_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-39 * (1.5 ** 21 - 0.5 ** 21), rel=1e-12)
    assert r.valores["termino_AC_e_J"] == pytest.approx(-_cte("h") * 5e-19 * 2097152.0, rel=1e-12)
    assert r.valores["termino_u_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-37 * (1.5 ** 20 - 0.5 ** 20), rel=1e-12)
    # Con ve = ACe = 0 se reduce a la op. de decimonoveno orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimo_orden",
                  {**base, "constante_v_e_vib": 0.0, "constante_AC_e_Hz": 0.0})
    r_dnov = _calc("niveles_moleculares_decimonoveno_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dnov.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimo_orden", {**base, "constante_v_e_vib": float("inf"),
                                                       "constante_AC_e_Hz": 5e-19})

def test_niveles_vigesimoprimer_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimoprimer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_w_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-41 * (1.5 ** 22 - 0.5 ** 22), rel=1e-12)
    assert r.valores["termino_AD_e_J"] == pytest.approx(-_cte("h") * 5e-20 * 4194304.0, rel=1e-12)
    assert r.valores["termino_v_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-39 * (1.5 ** 21 - 0.5 ** 21), rel=1e-12)
    # Con we = ADe = 0 se reduce a la op. de vigesimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimoprimer_orden",
                  {**base, "constante_w_e_vib": 0.0, "constante_AD_e_Hz": 0.0})
    r_vig = _calc("niveles_moleculares_vigesimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vig.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimoprimer_orden", {**base, "constante_w_e_vib": float("inf"),
                                                             "constante_AD_e_Hz": 5e-20})

def test_niveles_vigesimosegundo_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimosegundo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_x_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-43 * (1.5 ** 23 - 0.5 ** 23), rel=1e-12)
    assert r.valores["termino_AE_e_J"] == pytest.approx(-_cte("h") * 5e-21 * 8388608.0, rel=1e-12)
    assert r.valores["termino_w_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-41 * (1.5 ** 22 - 0.5 ** 22), rel=1e-12)
    # Con xe = AEe = 0 se reduce a la op. de vigesimoprimer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimosegundo_orden",
                  {**base, "constante_x_e_vib": 0.0, "constante_AE_e_Hz": 0.0})
    r_vp = _calc("niveles_moleculares_vigesimoprimer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vp.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimosegundo_orden", {**base, "constante_x_e_vib": float("inf"),
                                                             "constante_AE_e_Hz": 5e-21})

def test_niveles_vigesimotercer_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimotercer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_y_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-45 * (1.5 ** 24 - 0.5 ** 24), rel=1e-12)
    assert r.valores["termino_AF_e_J"] == pytest.approx(-_cte("h") * 5e-22 * 16777216.0, rel=1e-12)
    assert r.valores["termino_x_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-43 * (1.5 ** 23 - 0.5 ** 23), rel=1e-12)
    # Con ye = AFe = 0 se reduce a la op. de vigesimosegundo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimotercer_orden",
                  {**base, "constante_y_e_vib": 0.0, "constante_AF_e_Hz": 0.0})
    r_vgs = _calc("niveles_moleculares_vigesimosegundo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vgs.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimotercer_orden", {**base, "constante_y_e_vib": float("inf"),
                                                             "constante_AF_e_Hz": 5e-22})

def test_niveles_vigesimocuarto_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimocuarto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    assert r.valores["termino_AG_e_J"] == pytest.approx(-_cte("h") * 5e-23 * 33554432.0, rel=1e-12)
    assert r.valores["termino_y_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-45 * (1.5 ** 24 - 0.5 ** 24), rel=1e-12)
    # Con ze25 = AGe = 0 se reduce a la op. de decimotercer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimocuarto_orden",
                  {**base, "constante_z_e_vib25": 0.0, "constante_AG_e_Hz": 0.0})
    r_dost = _calc("niveles_moleculares_decimotercero_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_dost.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimocuarto_orden", {**base, "constante_z_e_vib25": float("inf"),
                                                             "constante_AG_e_Hz": 5e-23})

def test_niveles_vigesimosexto_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimosexto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con abe = AIe = 0 se reduce a la op. de vigesimoquinto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimosexto_orden",
                  {**base, "constante_ab_e_vib": 0.0, "constante_AI_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_vigesimoquinto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimosexto_orden", {**base, "constante_ab_e_vib": float("inf"),
                                                             "constante_AI_e_Hz": 5e-25})
def test_niveles_vigesimoquinto_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimoquinto_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aae = AHe = 0 se reduce a la op. de vigesimocuarto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimoquinto_orden",
                  {**base, "constante_aa_e_vib": 0.0, "constante_AH_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_vigesimocuarto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimoquinto_orden", {**base, "constante_aa_e_vib": float("inf"),
                                                             "constante_AH_e_Hz": 5e-24})


def test_niveles_vigesimoseptimo_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimoseptimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ace = AJe = 0 se reduce a la op. de vigesimosexto orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimoseptimo_orden",
                  {**base, "constante_ac_e_vib": 0.0, "constante_AJ_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_vigesimosexto_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimoseptimo_orden", {**base, "constante_ac_e_vib": float("inf"),
                                                             "constante_AJ_e_Hz": 5e-26})


def test_niveles_vigesimoctavo_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimoctavo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ade = AKe = 0 se reduce a la op. de vigesimoseptimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimoctavo_orden",
                  {**base, "constante_ad_e_vib": 0.0, "constante_AK_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_vigesimoseptimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimoctavo_orden", {**base, "constante_ad_e_vib": float("inf"),
                                                             "constante_AK_e_Hz": 5e-27})


def test_niveles_vigesimonoveno_orden_rama_r():
    r = _calc("niveles_moleculares_vigesimonoveno_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aee = ALe = 0 se reduce a la op. de vigesimoctavo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_vigesimonoveno_orden",
                  {**base, "constante_ae_e_vib": 0.0, "constante_AL_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_vigesimoctavo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_vigesimonoveno_orden", {**base, "constante_ae_e_vib": float("inf"),
                                                             "constante_AL_e_Hz": 5e-28})


def test_niveles_trigesimo_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con afe = AME = 0 se reduce a la op. de vigesimonoveno orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimo_orden",
                  {**base, "constante_af_e_vib": 0.0, "constante_AM_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_vigesimonoveno_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimo_orden", {**base, "constante_af_e_vib": float("inf"),
                                                             "constante_AM_e_Hz": 5e-29})


def test_niveles_trigesimoprimer_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimoprimer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con age = ANE = 0 se reduce a la op. de trigesimo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimoprimer_orden",
                  {**base, "constante_ag_e_vib": 0.0, "constante_AN_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimoprimer_orden", {**base, "constante_ag_e_vib": float("inf"),
                                                             "constante_AN_e_Hz": 5e-30})


def test_niveles_trigesimosegundo_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimosegundo_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ahe = AOE = 0 se reduce a la op. de trigesimoprimer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimosegundo_orden",
                  {**base, "constante_ah_e_vib": 0.0, "constante_AO_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimoprimer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimosegundo_orden", {**base, "constante_ah_e_vib": float("inf"),
                                                             "constante_AO_e_Hz": 5e-31})


def test_niveles_trigesimotercer_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimotercer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aie = APE = 0 se reduce a la op. de trigesimosegundo orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimotercer_orden",
                  {**base, "constante_ai_e_vib": 0.0, "constante_AP_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimosegundo_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimotercer_orden", {**base, "constante_ai_e_vib": float("inf"),
                                                             "constante_AP_e_Hz": 5e-32})


def test_niveles_trigesimocuartos_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimocuartos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aje = AQE = 0 se reduce a la op. de trigesimotercer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimocuartos_orden",
                  {**base, "constante_aj_e_vib": 0.0, "constante_AQ_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimotercer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimocuartos_orden", {**base, "constante_aj_e_vib": float("inf"),
                                                             "constante_AQ_e_Hz": 5e-33})


def test_niveles_trigesimoquintos_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimoquintos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ake = ARE = 0 se reduce a la op. de trigesimocuartos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimoquintos_orden",
                  {**base, "constante_ak_e_vib": 0.0, "constante_AR_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimocuartos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimoquintos_orden", {**base, "constante_ak_e_vib": float("inf"),
                                                             "constante_AR_e_Hz": 5e-34})


def test_niveles_trigesimosextos_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimosextos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ale = ASE = 0 se reduce a la op. de trigesimoquintos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimosextos_orden",
                  {**base, "constante_al_e_vib": 0.0, "constante_AS_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimoquintos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimosextos_orden", {**base, "constante_al_e_vib": float("inf"),
                                                             "constante_AS_e_Hz": 5e-35})


def test_niveles_trigesimoseptimos_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimoseptimos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ame = ATE = 0 se reduce a la op. de trigesimosextos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimoseptimos_orden",
                  {**base, "constante_am_e_vib": 0.0, "constante_AT_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimosextos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimoseptimos_orden", {**base, "constante_am_e_vib": float("inf"),
                                                             "constante_AT_e_Hz": 5e-36})


def test_niveles_trigesimoctavos_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimoctavos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ane = AUE = 0 se reduce a la op. de trigesimoseptimos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimoctavos_orden",
                  {**base, "constante_an_e_vib": 0.0, "constante_AU_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimoseptimos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimoctavos_orden", {**base, "constante_an_e_vib": float("inf"),
                                                             "constante_AU_e_Hz": 5e-37})


def test_niveles_trigesimonovenos_orden_rama_r():
    r = _calc("niveles_moleculares_trigesimonovenos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aoe = AVE = 0 se reduce a la op. de trigesimoctavos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_trigesimonovenos_orden",
                  {**base, "constante_ao_e_vib": 0.0, "constante_AV_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimoctavos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_trigesimonovenos_orden", {**base, "constante_ao_e_vib": float("inf"),
                                                             "constante_AV_e_Hz": 5e-38})


def test_niveles_cuadragesimos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ape = AWE = 0 se reduce a la op. de trigesimonovenos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimos_orden",
                  {**base, "constante_ap_e_vib": 0.0, "constante_AW_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_trigesimonovenos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimos_orden", {**base, "constante_ap_e_vib": float("inf"),
                                                             "constante_AW_e_Hz": 5e-39})


def test_niveles_cuadragesimoprimer_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimoprimer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aqe = AXE = 0 se reduce a la op. de cuadragesimos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimoprimer_orden",
                  {**base, "constante_aq_e_vib": 0.0, "constante_AX_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimoprimer_orden", {**base, "constante_aq_e_vib": float("inf"),
                                                             "constante_AX_e_Hz": 5e-40})


def test_niveles_cuadragesimosegundos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimosegundos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con are = AYE = 0 se reduce a la op. de cuadragesimoprimer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimosegundos_orden",
                  {**base, "constante_ar_e_vib": 0.0, "constante_AY_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimoprimer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimosegundos_orden", {**base, "constante_ar_e_vib": float("inf"),
                                                             "constante_AY_e_Hz": 5e-41})


def test_niveles_cuadragesimotercer_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimotercer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ase = AZE = 0 se reduce a la op. de cuadragesimosegundos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimotercer_orden",
                  {**base, "constante_as_e_vib": 0.0, "constante_AZ_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimosegundos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimotercer_orden", {**base, "constante_as_e_vib": float("inf"),
                                                             "constante_AZ_e_Hz": 5e-42})


def test_niveles_cuadragesimocuartos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimocuartos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ate = BAE = 0 se reduce a la op. de cuadragesimotercer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimocuartos_orden",
                  {**base, "constante_at_e_vib": 0.0, "constante_BA_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimotercer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimocuartos_orden", {**base, "constante_at_e_vib": float("inf"),
                                                             "constante_BA_e_Hz": 5e-43})


def test_niveles_cuadragesimoquintos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimoquintos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aue = BBE = 0 se reduce a la op. de cuadragesimocuartos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimoquintos_orden",
                  {**base, "constante_au_e_vib": 0.0, "constante_BB_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimocuartos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimoquintos_orden", {**base, "constante_au_e_vib": float("inf"),
                                                             "constante_BB_e_Hz": 5e-44})


def test_niveles_cuadragesimosextos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimosextos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ave = BCE = 0 se reduce a la op. de cuadragesimoquintos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimosextos_orden",
                  {**base, "constante_av_e_vib": 0.0, "constante_BC_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimoquintos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimosextos_orden", {**base, "constante_av_e_vib": float("inf"),
                                                             "constante_BC_e_Hz": 5e-45})


def test_niveles_cuadragesimoseptimos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimoseptimos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con awe = BDE = 0 se reduce a la op. de cuadragesimosextos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimoseptimos_orden",
                  {**base, "constante_aw_e_vib": 0.0, "constante_BD_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimosextos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimoseptimos_orden", {**base, "constante_aw_e_vib": float("inf"),
                                                             "constante_BD_e_Hz": 5e-46})


def test_niveles_cuadragesimoctavos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimoctavos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con axe = BEE = 0 se reduce a la op. de cuadragesimoseptimos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimoctavos_orden",
                  {**base, "constante_ax_e_vib": 0.0, "constante_BE_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimoseptimos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimoctavos_orden", {**base, "constante_ax_e_vib": float("inf"),
                                                             "constante_BE_e_Hz": 5e-47})


def test_niveles_cuadragesimonovenos_orden_rama_r():
    r = _calc("niveles_moleculares_cuadragesimonovenos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aye = BFE = 0 se reduce a la op. de cuadragesimoctavos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_cuadragesimonovenos_orden",
                  {**base, "constante_ay_e_vib": 0.0, "constante_BF_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimoctavos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_cuadragesimonovenos_orden", {**base, "constante_ay_e_vib": float("inf"),
                                                             "constante_BF_e_Hz": 5e-48})


def test_niveles_quincuagesimos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con aze = BGE = 0 se reduce a la op. de cuadragesimonovenos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimos_orden",
                  {**base, "constante_az_e_vib": 0.0, "constante_BG_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_cuadragesimonovenos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimos_orden", {**base, "constante_az_e_vib": float("inf"),
                                                             "constante_BG_e_Hz": 5e-49})


def test_niveles_quincuagesimoprimer_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimoprimer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bae = BHE = 0 se reduce a la op. de quincuagesimos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimoprimer_orden",
                  {**base, "constante_ba_e_vib": 0.0, "constante_BH_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimoprimer_orden", {**base, "constante_ba_e_vib": float("inf"),
                                                             "constante_BH_e_Hz": 5e-50})


def test_niveles_quincuagesimosegundos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimosegundos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bbe = BIE = 0 se reduce a la op. de quincuagesimoprimer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimosegundos_orden",
                  {**base, "constante_bb_e_vib": 0.0, "constante_BI_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimoprimer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimosegundos_orden", {**base, "constante_bb_e_vib": float("inf"),
                                                             "constante_BI_e_Hz": 5e-51})


def test_niveles_quincuagesimotercer_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimotercer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bce = BJE = 0 se reduce a la op. de quincuagesimosegundos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimotercer_orden",
                  {**base, "constante_bc_e_vib": 0.0, "constante_BJ_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimosegundos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimotercer_orden", {**base, "constante_bc_e_vib": float("inf"),
                                                             "constante_BJ_e_Hz": 5e-52})


def test_niveles_quincuagesimocuartos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimocuartos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bde = BKE = 0 se reduce a la op. de quincuagesimotercer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimocuartos_orden",
                  {**base, "constante_bd_e_vib": 0.0, "constante_BK_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimotercer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimocuartos_orden", {**base, "constante_bd_e_vib": float("inf"),
                                                             "constante_BK_e_Hz": 5e-53})


def test_niveles_quincuagesimoquintos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimoquintos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bee = BLE = 0 se reduce a la op. de quincuagesimocuartos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimoquintos_orden",
                  {**base, "constante_be_e_vib": 0.0, "constante_BL_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimocuartos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimoquintos_orden", {**base, "constante_be_e_vib": float("inf"),
                                                             "constante_BL_e_Hz": 5e-54})


def test_niveles_quincuagesimosextos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimosextos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bfe = BME = 0 se reduce a la op. de quincuagesimoquintos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimosextos_orden",
                  {**base, "constante_bf_e_vib": 0.0, "constante_BM_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimoquintos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimosextos_orden", {**base, "constante_bf_e_vib": float("inf"),
                                                             "constante_BM_e_Hz": 5e-55})


def test_niveles_quincuagesimoseptimos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimoseptimos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe + 16341541651.970232*bge)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM - 288230376151711744BN
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111
                                     + 16341541651.970232 * 1e-113)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55
                             - 288230376151711744 * 5e-56)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bg_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-113 * (1.5 ** 58 - 0.5 ** 58), rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BN_e_J"] == pytest.approx(-_cte("h") * 5e-56 * 288230376151711744.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bge = BNE = 0 se reduce a la op. de quincuagesimosextos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111, "constante_bg_e_vib": 1e-113,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55, "constante_BN_e_Hz": 5e-56,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimoseptimos_orden",
                  {**base, "constante_bg_e_vib": 0.0, "constante_BN_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimosextos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimoseptimos_orden", {**base, "constante_bg_e_vib": float("inf"),
                                                             "constante_BN_e_Hz": 5e-56})


def test_niveles_quincuagesimoctavos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimoctavos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe + 16341541651.970232*bge + 24512312477.95535*bhe)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM - 288230376151711744BN - 576460752303423488BO
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111
                                     + 16341541651.970232 * 1e-113
                                     + 24512312477.95535 * 1e-115)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55
                             - 288230376151711744 * 5e-56
                             - 576460752303423488 * 5e-57)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bh_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-115 * (1.5 ** 59 - 0.5 ** 59), rel=1e-12)
    assert r.valores["termino_bg_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-113 * (1.5 ** 58 - 0.5 ** 58), rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BO_e_J"] == pytest.approx(-_cte("h") * 5e-57 * 576460752303423488.0, rel=1e-12)
    assert r.valores["termino_BN_e_J"] == pytest.approx(-_cte("h") * 5e-56 * 288230376151711744.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bhe = BOE = 0 se reduce a la op. de quincuagesimoseptimos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111, "constante_bg_e_vib": 1e-113, "constante_bh_e_vib": 1e-115,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55, "constante_BN_e_Hz": 5e-56, "constante_BO_e_Hz": 5e-57,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimoctavos_orden",
                  {**base, "constante_bh_e_vib": 0.0, "constante_BO_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimoseptimos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimoctavos_orden", {**base, "constante_bh_e_vib": float("inf"),
                                                             "constante_BO_e_Hz": 5e-57})


def test_niveles_quincuagesimonovenos_orden_rama_r():
    r = _calc("niveles_moleculares_quincuagesimonovenos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe + 16341541651.970232*bge + 24512312477.95535*bhe + 36768468716.93302*bie)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM - 288230376151711744BN - 576460752303423488BO - 1152921504606846976BP
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111
                                     + 16341541651.970232 * 1e-113
                                     + 24512312477.95535 * 1e-115
                                     + 36768468716.93302 * 1e-117)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55
                             - 288230376151711744 * 5e-56
                             - 576460752303423488 * 5e-57
                             - 1152921504606846976 * 5e-58)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bi_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-117 * (1.5 ** 60 - 0.5 ** 60), rel=1e-12)
    assert r.valores["termino_bh_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-115 * (1.5 ** 59 - 0.5 ** 59), rel=1e-12)
    assert r.valores["termino_bg_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-113 * (1.5 ** 58 - 0.5 ** 58), rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BP_e_J"] == pytest.approx(-_cte("h") * 5e-58 * 1152921504606846976.0, rel=1e-12)
    assert r.valores["termino_BO_e_J"] == pytest.approx(-_cte("h") * 5e-57 * 576460752303423488.0, rel=1e-12)
    assert r.valores["termino_BN_e_J"] == pytest.approx(-_cte("h") * 5e-56 * 288230376151711744.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bie = BPE = 0 se reduce a la op. de quincuagesimoctavos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111, "constante_bg_e_vib": 1e-113, "constante_bh_e_vib": 1e-115, "constante_bi_e_vib": 1e-117,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55, "constante_BN_e_Hz": 5e-56, "constante_BO_e_Hz": 5e-57, "constante_BP_e_Hz": 5e-58,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_quincuagesimonovenos_orden",
                  {**base, "constante_bi_e_vib": 0.0, "constante_BP_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimoctavos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_quincuagesimonovenos_orden", {**base, "constante_bi_e_vib": float("inf"),
                                                             "constante_BP_e_Hz": 5e-58})


def test_niveles_sexagesimos_orden_rama_r():
    r = _calc("niveles_moleculares_sexagesimos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe + 16341541651.970232*bge + 24512312477.95535*bhe + 36768468716.93302*bie + 55152703075.39953*bje)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM - 288230376151711744BN - 576460752303423488BO - 1152921504606846976BP - 2305843009213693952BQ
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111
                                     + 16341541651.970232 * 1e-113
                                     + 24512312477.95535 * 1e-115
                                     + 36768468716.93302 * 1e-117
                                     + 55152703075.39953 * 1e-119)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55
                             - 288230376151711744 * 5e-56
                             - 576460752303423488 * 5e-57
                             - 1152921504606846976 * 5e-58
                             - 2305843009213693952 * 5e-59)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-119 * (1.5 ** 61 - 0.5 ** 61), rel=1e-12)
    assert r.valores["termino_bi_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-117 * (1.5 ** 60 - 0.5 ** 60), rel=1e-12)
    assert r.valores["termino_bh_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-115 * (1.5 ** 59 - 0.5 ** 59), rel=1e-12)
    assert r.valores["termino_bg_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-113 * (1.5 ** 58 - 0.5 ** 58), rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BQ_e_J"] == pytest.approx(-_cte("h") * 5e-59 * 2305843009213693952.0, rel=1e-12)
    assert r.valores["termino_BP_e_J"] == pytest.approx(-_cte("h") * 5e-58 * 1152921504606846976.0, rel=1e-12)
    assert r.valores["termino_BO_e_J"] == pytest.approx(-_cte("h") * 5e-57 * 576460752303423488.0, rel=1e-12)
    assert r.valores["termino_BN_e_J"] == pytest.approx(-_cte("h") * 5e-56 * 288230376151711744.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bje = BQE = 0 se reduce a la op. de quincuagesimonovenos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111, "constante_bg_e_vib": 1e-113, "constante_bh_e_vib": 1e-115, "constante_bi_e_vib": 1e-117, "constante_bj_e_vib": 1e-119,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55, "constante_BN_e_Hz": 5e-56, "constante_BO_e_Hz": 5e-57, "constante_BP_e_Hz": 5e-58, "constante_BQ_e_Hz": 5e-59,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_sexagesimos_orden",
                  {**base, "constante_bj_e_vib": 0.0, "constante_BQ_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_quincuagesimonovenos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_sexagesimos_orden", {**base, "constante_bj_e_vib": float("inf"),
                                                             "constante_BQ_e_Hz": 5e-59})


def test_niveles_sexagesimoprimer_orden_rama_r():
    r = _calc("niveles_moleculares_sexagesimoprimer_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe + 16341541651.970232*bge + 24512312477.95535*bhe + 36768468716.93302*bie + 55152703075.39953*bje + 82729054613.0993*bke)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM - 288230376151711744BN - 576460752303423488BO - 1152921504606846976BP - 2305843009213693952BQ - 4611686018427387904BR
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111
                                     + 16341541651.970232 * 1e-113
                                     + 24512312477.95535 * 1e-115
                                     + 36768468716.93302 * 1e-117
                                     + 55152703075.39953 * 1e-119
                                     + 82729054613.0993 * 1e-121)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55
                             - 288230376151711744 * 5e-56
                             - 576460752303423488 * 5e-57
                             - 1152921504606846976 * 5e-58
                             - 2305843009213693952 * 5e-59
                             - 4611686018427387904 * 5e-60)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bk_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-121 * (1.5 ** 62 - 0.5 ** 62), rel=1e-12)
    assert r.valores["termino_bj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-119 * (1.5 ** 61 - 0.5 ** 61), rel=1e-12)
    assert r.valores["termino_bi_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-117 * (1.5 ** 60 - 0.5 ** 60), rel=1e-12)
    assert r.valores["termino_bh_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-115 * (1.5 ** 59 - 0.5 ** 59), rel=1e-12)
    assert r.valores["termino_bg_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-113 * (1.5 ** 58 - 0.5 ** 58), rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BR_e_J"] == pytest.approx(-_cte("h") * 5e-60 * 4611686018427387904.0, rel=1e-12)
    assert r.valores["termino_BQ_e_J"] == pytest.approx(-_cte("h") * 5e-59 * 2305843009213693952.0, rel=1e-12)
    assert r.valores["termino_BP_e_J"] == pytest.approx(-_cte("h") * 5e-58 * 1152921504606846976.0, rel=1e-12)
    assert r.valores["termino_BO_e_J"] == pytest.approx(-_cte("h") * 5e-57 * 576460752303423488.0, rel=1e-12)
    assert r.valores["termino_BN_e_J"] == pytest.approx(-_cte("h") * 5e-56 * 288230376151711744.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con bke = BRE = 0 se reduce a la op. de sexagesimos orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111, "constante_bg_e_vib": 1e-113, "constante_bh_e_vib": 1e-115, "constante_bi_e_vib": 1e-117, "constante_bj_e_vib": 1e-119, "constante_bk_e_vib": 1e-121,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55, "constante_BN_e_Hz": 5e-56, "constante_BO_e_Hz": 5e-57, "constante_BP_e_Hz": 5e-58, "constante_BQ_e_Hz": 5e-59, "constante_BR_e_Hz": 5e-60,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_sexagesimoprimer_orden",
                  {**base, "constante_bk_e_vib": 0.0, "constante_BR_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_sexagesimos_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_sexagesimoprimer_orden", {**base, "constante_bk_e_vib": float("inf"),
                                                             "constante_BR_e_Hz": 5e-60})


def test_niveles_sexagesimosegundos_orden_rama_r():
    r = _calc("niveles_moleculares_sexagesimosegundos_orden")
    assert r.ok
    # R(0) a mano: dE/h = nu*(1 - 2xe + 3.25*ye + 5*ze + 7.5625*fe + 11.375*ge
    #                     + 17.078125*he + 25.625*ie + 38.44140625*je
    #                     + 57.6640625*ke + 86.4970703125*le + 129.74609375*me
    #                     + 194.6190185546875*ne + 291.92919921875*oe
    #                     + 437.89385986328125*pe + 656.8408203125*qe
    #                     + 985.2612457275391*re + 1477.8918762207031*se
    #                     + 2216.837818145752*te + 3325.2567291259766*ue
    #                     + 4987.885094642639*ve + 7481.827642440796*we
    #                     + 11222.741463899612*xe + 16834.112195968627*ye
    #                     + 25251.168294012545*ze25 + 37876.75244104862*aae + 56815.128661587834*abe + 85222.6929923892*ace + 127834.03948858753*ade + 191751.05923288316*aee + 287626.58884932566*afe + 431439.88327398896*age + 647159.8249109837*ahe + 970739.7373664756*aie + 1456109.6060497134*aje + 2184164.4090745705*ake + 3276246.6136118555*ale + 4914369.920417783*ame + 7371554.880626675*ane + 11057332.320940012*aoe + 16585998.48141002*ape + 24878997.72211503*aqe + 37318496.58317254*are + 55977744.87475881*ase + 83966617.31213821*ate + 125949925.96820733*aue + 188924888.95231098*ave + 283387333.4284665*awe + 425081000.1426997*axe + 637621500.2140496*aye + 956432250.3210744*aze + 1434648375.4816115*bae + 2151972563.2224174*bbe + 3227958844.8336263*bce + 4841938267.250439*bde + 7262907400.875659*bee + 10894361101.313488*bfe + 16341541651.970232*bge + 24512312477.95535*bhe + 36768468716.93302*bie + 55152703075.39953*bje + 82729054613.0993*bke + 124093581919.64894*ble)
    #                     + 2B - 3alpha - 4D - 8H - 16L - 32M - 64N - 128O - 256P
    #                     - 512Q - 1024R - 2048S - 4096T - 8192U - 16384V - 32768W
    #                     - 65536X - 131072Y - 262144Z - 524288AA - 1048576AB
    #                     - 2097152AC - 4194304AD - 8388608AE - 16777216AF
    #                     - 33554432AG - 67108864AH - 134217728AI - 268435456AJ - 536870912AK - 1073741824AL - 2147483648AM - 4294967296AN - 8589934592AO - 17179869184AP - 34359738368AQ - 68719476736AR - 137438953472AS - 274877906944AT - 549755813888AU - 1099511627776AV - 2199023255552AW - 4398046511104AX - 8796093022208AY - 17592186044416AZ - 35184372088832BA - 70368744177664BB - 140737488355328BC - 281474976710656BD - 562949953421312BE - 1125899906842624BF - 2251799813685248BG - 4503599627370496BH - 9007199254740992BI - 18014398509481984BJ - 36028797018963968BK - 72057594037927936BL - 144115188075855872BM - 288230376151711744BN - 576460752303423488BO - 1152921504606846976BP - 2305843009213693952BQ - 4611686018427387904BR - 9223372036854775808BS
    delta_esp = _cte("h") * (6e13 * (1.0 - 2 * 0.005 + 3.25 * (-0.0002) + 5 * 1e-5
                                     + 7.5625 * 1e-7 + 11.375 * 1e-9
                                     + 17.078125 * 1e-11 + 25.625 * 1e-13
                                     + 38.44140625 * 1e-15 + 57.6640625 * 1e-17
                                     + 86.4970703125 * 1e-19 + 129.74609375 * 1e-21
                                     + 194.6190185546875 * 1e-23
                                     + 291.92919921875 * 1e-25
                                     + 437.89385986328125 * 1e-27
                                     + 656.8408203125 * 1e-29
                                     + 985.2612457275391 * 1e-31
                                     + 1477.8918762207031 * 1e-33
                                     + 2216.837818145752 * 1e-35
                                     + 3325.2567291259766 * 1e-37
                                     + 4987.885094642639 * 1e-39
                                     + 7481.827642440796 * 1e-41
                                     + 11222.741463899612 * 1e-43
                                     + 16834.112195968627 * 1e-45
                                     + 25251.168294012545 * 1e-47
                                     + 37876.75244104862 * 1e-49
                                     + 56815.128661587834 * 1e-51
                                     + 85222.6929923892 * 1e-53
                                     + 127834.03948858753 * 1e-55
                                     + 191751.05923288316 * 1e-57
                                     + 287626.58884932566 * 1e-59
                                     + 431439.88327398896 * 1e-61
                                     + 647159.8249109837 * 1e-63
                                     + 970739.7373664756 * 1e-65
                                     + 1456109.6060497134 * 1e-67
                                     + 2184164.4090745705 * 1e-69
                                     + 3276246.6136118555 * 1e-71
                                     + 4914369.920417783 * 1e-73
                                     + 7371554.880626675 * 1e-75
                                     + 11057332.320940012 * 1e-77
                                     + 16585998.48141002 * 1e-79
                                     + 24878997.72211503 * 1e-81
                                     + 37318496.58317254 * 1e-83
                                     + 55977744.87475881 * 1e-85
                                     + 83966617.31213821 * 1e-87
                                     + 125949925.96820733 * 1e-89
                                     + 188924888.95231098 * 1e-91
                                     + 283387333.4284665 * 1e-93
                                     + 425081000.1426997 * 1e-95
                                     + 637621500.2140496 * 1e-97
                                     + 956432250.3210744 * 1e-99
                                     + 1434648375.4816115 * 1e-101
                                     + 2151972563.2224174 * 1e-103
                                     + 3227958844.8336263 * 1e-105
                                     + 4841938267.250439 * 1e-107
                                     + 7262907400.875659 * 1e-109
                                     + 10894361101.313488 * 1e-111
                                     + 16341541651.970232 * 1e-113
                                     + 24512312477.95535 * 1e-115
                                     + 36768468716.93302 * 1e-117
                                     + 55152703075.39953 * 1e-119
                                     + 82729054613.0993 * 1e-121
                                     + 124093581919.64894 * 1e-123)
                             + 2 * 3e9 - 3 * 3e7 - 4 * 3e4 - 8 * 0.5 - 16 * 0.05
                             - 32 * 0.005 - 64 * 0.0005 - 128 * 5e-5 - 256 * 5e-6
                             - 512 * 5e-7 - 1024 * 5e-8 - 2048 * 5e-9 - 4096 * 5e-10
                             - 8192 * 5e-11 - 16384 * 5e-12 - 32768 * 5e-13
                             - 65536 * 5e-14 - 131072 * 5e-15 - 262144 * 5e-16
                             - 524288 * 5e-17 - 1048576 * 5e-18 - 2097152 * 5e-19
                             - 4194304 * 5e-20 - 8388608 * 5e-21 - 16777216 * 5e-22
                             - 33554432 * 5e-23 - 67108864 * 5e-24
                             - 134217728 * 5e-25
                             - 268435456 * 5e-26
                             - 536870912 * 5e-27
                             - 1073741824 * 5e-28
                             - 2147483648 * 5e-29
                             - 4294967296 * 5e-30
                             - 8589934592 * 5e-31
                             - 17179869184 * 5e-32
                             - 34359738368 * 5e-33
                             - 68719476736 * 5e-34
                             - 137438953472 * 5e-35
                             - 274877906944 * 5e-36
                             - 549755813888 * 5e-37
                             - 1099511627776 * 5e-38
                             - 2199023255552 * 5e-39
                             - 4398046511104 * 5e-40
                             - 8796093022208 * 5e-41
                             - 17592186044416 * 5e-42
                             - 35184372088832 * 5e-43
                             - 70368744177664 * 5e-44
                             - 140737488355328 * 5e-45
                             - 281474976710656 * 5e-46
                             - 562949953421312 * 5e-47
                             - 1125899906842624 * 5e-48
                             - 2251799813685248 * 5e-49
                             - 4503599627370496 * 5e-50
                             - 9007199254740992 * 5e-51
                             - 18014398509481984 * 5e-52
                             - 36028797018963968 * 5e-53
                             - 72057594037927936 * 5e-54
                             - 144115188075855872 * 5e-55
                             - 288230376151711744 * 5e-56
                             - 576460752303423488 * 5e-57
                             - 1152921504606846976 * 5e-58
                             - 2305843009213693952 * 5e-59
                             - 4611686018427387904 * 5e-60
                             - 9223372036854775808 * 5e-61)
    assert r.valores["delta_E_J"] == pytest.approx(delta_esp, rel=1e-12)
    assert r.valores["termino_bl_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-123 * (1.5 ** 63 - 0.5 ** 63), rel=1e-12)
    assert r.valores["termino_bk_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-121 * (1.5 ** 62 - 0.5 ** 62), rel=1e-12)
    assert r.valores["termino_bj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-119 * (1.5 ** 61 - 0.5 ** 61), rel=1e-12)
    assert r.valores["termino_bi_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-117 * (1.5 ** 60 - 0.5 ** 60), rel=1e-12)
    assert r.valores["termino_bh_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-115 * (1.5 ** 59 - 0.5 ** 59), rel=1e-12)
    assert r.valores["termino_bg_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-113 * (1.5 ** 58 - 0.5 ** 58), rel=1e-12)
    assert r.valores["termino_bf_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-111 * (1.5 ** 57 - 0.5 ** 57), rel=1e-12)
    assert r.valores["termino_be_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-109 * (1.5 ** 56 - 0.5 ** 56), rel=1e-12)
    assert r.valores["termino_bd_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-107 * (1.5 ** 55 - 0.5 ** 55), rel=1e-12)
    assert r.valores["termino_bc_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-105 * (1.5 ** 54 - 0.5 ** 54), rel=1e-12)
    assert r.valores["termino_bb_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-103 * (1.5 ** 53 - 0.5 ** 53), rel=1e-12)
    assert r.valores["termino_ba_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-101 * (1.5 ** 52 - 0.5 ** 52), rel=1e-12)
    assert r.valores["termino_az_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-99 * (1.5 ** 51 - 0.5 ** 51), rel=1e-12)
    assert r.valores["termino_ay_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-97 * (1.5 ** 50 - 0.5 ** 50), rel=1e-12)
    assert r.valores["termino_ax_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-95 * (1.5 ** 49 - 0.5 ** 49), rel=1e-12)
    assert r.valores["termino_aw_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-93 * (1.5 ** 48 - 0.5 ** 48), rel=1e-12)
    assert r.valores["termino_av_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-91 * (1.5 ** 47 - 0.5 ** 47), rel=1e-12)
    assert r.valores["termino_au_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-89 * (1.5 ** 46 - 0.5 ** 46), rel=1e-12)
    assert r.valores["termino_at_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-87 * (1.5 ** 45 - 0.5 ** 45), rel=1e-12)
    assert r.valores["termino_as_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-85 * (1.5 ** 44 - 0.5 ** 44), rel=1e-12)
    assert r.valores["termino_ar_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-83 * (1.5 ** 43 - 0.5 ** 43), rel=1e-12)
    assert r.valores["termino_aq_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-81 * (1.5 ** 42 - 0.5 ** 42), rel=1e-12)
    assert r.valores["termino_ap_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-79 * (1.5 ** 41 - 0.5 ** 41), rel=1e-12)
    assert r.valores["termino_ao_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-77 * (1.5 ** 40 - 0.5 ** 40), rel=1e-12)
    assert r.valores["termino_an_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-75 * (1.5 ** 39 - 0.5 ** 39), rel=1e-12)
    assert r.valores["termino_am_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-73 * (1.5 ** 38 - 0.5 ** 38), rel=1e-12)
    assert r.valores["termino_al_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-71 * (1.5 ** 37 - 0.5 ** 37), rel=1e-12)
    assert r.valores["termino_ak_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-69 * (1.5 ** 36 - 0.5 ** 36), rel=1e-12)
    assert r.valores["termino_aj_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-67 * (1.5 ** 35 - 0.5 ** 35), rel=1e-12)
    assert r.valores["termino_ai_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-65 * (1.5 ** 34 - 0.5 ** 34), rel=1e-12)
    assert r.valores["termino_ah_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-63 * (1.5 ** 33 - 0.5 ** 33), rel=1e-12)
    assert r.valores["termino_ag_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-61 * (1.5 ** 32 - 0.5 ** 32), rel=1e-12)
    assert r.valores["termino_af_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-59 * (1.5 ** 31 - 0.5 ** 31), rel=1e-12)
    assert r.valores["termino_ae_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-57 * (1.5 ** 30 - 0.5 ** 30), rel=1e-12)
    assert r.valores["termino_ad_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-55 * (1.5 ** 29 - 0.5 ** 29), rel=1e-12)
    assert r.valores["termino_ac_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-53 * (1.5 ** 28 - 0.5 ** 28), rel=1e-12)
    assert r.valores["termino_ab_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-51 * (1.5 ** 27 - 0.5 ** 27), rel=1e-12)
    assert r.valores["termino_aa_e_vib_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-49 * (1.5 ** 26 - 0.5 ** 26), rel=1e-12)
    assert r.valores["termino_AI_e_J"] == pytest.approx(-_cte("h") * 5e-25 * 134217728.0, rel=1e-12)
    assert r.valores["termino_BS_e_J"] == pytest.approx(-_cte("h") * 5e-61 * 9223372036854775808.0, rel=1e-12)
    assert r.valores["termino_BR_e_J"] == pytest.approx(-_cte("h") * 5e-60 * 4611686018427387904.0, rel=1e-12)
    assert r.valores["termino_BQ_e_J"] == pytest.approx(-_cte("h") * 5e-59 * 2305843009213693952.0, rel=1e-12)
    assert r.valores["termino_BP_e_J"] == pytest.approx(-_cte("h") * 5e-58 * 1152921504606846976.0, rel=1e-12)
    assert r.valores["termino_BO_e_J"] == pytest.approx(-_cte("h") * 5e-57 * 576460752303423488.0, rel=1e-12)
    assert r.valores["termino_BN_e_J"] == pytest.approx(-_cte("h") * 5e-56 * 288230376151711744.0, rel=1e-12)
    assert r.valores["termino_BM_e_J"] == pytest.approx(-_cte("h") * 5e-55 * 144115188075855872.0, rel=1e-12)
    assert r.valores["termino_BL_e_J"] == pytest.approx(-_cte("h") * 5e-54 * 72057594037927936.0, rel=1e-12)
    assert r.valores["termino_BK_e_J"] == pytest.approx(-_cte("h") * 5e-53 * 36028797018963968.0, rel=1e-12)
    assert r.valores["termino_BJ_e_J"] == pytest.approx(-_cte("h") * 5e-52 * 18014398509481984.0, rel=1e-12)
    assert r.valores["termino_BI_e_J"] == pytest.approx(-_cte("h") * 5e-51 * 9007199254740992.0, rel=1e-12)
    assert r.valores["termino_BH_e_J"] == pytest.approx(-_cte("h") * 5e-50 * 4503599627370496.0, rel=1e-12)
    assert r.valores["termino_BG_e_J"] == pytest.approx(-_cte("h") * 5e-49 * 2251799813685248.0, rel=1e-12)
    assert r.valores["termino_BF_e_J"] == pytest.approx(-_cte("h") * 5e-48 * 1125899906842624.0, rel=1e-12)
    assert r.valores["termino_BE_e_J"] == pytest.approx(-_cte("h") * 5e-47 * 562949953421312.0, rel=1e-12)
    assert r.valores["termino_BD_e_J"] == pytest.approx(-_cte("h") * 5e-46 * 281474976710656.0, rel=1e-12)
    assert r.valores["termino_BC_e_J"] == pytest.approx(-_cte("h") * 5e-45 * 140737488355328.0, rel=1e-12)
    assert r.valores["termino_BB_e_J"] == pytest.approx(-_cte("h") * 5e-44 * 70368744177664.0, rel=1e-12)
    assert r.valores["termino_BA_e_J"] == pytest.approx(-_cte("h") * 5e-43 * 35184372088832.0, rel=1e-12)
    assert r.valores["termino_AZ_e_J"] == pytest.approx(-_cte("h") * 5e-42 * 17592186044416.0, rel=1e-12)
    assert r.valores["termino_AY_e_J"] == pytest.approx(-_cte("h") * 5e-41 * 8796093022208.0, rel=1e-12)
    assert r.valores["termino_AX_e_J"] == pytest.approx(-_cte("h") * 5e-40 * 4398046511104.0, rel=1e-12)
    assert r.valores["termino_AW_e_J"] == pytest.approx(-_cte("h") * 5e-39 * 2199023255552.0, rel=1e-12)
    assert r.valores["termino_AV_e_J"] == pytest.approx(-_cte("h") * 5e-38 * 1099511627776.0, rel=1e-12)
    assert r.valores["termino_AU_e_J"] == pytest.approx(-_cte("h") * 5e-37 * 549755813888.0, rel=1e-12)
    assert r.valores["termino_AT_e_J"] == pytest.approx(-_cte("h") * 5e-36 * 274877906944.0, rel=1e-12)
    assert r.valores["termino_AS_e_J"] == pytest.approx(-_cte("h") * 5e-35 * 137438953472.0, rel=1e-12)
    assert r.valores["termino_AR_e_J"] == pytest.approx(-_cte("h") * 5e-34 * 68719476736.0, rel=1e-12)
    assert r.valores["termino_AQ_e_J"] == pytest.approx(-_cte("h") * 5e-33 * 34359738368.0, rel=1e-12)
    assert r.valores["termino_AP_e_J"] == pytest.approx(-_cte("h") * 5e-32 * 17179869184.0, rel=1e-12)
    assert r.valores["termino_AO_e_J"] == pytest.approx(-_cte("h") * 5e-31 * 8589934592.0, rel=1e-12)
    assert r.valores["termino_AN_e_J"] == pytest.approx(-_cte("h") * 5e-30 * 4294967296.0, rel=1e-12)
    assert r.valores["termino_AM_e_J"] == pytest.approx(-_cte("h") * 5e-29 * 2147483648.0, rel=1e-12)
    assert r.valores["termino_AL_e_J"] == pytest.approx(-_cte("h") * 5e-28 * 1073741824.0, rel=1e-12)
    assert r.valores["termino_AK_e_J"] == pytest.approx(-_cte("h") * 5e-27 * 536870912.0, rel=1e-12)
    assert r.valores["termino_AJ_e_J"] == pytest.approx(-_cte("h") * 5e-26 * 268435456.0, rel=1e-12)
    assert r.valores["termino_AH_e_J"] == pytest.approx(-_cte("h") * 5e-24 * 67108864.0, rel=1e-12)
    assert r.valores["termino_z_e_vib25_J"] == pytest.approx(
        _cte("h") * 6e13 * 1e-47 * (1.5 ** 25 - 0.5 ** 25), rel=1e-12)
    # Con ble = BSE = 0 se reduce a la op. de sexagesimoprimer orden (misma entrada)
    base = {"frecuencia_vibracion_Hz": 6e13, "constante_anarmonicidad_xe": 0.005,
            "constante_y_e": -0.0002, "constante_z_e": 1e-05,
            "constante_f_e": 1e-07, "constante_g_e": 1e-09,
            "constante_h_e_vib": 1e-11, "constante_i_e": 1e-13,
            "constante_j_e": 1e-15, "constante_k_e": 1e-17,
            "constante_l_e": 1e-19, "constante_m_e_vib": 1e-21,
            "constante_n_e_vib": 1e-23, "constante_o_e_vib": 1e-25,
            "constante_p_e_vib": 1e-27, "constante_q_e_vib": 1e-29,
            "constante_r_e_vib": 1e-31, "constante_s_e_vib": 1e-33,
            "constante_t_e_vib": 1e-35, "constante_u_e_vib": 1e-37,
            "constante_v_e_vib": 1e-39, "constante_w_e_vib": 1e-41,
            "constante_x_e_vib": 1e-43, "constante_y_e_vib": 1e-45,
            "constante_z_e_vib25": 1e-47, "constante_aa_e_vib": 1e-49, "constante_ab_e_vib": 1e-51, "constante_ac_e_vib": 1e-53, "constante_ad_e_vib": 1e-55, "constante_ae_e_vib": 1e-57, "constante_af_e_vib": 1e-59, "constante_ag_e_vib": 1e-61, "constante_ah_e_vib": 1e-63, "constante_ai_e_vib": 1e-65, "constante_aj_e_vib": 1e-67, "constante_ak_e_vib": 1e-69, "constante_al_e_vib": 1e-71, "constante_am_e_vib": 1e-73, "constante_an_e_vib": 1e-75, "constante_ao_e_vib": 1e-77, "constante_ap_e_vib": 1e-79, "constante_aq_e_vib": 1e-81, "constante_ar_e_vib": 1e-83, "constante_as_e_vib": 1e-85, "constante_at_e_vib": 1e-87, "constante_au_e_vib": 1e-89, "constante_av_e_vib": 1e-91, "constante_aw_e_vib": 1e-93, "constante_ax_e_vib": 1e-95, "constante_ay_e_vib": 1e-97, "constante_az_e_vib": 1e-99, "constante_ba_e_vib": 1e-101, "constante_bb_e_vib": 1e-103, "constante_bc_e_vib": 1e-105, "constante_bd_e_vib": 1e-107, "constante_be_e_vib": 1e-109, "constante_bf_e_vib": 1e-111, "constante_bg_e_vib": 1e-113, "constante_bh_e_vib": 1e-115, "constante_bi_e_vib": 1e-117, "constante_bj_e_vib": 1e-119, "constante_bk_e_vib": 1e-121, "constante_bl_e_vib": 1e-123,
            "constante_rotacional_Hz": 3e9, "constante_acoplamiento_Hz": 3e7,
            "constante_distorsion_centrifuga_Hz": 3e4, "constante_H_e_Hz": 0.5,
            "constante_L_e_Hz": 0.05, "constante_M_e_Hz": 0.005,
            "constante_N_e_Hz": 0.0005, "constante_O_e_Hz": 5e-05,
            "constante_P_e_Hz": 5e-06, "constante_Q_e_Hz": 5e-07,
            "constante_R_e_Hz": 5e-08, "constante_S_e_Hz": 5e-09,
            "constante_T_e_Hz": 5e-10, "constante_U_e_Hz": 5e-11,
            "constante_V_e_Hz": 5e-12, "constante_W_e_Hz": 5e-13,
            "constante_X_e_Hz": 5e-14, "constante_Y_e_Hz": 5e-15,
            "constante_Z_e_Hz": 5e-16, "constante_AA_e_Hz": 5e-17,
            "constante_AB_e_Hz": 5e-18, "constante_AC_e_Hz": 5e-19,
            "constante_AD_e_Hz": 5e-20, "constante_AE_e_Hz": 5e-21,
            "constante_AF_e_Hz": 5e-22, "constante_AG_e_Hz": 5e-23, "constante_AH_e_Hz": 5e-24, "constante_AI_e_Hz": 5e-25, "constante_AJ_e_Hz": 5e-26, "constante_AK_e_Hz": 5e-27, "constante_AL_e_Hz": 5e-28, "constante_AM_e_Hz": 5e-29, "constante_AN_e_Hz": 5e-30, "constante_AO_e_Hz": 5e-31, "constante_AP_e_Hz": 5e-32, "constante_AQ_e_Hz": 5e-33, "constante_AR_e_Hz": 5e-34, "constante_AS_e_Hz": 5e-35, "constante_AT_e_Hz": 5e-36, "constante_AU_e_Hz": 5e-37, "constante_AV_e_Hz": 5e-38, "constante_AW_e_Hz": 5e-39, "constante_AX_e_Hz": 5e-40, "constante_AY_e_Hz": 5e-41, "constante_AZ_e_Hz": 5e-42, "constante_BA_e_Hz": 5e-43, "constante_BB_e_Hz": 5e-44, "constante_BC_e_Hz": 5e-45, "constante_BD_e_Hz": 5e-46, "constante_BE_e_Hz": 5e-47, "constante_BF_e_Hz": 5e-48, "constante_BG_e_Hz": 5e-49, "constante_BH_e_Hz": 5e-50, "constante_BI_e_Hz": 5e-51, "constante_BJ_e_Hz": 5e-52, "constante_BK_e_Hz": 5e-53, "constante_BL_e_Hz": 5e-54, "constante_BM_e_Hz": 5e-55, "constante_BN_e_Hz": 5e-56, "constante_BO_e_Hz": 5e-57, "constante_BP_e_Hz": 5e-58, "constante_BQ_e_Hz": 5e-59, "constante_BR_e_Hz": 5e-60, "constante_BS_e_Hz": 5e-61,
            "rama": "R", "v_inicial": 0, "J_inicial": 0}
    r_red = _calc("niveles_moleculares_sexagesimosegundos_orden",
                  {**base, "constante_bl_e_vib": 0.0, "constante_BS_e_Hz": 0.0})
    r_vc = _calc("niveles_moleculares_sexagesimoprimer_orden", base)
    assert r_red.valores["delta_E_J"] == pytest.approx(r_vc.valores["delta_E_J"], rel=1e-12)
    with pytest.raises(Exception):
        _calc("niveles_moleculares_sexagesimosegundos_orden", {**base, "constante_bl_e_vib": float("inf"),
                                                             "constante_BS_e_Hz": 5e-61})

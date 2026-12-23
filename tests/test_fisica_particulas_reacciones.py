# SPDX-License-Identifier: MIT
"""Tests de colisiones relativistas, umbral, cascadas y secciones eficaces. Origen: separados por dominio desde test_fisica_cierre_huecos.py el 2026-12-13."""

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


def test_umbral_cuatro_protones():
    r = _calc("umbral_produccion_relativista")
    assert r.ok
    mp = 1.67262192369e-27
    e_esperada_ev = 6.0 * mp * _cte("c") ** 2 / _cte("e")  # kinetica umbral = 6 mp c^2
    assert r.valores["E_umbral_cinetica_eV"] == pytest.approx(e_esperada_ev, rel=1e-9)
    assert r.valores["E_umbral_total_eV"] == pytest.approx(
        7.0 * mp * _cte("c") ** 2 / _cte("e"), rel=1e-9)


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


def test_reparto_arbitrario_decaimiento_en_reposo():
    import math as _math
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    u = 1e-27
    c = _cte("c")
    uc2 = u * c * c
    p_val = _math.sqrt(1.25) * u * c
    r = _calc("colision_relativista_multicuerpo_laboratorio", {
        "masas_iniciales_kg": [3e-27], "momentos_iniciales_kg_m_s": [[0.0, 0.0, 0.0]],
        "masas_finales_kg": [1e-27, 1e-27],
        "momentos_finales_kg_m_s": [[p_val, 0.0, 0.0], [-p_val, 0.0, 0.0]]})
    assert r.ok and r.sello.verdict == VERIFIED
    assert r.valores["sqrt_s_J"] == pytest.approx(3.0 * uc2, rel=1e-9)
    assert r.valores["Q_J"] == pytest.approx(uc2, rel=1e-9)
    assert r.valores["beta_cm"] == pytest.approx(0.0, abs=1e-12)
    assert r.valores["energia_cm_producto1_J"] == pytest.approx(1.5 * uc2, rel=1e-9)
    assert r.valores["fraccion_energia_cm_producto1"] == pytest.approx(0.5, abs=1e-12)
    assert r.valores["fraccion_energia_cm_producto2"] == pytest.approx(0.5, abs=1e-12)


def test_reparto_arbitrario_en_movimiento():
    import math as _math
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    u = 1e-27
    c = _cte("c")
    uc2 = u * c * c
    e_star = 1.5 * uc2
    p_star_c = _math.sqrt(e_star ** 2 - uc2 ** 2)
    beta = 0.6
    gamma = 1.25
    e1_lab = gamma * (e_star + beta * p_star_c)
    e2_lab = gamma * (e_star - beta * p_star_c)
    p1 = _math.sqrt(e1_lab ** 2 - uc2 ** 2) / c
    p2 = _math.sqrt(e2_lab ** 2 - uc2 ** 2) / c
    r = _calc("colision_relativista_multicuerpo_laboratorio", {
        "masas_iniciales_kg": [3e-27], "momentos_iniciales_kg_m_s": [[2.25 * u * c, 0.0, 0.0]],
        "masas_finales_kg": [1e-27, 1e-27],
        "momentos_finales_kg_m_s": [[p1, 0.0, 0.0], [-p2, 0.0, 0.0]]})
    assert r.ok
    assert r.valores["beta_cm"] == pytest.approx(0.6, abs=1e-12)
    assert r.valores["gamma_cm"] == pytest.approx(1.25, abs=1e-12)
    assert r.valores["sqrt_s_J"] == pytest.approx(3.0 * uc2, rel=1e-9)
    # Q_J es E_total(lab) - suma de masas finales en reposo = 3.75uc^2 - 2uc^2
    assert r.valores["Q_J"] == pytest.approx(1.75 * uc2, rel=1e-9)
    assert r.valores["energia_cm_producto1_J"] == pytest.approx(1.5 * uc2, rel=1e-9)
    assert r.valores["fraccion_energia_cm_producto2"] == pytest.approx(0.5, abs=1e-12)


def test_reparto_tres_cuerpos_no_colineal():
    import math as _math
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    u = 1e-27
    c = _cte("c")
    uc2 = u * c * c
    p1 = _math.sqrt(3.0) * u * c
    p2x = -p1 / 2.0
    p2y = _math.sqrt(0.5) * u * c
    r = _calc("colision_relativista_multicuerpo_laboratorio", {
        "masas_iniciales_kg": [5e-27], "momentos_iniciales_kg_m_s": [[0.0, 0.0, 0.0]],
        "masas_finales_kg": [1e-27, 1e-27, 1e-27],
        "momentos_finales_kg_m_s": [[p1, 0.0, 0.0], [p2x, p2y, 0.0], [p2x, -p2y, 0.0]]})
    assert r.ok
    assert r.valores["sqrt_s_J"] == pytest.approx(5.0 * uc2, rel=1e-9)
    assert r.valores["Q_J"] == pytest.approx(2.0 * uc2, rel=1e-9)
    assert r.valores["fraccion_energia_cm_producto1"] == pytest.approx(0.4, abs=1e-12)
    assert r.valores["fraccion_energia_cm_producto2"] == pytest.approx(0.3, abs=1e-12)
    assert r.valores["fraccion_energia_cm_producto3"] == pytest.approx(0.3, abs=1e-12)


def test_reparto_cierre_obligatorio_y_errores():
    import math as _math
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    u = 1e-27
    c = _cte("c")
    p_val = _math.sqrt(1.25) * u * c
    base = {"masas_iniciales_kg": [3e-27], "momentos_iniciales_kg_m_s": [[0.0, 0.0, 0.0]],
            "masas_finales_kg": [1e-27, 1e-27],
            "momentos_finales_kg_m_s": [[p_val, 0.0, 0.0], [-p_val, 0.0, 0.0]]}
    roto = dict(base)
    roto["momentos_finales_kg_m_s"] = [[1.01 * p_val, 0.0, 0.0], [-p_val, 0.0, 0.0]]
    with pytest.raises(Exception):
        _calc("colision_relativista_multicuerpo_laboratorio", roto)
    un_final = dict(base)
    un_final["masas_finales_kg"] = [1e-27]
    un_final["momentos_finales_kg_m_s"] = [[p_val, 0.0, 0.0]]
    with pytest.raises(Exception):
        _calc("colision_relativista_multicuerpo_laboratorio", un_final)
    masa_cero = dict(base)
    masa_cero["masas_finales_kg"] = [0.0, 1e-27]
    with pytest.raises(Exception):
        _calc("colision_relativista_multicuerpo_laboratorio", masa_cero)
    dos_d = dict(base)
    dos_d["momentos_finales_kg_m_s"] = [[p_val, 0.0], [-p_val, 0.0]]
    with pytest.raises(Exception):
        _calc("colision_relativista_multicuerpo_laboratorio", dos_d)
    longitudes = dict(base)
    longitudes["masas_finales_kg"] = [1e-27, 1e-27, 1e-27]
    with pytest.raises(Exception):
        _calc("colision_relativista_multicuerpo_laboratorio", longitudes)


def test_enlace_ame_casos_conocidos():
    # Esperados transcritos de la evaluacion AME2020 (columna de enlace
    # por nucleon del fichero): He-4 7.0739156, Fe-56 8.7903563 y
    # U-238 7.5701262 MeV; neutron e hidrogeno sin enlace.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    for a_nuc, z_nuc, b_por_a in [(4, 2, 7.0739156), (56, 26, 8.7903563), (238, 92, 7.5701262)]:
        r = _calc("energia_enlace_desde_ame", {"A": a_nuc, "Z": z_nuc})
        assert r.ok and r.sello.verdict == VERIFIED
        assert r.valores["energia_enlace_por_nucleon_MeV"] == pytest.approx(b_por_a, abs=0.001)
        assert r.valores["energia_enlace_MeV"] == pytest.approx(b_por_a * a_nuc, abs=a_nuc * 0.001)
    for a_nuc, z_nuc in [(1, 0), (1, 1)]:
        r = _calc("energia_enlace_desde_ame", {"A": a_nuc, "Z": z_nuc})
        assert r.ok
        assert r.valores["energia_enlace_MeV"] == pytest.approx(0.0, abs=1e-9)


def test_enlace_ame_toda_la_tabla():
    # Las 3558 entradas reproducen la columna de enlace por nucleon del
    # fichero AME2020 (tol. 1 keV/nucleon declarada en la op); el motor se
    # recorre ademas en una submuestra determinista por zancada.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    from academic_core.domain.circuits.physics import datos_nucleares as dn
    assert len(dn.NUCLEIDOS) == 3558
    for (a_nuc, z_nuc), (_exc, _inc, bind, _amu, _est) in dn.NUCLEIDOS.items():
        calc = dn.energia_enlace_keV(a_nuc, z_nuc) / a_nuc
        assert abs(calc - bind) <= 1.0, (a_nuc, z_nuc, calc, bind)
    claves = sorted(dn.NUCLEIDOS)
    for a_nuc, z_nuc in claves[::251]:
        r = _calc("energia_enlace_desde_ame", {"A": a_nuc, "Z": z_nuc})
        assert r.ok and r.sello.verdict == VERIFIED, (a_nuc, z_nuc)


def test_q_ame_desintegracion_alfa_238():
    # Q(alfa) del U-238: 4269.858 keV desde los excesos AME2020
    # transcritos (valor redondeado publicado: 4.270 MeV).
    from academic_core.domain.circuits.physics.constantes import valor as _cte
    r = _calc("valor_q_ame", {"iniciales": [[238, 92]], "finales": [[234, 90], [4, 2]]})
    assert r.ok
    assert r.valores["Q_MeV"] == pytest.approx(4.269858, abs=0.001)
    assert r.valores["Q_MeV"] == pytest.approx(4.270, abs=0.01)
    assert r.valores["suma_A_conservada"] == 238.0
    assert r.valores["suma_Z_conservada"] == 92.0
    assert r.valores["Q_J"] == pytest.approx(r.valores["Q_MeV"] * 1e6 * _cte("e"), rel=1e-12)


def test_ame_errores_cerrados():
    with pytest.raises(Exception):
        _calc("energia_enlace_desde_ame", {"A": 4, "Z": 5})
    with pytest.raises(Exception):
        _calc("energia_enlace_desde_ame", {"A": 0, "Z": 0})
    with pytest.raises(Exception):
        _calc("energia_enlace_desde_ame", {"A": 999, "Z": 92})
    with pytest.raises(Exception):
        _calc("valor_q_ame", {"iniciales": [[238, 92]], "finales": [[4, 2]]})
    with pytest.raises(Exception):
        _calc("valor_q_ame", {"iniciales": [[999, 92]], "finales": [[995, 90], [4, 2]]})


def test_secciones_235u_puntos_contraste():
    # Nodos transcritos de ENDF/B-VII.1 (NNDC SigmaCalc, material 92-U-235):
    # sigma_f(2 MeV)=1.286722 b, sigma_t(14 MeV)=5.83069 b,
    # sigma_f(14 MeV)=2.0799 b, sigma_gamma(1 MeV)=0.10816 b.
    from academic_core.domain.circuits.mathlab.verify import VERIFIED
    casos = [("fision", 2.0, 1.286722, 1e-4), ("total", 14.0, 5.83069, 0.01),
             ("fision", 14.0, 2.0799, 0.005), ("captura", 1.0, 0.10816, 0.001)]
    for reaccion, energia, esperado, tol in casos:
        r = _calc("secciones_eficaces_235u_evaluadas",
                  {"reaccion": reaccion, "energia_MeV": energia})
        assert r.ok and r.sello.verdict == "solo_numerico", (reaccion, energia)
        assert r.valores["seccion_barn"] == pytest.approx(esperado, abs=tol)
        assert r.valores["interpolado"] == 0.0


def test_secciones_235u_interpolacion_y_errores():
    from academic_core.domain.circuits.physics import datos_secciones as ds
    r = _calc("secciones_eficaces_235u_evaluadas",
              {"reaccion": "fision", "energia_MeV": 3.7})
    assert r.ok
    assert r.valores["interpolado"] == 1.0
    assert r.valores["seccion_barn"] == pytest.approx(ds.seccion_eficaz_235u("fision", 3.7), rel=1e-12)
    with pytest.raises(Exception):
        _calc("secciones_eficaces_235u_evaluadas", {"reaccion": "fision", "energia_MeV": 0.05})
    with pytest.raises(Exception):
        _calc("secciones_eficaces_235u_evaluadas", {"reaccion": "fision", "energia_MeV": 25.0})
    with pytest.raises(Exception):
        _calc("secciones_eficaces_235u_evaluadas", {"reaccion": "dispersion", "energia_MeV": 2.0})


def test_secciones_235u_integracion_motor_secciones():
    # La rejilla evaluada alimenta el motor de secciones (atenuacion en
    # blanco): a E=2 MeV (nodo) la sigma interpolada linealmente coincide
    # con el nodo evaluado; camino libre y probabilidad se recomputan.
    from academic_core.domain.circuits.physics import datos_secciones as ds
    energies, sigmas = ds.rejilla_235u("fision")
    densidad = 1e28
    r = _calc("secciones_eficaces_reaccion", {
        "energias_MeV": energies, "secciones_barn": sigmas,
        "energia_incidente_MeV": 2.0, "numero_densidad_m3": densidad,
        "grosor_blanco_m": 0.01, "masa_proyectil_kg": 1.67492749804e-27})
    assert r.ok
    sigma_nodo = ds.seccion_eficaz_235u("fision", 2.0)
    assert r.valores["seccion_eficaz_barn"] == pytest.approx(sigma_nodo, rel=1e-12)
    assert r.valores["camino_libre_medio_m"] == pytest.approx(1.0 / (densidad * sigma_nodo * 1e-28), rel=1e-12)
    assert 0.0 < r.valores["probabilidad_reaccion"] < 1.0


def test_dataset_secciones_integridad():
    from academic_core.domain.circuits.physics import datos_secciones as ds
    assert "ENDF/B-VII.1" in ds.PROCEDENCIA_TABLA["fuente"]
    assert len(ds.SIGMA_TOTAL_235U) == 175
    assert len(ds.SIGMA_FISION_235U) == 132
    assert len(ds.SIGMA_CAPTURA_235U) == 134
    for serie in (ds.SIGMA_TOTAL_235U, ds.SIGMA_FISION_235U, ds.SIGMA_CAPTURA_235U):
        energias = [e for e, _s in serie]
        assert energias == sorted(energias) and energias[0] >= 0.1
        assert all(s > 0.0 for _e, s in serie)

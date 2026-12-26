# SPDX-License-Identifier: MIT
"""Particulas relativistas y reacciones: colisiones, umbral de produccion, cascadas y secciones eficaces (PHYSICS_LAB). Origen: funciones separadas por dominio desde huecos_fisica.py el 2026-12-13."""

from __future__ import annotations

import math
import sys
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal
from academic_core.domain.circuits.physics import datos_nucleares as _ame
from academic_core.domain.circuits.physics import datos_secciones as _dsec
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req, veredicto_con_redondeo


def umbral_produccion_relativista(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía umbral de producción en blanco fijo (PHY-PAR-002).

    a + b(en reposo) → productos con masa total Σm_f suministrada.
    E_umbral,total = [(Σm_f c²)² − (m_a c²)² − (m_b c²)²] / (2 m_b c²).
    Segundo camino: invariante s en el umbral reconstruido desde E_umbral.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m_f = num(entrada, "masa_total_productos_kg")
    if min(m_a, m_b, m_f) <= 0 or m_f < m_a + m_b:
        raise error("BAD_INPUT", "masas > 0 y masa_total_productos ≥ m_proyectil + m_blanco requeridas")
    c2 = _cte("c") * _cte("c")
    ea2, eb2, ef2 = m_a * c2, m_b * c2, m_f * c2
    # factorizada: sin cancelación cuando Σm_f apenas supera m_a + m_b
    kin_umbral = c2 * max(0.0, m_f - m_a - m_b) * (m_f + m_a + m_b) / (2.0 * m_b)
    e_umbral = kin_umbral + ea2
    s_umbral = ea2 * ea2 + eb2 * eb2 + 2.0 * eb2 * e_umbral
    verificado = math.isclose(s_umbral, ef2 * ef2, rel_tol=1e-9)
    momento = math.sqrt(max(0.0, e_umbral * e_umbral - ea2 * ea2)) / _cte("c")
    traza.add(
        kind="metodo", rule="relatividad.umbral_produccion_blanco_fijo",
        label="Umbral relativista de producción (blanco fijo)",
        before=f"m_a={m_a:g} kg, m_b={m_b:g} kg, Σm_f={m_f:g} kg",
        after=f"E_umbral={e_umbral:.6g} J (cinética {kin_umbral:.6g} J)",
        why="Invariante s en el umbral igual a (Σm_f c²)²; segundo camino: s reconstruido desde E_umbral.",
    )
    return {
        "valores": {
            "E_umbral_total_J": e_umbral, "E_umbral_cinetica_J": kin_umbral,
            "E_umbral_total_eV": e_umbral / _cte("e"),
            "E_umbral_cinetica_eV": kin_umbral / _cte("e"),
            "momento_en_umbral_kg_m_s": momento,
        },
        "unidades": {
            "E_umbral_total_J": "J", "E_umbral_cinetica_J": "J",
            "E_umbral_total_eV": "eV", "E_umbral_cinetica_eV": "eV",
            "momento_en_umbral_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariante_s_en_umbral", f"s={s_umbral:.6e}, (Σmc²)²={ef2*ef2:.6e}"),
        "hipotesis": (
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("productos_en_reposo_relativo_en_umbral", "cumplida"),
            ("masa_total_productos_suministrada", "cumplida"),
        ),
    }


def colision_relativista_creacion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colisión relativista inelástica con creación másica (PHY-PAR-002).

    Blanco en reposo en el laboratorio; estado final declarado de DOS
    cuerpos con masas m1/m2 suministradas (m1+m2 puede superar m_a+m_b:
    la masa creada sale de la energía cinética). En el CM los productos
    salen espalda con espalda con momento p* fijado por el invariante s.
    Segundo camino: conservación de E/p totales y reconstrucción de s
    desde el estado final en el laboratorio.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m1 = num(entrada, "masa_producto1_kg")
    m2 = num(entrada, "masa_producto2_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    if min(m_a, m_b, m1, m2) <= 0 or e_a <= 0:
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb, e1m, e2m = m_a * c2, m_b * c2, m1 * c2, m2 * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser ≥ m_proyectil·c²")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    p_tot = p_a
    s_inv = e_tot * e_tot - (p_tot * c_luz) ** 2
    raiz_s = math.sqrt(s_inv)
    if raiz_s < e1m + e2m:
        raise error("BAD_INPUT", "bajo el umbral del canal: sqrt(s) < (m1+m2)c² (sin creación posible)")
    q_disponible = raiz_s - (e1m + e2m)
    e1_cm = (s_inv + e1m * e1m - e2m * e2m) / (2.0 * raiz_s)
    e2_cm = raiz_s - e1_cm
    p_cm = math.sqrt(max(0.0, e1_cm * e1_cm - e1m * e1m)) / c_luz
    beta_cm = p_tot * c_luz / e_tot
    gamma_cm = e_tot / math.sqrt(s_inv)
    # Impulso desde el CM al laboratorio (producto 1 sale en +x en el CM)
    e1_lab = gamma_cm * (e1_cm + beta_cm * p_cm * c_luz)
    p1_lab = gamma_cm * (p_cm + beta_cm * e1_cm / c_luz)
    e2_lab = gamma_cm * (e2_cm - beta_cm * p_cm * c_luz)
    p2_lab = gamma_cm * (-p_cm + beta_cm * e2_cm / c_luz)
    v1_lab = p1_lab * c2 / e1_lab if e1_lab > 0 else 0.0
    v2_lab = p2_lab * c2 / e2_lab if e2_lab > 0 else 0.0
    s_rec = (e1_lab + e2_lab) ** 2 - ((p1_lab + p2_lab) * c_luz) ** 2   # desde el estado final
    conservacion_e = abs((e1_lab + e2_lab) - e_tot) / e_tot
    conservacion_p = abs((p1_lab + p2_lab) - p_tot) * c_luz / e_tot
    verificado = (math.isclose(s_rec, s_inv, rel_tol=1e-9)
                  and conservacion_e <= 1e-9 and conservacion_p <= 1e-9)
    traza.add(
        kind="metodo", rule="relatividad.colision_inelastica_creacion",
        label="Colisión relativista con creación (dos cuerpos en el CM)",
        before=f"E_proyectil={e_a:.6g} J, m1+m2={(m1+m2):g} kg, Q_CM={q_disponible:.6g} J",
        after=f"p*={p_cm:.6g} kg·m/s, v1_lab={v1_lab:.6g} m/s, v2_lab={v2_lab:.6g} m/s",
        why="Cinematica invariante con estado final de dos cuerpos declarado; segundo camino: conservacion E/p y reconstruccion de s.",
    )
    return {
        "valores": {
            "energia_disponible_cm_J": q_disponible,
            "energia_producto1_cm_J": e1_cm,
            "energia_producto2_cm_J": e2_cm,
            "momento_cm_producto_kg_m_s": p_cm,
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "velocidad_producto1_lab_m_s": v1_lab,
            "velocidad_producto2_lab_m_s": v2_lab,
        },
        "unidades": {
            "energia_disponible_cm_J": "J",
            "energia_producto1_cm_J": "J",
            "energia_producto2_cm_J": "J",
            "momento_cm_producto_kg_m_s": "kg m/s",
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "velocidad_producto1_lab_m_s": "m/s",
            "velocidad_producto2_lab_m_s": "m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_p_creacion", f"resE={conservacion_e:.3e}, resP={conservacion_p:.3e}"),
        "hipotesis": (
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("estado_final_dos_cuerpos_declarado", "asumida"),
            ("masas_de_productos_suministradas", "cumplida"),
        ),
    }


def secciones_eficaces_reaccion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sección eficaz nuclear desde datos suministrados (PHY-NUC-001).

    Desc: par (E_i, σ_i) en MeV/barn y energía incidente dentro del rango;
    interpolación lineal declarada entre nodos (sin extrapolación). Con la
    densidad numérica del blanco: camino libre medio 1/(nσ), probabilidad
    de reacción en el grosor 1−exp(−d/λ) y tasa por partícula n·σ·v con
    v relativista desde la energía cinética y la masa del proyectil.
    Segundo camino: σ por pesos de Lagrange de dos puntos (álgebra distinta).
    """
    energias_raw = req(entrada, "energias_MeV")
    secciones_raw = req(entrada, "secciones_barn")
    e_inc = num(entrada, "energia_incidente_MeV")
    densidad = num(entrada, "numero_densidad_m3")
    grosor = num(entrada, "grosor_blanco_m")
    m_proy = num(entrada, "masa_proyectil_kg")
    if not isinstance(energias_raw, (list, tuple)) or not isinstance(secciones_raw, (list, tuple)) \
            or len(energias_raw) != len(secciones_raw) or len(energias_raw) < 2:
        raise error("BAD_INPUT", "energias_MeV y secciones_barn deben ser listas de igual longitud ≥ 2")
    try:
        energias = [float(v) for v in energias_raw]
        secciones = [float(v) for v in secciones_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "energías y secciones deben ser numéricas") from None
    if any(energias[i] >= energias[i + 1] for i in range(len(energias) - 1)) \
            or any(s < 0 for s in secciones) or e_inc < energias[0] or e_inc > energias[-1] \
            or min(densidad, grosor, m_proy) <= 0 or e_inc <= 0:
        raise error("BAD_INPUT", "energías estrictamente crecientes, σ ≥ 0, E incidente dentro del rango y densidad/grosor/masa > 0 requeridos")
    barn_m2 = 1.0e-28
    idx = next(i for i in range(len(energias) - 1) if energias[i] <= e_inc <= energias[i + 1])
    e1, e2 = energias[idx], energias[idx + 1]
    s1, s2 = secciones[idx], secciones[idx + 1]
    sigma_barn = s1 + (s2 - s1) * (e_inc - e1) / (e2 - e1)
    # Segundo camino: pesos de Lagrange (forma algebraica distinta)
    sigma_alt = s1 * (e_inc - e2) / (e1 - e2) + s2 * (e_inc - e1) / (e2 - e1)
    verificado = math.isclose(sigma_barn, sigma_alt, rel_tol=1e-9, abs_tol=1e-300)
    sigma_m2 = sigma_barn * barn_m2
    if sigma_m2 <= 0:
        raise error("BAD_INPUT", "sección eficaz interpolada nula: probabilidad no definida")
    camino_libre = 1.0 / (densidad * sigma_m2)
    probabilidad = 1.0 - math.exp(-grosor / camino_libre)
    e_kin_j = e_inc * 1e6 * _cte("e")
    e_tot = e_kin_j + m_proy * _cte("c") ** 2
    velocidad = _cte("c") * math.sqrt(max(0.0, 1.0 - (m_proy * _cte("c") ** 2 / e_tot) ** 2))
    tasa = densidad * sigma_m2 * velocidad
    traza.add(
        kind="metodo", rule="nuclear.seccion_eficaz_datos",
        label="Sección eficaz interpolada y atenuación en blanco",
        before=f"E={e_inc:g} MeV entre {e1:g} y {e2:g} MeV, n={densidad:g} m^-3",
        after=f"σ={sigma_barn:.6g} barn, λ={camino_libre:.6g} m, P={probabilidad:.6g}",
        why="Interpolacion lineal declarada entre nodos suministrados; segundo camino: pesos de Lagrange.",
    )
    return {
        "valores": {
            "seccion_eficaz_barn": sigma_barn,
            "seccion_eficaz_m2": sigma_m2,
            "camino_libre_medio_m": camino_libre,
            "probabilidad_reaccion": probabilidad,
            "tasa_reaccion_por_particula_1_s": tasa,
            "velocidad_proyectil_m_s": velocidad,
        },
        "unidades": {
            "seccion_eficaz_barn": "barn",
            "seccion_eficaz_m2": "m^2",
            "camino_libre_medio_m": "m",
            "probabilidad_reaccion": "1",
            "tasa_reaccion_por_particula_1_s": "1/s",
            "velocidad_proyectil_m_s": "m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "lagrange_dos_puntos", f"lineal={sigma_barn:.6g}, lagrange={sigma_alt:.6g} barn"),
        "hipotesis": (
            ("interp_lineal_sin_extrapolacion", "cumplida"),
            ("blanco_homogeneo_delgado", "asumida"),
            ("datos_suministrados_no_tabla_inventada", "cumplida"),
        ),
    }


def colision_relativista_multicuerpo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Estado final de varios cuerpos en el CM (PHY-PAR-002).

    Entradas: masas del proyectil/blanco, energía total de laboratorio del
    proyectil, masas de los productos y sus momentos en el centro de
    masas (listas de igual longitud). El estado debe cerrar en el CM:
    Σp* = 0 y ΣE* = √s (si no, `BAD_INPUT`: no se inventa el reparto).
    Cada producto se transforma al laboratorio por el boost de Lorentz a
    lo largo de x. Segundo camino: conservación de E/p totales en el
    laboratorio frente a la entrada, e invariante s reconstruido.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    masas_raw = req(entrada, "masas_productos_kg")
    momentos_raw = req(entrada, "momentos_cm_kg_m_s")
    if not isinstance(masas_raw, (list, tuple)) or not isinstance(momentos_raw, (list, tuple)) \
            or len(masas_raw) != len(momentos_raw) or len(masas_raw) < 2:
        raise error("BAD_INPUT", "masas_productos_kg y momentos_cm_kg_m_s deben ser listas de igual longitud ≥ 2")
    try:
        masas = [float(v) for v in masas_raw]
        momentos = [(float(v[0]), float(v[1]), float(v[2])) for v in momentos_raw]
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "masas y momentos [px,py,pz] deben ser numéricos") from None
    if min(m_a, m_b) <= 0 or e_a <= 0 or any(m <= 0 for m in masas):
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb = m_a * c2, m_b * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser ≥ m_proyectil·c²")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    s_inv = ea * ea + eb * eb + 2.0 * e_a * eb  # exacta: sin restar E² − p²c²
    raiz_s = math.sqrt(s_inv)
    suma_px = sum(p[0] for p in momentos)
    suma_py = sum(p[1] for p in momentos)
    suma_pz = sum(p[2] for p in momentos)
    escala_p = max([abs(pa) for p in momentos for pa in p] + [p_a, 1e-300])
    if math.sqrt(suma_px ** 2 + suma_py ** 2 + suma_pz ** 2) > 1e-9 * escala_p:
        raise error("BAD_INPUT", "los momentos CM suministrados no suman cero: no forman el centro de masas")
    energias_cm = [math.sqrt((px * px + py * py + pz * pz) * c2 + (m * c2) ** 2)
                   for (px, py, pz), m in zip(momentos, masas)]
    if not math.isclose(sum(energias_cm), raiz_s, rel_tol=1e-9):
        raise error("BAD_INPUT", "ΣE* de los productos no iguala √s: estado final incompatible con la entrada")
    beta_cm = p_a * c_luz / e_tot
    gamma_cm = e_tot / math.sqrt(s_inv)
    energias_lab = [gamma_cm * (e_star + beta_cm * px * c_luz)
                    for (px, _py, _pz), e_star in zip(momentos, energias_cm)]
    suma_e_lab = sum(energias_lab)
    suma_px_lab = sum(gamma_cm * (px + beta_cm * e_star / c_luz)
                      for (px, _py, _pz), e_star in zip(momentos, energias_cm))
    s_rec = e_tot * e_tot - (p_a * c_luz) ** 2
    verificado = (math.isclose(suma_e_lab, e_tot, rel_tol=1e-9)
                  and math.isclose(suma_px_lab, p_a, rel_tol=1e-9, abs_tol=1e-12 * escala_p)
                  and math.isclose(s_rec, s_inv, rel_tol=1e-9))
    traza.add(
        kind="metodo", rule="relatividad.multicuerpo_cm",
        label="Estado final multicuerpo en el CM (momentos suministrados)",
        before=f"{len(masas)} productos, ΣE*=√s={raiz_s:.6g} J verificado",
        after=f"ΣE_lab={suma_e_lab:.6g} J (esperado {e_tot:.6g} J)",
        why="Boost de Lorentz del estado CM cerrado; segundo camino: conservacion E/p en laboratorio e invariante s.",
    )
    return {
        "valores": {
            "numero_productos": float(len(masas)),
            "sqrt_s_J": raiz_s,
            "energia_total_lab_J": e_tot,
            "energia_producto1_lab_J": energias_lab[0],
            "suma_energias_lab_J": suma_e_lab,
            "momento_x_total_lab_kg_m_s": suma_px_lab,
        },
        "unidades": {
            "numero_productos": "1",
            "sqrt_s_J": "J",
            "energia_total_lab_J": "J",
            "energia_producto1_lab_J": "J",
            "suma_energias_lab_J": "J",
            "momento_x_total_lab_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_multicuerpo", f"ΣE_lab={suma_e_lab:.6g} J, Σpx_lab={suma_px_lab:.6g} kg·m/s"),
        "hipotesis": (
            ("estado_final_cm_cerrado_suministrado", "cumplida"),
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("reparto_de_momentos_no_calculado", "asumida"),
        ),
    }


def colision_relativista_dinamica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colision relativista elastica dinamica: reparto desde el angulo CM (PHY-PAR-001).

    Blanco en reposo en el laboratorio y proyectil a lo largo de +x, como
    en colision_relativista_creacion/multicuerpo, pero el estado final
    no se suministra: la interaccion se declara por el angulo de
    scattering en el centro de masas `angulo_cm_rad` del proyectil
    (plano de scattering x-z declarado, azimut 0). En el CM ambos
    cuerpos conservan sus energias (elastico: mismas masas) y el modulo
    p* sale del invariante s; el reparto final en laboratorio se obtiene
    por el boost de Lorentz a lo largo de x.
    Segundo camino: conservacion de E/p totales en el laboratorio y
    reconstruccion de s desde el estado final en el laboratorio.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    theta = num(entrada, "angulo_cm_rad")
    if min(m_a, m_b) <= 0 or e_a <= 0:
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    if not (0.0 <= theta <= math.pi):
        raise error("BAD_INPUT", "angulo_cm_rad debe estar en [0, pi] (plano de scattering x-z declarado)")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb = m_a * c2, m_b * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser >= m_proyectil*c^2")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    s_inv = ea * ea + eb * eb + 2.0 * e_a * eb  # exacta: sin restar E² − p²c²
    raiz_s = math.sqrt(s_inv)
    e1_cm = (s_inv + ea * ea - eb * eb) / (2.0 * raiz_s)
    e2_cm = raiz_s - e1_cm
    p_cm = math.sqrt(max(0.0, e1_cm * e1_cm - ea * ea)) / c_luz
    beta_cm = p_a * c_luz / e_tot
    gamma_cm = e_tot / math.sqrt(s_inv)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    p1x_cm, p1z_cm = p_cm * cos_t, p_cm * sin_t
    p2x_cm, p2z_cm = -p1x_cm, -p1z_cm
    e1_lab = gamma_cm * (e1_cm + beta_cm * p1x_cm * c_luz)
    p1x_lab = gamma_cm * (p1x_cm + beta_cm * e1_cm / c_luz)
    p1z_lab = p1z_cm
    e2_lab = gamma_cm * (e2_cm + beta_cm * p2x_cm * c_luz)
    p2x_lab = gamma_cm * (p2x_cm + beta_cm * e2_cm / c_luz)
    p2z_lab = p2z_cm
    suma_e = e1_lab + e2_lab
    suma_px = p1x_lab + p2x_lab
    suma_pz = p1z_lab + p2z_lab
    s_final = suma_e * suma_e - c2 * (suma_px * suma_px + suma_pz * suma_pz)
    verificado = (math.isclose(suma_e, e_tot, rel_tol=1e-9)
                  and abs(suma_px - p_a) <= 1e-9 * max(p_a, p_cm)
                  and abs(suma_pz) <= 1e-9 * max(p_a, p_cm)
                  and math.isclose(s_final, s_inv, rel_tol=1e-9))
    traza.add(
        kind="metodo", rule="relatividad.colision_elastica_dinamica",
        label="Colision elastica dinamica (reparto desde el angulo CM)",
        before=f"E_proyectil={e_a:.6g} J, angulo_CM={theta:.6g} rad",
        after=f"p*={p_cm:.6g} kg·m/s, E1_lab={e1_lab:.6g} J, E2_lab={e2_lab:.6g} J",
        why="Reparto elastico calculado desde el angulo de scattering en el CM y el boost al laboratorio; segundo camino: conservacion E/p y reconstruccion de s desde el estado final.",
    )
    return {
        "valores": {
            "momento_cm_magnitud_kg_m_s": p_cm,
            "sqrt_s_J": raiz_s,
            "angulo_cm_rad": theta,
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "momento_producto1_x_kg_m_s": p1x_lab,
            "momento_producto1_y_kg_m_s": 0.0,
            "momento_producto1_z_kg_m_s": p1z_lab,
            "momento_producto2_x_kg_m_s": p2x_lab,
            "momento_producto2_y_kg_m_s": 0.0,
            "momento_producto2_z_kg_m_s": p2z_lab,
        },
        "unidades": {
            "momento_cm_magnitud_kg_m_s": "kg m/s",
            "sqrt_s_J": "J",
            "angulo_cm_rad": "rad",
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "momento_producto1_x_kg_m_s": "kg m/s",
            "momento_producto1_y_kg_m_s": "kg m/s",
            "momento_producto1_z_kg_m_s": "kg m/s",
            "momento_producto2_x_kg_m_s": "kg m/s",
            "momento_producto2_y_kg_m_s": "kg m/s",
            "momento_producto2_z_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else (veredicto_con_redondeo(s_final, s_inv, e_tot ** 2) if math.isclose(suma_e, e_tot, rel_tol=1e-12)
                      and abs(suma_px - p_a) <= 1e-12 * max(p_a, p_cm) and abs(suma_pz) <= 1e-12 * max(p_a, p_cm) else DISCREPANT), "conservacion_e_p_s_dinamica", f"sumaE={suma_e:.6g} J, sumaPx={suma_px:.6g} kg·m/s"),
        "hipotesis": (
            ("choque_elastico_dos_cuerpos", "asumida"),
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("plano_scattering_xz_declarado", "asumida"),
            ("angulo_cm_suministrado", "cumplida"),
        ),
    }


def colision_relativista_dinamica_inelastica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colision relativista inelastica dinamica de dos cuerpos (PHY-PAR-002).

    Generaliza colision_relativista_dinamica (elastica) a productos de
    masas suministradas m1/m2, que pueden diferir de las iniciales
    (creacion o aniquilacion de masa en el canal de dos cuerpos): blanco
    en reposo, proyectil a lo largo de +x y angulo de scattering en el
    CM del producto 1 suministrados (plano x-z declarado). En el CM,
    E1* sale del invariante s y p* de E1*; el reparto final en
    laboratorio se obtiene rotando al angulo dado y aplicando el boost.
    Umbral obligatorio: sqrt(s) >= (m1+m2)c^2. Con m1/m2 iguales a las
    iniciales se reduce a la dinamica elastica; hacia adelante
    (angulo 0) las energias de laboratorio coinciden con las de
    colision_relativista_creacion.
    Segundo camino: conservacion de E/p totales en el laboratorio y
    reconstruccion de s desde el estado final en el laboratorio.
    """
    m_a = num(entrada, "masa_proyectil_kg")
    m_b = num(entrada, "masa_blanco_kg")
    m1 = num(entrada, "masa_producto1_kg")
    m2 = num(entrada, "masa_producto2_kg")
    e_a = num(entrada, "energia_proyectil_total_J")
    theta = num(entrada, "angulo_cm_rad")
    if min(m_a, m_b, m1, m2) <= 0 or e_a <= 0:
        raise error("BAD_INPUT", "masas > 0 y energia_proyectil_total_J > 0 requeridas")
    if not (0.0 <= theta <= math.pi):
        raise error("BAD_INPUT", "angulo_cm_rad debe estar en [0, pi] (plano de scattering x-z declarado)")
    c_luz = _cte("c")
    c2 = c_luz * c_luz
    ea, eb, e1m, e2m = m_a * c2, m_b * c2, m1 * c2, m2 * c2
    if e_a < ea:
        raise error("BAD_INPUT", "energia_proyectil_total_J debe ser >= m_proyectil*c^2")
    p_a = math.sqrt(max(0.0, e_a * e_a - ea * ea)) / c_luz
    e_tot = e_a + eb
    s_inv = ea * ea + eb * eb + 2.0 * e_a * eb  # exacta: sin restar E² − p²c²
    raiz_s = math.sqrt(s_inv)
    if raiz_s < e1m + e2m:
        raise error("BAD_INPUT", "bajo el umbral del canal: sqrt(s) < (m1+m2)c^2 (sin creacion posible)")
    e1_cm = (s_inv + e1m * e1m - e2m * e2m) / (2.0 * raiz_s)
    e2_cm = raiz_s - e1_cm
    p_cm = math.sqrt(max(0.0, e1_cm * e1_cm - e1m * e1m)) / c_luz
    beta_cm = p_a * c_luz / e_tot
    gamma_cm = e_tot / math.sqrt(s_inv)
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    p1x_cm, p1z_cm = p_cm * cos_t, p_cm * sin_t
    p2x_cm, p2z_cm = -p1x_cm, -p1z_cm
    e1_lab = gamma_cm * (e1_cm + beta_cm * p1x_cm * c_luz)
    p1x_lab = gamma_cm * (p1x_cm + beta_cm * e1_cm / c_luz)
    p1z_lab = p1z_cm
    e2_lab = gamma_cm * (e2_cm + beta_cm * p2x_cm * c_luz)
    p2x_lab = gamma_cm * (p2x_cm + beta_cm * e2_cm / c_luz)
    p2z_lab = p2z_cm
    suma_e = e1_lab + e2_lab
    suma_px = p1x_lab + p2x_lab
    suma_pz = p1z_lab + p2z_lab
    s_final = suma_e * suma_e - c2 * (suma_px * suma_px + suma_pz * suma_pz)
    verificado = (math.isclose(suma_e, e_tot, rel_tol=1e-9)
                  and abs(suma_px - p_a) <= 1e-9 * max(p_a, p_cm)
                  and abs(suma_pz) <= 1e-9 * max(p_a, p_cm)
                  and math.isclose(s_final, s_inv, rel_tol=1e-9))
    traza.add(
        kind="metodo", rule="relatividad.colision_inelastica_dinamica",
        label="Colision inelastica dinamica (reparto desde masas finales y angulo CM)",
        before=f"E_proyectil={e_a:.6g} J, m1+m2={(m1 + m2):g} kg, angulo_CM={theta:.6g} rad",
        after=f"p*={p_cm:.6g} kg·m/s, E1_lab={e1_lab:.6g} J, E2_lab={e2_lab:.6g} J",
        why="Reparto inelastico calculado desde las masas finales y el angulo de scattering en el CM con boost al laboratorio; segundo camino: conservacion E/p y reconstruccion de s.",
    )
    return {
        "valores": {
            "energia_disponible_cm_J": raiz_s - (e1m + e2m),
            "momento_cm_magnitud_kg_m_s": p_cm,
            "sqrt_s_J": raiz_s,
            "angulo_cm_rad": theta,
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "momento_producto1_x_kg_m_s": p1x_lab,
            "momento_producto1_y_kg_m_s": 0.0,
            "momento_producto1_z_kg_m_s": p1z_lab,
            "momento_producto2_x_kg_m_s": p2x_lab,
            "momento_producto2_y_kg_m_s": 0.0,
            "momento_producto2_z_kg_m_s": p2z_lab,
        },
        "unidades": {
            "energia_disponible_cm_J": "J",
            "momento_cm_magnitud_kg_m_s": "kg m/s",
            "sqrt_s_J": "J",
            "angulo_cm_rad": "rad",
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "momento_producto1_x_kg_m_s": "kg m/s",
            "momento_producto1_y_kg_m_s": "kg m/s",
            "momento_producto1_z_kg_m_s": "kg m/s",
            "momento_producto2_x_kg_m_s": "kg m/s",
            "momento_producto2_y_kg_m_s": "kg m/s",
            "momento_producto2_z_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else (veredicto_con_redondeo(s_final, s_inv, e_tot ** 2) if math.isclose(suma_e, e_tot, rel_tol=1e-12)
                      and abs(suma_px - p_a) <= 1e-12 * max(p_a, p_cm) and abs(suma_pz) <= 1e-12 * max(p_a, p_cm) else DISCREPANT), "conservacion_e_p_s_inelastica", f"sumaE={suma_e:.6g} J, sumaPx={suma_px:.6g} kg·m/s"),
        "hipotesis": (
            ("canal_dos_cuerpos_masas_finales_suministradas", "asumida"),
            ("blanco_en_reposo_en_el_laboratorio", "cumplida"),
            ("plano_scattering_xz_declarado", "asumida"),
            ("angulo_cm_suministrado", "cumplida"),
        ),
    }


def _desintegracion_dos_cuerpos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Desintegración en dos cuerpos con la partícula madre en reposo; masas en MeV/c²."""
    masa = num(entrada, "masa_padre_MeV")
    m1, m2 = num(entrada, "masa_producto1_MeV"), num(entrada, "masa_producto2_MeV")
    if masa <= 0 or m1 < 0 or m2 < 0 or m1 + m2 >= masa:
        raise error("BAD_INPUT", "se requiere masa_padre > m1 + m2, con masas no negativas")
    momento = math.sqrt((masa**2 - (m1 + m2) ** 2) * (masa**2 - (m1 - m2) ** 2)) / (2.0 * masa)
    e1 = (masa**2 + m1**2 - m2**2) / (2.0 * masa)
    e2 = (masa**2 + m2**2 - m1**2) / (2.0 * masa)
    cierra = math.isclose(math.hypot(momento, m1) + math.hypot(momento, m2), masa, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="relatividad.desintegracion_dos_cuerpos",
        label="Desintegración en dos cuerpos en reposo",
        before=f"M={masa:g} MeV, m1={m1:g} MeV, m2={m2:g} MeV",
        after=f"Q={masa - m1 - m2:.4g} MeV, p={momento:.4g} MeV/c, T1={e1 - m1:.4g} MeV, T2={e2 - m2:.4g} MeV",
        why="Momentos iguales y opuestos; E1 + E2 = M c² con E² = (pc)² + (mc²)².",
    )
    return {
        "valores": {
            "Q_MeV": masa - m1 - m2,
            "momento_MeV_c": momento,
            "energia_cinetica_producto1_MeV": e1 - m1,
            "energia_cinetica_producto2_MeV": e2 - m2,
        },
        "unidades": {
            "Q_MeV": "MeV",
            "momento_MeV_c": "MeV/c",
            "energia_cinetica_producto1_MeV": "MeV",
            "energia_cinetica_producto2_MeV": "MeV",
        },
        "sello": Seal(VERIFIED if cierra else DISCREPANT, "conservacion_energia_dos_cuerpos",
                      "E1 + E2 reconstruidas desde el momento"),
        "hipotesis": (("particula_madre_en_reposo", "asumida"),),
    }


def decaimiento_cascada_tres_cuerpos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Reparto dinamico a tres cuerpos por cascada de decaimientos (PHY-PAR-002).

    Padre de masa m_P y momento de laboratorio suministrado que decae
    P -> producto1 + X (masa intermedia m_X) y X -> producto2 +
    producto3. En cada vertice, la direccion de emision en el reposo de
    la particula madre la fijan el angulo polar y el azimut suministrados
    en un frame determinista: eje z a lo largo del momento de laboratorio
    de la madre (boost hacia su reposo; si es nulo, el eje z), eje x la
    componente del eje cartesiano menos alineado con z, e_y = e_z x e_x.
    Cada vertice es un decaimiento de dos cuerpos (E*/p* desde la masa
    invariante de la madre, umbral obligatorio por vertice) seguido del
    boost al laboratorio; el segundo vertice usa el 4-momento de
    laboratorio de X del primero. Asi el reparto final de momentos se
    calcula desde la interaccion declarada (angulos por vertice), no se
    suministra ya repartido.
    Segundo camino: conservacion de E/p totales en laboratorio frente
    al padre, e invariantes (p1+X) = (m_P c^2)^2 y (p2+p3) = (m_X c^2)^2
    reconstruidos desde las salidas.
    """
    if entrada.get("masa_intermedia_kg") is None and entrada.get("masa_padre_MeV") is not None:
        return _desintegracion_dos_cuerpos(entrada, traza)
    m_padre = num(entrada, "masa_padre_kg")
    m1 = num(entrada, "masa_producto1_kg")
    m_x = num(entrada, "masa_intermedia_kg")
    m2 = num(entrada, "masa_producto2_kg")
    m3 = num(entrada, "masa_producto3_kg")
    theta1 = num(entrada, "angulo1_cm_rad")
    phi1 = num(entrada, "azimut1_rad")
    theta2 = num(entrada, "angulo2_cm_rad")
    phi2 = num(entrada, "azimut2_rad")
    crudo_p = req(entrada, "momento_padre_kg_m_s")
    try:
        p_padre = (float(crudo_p[0]), float(crudo_p[1]), float(crudo_p[2]))
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "momento_padre_kg_m_s debe ser [px, py, pz] numerico") from None
    if min(m_padre, m1, m_x, m2, m3) <= 0:
        raise error("BAD_INPUT", "todas las masas deben ser > 0")
    if not (0.0 <= theta1 <= math.pi) or not (0.0 <= theta2 <= math.pi):
        raise error("BAD_INPUT", "angulo1_cm_rad y angulo2_cm_rad deben estar en [0, pi]")
    if any(not math.isfinite(v) for v in p_padre):
        raise error("BAD_INPUT", "momento_padre_kg_m_s debe ser finito")
    c_luz = _cte("c")
    c2 = c_luz * c_luz

    def _norma(v) -> float:
        return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])

    def _unitario(v, defecto):
        n = _norma(v)
        if n == 0:
            return defecto
        return (v[0] / n, v[1] / n, v[2] / n)

    def _base(e_z):
        ejes = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)]
        a = min(ejes, key=lambda e: abs(e[0] * e_z[0] + e[1] * e_z[1] + e[2] * e_z[2]))
        proy = tuple(a[m] - (a[0] * e_z[0] + a[1] * e_z[1] + a[2] * e_z[2]) * e_z[m] for m in range(3))
        e_x = _unitario(proy, (1.0, 0.0, 0.0))
        e_y = (e_z[1] * e_x[2] - e_z[2] * e_x[1],
               e_z[2] * e_x[0] - e_z[0] * e_x[2],
               e_z[0] * e_x[1] - e_z[1] * e_x[0])
        return e_x, e_y, e_z

    def _direccion(theta: float, phi: float, eje_z_momento, defecto_z) -> tuple[float, float, float]:
        e_z = _unitario(eje_z_momento, defecto_z)
        e_x, e_y, _ = _base(e_z)
        st = math.sin(theta)
        return tuple(st * math.cos(phi) * e_x[m] + st * math.sin(phi) * e_y[m]
                     + math.cos(theta) * e_z[m] for m in range(3))

    def _boost(e_reposo: float, p_reposo, beta_vec, gamma: float):
        b2 = beta_vec[0] ** 2 + beta_vec[1] ** 2 + beta_vec[2] ** 2
        if b2 == 0:
            return e_reposo, p_reposo
        b = math.sqrt(b2)
        bhat = (beta_vec[0] / b, beta_vec[1] / b, beta_vec[2] / b)
        p_par = p_reposo[0] * bhat[0] + p_reposo[1] * bhat[1] + p_reposo[2] * bhat[2]
        e_lab = gamma * (e_reposo + b * p_par * c_luz)
        p_par_lab = gamma * (p_par + b * e_reposo / c_luz)
        p_lab = tuple(p_reposo[m] + (p_par_lab - p_par) * bhat[m] for m in range(3))
        return e_lab, p_lab

    def _dos_cuerpos(m_madre: float, m_a: float, m_b: float, vertice: str):
        e_madre = m_madre * c2
        ea, eb = m_a * c2, m_b * c2
        if e_madre < ea + eb:
            raise error("BAD_INPUT", f"bajo el umbral del vertice {vertice}: m_madre < m_a + m_b")
        ea_star = (e_madre * e_madre + ea * ea - eb * eb) / (2.0 * e_madre)
        eb_star = e_madre - ea_star
        p_star = math.sqrt(max(0.0, ea_star * ea_star - ea * ea)) / c_luz
        return ea_star, eb_star, p_star

    e_padre = math.sqrt((m_padre * c2) ** 2 + sum(p_padre[m] ** 2 for m in range(3)) * c2)
    beta_padre = tuple(p_padre[m] * c_luz / e_padre for m in range(3))
    gamma_padre = e_padre / (m_padre * c2)
    e1_star, ex_star, p1_star = _dos_cuerpos(m_padre, m1, m_x, "1 (P -> p1 + X)")
    dir1 = _direccion(theta1, phi1, p_padre, (0.0, 0.0, 1.0))
    p1_rest = tuple(p1_star * dir1[m] for m in range(3))
    px_rest = tuple(-p1_rest[m] for m in range(3))
    e1_lab, p1_lab = _boost(e1_star, p1_rest, beta_padre, gamma_padre)
    ex_lab, px_lab = _boost(ex_star, px_rest, beta_padre, gamma_padre)
    e2_star, e3_star, p2_star = _dos_cuerpos(m_x, m2, m3, "2 (X -> p2 + p3)")
    beta_x = tuple(px_lab[m] * c_luz / ex_lab for m in range(3))
    gamma_x = ex_lab / (m_x * c2)
    dir2 = _direccion(theta2, phi2, px_lab, (0.0, 0.0, 1.0))
    p2_rest = tuple(p2_star * dir2[m] for m in range(3))
    p3_rest = tuple(-p2_rest[m] for m in range(3))
    e2_lab, p2_lab = _boost(e2_star, p2_rest, beta_x, gamma_x)
    e3_lab, p3_lab = _boost(e3_star, p3_rest, beta_x, gamma_x)
    def _invariante(ea_: float, pa, eb_: float, pb) -> float:
        et = ea_ + eb_
        px = pa[0] + pb[0]
        py = pa[1] + pb[1]
        pz = pa[2] + pb[2]
        return et * et - c2 * (px * px + py * py + pz * pz)
    suma_e = e1_lab + e2_lab + e3_lab
    suma_p = tuple(p1_lab[m] + p2_lab[m] + p3_lab[m] for m in range(3))
    s_1x = _invariante(e1_lab, p1_lab, ex_lab, px_lab)
    s_23 = _invariante(e2_lab, p2_lab, e3_lab, p3_lab)
    escala_p = max(_norma(p_padre), p1_star, p2_star)
    verificado = (math.isclose(suma_e, e_padre, rel_tol=1e-9)
                  and all(abs(suma_p[m] - p_padre[m]) <= 1e-9 * escala_p
                          for m in range(3))
                  and math.isclose(s_1x, (m_padre * c2) ** 2, rel_tol=1e-9)
                  and math.isclose(s_23, (m_x * c2) ** 2, rel_tol=1e-9))
    traza.add(
        kind="metodo", rule="relatividad.decaimiento_cascada",
        label="Decaimiento en cascada a tres cuerpos (vertices de dos cuerpos)",
        before=f"P(m={m_padre:g} kg) -> p1 + X -> p2 + p3, angulos=({theta1:g},{phi1:g},{theta2:g},{phi2:g})",
        after=f"E1_lab={e1_lab:.6g} J, E2_lab={e2_lab:.6g} J, E3_lab={e3_lab:.6g} J",
        why="Cascada de decaimientos de dos cuerpos con boost encadenados; segundo camino: conservacion E/p totales e invariantes de los pares (p1+X) y (p2+p3).",
    )
    return {
        "valores": {
            "energia_producto1_lab_J": e1_lab,
            "energia_producto2_lab_J": e2_lab,
            "energia_producto3_lab_J": e3_lab,
            "momento_producto1_x_kg_m_s": p1_lab[0],
            "momento_producto1_y_kg_m_s": p1_lab[1],
            "momento_producto1_z_kg_m_s": p1_lab[2],
            "momento_producto2_x_kg_m_s": p2_lab[0],
            "momento_producto2_y_kg_m_s": p2_lab[1],
            "momento_producto2_z_kg_m_s": p2_lab[2],
            "momento_producto3_x_kg_m_s": p3_lab[0],
            "momento_producto3_y_kg_m_s": p3_lab[1],
            "momento_producto3_z_kg_m_s": p3_lab[2],
            "momento_intermedio_x_kg_m_s": px_lab[0],
            "momento_intermedio_y_kg_m_s": px_lab[1],
            "momento_intermedio_z_kg_m_s": px_lab[2],
            "energia_intermedia_lab_J": ex_lab,
            "invariante_p2p3_J2": s_23,
        },
        "unidades": {
            "energia_producto1_lab_J": "J",
            "energia_producto2_lab_J": "J",
            "energia_producto3_lab_J": "J",
            "momento_producto1_x_kg_m_s": "kg m/s",
            "momento_producto1_y_kg_m_s": "kg m/s",
            "momento_producto1_z_kg_m_s": "kg m/s",
            "momento_producto2_x_kg_m_s": "kg m/s",
            "momento_producto2_y_kg_m_s": "kg m/s",
            "momento_producto2_z_kg_m_s": "kg m/s",
            "momento_producto3_x_kg_m_s": "kg m/s",
            "momento_producto3_y_kg_m_s": "kg m/s",
            "momento_producto3_z_kg_m_s": "kg m/s",
            "momento_intermedio_x_kg_m_s": "kg m/s",
            "momento_intermedio_y_kg_m_s": "kg m/s",
            "momento_intermedio_z_kg_m_s": "kg m/s",
            "energia_intermedia_lab_J": "J",
            "invariante_p2p3_J2": "J^2",
        },
        "sello": Seal(VERIFIED if verificado else (NUMERIC_ONLY if math.isclose(suma_e, e_padre, rel_tol=1e-12)
                      and all(abs(suma_p[m] - p_padre[m]) <= 1e-9 * escala_p for m in range(3))
                      and abs(s_1x - (m_padre * c2) ** 2) <= 64 * sys.float_info.epsilon * suma_e ** 2
                      and abs(s_23 - (m_x * c2) ** 2) <= 64 * sys.float_info.epsilon * suma_e ** 2
                      else DISCREPANT), "conservacion_e_p_invariantes_cascada", f"sumaE={suma_e:.6g} J"),
        "hipotesis": (
            ("cascada_dos_vertices_dos_cuerpos", "cumplida"),
            ("angulos_por_vertice_suministrados", "cumplida"),
            ("frames_deterministas_declarados", "asumida"),
        ),
    }

def colision_relativista_multicuerpo_laboratorio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Reparto multicuerpo en marco arbitrario con cierre obligatorio (PHY-PAR-002).

    Entradas: masas y momentos tridimensionales de laboratorio de las
    particulas iniciales y finales (listas de igual longitud por estado;
    iniciales >= 1, finales >= 2). Las energias se derivan de la relacion
    de dispersion en capa E^2 = (pc)^2 + (mc^2)^2. El cierre del
    cuadrimomento total es obligatorio: si la suma final no iguala la
    inicial (tolerancia relativa 1e-9), BAD_INPUT (no se inventa el
    reparto). Salidas: invariante sqrt(s), Q, velocidad del centro de
    masas y energias/fracciones CM de cada particula final. Segundo
    camino: sqrt(s) reconstruido desde el estado final y suma de
    energias CM tras el boost (tol. relativa 1e-7). Generaliza a
    colision_relativista_multicuerpo, que exige blanco en reposo y
    momentos CM de entrada.
    """
    masas_i_raw = req(entrada, "masas_iniciales_kg")
    momentos_i_raw = req(entrada, "momentos_iniciales_kg_m_s")
    masas_f_raw = req(entrada, "masas_finales_kg")
    momentos_f_raw = req(entrada, "momentos_finales_kg_m_s")
    if not all(isinstance(v, (list, tuple)) for v in (masas_i_raw, momentos_i_raw, masas_f_raw, momentos_f_raw)) \
            or len(masas_i_raw) != len(momentos_i_raw) or len(masas_i_raw) < 1 \
            or len(masas_f_raw) != len(momentos_f_raw) or len(masas_f_raw) < 2:
        raise error("BAD_INPUT", "listas de igual longitud por estado requeridas (iniciales >= 1, finales >= 2)")
    try:
        masas_i = [float(v) for v in masas_i_raw]
        masas_f = [float(v) for v in masas_f_raw]
        momentos_i = [(float(v[0]), float(v[1]), float(v[2])) for v in momentos_i_raw]
        momentos_f = [(float(v[0]), float(v[1]), float(v[2])) for v in momentos_f_raw]
    except (TypeError, ValueError, IndexError):
        raise error("BAD_INPUT", "masas y momentos [px,py,pz] deben ser numericos") from None
    if any((not math.isfinite(m)) or m <= 0 for m in masas_i + masas_f) \
            or any(not math.isfinite(c) for p in momentos_i + momentos_f for c in p):
        raise error("BAD_INPUT", "masas > 0 finitas y momentos finitos requeridos")
    c_luz = _cte("c")
    c2 = c_luz * c_luz

    def _energia(masa: float, momento: tuple[float, float, float]) -> float:
        return math.sqrt((momento[0] ** 2 + momento[1] ** 2 + momento[2] ** 2) * c2 + (masa * c2) ** 2)

    energias_i = [_energia(m, p) for m, p in zip(masas_i, momentos_i)]
    energias_f = [_energia(m, p) for m, p in zip(masas_f, momentos_f)]
    e_tot = sum(energias_i)
    e_tot_f = sum(energias_f)
    p_tot = tuple(sum(p[k] for p in momentos_i) for k in range(3))
    p_tot_f = tuple(sum(p[k] for p in momentos_f) for k in range(3))
    escala_p = max(sum(math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2) for p in momentos_i),
                   sum(math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2) for p in momentos_f), 1e-300)
    res_e = abs(e_tot_f - e_tot) / max(e_tot, 1e-300)
    res_p = math.sqrt(sum((p_tot_f[k] - p_tot[k]) ** 2 for k in range(3))) / escala_p
    if res_e > 1e-9 or res_p > 1e-9:
        raise error("BAD_INPUT", f"el estado final no cierra el cuadrimomento total (residuo E rel={res_e:.3e}, residuo p rel={res_p:.3e} > 1e-9): no se inventa el reparto")
    s_ini = e_tot * e_tot - sum(c * c for c in p_tot) * c2
    if s_ini <= 0:
        raise error("BAD_INPUT", "cuadrimomento total no temporal: sqrt(s) no real con los datos suministrados")
    raiz_s = math.sqrt(s_ini)
    s_fin = e_tot_f * e_tot_f - sum(c * c for c in p_tot_f) * c2
    beta_vec = tuple(p_tot[k] * c_luz / e_tot for k in range(3))
    beta2 = sum(b * b for b in beta_vec)
    if beta2 >= 1.0:
        raise error("BAD_INPUT", "velocidad del centro de masas >= c: datos inconsistentes")
    gamma_cm = e_tot / raiz_s
    energias_cm_f = [gamma_cm * (e_i - sum(beta_vec[k] * p_i[k] * c_luz for k in range(3)))
                      for e_i, p_i in zip(energias_f, momentos_f)]
    suma_cm = sum(energias_cm_f)
    q_valor = e_tot - sum(m * c2 for m in masas_f)
    verificado = (math.isclose(suma_cm, raiz_s, rel_tol=1e-7)
                  and math.isclose(s_fin, s_ini, rel_tol=1e-7))
    traza.add(
        kind="metodo", rule="relatividad.multicuerpo_marco_arbitrario",
        label="Reparto multicuerpo en marco arbitrario (cierre verificado)",
        before=f"{len(masas_i)} iniciales, {len(masas_f)} finales en laboratorio",
        after=f"sqrt(s)={raiz_s:.6g} J, suma E*_finales={suma_cm:.6g} J, Q={q_valor:.6g} J",
        why="Cierre obligatorio del cuadrimomento total en laboratorio; segundo camino: invariante s desde el estado final y suma de energias CM tras el boost.",
    )
    valores: dict[str, Any] = {
        "numero_iniciales": float(len(masas_i)),
        "numero_finales": float(len(masas_f)),
        "energia_total_J": e_tot,
        "sqrt_s_J": raiz_s,
        "Q_J": q_valor,
        "beta_cm": math.sqrt(beta2),
        "beta_cm_x": beta_vec[0],
        "beta_cm_y": beta_vec[1],
        "beta_cm_z": beta_vec[2],
        "gamma_cm": gamma_cm,
        "residuo_cierre_E_rel": res_e,
        "residuo_cierre_p_rel": res_p,
    }
    unidades: dict[str, str] = {k: "1" for k in valores}
    unidades.update({"energia_total_J": "J", "sqrt_s_J": "J", "Q_J": "J"})
    for idx, e_cm in enumerate(energias_cm_f, start=1):
        valores[f"energia_cm_producto{idx}_J"] = e_cm
        valores[f"fraccion_energia_cm_producto{idx}"] = e_cm / raiz_s
        unidades[f"energia_cm_producto{idx}_J"] = "J"
        unidades[f"fraccion_energia_cm_producto{idx}"] = "1"
    return {
        "valores": valores,
        "unidades": unidades,
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariante_s_y_suma_cm", f"s_final/s_inicial={s_fin / s_ini:.12g}, suma_cm/raiz_s={suma_cm / raiz_s:.12g}"),
        "hipotesis": (
            ("momentos_finales_suministrados_no_predichos", "asumida"),
            ("cierre_cuadrimomento_obligatorio", "cumplida"),
            ("particulas_en_capa_masas_suministradas", "cumplida"),
        ),
    }


def _entero_ame(entrada: dict[str, Any], clave: str, minimo: int) -> int:
    crudo = req(entrada, clave)
    if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) \
            or int(crudo) != crudo or int(crudo) < minimo:
        raise error("BAD_INPUT", f"'{clave}' debe ser un entero >= {minimo}, llego {crudo!r}")
    return int(crudo)


def energia_enlace_desde_ame(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energia de enlace de un nucleido desde la evaluacion AME2020 (PHY-NUC-001).

    B(A,Z) = Z*D(1H) + N*D(n) - D(A,Z) con los excesos de masa atomicos de
    datos_nucleares (AME2020 transcrito, 3558 nucleidos). Segundo camino:
    energia de enlace por nucleon de la propia evaluacion (columna del
    fichero), reproducida desde los excesos con tolerancia de 1 keV por
    nucleon (la columna del fichero viene redondeada; maximo observado
    en la transcripcion: 0.51 keV por nucleon).
    """
    a_nuc = _entero_ame(entrada, "A", 1)
    z_nuc = _entero_ame(entrada, "Z", 0)
    if z_nuc > a_nuc:
        raise error("BAD_INPUT", f"Z={z_nuc} no puede superar A={a_nuc}")
    try:
        datos = _ame.entrada_nucleido(a_nuc, z_nuc)
    except ValueError as exc:
        raise error("BAD_INPUT", str(exc)) from None
    b_kev = _ame.energia_enlace_keV(a_nuc, z_nuc)
    bind_fichero = datos["enlace_por_nucleon_fichero_keV"]
    dif_kev = abs(b_kev / a_nuc - bind_fichero)
    verificado = dif_kev <= 1.0
    traza.add(
        kind="metodo", rule="nuclear.enlace_ame2020",
        label=f"Energia de enlace AME2020 (A={a_nuc}, Z={z_nuc})",
        before=f"nucleido (A={a_nuc}, Z={z_nuc}), exceso={datos['exceso_masa_keV']:g} keV",
        after=f"B={b_kev:.6g} keV, B/A={b_kev / a_nuc:.6g} keV (fichero {bind_fichero:g} keV)",
        why="B desde excesos AME2020; segundo camino: columna de enlace por nucleon de la propia evaluacion.",
    )
    return {
        "valores": {
            "A": float(a_nuc),
            "Z": float(z_nuc),
            "N": float(a_nuc - z_nuc),
            "masa_exceso_keV": datos["exceso_masa_keV"],
            "incertidumbre_exceso_keV": datos["incertidumbre_exceso_keV"],
            "energia_enlace_MeV": b_kev / 1000.0,
            "energia_enlace_por_nucleon_MeV": b_kev / a_nuc / 1000.0,
            "enlace_por_nucleon_fichero_MeV": bind_fichero / 1000.0,
            "diferencia_por_nucleon_keV": dif_kev,
            "masa_atomica_u": datos["masa_atomica_u"],
            "estimado": 1.0 if datos["estimado"] else 0.0,
        },
        "unidades": {
            "A": "1",
            "Z": "1",
            "N": "1",
            "masa_exceso_keV": "keV",
            "incertidumbre_exceso_keV": "keV",
            "energia_enlace_MeV": "MeV",
            "energia_enlace_por_nucleon_MeV": "MeV",
            "enlace_por_nucleon_fichero_MeV": "MeV",
            "diferencia_por_nucleon_keV": "keV",
            "masa_atomica_u": "Da",
            "estimado": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "enlace_fichero_ame2020", f"calc={b_kev / a_nuc:.4f} keV, fichero={bind_fichero:g} keV, dif={dif_kev:.4f} keV (tol 1 keV)"),
        "hipotesis": (
            ("evaluacion_ame2020_transcrita", "cumplida"),
            ("convencion_exceso_atomico_ame", "asumida"),
        ),
    }


def valor_q_ame(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Valor Q de una reaccion desde la evaluacion AME2020 (PHY-NUC-001).

    Entradas: listas de nucleidos [A, Z] iniciales y finales, con suma de
    A y de Z conservada (si no, BAD_INPUT). Q = suma de excesos iniciales
    menos suma de excesos finales (keV). Segundo camino: el mismo Q desde
    la columna de masas atomicas en micro-u del propio fichero
    (conversion u_mev del catalogo de constantes; tolerancia del segundo
    camino: 0.01 keV + 1e-9 por la escala, por la resolucion micro-u).
    """
    def _lista(clave: str) -> list[tuple[int, int]]:
        crudo = req(entrada, clave)
        if not isinstance(crudo, (list, tuple)) or len(crudo) < 1:
            raise error("BAD_INPUT", f"'{clave}' debe ser una lista no vacia de parejas [A, Z]")
        salida: list[tuple[int, int]] = []
        for item in crudo:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                raise error("BAD_INPUT", f"cada nucleido de '{clave}' debe ser una pareja [A, Z]")
            par = []
            for valor, minimo in zip(item, (1, 0)):
                if isinstance(valor, bool) or not isinstance(valor, (int, float)) \
                        or int(valor) != valor or int(valor) < minimo:
                    raise error("BAD_INPUT", f"nucleido invalido en '{clave}': {item!r}")
                par.append(int(valor))
            if par[1] > par[0]:
                raise error("BAD_INPUT", f"Z no puede superar A en '{clave}': {item!r}")
            salida.append((par[0], par[1]))
        return salida

    iniciales = _lista("iniciales")
    finales = _lista("finales")
    suma_a_i = sum(a for a, _z in iniciales)
    suma_a_f = sum(a for a, _z in finales)
    suma_z_i = sum(z for _a, z in iniciales)
    suma_z_f = sum(z for _a, z in finales)
    if suma_a_i != suma_a_f or suma_z_i != suma_z_f:
        raise error("BAD_INPUT", f"conservacion A/Z violada: iniciales (A={suma_a_i}, Z={suma_z_i}), finales (A={suma_a_f}, Z={suma_z_f})")
    try:
        q_kev = sum(_ame.exceso_masa_keV(a, z) for a, z in iniciales) \
            - sum(_ame.exceso_masa_keV(a, z) for a, z in finales)
        micro_i = sum(_ame.entrada_nucleido(a, z)["masa_atomica_micro_u"] for a, z in iniciales)
        micro_f = sum(_ame.entrada_nucleido(a, z)["masa_atomica_micro_u"] for a, z in finales)
    except ValueError as exc:
        raise error("BAD_INPUT", str(exc)) from None
    q2_kev = (micro_i - micro_f) * 1e-6 * _cte("u_mev") * 1000.0
    escala = sum(abs(_ame.exceso_masa_keV(a, z)) for a, z in iniciales + finales)
    dif_kev = abs(q_kev - q2_kev)
    # Tol.: la columna micro-u resuelve ~1e-3 keV por termino; 0.01 keV de margen.
    verificado = dif_kev <= 1e-9 * escala + 0.01
    traza.add(
        kind="metodo", rule="nuclear.valor_q_ame2020",
        label="Valor Q desde AME2020 (excesos de masa)",
        before=f"{len(iniciales)} -> {len(finales)} nucleidos, A/Z conservados",
        after=f"Q={q_kev:.6g} keV (por masas atomicas {q2_kev:.6g} keV)",
        why="Q desde excesos AME2020; segundo camino: columna de masas atomicas en micro-u del mismo fichero.",
    )
    return {
        "valores": {
            "Q_MeV": q_kev / 1000.0,
            "Q_J": q_kev * 1000.0 * _cte("e"),
            "suma_A_conservada": float(suma_a_i),
            "suma_Z_conservada": float(suma_z_i),
            "numero_iniciales": float(len(iniciales)),
            "numero_finales": float(len(finales)),
            "diferencia_caminos_keV": dif_kev,
        },
        "unidades": {
            "Q_MeV": "MeV",
            "Q_J": "J",
            "suma_A_conservada": "1",
            "suma_Z_conservada": "1",
            "numero_iniciales": "1",
            "numero_finales": "1",
            "diferencia_caminos_keV": "keV",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "q_excesos_vs_masas_atomicas", f"Q={q_kev:.6g} keV, por_masas={q2_kev:.6g} keV"),
        "hipotesis": (
            ("evaluacion_ame2020_transcrita", "cumplida"),
            ("conservacion_a_z_obligatoria", "cumplida"),
        ),
    }


def secciones_eficaces_235u_evaluadas(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Seccion eficaz evaluada n+235U desde ENDF/B-VII.1 (PHY-NUC-001).

    Reaccion total/fision/captura a energia incidente en la rejilla
    rapida transcrita en datos_secciones (E >= 0.1 MeV, sin termica ni
    resonancias). Interpolacion log-log declarada entre nodos; fuera de
    rejilla, BAD_INPUT. Segundo camino: misma interpolacion log-log por
    pesos de Lagrange sobre ln(E, sigma) (algebra flotante distinta).
    """
    reaccion = req(entrada, "reaccion")
    if not isinstance(reaccion, str):
        raise error("BAD_INPUT", f"'reaccion' debe ser texto, llego {reaccion!r}")
    e_inc = num(entrada, "energia_MeV")
    try:
        sigma_barn = _dsec.seccion_eficaz_235u(reaccion, e_inc)
        energies, sigmas = _dsec.rejilla_235u(reaccion)
    except ValueError as exc:
        raise error("BAD_INPUT", str(exc)) from None
    idx = next((i for i, e_val in enumerate(energies) if e_val == e_inc), None)
    if idx is not None:
        interpolado = 0.0
        sigma_alt = sigmas[idx]
    else:
        interpolado = 1.0
        j = next(i for i in range(len(energies) - 1) if energies[i] < e_inc < energies[i + 1])
        ln_e1, ln_e2, ln_e = math.log(energies[j]), math.log(energies[j + 1]), math.log(e_inc)
        w1 = (ln_e2 - ln_e) / (ln_e2 - ln_e1)
        sigma_alt = math.exp(w1 * math.log(sigmas[j]) + (1.0 - w1) * math.log(sigmas[j + 1]))
    verificado = math.isclose(sigma_barn, sigma_alt, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="nuclear.seccion_eficaz_evaluada",
        label=f"Seccion eficaz evaluada 235U ({reaccion}) ENDF/B-VII.1",
        before=f"reaccion={reaccion}, E={e_inc:g} MeV",
        after=f"sigma={sigma_barn:.6g} barn, interpolado={interpolado:g}",
        why="Rejilla rapida evaluada ENDF/B-VII.1 (NNDC) con interpolacion log-log declarada; segundo camino: Lagrange sobre ln(E, sigma).",
    )
    return {
        "valores": {
            "seccion_barn": sigma_barn,
            "energia_MeV": e_inc,
            "interpolado": interpolado,
            "reaccion": reaccion,
        },
        "unidades": {
            "seccion_barn": "barn",
            "energia_MeV": "MeV",
            "interpolado": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "log_log_vs_lagrange_ln", f"loglog={sigma_barn:.12g}, lagrange={sigma_alt:.12g} barn"),
        "hipotesis": (
            ("evaluacion_endfb7_1_nndc_transcrita", "cumplida"),
            ("interp_log_log_declarada", "cumplida"),
            ("rango_rapido_sin_termica_ni_resonancias", "asumida"),
        ),
    }

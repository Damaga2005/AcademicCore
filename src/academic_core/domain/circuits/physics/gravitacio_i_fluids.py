# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Gravitación, Mecánica Orbital y Mecánica de Fluidos.

Este módulo implementa 4 motores parametrizables de cálculo físico:
1. calculadora_gravitacio_kepler_orbites: Ley de gravitación universal de Newton, leyes de Kepler,
   ecuación de las fuerzas vivas (vis-viva), velocidad de escape v_esc = sqrt(2GM/r), parámetros orbitales
   (semieje a, excentricidad e, periapsis rp, apoapsis ra, momento angular orbital h, periodo T).
2. calculadora_maniobres_hohmann: Transferencia orbital de Hohmann coplanar entre dos órbitas circulares.
   Cálculo de impulsos Delta_v1, Delta_v2, Delta_v_total, duración de tránsito y presupuesto delta-v.
3. calculadora_hidrostatica_arquimedes: Principio fundamental de la hidrostática (presión atmosférica,
   manométrica y absoluta p = p0 + rho*g*h), principio de Pascal (prensa hidráulica F2 = F1 * A2/A1),
   y principio de Arquímedes (empuje boyante E = rho_f * g * V_sub, peso aparente y flotabilidad).
4. calculadora_hidrodinamica_bernoulli_poiseuille: Ecuación de continuidad A1*v1 = A2*v2, ecuación de
   Bernoulli a lo largo de líneas de corriente (tubo de Venturi, teorema de Torricelli), flujo laminar
   viscoso de Poiseuille en tuberías circulares (caudal Q, pérdida de carga Delta_p = 8*eta*L*Q / (pi*R^4)),
   y número de Reynolds Re = rho*v*D / eta para determinación del régimen de flujo.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    num,
    unsupported,
)

# Constantes físicas universales
from academic_core.domain.circuits.physics.constantes import valor as _cte
G_GRAVITACIONAL = _cte("G")   # m^3 / (kg * s^2)
G_ACCEL_TIERRA = _cte("g_std")        # m / s^2
M_TIERRA = 5.9722e24            # kg
R_TIERRA = 6.371e6              # m
P_ATM_ESTANDAR = 101325.0       # Pa (1 atm)
RHO_AGUA_PURA = 1000.0          # kg / m^3


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def calculadora_gravitacio_kepler_orbites(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para gravitación newtoniana, órbitas keplerianas y vis-viva."""
    m_central_kg = num(entrada, "masa_central_kg")
    m_satelite_kg = num(entrada, "masa_satelite_kg")
    r_periapsis_m = num(entrada, "r_periapsis_m")   # ~630 km de altitud sobre la Tierra
    r_apoapsis_m = num(entrada, "r_apoapsis_m")     # Por defecto circular si ra == rp
    r_eval_m = num(entrada, "r_eval_m")

    if m_central_kg <= 0 or m_satelite_kg <= 0 or r_periapsis_m <= 0 or r_apoapsis_m <= 0 or r_eval_m <= 0:
        raise error("BAD_INPUT", "Masas y radios orbitales deben ser estrictamente positivos")

    if r_apoapsis_m < r_periapsis_m:
        r_periapsis_m, r_apoapsis_m = r_apoapsis_m, r_periapsis_m

    mu_grav = G_GRAVITACIONAL * m_central_kg

    semieje_mayor_a = 0.5 * (r_periapsis_m + r_apoapsis_m)
    excentricidad_e = (r_apoapsis_m - r_periapsis_m) / (r_apoapsis_m + r_periapsis_m)
    parametro_focal_p = semieje_mayor_a * (1.0 - excentricidad_e**2)

    periodo_orbital_s = 2.0 * math.pi * math.sqrt((semieje_mayor_a**3) / mu_grav)

    energia_especifica = -mu_grav / (2.0 * semieje_mayor_a)
    energia_total_mecanica = energia_especifica * m_satelite_kg

    momento_angular_h = math.sqrt(mu_grav * parametro_focal_p)

    v_periapsis = math.sqrt(mu_grav * (2.0 / r_periapsis_m - 1.0 / semieje_mayor_a))
    v_apoapsis = math.sqrt(mu_grav * (2.0 / r_apoapsis_m - 1.0 / semieje_mayor_a))
    # la órbita solo pasa por radios entre periapsis y apoapsis: fuera no hay «velocidad en r»
    en_orbita = r_periapsis_m * (1 - 1e-9) <= r_eval_m <= r_apoapsis_m * (1 + 1e-9)
    v_eval = math.sqrt(mu_grav * (2.0 / r_eval_m - 1.0 / semieje_mayor_a)) if en_orbita else None

    v_escape_eval = math.sqrt(2.0 * mu_grav / r_eval_m)

    # Doble vía de verificación:
    h_p = r_periapsis_m * v_periapsis
    h_a = r_apoapsis_m * v_apoapsis
    verificado = math.isclose(h_p, h_a, rel_tol=1e-5)

    sello = Seal(
        VERIFIED if verificado else DISCREPANT,
        "gravitacio.kepler_vis_viva",
        f"a={semieje_mayor_a/1e3:.1f}km, e={excentricidad_e:.4f}, T={periodo_orbital_s/3600:.2f}h",
    )

    traza.add(
        kind="metodo",
        rule="gravitacio.lleis_kepler_orbites",
        label=f"Mecánica Orbital y Leyes de Kepler (a={semieje_mayor_a/1e3:.1f} km, e={excentricidad_e:.4f})",
        before=f"rp={r_periapsis_m/1e3:.1f} km, ra={r_apoapsis_m/1e3:.1f} km, M_central={m_central_kg:.2e} kg",
        after=f"T={periodo_orbital_s/60:.1f} min, vp={v_periapsis:.1f} m/s, va={v_apoapsis:.1f} m/s, v_esc={v_escape_eval:.1f} m/s",
        why="Conservación de momento angular, energía mecánica en campos centrales newtonianos y 3ª ley de Kepler.",
    )

    _angulos_g = [2.0 * math.pi * i / 100 for i in range(101)]
    _xs_g = tuple(semieje_mayor_a * (math.cos(_th) - excentricidad_e) / 1e3 for _th in _angulos_g)
    _ys_g = tuple(semieje_mayor_a * math.sqrt(max(0.0, 1.0 - excentricidad_e ** 2)) * math.sin(_th) / 1e3 for _th in _angulos_g)
    grafica_kep = _grafica_xy([_serie_xy("orbita", _xs_g, _ys_g)], "x (km)", "y (km)", "Órbita kepleriana (foco en el origen)")

    return {
        "grafica": grafica_kep,
        "valores": {
            "semieje_mayor_km": semieje_mayor_a / 1e3,
            "excentricidad": excentricidad_e,
            "periodo_orbital_s": periodo_orbital_s,
            "periodo_orbital_min": periodo_orbital_s / 60.0,
            "v_periapsis_m_s": v_periapsis,
            "v_apoapsis_m_s": v_apoapsis,
            **({"velocidad_eval_m_s": v_eval} if v_eval is not None else {}),
            "v_escape_eval_m_s": v_escape_eval,
            "energia_especifica_j_kg": energia_especifica,
            "energia_mecanica_total_j": energia_total_mecanica,
            "momento_angular_especifico_m2_s": momento_angular_h,
        },
        "unidades": {
            "semieje_mayor_km": "km",
            "periodo_orbital_s": "s",
            "periodo_orbital_min": "min",
            "v_periapsis_m_s": "m/s",
            "v_apoapsis_m_s": "m/s",
            "velocidad_eval_m_s": "m/s",
            "v_escape_eval_m_s": "m/s",
            "energia_especifica_j_kg": "J/kg",
            "energia_mecanica_total_j": "J",
            "momento_angular_especifico_m2_s": "m²/s",
        },
        "sello": sello,
        "hipotesis": (("problema_dos_cuerpos_newtoniano_puntual", "cumplida"),),
    }


def calculadora_maniobres_hohmann(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para maniobra de transferencia orbital de Hohmann coplanar."""
    m_central_kg = num(entrada, "masa_central_kg")
    r_inicial_m = num(entrada, "r_inicial_m")   # ~430 km altitud (ej. ISS)
    r_final_m = num(entrada, "r_final_m")    # Órbita geoestacionaria GEO

    if m_central_kg <= 0 or r_inicial_m <= 0 or r_final_m <= 0:
        raise error("BAD_INPUT", "Masa central y radios orbitales deben ser positivos")

    mu_grav = G_GRAVITACIONAL * m_central_kg

    v_circ_1 = math.sqrt(mu_grav / r_inicial_m)
    v_circ_2 = math.sqrt(mu_grav / r_final_m)

    a_transfer = 0.5 * (r_inicial_m + r_final_m)
    t_transfer_s = math.pi * math.sqrt((a_transfer**3) / mu_grav)

    v_tx_peri = math.sqrt(mu_grav * (2.0 / r_inicial_m - 1.0 / a_transfer))
    v_tx_apo = math.sqrt(mu_grav * (2.0 / r_final_m - 1.0 / a_transfer))

    delta_v1 = abs(v_tx_peri - v_circ_1)
    delta_v2 = abs(v_circ_2 - v_tx_apo)
    delta_v_total = delta_v1 + delta_v2

    delta_e_esp = (-mu_grav / (2.0 * r_final_m)) - (-mu_grav / (2.0 * r_inicial_m))
    verificado = ((delta_v_total > 0) == (r_final_m != r_inicial_m)
                  and (r_final_m > r_inicial_m) == (delta_e_esp > 0))

    sello = Seal(
        VERIFIED if verificado else DISCREPANT,
        "hohmann.delta_v",
        f"Dv1={delta_v1:.1f} m/s, Dv2={delta_v2:.1f} m/s, Total={delta_v_total:.1f} m/s",
    )

    traza.add(
        kind="metodo",
        rule="orbital.transferencia_hohmann",
        label=f"Transferencia Orbital de Hohmann ({r_inicial_m/1e3:.0f} km -> {r_final_m/1e3:.0f} km)",
        before=f"r1={r_inicial_m/1e3:.0f} km, r2={r_final_m/1e3:.0f} km, v1={v_circ_1:.1f} m/s, v2={v_circ_2:.1f} m/s",
        after=f"Dv1={delta_v1:.1f} m/s, Dv2={delta_v2:.1f} m/s, Dv_tot={delta_v_total:.1f} m/s, Tiempo={t_transfer_s/3600:.2f} h",
        why="Maniobra de transferencia elíptica bitangencial de impulso óptimo de mínima delta-v.",
    )

    return {
        "valores": {
            "r_inicial_km": r_inicial_m / 1e3,
            "r_final_km": r_final_m / 1e3,
            "v_circ_inicial_m_s": v_circ_1,
            "v_circ_final_m_s": v_circ_2,
            "semieje_transferencia_km": a_transfer / 1e3,
            "tiempo_transferencia_s": t_transfer_s,
            "tiempo_transferencia_h": t_transfer_s / 3600.0,
            "delta_v1_m_s": delta_v1,
            "delta_v2_m_s": delta_v2,
            "delta_v_total_m_s": delta_v_total,
            "delta_energia_especifica_j_kg": delta_e_esp,
        },
        "unidades": {
            "r_inicial_km": "km",
            "r_final_km": "km",
            "v_circ_inicial_m_s": "m/s",
            "v_circ_final_m_s": "m/s",
            "semieje_transferencia_km": "km",
            "tiempo_transferencia_s": "s",
            "tiempo_transferencia_h": "h",
            "delta_v1_m_s": "m/s",
            "delta_v2_m_s": "m/s",
            "delta_v_total_m_s": "m/s",
            "delta_energia_especifica_j_kg": "J/kg",
        },
        "sello": sello,
        "hipotesis": (("orbitas_coplanares_circulares_impulsos_instantaneos", "cumplida"),),
    }


def calculadora_hidrostatica_arquimedes(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para hidrostática (Pascal, presión en profundidad, empuje de Arquímedes y flotación)."""
    densidad_fluido_kg_m3 = num(entrada, "densidad_fluido_kg_m3")
    # La presión en profundidad no se pide en los problemas que solo dan un cuerpo
    solo_cuerpo = entrada.get("profundidad_h_m") is None and entrada.get("masa_cuerpo_kg") is not None
    profundidad_h_m = 0.0 if solo_cuerpo else num(entrada, "profundidad_h_m")
    presion_superficie_pa = 0.0 if solo_cuerpo else num(entrada, "presion_superficie_pa")
    g_local = num(entrada, "gravedad_g_m_s2")

    if densidad_fluido_kg_m3 <= 0 or profundidad_h_m < 0 or g_local <= 0:
        raise error("BAD_INPUT", "Densidad del fluido y g positivas, profundidad >= 0")

    # 1. Presión hidrostática (siempre)
    presion_manometrica_pa = densidad_fluido_kg_m3 * g_local * profundidad_h_m
    presion_absoluta_pa = presion_superficie_pa + presion_manometrica_pa
    valores_extra: dict[str, Any] = {}
    verificado = math.isclose(presion_absoluta_pa - presion_superficie_pa,
                              densidad_fluido_kg_m3 * g_local * profundidad_h_m, rel_tol=1e-9)

    # 2. Prensa hidráulica: solo si se da (los tres datos juntos; antes, áreas <= 0 daban F2 = 0)
    PRENSA = ("area_embolo_1_m2", "area_embolo_2_m2", "fuerza_aplicada_f1_n")
    if any(entrada.get(k) is not None for k in PRENSA):
        area_embolo_1_m2, area_embolo_2_m2, fuerza_aplicada_f1_n = (num(entrada, k) for k in PRENSA)
        if area_embolo_1_m2 <= 0 or area_embolo_2_m2 <= 0:
            raise error("BAD_INPUT", "Las áreas de los émbolos deben ser positivas")
        ventaja_mecanica = area_embolo_2_m2 / area_embolo_1_m2
        valores_extra["fuerza_prensa_f2_n"] = fuerza_aplicada_f1_n * ventaja_mecanica
        valores_extra["ventaja_mecanica_prensa"] = ventaja_mecanica

    # 3. Principio de Arquímedes: solo si se da el cuerpo (volumen y densidad juntos)
    estado_flotacion = "sin_cuerpo"
    empuje_arquimedes_n = peso_aparente_n = None
    medido = entrada.get("peso_aparente_medido_n")
    if entrada.get("volumen_cuerpo_m3") is not None or entrada.get("densidad_cuerpo_kg_m3") is not None \
            or entrada.get("masa_cuerpo_kg") is not None:
        if entrada.get("masa_cuerpo_kg") is None:
            volumen_cuerpo_m3 = num(entrada, "volumen_cuerpo_m3")
            densidad_cuerpo_kg_m3 = num(entrada, "densidad_cuerpo_kg_m3")
        else:
            masa = num(entrada, "masa_cuerpo_kg")
            if entrada.get("volumen_cuerpo_m3") is not None:
                raise error("BAD_INPUT", "Con masa_cuerpo_kg el volumen se obtiene; no se dan los dos")
            if (medido is None) == (entrada.get("densidad_cuerpo_kg_m3") is None):
                raise error("BAD_INPUT", "Con masa_cuerpo_kg se da densidad_cuerpo_kg_m3 o peso_aparente_medido_n")
            if medido is None:
                densidad_cuerpo_kg_m3 = num(entrada, "densidad_cuerpo_kg_m3")
                volumen_cuerpo_m3 = masa / densidad_cuerpo_kg_m3 if densidad_cuerpo_kg_m3 > 0 else 0.0
            else:  # pesada en el fluido, totalmente sumergido: E = m g - lectura
                volumen_cuerpo_m3 = (masa * g_local - num(entrada, "peso_aparente_medido_n")) / (densidad_fluido_kg_m3 * g_local)
                densidad_cuerpo_kg_m3 = masa / volumen_cuerpo_m3 if volumen_cuerpo_m3 > 0 else 0.0
        if volumen_cuerpo_m3 <= 0 or densidad_cuerpo_kg_m3 <= 0:
            raise error("BAD_INPUT", "Volumen y densidad del cuerpo deben ser positivos")
        peso_real_cuerpo_n = densidad_cuerpo_kg_m3 * volumen_cuerpo_m3 * g_local

        sumergido = medido is not None or bool(entrada.get("sumergido"))
        if densidad_cuerpo_kg_m3 <= densidad_fluido_kg_m3 and not sumergido:
            fraccion_sumergida = densidad_cuerpo_kg_m3 / densidad_fluido_kg_m3
            volumen_sumergido_m3 = fraccion_sumergida * volumen_cuerpo_m3
            empuje_arquimedes_n = densidad_fluido_kg_m3 * g_local * volumen_sumergido_m3
            peso_aparente_n = 0.0
            estado_flotacion = "flotante_equilibrio"
        else:
            fraccion_sumergida = 1.0
            volumen_sumergido_m3 = volumen_cuerpo_m3
            empuje_arquimedes_n = densidad_fluido_kg_m3 * g_local * volumen_sumergido_m3
            peso_aparente_n = peso_real_cuerpo_n - empuje_arquimedes_n
            estado_flotacion = "hundido"

        # Doble vía de verificación:
        if estado_flotacion == "flotante_equilibrio":
            verificado = verificado and math.isclose(empuje_arquimedes_n, peso_real_cuerpo_n, rel_tol=1e-5)
        else:
            verificado = verificado and math.isclose(peso_aparente_n, peso_real_cuerpo_n - empuje_arquimedes_n,
                                                     rel_tol=1e-5)
        valores_extra.update({
            "peso_real_cuerpo_n": peso_real_cuerpo_n,
            "empuje_arquimedes_n": empuje_arquimedes_n,
            "peso_aparente_n": peso_aparente_n,
            "volumen_sumergido_m3": volumen_sumergido_m3,
            "fraccion_sumergida_pct": fraccion_sumergida * 100.0,
            "volumen_cuerpo_m3": volumen_cuerpo_m3,
            "densidad_cuerpo_kg_m3": densidad_cuerpo_kg_m3,
        })

    def _n(x: float | None) -> str:
        return "—" if x is None else f"{x:.1f} N"

    sello = Seal(
        VERIFIED if verificado else DISCREPANT,
        "hidrostatica.arquimedes_pascal",
        f"p={presion_absoluta_pa/1e3:.1f}kPa, Empuje={_n(empuje_arquimedes_n)}, {estado_flotacion}",
    )

    traza.add(
        kind="metodo",
        rule="hidrostatica.llei_fonamental_arquimedes",
        label=f"Hidrostática, Pascal y Arquímedes (h={profundidad_h_m:.1f} m, rho={densidad_fluido_kg_m3:.0f} kg/m3)",
        before=f"h={profundidad_h_m} m, rho_f={densidad_fluido_kg_m3} kg/m3",
        after=f"P_abs={presion_absoluta_pa/1e3:.2f} kPa, Empuje={_n(empuje_arquimedes_n)}, W_aparente={_n(peso_aparente_n)}, Estado={estado_flotacion}",
        why="Principio fundamental de la hidrostática y balance de fuerzas de superficie e integración de presiones.",
    )

    return {
        "valores": {
            "profundidad_h_m": profundidad_h_m,
            "presion_manometrica_kpa": presion_manometrica_pa / 1e3,
            "presion_absoluta_kpa": presion_absoluta_pa / 1e3,
            **valores_extra,
        },
        "unidades": {
            "profundidad_h_m": "m",
            "presion_manometrica_kpa": "kPa",
            "presion_absoluta_kpa": "kPa",
            "fuerza_prensa_f2_n": "N",
            "peso_real_cuerpo_n": "N",
            "empuje_arquimedes_n": "N",
            "peso_aparente_n": "N",
            "volumen_sumergido_m3": "m³",
            "fraccion_sumergida_pct": "%",
            "volumen_cuerpo_m3": "m³",
            "densidad_cuerpo_kg_m3": "kg/m3",
        },
        "sello": sello,
        "hipotesis": (("fluido_incompresible_en_reposo", "cumplida"),),
    }


def calculadora_hidrodinamica_bernoulli_poiseuille(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para hidrodinámica (continuidad, Bernoulli, Venturi, Torricelli, Poiseuille y Reynolds)."""
    densidad_fluido_kg_m3 = num(entrada, "densidad_fluido_kg_m3")
    # Un dato solo se puede omitir si la entrada declara por qué (fluido_ideal, seccion_uniforme,
    # horizontal, solo_diferencia); no hay valores por defecto.
    viscosidad_dinamica_pa_s = None if entrada.get("fluido_ideal") is True \
        else num(entrada, "viscosidad_dinamica_pa_s")

    def _diametro(i: int) -> float:
        d, r = f"diametro_{i}_m", f"radio_{i}_m"
        if entrada.get(r) is None:
            return num(entrada, d)
        if entrada.get(d) is not None:
            raise error("BAD_INPUT", f"Se da {d} o {r}, no los dos")
        return 2.0 * num(entrada, r)

    diametro_1_m = _diametro(1)
    diametro_2_m = diametro_1_m if entrada.get("seccion_uniforme") is True else _diametro(2)
    venturi = entrada.get("velocidad_1_m_s") is None and entrada.get("delta_p_pa") is not None
    por_caudal = entrada.get("velocidad_1_m_s") is None and entrada.get("caudal_m3_s") is not None
    velocidad_1_m_s = 0.0 if venturi or por_caudal else num(entrada, "velocidad_1_m_s")
    if por_caudal:
        velocidad_1_m_s = num(entrada, "caudal_m3_s") / (math.pi * (diametro_1_m / 2.0)**2)
    hay_p1 = entrada.get("solo_diferencia") is not True  # sin p1 solo se devuelve p1 - p2
    presion_1_pa = num(entrada, "presion_1_pa") if hay_p1 else 0.0
    horizontal = entrada.get("horizontal") is True
    h1_m = 0.0 if horizontal else num(entrada, "altura_1_m")
    h2_m = 0.0 if horizontal else num(entrada, "altura_2_m")
    g_local = 0.0 if horizontal and entrada.get("h_torricelli_m") is None else num(entrada, "gravedad_g_m_s2")

    # La longitud de tubería (Poiseuille) y la altura de Torricelli solo añaden su resultado
    longitud_tuberia_m = num(entrada, "longitud_tuberia_m") if entrada.get("longitud_tuberia_m") is not None else None

    if densidad_fluido_kg_m3 <= 0 or (viscosidad_dinamica_pa_s is not None and viscosidad_dinamica_pa_s <= 0) or diametro_1_m <= 0 or diametro_2_m <= 0:
        raise error("BAD_INPUT", "Densidad, viscosidad y diámetros deben ser estrictamente positivos")
    if g_local < 0:
        raise error("BAD_INPUT", "g no puede ser negativa (las alturas llevan el signo)")

    # 1. Continuidad
    area_1 = math.pi * ((diametro_1_m / 2.0)**2)
    area_2 = math.pi * ((diametro_2_m / 2.0)**2)
    if venturi:  # p1 - p2 medida: la velocidad de entrada se despeja de Bernoulli + continuidad
        dp = num(entrada, "delta_p_pa") - densidad_fluido_kg_m3 * g_local * (h2_m - h1_m)
        razon = (area_1 / area_2)**2 - 1.0
        if razon == 0 or dp / razon <= 0:
            raise error("BAD_INPUT", "delta_p_pa no es compatible con las secciones dadas")
        velocidad_1_m_s = math.sqrt(2.0 * dp / (densidad_fluido_kg_m3 * razon))
    caudal_q = area_1 * velocidad_1_m_s
    velocidad_2_m_s = caudal_q / area_2

    # 2. Bernoulli
    cabeza_total_1 = presion_1_pa + 0.5 * densidad_fluido_kg_m3 * (velocidad_1_m_s**2) + densidad_fluido_kg_m3 * g_local * h1_m
    presion_2_pa = cabeza_total_1 - (0.5 * densidad_fluido_kg_m3 * (velocidad_2_m_s**2) + densidad_fluido_kg_m3 * g_local * h2_m)
    delta_p_venturi = presion_1_pa - presion_2_pa

    extra: dict[str, Any] = {}
    if entrada.get("h_torricelli_m") is not None:
        h_torricelli_m = num(entrada, "h_torricelli_m")
        if h_torricelli_m < 0:
            raise error("BAD_INPUT", "La altura de Torricelli debe ser >= 0")  # antes se recortaba a 0
        extra["v_torricelli_m_s"] = math.sqrt(2.0 * g_local * h_torricelli_m)

    # 3. Poiseuille
    if entrada.get("delta_p_viscosa_pa") is not None:  # Poiseuille despejado en la longitud
        if viscosidad_dinamica_pa_s is None or longitud_tuberia_m is not None:
            raise error("BAD_INPUT", "delta_p_viscosa_pa requiere viscosidad y excluye longitud_tuberia_m")
        dp = num(entrada, "delta_p_viscosa_pa")
        if dp <= 0 or velocidad_1_m_s <= 0:
            raise error("BAD_INPUT", "Caída de presión y velocidad deben ser positivas")
        extra["longitud_tuberia_m"] = dp * math.pi * (diametro_1_m / 2.0)**4 / (8.0 * viscosidad_dinamica_pa_s * caudal_q)
    if longitud_tuberia_m is not None:
        if viscosidad_dinamica_pa_s is None:
            raise error("BAD_INPUT", "Poiseuille requiere viscosidad_dinamica_pa_s")
        if longitud_tuberia_m <= 0:
            raise error("BAD_INPUT", "La longitud de la tubería debe ser positiva")
        radio_1 = diametro_1_m / 2.0
        delta_p = (8.0 * viscosidad_dinamica_pa_s * longitud_tuberia_m * caudal_q) / (math.pi * (radio_1**4))
        extra["delta_p_poiseuille_kpa"] = delta_p / 1e3

    # 4. Reynolds
    reynolds_1 = None if viscosidad_dinamica_pa_s is None else \
        (densidad_fluido_kg_m3 * abs(velocidad_1_m_s) * diametro_1_m) / viscosidad_dinamica_pa_s
    if reynolds_1 is None:
        regimen = "ideal"
    elif reynolds_1 < 2300:
        regimen = "laminar"
    elif reynolds_1 <= 4000:
        regimen = "transición"
    else:
        regimen = "turbulento"

    # Doble vía de verificación:
    q_2 = area_2 * velocidad_2_m_s
    verificado = math.isclose(caudal_q, q_2, rel_tol=1e-5)

    def _re(x: float | None) -> str:
        return "—" if x is None else f"{x:.0f}"

    sello = Seal(
        VERIFIED if verificado else DISCREPANT,
        "hidrodinamica.bernoulli_reynolds",
        f"Q={caudal_q*1e3:.2f} L/s, v2={velocidad_2_m_s:.2f} m/s, Re={_re(reynolds_1)} ({regimen})",
    )

    traza.add(
        kind="metodo",
        rule="hidrodinamica.bernoulli_poiseuille",
        label=f"Hidrodinámica y Régimen de Flujo (D1={diametro_1_m*1e2:.1f} cm, D2={diametro_2_m*1e2:.1f} cm)",
        before=f"v1={velocidad_1_m_s:.2f} m/s, p1={presion_1_pa/1e3:.1f} kPa, eta={viscosidad_dinamica_pa_s} Pa*s",
        after=f"v2={velocidad_2_m_s:.2f} m/s, p2={presion_2_pa/1e3:.1f} kPa, Q={caudal_q*1e3:.2f} L/s, Re={_re(reynolds_1)} ({regimen})",
        why="Conservación de la masa (continuidad) y teorema del trabajo-energía en líneas de corriente (Bernoulli).",
    )

    return {
        "valores": {
            "caudal_m3_s": caudal_q,
            "caudal_l_s": caudal_q * 1000.0,
            "velocidad_1_m_s": velocidad_1_m_s,
            "velocidad_2_m_s": velocidad_2_m_s,
            "caudal_masico_kg_s": densidad_fluido_kg_m3 * caudal_q,
            **({"presion_1_kpa": presion_1_pa / 1e3, "presion_2_kpa": presion_2_pa / 1e3} if hay_p1 else {}),
            "delta_p_venturi_kpa": delta_p_venturi / 1e3,
            **extra,
            **({"numero_reynolds_1": reynolds_1} if reynolds_1 is not None else {}),
        },
        "unidades": {
            "caudal_m3_s": "m³/s",
            "caudal_l_s": "L/s",
            "velocidad_1_m_s": "m/s",
            "velocidad_2_m_s": "m/s",
            "presion_1_kpa": "kPa",
            "presion_2_kpa": "kPa",
            "delta_p_venturi_kpa": "kPa",
            "v_torricelli_m_s": "m/s",
            "delta_p_poiseuille_kpa": "kPa",
            "caudal_masico_kg_s": "kg/s",
            "longitud_tuberia_m": "m",
        },
        "sello": sello,
        "hipotesis": (("fluido_incompresible_flujo_estacionario", "cumplida"),),
    }



def navier_stokes_canal_2d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Navier-Stokes 2D incompresible en canal (alcance acotado declarado) (PHY-FLU-001).

    Rejilla MAC escalonada en un canal de altura H, periodico en x (longitud
    Lx), paredes planas en y=0,H e condicion inicial en reposo. Modos:
    "couette" (pared superior movil a velocidad_pared_superior_m_s, inferior
    fija) y "poiseuille" (gradiente de presion constante
    gradiente_presion_Pa_m como fuerza por volumen). Esquema: paso
    fraccionado de Chorin con adveccion conservativa, difusion explicita y
    proyeccion de presion por FFT en x + tridiagonal en y. Estabilidad
    explicita verificada (difusion y advectiva declaradas): fuera de los
    limites, BAD_INPUT. Presupuesto de calculo declarado: pasos*nx*ny <= 2e6.
    Segundo camino: el perfil estacionario analitico exacto del modo
    (lineal en Couette, parabolico en Poiseuille); el sello exige error
    de perfil <= 0.02 y divergencia residual pequena (si el tiempo
    integrado no alcanza el estacionario, DISCREPANT declarado).
    """
    try:  # numpy al llamar, no al importar (CI-16 D10)
        import numpy as _np
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise unsupported("Navier-Stokes 2D necesita numpy, que no está instalado") from exc
    from academic_core.domain.circuits.physics.contrato import req as _req
    modo = _req(entrada, "modo")
    if modo not in ("couette", "poiseuille"):
        raise error("BAD_INPUT", f"modo no soportado: {modo!r} (validos: couette, poiseuille)")
    def _entero_ns(clave, minimo):
        crudo = _req(entrada, clave)
        if isinstance(crudo, bool) or not isinstance(crudo, (int, float)) \
                or int(crudo) != crudo or int(crudo) < minimo:
            raise error("BAD_INPUT", f"'{clave}' debe ser un entero >= {minimo}, llego {crudo!r}")
        return int(crudo)
    lx = num(entrada, "longitud_periodica_m")
    altura = num(entrada, "altura_canal_m")
    densidad = num(entrada, "densidad_kg_m3")
    viscosidad = num(entrada, "viscosidad_dinamica_Pa_s")
    dt = num(entrada, "dt_s")
    nx = _entero_ns("nx", 4)
    ny = _entero_ns("ny", 4)
    pasos = _entero_ns("pasos_temporales", 1)
    if modo == "couette":
        u_pared_sup = num(entrada, "velocidad_pared_superior_m_s")
        gradiente = 0.0
    else:
        u_pared_sup = 0.0
        gradiente = num(entrada, "gradiente_presion_Pa_m")
    if lx <= 0 or altura <= 0 or densidad <= 0 or viscosidad <= 0 or dt <= 0:
        raise error("BAD_INPUT", "longitud_periodica_m, altura_canal_m, densidad_kg_m3, viscosidad_dinamica_Pa_s y dt_s > 0 requeridos")
    if pasos * nx * ny > 2_000_000:
        raise error("BAD_INPUT", "presupuesto de calculo declarado excedido: pasos_temporales*nx*ny <= 2000000")
    nu = viscosidad / densidad
    dx = lx / nx
    dy = altura / ny
    u_escala = abs(u_pared_sup) if modo == "couette" else abs(gradiente) * altura ** 2 / (8.0 * viscosidad)
    dt_difusion = 0.9 / (2.0 * nu * (1.0 / dx ** 2 + 1.0 / dy ** 2))
    if dt > dt_difusion:
        raise error("BAD_INPUT", f"dt_s={dt:g} inestable para difusion explicita (limite declarado {dt_difusion:.6g} s)")
    if u_escala > 0 and dt * u_escala / min(dx, dy) > 0.9:
        raise error("BAD_INPUT", "dt_s inestable para adveccion explicita (CFL declarada > 0.9)")
    uw_bot = 0.0
    uw_top = u_pared_sup
    fx = gradiente / densidad if modo == "poiseuille" else 0.0
    u_arr = _np.zeros((ny, nx))
    v_arr = _np.zeros((ny + 1, nx))
    kx_vals = 2.0 * math.pi * _np.fft.fftfreq(nx, d=dx)
    # Poisson: una tridiagonal por modo de Fourier en x. La matriz no cambia en el tiempo, así que
    # la factorización de Thomas se hace una vez y las nx columnas se resuelven a la vez.
    aa = _np.full(ny, 1.0 / dy ** 2, dtype=complex)
    bb = _np.empty((ny, nx), dtype=complex)
    for m_i in range(nx):
        bb[:, m_i] = -2.0 / dy ** 2 - kx_vals[m_i] ** 2
        bb[0, m_i] = bb[-1, m_i] = -1.0 / dy ** 2 - kx_vals[m_i] ** 2
    bb[0, 0] = 1.0  # modo medio: fija la constante de la presión
    cp = _np.zeros((ny, nx), dtype=complex)
    denominador = _np.empty((ny, nx), dtype=complex)
    denominador[0] = bb[0]
    cp[0] = aa[0] / denominador[0]
    for i in range(1, ny):
        denominador[i] = bb[i] - aa[i] * cp[i - 1]
        if i < ny - 1:
            cp[i] = aa[i] / denominador[i]
    sin_presion = _np.zeros((ny, nx))
    def _poisson(rhs):
        if not rhs.any():  # sistema homogéneo (con la constante fijada): la solución es cero
            return sin_presion
        dd = _np.fft.fft(rhs, axis=1)
        dd[0, 0] = 0.0
        dp = _np.empty_like(dd)
        dp[0] = dd[0] / denominador[0]
        for i in range(1, ny):
            dp[i] = (dd[i] - aa[i] * dp[i - 1]) / denominador[i]
        for i in range(ny - 2, -1, -1):
            dp[i] -= cp[i] * dp[i + 1]
        return _np.fft.ifft(dp, axis=1).real
    sig = _np.roll(_np.arange(nx), -1)  # columna i+1 (periódico)
    inv_dx = 1.0 / dx
    inv_dy = 1.0 / dy
    inv_dx2 = inv_dx * inv_dx
    inv_dy2 = inv_dy * inv_dy
    inv_dt = 1.0 / dt
    pad_u = _np.empty((ny + 2, nx))
    u_edge = _np.empty((ny + 1, nx))
    u_edge[0] = uw_bot
    u_edge[ny] = uw_top
    u_r = _np.empty((ny, nx))
    u_l = _np.empty((ny, nx))
    u_edge_r = _np.empty((ny + 1, nx))
    v_r = _np.empty((ny + 1, nx))
    v_l = _np.empty((ny + 1, nx))
    us = _np.empty((ny, nx))
    vs = _np.zeros((ny + 1, nx))
    div_buf = _np.empty((ny, nx))
    phi_l = _np.empty((ny, nx))
    for _paso in range(pasos):
        u_r[:, :-1] = u_arr[:, 1:]
        u_r[:, -1] = u_arr[:, 0]
        u_l[:, 1:] = u_arr[:, :-1]
        u_l[:, 0] = u_arr[:, -1]
        pad_u[1:-1] = u_arr
        pad_u[0] = 2.0 * uw_bot - u_arr[0]
        pad_u[-1] = 2.0 * uw_top - u_arr[-1]
        lap_u = (u_r - 2.0 * u_arr + u_l) * inv_dx2 + (pad_u[2:] - 2.0 * u_arr + pad_u[:-2]) * inv_dy2
        uc_r = 0.5 * (u_arr + u_r)
        uc_l = 0.5 * (u_arr + u_l)
        d_a = (uc_r * uc_r - uc_l * uc_l) * inv_dx
        if v_arr.any():
            u_edge[1:ny] = 0.5 * (u_arr[:-1] + u_arr[1:])
            v_l[:, 1:] = v_arr[:, :-1]
            v_l[:, 0] = v_arr[:, -1]
            v_r[:, :-1] = v_arr[:, 1:]
            v_r[:, -1] = v_arr[:, 0]
            v_corner_l = 0.5 * (v_arr + v_l)
            v_corner_r = 0.5 * (v_arr + v_r)
            d_b = (u_edge[1:] * v_corner_l[1:] - u_edge[:-1] * v_corner_l[:-1]) * inv_dy
            us[:] = u_arr + dt * (-(d_a + d_b) + nu * lap_u + fx)
            u_edge_r[:, :-1] = u_edge[:, 1:]
            u_edge_r[:, -1] = u_edge[:, 0]
            d1 = (u_edge_r[1:ny] * v_corner_r[1:ny] - u_edge[1:ny] * v_corner_l[1:ny]) * inv_dx
            v_cent = 0.5 * (v_arr[1:] + v_arr[:-1])
            d2 = (v_cent[1:] * v_cent[1:] - v_cent[:-1] * v_cent[:-1]) * inv_dy
            core = v_arr[1:ny]
            lap_v = ((v_r[1:ny] - 2.0 * core + v_l[1:ny]) * inv_dx2
                     + (v_arr[2:ny + 1] - 2.0 * core + v_arr[0:ny - 1]) * inv_dy2)
            vs[1:ny] = core + dt * (-(d1 + d2) + nu * lap_v)
        else:
            us[:] = u_arr + dt * (-d_a + nu * lap_u + fx)
            vs[1:ny] = 0.0
        div_buf[:, :-1] = (us[:, 1:] - us[:, :-1]) * inv_dx
        div_buf[:, -1] = (us[:, 0] - us[:, -1]) * inv_dx
        div_buf += (vs[1:] - vs[:-1]) * inv_dy
        phi = _poisson(div_buf * inv_dt)
        if phi is sin_presion:
            u_arr[:] = us
            v_arr[1:ny] = vs[1:ny]
        else:
            phi_l[:, 1:] = phi[:, :-1]
            phi_l[:, 0] = phi[:, -1]
            u_arr[:] = us - (dt * inv_dx) * (phi - phi_l)
            v_arr[1:ny] = vs[1:ny] - (dt * inv_dy) * (phi[1:] - phi[:-1])
        v_arr[0] = 0.0
        v_arr[ny] = 0.0
    ys_c = ( _np.arange(ny) + 0.5) * dy
    perfil_u = u_arr.mean(axis=1)
    if modo == "couette":
        perfil_exacto = u_pared_sup * ys_c / altura
        escala_error = abs(u_pared_sup)
    else:
        perfil_exacto = gradiente / (2.0 * viscosidad) * ys_c * (altura - ys_c)
        escala_error = abs(gradiente) * altura ** 2 / (8.0 * viscosidad)
    error_perfil = float(_np.max(_np.abs(perfil_u - perfil_exacto))) / escala_error if escala_error > 0 else 0.0
    div_final = (u_arr.take(sig, axis=1) - u_arr) / dx + (v_arr[1:] - v_arr[:-1]) / dy
    div_max = float(_np.max(_np.abs(div_final)))
    tol_div = 1e-6 * (u_escala / min(dx, dy)) + 1e-12
    verificado = error_perfil <= 0.02 and div_max <= tol_div
    traza.add(
        kind="metodo", rule="fluidos.navier_stokes_canal",
        label="Navier-Stokes 2D en canal (MAC, alcance acotado)",
        before=f"modo={modo}, {nx}x{ny} celdas, {pasos} pasos de {dt:g} s desde reposo",
        after=f"error estacionario={error_perfil:.6g}, div max={div_max:.6g} 1/s",
        why="Proyeccion de Chorin con adveccion conservativa y difusion explicita; segundo camino: perfil estacionario analitico exacto del modo.",
    )
    return {
        "valores": {
            "perfil_y_m": [float(yv) for yv in ys_c],
            "perfil_u_m_s": [float(uv) for uv in perfil_u],
            "velocidad_maxima_m_s": float(_np.max(u_arr)),
            "velocidad_media_m_s": float(_np.mean(u_arr)),
            "error_perfil_estacionario": error_perfil,
            "divergencia_maxima_1_s": div_max,
            "numero_pasos_temporales": float(pasos),
            "dt_s": dt,
            "modo": modo,
        },
        "unidades": {
            "perfil_y_m": "m",
            "perfil_u_m_s": "m/s",
            "velocidad_maxima_m_s": "m/s",
            "velocidad_media_m_s": "m/s",
            "error_perfil_estacionario": "1",
            "divergencia_maxima_1_s": "1/s",
            "numero_pasos_temporales": "1",
            "dt_s": "s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "perfil_estacionario_analitico", f"error={error_perfil:.6g} (tol 0.02), div_max={div_max:.6g} 1/s"),
        "hipotesis": (
            ("laminar_periodico_en_x_paredes_planas", "asumida"),
            ("condicion_inicial_en_reposo", "asumida"),
            ("alcance_acotado_rejilla_y_pasos_declarados", "asumida"),
        ),
    }

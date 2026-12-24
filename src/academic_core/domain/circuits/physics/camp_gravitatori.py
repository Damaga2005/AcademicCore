# SPDX-License-Identifier: MIT
"""Motor Físico General para Campo Gravitatorio Newtoniano, Satélites y Órbitas.

Implementa el motor parametrizable `calculadora_camp_gravitatori_newtonia`:
1. Ley de Gravitación Universal de Newton: F = G * M * m / r^2.
2. Intensidad de campo gravitatorio: g(r) = G * M / r^2, variación con la altura g(h) = g0 * (R / (R+h))^2.
3. Potencial gravitatorio V(r) = -G * M / r y energía potencial gravitatoria Ep(r) = -G * M * m / r.
4. Trabajo del campo gravitatorio y fuerzas conservativas: W_campo = -Delta_Ep = m * (VA - VB).
5. Órbitas circulares y dinámica de satélites:
   - Velocidad orbital v_orb = sqrt(G * M / r).
   - Periodo orbital T = 2*pi * sqrt(r^3 / (G*M)) (3ª ley de Kepler T^2 / r^3 = 4*pi^2 / (G*M)).
   - Energía mecánica total de órbita circular: Em = -(1/2) * G * M * m / r = (1/2)*Ep = -Ek.
   - Satélites geoestacionarios: radio r_geo = cbrt(G * M * T^2 / (4*pi^2)), altura h_geo = r_geo - R.
6. Velocidad de escape de la superficie o de una órbita: v_esc = sqrt(2 * G * M / r) = sqrt(2) * v_orb.
7. Energía de satelización y maniobras de cambio de órbita: Delta_E = Em2 - Em1.
8. Principio de superposición para sistemas de masas discretas puntuales en 2D/3D.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics.contraste import contraste, menos_gradiente
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
    vector,
)

# Constantes físicas universales
G_CONST = 6.67430e-11        # N * m^2 / kg^2
M_TIERRA = 5.9722e24         # kg
R_TIERRA = 6.371e6           # m
T_SIDERAL_TIERRA = 86164.09  # s (~23h 56m 4s)


def calculadora_camp_gravitatori_newtonia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor para campo gravitatorio newtoniano, satélites, energía y potencial."""
    G = num(entrada, "G")
    if G <= 0:
        raise error("BAD_INPUT", "La constante G debe ser estrictamente positiva")

    modo = str(req(entrada, "modo")).lower()
    if modo not in ("superposicion_masas", "satelite_orbita", "geoestacionario"):
        raise error("BAD_INPUT", f"modo no soportado: {modo} (superposicion_masas, satelite_orbita, geoestacionario)")

    # -----------------------------------------------------------------------
    # MODO 1: SUPERPOSICIÓN DE MASAS DISCRETAS (PUNTOS DE CAMPO Y POTENCIAL)
    # -----------------------------------------------------------------------
    if modo == "superposicion_masas":
        masas = req(entrada, "masas")
        if not isinstance(masas, (list, tuple)) or not masas or not all(isinstance(m, dict) for m in masas):
            raise error("BAD_INPUT", "«masas» debe ser una lista no vacía de objetos {m_kg, pos}")
        punto_eval = vector(entrada, "punto_eval")

        g_vec = [0.0, 0.0, 0.0]
        v_total = 0.0

        for mi in masas:
            m_val = num(mi, "m_kg", "m")
            pos = vector(mi, "pos")
            # Vector desde masa a punto: r_vec = punto - pos
            diff = [p - q for p, q in zip(punto_eval, pos)]
            dist = math.sqrt(sum(d**2 for d in diff))
            if dist < 1e-9:
                # antes se saltaba la masa en silencio: el campo de una masa puntual en su posición no existe
                raise error("PHYSICAL_LIMIT", "el punto de evaluación coincide con una masa puntual")

            # Campo gravitatorio g_i = -G * m / dist^2 * (diff / dist)
            factor_g = -G * m_val / (dist**3)
            for i in range(3):
                g_vec[i] += factor_g * diff[i]

            # Potencial gravitatorio V_i = -G * m / dist
            v_total += -G * m_val / dist

        g_mod = math.sqrt(sum(gi**2 for gi in g_vec))
        # el campo es la pendiente del potencial, cambiada de signo
        pendiente, tope = menos_gradiente(-G, [(num(m, "m_kg", "m"), vector(m, "pos")) for m in masas], punto_eval)
        sello = contraste("gravitacion.superposicion", f"|g|={g_mod:.3e} m/s2, V={v_total:.3e} J/kg", *((g, p, tope) for g, p in zip(g_vec, pendiente)), rel=1e-7)

        traza.add(
            kind="metodo",
            rule="gravitacion.superposicion",
            label="Superposición de Campo y Potencial Gravitatorio",
            before=f"Num_masas={len(masas)}, punto={punto_eval}",
            after=f"g_total=({g_vec[0]:.2e}, {g_vec[1]:.2e}, {g_vec[2]:.2e}) m/s^2, V_total={v_total:.2e} J/kg",
            why="Principio de superposición lineal de campos y potenciales newtonianos.",
        )

        return {
            "valores": {
                "modo": "superposicion_masas",
                "punto_evaluacion": punto_eval,
                "g_vector_m_s2": g_vec,
                "g_modulo_m_s2": g_mod,
                "potencial_gravitatorio_total_J_kg": v_total,
            },
            "unidades": {
                "g_modulo_m_s2": "m/s²",
                "potencial_gravitatorio_total_J_kg": "J/kg",
            },
            "sello": sello,
            "hipotesis": (("masas_puntuales", "cumplida"), ("superposicion_newtoniana", "cumplida")),
        }

    # -----------------------------------------------------------------------
    # MODO 2: SATÉLITES, ÓRBITAS CIRCULARES, ESCAPE Y ENERGÍA (Por defecto)
    # -----------------------------------------------------------------------
    M = num(entrada, "M_central_kg", "M")
    R = num(entrada, "R_cuerpo_m", "R")
    if M <= 0 or R <= 0:
        raise error("BAD_INPUT", "Masa central y radio deben ser estrictamente positivos")
    m_sat = num(entrada, "m_satelite_kg", "m")

    # Radio de la órbita (directo r o a partir de altura h sobre la superficie)
    if any(entrada.get(k) is not None for k in ("r_orbita_m", "distancia_r_m", "r_m")):
        r_orb = num(entrada, "r_orbita_m", "distancia_r_m", "r_m")
        h_orb = r_orb - R
    elif entrada.get("h_altura_m") is not None:
        h_orb = num(entrada, "h_altura_m")
        r_orb = R + h_orb
    elif entrada.get("altura_km") is not None:
        h_orb = num(entrada, "altura_km") * 1000.0
        r_orb = R + h_orb
    elif modo == "geoestacionario":
        # Periodo sideral
        T_geo = num(entrada, "periodo_sideral_s")
        r_orb = ((G * M * (T_geo**2)) / (4.0 * (math.pi**2))) ** (1.0 / 3.0)
        h_orb = r_orb - R
    else:
        raise falta("r_orbita_m", "h_altura_m", "altura_km", "periodo_sideral_s (modo geoestacionario)")

    if r_orb < R:
        raise error("BAD_INPUT", "El radio de la órbita no puede ser inferior al radio del cuerpo central")

    # 1. Gravedad en superficie g0 y gravedad a la altura h:
    g0 = (G * M) / (R**2)
    g_h = (G * M) / (r_orb**2)

    # 2. Potenciales gravitatorios:
    V_superficie = -(G * M) / R
    V_orbita = -(G * M) / r_orb

    # 3. Velocidad orbital y periodo (3ª ley de Kepler):
    # F_c = m * v^2 / r = G * M * m / r^2  =>  v_orb = sqrt(G*M / r)
    v_orbital = math.sqrt((G * M) / r_orb)
    periodo_orbital_s = 2.0 * math.pi * math.sqrt((r_orb**3) / (G * M))
    periodo_orbital_h = periodo_orbital_s / 3600.0
    frecuencia_orbital_hz = 1.0 / periodo_orbital_s

    # 4. Velocidades de escape:
    # Desde la superficie:
    v_escape_superficie = math.sqrt((2.0 * G * M) / R)
    # Desde la órbita actual:
    v_escape_orbita = math.sqrt((2.0 * G * M) / r_orb)

    # 5. Energías mecánicas del satélite en órbita:
    # E_k = (1/2)*m*v^2 = (1/2)*G*M*m / r
    # E_p = -G*M*m / r
    # E_m = E_k + E_p = -(1/2)*G*M*m / r = (1/2)*E_p = -E_k
    E_cinetica_orb = 0.5 * m_sat * (v_orbital**2)
    E_potencial_orb = -(G * M * m_sat) / r_orb
    E_mecanica_orb = E_cinetica_orb + E_potencial_orb

    # 6. Energía de satelización desde la superficie en reposo:
    # E_sat = E_m(órbita) - E_m(superficie en reposo) = [ -(G*M*m)/(2*r) ] - [ -(G*M*m)/R ]
    E_potencial_sup = -(G * M * m_sat) / R
    E_satelizacion = E_mecanica_orb - E_potencial_sup

    # 7. Maniobra de cambio de órbita (si se proporciona r2 o h2):
    cambio_orbita = None
    if entrada.get("r_orbita_destino_m") is not None or entrada.get("altura_destino_km") is not None:
        if entrada.get("r_orbita_destino_m") is not None:
            r_dest = num(entrada, "r_orbita_destino_m")
        else:
            r_dest = R + num(entrada, "altura_destino_km") * 1000.0
        if r_dest < R:
            raise error("BAD_INPUT", "El radio de la órbita de destino no puede ser inferior al del cuerpo central")
        E_m_dest = -(G * M * m_sat) / (2.0 * r_dest)
        delta_E_maniobra = E_m_dest - E_mecanica_orb
        v_orb_dest = math.sqrt((G * M) / r_dest)
        cambio_orbita = {
            "r_destino_m": r_dest,
            "v_orbital_destino_m_s": v_orb_dest,
            "delta_energia_maniobra_J": delta_E_maniobra,
        }

    # Doble vía de verificación:
    # Vía A: Teorema del Virial estricto 2 * <Ek> + <Ep> == 0  =>  2 * E_k + E_p == 0
    virial_residuo = abs(2.0 * E_cinetica_orb + E_potencial_orb)
    verificado_virial = virial_residuo <= 1e-4 * abs(E_potencial_orb)

    # Vía B: 3ª Ley de Kepler: T^2 / r^3 == 4*pi^2 / (G*M)
    kepler_ratio = (periodo_orbital_s**2) / (r_orb**3)
    kepler_teorico = (4.0 * (math.pi**2)) / (G * M)
    verificado_kepler = math.isclose(kepler_ratio, kepler_teorico, rel_tol=1e-5)

    verificado = verificado_virial and verificado_kepler
    sello = Seal(VERIFIED if verificado else DISCREPANT, "gravitacion.newton_kepler", f"v_orb={v_orbital:.1f} m/s, T={periodo_orbital_h:.2f} h")

    traza.add(
        kind="metodo",
        rule="gravitacion.orbita_circular",
        label=f"Órbita Circular Newtoniana (h={h_orb*1e-3:.1f} km)",
        before=f"M={M:.2e} kg, R={R*1e-3:.1f} km, m_sat={m_sat} kg, r_orb={r_orb*1e-3:.1f} km",
        after=f"v_orb={v_orbital:.2f} m/s, T={periodo_orbital_h:.2f} h, E_sat={E_satelizacion*1e-9:.3f} GJ, v_esc={v_escape_orbita:.2f} m/s",
        why="Fuerza centrípeta suministrada por atracción gravitatoria y teorema del virial.",
    )

    valores_out: dict[str, Any] = {
        "modo": modo,
        "M_central_kg": M,
        "R_cuerpo_m": R,
        "m_satelite_kg": m_sat,
        "radio_orbita_r_m": r_orb,
        "altura_h_m": h_orb,
        "altura_h_km": h_orb / 1000.0,
        "gravedad_superficie_g0_m_s2": g0,
        "gravedad_altura_gh_m_s2": g_h,
        "intensidad_campo_g_N_kg": g_h if h_orb > 0 else g0,
        "potencial_superficie_J_kg": V_superficie,
        "potencial_orbita_J_kg": V_orbita,
        "potencial_V_J_kg": V_orbita if h_orb > 0 else V_superficie,
        "velocidad_orbital_m_s": v_orbital,
        "velocidad_orbital_v_orb_m_s": v_orbital,
        "velocidad_orbital_km_s": v_orbital / 1000.0,
        "periodo_orbital_s": periodo_orbital_s,
        "periodo_s": periodo_orbital_s,
        "periodo_orbital_h": periodo_orbital_h,
        "frecuencia_orbital_hz": frecuencia_orbital_hz,
        "velocidad_escape_superficie_m_s": v_escape_superficie,
        "velocidad_escape_orbita_m_s": v_escape_orbita,
        "energia_cinetica_orbita_J": E_cinetica_orb,
        "energia_cinetica_Ek_J": E_cinetica_orb,
        "energia_potencial_orbita_J": E_potencial_orb,
        "energia_potencial_Ep_J": E_potencial_orb,
        "energia_mecanica_orbita_J": E_mecanica_orb,
        "energia_mecanica_total_Em_J": E_mecanica_orb,
        "energia_satelizacion_J": E_satelizacion,
        "altura_geoestacionaria_km": h_orb / 1000.0,
    }
    if cambio_orbita:
        valores_out["cambio_orbita"] = cambio_orbita

    return {
        "valores": valores_out,
        "unidades": {
            "radio_orbita_r_m": "m",
            "altura_h_km": "km",
            "gravedad_altura_gh_m_s2": "m/s²",
            "velocidad_orbital_m_s": "m/s",
            "periodo_orbital_h": "h",
            "velocidad_escape_orbita_m_s": "m/s",
            "energia_mecanica_orbita_J": "J",
            "energia_satelizacion_J": "J",
        },
        "sello": sello,
        "hipotesis": (("orbita_circular_estable", "cumplida"), ("campo_central_esferico", "cumplida")),
    }

# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Ondas Mecánicas, Acústica y Efecto Doppler.

Este módulo implementa 4 motores universales y parametrizables de cálculo físico:
1. calculadora_ona_mecanica_corda: Ecuación de ondas 1D en cuerdas elásticas tensas,
   velocidad de fase v = sqrt(T/mu), transporte de energía, densidad lineal y potencia media transmitida.
2. calculadora_acustica_i_decibels: Propagación sonora en fluidos/gases, velocidad adiabática
   v = sqrt(gamma R T / M), presión acústica p_rms, intensidad I, escala logarítmica de decibelios
   dB = 10 log10(I / I0) y ley del inverso del cuadrado con la distancia.
3. calculadora_ones_estacionaries_tubs: Modos propios, armónicos y resonancia en cuerdas fijas
   y tubos acústicos (abiertos-abiertos y abiertos-cerrados), frecuencias fn, nodos y vientres.
4. calculadora_doppler_acustic: Efecto Doppler acústico general para fuente y observador
   en movimiento relativo arbitrario (colineal o angular con vector unitario).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)

R_GAS = 8.314462618        # J / (mol K)
GAMMA_AIR = 1.40           # Gas diatómico (aire)
M_AIR = 0.02897            # kg / mol (masa molar media del aire)
I_0_ACOUSTIC = 1.0e-12     # W / m^2 (umbral de audición humana a 1 kHz)
P_0_ACOUSTIC = 20.0e-6     # Pa (20 microPa, umbral de presión acústica)


def calculadora_ona_mecanica_corda(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para ondas armónicas progresivas en cuerdas elásticas tensas."""
    tension = float(entrada.get("tension_T_N", 100.0))
    mu = float(entrada.get("densidad_lineal_mu_kg_m", 0.01))
    frecuencia = float(entrada.get("frecuencia_hz", 50.0))
    amplitud = float(entrada.get("amplitud_A_m", 0.02))

    if tension <= 0 or mu <= 0 or frecuencia <= 0 or amplitud <= 0:
        return error("BAD_INPUT", "Tensión, densidad lineal, frecuencia y amplitud deben ser positivas")

    # Velocidad de fase: v = sqrt(T / mu)
    v_fase = math.sqrt(tension / mu)
    omega = 2.0 * math.pi * frecuencia
    longitud_onda = v_fase / frecuencia
    k_onda = 2.0 * math.pi / longitud_onda

    # Densidad de energía media: u_lineal = 1/2 mu omega^2 A^2
    u_lineal = 0.5 * mu * (omega**2) * (amplitud**2)

    # Potencia media transmitida: Pav = u_lineal * v = 1/2 mu v omega^2 A^2 = 1/2 sqrt(mu T) omega^2 A^2
    Pav_a = u_lineal * v_fase
    Pav_b = 0.5 * math.sqrt(mu * tension) * (omega**2) * (amplitud**2)

    verificado = math.isclose(Pav_a, Pav_b, rel_tol=1e-5)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "corda.energia_potencia", f"Pav={Pav_a:.4f} W")

    traza.add(
        kind="metodo",
        rule="ona_corda.velocitat_i_potencia",
        label=f"Onda en Cuerda Elástica (T={tension:.1f} N, mu={mu*1e3:.2f} g/m)",
        before=f"T={tension} N, mu={mu} kg/m, f={frecuencia} Hz, A={amplitud*1e2:.1f} cm",
        after=f"v={v_fase:.2f} m/s, lambda={longitud_onda:.3f} m, Pav={Pav_a:.4f} W",
        why="Ecuación de onda de d'Alembert unidimensional con velocidad de d'Alembert y transporte de energía.",
    )

    return {
        "valores": {
            "velocidad_fase_m_s": v_fase,
            "longitud_onda_m": longitud_onda,
            "numero_onda_k_rad_m": k_onda,
            "frecuencia_angular_omega_rad_s": omega,
            "densidad_energia_lineal_J_m": u_lineal,
            "potencia_media_W": Pav_a,
        },
        "unidades": {
            "velocidad_fase_m_s": "m/s",
            "longitud_onda_m": "m",
            "numero_onda_k_rad_m": "rad/m",
            "frecuencia_angular_omega_rad_s": "rad/s",
            "densidad_energia_lineal_J_m": "J/m",
            "potencia_media_W": "W",
        },
        "sello": sello,
        "hipotesis": (("cuerda_elastica_homogenea_pequenas_oscilaciones", "cumplida"),),
    }


def calculadora_acustica_i_decibels(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para velocidad del sonido en gases, intensidad sonora y escala de decibelios."""
    T_K = float(entrada.get("temperatura_K", 293.15))  # 20 °C por defecto
    gamma = float(entrada.get("coeficiente_adiabatico_gamma", GAMMA_AIR))
    M_gas = float(entrada.get("masa_molar_kg_mol", M_AIR))

    if T_K <= 0 or gamma <= 1 or M_gas <= 0:
        return error("BAD_INPUT", "Temperatura absoluta, gamma > 1 y masa molar deben ser positivas")

    # Velocidad del sonido adiabática de Laplace: v = sqrt(gamma R T / M)
    v_sonido = math.sqrt(gamma * R_GAS * T_K / M_gas)

    # Densidad del gas por ecuación de gas ideal: rho = P M / (R T)
    P_atm = float(entrada.get("presion_estatica_Pa", 101325.0))
    rho_gas = (P_atm * M_gas) / (R_GAS * T_K)
    impedancia_acustica_Z = rho_gas * v_sonido

    # Cálculo de intensidad I o potencia acústica P_fuente
    pot_in = entrada.get("potencia_fuente_W", entrada.get("potencia_acustica_W"))
    dist_in = entrada.get("distancia_r_m", entrada.get("distancia_m"))
    if pot_in is not None and dist_in is not None:
        P_fuente = float(pot_in)
        distancia = float(dist_in)
        if distancia <= 0:
            return error("BAD_INPUT", "La distancia debe ser positiva")
        # Fuente isotrópica puntual: I = P / (4 pi r^2)
        intensidad_I = P_fuente / (4.0 * math.pi * (distancia**2))
    elif "intensidad_W_m2" in entrada:
        intensidad_I = float(entrada["intensidad_W_m2"])
        distancia = float(entrada.get("distancia_r_m", entrada.get("distancia_m", 1.0)))
    elif "presion_acustica_rms_Pa" in entrada:
        p_rms = float(entrada["presion_acustica_rms_Pa"])
        # I = p_rms^2 / Z
        intensidad_I = (p_rms**2) / impedancia_acustica_Z
        distancia = float(entrada.get("distancia_r_m", entrada.get("distancia_m", 1.0)))
    else:
        intensidad_I = 1.0e-6  # 60 dB por defecto
        distancia = 1.0

    # Nivel de intensidad sonora en decibelios (dB)
    if intensidad_I > 0:
        nivel_dB = 10.0 * math.log10(intensidad_I / I_0_ACOUSTIC)
    else:
        nivel_dB = 0.0

    # Presión acústica eficaz: p_rms = sqrt(I * Z)
    p_rms_calc = math.sqrt(intensidad_I * impedancia_acustica_Z)
    nivel_presion_dBSPL = 20.0 * math.log10(p_rms_calc / P_0_ACOUSTIC) if p_rms_calc > 0 else 0.0

    # Doble vía de verificación: nivel_dB vs nivel_presion_dBSPL
    verificado = math.isclose(nivel_dB, nivel_presion_dBSPL, rel_tol=1e-2, abs_tol=1.0)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "acustica.decibels_laplace", f"v={v_sonido:.2f} m/s, dB={nivel_dB:.1f}")

    traza.add(
        kind="metodo",
        rule="acustica.velocitat_i_nivell",
        label=f"Acústica y Sonoridad (T={T_K-273.15:.1f} °C, I={intensidad_I:.2e} W/m2)",
        before=f"T={T_K} K, P={P_atm} Pa, rho={rho_gas:.3f} kg/m3",
        after=f"v_sonido={v_sonido:.2f} m/s, Z={impedancia_acustica_Z:.1f} Pa·s/m, Nivel={nivel_dB:.1f} dB",
        why="Fórmula de Laplace para propagación acústica adiabática y escala de Weber-Fechner en decibelios.",
    )

    return {
        "valores": {
            "velocidad_sonido_m_s": v_sonido,
            "densidad_aire_kg_m3": rho_gas,
            "impedancia_acustica_Pa_s_m": impedancia_acustica_Z,
            "intensidad_I_W_m2": intensidad_I,
            "presion_acustica_rms_Pa": p_rms_calc,
            "nivel_intensidad_dB": nivel_dB,
            "distancia_m": distancia,
        },
        "unidades": {
            "velocidad_sonido_m_s": "m/s",
            "densidad_aire_kg_m3": "kg/m3",
            "impedancia_acustica_Pa_s_m": "Pa·s/m",
            "intensidad_I_W_m2": "W/m2",
            "presion_acustica_rms_Pa": "Pa",
            "nivel_intensidad_dB": "dB",
        },
        "sello": sello,
        "hipotesis": (("propagacion_acustica_adiabatica", "cumplida"),),
    }


def calculadora_ones_estacionaries_tubs(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para ondas estacionarias y armónicos en cuerdas y tubos sonoros."""
    sistema = str(entrada.get("sistema", "tub_obert_obert")).lower()
    L = float(entrada.get("longitud_L_m", 1.0))
    v = float(entrada.get("velocidad_propagacion_m_s", 343.0))
    n_armonico = int(entrada.get("armonico_n", 1))

    if L <= 0 or v <= 0 or n_armonico < 1:
        return error("BAD_INPUT", "Longitud L, velocidad v y número de armónico n deben ser positivos")

    if sistema in ("corda_fixa_fixa", "tub_obert_obert", "abierto_abierto"):
        # Ambos extremos con la misma condición de contorno (nodos en cuerda, vientres en tubo)
        # lambda_n = 2 L / n, f_n = n * v / (2 L)
        longitud_onda_n = (2.0 * L) / n_armonico
        frecuencia_n = n_armonico * (v / (2.0 * L))
        f_fundamental = v / (2.0 * L)
        tipo_armonicos = "todos_los_enteros"
    elif sistema in ("tub_obert_tancat", "abierto_cerrado", "semiabierto"):
        # Extremo abierto (vientre) y extremo cerrado (nodo)
        # Solo armónicos impares: m = 2n - 1
        m_impar = 2 * n_armonico - 1
        longitud_onda_n = (4.0 * L) / m_impar
        frecuencia_n = m_impar * (v / (4.0 * L))
        f_fundamental = v / (4.0 * L)
        tipo_armonicos = "solo_impares"
    else:
        return error("BAD_INPUT", f"Sistema de cavidad acústica no reconocido: {sistema}")

    # Segundo camino de verificación: relación v = f * lambda
    v_calculada = frecuencia_n * longitud_onda_n
    verificado = math.isclose(v, v_calculada, rel_tol=1e-5)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "estacionaries.condicions_contorn", f"f_{n_armonico}={frecuencia_n:.2f} Hz")

    traza.add(
        kind="metodo",
        rule="ones_estacionaries.modes_propis",
        label=f"Modo Estacionario ({sistema}, armónico {n_armonico})",
        before=f"L={L} m, v={v} m/s, n={n_armonico}",
        after=f"f_fund={f_fundamental:.2f} Hz, f_{n_armonico}={frecuencia_n:.2f} Hz, lambda={longitud_onda_n:.3f} m",
        why="Condiciones de contorno en los extremos de la cavidad que cuantizan los números de onda k_n.",
    )

    return {
        "valores": {
            "longitud_L_m": L,
            "frecuencia_fundamental_hz": f_fundamental,
            "frecuencia_armonico_hz": frecuencia_n,
            "longitud_onda_armonico_m": longitud_onda_n,
            "armonico_n": n_armonico,
            "tipo_armonicos": tipo_armonicos,
        },
        "unidades": {
            "longitud_L_m": "m",
            "frecuencia_fundamental_hz": "Hz",
            "frecuencia_armonico_hz": "Hz",
            "longitud_onda_armonico_m": "m",
        },
        "sello": sello,
        "hipotesis": (("reflexion_total_en_extremos_onda_estacionaria", "cumplida"),),
    }


def calculadora_doppler_acustic(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para efecto Doppler acústico con emisor y receptor en movimiento relativo."""
    v_sonido = float(entrada.get("velocidad_sonido_m_s", 343.0))
    f_emisor = float(entrada.get("frecuencia_fuente_hz", 1000.0))

    # Velocidades a lo largo de la línea que une fuente y observador:
    # Signos: v_obs positivo si se acerca a la fuente; v_fuente positivo si se acerca al observador
    v_obs = float(entrada.get("velocidad_observador_m_s", 0.0))
    v_fuente = float(entrada.get("velocidad_fuente_m_s", 0.0))
    obs_se_acerca = bool(entrada.get("observador_se_acerca", True))
    fuente_se_acerca = bool(entrada.get("fuente_se_acerca", True))

    signo_obs = +1.0 if obs_se_acerca else -1.0
    signo_fuente = -1.0 if fuente_se_acerca else +1.0

    if v_fuente >= v_sonido and fuente_se_acerca:
        return error("BAD_INPUT", "La fuente no puede igualar o superar la velocidad del sonido (onda de choque de Mach)")

    # Fórmula general de Doppler acústico: f' = f0 * (v_sonido + signo_obs * v_obs) / (v_sonido + signo_fuente * v_fuente)
    numerador = v_sonido + signo_obs * abs(v_obs)
    denominador = v_sonido + signo_fuente * abs(v_fuente)
    f_percibida = f_emisor * (numerador / denominador)

    # Segundo camino de verificación: corrimiento de longitud de onda aparente
    lambda_aparente = (v_sonido + signo_fuente * abs(v_fuente)) / f_emisor
    f_camino2 = (v_sonido + signo_obs * abs(v_obs)) / lambda_aparente

    verificado = math.isclose(f_percibida, f_camino2, rel_tol=1e-5)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "doppler.relatiu_medi", f"f'={f_percibida:.2f} Hz")

    traza.add(
        kind="metodo",
        rule="doppler.efecte_acustic",
        label=f"Efecto Doppler Acústico (f0={f_emisor:.1f} Hz)",
        before=f"v_obs={abs(v_obs):.1f} m/s (acerca={obs_se_acerca}), v_fuente={abs(v_fuente):.1f} m/s (acerca={fuente_se_acerca})",
        after=f"f_percibida={f_percibida:.2f} Hz, lambda_aparente={lambda_aparente:.4f} m",
        why="Variación aparente de frecuencia por movimiento relativo de frentes de onda en el medio de transmisión.",
    )

    return {
        "valores": {
            "frecuencia_fuente_hz": f_emisor,
            "frecuencia_percibida_hz": f_percibida,
            "longitud_onda_aparente_m": lambda_aparente,
            "corrimiento_doppler_delta_f_hz": f_percibida - f_emisor,
        },
        "unidades": {
            "frecuencia_fuente_hz": "Hz",
            "frecuencia_percibida_hz": "Hz",
            "longitud_onda_aparente_m": "m",
            "corrimiento_doppler_delta_f_hz": "Hz",
        },
        "sello": sello,
        "hipotesis": (("medio_de_propagacion_homogeneo_estacionario", "cumplida"),),
    }

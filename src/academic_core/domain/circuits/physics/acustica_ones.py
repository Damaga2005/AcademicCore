# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Ondas Mecánicas, Acústica y Efecto Doppler.

Este módulo implementa 4 motores parametrizables de cálculo físico:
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

from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    falta,
    num,
    req,
)

from academic_core.domain.circuits.physics.constantes import valor as _cte
R_GAS = _cte("R")        # J / (mol K)
I_0_ACOUSTIC = 1.0e-12     # W / m^2 (umbral de audición humana a 1 kHz)
P_0_ACOUSTIC = 20.0e-6     # Pa (20 microPa, umbral de presión acústica)
SISTEMAS_AMBOS_IGUALES = ("corda_fixa_fixa", "corda_tensada", "tub_obert_obert", "abierto_abierto")
SISTEMAS_ABIERTO_CERRADO = ("tub_obert_tancat", "abierto_cerrado", "semiabierto")


from academic_core.domain.circuits.physics.graficas import grafica_xy as _grafica_xy, muestrear as _muestrear, serie_xy as _serie_xy
def _hay(entrada: dict[str, Any], *claves: str) -> bool:
    return any(entrada.get(c) is not None for c in claves)


def _entero_positivo(entrada: dict[str, Any], clave: str) -> int:
    x = num(entrada, clave)
    if x < 1 or x != int(x):
        raise error("BAD_INPUT", f"«{clave}» debe ser un entero positivo, llegó {x}")
    return int(x)


def _booleano(entrada: dict[str, Any], clave: str) -> bool:
    v = req(entrada, clave)
    if not isinstance(v, bool):
        raise error("BAD_INPUT", f"«{clave}» debe ser true o false, llegó {v!r}")
    return v


def calculadora_ona_mecanica_corda(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para ondas armónicas progresivas en cuerdas elásticas tensas."""
    tension = num(entrada, "tension_T_N")
    mu = num(entrada, "densidad_lineal_mu_kg_m")
    frecuencia = num(entrada, "frecuencia_hz")
    amplitud = num(entrada, "amplitud_A_m")

    if tension <= 0 or mu <= 0 or frecuencia <= 0 or amplitud <= 0:
        raise error("BAD_INPUT", "Tensión, densidad lineal, frecuencia y amplitud deben ser positivas")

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

    _xs_g, _ys_g = _muestrear(lambda x: amplitud * math.sin(k_onda * x), 0.0, 3.0 * longitud_onda)
    grafica_ona = _grafica_xy([_serie_xy("y(x)", _xs_g, _ys_g)], "x (m)", "y (m)", "Onda en la cuerda en t=0 (tres longitudes de onda)")

    return {
        "grafica": grafica_ona,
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


def _niveles_fuente_puntual(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Fuente puntual isótropa: potencia, intensidad y nivel a una distancia; n fuentes iguales suman intensidad."""
    r = num(entrada, "distancia_m")
    n = _entero_positivo(entrada, "numero_fuentes") if _hay(entrada, "numero_fuentes") else 1
    if r <= 0:
        raise error("BAD_INPUT", "La distancia debe ser positiva")
    if _hay(entrada, "potencia_acustica_W"):
        P = num(entrada, "potencia_acustica_W")
    elif _hay(entrada, "nivel_referencia_dB"):  # nivel medido de una fuente a distancia_referencia_m
        r0 = num(entrada, "distancia_referencia_m")
        if r0 <= 0:
            raise error("BAD_INPUT", "La distancia de referencia debe ser positiva")
        P = I_0_ACOUSTIC * 10.0 ** (num(entrada, "nivel_referencia_dB") / 10.0) * 4.0 * math.pi * r0 ** 2
    else:
        raise falta("potencia_acustica_W", "nivel_referencia_dB (con distancia_referencia_m)")
    if P <= 0:
        raise error("BAD_INPUT", "La potencia acústica debe ser positiva")
    I = n * P / (4.0 * math.pi * r ** 2)
    L = 10.0 * math.log10(I / I_0_ACOUSTIC)
    ida_vuelta = abs(I_0_ACOUSTIC * 10.0 ** (L / 10.0) * 4.0 * math.pi * r ** 2 / n - P) <= 1e-9 * P
    traza.add(kind="metodo", rule="acustica.fuente_puntual", label="Fuente puntual isótropa",
              before=f"P={P:.3g} W, r={r} m, n={n}", after=f"I={I:.3g} W/m2, L={L:.1f} dB",
              why="Conservación de la potencia sobre esferas; las intensidades de fuentes incoherentes se suman.")
    return {
        "valores": {"potencia_acustica_W": P, "intensidad_I_W_m2": I, "nivel_intensidad_dB": L, "distancia_m": r},
        "unidades": {"potencia_acustica_W": "W", "intensidad_I_W_m2": "W/m2", "nivel_intensidad_dB": "dB",
                     "distancia_m": "m"},
        "sello": Seal(VERIFIED if ida_vuelta else DISCREPANT, "acustica.fuente_puntual", f"dB={L:.1f}"),
        "hipotesis": (("fuente_puntual_isotropa_sin_absorcion", "cumplida"),),
    }


def calculadora_acustica_i_decibels(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para velocidad del sonido en gases, intensidad sonora y escala de decibelios."""
    # Problemas solo de niveles: sin datos del gas no hay velocidad, impedancia ni presión eficaz
    if not _hay(entrada, "temperatura_K", "coeficiente_adiabatico_gamma", "masa_molar_kg_mol", "presion_estatica_Pa"):
        return _niveles_fuente_puntual(entrada, traza)
    T_K = num(entrada, "temperatura_K")
    gamma = num(entrada, "coeficiente_adiabatico_gamma")
    M_gas = num(entrada, "masa_molar_kg_mol")

    if T_K <= 0 or gamma <= 1 or M_gas <= 0:
        raise error("BAD_INPUT", "Temperatura absoluta, gamma > 1 y masa molar deben ser positivas")

    # Velocidad del sonido adiabática de Laplace: v = sqrt(gamma R T / M)
    v_sonido = math.sqrt(gamma * R_GAS * T_K / M_gas)

    # Densidad del gas por ecuación de gas ideal: rho = P M / (R T)
    P_atm = num(entrada, "presion_estatica_Pa")
    if P_atm <= 0:
        raise error("BAD_INPUT", "La presión estática debe ser positiva")
    rho_gas = (P_atm * M_gas) / (R_GAS * T_K)
    impedancia_acustica_Z = rho_gas * v_sonido

    # Cálculo de intensidad I o potencia acústica P_fuente
    # (con intensidad o presión dadas, la distancia es opcional y solo se devuelve si se da)
    distancia = None
    if _hay(entrada, "distancia_r_m", "distancia_m"):
        distancia = num(entrada, "distancia_r_m", "distancia_m")
        if distancia <= 0:
            raise error("BAD_INPUT", "La distancia debe ser positiva")
    if _hay(entrada, "potencia_fuente_W", "potencia_acustica_W") and distancia is not None:
        P_fuente = num(entrada, "potencia_fuente_W", "potencia_acustica_W")
        # Fuente isotrópica puntual: I = P / (4 pi r^2)
        intensidad_I = P_fuente / (4.0 * math.pi * (distancia**2))
    elif _hay(entrada, "intensidad_W_m2"):
        intensidad_I = num(entrada, "intensidad_W_m2")
    elif _hay(entrada, "presion_acustica_rms_Pa"):
        p_rms = num(entrada, "presion_acustica_rms_Pa")
        # I = p_rms^2 / Z
        intensidad_I = (p_rms**2) / impedancia_acustica_Z
    else:
        raise falta("potencia_fuente_W (con distancia_r_m)", "intensidad_W_m2", "presion_acustica_rms_Pa")

    # Nivel de intensidad sonora en decibelios (dB): log10 exige I > 0
    if intensidad_I <= 0:
        raise error("BAD_INPUT", "La intensidad sonora debe ser positiva para expresarla en dB")
    nivel_dB = 10.0 * math.log10(intensidad_I / I_0_ACOUSTIC)

    # Presión acústica eficaz: p_rms = sqrt(I * Z)
    p_rms_calc = math.sqrt(intensidad_I * impedancia_acustica_Z)
    nivel_presion_dBSPL = 20.0 * math.log10(p_rms_calc / P_0_ACOUSTIC)

    # Doble vía de verificación: los dos niveles difieren exactamente en 10·log10(Z·I0/p0²), que solo es
    # casi 0 con aire a temperatura ambiente (antes se exigía que coincidieran a 1 dB en cualquier gas)
    salto_dB = 10.0 * math.log10(impedancia_acustica_Z * I_0_ACOUSTIC / P_0_ACOUSTIC**2)
    verificado = math.isclose(nivel_presion_dBSPL, nivel_dB + salto_dB, rel_tol=1e-9, abs_tol=1e-9)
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
            **({"distancia_m": distancia} if distancia is not None else {}),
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
    sistema = str(req(entrada, "sistema")).lower()
    if sistema not in SISTEMAS_AMBOS_IGUALES + SISTEMAS_ABIERTO_CERRADO:
        raise error("BAD_INPUT", f"Sistema de cavidad acústica no reconocido: {sistema}")
    L = num(entrada, "longitud_L_m")
    propias, unidades_propias = {}, {}
    if sistema == "corda_tensada":                           # la velocidad sale de la tensión y de la masa por metro
        tension, masa = num(entrada, "tension_N"), num(entrada, "masa_cuerda_kg")
        if tension <= 0 or masa <= 0 or L <= 0:
            raise error("BAD_INPUT", "La tensión, la masa y la longitud de la cuerda deben ser positivas")
        v = math.sqrt(tension * L / masa)
        propias = {"densidad_lineal_kg_m": masa / L, "velocidad_propagacion_m_s": v}
        unidades_propias = {"densidad_lineal_kg_m": "kg/m", "velocidad_propagacion_m_s": "m/s"}
    elif entrada.get("velocidad_propagacion_m_s") is None and _hay(entrada, "velocidad_sonido_0C_m_s"):
        T = num(entrada, "temperatura_C") + 273.15  # v(T) = v0 sqrt(T / 273,15 K)
        if T <= 0:
            raise error("BAD_INPUT", "La temperatura está por debajo del cero absoluto")
        v = num(entrada, "velocidad_sonido_0C_m_s") * math.sqrt(T / 273.15)
    else:
        v = num(entrada, "velocidad_propagacion_m_s")
    n_armonico = _entero_positivo(entrada, "armonico_n")

    if L <= 0 or v <= 0 or n_armonico < 1:
        raise error("BAD_INPUT", "Longitud L, velocidad v y número de armónico n deben ser positivos")

    if sistema in SISTEMAS_AMBOS_IGUALES:
        # Ambos extremos con la misma condición de contorno (nodos en cuerda, vientres en tubo)
        # lambda_n = 2 L / n, f_n = n * v / (2 L)
        longitud_onda_n = (2.0 * L) / n_armonico
        frecuencia_n = n_armonico * (v / (2.0 * L))
        f_fundamental = v / (2.0 * L)
        tipo_armonicos = "todos_los_enteros"
    elif sistema in SISTEMAS_ABIERTO_CERRADO:
        # Extremo abierto (vientre) y extremo cerrado (nodo)
        # Solo armónicos impares: m = 2n - 1
        m_impar = 2 * n_armonico - 1
        longitud_onda_n = (4.0 * L) / m_impar
        frecuencia_n = m_impar * (v / (4.0 * L))
        f_fundamental = v / (4.0 * L)
        tipo_armonicos = "solo_impares"
    else:
        raise error("BAD_INPUT", f"Sistema de cavidad acústica no reconocido: {sistema}")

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
            **propias,
            "frecuencia_fundamental_hz": f_fundamental,
            "frecuencia_armonico_hz": frecuencia_n,
            "longitud_onda_armonico_m": longitud_onda_n,
            "armonico_n": n_armonico,
            "tipo_armonicos": tipo_armonicos,
        },
        "unidades": {
            "longitud_L_m": "m",
            **unidades_propias,
            "frecuencia_fundamental_hz": "Hz",
            "frecuencia_armonico_hz": "Hz",
            "longitud_onda_armonico_m": "m",
        },
        "sello": sello,
        "hipotesis": (("reflexion_total_en_extremos_onda_estacionaria", "cumplida"),),
    }


def calculadora_doppler_acustic(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para efecto Doppler acústico con emisor y receptor en movimiento relativo."""
    v_sonido = num(entrada, "velocidad_sonido_m_s")
    f_emisor = num(entrada, "frecuencia_fuente_hz")
    if v_sonido <= 0 or f_emisor <= 0:
        raise error("BAD_INPUT", "La velocidad del sonido y la frecuencia de la fuente deben ser positivas")

    # Velocidades a lo largo de la línea que une fuente y observador:
    # Signos: v_obs positivo si se acerca a la fuente; v_fuente positivo si se acerca al observador
    # (el sentido solo se pide si esa velocidad no es nula: en reposo no influye)
    v_obs = num(entrada, "velocidad_observador_m_s")
    v_fuente = num(entrada, "velocidad_fuente_m_s")
    obs_se_acerca = _booleano(entrada, "observador_se_acerca") if v_obs != 0 else False
    fuente_se_acerca = _booleano(entrada, "fuente_se_acerca") if v_fuente != 0 else False

    signo_obs = +1.0 if obs_se_acerca else -1.0
    signo_fuente = -1.0 if fuente_se_acerca else +1.0

    if v_fuente >= v_sonido and fuente_se_acerca:
        raise error("BAD_INPUT", "La fuente no puede igualar o superar la velocidad del sonido (onda de choque de Mach)")

    # Fórmula general de Doppler acústico: f' = f0 * (v_sonido + signo_obs * v_obs) / (v_sonido + signo_fuente * v_fuente)
    numerador = v_sonido + signo_obs * abs(v_obs)
    denominador = v_sonido + signo_fuente * abs(v_fuente)
    if numerador <= 0:
        raise error("BAD_INPUT", "El observador se aleja a la velocidad del sonido o más: la onda no lo alcanza")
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

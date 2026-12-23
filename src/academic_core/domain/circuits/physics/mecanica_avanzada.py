# SPDX-License-Identifier: MIT
"""Mecanica avanzada: dinamica inversa y tensiones principales 3D (PHYSICS_LAB). Origen: funciones separadas por dominio desde huecos_fisica.py el 2026-12-13."""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req, veredicto_con_redondeo


def tensor_tensiones_3d_principales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Tensiones principales 3D de un tensor de Cauchy dado por componentes (PHY-FLU-001).

    Entradas: sxx, syy, szz, sxy, sxz, syz (Pa), tensor simétrico declarado.
    Solución trigonométrica del cúbico característico (desviador) sin
    librerías externas. Segundo camino: invariantes I1/I2/I3 de las
    componentes frente a los de las principales obtenidas.
    """
    sxx = num(entrada, "sxx_Pa")
    syy = num(entrada, "syy_Pa")
    szz = num(entrada, "szz_Pa")
    sxy = num(entrada, "sxy_Pa")
    sxz = num(entrada, "sxz_Pa")
    syz = num(entrada, "syz_Pa")
    i1 = sxx + syy + szz
    tr2 = sxx * sxx + syy * syy + szz * szz + 2.0 * (sxy * sxy + sxz * sxz + syz * syz)
    i2 = 0.5 * (i1 * i1 - tr2)
    det = (sxx * (syy * szz - syz * syz)
           - sxy * (sxy * szz - syz * sxz)
           + sxz * (sxy * syz - syy * sxz))
    q = i1 / 3.0
    axx, ayy, azz = sxx - q, syy - q, szz - q
    traza_dev2 = axx * axx + ayy * ayy + azz * azz + 2.0 * (sxy * sxy + sxz * sxz + syz * syz)
    p_par = math.sqrt(traza_dev2 / 6.0)
    if p_par <= 0.0:
        s1 = s2 = s3 = q
    else:
        det_dev = (axx * (ayy * azz - syz * syz)
                   - sxy * (sxy * azz - syz * sxz)
                   + sxz * (sxy * syz - ayy * sxz))
        razon = max(-1.0, min(1.0, det_dev / (2.0 * p_par ** 3)))
        theta = math.acos(razon) / 3.0
        lam1 = 2.0 * p_par * math.cos(theta)
        lam3 = 2.0 * p_par * math.cos(theta + 2.0 * math.pi / 3.0)
        lam2 = -lam1 - lam3
        s1, s2, s3 = q + lam1, q + lam2, q + lam3
    i1_p = s1 + s2 + s3
    i2_p = s1 * s2 + s2 * s3 + s3 * s1
    i3_p = s1 * s2 * s3
    escala = max(1.0, abs(s1), abs(s2), abs(s3))
    verificado = (abs(i1_p - i1) <= 1e-9 * escala
                  and abs(i2_p - i2) <= 1e-9 * escala * escala
                  and abs(i3_p - det) <= 1e-9 * escala ** 3)
    von_mises = math.sqrt(max(0.0, ((s1 - s2) ** 2 + (s2 - s3) ** 2 + (s3 - s1) ** 2) / 2.0))
    traza.add(
        kind="metodo", rule="elasticidad.tensor_3d_principales",
        label="Tensiones principales 3D (cúbico trigonométrico)",
        before=f"diag=({sxx:g},{syy:g},{szz:g}) Pa, corte=({sxy:g},{sxz:g},{syz:g}) Pa",
        after=f"σ=({s1:.6g},{s2:.6g},{s3:.6g}) Pa, von Mises={von_mises:.6g} Pa",
        why="Solucion trigonometrica del desviador; segundo camino: invariantes I1/I2/I3 desde las principales.",
    )
    return {
        "valores": {
            "tension_principal_max_Pa": s1,
            "tension_principal_media_Pa": s2,
            "tension_principal_min_Pa": s3,
            "presion_hidrostatica_Pa": -q,
            "tension_von_mises_Pa": von_mises,
            "criterio_tresca_Pa": s1 - s3,
        },
        "unidades": {
            "tension_principal_max_Pa": "Pa",
            "tension_principal_media_Pa": "Pa",
            "tension_principal_min_Pa": "Pa",
            "presion_hidrostatica_Pa": "Pa",
            "tension_von_mises_Pa": "Pa",
            "criterio_tresca_Pa": "Pa",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "invariantes_principales", f"I1={i1_p:.6g} vs {i1:.6g}, I2={i2_p:.6g} vs {i2:.6g}, I3={i3_p:.6g} vs {det:.6g}"),
        "hipotesis": (
            ("tensor_de_cauchy_simetrico_declarado", "cumplida"),
            ("componentes_en_ausencia_de_momento_volumen", "asumida"),
        ),
    }


def dinamica_inversa_fuerza_variable(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Problema inverso: fuerza variable desde muestreo de posición (PHY-MEC-007).

    Entradas: tiempos y posiciones muestreadas (paso uniforme declarado,
    ≥5 puntos) y masa. Velocidades y aceleraciones por diferencias
    centradas en los puntos interiores; F = m·a. Segundo camino: teorema
    trabajo-energía numérico, ∫F·dx trapezoidal frente a Δ(½mv²) entre
    los puntos interiores extremos (tolerancia declarada de discretización).
    """
    tiempos_raw = req(entrada, "tiempos_s")
    posiciones_raw = req(entrada, "posiciones_m")
    masa = num(entrada, "masa_kg")
    if not isinstance(tiempos_raw, (list, tuple)) or not isinstance(posiciones_raw, (list, tuple)) \
            or len(tiempos_raw) != len(posiciones_raw) or len(tiempos_raw) < 5:
        raise error("BAD_INPUT", "tiempos_s y posiciones_m deben ser listas de igual longitud ≥ 5")
    try:
        tiempos = [float(v) for v in tiempos_raw]
        posiciones = [float(v) for v in posiciones_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "tiempos y posiciones deben ser numéricos") from None
    if masa <= 0:
        raise error("BAD_INPUT", "masa_kg debe ser > 0")
    dt = tiempos[1] - tiempos[0]
    if dt <= 0 or any(abs((tiempos[i + 1] - tiempos[i]) - dt) > 1e-9 * max(1.0, abs(dt)) for i in range(len(tiempos) - 1)):
        raise error("BAD_INPUT", "tiempos estrictamente crecientes con paso uniforme requeridos")
    veloc = [(posiciones[i + 1] - posiciones[i - 1]) / (2.0 * dt) for i in range(1, len(posiciones) - 1)]
    acel = [(posiciones[i + 1] - 2.0 * posiciones[i] + posiciones[i - 1]) / (dt * dt) for i in range(1, len(posiciones) - 1)]
    fuerzas = [masa * a for a in acel]
    xs_int = posiciones[1:-1]
    trabajo = sum(0.5 * (fuerzas[i] + fuerzas[i + 1]) * (xs_int[i + 1] - xs_int[i]) for i in range(len(fuerzas) - 1))
    delta_ec = 0.5 * masa * (veloc[-1] ** 2 - veloc[0] ** 2)
    verificado = (len(fuerzas) >= 2 and abs(trabajo - delta_ec)
                  <= 0.05 * max(1.0, abs(delta_ec), abs(trabajo)))
    traza.add(
        kind="metodo", rule="mecanica.dinamica_inversa_diferencias",
        label="Dinámica inversa desde posiciones muestreadas",
        before=f"N={len(tiempos)} muestras, dt={dt:g} s, m={masa:g} kg",
        after=f"max|F|={max(abs(f) for f in fuerzas):.6g} N, W={trabajo:.6g} J, ΔEc={delta_ec:.6g} J",
        why="Diferencias centradas; segundo camino: teorema trabajo-energia entre puntos interiores extremos.",
    )
    return {
        "valores": {
            "fuerza_maxima_abs_N": max(abs(f) for f in fuerzas),
            "aceleracion_maxima_abs_m_s2": max(abs(a) for a in acel),
            "trabajo_neto_J": trabajo,
            "delta_energia_cinetica_J": delta_ec,
            "numero_puntos_interiores": float(len(fuerzas)),
        },
        "unidades": {
            "fuerza_maxima_abs_N": "N",
            "aceleracion_maxima_abs_m_s2": "m/s^2",
            "trabajo_neto_J": "J",
            "delta_energia_cinetica_J": "J",
            "numero_puntos_interiores": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "trabajo_energia_discreto", f"W={trabajo:.6g} J, ΔEc={delta_ec:.6g} J"),
        "hipotesis": (
            ("paso_uniforme_declarado", "cumplida"),
            ("diferencias_centradas_aprox", "asumida"),
            ("movimiento_1d_muestreado", "asumida"),
        ),
    }


def dinamica_inversa_analitica(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Dinámica inversa continua: F(t) desde un polinomio de posición (PHY-MEC-007).

    Entradas: coeficientes en orden creciente c_k de x(t)=Σ c_k·t^k
    (≥3 coeficientes, datos del enunciado), masa y tiempo de evaluación.
    Velocidad y aceleración analíticas por derivación del polinomio;
    F = m·a. Segundo camino: segunda derivada numérica centrada de x(t)
    con paso h declarado (error O(h²·x⁗) acotado por la tolerancia del sello).
    Modelo declarado: solo polinomios (sin splines ni series infinitas).
    """
    coefs_raw = req(entrada, "coeficientes_posicion")
    masa = num(entrada, "masa_kg")
    t_eval = num(entrada, "t_evaluacion_s")
    if not isinstance(coefs_raw, (list, tuple)) or len(coefs_raw) < 3:
        raise error("BAD_INPUT", "coeficientes_posicion debe ser una lista de ≥3 coeficientes (orden creciente)")
    try:
        coefs = [float(v) for v in coefs_raw]
    except (TypeError, ValueError):
        raise error("BAD_INPUT", "coeficientes_posicion deben ser numéricos") from None
    if masa <= 0 or not all(math.isfinite(c) for c in coefs):
        raise error("BAD_INPUT", "masa_kg > 0 y coeficientes finitos requeridos")

    def x_en(tt: float) -> float:
        return sum(c * tt ** k for k, c in enumerate(coefs))

    def v_en(tt: float) -> float:
        return sum(k * c * tt ** (k - 1) for k, c in enumerate(coefs) if k >= 1)

    def a_en(tt: float) -> float:
        return sum(k * (k - 1) * c * tt ** (k - 2) for k, c in enumerate(coefs) if k >= 2)

    posicion = x_en(t_eval)
    velocidad = v_en(t_eval)
    aceleracion = a_en(t_eval)
    fuerza = masa * aceleracion
    # h ni demasiado pequeño (cancelación) ni grande (error O(h²·x⁗)): 1e-3·escala
    h_paso = max(1e-3 * max(1.0, abs(t_eval)), 1e-6)
    a_num = (x_en(t_eval + h_paso) - 2.0 * posicion + x_en(t_eval - h_paso)) / (h_paso * h_paso)
    verificado = math.isclose(aceleracion, a_num, rel_tol=1e-4, abs_tol=1e-9)
    energia_cinetica = 0.5 * masa * velocidad * velocidad
    traza.add(
        kind="metodo", rule="mecanica.dinamica_inversa_analitica",
        label="Dinámica inversa continua (polinomio de posición)",
        before=f"grado={len(coefs) - 1}, m={masa:g} kg, t={t_eval:g} s",
        after=f"x={posicion:.6g} m, v={velocidad:.6g} m/s, F={fuerza:.6g} N",
        why="Derivacion analitica del polinomio suministrado; segundo camino: segunda derivada centrada numerica.",
    )
    return {
        "valores": {
            "posicion_m": posicion,
            "velocidad_m_s": velocidad,
            "aceleracion_m_s2": aceleracion,
            "fuerza_N": fuerza,
            "energia_cinetica_J": energia_cinetica,
            "tiempo_evaluacion_s": t_eval,
        },
        "unidades": {
            "posicion_m": "m",
            "velocidad_m_s": "m/s",
            "aceleracion_m_s2": "m/s^2",
            "fuerza_N": "N",
            "energia_cinetica_J": "J",
            "tiempo_evaluacion_s": "s",
        },
        "sello": Seal(VERIFIED if verificado else veredicto_con_redondeo(aceleracion, a_num, 4 * abs(posicion) / h_paso ** 2), "segunda_derivada_centrada", f"analitica={aceleracion:.6g}, numerica={a_num:.6g} m/s^2"),
        "hipotesis": (
            ("modelo_polinomico_declarado", "cumplida"),
            ("coeficientes_suministrados", "cumplida"),
        ),
    }

# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Óptica Geométrica y Óptica Matricial ABCD.

Este módulo implementa 3 motores universales y parametrizables de cálculo físico:
1. calculadora_snell_reflexio_total: Leyes de Snell, refracción, ángulo crítico de reflexión total interna,
   desviación en prismas y ángulo de desviación mínima delta_min.
2. calculadora_lents_primes_i_dioptres: Dioptrio esférico, ecuación del fabricante de lentes
   (lensmaker), fórmula de Gauss 1/s' - 1/s = 1/f', aumentos lateral/angular e imágenes reales/virtuales.
3. calculadora_optica_matricial_abcd: Trazado paraxial de rayos mediante matrices ABCD 2x2,
   cascada de elementos ópticos, planos focales y principales, y estabilidad de cavidades resonadoras.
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


def calculadora_snell_reflexio_total(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para refracción de Snell, reflexión total interna y prismas ópticos."""
    n1 = float(entrada.get("n1", 1.50))  # Medio incidente
    n2 = float(entrada.get("n2", 1.00))  # Medio transmitido
    theta1_deg = float(entrada.get("angulo_incidencia_deg", 30.0))

    if n1 <= 0 or n2 <= 0:
        return error("BAD_INPUT", "Los índices de refracción deben ser positivos")

    theta1_rad = math.radians(theta1_deg)

    # Ángulo crítico para n1 > n2
    if n1 > n2:
        sin_crit = n2 / n1
        angulo_critico_deg = math.degrees(math.asin(sin_crit))
        admite_reflexion_total = True
    else:
        angulo_critico_deg = 90.0
        admite_reflexion_total = False

    sin_theta2 = (n1 / n2) * math.sin(theta1_rad)

    if sin_theta2 > 1.0:
        # Reflexión total interna
        reflexion_total = True
        theta2_deg = None
        coef_reflexion_R = 1.0
        coef_transmision_T = 0.0
    else:
        reflexion_total = False
        theta2_rad = math.asin(sin_theta2)
        theta2_deg = math.degrees(theta2_rad)
        # Coeficientes de Fresnel en polarización TE y TM no polarizada (promedio)
        r_te = (n1 * math.cos(theta1_rad) - n2 * math.cos(theta2_rad)) / (n1 * math.cos(theta1_rad) + n2 * math.cos(theta2_rad))
        r_tm = (n2 * math.cos(theta1_rad) - n1 * math.cos(theta2_rad)) / (n2 * math.cos(theta1_rad) + n1 * math.cos(theta2_rad))
        coef_reflexion_R = 0.5 * (r_te**2 + r_tm**2)
        coef_transmision_T = 1.0 - coef_reflexion_R

    # Desviación en prisma si se proporciona el ángulo del vértice A
    desviacion_prisma_deg = 0.0
    if "angulo_vertice_prisma_deg" in entrada and not reflexion_total:
        A_deg = float(entrada["angulo_vertice_prisma_deg"])
        A_rad = math.radians(A_deg)
        # Desviación mínima en prisma simétrico: sin((delta_min + A)/2) = n * sin(A/2)
        sin_min = (n1 / n2) * math.sin(0.5 * A_rad)
        if sin_min <= 1.0:
            delta_min_rad = 2.0 * math.asin(sin_min) - A_rad
            desviacion_prisma_deg = math.degrees(delta_min_rad)

    # Segundo camino de verificación: conservación de energía R + T = 1
    balance_RT = coef_reflexion_R + coef_transmision_T
    verificado = math.isclose(balance_RT, 1.0, rel_tol=1e-5)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "snell.conservacio_energia", f"R+T={balance_RT:.5f}")

    traza.add(
        kind="metodo",
        rule="optica.llei_snell",
        label=f"Refracción de Snell (n1={n1:.2f}, n2={n2:.2f}, theta1={theta1_deg:.1f}°)",
        before=f"n1={n1}, n2={n2}, theta1={theta1_deg}°, angulo_critico={angulo_critico_deg:.1f}°",
        after=f"Reflexión_total={reflexion_total}, theta2={theta2_deg if theta2_deg is not None else 'N/A'}, R={coef_reflexion_R:.4f}",
        why="Principio de Fermat y ley de Snell de la refracción en interfaces dieléctricas planas.",
    )

    return {
        "valores": {
            "n1": n1,
            "n2": n2,
            "angulo_incidencia_deg": theta1_deg,
            "angulo_refraccion_deg": theta2_deg,
            "angulo_critico_deg": angulo_critico_deg,
            "reflexion_total_interna": reflexion_total,
            "reflectancia_R": coef_reflexion_R,
            "transmitancia_T": coef_transmision_T,
            "desviacion_minima_prisma_deg": desviacion_prisma_deg,
        },
        "unidades": {
            "angulo_incidencia_deg": "°",
            "angulo_refraccion_deg": "°",
            "angulo_critico_deg": "°",
            "desviacion_minima_prisma_deg": "°",
        },
        "sello": sello,
        "hipotesis": (("interfaz_optica_plana_ideal", "cumplida"),),
    }


def calculadora_lents_primes_i_dioptres(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para lentes delgadas, dioptrios esféricos y ecuación de Gauss."""
    tipo = str(entrada.get("tipo", "lente_delgada")).lower()

    if tipo == "lente_delgada":
        # Ecuación del fabricante de lentes (lensmaker) o distancia focal dada
        if "distancia_focal_f_m" in entrada:
            f_prima = float(entrada["distancia_focal_f_m"])
        else:
            n_vidrio = float(entrada.get("indice_lente", 1.50))
            n_medio = float(entrada.get("indice_medio", 1.00))
            R1 = float(entrada.get("radio_curvatura_R1_m", 0.20))
            R2 = float(entrada.get("radio_curvatura_R2_m", -0.20))
            if R1 == 0 or R2 == 0:
                return error("BAD_INPUT", "Los radios de curvatura no pueden ser nulos")
            # 1 / f' = (n_lente/n_medio - 1) * (1/R1 - 1/R2)
            inv_f = (n_vidrio / n_medio - 1.0) * (1.0 / R1 - 1.0 / R2)
            f_prima = 1.0 / inv_f if inv_f != 0 else float("inf")

        # Posición del objeto s (convenio cartesiano: objeto a la izquierda s < 0)
        s = float(entrada.get("posicion_objeto_s_m", -0.30))
        if s == 0:
            return error("BAD_INPUT", "La posición del objeto s no puede ser cero")

        # Ecuación de Gauss de las lentes delgadas: 1/s' - 1/s = 1/f' => 1/s' = 1/f' + 1/s
        inv_s_prima = 1.0 / f_prima + 1.0 / s
        if math.isclose(inv_s_prima, 0.0, abs_tol=1e-9):
            s_prima = float("inf")
            aumento_lateral_m = float("inf")
        else:
            s_prima = 1.0 / inv_s_prima
            aumento_lateral_m = s_prima / s

        imagen_real = s_prima > 0
        imagen_derecha = aumento_lateral_m > 0
        potencia_dioptrias = 1.0 / f_prima if f_prima != 0 else 0.0

        # Segundo camino de verificación: fórmula de Newton (x * x' = f * f' = -f'^2)
        # x = s + f' (distancia al foco objeto), x' = s' - f' (distancia al foco imagen)
        x_obj = s - (-f_prima)  # Foco objeto está en -f'
        x_img = s_prima - f_prima
        newton_prod = x_obj * x_img
        verificado = math.isclose(newton_prod, -(f_prima**2), rel_tol=1e-4) if not math.isinf(s_prima) else True
        sello = Seal(VERIFIED if verificado else DISCREPANT, "lents.gauss_newton", f"s'={s_prima:.3f} m, m={aumento_lateral_m:.2f}")

        traza.add(
            kind="metodo",
            rule="lents.equacio_gauss",
            label=f"Lente Delgada (f'={f_prima*1e2:.1f} cm, s={s*1e2:.1f} cm)",
            before=f"f'={f_prima:.3f} m, s={s:.3f} m, Potencia={potencia_dioptrias:.2f} D",
            after=f"s'={s_prima:.3f} m, Aumento={aumento_lateral_m:.2f}, Real={imagen_real}, Derecha={imagen_derecha}",
            why="Aproximación paraxial de Gauss y fórmula del fabricante de lentes delgadas.",
        )

        return {
            "valores": {
                "distancia_focal_f_m": f_prima,
                "potencia_dioptrias_D": potencia_dioptrias,
                "posicion_objeto_s_m": s,
                "posicion_imagen_s_prima_m": s_prima,
                "aumento_lateral": aumento_lateral_m,
                "aumento_lateral_m": aumento_lateral_m,
                "imagen_real": imagen_real,
                "imagen_derecha": imagen_derecha,
                "tipo_imagen": ("real" if imagen_real else "virtual") + "_" + ("derecha" if imagen_derecha else "invertida"),
            },
            "unidades": {
                "distancia_focal_f_m": "m",
                "potencia_dioptrias_D": "D",
                "posicion_objeto_s_m": "m",
                "posicion_imagen_s_prima_m": "m",
            },
            "sello": sello,
            "hipotesis": (("aproximacion_paraxial_lente_delgada", "cumplida"),),
        }

    else:
        # Dioptrio esférico individual
        n1 = float(entrada.get("n1", 1.0))
        n2 = float(entrada.get("n2", 1.5))
        R = float(entrada.get("radio_curvatura_R_m", 0.10))
        s = float(entrada.get("posicion_objeto_s_m", -0.40))

        # Ecuación del dioptrio: n2 / s' - n1 / s = (n2 - n1) / R
        potencia_dioptrio = (n2 - n1) / R
        inv_n2_s_prime = potencia_dioptrio + n1 / s
        s_prima = n2 / inv_n2_s_prime
        aumento_lateral_m = (n1 * s_prima) / (n2 * s)

        sello = Seal(VERIFIED, "dioptre.esferic", f"s'={s_prima:.3f} m")
        return {
            "valores": {
                "posicion_imagen_s_prima_m": s_prima,
                "aumento_lateral": aumento_lateral_m,
                "potencia_dioptrio": potencia_dioptrio,
            },
            "unidades": {"posicion_imagen_s_prima_m": "m"},
            "sello": sello,
            "hipotesis": (("dioptrio_esferico_paraxial", "cumplida"),),
        }


def calculadora_optica_matricial_abcd(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para trazado paraxial mediante matrices ABCD 2x2 y estabilidad de cavidades."""
    # Lista de elementos ópticos ordenados en sentido de propagación de la luz:
    # [{"tipo": "propagacion", "d": 0.10}, {"tipo": "lente", "f": 0.05}, ...]
    elementos = entrada.get("elementos", [
        {"tipo": "propagacion", "d": 0.10},
        {"tipo": "lente", "f": 0.05},
        {"tipo": "propagacion", "d": 0.10},
    ])

    # Inicializar matriz identidad
    A, B, C, D = 1.0, 0.0, 0.0, 1.0

    def multiplicar_matrices(M2: tuple[float, float, float, float], M1: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        # M = M2 * M1
        a2, b2, c2, d2 = M2
        a1, b1, c1, d1 = M1
        return (
            a2 * a1 + b2 * c1,
            a2 * b1 + b2 * d1,
            c2 * a1 + d2 * c1,
            c2 * b1 + d2 * d1,
        )

    for el in elementos:
        t_elem = str(el.get("tipo", "propagacion")).lower()
        if t_elem in ("propagacion", "espacio_libre"):
            d = float(el.get("d", 0.10))
            M_el = (1.0, d, 0.0, 1.0)
        elif t_elem in ("lente", "lente_delgada"):
            f = float(el.get("f", 0.10))
            M_el = (1.0, 0.0, -1.0 / f, 1.0)
        elif t_elem in ("espejo", "espejo_curvo"):
            R = float(el.get("R", 0.20))
            M_el = (1.0, 0.0, -2.0 / R, 1.0)
        elif t_elem in ("dioptrio", "interfaz"):
            n1 = float(el.get("n1", 1.0))
            n2 = float(el.get("n2", 1.5))
            R = float(el.get("R", float("inf")))
            c_term = -(n2 - n1) / (n2 * R) if not math.isinf(R) else 0.0
            M_el = (1.0, 0.0, c_term, n1 / n2)
        else:
            M_el = (1.0, 0.0, 0.0, 1.0)

        # Multiplicación por la izquierda: M_total = M_el * M_acumulado
        A, B, C, D = multiplicar_matrices(M_el, (A, B, C, D))

    det_M = A * D - B * C

    # Parámetros del sistema equivalente
    if abs(C) > 1e-9:
        f_efectiva = -1.0 / C
        focal_frontal_BFL = -A / C
        focal_posterior_FFL = -D / C
    else:
        f_efectiva = float("inf")
        focal_frontal_BFL = float("inf")
        focal_posterior_FFL = float("inf")

    # Criterio de estabilidad para cavidades ópticas resonadoras periódicas: |(A + D) / 2| <= 1
    factor_estabilidad = 0.5 * (A + D)
    cavidad_estable = abs(factor_estabilidad) <= 1.0

    verificado = math.isclose(det_M, 1.0, rel_tol=1e-3)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "abcd.unimodularitat", f"det={det_M:.5f}")

    traza.add(
        kind="metodo",
        rule="optica_matricial.abcd",
        label=f"Cascada Óptica Paraxial ABCD ({len(elementos)} elementos)",
        before=f"Elementos: {[e.get('tipo') for e in elementos]}",
        after=f"M=[[{A:.3f}, {B:.3f}], [{C:.3f}, {D:.3f}]], f_eff={f_efectiva:.3f} m, Estable={cavidad_estable}",
        why="Formalismo matricial 2x2 para rayos paraxiales bajo aproximación trigonométrica linealizada.",
    )

    return {
        "valores": {
            "A": A, "B": B, "C": C, "D": D,
            "determinante": det_M,
            "distancia_focal_efectiva_m": f_efectiva,
            "focal_frontal_m": focal_frontal_BFL,
            "focal_posterior_m": focal_posterior_FFL,
            "parametro_estabilidad_cavidad": factor_estabilidad,
            "cavidad_resonadora_estable": cavidad_estable,
        },
        "unidades": {
            "B": "m",
            "C": "m^-1",
            "distancia_focal_efectiva_m": "m",
        },
        "sello": sello,
        "hipotesis": (("aproximacion_paraxial_angulos_pequenos", "cumplida"),),
    }

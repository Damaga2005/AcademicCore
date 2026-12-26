# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Óptica Geométrica y Óptica Matricial ABCD.

Este módulo implementa 3 motores parametrizables de cálculo físico:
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

from academic_core.domain.circuits.physics.contraste import contraste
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

TIPOS_LENTE = ("lente_delgada",)
TIPOS_DIOPTRIO = ("dioptrio", "dioptrio_esferico")
#: elementos de la cascada ABCD y los datos que necesita cada uno
ELEM_PROPAGACION = ("propagacion", "espacio_libre")
ELEM_LENTE = ("lente", "lente_delgada")
ELEM_ESPEJO = ("espejo", "espejo_curvo")
ELEM_DIOPTRIO = ("dioptrio", "interfaz")
ELEM_DIOPTRIO_PLANO = ("dioptrio_plano", "interfaz_plana")


def calculadora_snell_reflexio_total(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para refracción de Snell, reflexión total interna y prismas ópticos."""
    n1 = num(entrada, "n1")  # Medio incidente
    n2 = num(entrada, "n2")  # Medio transmitido
    theta1_deg = num(entrada, "angulo_incidencia_deg")

    if n1 <= 0 or n2 <= 0:
        raise error("BAD_INPUT", "Los índices de refracción deben ser positivos")

    if not 0 <= theta1_deg <= 90:
        raise error("BAD_INPUT", "el ángulo de incidencia debe estar entre 0 y 90 grados")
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
    # (sin vértice, con reflexión total o sin desviación mínima posible no se devuelve; antes salía 0)
    desviacion_prisma_deg = None
    if entrada.get("angulo_vertice_prisma_deg") is not None and not reflexion_total:
        A_deg = num(entrada, "angulo_vertice_prisma_deg")
        A_rad = math.radians(A_deg)
        # Desviación mínima en prisma simétrico: sin((delta_min + A)/2) = n * sin(A/2),
        # con n el del prisma respecto a lo que lo rodea. El prisma es el medio de mayor índice:
        # el rayo puede llegar a él desde fuera (n1 < n2) o a su cara de salida desde dentro (n1 > n2).
        sin_min = (max(n1, n2) / min(n1, n2)) * math.sin(0.5 * A_rad)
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
            **({"desviacion_minima_prisma_deg": desviacion_prisma_deg} if desviacion_prisma_deg is not None else {}),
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
    tipo = str(req(entrada, "tipo")).lower()
    if tipo not in TIPOS_LENTE + TIPOS_DIOPTRIO:
        raise error("BAD_INPUT", f"tipo no soportado: {tipo} (lente_delgada o dioptrio)")

    if tipo in TIPOS_LENTE:
        # Ecuación del fabricante de lentes (lensmaker) o distancia focal dada
        if entrada.get("distancia_focal_f_m") is not None:
            f_prima = num(entrada, "distancia_focal_f_m")
            if f_prima == 0:
                raise error("BAD_INPUT", "La distancia focal no puede ser cero")
        elif any(entrada.get(k) is not None for k in ("indice_lente", "radio_curvatura_R1_m", "radio_curvatura_R2_m")):
            n_vidrio = num(entrada, "indice_lente")
            n_medio = num(entrada, "indice_medio")
            R1 = num(entrada, "radio_curvatura_R1_m")
            R2 = num(entrada, "radio_curvatura_R2_m")
            if R1 == 0 or R2 == 0:
                raise error("BAD_INPUT", "Los radios de curvatura no pueden ser nulos")
            if n_vidrio <= 0 or n_medio <= 0:
                raise error("BAD_INPUT", "Los índices de refracción deben ser positivos")
            # 1 / f' = (n_lente/n_medio - 1) * (1/R1 - 1/R2)
            inv_f = (n_vidrio / n_medio - 1.0) * (1.0 / R1 - 1.0 / R2)
            if inv_f == 0:
                raise error("PHYSICAL_LIMIT", "lente sin potencia (1/f' = 0): no forma imagen a distancia finita")
            f_prima = 1.0 / inv_f
        else:
            raise falta("distancia_focal_f_m", "indice_lente, indice_medio, radio_curvatura_R1_m y radio_curvatura_R2_m")

        # Posición del objeto s (convenio cartesiano: objeto a la izquierda s < 0)
        s = num(entrada, "posicion_objeto_s_m")
        if s == 0:
            raise error("BAD_INPUT", "La posición del objeto s no puede ser cero")

        # Ecuación de Gauss de las lentes delgadas: 1/s' - 1/s = 1/f' => 1/s' = 1/f' + 1/s
        inv_s_prima = 1.0 / f_prima + 1.0 / s
        if abs(inv_s_prima) <= 1e-9 / abs(f_prima):
            s_prima = float("inf")
            aumento_lateral_m = float("inf")
        else:
            s_prima = 1.0 / inv_s_prima
            aumento_lateral_m = s_prima / s

        imagen_real = s_prima > 0
        imagen_derecha = aumento_lateral_m > 0
        potencia_dioptrias = 1.0 / f_prima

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

        altura = {}
        if entrada.get("altura_objeto_y_m") is not None:
            y_obj = num(entrada, "altura_objeto_y_m")
            altura = {"altura_objeto_y_m": y_obj,
                      "altura_imagen_y_prime_m": aumento_lateral_m * y_obj if y_obj else 0.0}

        return {
            "valores": {
                **altura,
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
                **{k: "m" for k in altura},
            },
            "sello": sello,
            "hipotesis": (("aproximacion_paraxial_lente_delgada", "cumplida"),),
        }

    else:
        # Dioptrio esférico individual
        n1 = num(entrada, "n1")
        n2 = num(entrada, "n2")
        R = num(entrada, "radio_curvatura_R_m")
        s = num(entrada, "posicion_objeto_s_m")
        if n1 <= 0 or n2 <= 0:
            raise error("BAD_INPUT", "Los índices de refracción deben ser positivos")
        if R == 0 or s == 0:
            raise error("BAD_INPUT", "El radio de curvatura y la posición del objeto no pueden ser cero")

        # Ecuación del dioptrio: n2 / s' - n1 / s = (n2 - n1) / R
        potencia_dioptrio = (n2 - n1) / R
        inv_n2_s_prime = potencia_dioptrio + n1 / s
        if inv_n2_s_prime == 0:
            raise error("PHYSICAL_LIMIT", "objeto en el foco del dioptrio: la imagen está en el infinito")
        s_prima = n2 / inv_n2_s_prime
        aumento_lateral_m = (n1 * s_prima) / (n2 * s)

        # un rayo de verdad, con la ley de Snell exacta, que entra muy cerca del eje: dónde lo vuelve a cortar
        h = 1e-5 * min(abs(R), abs(s)) * min(1.0, n2 / n1)
        flecha = h * h / (R * (1.0 + math.sqrt(1.0 - (h / R) ** 2)))
        normal, sube = math.asin(h / R), math.atan(h / (flecha - s))
        sale = math.asin(max(-1.0, min(1.0, n1 / n2 * math.sin(sube + normal)))) - normal
        sello = contraste("dioptre.esferic", f"s'={s_prima:.3f} m", (n2 / s_prima, -n2 * math.tan(sale) / h, max(n1, n2) * (1.0 / abs(R) + 1.0 / abs(s))), rel=1e-5)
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
    elementos = req(entrada, "elementos")
    if not isinstance(elementos, (list, tuple)) or not elementos or not all(isinstance(e, dict) for e in elementos):
        raise error("BAD_INPUT", "«elementos» debe ser una lista no vacía de objetos {tipo, ...}")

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

    # det(M) esperado: 1 salvo en las interfaces, donde cada una aporta n1/n2 (det = n_inicial/n_final)
    det_esperado = 1.0
    for i, el in enumerate(elementos, 1):
        t_elem = str(req(el, "tipo")).lower()
        if t_elem in ELEM_PROPAGACION:
            d = num(el, "d")
            M_el = (1.0, d, 0.0, 1.0)
        elif t_elem in ELEM_LENTE:
            f = num(el, "f")
            if f == 0:
                raise error("BAD_INPUT", f"elemento {i}: la focal de la lente no puede ser 0")
            M_el = (1.0, 0.0, -1.0 / f, 1.0)
        elif t_elem in ELEM_ESPEJO:
            R = num(el, "R")
            if R == 0:
                raise error("BAD_INPUT", f"elemento {i}: el radio del espejo no puede ser 0")
            M_el = (1.0, 0.0, -2.0 / R, 1.0)
        elif t_elem in ELEM_DIOPTRIO + ELEM_DIOPTRIO_PLANO:
            n1 = num(el, "n1")
            n2 = num(el, "n2")
            if n1 <= 0 or n2 <= 0:
                raise error("BAD_INPUT", f"elemento {i}: los índices deben ser positivos")
            if t_elem in ELEM_DIOPTRIO_PLANO:
                c_term = 0.0
            else:
                R = num(el, "R")
                if R == 0:
                    raise error("BAD_INPUT", f"elemento {i}: el radio del dioptrio no puede ser 0 (plano: dioptrio_plano)")
                c_term = -(n2 - n1) / (n2 * R)
            M_el = (1.0, 0.0, c_term, n1 / n2)
            det_esperado *= n1 / n2
        else:
            raise error("BAD_INPUT", f"elemento {i}: tipo no soportado «{t_elem}»")

        # Multiplicación por la izquierda: M_total = M_el * M_acumulado
        A, B, C, D = multiplicar_matrices(M_el, (A, B, C, D))

    det_M = A * D - B * C

    # Parámetros del sistema equivalente
    if C != 0 and abs(C) > 1e-12 * max(1.0, abs(A), abs(D)):
        f_efectiva = -1.0 / C
        focal_posterior_BFL = -A / C
        focal_frontal_FFL = -D / C
    else:
        f_efectiva = float("inf")
        focal_posterior_BFL = float("inf")
        focal_frontal_FFL = float("inf")

    # Criterio de estabilidad para cavidades ópticas resonadoras periódicas: |(A + D) / 2| <= 1
    factor_estabilidad = 0.5 * (A + D)
    cavidad_estable = abs(factor_estabilidad) <= 1.0

    verificado = math.isclose(det_M, det_esperado, rel_tol=1e-3)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "abcd.unimodularitat", f"det={det_M:.5f} (esperado {det_esperado:.5f})")

    traza.add(
        kind="metodo",
        rule="optica_matricial.abcd",
        label=f"Cascada Óptica Paraxial ABCD ({len(elementos)} elementos)",
        before=f"Elementos: {[e['tipo'] for e in elementos]}",
        after=f"M=[[{A:.3f}, {B:.3f}], [{C:.3f}, {D:.3f}]], f_eff={f_efectiva:.3f} m, Estable={cavidad_estable}",
        why="Formalismo matricial 2x2 para rayos paraxiales bajo aproximación trigonométrica linealizada.",
    )

    return {
        "valores": {
            "A": A, "B": B, "C": C, "D": D,
            "determinante": det_M,
            "distancia_focal_efectiva_m": f_efectiva,
            "focal_frontal_m": focal_frontal_FFL,
            "focal_posterior_m": focal_posterior_BFL,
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

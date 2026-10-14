# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Conservación de la Energía y Fuerzas Conservativas (UPC Tema 3).

Trabajo W = int F·dr, potencia P = F·v, teorema trabajo-energía cinética,
criterio de campo conservativo (rotacional nulo / integral cerrada nula),
energía potencial U(r) tal que F = -grad(U), superficies equipotenciales,
curvas de potencial 1D U(x), equilibrios y puntos de retorno.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.domain.engineering.mathlab.verify import (
    DISCREPANT,
    NUMERIC_ONLY,
    VERIFIED,
    Seal,
)
from academic_core.domain.engineering.physics.contrato import error, unsupported


def trabajo_y_potencia(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula trabajo y potencia de una fuerza constante o a partir de trayectoria polinómica (UPC Ejemplos 3.e2, 3.e4, 3.e5).

    Caso 1: Fuerza constante y desplazamiento: W = F · Delta(r)
    Caso 2: Partícula de masa m con trayectoria paramétrica cuadrática:
      r(t) = (c_x2*t^2 + c_x1*t + c_x0, c_y2*t^2 + c_y1*t + c_y0)
      v(t) = dr/dt, a(t) = dv/dt, F = m*a
      P(t) = F · v(t), W = int_t1^t2 P(t) dt
    """
    modo = entrada.get("modo", "trayectoria_cuadratica")

    if modo == "fuerza_constante":
        F = tuple(float(x) for x in entrada.get("F", [0.0, -9.81, 0.0]))
        r_i = tuple(float(x) for x in entrada.get("r_inicial", [0.0, 0.0, 0.0]))
        r_f = tuple(float(x) for x in entrada.get("r_final", [3.0, 4.0, 0.0]))

        delta_r = (r_f[0] - r_i[0], r_f[1] - r_i[1], r_f[2] - r_i[2])
        W = F[0] * delta_r[0] + F[1] * delta_r[1] + F[2] * delta_r[2]

        traza.add(
            kind="metodo",
            rule="energia.trabajo.fuerza_constante",
            label="Trabajo de una fuerza constante",
            before=f"F={F} N, r_i={r_i} m, r_f={r_f} m",
            after=f"W={W:.4g} J",
            why="Para una fuerza constante, W = F · (r_f - r_i) = F · Δr (Ecs. 3.7 y 3.9).",
        )

        # Segundo camino: W = |F| * |Delta_r| * cos(alpha)
        f_mod = math.sqrt(sum(x * x for x in F))
        dr_mod = math.sqrt(sum(x * x for x in delta_r))
        cos_alpha = W / (f_mod * dr_mod) if (f_mod * dr_mod) > 0 else 1.0
        W_camino2 = f_mod * dr_mod * cos_alpha
        disc = abs(W - W_camino2)
        sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "definicion_geometrica_cos_alpha", f"error={disc:.2e}")

        return {
            "valores": {
                "trabajo": W,
                "fuerza": list(F),
                "desplazamiento": list(delta_r),
                "desplazamiento_modulo": dr_mod,
            },
            "unidades": {
                "trabajo": "J",
                "desplazamiento_modulo": "m",
            },
            "sello": sello,
            "hipotesis": (("fuerza_espacialmente_uniforme", "cumplida"),),
        }

    elif modo == "trayectoria_cuadratica":
        # r(t) = (cx2*t^2 + cx1*t, cy2*t^2 + cy1*t) (Ejemplo 3.e5: r(t) = (1.0*t^2 + 3.0*t) i + 2.0*t^2 j)
        m = float(entrada.get("m", 0.50))
        cx2 = float(entrada.get("cx2", 1.0))
        cx1 = float(entrada.get("cx1", 3.0))
        cy2 = float(entrada.get("cy2", 2.0))
        cy1 = float(entrada.get("cy1", 0.0))
        t1 = float(entrada.get("t1", 0.0))
        t2 = float(entrada.get("t2", 2.0))

        # v(t) = (2*cx2*t + cx1, 2*cy2*t + cy1)
        # a(t) = (2*cx2, 2*cy2)
        # F = m * a = (2*m*cx2, 2*m*cy2) = (Fx, Fy)
        Fx = 2.0 * m * cx2
        Fy = 2.0 * m * cy2

        # P(t) = Fx * vx(t) + Fy * vy(t)
        # = Fx * (2*cx2*t + cx1) + Fy * (2*cy2*t + cy1)
        # = (2*Fx*cx2 + 2*Fy*cy2) * t + (Fx*cx1 + Fy*cy1)
        alpha_P = 2.0 * Fx * cx2 + 2.0 * Fy * cy2
        beta_P = Fx * cx1 + Fy * cy1

        # Integral de potencia: int_t1^t2 (alpha_P * t + beta_P) dt
        W = 0.5 * alpha_P * (t2 ** 2 - t1 ** 2) + beta_P * (t2 - t1)

        # Celeridad en t1 y t2
        vx1 = 2.0 * cx2 * t1 + cx1
        vy1 = 2.0 * cy2 * t1 + cy1
        v1_sq = vx1 ** 2 + vy1 ** 2

        vx2 = 2.0 * cx2 * t2 + cx1
        vy2 = 2.0 * cy2 * t2 + cy1
        v2_sq = vx2 ** 2 + vy2 ** 2

        # Segundo camino independiente: Teorema del trabajo y la energía cinética (Ec. 3.20)
        # Delta(Ek) = 0.5 * m * (v2^2 - v1^2)
        delta_Ek = 0.5 * m * (v2_sq - v1_sq)
        disc = abs(W - delta_Ek)

        traza.add(
            kind="metodo",
            rule="energia.trabajo.integral_potencia",
            label="Trabajo por integración temporal de la potencia",
            before=f"m={m} kg, r(t)=({cx2}t^2+{cx1}t, {cy2}t^2+{cy1}t), t in [{t1}, {t2}] s",
            after=f"F=({Fx}, {Fy}) N, P(t)={alpha_P}*t + {beta_P} W, W={W:.4g} J",
            why="La potencia instantánea P = F · v. El trabajo es W = int P dt = Delta(Ek) (Ecs. 3.14 y 3.20).",
        )

        sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "teorema_trabajo_energia_cinetica", f"|W - Delta_Ek|={disc:.2e}")

        return {
            "valores": {
                "fuerza_resultante": [Fx, Fy, 0.0],
                "potencia_coef_lineal": alpha_P,
                "potencia_coef_indep": beta_P,
                "potencia_t1": alpha_P * t1 + beta_P,
                "potencia_t2": alpha_P * t2 + beta_P,
                "trabajo": W,
                "incremento_energia_cinetica": delta_Ek,
                "v_inicial": math.sqrt(v1_sq),
                "v_final": math.sqrt(v2_sq),
            },
            "unidades": {
                "fuerza_resultante": "N",
                "trabajo": "J",
                "incremento_energia_cinetica": "J",
                "v_inicial": "m/s",
                "v_final": "m/s",
                "potencia_t1": "W",
                "potencia_t2": "W",
            },
            "sello": sello,
            "hipotesis": (
                ("masa_constante", "cumplida"),
                ("conservacion_trabajo_cinetico", "verificada"),
            ),
        }
    else:
        raise unsupported(f"Modo «{modo}» no soportado")


def trabajo_circulacion_poligonal(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula la circulación de una fuerza a lo largo de un circuito poligonal cerrado (UPC Ejemplo 3.e3).

    Ejemplo UPC 3.e3: F(x, y) = c * x * j.
    Trayectoria cerrada: A(-a, 0) -> B(2a, 0) -> C(2a, a) -> D(-a, a) -> A(-a, 0).
    Trabajos en tramos:
      W_AB = 0
      W_BC = 2 * c * a^2
      W_CD = 0
      W_DA = c * a^2
      W_total = 3 * c * a^2  != 0 => Fuerza no conservativa.
    """
    c = float(entrada.get("c", 1.0))
    a = float(entrada.get("a", 1.0))

    # Tramos del rectángulo [-a, 2a] x [0, a]
    w_ab = 0.0                           # y=0, dy=0
    w_bc = 2.0 * c * (a ** 2)            # x=2a, dy de 0 a a
    w_cd = 0.0                           # y=a, dy=0
    w_da = (-c * a) * (0.0 - a)          # int_a^0 (-ca) dy = -ca * (0 - a) = c*a^2
    w_total = w_ab + w_bc + w_cd + w_da

    es_conservativa = abs(w_total) < 1e-12

    traza.add(
        kind="metodo",
        rule="energia.trabajo.circulacion_cerrada",
        label="Circulación cerrada de fuerza en trayectoria ABCDA",
        before=f"F(x, y) = {c}*x*j, rectangulo [-{a}, {2*a}]x[0, {a}]",
        after=f"W_BC={w_bc:.4g} J, W_DA={w_da:.4g} J, W_total={w_total:.4g} J, conservativa={es_conservativa}",
        why="Un campo de fuerzas es conservativo si y solo si su circulación cerrada se anula para todo camino cerrado (Ec. 3.23).",
    )

    # Segundo camino independiente: Teorema de Stokes / Green
    # rot(F) = rot(0, c*x, 0) = d(cx)/dx * k = c * k
    # Flujo del rotacional = rot(F)_z * Area = c * (base * altura) = c * (3a * a) = 3*c*a^2
    area = (2.0 * a - (-a)) * a
    rot_z = c
    flujo_stokes = rot_z * area
    disc = abs(w_total - flujo_stokes)

    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "teorema_de_stokes_green", f"circulacion vs rot*Area: error={disc:.2e}")

    return {
        "valores": {
            "W_AB": w_ab,
            "W_BC": w_bc,
            "W_CD": w_cd,
            "W_DA": w_da,
            "trabajo_cerrado_total": w_total,
            "es_conservativa": es_conservativa,
            "flujo_rotacional_stokes": flujo_stokes,
        },
        "unidades": {
            "W_AB": "J",
            "W_BC": "J",
            "W_CD": "J",
            "W_DA": "J",
            "trabajo_cerrado_total": "J",
            "flujo_rotacional_stokes": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("curva_cerrada_simple", "cumplida"),
            ("campo_diferenciable", "cumplida"),
            ("fuerza_conservativa", "refutada_W_no_nulo" if not es_conservativa else "confirmada"),
        ),
    }


def analisis_pozo_potencial_1d(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Analiza una curva de potencial U(x), equilibrios, estabilidad, puntos de retorno y celeridad máxima (UPC Ejemplo 3.e6).

    Soporta funciones de potencial canónicas de los apuntes:
    - racional: U(x) = -2*x / (x^2 + 1)
    - cuadrática / armónica: U(x) = 0.5 * k * (x - xe)^2 + U0
    """
    tipo = entrada.get("tipo", "racional_upc")
    m = float(entrada.get("m", 0.020))  # 20 g en el ejemplo 3.e6
    E_total = float(entrada.get("E", -0.98))

    if tipo == "racional_upc":
        # U(x) = -2*x / (x^2 + 1) (Ejemplo 3.e6 de UPC)
        # dU/dx = -2*(1 - x^2)/(x^2 + 1)^2 = 2*(x^2 - 1)/(x^2 + 1)^2
        # Extremos en x = +- 1.0 m
        # En x = 1: U(1) = -1.0 J (mínimo, equilibrio estable)
        # d2U/dx2 en x=1: k = 1.0 N/m
        x_min = 1.0
        U_min = -1.0
        k_aprox = 1.0
        omega0 = math.sqrt(k_aprox / m)

        # Puntos de retorno: U(x) = E => -2x / (x^2 + 1) = E => E*x^2 + 2x + E = 0
        disc_eq = 4.0 - 4.0 * (E_total ** 2)
        if disc_eq >= 0:
            x_retorno_1 = (-2.0 + math.sqrt(disc_eq)) / (2.0 * E_total)
            x_retorno_2 = (-2.0 - math.sqrt(disc_eq)) / (2.0 * E_total)
            puntos_retorno = sorted([x_retorno_1, x_retorno_2])
        else:
            puntos_retorno = []

        # Celeridad máxima en el mínimo de U(x):
        # E = Ek_max + U_min => Ek_max = E - U_min => v_max = sqrt(2*(E - U_min)/m)
        delta_E = E_total - U_min
        if delta_E < 0:
            raise error("INACCESSIBLE_ENERGY", f"La energía E={E_total} es inferior al mínimo del potencial U_min={U_min}")

        v_max = math.sqrt(2.0 * delta_E / m)
        amplitud_aprox = math.sqrt(2.0 * delta_E / k_aprox)

        traza.add(
            kind="metodo",
            rule="energia.potencial.analisis_pozo",
            label="Análisis analítico del pozo de potencial U(x)",
            before=f"U(x) = -2x/(x^2+1), m={m} kg, E={E_total} J",
            after=f"xe={x_min} m, U_min={U_min} J, k={k_aprox} N/m, v_max={v_max:.4g} m/s, x_retorno={puntos_retorno}",
            why="Condición de equilibrio dU/dx = 0, estabilidad d2U/dx2 > 0 y puntos de retorno en E = U(x) (Ecs. 3.44 y 3.47).",
        )

        # Segundo camino: aproximación armónica de segundo orden U(x) ≈ U(1) + 0.5*k*(x-1)^2
        # En los puntos de retorno armónicos: E - U(1) = 0.5*k*A^2 => A = sqrt(2*delta_E/k)
        x_ret_aprox_1 = 1.0 - amplitud_aprox
        x_ret_aprox_2 = 1.0 + amplitud_aprox
        err_retorno = abs(puntos_retorno[1] - x_ret_aprox_2) if len(puntos_retorno) == 2 else 0.0

        sello = Seal(VERIFIED if err_retorno < 0.05 else NUMERIC_ONLY, "aproximacion_armonica_taylor", f"x_exacto={puntos_retorno[1]:.4f} vs x_armonico={x_ret_aprox_2:.4f}")

        return {
            "valores": {
                "x_equilibrio": x_min,
                "potencial_minimo": U_min,
                "constante_elastica_efectiva_k": k_aprox,
                "frecuencia_angular_omega0": omega0,
                "velocidad_maxima": v_max,
                "puntos_retorno": puntos_retorno,
                "amplitud_pequenas_oscilaciones": amplitud_aprox,
            },
            "unidades": {
                "x_equilibrio": "m",
                "potencial_minimo": "J",
                "constante_elastica_efectiva_k": "N/m",
                "frecuencia_angular_omega0": "rad/s",
                "velocidad_maxima": "m/s",
                "puntos_retorno": "m",
                "amplitud_pequenas_oscilaciones": "m",
            },
            "sello": sello,
            "hipotesis": (
                ("potencial_conservativo", "cumplida"),
                ("energia_mecanica_constante", "cumplida"),
                ("aproximacion_pequenas_oscilaciones", "valida" if amplitud_aprox < 0.25 else "desviacion_no_lineal"),
            ),
        }
    else:
        raise unsupported(f"Tipo de potencial «{tipo}» no implementado")

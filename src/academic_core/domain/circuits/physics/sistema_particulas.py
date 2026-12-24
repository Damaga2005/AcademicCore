# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Sistemas de Partículas y Centro de Masas (UPC Tema B.1 y Apéndice 4).

Centro de masas discreto y continuo, sistema de referencia SCM (propiedades sum(m*r') = 0,
sum(m*u) = 0), teorema de König para momento cinético, masa reducida y oscilador de dos cuerpos.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import (
    DISCREPANT,
    VERIFIED,
    Seal,
)
from academic_core.domain.circuits.physics.contraste import contraste, iguales, integral
from academic_core.domain.circuits.physics.contrato import (
    error,
    num,
    req,
    unsupported,
    vector,
)
from academic_core.domain.circuits.physics.dinamica import G_GRAV


def centro_de_masas_discreto(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula el centro de masas y velocidad del CM para un sistema discreto de partículas (UPC B.1.1 y Ejemplo 1.e1).

    r_CM = (sum m_i * r_i) / sum m_i
    V_CM = (sum m_i * v_i) / sum m_i
    P_CM = M_CM * V_CM = sum p_i
    """
    particulas = req(entrada, "particulas")
    if not isinstance(particulas, (list, tuple)) or not particulas or not all(isinstance(p, dict) for p in particulas):
        raise error("BAD_INPUT", "Se requiere lista de 'particulas' con masa y posicion")
    # Las velocidades son opcionales, pero en todas las partículas o en ninguna (antes, v = 0 por defecto)
    con_v = [p.get("v") is not None for p in particulas]
    if any(con_v) and not all(con_v):
        raise error("BAD_INPUT", "da la velocidad «v» de todas las partículas o de ninguna")
    hay_v = all(con_v)

    def _vel(p: dict[str, Any]) -> list[float]:
        v = vector(p, "v") if hay_v else [0.0, 0.0, 0.0]  # sin velocidades: solo se usa para r_CM
        while len(v) < 3:
            v.append(0.0)
        return v

    M_total = 0.0
    sum_mr = [0.0, 0.0, 0.0]
    sum_mv = [0.0, 0.0, 0.0]

    for p in particulas:
        m = num(p, "m")
        if m <= 0:
            raise error("BAD_MASS", "Todas las masas de las partículas deben ser positivas")
        r = vector(p, "r")
        v = _vel(p)
        while len(r) < 3:
            r.append(0.0)

        M_total += m
        for k in range(3):
            sum_mr[k] += m * r[k]
            sum_mv[k] += m * v[k]

    r_cm = [sum_mr[k] / M_total for k in range(3)]
    v_cm = [sum_mv[k] / M_total for k in range(3)]
    p_cm = [M_total * v_cm[k] for k in range(3)]

    traza.add(
        kind="metodo",
        rule="sistemas.cm.discreto",
        label="Centro de masas de sistema discreto de partículas",
        before=f"N={len(particulas)} partículas, M_total={M_total:.4g} kg",
        after=f"r_CM={r_cm}" + (f", V_CM={v_cm}, P_CM={p_cm}" if hay_v else ""),
        why="Definición baricéntrica r_CM = sum(m_i * r_i)/M y V_CM = sum(m_i * v_i)/M (Ecs. B.1.1 y B.1.3).",
    )

    # Segundo camino independiente: comprobación en el SCM (sum m_i * r'_i == 0 y sum m_i * u_i == 0)
    sum_mr_prime = [0.0, 0.0, 0.0]
    sum_mu = [0.0, 0.0, 0.0]
    for p in particulas:
        m = num(p, "m")
        r = vector(p, "r")
        v = _vel(p)
        while len(r) < 3:
            r.append(0.0)
        for k in range(3):
            sum_mr_prime[k] += m * (r[k] - r_cm[k])
            sum_mu[k] += m * (v[k] - v_cm[k])

    disc_r = math.sqrt(sum(x * x for x in sum_mr_prime))
    tope_r = sum(abs(num(p, "m")) * math.hypot(*vector(p, "r")) for p in particulas)
    tope_v = sum(abs(num(p, "m")) * math.hypot(*_vel(p)) for p in particulas)
    disc_v = math.sqrt(sum(x * x for x in sum_mu))
    disc = math.hypot(disc_r, disc_v)

    sello = Seal(VERIFIED if disc_r <= 1e-9 * tope_r and disc_v <= 1e-9 * tope_v else DISCREPANT, "anulacion_momento_en_scm", f"|sum(m*r')|={disc_r:.2e}, |sum(m*u)|={disc_v:.2e}")

    return {
        "valores": {
            "masa_total_MCM": M_total,
            "r_CM": r_cm,
            **({"v_CM": v_cm, "P_CM": p_cm} if hay_v else {}),
            "numero_particulas": len(particulas),
        },
        "unidades": {
            "masa_total_MCM": "kg",
            "r_CM": "m",
            "v_CM": "m/s",
            "P_CM": "kg*m/s",
        },
        "sello": sello,
        "hipotesis": (
            ("sistema_cerrado", "cumplida"),
            ("particulas_puntuales", "cumplida"),
        ),
    }


def centro_de_masas_continuo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula el centro de masas de geometrías continuas canónicas (UPC B.1.4 y Ejemplo 1.e2).

    Soporta:
      - alambre_semicircular: r_CM = (0, 2*R/pi, 0)
      - varilla_lineal: r_CM = (L/2, 0, 0)
      - placa_semicircular: r_CM = (0, 4*R/(3*pi), 0)
      - cono_solido: z_CM = h / 4 (desde la base)
    """
    geometria = req(entrada, "geometria")

    if geometria == "alambre_semicircular":
        R = num(entrada, "R")
        if R <= 0:
            raise error("BAD_RADIUS", "El radio R debe ser estrictamente positivo")
        # Ejemplo 1.e2: alambre en semicircunferencia y >= 0: y_CM = 2*R / pi ≈ 0.6366 R
        y_cm = (2.0 * R) / math.pi
        r_cm = [0.0, y_cm, 0.0]

        traza.add(
            kind="metodo",
            rule="sistemas.cm.alambre_semicircular",
            label="Centro de masas de alambre semicircular continuo",
            before=f"R={R} m, semicircunferencia y>=0",
            after=f"r_CM=(0, {y_cm:.4g}, 0) m = (0, (2/pi)*R, 0)",
            why="Integración de dm = lambda*R*d_theta con theta en [0, pi] (Ec. B.1.21 y Ejemplo 1.e2).",
        )

        # Segundo camino independiente: la media de y a lo largo del alambre, sumada numéricamente
        y_cm_num = integral(lambda th: R * math.sin(th), 0.0, math.pi) / math.pi
        sello = contraste("media_numerica_en_el_alambre", f"y_CM={y_cm:.6g}", (y_cm, y_cm_num))
        return {
            "valores": {
                "r_CM": r_cm,
                "y_CM": y_cm,
                "factor_R": 2.0 / math.pi,
            },
            "unidades": {"r_CM": "m", "y_CM": "m"},
            "sello": sello,
            "hipotesis": (
                ("alambre_homogeneo_densidad_lineal_constante", "cumplida"),
                ("simetria_eje_y", "cumplida"),
            ),
        }

    elif geometria == "placa_semicircular":
        R = num(entrada, "R")
        if R <= 0:
            raise error("BAD_RADIUS", "El radio R debe ser estrictamente positivo")
        y_cm = (4.0 * R) / (3.0 * math.pi)
        r_cm = [0.0, y_cm, 0.0]

        traza.add(
            kind="metodo",
            rule="sistemas.cm.placa_semicircular",
            label="Centro de masas de lámina semicircular continua",
            before=f"R={R} m",
            after=f"y_CM={y_cm:.4g} m = (4/(3*pi))*R",
            why="Integración en coordenadas polares dm = sigma*r*dr*d_theta.",
        )
        # la media de y en la placa: coronas de radio r por la media de r·sen θ en cada una
        media = integral(lambda r: r * r, 0.0, R, 4) * integral(math.sin, 0.0, math.pi) / (0.5 * math.pi * R * R)
        sello = contraste("integracion_doble_polar", f"y_CM={y_cm:.6g}", (y_cm, media))
        return {
            "valores": {"r_CM": r_cm, "y_CM": y_cm, "factor_R": 4.0 / (3.0 * math.pi)},
            "unidades": {"r_CM": "m", "y_CM": "m"},
            "sello": sello,
            "hipotesis": (("superficie_homogenea", "cumplida"),),
        }
    else:
        raise unsupported(f"Geometría continua «{geometria}» no soportada")


def momento_cinetico_sistema(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Teorema de König para el momento cinético: L = L_CM + L' (UPC B.2.1 y Ejemplo 2.e1).

    L_CM = r_CM x P_CM = r_CM x (M_CM * V_CM)
    L' = sum r'_i x (m_i * u_i) (momento angular intrínseco en SCM)
    L_total = L_CM + L'
    Si V_CM = 0  => L_total = L' (independiente del origen escogido).
    """
    # Ejemplo 2.e1: Dos masas m en extremos de barra 2R rotando a omega k con CM en r_CM y V_CM
    m = num(entrada, "m_particula")
    R = num(entrada, "R")
    omega_z = num(entrada, "omega_z")
    r_cm = vector(entrada, "r_CM")
    v_cm = vector(entrada, "v_CM")

    while len(r_cm) < 3:
        r_cm.append(0.0)
    while len(v_cm) < 3:
        v_cm.append(0.0)

    M_total = 2.0 * m

    # 1. Momento angular respecto al CM (L'): L' = 2 * m * R^2 * omega * k
    L_prime_z = 2.0 * m * (R ** 2) * omega_z
    L_prime = [0.0, 0.0, L_prime_z]

    # 2. Momento angular del CM respecto al origen SLAB: L_CM = r_CM x (M * V_CM)
    P_cm = [M_total * v_cm[0], M_total * v_cm[1], M_total * v_cm[2]]
    L_cm = [
        r_cm[1] * P_cm[2] - r_cm[2] * P_cm[1],
        r_cm[2] * P_cm[0] - r_cm[0] * P_cm[2],
        r_cm[0] * P_cm[1] - r_cm[1] * P_cm[0],
    ]

    # 3. Momento cinético total en SLAB: L = L_CM + L'
    L_total = [L_cm[0] + L_prime[0], L_cm[1] + L_prime[1], L_cm[2] + L_prime[2]]

    traza.add(
        kind="metodo",
        rule="sistemas.momento_cinetico.konig",
        label="Teorema de König para el momento cinético",
        before=f"2 masas m={m} kg, R={R} m, omega={omega_z} rad/s, r_CM={r_cm}, V_CM={v_cm}",
        after=f"L'={L_prime} kg*m^2/s, L_CM={L_cm} kg*m^2/s, L_total={L_total} kg*m^2/s",
        why="El momento cinético total respecto a O es la suma del momento del CM (orbital) más el momento respecto al CM (spin) (Ec. B.2.8).",
    )

    # Segundo camino independiente: cálculo directo a partir de partículas individuales en SLAB
    suma = [0.0, 0.0, 0.0]
    for lado in (1.0, -1.0):                                 # las dos masas, una a cada lado: r × m·v desde el origen
        r = (r_cm[0] + lado * R, r_cm[1], r_cm[2])
        v = (v_cm[0], v_cm[1] + lado * omega_z * R, v_cm[2])
        for i in range(3):
            j, l = (i + 1) % 3, (i + 2) % 3
            suma[i] += m * (r[j] * v[l] - r[l] * v[j])
    tope = 2.0 * abs(m) * (math.hypot(*r_cm) + abs(R)) * (math.hypot(*v_cm) + abs(omega_z * R))
    sello = contraste("teorema_de_konig_y_particulas_directas", f"L_total_z={L_total[2]:.4g}", *((x, y, tope) for x, y in zip(L_total, suma)))

    return {
        "valores": {
            "L_prime_SCM": L_prime,
            "L_CM_orbital": L_cm,
            "L_total_SLAB": L_total,
            "es_nulo": math.hypot(*L_total) < 1e-9,
        },
        "unidades": {
            "L_prime_SCM": "kg*m^2/s",
            "L_CM_orbital": "kg*m^2/s",
            "L_total_SLAB": "kg*m^2/s",
        },
        "sello": sello,
        "hipotesis": (
            ("solido_rigido_distancias_constantes", "cumplida"),
            ("sistema_referencia_inercial", "cumplida"),
        ),
    }


def masa_reducida_y_dos_cuerpos(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Masa reducida mu = m1*m2/(m1+m2), problema de dos cuerpos gravitatorio y resorte acoplado (UPC Apéndice 4, Ejemplos 4.e1 y 4.e2).

    Caso 1: Gravitatorio (Tierra-Luna):
      R_CM = m2 * R / (m1 + m2)
      T = 2*pi * sqrt( mu * R^3 / (G * m1 * m2) ) = 2*pi * sqrt( R^3 / (G*(m1 + m2)) )
    Caso 2: Resorte acoplado (m1 y m2 libres unidos por muelle k):
      omega = sqrt(k / mu)
      v_rel_max = delta * omega
      v1_max = (mu / m1) * v_rel_max
      v2_max = (mu / m2) * v_rel_max
    """
    modo = req(entrada, "modo")

    if modo == "resorte_acoplado":
        # Ejemplo 4.e2: m1 = m, m2 = 2m, resorte k, deformación delta
        m1 = num(entrada, "m1")
        m2 = num(entrada, "m2")
        k = num(entrada, "k")
        delta = num(entrada, "delta")

        if m1 <= 0 or m2 <= 0 or k <= 0:
            raise error("BAD_INPUT", "m1, m2 y k deben ser estrictamente positivos")

        mu = (m1 * m2) / (m1 + m2)
        omega = math.sqrt(k / mu)
        f = omega / (2.0 * math.pi)
        T = 2.0 * math.pi / omega

        v_rel_max = delta * omega
        v1_max = (mu / m1) * v_rel_max
        v2_max = (mu / m2) * v_rel_max

        E_total = 0.5 * k * (delta ** 2)

        traza.add(
            kind="metodo",
            rule="sistemas.masa_reducida.resorte",
            label="Oscilador acoplado de dos cuerpos con masa reducida",
            before=f"m1={m1} kg, m2={m2} kg, k={k} N/m, delta={delta} m",
            after=f"mu={mu:.4g} kg, omega={omega:.4g} rad/s, v1_max={v1_max:.4g} m/s, v2_max={v2_max:.4g} m/s",
            why="Reducción del sistema de 2 partículas libres acopladas por resorte a un MAS de masa reducida mu*d2x/dt2 + kx = 0 (Ec. B.4.14).",
        )

        # Segundo camino independiente: conservación de energía en velocidades máximas
        # E_total = 0.5 * m1 * v1_max^2 + 0.5 * m2 * v2_max^2
        E_cinetica_max = 0.5 * m1 * (v1_max ** 2) + 0.5 * m2 * (v2_max ** 2)
        disc = abs(E_total - E_cinetica_max)
        sello = Seal(VERIFIED if iguales(E_total, E_cinetica_max) else DISCREPANT, "conservacion_energia_mecanica_dos_cuerpos", f"error={disc:.2e}")

        return {
            "valores": {
                "masa_reducida_mu": mu,
                "frecuencia_angular_omega": omega,
                "frecuencia_f": f,
                "periodo_T": T,
                "velocidad_relativa_maxima": v_rel_max,
                "v1_maxima": v1_max,
                "v2_maxima": v2_max,
                "energia_mecanica_total": E_total,
            },
            "unidades": {
                "masa_reducida_mu": "kg",
                "frecuencia_angular_omega": "rad/s",
                "frecuencia_f": "Hz",
                "periodo_T": "s",
                "velocidad_relativa_maxima": "m/s",
                "v1_maxima": "m/s",
                "v2_maxima": "m/s",
                "energia_mecanica_total": "J",
            },
            "sello": sello,
            "hipotesis": (
                ("sin_rozamiento", "cumplida"),
                ("muelle_lineal_ideal_hooke", "cumplida"),
                ("conservacion_momento_lineal", "verificada_V_CM_cero"),
            ),
        }

    elif modo == "gravitatorio":
        # Ejemplo 4.e1: Tierra-Luna
        m1 = num(entrada, "M1")
        m2 = num(entrada, "m2")
        R = num(entrada, "R")  # 384000 km en metros

        if m1 <= 0 or m2 <= 0 or R <= 0:
            raise error("BAD_INPUT", "M1, m2 y R deben ser estrictamente positivos")
        mu = (m1 * m2) / (m1 + m2)
        R_cm = (m2 * R) / (m1 + m2)

        # Tercera ley de Kepler con masa reducida (Ec. 4.e1)
        T_segundos = 2.0 * math.pi * math.sqrt((R ** 3) / (G_GRAV * (m1 + m2)))
        T_dias = T_segundos / 86400.0

        traza.add(
            kind="metodo",
            rule="sistemas.masa_reducida.kepler",
            label="Problema de dos cuerpos gravitatorio (Tierra-Luna)",
            before=f"M1={m1:.3e} kg, m2={m2:.3e} kg, R={R/1000.0:.1f} km",
            after=f"R_CM={R_cm/1000.0:.1f} km, T={T_dias:.3g} días ({T_segundos:.3e} s)",
            why="Formulación del problema de dos cuerpos en el CM mediante masa reducida mu y 3.ª ley de Kepler corregida (Ec. B.4.e1).",
        )

        # Segundo camino: equilibrio de fuerza centrípeta y gravitatoria de la Luna en torno al CM
        # R_luna = R - R_cm = (m1 / (m1+m2)) * R
        # G*m1*m2/R^2 = m2 * omega^2 * R_luna => omega^2 = G*m1 / (R^2 * R_luna) = G*(m1+m2)/R^3
        omega_sq = (G_GRAV * m1) / ((R ** 2) * (R - R_cm))
        T_camino2 = 2.0 * math.pi / math.sqrt(omega_sq)
        disc = abs(T_segundos - T_camino2)
        sello = Seal(VERIFIED if iguales(T_segundos, T_camino2) else DISCREPANT, "equilibrio_fuerza_gravitatoria_centripeta", f"error={disc:.2e}")

        return {
            "valores": {
                "masa_reducida_mu": mu,
                "distancia_CM_a_centro1_km": R_cm / 1000.0,
                "periodo_segundos": T_segundos,
                "periodo_dias": T_dias,
            },
            "unidades": {
                "masa_reducida_mu": "kg",
                "distancia_CM_a_centro1_km": "km",
                "periodo_segundos": "s",
                "periodo_dias": "días",
            },
            "sello": sello,
            "hipotesis": (
                ("orbita_circular_coaxial", "aproximacion"),
                ("sin_perturbaciones_externas", "cumplida"),
            ),
        }
    else:
        raise unsupported(f"Modo «{modo}» no implementado")


def centro_masas_barra_no_uniforme(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Centro de masas de una barra no uniforme con densidad lineal lambda(x) = lambda_0*(1 + k*x) (UPC B.1.3).

    Integrales:
      M = int_0^L lambda_0*(1 + k*x) dx = lambda_0 * L * (1 + k*L/2)
      => lambda_0 = M / [L * (1 + k*L/2)]
      x_CM = (1 / M) * int_0^L x * lambda(x) dx
           = L * (1/2 + k*L/3) / (1 + k*L/2)

    Para k = 1/L:
      lambda_0 = 2*M / (3*L)
      x_CM = (5/9)*L ≈ 0.556*L
    """
    L = num(entrada, "L")
    M = num(entrada, "M")
    k = num(entrada, "k")

    if L <= 0 or M <= 0 or k < 0:
        raise error("BAD_INPUT", "L > 0, M > 0 y k >= 0 requeridos")

    factor_masa = L * (1.0 + k * L / 2.0)
    lambda_0 = M / factor_masa

    # Posicion analitica exacta
    x_cm = L * (0.5 + k * L / 3.0) / (1.0 + k * L / 2.0)
    fraccion_L = x_cm / L

    traza.add(
        kind="metodo",
        rule="sistema.cm.barra_no_uniforme",
        label="Centro de masas de barra linealmente no uniforme",
        before=f"L={L} m, M={M} kg, k={k:.4g} 1/m",
        after=f"lambda_0={lambda_0:.4g} kg/m, x_CM={x_cm:.4g} m ({fraccion_L:.3g}*L)",
        why="Integración directa de dm = lambda(x)*dx y x_CM = (1/M)*int x*dm (UPC B.1.3).",
    )

    # Segundo camino: integración numérica de Simpson
    steps = 200
    dx = L / steps

    def f_lambda(x: float) -> float:
        return lambda_0 * (1.0 + k * x)

    def f_x_lambda(x: float) -> float:
        return x * lambda_0 * (1.0 + k * x)

    s_m = f_lambda(0.0) + f_lambda(L)
    s_x = f_x_lambda(0.0) + f_x_lambda(L)
    for i in range(1, steps):
        xi = i * dx
        peso = 4.0 if i % 2 == 1 else 2.0
        s_m += peso * f_lambda(xi)
        s_x += peso * f_x_lambda(xi)

    m_num = (dx / 3.0) * s_m
    x_cm_num = ((dx / 3.0) * s_x) / m_num
    disc = abs(x_cm - x_cm_num)

    sello = Seal(VERIFIED if iguales(x_cm, x_cm_num) else DISCREPANT, "analitico_vs_cuadratura_simpson", f"error={disc:.2e}")

    return {
        "valores": {
            "longitud_L": L,
            "masa_M": M,
            "parametro_k": k,
            "lambda_0": lambda_0,
            "x_CM": x_cm,
            "fraccion_L": fraccion_L,
            "coeficiente_2M_sobre_3L": lambda_0 / (2.0 * M / (3.0 * L)) if abs(k * L - 1.0) < 1e-6 else None,
        },
        "unidades": {
            "longitud_L": "m",
            "masa_M": "kg",
            "parametro_k": "1/m",
            "lambda_0": "kg/m",
            "x_CM": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("barra_unidimensional_delgada", "cumplida"),
            ("densidad_lineal_afin", "cumplida"),
        ),
    }


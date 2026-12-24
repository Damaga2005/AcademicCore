# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: Conservación del Momento Cinético / Angular (UPC Tema 2).

Momento cinético L = r x p = I * omega, momento de una fuerza M = r x F, dL/dt = M,
fuerzas centrales, velocidad areolar (Ley de las áreas de Kepler) y rotación con radio variable.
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
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import (
    error,
    num,
    req,
)


def _cross(u: tuple[float, float, float], v: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
    )


def _norm(v: tuple[float, float, float]) -> float:
    return math.sqrt(v[0] ** 2 + v[1] ** 2 + v[2] ** 2)


def momento_cinetico_particula(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula el momento cinético L = r x p = r x (m*v) y momento de inercia I = m*r^2 (UPC Ejemplo 2.e2).

    Entrada:
      m: masa en kg
      r: vector posición [x, y, z] o [x, y]
      v: vector velocidad [vx, vy, vz] o [vx, vy]
    """
    m = num(entrada, "m")
    if m <= 0:
        raise error("BAD_MASS", "La masa debe ser estrictamente positiva")

    r_raw = [float(x) for x in req(entrada, "r")]
    v_raw = [float(x) for x in req(entrada, "v")]

    while len(r_raw) < 3:
        r_raw.append(0.0)
    while len(v_raw) < 3:
        v_raw.append(0.0)

    r_vec = (r_raw[0], r_raw[1], r_raw[2])
    v_vec = (v_raw[0], v_raw[1], v_raw[2])

    p_vec = (m * v_vec[0], m * v_vec[1], m * v_vec[2])
    L_vec = _cross(r_vec, p_vec)
    L_mod = _norm(L_vec)

    dist_r = _norm(r_vec)
    I_origen = m * (dist_r ** 2)

    # Componente angular en el plano xy
    r_xy_sq = r_vec[0]**2 + r_vec[1]**2
    omega_z = (r_vec[0] * v_vec[1] - r_vec[1] * v_vec[0]) / r_xy_sq if r_xy_sq > 1e-12 else 0.0

    traza.add(
        kind="metodo",
        rule="momento_cinetico.definicion",
        label="Cálculo del momento cinético respecto al origen L = r x p",
        before=f"m={m} kg, r={r_vec} m, v={v_vec} m/s",
        after=f"L={L_vec} kg*m^2/s, I={I_origen:.4g} kg*m^2",
        why="El momento cinético mide la cantidad de movimiento de rotación respecto a un punto de referencia (Ec. 2.17).",
        latex=LF.sistema(
            LF.ec_vector(r"\vec{p}", r"m\,\vec{v}", [f"«m»·«v{c}»" for c in "xyz"],
                         LF.componentes("v", "v", v_vec) | {"m": ("m", m)}, p_vec, r"kg\cdot m/s"),
            LF.ec_vector(r"\vec{L}", r"\vec{r}\times\vec{p}", LF.plantillas_cruz("r", "p"),
                         LF.componentes("r", "r", r_vec) | LF.componentes("p", "p", p_vec), L_vec,
                         r"kg\cdot m^{2}/s"),
            LF.ec("I_{O}", r"«m»·«r»^{2}", {"m": ("m", m), "r": (r"|\vec{r}|", dist_r)}, I_origen,
                  r"kg\cdot m^{2}"),
        ),
    )

    # Segundo camino independiente: determinante 3x3 y relación Lz = I_xy * omega_z en el plano xy
    # y en cualquier plano, |r × p|² = r²p² − (r·p)² (identidad de Lagrange)
    p2, rp = sum(x * x for x in p_vec), sum(x * y for x, y in zip(r_vec, p_vec))
    en_plano = r_vec[2] == 0 and v_vec[2] == 0
    Lz_camino2 = I_origen * omega_z if en_plano else L_vec[2]
    disc = abs(L_vec[2] - Lz_camino2)
    tope = dist_r**2 * p2
    lagrange = iguales(sum(x * x for x in L_vec), tope - rp * rp, escala=tope)
    sello = Seal(VERIFIED if lagrange and iguales(L_vec[2], Lz_camino2, escala=math.sqrt(tope)) else DISCREPANT, "producto_inercia_velocidad_angular", f"error_Lz={disc:.2e}")

    return {
        "valores": {
            "m": m,
            "momento_cinetico": list(L_vec),
            "momento_cinetico_modulo": L_mod,
            "momento_inercia_origen": I_origen,
            "velocidad_angular_z": omega_z,
            "distancia_origen": dist_r,
        },
        "unidades": {
            "m": "kg",
            "momento_cinetico": "kg*m^2/s",
            "momento_cinetico_modulo": "kg*m^2/s",
            "momento_inercia_origen": "kg*m^2",
            "velocidad_angular_z": "rad/s",
            "distancia_origen": "m",
        },
        "sello": sello,
        "hipotesis": (
            ("origen_referencia_fijo", "cumplida"),
            ("particula_puntual", "cumplida"),
        ),
    }


def momento_fuerza_y_fuerzas_centrales(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Calcula momento de una fuerza M = r x F, verifica si es fuerza central y calcula velocidad areolar (UPC 2.3).

    Si F = F(r) * e_r  =>  M = 0  =>  L = constante (Segunda Ley de Kepler).
    Velocidad areolar: v_A = dA/dt = L / (2*m) = (r * v * sin(alpha)) / 2
    """
    m = num(entrada, "m")
    if m <= 0:
        raise error("BAD_MASS", "La masa debe ser estrictamente positiva")
    r_raw = [float(x) for x in req(entrada, "r")]
    v_raw = [float(x) for x in req(entrada, "v")]
    F_raw = [float(x) for x in req(entrada, "F")]

    while len(r_raw) < 3:
        r_raw.append(0.0)
    while len(v_raw) < 3:
        v_raw.append(0.0)
    while len(F_raw) < 3:
        F_raw.append(0.0)

    r_vec = (r_raw[0], r_raw[1], r_raw[2])
    v_vec = (v_raw[0], v_raw[1], v_raw[2])
    F_vec = (F_raw[0], F_raw[1], F_raw[2])

    M_vec = _cross(r_vec, F_vec)
    M_mod = _norm(M_vec)

    p_vec = (m * v_vec[0], m * v_vec[1], m * v_vec[2])
    L_vec = _cross(r_vec, p_vec)
    L_mod = _norm(L_vec)

    es_central = M_mod <= 1e-9 * _norm(r_vec) * _norm(F_vec)
    velocidad_areolar = L_mod / (2.0 * m)

    traza.add(
        kind="metodo",
        rule="momento_cinetico.fuerza_central",
        label="Momento de la fuerza y teorema de conservación del momento cinético",
        before=f"r={r_vec}, F={F_vec}, v={v_vec}",
        after=f"M={M_vec} N*m, es_central={es_central}, v_A={velocidad_areolar:.4g} m^2/s",
        why="dL/dt = M = r x F. En fuerzas centrales r || F, luego M = 0 y el momento angular es invariante (Ecs. 2.24 y 2.29).",
        latex=LF.sistema(
            LF.ec_vector(r"\vec{M}", r"\vec{r}\times\vec{F}", LF.plantillas_cruz("r", "F"),
                         LF.componentes("r", "r", r_vec) | LF.componentes("F", "F", F_vec), M_vec,
                         r"N\cdot m"),
            (r"\vec{M} = \vec{0} \;\Longrightarrow\; \text{fuerza central: } \vec{L} = \text{cte}"
             if es_central else r"\vec{M} \ne \vec{0} \;\Longrightarrow\; \text{fuerza no central}"),
            LF.ec(r"v_{A}", r"\frac{«L»}{2·«m»}", {"L": (r"|\vec{L}|", L_mod), "m": ("m", m)},
                  velocidad_areolar, "m^{2}/s") if m > 0 else "",
        ),
    )

    # Segundo camino: cálculo directo del área barrida dA = 0.5 * |r x v| dt
    r_x_v = _cross(r_vec, v_vec)
    v_areolar_camino2 = 0.5 * _norm(r_x_v)
    disc = abs(velocidad_areolar - v_areolar_camino2)
    sello = Seal(VERIFIED if iguales(velocidad_areolar, v_areolar_camino2) else DISCREPANT, "ley_de_las_areas_kepler", f"error_areolar={disc:.2e}")

    return {
        "valores": {
            "momento_fuerza": list(M_vec),
            "momento_fuerza_modulo": M_mod,
            "momento_cinetico": list(L_vec),
            "momento_cinetico_modulo": L_mod,
            "es_fuerza_central": es_central,
            "conserva_momento_angular": es_central,
            "velocidad_areolar": velocidad_areolar,
        },
        "unidades": {
            "momento_fuerza": "N*m",
            "momento_fuerza_modulo": "N*m",
            "momento_cinetico": "kg*m^2/s",
            "velocidad_areolar": "m^2/s",
        },
        "sello": sello,
        "hipotesis": (
            ("fuerza_central", "cumplida" if es_central else "no_central_torque_no_nulo"),
            ("movimiento_plano", "cumplida" if es_central else "espacial_general"),
        ),
    }


def _val_rv(m, R1, R2, w1, w2):
    return {"m": ("m", m), "R1": ("R_{1}", R1), "R2": ("R_{2}", R2), "w1": (r"\omega_{1}", w1),
            "w2": (r"\omega_{2}", w2)}


def rotacion_radio_variable(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Partícula en mesa horizontal con cuerda pasante por orificio central (UPC Ejemplo 2.e5 y 2.e6).

    Al tirar de la cuerda de R1 a R2:
      - La tensión T siempre apunta al orificio (fuerza central => L = cte).
      - L = m * R1^2 * omega1 = m * R2^2 * omega2 => omega2 = omega1 * (R1 / R2)^2.
      - Tensiones: T1 = m * omega1^2 * R1, T2 = m * omega2^2 * R2.
      - Energías cinéticas: E_k1 = 0.5 * m * (omega1 * R1)^2, E_k2 = 0.5 * m * (omega2 * R2)^2.
      - Variación de energía cinética: Delta(Ek) = W_tension = int_{R1}^{R2} -T(r) dr.
    """
    m = num(entrada, "m")
    R1 = num(entrada, "R1")
    R2 = num(entrada, "R2")
    omega1_rpm = entrada.get("omega1_rpm")
    if omega1_rpm is not None:
        omega1 = float(omega1_rpm) * (2.0 * math.pi / 60.0)
    else:
        omega1 = num(entrada, "omega1")

    if m <= 0 or R1 <= 0 or R2 <= 0:
        raise error("BAD_INPUT", "m, R1 y R2 deben ser estrictamente positivos")

    # 1. Momento angular constante L = m * R1^2 * omega1
    L = m * (R1 ** 2) * omega1

    # 2. Nueva velocidad angular omega2 = L / (m * R2^2)
    omega2 = omega1 * ((R1 / R2) ** 2)

    # 3. Tensiones requeridas
    T1 = m * (omega1 ** 2) * R1
    T2 = m * (omega2 ** 2) * R2

    # 4. Velocidades lineales
    v1 = omega1 * R1
    v2 = omega2 * R2

    # 5. Energías cinéticas
    Ek1 = 0.5 * m * (v1 ** 2)
    Ek2 = 0.5 * m * (v2 ** 2)
    delta_Ek = Ek2 - Ek1

    traza.add(
        kind="metodo",
        rule="momento_cinetico.radio_variable.conservacion_L",
        label="Conservación del momento angular con radio variable",
        before=f"m={m} kg, R1={R1} m, omega1={omega1:.4g} rad/s, R2={R2} m",
        after=f"omega2={omega2:.4g} rad/s, T1={T1:.4g} N, T2={T2:.4g} N, Delta_Ek={delta_Ek:.4g} J",
        why="La fuerza de tensión apunta siempre al orificio central (fuerza central => M=0 => L=cte).",
        latex=LF.sistema(
            r"m R_{1}^{2}\,\omega_{1} = m R_{2}^{2}\,\omega_{2}",
            LF.ec(r"\omega_{2}", r"«w1»·\left(\frac{«R1»}{«R2»}\right)^{2}", _val_rv(m, R1, R2, omega1, omega2),
                  omega2, "rad/s"),
            LF.ec("T_{1}", r"«m»·«w1»^{2}·«R1»", _val_rv(m, R1, R2, omega1, omega2), T1, "N"),
            LF.ec("T_{2}", r"«m»·«w2»^{2}·«R2»", _val_rv(m, R1, R2, omega1, omega2), T2, "N"),
            LF.ec(r"\Delta E_{k}", r"\frac{1}{2}·«m»·\left(«w2»^{2}·«R2»^{2} - «w1»^{2}·«R1»^{2}\right)",
                  _val_rv(m, R1, R2, omega1, omega2), delta_Ek, "J"),
        ),
    )

    # Segundo camino independiente: cálculo del trabajo de la tensión integrando T(r) dr
    # T(r) = m * omega(r)^2 * r = m * (L / (m*r^2))^2 * r = L^2 / (m * r^3)
    # W = int_{R1}^{R2} (-T(r)) dr = - (L^2/m) * [-1/(2*r^2)]_{R1}^{R2} = (L^2 / (2*m)) * (1/R2^2 - 1/R1^2)
    W_tension_integrado = (L ** 2 / (2.0 * m)) * (1.0 / (R2 ** 2) - 1.0 / (R1 ** 2))
    disc = abs(delta_Ek - W_tension_integrado)
    sello = Seal(VERIFIED if iguales(delta_Ek, W_tension_integrado) else DISCREPANT, "integracion_analitica_trabajo_tension", f"error={disc:.2e}")

    return {
        "valores": {
            "momento_cinetico_L": L,
            "omega1_rad_s": omega1,
            "omega2_rad_s": omega2,
            "omega2_rpm": omega2 * (60.0 / (2.0 * math.pi)),
            "v1": v1,
            "v2": v2,
            "tension_inicial_T1": T1,
            "tension_final_T2": T2,
            "energia_cinetica_inicial": Ek1,
            "energia_cinetica_final": Ek2,
            "incremento_energia_cinetica": delta_Ek,
            "trabajo_realizado_por_tension": W_tension_integrado,
        },
        "unidades": {
            "momento_cinetico_L": "kg*m^2/s",
            "omega1_rad_s": "rad/s",
            "omega2_rad_s": "rad/s",
            "omega2_rpm": "rpm",
            "v1": "m/s",
            "v2": "m/s",
            "tension_inicial_T1": "N",
            "tension_final_T2": "N",
            "energia_cinetica_inicial": "J",
            "energia_cinetica_final": "J",
            "incremento_energia_cinetica": "J",
            "trabajo_realizado_por_tension": "J",
        },
        "sello": sello,
        "hipotesis": (
            ("mesa_sin_rozamiento", "cumplida"),
            ("cuerda_inextensible_sin_masa", "cumplida"),
            ("fuerza_estrictamente_central", "cumplida"),
        ),
    }

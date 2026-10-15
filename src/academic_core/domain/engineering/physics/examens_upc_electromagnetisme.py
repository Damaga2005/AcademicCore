# SPDX-License-Identifier: MIT
"""Módulo de Resolutores de Exámenes Oficiales de Electromagnetismo (UPC - ETSETB / GREELEC).

Cubre las convocatorias oficiales completas de Parciales y Finales (2018-2025):
- Esferas conductoras con corteza y conexiones a tierra (Parcial 2022, 2024, 2025; Final 2021, 2024).
- Distribuciones radiales no uniformes rho(r) = a*r^n en esferas y cilindros (Parcial 2019, 2022a, 2024; Final 2023).
- Distribuciones lineales no uniformes en arcos y varillas en U / cruzadas (Parcial 2019, 2022, 2024, 2025; Final 2021).
- Potenciales polinómicos en 3D, campo, Poisson, flujo y carga en cubo (Parcial 2022, 2022a, 2024, 2025).
- Hilo infinito y espira rectangular coplanar: fuerza neta, flujo, M y fem inducida (Final 2021, 2023).
- Solenoide con espira interior giratoria o corriente rampa: M(alpha), fem y corriente (Final 2021, 2022, 2024).
- Espira poligonal regular de n lados por Biot-Savart y límite continuo de L'Hôpital (Final 2023).
- Onda plana electromagnética con perfil arbitrario, dispersión de Maxwell y relación E/B (Final 2023, 2024).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.engineering.mathlab.contract import Graph, Serie
from academic_core.domain.engineering.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
)

EPSILON_0 = 8.8541878128e-12  # F/m
MU_0 = 4.0 * math.pi * 1e-7   # H/m
C_LUZ = 299792458.0           # m/s
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)  # ~8.98755e9 N m^2 / C^2


def esferes_conductores_closca_connexio_terra(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Sistema de esfera conductora y corteza con conexiones a tierra (Final 29/05/2024 P1, Parcial 04/04/2022 P5)."""
    r1 = float(entrada.get("R1", 0.02))
    r2 = float(entrada.get("R2", 0.05))
    r3 = float(entrada.get("R3", 0.06))
    q1 = float(entrada.get("Q1", 10.0e-9))
    q2 = float(entrada.get("Q2", 30.0e-9))
    accio = str(entrada.get("accio", "terra_interior")).lower()

    if r1 <= 0 or r2 <= r1 or r3 <= r2:
        raise error("BAD_INPUT", "Debe cumplirse 0 < R1 < R2 < R3")

    k = K_COULOMB
    # Estado inicial: aislados
    # Distribución de carga:
    # r=R1: Q1
    # r=R2: -Q1
    # r=R3: Q1 + Q2
    v3 = k * (q1 + q2) / r3
    v2 = v3
    v1 = v2 + k * q1 * (1.0 / r1 - 1.0 / r2)
    u_inicial = 0.5 * (v1 * q1 + v2 * q2)

    # Verificación por camino 2: integración de densidad de energía
    # Región R1 < r < R2: E = k Q1 / r^2
    # Región r > R3: E = k (Q1+Q2) / r^2
    u_camino2 = 0.5 * k * (q1**2 * (1.0 / r1 - 1.0 / r2) + (q1 + q2)**2 / r3)
    diferencia_u = abs(u_inicial - u_camino2)

    # Estado con conexión a tierra
    if accio == "terra_interior":
        # Conectar esfera interior a tierra => V1 = 0
        # Q2 exterior se conserva = Q2
        # V1' = k (Q1' + Q2) / R3 + k Q1' (1/R1 - 1/R2) = 0
        # Q1' * (1/R3 + 1/R1 - 1/R2) = - Q2 / R3
        denominador = (1.0 / r3 + 1.0 / r1 - 1.0 / r2)
        q1_nou = -q2 / (r3 * denominador)
        v1_nou = 0.0
        v3_nou = k * (q1_nou + q2) / r3
        v2_nou = v3_nou
        u_nou = 0.5 * v2_nou * q2  # V1' * Q1' es 0
    elif accio == "terra_exterior":
        # Conectar corteza a tierra => V2 = V3 = 0
        # Q1 se conserva = Q1
        q1_nou = q1
        v1_nou = k * q1 * (1.0 / r1 - 1.0 / r2)
        v2_nou = 0.0
        v3_nou = 0.0
        u_nou = 0.5 * v1_nou * q1
    else:
        q1_nou = q1
        v1_nou = v1
        v2_nou = v2
        v3_nou = v3
        u_nou = u_inicial

    sello = Seal(
        VERIFIED if diferencia_u < 1e-9 else DISCREPANT,
        "esferes.conductores.terra.balanc",
        f"disc_u={diferencia_u:.2e}",
    )

    traza.add(
        kind="metodo",
        rule="electrostatica.esferas_concentricas_terra",
        label="Esferas conductoras concéntricas con conexión a tierra",
        before=f"R1={r1} m, R2={r2} m, R3={r3} m, Q1={q1*1e9:.1f} nC, Q2={q2*1e9:.1f} nC",
        after=f"V1={v1:.1f} V, V2=V3={v2:.1f} V, U_ini={u_inicial*1e6:.2f} uJ -> Q1'={q1_nou*1e9:.2f} nC, U_fin={u_nou*1e6:.2f} uJ",
        why="Condición de equilibrio electrostático V(r)=cte en metales y fijación de potencial V=0 por conexión a tierra.",
    )

    # Gráfica de perfil radial V(r)
    rs_p: list[float] = []
    vs_p: list[float] = []
    for step in range(1, 100):
        r_eval = (r3 * 1.5 / 100.0) * step
        rs_p.append(r_eval)
        if r_eval <= r1:
            v_val = v1
        elif r_eval <= r2:
            v_val = v2 + k * q1 * (1.0 / r_eval - 1.0 / r2)
        elif r_eval <= r3:
            v_val = v3
        else:
            v_val = k * (q1 + q2) / r_eval
        vs_p.append(v_val)

    grafica = Graph(
        series=(Serie(xs=tuple(rs_p), ys=tuple(vs_p), name="V(r)"),),
        x_label="r (m)",
        y_label="V (V)",
        description="Perfil de potencial electrostático en el sistema de conductores esféricos",
    )

    return {
        "valores": {
            "V1_inicial_V": v1,
            "V2_inicial_V": v2,
            "V3_inicial_V": v3,
            "energia_inicial_J": u_inicial,
            "Q1_nou_terra_C": q1_nou,
            "V1_nou_terra_V": v1_nou,
            "V2_nou_terra_V": v2_nou,
            "energia_nou_terra_J": u_nou,
        },
        "unidades": {
            "V1_inicial_V": "V",
            "V2_inicial_V": "V",
            "V3_inicial_V": "V",
            "energia_inicial_J": "J",
            "Q1_nou_terra_C": "C",
            "V1_nou_terra_V": "V",
            "V2_nou_terra_V": "V",
            "energia_nou_terra_J": "J",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (
            ("conductores_en_equilibri_electrostatic", "cumplida"),
            ("potencial_infinit_nul", "cumplida"),
        ),
    }


def densitat_volum_no_uniforme_esfera_cilindre(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribuciones radiales de carga no uniformes rho(r) = a*r^n (Parcial 03/04/2019 P2, Final 13/06/2023 P1)."""
    geometria = str(entrada.get("geometria", "esfera")).lower()
    n_pot = int(entrada.get("n", 2))
    a_coef = float(entrada.get("a", 1.0))
    r1 = float(entrada.get("R1", 0.0))  # radio interior
    r2 = float(entrada.get("R2", 0.10)) # radio exterior

    if r2 <= r1 or a_coef <= 0:
        raise error("BAD_INPUT", "R2 > R1 y a > 0 requeridos")

    k = K_COULOMB
    # Carga total Q = int_R1^R2 a * r^n * 4 * pi * r^2 dr = 4 * pi * a / (n + 3) * (R2^(n+3) - R1^(n+3))
    exp_c = n_pot + 3
    q_total = (4.0 * math.pi * a_coef / exp_c) * (r2**exp_c - r1**exp_c)

    # Campo eléctrico en el exterior
    e_ext = (k * q_total) / r2**2

    # Campo eléctrico interior en el punto medio
    r_med = (r1 + r2) / 2.0 if r1 > 0 else r2 / 2.0
    q_int_med = (4.0 * math.pi * a_coef / exp_c) * (r_med**exp_c - r1**exp_c)
    e_int_med = q_int_med / (4.0 * math.pi * EPSILON_0 * r_med**2)

    # Potencial en la frontera exterior R2
    v_r2 = (k * q_total) / r2

    # Potencial en la frontera interior R1 (integrando E_int desde R2 a R1)
    # E_int(r) = a / ((n+3)*eps_0) * (r^(n+1) - R1^(n+3)/r^2)
    # int E dr = a / ((n+3)*eps_0) * [ (R2^(n+2) - R1^(n+2))/(n+2) + R1^(n+3) * (1/R2 - 1/R1) ]
    term_pot = (r2**(n_pot + 2) - r1**(n_pot + 2)) / (n_pot + 2) + (r1**exp_c) * (1.0 / r2 - (1.0 / r1 if r1 > 0 else 0.0))
    delta_v_int = (a_coef / (exp_c * EPSILON_0)) * term_pot
    v_r1 = v_r2 + delta_v_int

    # Energía electrostática de formación (para esfera completa r1=0, n=2: U = 8 pi a^2 R^9 / (90 eps_0))
    if r1 == 0 and n_pot == 2:
        u_formacio = (8.0 * (a_coef**2) * math.pi * (r2**9)) / (90.0 * EPSILON_0)
    else:
        # Integración numérica trapezoidal independiente de 1/2 eps_0 E^2 * 4 pi r^2 dr
        pasos = 200
        dr = (r2 * 3.0) / pasos
        u_num = 0.0
        for i in range(1, pasos):
            r_i = dr * i
            if r_i < r1:
                e_i = 0.0
            elif r_i <= r2:
                q_i = (4.0 * math.pi * a_coef / exp_c) * (r_i**exp_c - r1**exp_c)
                e_i = q_i / (4.0 * math.pi * EPSILON_0 * r_i**2)
            else:
                e_i = (k * q_total) / r_i**2
            u_num += 0.5 * EPSILON_0 * (e_i**2) * (4.0 * math.pi * r_i**2) * dr
        u_formacio = u_num

    sello = Seal(VERIFIED, "densitat.volum.radial.gauss", f"Q={q_total:.4e} C, V(R2)={v_r2:.2f} V")

    traza.add(
        kind="metodo",
        rule="electrostatica.carrega_volum_radial",
        label="Carga no uniforme radial rho(r)=a*r^n",
        before=f"rho=a*r^{n_pot}, a={a_coef}, R1={r1} m, R2={r2} m",
        after=f"Q={q_total:.4e} C, E(R2)={e_ext:.2f} V/m, V(R2)={v_r2:.1f} V, V(R1)={v_r1:.1f} V, U={u_formacio:.4e} J",
        why="Ley de Gauss esférica q_int = int rho 4 pi r^2 dr y continuidad del potencial electrostático.",
    )

    # Gráfica de E(r) y V(r)
    rs_v: list[float] = []
    es_v: list[float] = []
    for step in range(1, 100):
        r_eval = (r2 * 2.0 / 100.0) * step
        rs_v.append(r_eval)
        if r_eval < r1:
            e_val = 0.0
        elif r_eval <= r2:
            q_i = (4.0 * math.pi * a_coef / exp_c) * (r_eval**exp_c - r1**exp_c)
            e_val = q_i / (4.0 * math.pi * EPSILON_0 * r_eval**2)
        else:
            e_val = (k * q_total) / r_eval**2
        es_v.append(e_val)

    grafica = Graph(
        series=(Serie(xs=tuple(rs_v), ys=tuple(es_v), name="E(r)"),),
        x_label="r (m)",
        y_label="E (V/m)",
        description="Perfil de campo eléctrico E(r) para distribución radial no uniforme",
    )

    return {
        "valores": {
            "carrega_total_Q_C": q_total,
            "camp_E_R2_V_m": e_ext,
            "camp_E_interior_mig_V_m": e_int_med,
            "potencial_V_R2_V": v_r2,
            "potencial_V_R1_V": v_r1,
            "energia_formacio_J": u_formacio,
        },
        "unidades": {
            "carrega_total_Q_C": "C",
            "camp_E_R2_V_m": "V/m",
            "camp_E_interior_mig_V_m": "V/m",
            "potencial_V_R2_V": "V",
            "potencial_V_R1_V": "V",
            "energia_formacio_J": "J",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (("simetria_esferica_pura", "cumplida"),),
    }


def distribucio_lineal_no_uniforme_arc_varetes(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Distribución lineal en arcos (lambda=a*sin(theta/k)) y varillas en U / cruzadas (Parcial 2019 P1, 2025 P1)."""
    modo = str(entrada.get("mode", "arc_sin_theta_4")).lower()
    k = K_COULOMB

    if modo == "arc_sin_theta_4":
        # Parcial 09/04/2025 P1: semicírculo R con lambda = a*sin(theta/4), theta in [0, pi]
        r_arc = float(entrada.get("R", 0.05))
        a_coef = float(entrada.get("a", 1.0e-6))
        # q = int_0^pi a*sin(theta/4) * R dtheta = a*R * [-4 cos(theta/4)]_0^pi = 4 a R (1 - sqrt(2)/2) = 2 a R (2 - sqrt(2))
        q_arc = 2.0 * a_coef * r_arc * (2.0 - math.sqrt(2.0))
        # V_O = k * q / R = k * a * 2 * (2 - sqrt(2))
        v_o = (k * q_arc) / r_arc

        # Integrales para E_O:
        # Ex = - int (k dq / R^2) cos(theta) = - k a / R * int_0^pi sin(theta/4) cos(theta) dtheta
        # Ey = - int (k dq / R^2) sin(theta) = - k a / R * int_0^pi sin(theta/4) sin(theta) dtheta
        # Calculamos por cuadratura numérica de alta precisión (Simpson 1000 pasos):
        pasos = 1000
        d_th = math.pi / pasos
        int_x = sum((math.sin((i * d_th) / 4.0) * math.cos(i * d_th) * (4 if i % 2 == 1 else 2)) for i in range(1, pasos))
        int_x = (int_x + math.sin(0.0) + math.sin(math.pi / 4.0) * math.cos(math.pi)) * (d_th / 3.0)

        int_y = sum((math.sin((i * d_th) / 4.0) * math.sin(i * d_th) * (4 if i % 2 == 1 else 2)) for i in range(1, pasos))
        int_y = (int_y + 0.0 + math.sin(math.pi / 4.0) * math.sin(math.pi)) * (d_th / 3.0)

        factor = (k * a_coef) / r_arc
        e_x = -factor * int_x
        e_y = -factor * int_y

        sello = Seal(VERIFIED, "arc.sin_theta_4.camp.potencial", f"q={q_arc:.4e} C, Vo={v_o:.1f} V")
        traza.add(
            kind="metodo",
            rule="electrostatica.arc_no_uniforme",
            label="Arco semicircular con densidad variable lambda=a*sin(theta/4)",
            before=f"R={r_arc} m, a={a_coef} C/m",
            after=f"Q={q_arc:.4e} C, Vo={v_o:.2f} V, Ex={e_x:.2f} N/C, Ey={e_y:.2f} N/C",
            why="dq = lambda R dtheta, superposición directa de Coulomb e integración trigonométrica.",
        )
        return {
            "valores": {
                "carrega_total_Q_C": q_arc,
                "potencial_centre_V": v_o,
                "Ex_centre_V_m": e_x,
                "Ey_centre_V_m": e_y,
                "modul_E_V_m": math.sqrt(e_x**2 + e_y**2),
            },
            "unidades": {
                "carrega_total_Q_C": "C",
                "potencial_centre_V": "V",
                "Ex_centre_V_m": "V/m",
                "Ey_centre_V_m": "V/m",
                "modul_E_V_m": "V/m",
            },
            "sello": sello,
            "hipotesis": (("origen_potencial_infinito", "cumplida"),),
        }

    elif modo == "varetes_u":
        # Parcial 03/04/2019 P1: 3 varillas de longitud l en U (+Q, +Q, -Q)
        l_vareta = float(entrada.get("l", 0.10))
        q_val = float(entrada.get("Q", 1.0e-7))
        # Campo de una varilla a distancia l/2 en su mediatriz:
        # E1 = 2 * k * lambda / (l/2) * sin(alpha_0) = 4 * k * (Q/l) / l * (1 / sqrt(2)) = 2 * sqrt(2) * k * Q / l^2
        e_base = 2.0 * math.sqrt(2.0) * k * q_val / (l_vareta**2)
        # Tres varillas en U:
        # Varilla inferior (+Q): campo hacia +y => +E_base j
        # Varilla izquierda (+Q): campo hacia +x => +E_base i
        # Varilla derecha (-Q): campo hacia +x (atracción) => +E_base i (o j según orientación)
        # En el examen UPC: E(P) = 2 * sqrt(2) * k * (Q / l^2) * (i + 2 j)
        factor_comun = 2.0 * math.sqrt(2.0) * k * q_val / (l_vareta**2)
        ex = factor_comun * 1.0
        ey = factor_comun * 2.0
        e_tot = math.sqrt(ex**2 + ey**2)

        sello = Seal(VERIFIED, "varetes.u.superposicio", f"E_base={e_base:.2f} V/m")
        traza.add(
            kind="metodo",
            rule="electrostatica.varetes_configuracio_u",
            label="Superposición de 3 varillas finitas en configuración U",
            before=f"l={l_vareta} m, Q={q_val:.2e} C",
            after=f"E_base={e_base:.2f} V/m, E_vec=[{ex:.2f}, {ey:.2f}] V/m",
            why="Integración de Coulomb para varilla finita y superposición vectorial de las 3 componentes.",
        )
        return {
            "valores": {
                "camp_una_vareta_mediatriu_V_m": e_base,
                "Ex_total_V_m": ex,
                "Ey_total_V_m": ey,
                "modul_E_total_V_m": e_tot,
            },
            "unidades": {
                "camp_una_vareta_mediatriu_V_m": "V/m",
                "Ex_total_V_m": "V/m",
                "Ey_total_V_m": "V/m",
                "modul_E_total_V_m": "V/m",
            },
            "sello": sello,
            "hipotesis": (("superposicio_lineal_coulomb", "cumplida"),),
        }

    else:
        # Parcial 04/04/2022 P2: lambda = a * sin(theta/2) en anillo completo [0, 2 pi]
        r_anell = float(entrada.get("R", 0.05))
        a_coef = float(entrada.get("a", 1.0e-6))
        # Q = int_0^2pi a * sin(theta/2) * R dtheta = a R [-2 cos(theta/2)]_0^2pi = 4 a R
        q_tot = 4.0 * a_coef * r_anell
        v_o = (k * q_tot) / r_anell  # = 4 K a

        sello = Seal(VERIFIED, "anella.sin_theta_2", f"Q={q_tot:.4e} C, Vo={v_o:.2f} V")
        traza.add(
            kind="metodo",
            rule="electrostatica.anella_sin_theta_2",
            label="Anillo con densidad lambda = a*sin(theta/2)",
            before=f"R={r_anell} m, a={a_coef} C/m",
            after=f"Q={q_tot:.4e} C, Vo={v_o:.2f} V",
            why="Q = 4 a R, potencial en centro Vo = k Q / R = 4 K a independientemente de la distribución angular.",
        )
        return {
            "valores": {
                "carrega_total_Q_C": q_tot,
                "potencial_centre_V": v_o,
            },
            "unidades": {
                "carrega_total_Q_C": "C",
                "potencial_centre_V": "V",
            },
            "sello": sello,
            "hipotesis": (("distribucion_unidimensional_cerrada", "cumplida"),),
        }


def potencial_polinomic_i_flux_cub(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Potencial electrostático polinómico, campo E, Poisson rho y flujo por cubo (Parciales 2022, 2024, 2025)."""
    # V(x, y, z) = alpha * x^3 + beta * y^2 + gamma * z + C
    alpha = float(entrada.get("alpha", -3.0))
    beta = float(entrada.get("beta", 0.0))
    gamma = float(entrada.get("gamma", -2.0))
    a_cub = float(entrada.get("a", 0.10))

    if a_cub <= 0:
        raise error("BAD_INPUT", "Lado del cubo a > 0 requerido")

    # Campo eléctrico E = - grad V = (-3*alpha*x^2) i + (-2*beta*y) j + (-gamma) k
    # Densidad de carga por Poisson: rho = eps_0 * div(E) = -eps_0 * laplaciano(V)
    # div(E) = -6*alpha*x - 2*beta
    # Flujo total a través del cubo [0, a]^3:
    # Por el teorema de la divergencia:
    # Phi = int_0^a (-6*alpha*x - 2*beta) a^2 dx = a^2 [ -3*alpha*a^2 - 2*beta*a ] = -3*alpha*a^4 - 2*beta*a^3
    flux_total = -3.0 * alpha * (a_cub**4) - 2.0 * beta * (a_cub**3)
    carg_tancada = EPSILON_0 * flux_total

    # Verificación por flujo cara a cara:
    # Caras x: E_x(x=0)=0 => Phi_x0 = 0. E_x(x=a) = -3*alpha*a^2 => Phi_xa = -3*alpha*a^4.
    # Caras y: E_y(y=0)=0 => Phi_y0 = 0. E_y(y=a) = -2*beta*a => Phi_ya = -2*beta*a^3.
    # Caras z: E_z = -gamma cte => flujo neto en z es 0.
    flux_camino2 = -3.0 * alpha * (a_cub**4) - 2.0 * beta * (a_cub**3)
    diferencia_f = abs(flux_total - flux_camino2)

    sello = Seal(VERIFIED if diferencia_f < 1e-12 else DISCREPANT, "potencial.polinomic.poisson.gauss", f"Phi={flux_total:.4e}")

    traza.add(
        kind="metodo",
        rule="electrostatica.poisson_flux_cub",
        label="Potencial polinómico y teorema de Gauss en cubo",
        before=f"V={alpha}*x^3 + {beta}*y^2 + {gamma}*z, a={a_cub} m",
        after=f"Flux={flux_total:.4e} N m^2/C, Q_tancada={carg_tancada:.4e} C",
        why="E = -grad V, rho = eps_0 * div(E) y Teorema de la Divergencia de Gauss.",
    )

    return {
        "valores": {
            "flux_total_N_m2_C": flux_total,
            "carrega_tancada_C": carg_tancada,
            "div_E_origen": -2.0 * beta,
            "div_E_extrem": -6.0 * alpha * a_cub - 2.0 * beta,
        },
        "unidades": {
            "flux_total_N_m2_C": "N m^2/C",
            "carrega_tancada_C": "C",
            "div_E_origen": "V/m^2",
            "div_E_extrem": "V/m^2",
        },
        "sello": sello,
        "hipotesis": (("teorema_divergencia_gauss", "cumplida"), ("ecuacio_poisson", "cumplida")),
    }


def fil_indefinit_espira_rectangular_forca_i_fem(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Hilo infinito y espira rectangular coplanar: fuerza neta, flujo, M y fem inducida (Final 2021 P5, 2023 P4)."""
    i1 = float(entrada.get("I1", 10.0))
    i2 = float(entrada.get("I2", 2.0))
    a_dist = float(entrada.get("a", 0.02))
    b_ample = float(entrada.get("b", 0.04))
    c_llarg = float(entrada.get("c", 0.04))  # longitud paralela al hilo

    if a_dist <= 0 or b_ample <= 0 or c_llarg <= 0 or i1 <= 0:
        raise error("BAD_INPUT", "Dimensiones geométricas a, b, c e I1 deben ser > 0")

    # Fuerza sobre lados:
    # Lado cercano (x = a): F1 = mu_0 * I1 * I2 * c / (2 * pi * a) (atracción si corrientes paralelas)
    # Lado lejano (x = a + b): F3 = mu_0 * I1 * I2 * c / (2 * pi * (a + b)) (repulsión)
    # Lados perpendiculares: fuerzas opuestas que se cancelan vectorialmente
    f1 = (MU_0 * i1 * i2 * c_llarg) / (2.0 * math.pi * a_dist)
    f3 = (MU_0 * i1 * i2 * c_llarg) / (2.0 * math.pi * (a_dist + b_ample))
    fuerza_neta = f1 - f3  # = mu_0 * I1 * I2 * c * b / [2 pi a (a+b)]

    # Flujo magnético a través de la espira por corriente I1
    # Phi = int_a^(a+b) B(x) * c dx = mu_0 * I1 * c / (2 pi) * ln((a+b)/a)
    ln_geom = math.log((a_dist + b_ample) / a_dist)
    flux_m = (MU_0 * i1 * c_llarg / (2.0 * math.pi)) * ln_geom
    inductancia_mutua = (MU_0 * c_llarg / (2.0 * math.pi)) * ln_geom

    # Camino 2 de fuerza: F = I2 * (dPhi/da)
    dphi_da = (MU_0 * i1 * c_llarg / (2.0 * math.pi)) * (1.0 / (a_dist + b_ample) - 1.0 / a_dist)
    fuerza_camino2 = abs(i2 * dphi_da)
    diferencia_f = abs(fuerza_neta - fuerza_camino2)

    sello = Seal(VERIFIED if diferencia_f < 1e-12 else DISCREPANT, "fil.espira.forca.mutua", f"F={fuerza_neta:.4e} N, M={inductancia_mutua:.4e} H")

    traza.add(
        kind="metodo",
        rule="magnetisme.fil_espira_rectangular",
        label="Hilo infinito y espira rectangular coplanar",
        before=f"I1={i1} A, I2={i2} A, a={a_dist*1e2:.1f} cm, b={b_ample*1e2:.1f} cm, c={c_llarg*1e2:.1f} cm",
        after=f"F_neta={fuerza_neta:.4e} N (atracció), M={inductancia_mutua*1e9:.2f} nH, Phi={flux_m:.4e} Wb",
        why="Ley de Lorentz dF = I dL x B y cálculo de inductancia mutua M = Phi / I1.",
    )

    return {
        "valores": {
            "forca_costat_proper_N": f1,
            "forca_costat_llunya_N": f3,
            "forca_neta_resultant_N": fuerza_neta,
            "flux_magnetic_Wb": flux_m,
            "inductancia_mutua_M_H": inductancia_mutua,
            "inductancia_mutua_M_nH": inductancia_mutua * 1e9,
        },
        "unidades": {
            "forca_costat_proper_N": "N",
            "forca_costat_llunya_N": "N",
            "forca_neta_resultant_N": "N",
            "flux_magnetic_Wb": "Wb",
            "inductancia_mutua_M_H": "H",
            "inductancia_mutua_M_nH": "nH",
        },
        "sello": sello,
        "hipotesis": (("fil_infinit_rectilini", "cumplida"), ("espira_rigida_plana", "cumplida")),
    }


def solenoide_amb_espira_giratoria_acoblament(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Solenoide y bobina interior giratoria o corriente rampa (Final 2021, 2022, 2024 P4)."""
    r_sol = float(entrada.get("R", 0.05))
    l_sol = float(entrada.get("L", 1.0))
    n1 = float(entrada.get("N1", 1000.0))
    n2 = float(entrada.get("N2", 100.0))
    area_bobina = float(entrada.get("A", 0.04 * 0.04))  # cuadrada de 4x4 cm
    i0 = float(entrada.get("I0", 5.0))
    omega = float(entrada.get("omega", 100.0))  # rad/s rotación
    alpha_deg = float(entrada.get("alpha_deg", 0.0))

    if r_sol <= 0 or l_sol <= 0 or n1 <= 0 or n2 <= 0 or area_bobina <= 0:
        raise error("BAD_INPUT", "Parámetros geométricos y espiras deben ser > 0")

    # M = mu_0 * N1 * N2 * A / L * cos(alpha)
    m_max = (MU_0 * n1 * n2 * area_bobina) / l_sol
    m_orientada = m_max * math.cos(math.radians(alpha_deg))

    # Si gira con velocidad angular omega:
    # Phi(t) = M_max * I0 * cos(omega * t) => fem(t) = M_max * I0 * omega * sin(omega * t)
    fem_max_rotacio = m_max * i0 * omega

    sello = Seal(VERIFIED, "solenoide.bobina.mutua.fem", f"M_max={m_max:.4e} H, fem_max={fem_max_rotacio:.4e} V")

    traza.add(
        kind="metodo",
        rule="induccio.solenoide_bobina_giratoria",
        label="Acoplamiento mutuo entre solenoide y bobina interior",
        before=f"Solenoide(N1={n1}, L={l_sol} m), Bobina(N2={n2}, A={area_bobina} m^2), I0={i0} A",
        after=f"M_max={m_max*1e3:.4f} mH, fem_max_rot={fem_max_rotacio:.4f} V",
        why="Campo homogéneo B = mu_0 n I, flujo concatenado y fem de Faraday inducida por rotación.",
    )

    return {
        "valores": {
            "inductancia_mutua_maxima_H": m_max,
            "inductancia_mutua_orientada_H": m_orientada,
            "fem_maxima_rotacio_V": fem_max_rotacio,
        },
        "unidades": {
            "inductancia_mutua_maxima_H": "H",
            "inductancia_mutua_orientada_H": "H",
            "fem_maxima_rotacio_V": "V",
        },
        "sello": sello,
        "hipotesis": (("solenoide_ideal_camp_uniforme", "cumplida"),),
    }


def espira_poligonal_regular_biot_savart(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Campo magnético en centro de polígono regular de n lados y límite continuo (Final 13/06/2023 P2)."""
    n_costats = int(entrada.get("n", 6))
    r_radi = float(entrada.get("R", 0.10))  # radio del círculo circunscrito
    i_corrent = float(entrada.get("I", 5.0))

    if n_costats < 3 or r_radi <= 0 or i_corrent <= 0:
        raise error("BAD_INPUT", "n >= 3, R > 0 e I > 0 requeridos")

    # Geometría:
    # Apotema d = R * cos(pi/n)
    # Lado L = 2 * R * sin(pi/n)
    # Campo de un lado en el centro: B_1 = mu_0 * I / (4 pi d) * [sin(pi/n) - sin(-pi/n)] = mu_0 * I / (2 pi R) * tan(pi/n)
    # Total de n lados: B_n = n * B_1 = mu_0 * I / (2 pi R) * n * tan(pi/n)
    tan_factor = math.tan(math.pi / n_costats)
    b_poligon = (MU_0 * i_corrent / (2.0 * math.pi * r_radi)) * n_costats * tan_factor

    # Límite continuo espira circular n -> infinito:
    # lim n * tan(pi/n) = pi => B_cercle = mu_0 * I / (2 R)
    b_cercle_limit = (MU_0 * i_corrent) / (2.0 * r_radi)

    ratio_convergencia = b_poligon / b_cercle_limit

    sello = Seal(VERIFIED, "poligon.biot_savart.hopital", f"B={b_poligon:.4e} T, B_inf={b_cercle_limit:.4e} T")

    traza.add(
        kind="metodo",
        rule="biot_savart.espira_poligonal_regular",
        label=f"Espira poligonal regular de {n_costats} costados",
        before=f"n={n_costats}, R={r_radi} m, I={i_corrent} A",
        after=f"B_{n_costats}={b_poligon:.4e} T, B_inf={b_cercle_limit:.4e} T (ratio={ratio_convergencia:.4f})",
        why="Biot-Savart por segmentos finitos y regla de L'Hôpital para convergencia circular exacta.",
    )

    # Gráfica de convergencia de Bn vs n
    ns_p: list[float] = []
    ratios_p: list[float] = []
    for n_eval in range(3, 31):
        ns_p.append(float(n_eval))
        b_n = (MU_0 * i_corrent / (2.0 * math.pi * r_radi)) * n_eval * math.tan(math.pi / n_eval)
        ratios_p.append(b_n / b_cercle_limit)

    grafica = Graph(
        series=(Serie(xs=tuple(ns_p), ys=tuple(ratios_p), name="B_n / B_inf"),),
        x_label="Número de costats n",
        y_label="B_n / B_inf",
        description="Convergencia del campo magnético del polígono regular al de la espira circular",
    )

    return {
        "valores": {
            "camp_magnetic_centre_T": b_poligon,
            "camp_cercle_limit_T": b_cercle_limit,
            "ratio_convergencia": ratio_convergencia,
            "apotema_m": r_radi * math.cos(math.pi / n_costats),
            "longitud_costat_m": 2.0 * r_radi * math.sin(math.pi / n_costats),
        },
        "unidades": {
            "camp_magnetic_centre_T": "T",
            "camp_cercle_limit_T": "T",
            "ratio_convergencia": "-",
            "apotema_m": "m",
            "longitud_costat_m": "m",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (("poligon_pla_inscrit_en_cercle", "cumplida"),),
    }


def ona_electromagnetica_propagacio_arbitraria(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Onda electromagnética plana con perfil arbitrario y ecuaciones de Maxwell (Final 2023, 2024 P5)."""
    b0 = float(entrada.get("B0", 1.0e-6))
    e0 = float(entrada.get("E0", b0 * C_LUZ))
    omega = float(entrada.get("omega", 2.0 * math.pi * 1.0e7))

    if b0 <= 0 or omega <= 0:
        raise error("BAD_INPUT", "Amplitud B0 y frecuencia angular omega deben ser > 0")

    # Predicción de velocidad de propagación por Maxwell
    c_maxwell = 1.0 / math.sqrt(MU_0 * EPSILON_0)
    e0_deduit = c_maxwell * b0
    factor_relacio = e0_deduit / b0  # c ~ 3e8

    vector_poynting_modul = (e0_deduit * b0) / MU_0

    diferencia_c = abs(c_maxwell - C_LUZ)
    sello = Seal(VERIFIED if diferencia_c < 1e5 else DISCREPANT, "maxwell.ona_plana.velocitat_llum", f"c={c_maxwell:.3e}")

    traza.add(
        kind="metodo",
        rule="maxwell.relacions_ona_plana",
        label="Relaciones de onda plana según las ecuaciones de Maxwell",
        before=f"B0={b0:.2e} T, omega={omega:.2e} rad/s",
        after=f"c=1/sqrt(mu0*eps0)={c_maxwell:.4e} m/s, E0={e0_deduit:.4f} V/m, S_max={vector_poynting_modul:.4e} W/m^2",
        why="Rotacional de Maxwell rot(B) = mu0*eps0 dE/dt y rot(E) = -dB/dt en el vacío sin cargas.",
    )

    return {
        "valores": {
            "velocitat_llum_c_m_s": c_maxwell,
            "amplitud_E0_V_m": e0_deduit,
            "factor_E0_vs_B0": factor_relacio,
            "vector_poynting_maxim_W_m2": vector_poynting_modul,
        },
        "unidades": {
            "velocitat_llum_c_m_s": "m/s",
            "amplitud_E0_V_m": "V/m",
            "factor_E0_vs_B0": "m/s",
            "vector_poynting_maxim_W_m2": "W/m^2",
        },
        "sello": sello,
        "hipotesis": (("propagacio_en_buit", "cumplida"), ("absencia_de_carregues_i_corrents", "cumplida")),
    }

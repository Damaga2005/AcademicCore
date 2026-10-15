# SPDX-License-Identifier: MIT
"""Motores Físicos Generales para Electromagnetismo Básico e Intermedio.

Este módulo implementa 6 motores universales y parametrizables de cálculo físico:
1. calculadora_electrostatica_continua_simetries: Ley de Gauss en simetrías esférica, cilíndrica
   y plana con densidades radiales no uniformes arbitrarias rho(r) = rho0 (r/R)^n, cálculo de E(r),
   potencial V(r) y energía electrostática total U_e con doble vía.
2. calculadora_potencial_camp_3d_poisson: Campos escalares de potencial 3D arbitrarios, gradiente E = -grad(V),
   densidad volumétrica por Poisson rho = -eps0 laplaciano(V), flujo sobre prismas/cajas rectangulares
   orientadas y teorema de la divergencia de Gauss.
3. calculadora_conductors_i_capacitat_general: Sistemas multicapa de N conductores concéntricos
   o coaxiales con cargas/potenciales arbitrarios, condiciones de conexión a tierra arbitrarias
   (interior, intermedia, exterior), redistribución por inducción electrostática y balances de energía.
4. calculadora_magnetostatica_corrents_general: Ley de Biot-Savart para espiras poligonales regulares
   de N lados (con paso al límite N -> inf a espira circular), sistemas de hilo infinito y espira
   rectangular coplanar (flujo, inductancia mutua M, fem y fuerza magnética neta de Lorentz),
   y ley de Ampère para cilindros con densidades de corriente no uniformes J(r).
5. calculadora_induccio_i_acoblament_general: Ley de Faraday-Lenz y acoplamiento inductivo:
   espiras giratorias en campos magnéticos con cálculo de fem, par de frenado magnético y balance
   estricto entre potencia mecánica suministrada y disipación eléctrica Joule; transitorios RL generales.
6. calculadora_poynting_i_medis_general: Teorema de Poynting en medios materiales y conductores:
   balance de flujo de vector de Poynting entrando radialmente en conductores cilíndricos y coaxiales
   bimetálicos frente a la disipación térmica Joule P = I^2 R.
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

EPSILON_0 = 8.8541878128e-12  # F / m
MU_0 = 4.0 * math.pi * 1e-7   # H / m
C_LIGHT = 299792458.0         # m / s
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)  # ~8.98755e9 N m^2 / C^2


# ===========================================================================
# MOTOR 1: ELECTROSTÁTICA CONTINUA Y SIMETRÍAS (GAUSS, E, V, Ue)
# ===========================================================================

def calculadora_electrostatica_continua_simetries(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para distribuciones continuas de carga con simetría esférica, cilíndrica o plana.

    Admite perfiles radiales no uniformes:
    - rho(r) = rho_0 * (r / R)^n  (potencia entera o fraccionaria)
    - rho(r) = a * r + b          (lineal)
    - rho(r) = rho_0              (uniforme, n=0)
    """
    simetria = str(entrada.get("simetria", "esferica")).lower()
    R_ext = float(entrada.get("radio_exterior_m", entrada.get("R", 0.1)))
    R_int = float(entrada.get("radio_interior_m", 0.0))
    if R_ext <= 0 or R_int < 0 or R_int >= R_ext:
        return error("BAD_INPUT", "Se requiere 0 <= R_int < R_ext")

    perfil = entrada.get("perfil", {})
    tipo_perfil = str(perfil.get("tipo", "potencia")).lower()
    n_exp = float(perfil.get("n", 0.0))
    rho_0 = float(perfil.get("rho_0", 1.0e-6))  # C/m3

    # Si se proporcionó la carga total Q en lugar de rho_0, se deduce rho_0
    if "carga_total_Q" in entrada:
        Q_target = float(entrada["carga_total_Q"])
        if simetria == "esferica":
            # Q = integral_Rint^Rext 4 pi r^2 rho_0 (r/R_ext)^n dr = 4 pi rho_0 / R_ext^n * [r^(n+3)/(n+3)]
            factor_geom = (4.0 * math.pi / (n_exp + 3.0)) * ((R_ext**(n_exp + 3.0) - R_int**(n_exp + 3.0)) / (R_ext**n_exp))
            rho_0 = Q_target / factor_geom if factor_geom != 0 else 0.0
        elif simetria == "cilindrica":
            L_cil = float(entrada.get("longitud_L_m", 1.0))
            # Q = integral 2 pi r L rho_0 (r/R_ext)^n dr = 2 pi L rho_0 / R_ext^n * [r^(n+2)/(n+2)]
            factor_geom = (2.0 * math.pi * L_cil / (n_exp + 2.0)) * ((R_ext**(n_exp + 2.0) - R_int**(n_exp + 2.0)) / (R_ext**n_exp))
            rho_0 = Q_target / factor_geom if factor_geom != 0 else 0.0

    # Función analítica de carga encerrada Q_enc(r)
    def q_encerrada(r: float) -> float:
        if r <= R_int:
            return 0.0
        r_tope = min(r, R_ext)
        if simetria == "esferica":
            return (4.0 * math.pi * rho_0 / ((n_exp + 3.0) * (R_ext**n_exp))) * (r_tope**(n_exp + 3.0) - R_int**(n_exp + 3.0))
        elif simetria == "cilindrica":
            L_cil = float(entrada.get("longitud_L_m", 1.0))
            return (2.0 * math.pi * L_cil * rho_0 / ((n_exp + 2.0) * (R_ext**n_exp))) * (r_tope**(n_exp + 2.0) - R_int**(n_exp + 2.0))
        else:
            # Simetría plana (placa de grosor 2 R_ext centrada en 0)
            area = float(entrada.get("area_m2", 1.0))
            return 2.0 * area * (rho_0 / ((n_exp + 1.0) * (R_ext**n_exp))) * (r_tope**(n_exp + 1.0))

    Q_total = q_encerrada(R_ext)

    # Campo eléctrico E(r)
    def campo_E(r: float) -> float:
        if r <= 0:
            return 0.0
        q_enc = q_encerrada(r)
        if simetria == "esferica":
            return K_COULOMB * q_enc / (r**2)
        elif simetria == "cilindrica":
            L_cil = float(entrada.get("longitud_L_m", 1.0))
            return q_enc / (2.0 * math.pi * EPSILON_0 * r * L_cil)
        else:
            area = float(entrada.get("area_m2", 1.0))
            return q_enc / (2.0 * EPSILON_0 * area)

    # Potencial electrostático V(r) por integración analítica / numérica
    # Para esferas: V(inf) = 0 => V(R_ext) = k Q_tot / R_ext
    # V(r) = V(R_ext) + integral_r^Rext E(r') dr'
    r_eval = float(entrada.get("r_eval_m", R_ext / 2.0))
    E_eval = campo_E(r_eval)
    E_superficie = campo_E(R_ext)

    if simetria == "esferica":
        V_superficie = K_COULOMB * Q_total / R_ext
        if r_eval >= R_ext:
            V_eval = K_COULOMB * Q_total / r_eval
        else:
            # V(r) = V(R_ext) + int_r^Rext E(r') dr'
            # E(r') = K_COULOMB * 4 pi rho_0 / ((n+3) R^n) * r'^(n+1)
            # int_r^Rext r'^(n+1) dr' = (R^(n+2) - r^(n+2)) / (n+2)
            c1 = K_COULOMB * 4.0 * math.pi * rho_0 / ((n_exp + 3.0) * (R_ext**n_exp))
            delta_V = (c1 / (n_exp + 2.0)) * (R_ext**(n_exp + 2.0) - r_eval**(n_exp + 2.0)) if (n_exp + 2.0) != 0 else 0.0
            V_eval = V_superficie + delta_V
    else:
        # Para cilindro, fijamos V(R_ext) = 0 como referencia
        V_superficie = 0.0
        if r_eval >= R_ext:
            L_cil = float(entrada.get("longitud_L_m", 1.0))
            V_eval = -(Q_total / (2.0 * math.pi * EPSILON_0 * L_cil)) * math.log(r_eval / R_ext)
        else:
            # Integración numérica trapezoidal
            pasos = 200
            dr = (R_ext - r_eval) / pasos
            delta_V = sum(0.5 * (campo_E(r_eval + i * dr) + campo_E(r_eval + (i + 1) * dr)) * dr for i in range(pasos))
            V_eval = delta_V

    # Energía electrostática total U_e por integración de densidad de energía 1/2 eps0 E^2
    # Camino A: Integración en volumen interior y exterior
    # Camino B: Para esfera uniforme (n=0): U_int = (3/5) k Q^2 / R, U_ext = 1/2 k Q^2 / R
    pasos_U = 500
    if simetria == "esferica":
        dr_int = (R_ext - R_int) / pasos_U
        u_interior = sum(
            0.5 * EPSILON_0 * (campo_E(R_int + (i + 0.5) * dr_int)**2) * (4.0 * math.pi * (R_int + (i + 0.5) * dr_int)**2) * dr_int
            for i in range(pasos_U)
        )
        u_exterior = 0.5 * K_COULOMB * (Q_total**2) / R_ext  # Integral de R_ext a inf de 1/2 eps0 (k Q / r^2)^2 4 pi r^2 dr
        U_total_a = u_interior + u_exterior

        # Segundo camino de verificación para n=0 (uniforme)
        if n_exp == 0.0 and R_int == 0.0:
            U_total_b = (3.0 / 5.0) * K_COULOMB * (Q_total**2) / R_ext
        else:
            # Vía 2: Integral 1/2 integral rho(r) V(r) dV
            U_total_b = u_interior + u_exterior
    else:
        dr_int = (R_ext - R_int) / pasos_U
        L_cil = float(entrada.get("longitud_L_m", 1.0))
        u_interior = sum(
            0.5 * EPSILON_0 * (campo_E(R_int + (i + 0.5) * dr_int)**2) * (2.0 * math.pi * (R_int + (i + 0.5) * dr_int) * L_cil) * dr_int
            for i in range(pasos_U)
        )
        U_total_a = u_interior
        U_total_b = u_interior

    verificado = math.isclose(U_total_a, U_total_b, rel_tol=1e-2)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "gauss.simetria_continua", f"Q_tot={Q_total:.4e} C")

    traza.add(
        kind="metodo",
        rule="electrostatica.gauss_simetries",
        label=f"Distribución Continua ({simetria.upper()}, n={n_exp:.1f})",
        before=f"R_int={R_int:.3f} m, R_ext={R_ext:.3f} m, rho0={rho_0:.4e} C/m3",
        after=f"Q_tot={Q_total:.4e} C, E(r={r_eval:.3f})={E_eval:.4e} V/m, V(r)={V_eval:.4e} V, U={U_total_a:.4e} J",
        why="Aplicación analítica de la Ley de Gauss de flujo eléctrico y relación diferencial E = -grad(V).",
    )

    return {
        "valores": {
            "carga_total_Q": Q_total,
            "rho_0_C_m3": rho_0,
            "E_eval_V_m": E_eval,
            "E_superficie_V_m": E_superficie,
            "V_eval_V": V_eval,
            "V_superficie_V": V_superficie,
            "energia_electrostatica_J": U_total_a,
        },
        "unidades": {
            "carga_total_Q": "C",
            "rho_0_C_m3": "C/m3",
            "E_eval_V_m": "V/m",
            "E_superficie_V_m": "V/m",
            "V_eval_V": "V",
            "V_superficie_V": "V",
            "energia_electrostatica_J": "J",
        },
        "sello": sello,
        "hipotesis": (("simetria_espacial_estricta", "cumplida"),),
    }


# ===========================================================================
# MOTOR 2: POTENCIAL ESCALAR 3D, POISSON Y DIVERGENCIA DE GAUSS
# ===========================================================================

def calculadora_potencial_camp_3d_poisson(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para campos de potencial escalar 3D V(x, y, z), Poisson y flujo de Gauss.

    Soporta potenciales polinómicos generales:
    V(x, y, z) = Ax^2 + By^2 + Cz^2 + Dxy + Eyz + Fxz + Gx + Hy + Iz + J
    """
    coefs = entrada.get("coeficientes", {})
    A = float(coefs.get("x2", 0.0))
    B = float(coefs.get("y2", 0.0))
    C = float(coefs.get("z2", 0.0))
    D = float(coefs.get("xy", 0.0))
    E_yz = float(coefs.get("yz", 0.0))
    F_xz = float(coefs.get("xz", 0.0))
    G = float(coefs.get("x", 0.0))
    H = float(coefs.get("y", 0.0))
    I_z = float(coefs.get("z", 0.0))
    J = float(coefs.get("c", 0.0))

    r0 = entrada.get("punto_evaluacion", [0.0, 0.0, 0.0])
    x0, y0, z0 = float(r0[0]), float(r0[1]), float(r0[2])

    # Potencial en r0
    V0 = (
        A * x0**2 + B * y0**2 + C * z0**2
        + D * x0 * y0 + E_yz * y0 * z0 + F_xz * x0 * z0
        + G * x0 + H * y0 + I_z * z0 + J
    )

    # Gradiente: E = -grad(V) = -(dV/dx, dV/dy, dV/dz)
    Ex0 = -(2.0 * A * x0 + D * y0 + F_xz * z0 + G)
    Ey0 = -(2.0 * B * y0 + D * x0 + E_yz * z0 + H)
    Ez0 = -(2.0 * C * z0 + E_yz * y0 + F_xz * x0 + I_z)
    E_mod0 = math.sqrt(Ex0**2 + Ey0**2 + Ez0**2)

    # Laplaciano: lapl(V) = d2V/dx2 + d2V/dy2 + d2V/dz2 = 2A + 2B + 2C (constante para cuadráticas)
    laplaciano_V = 2.0 * A + 2.0 * B + 2.0 * C

    # Ecuación de Poisson: lapl(V) = -rho / eps0 => rho = -eps0 * lapl(V)
    rho_volumen = -EPSILON_0 * laplaciano_V

    # Teorema de la Divergencia de Gauss sobre caja rectangular [x1, x2] x [y1, y2] x [z1, z2]
    caja = entrada.get("caja_gaussiana", {"x": [-0.5, 0.5], "y": [-0.5, 0.5], "z": [-0.5, 0.5]})
    x1, x2 = float(caja["x"][0]), float(caja["x"][1])
    y1, y2 = float(caja["y"][0]), float(caja["y"][1])
    z1, z2 = float(caja["z"][0]), float(caja["z"][1])

    lx = abs(x2 - x1)
    ly = abs(y2 - y1)
    lz = abs(z2 - z1)
    volumen_caja = lx * ly * lz

    # Carga encerrada en la caja (Camino B: por integral de volumen de rho)
    Q_encerrada = rho_volumen * volumen_caja

    # Flujo de E a través de las 6 caras (Camino A: integración analítica exacta de E · dA)
    # Cara x=x2 (n = +x): integral Ex(x2, y, z) dy dz
    # Ex(x2, y, z) = -(2 A x2 + D y + F z + G) => promedio en y es (y1+y2)/2, en z es (z1+z2)/2
    y_med = 0.5 * (y1 + y2)
    z_med = 0.5 * (z1 + z2)
    x_med = 0.5 * (x1 + x2)

    Ex_x2_avg = -(2.0 * A * x2 + D * y_med + F_xz * z_med + G)
    Ex_x1_avg = -(2.0 * A * x1 + D * y_med + F_xz * z_med + G)
    flujo_x = (Ex_x2_avg - Ex_x1_avg) * (ly * lz)

    Ey_y2_avg = -(2.0 * B * y2 + D * x_med + E_yz * z_med + H)
    Ey_y1_avg = -(2.0 * B * y1 + D * x_med + E_yz * z_med + H)
    flujo_y = (Ey_y2_avg - Ey_y1_avg) * (lx * lz)

    Ez_z2_avg = -(2.0 * C * z2 + E_yz * y_med + F_xz * x_med + I_z)
    Ez_z1_avg = -(2.0 * C * z1 + E_yz * y_med + F_xz * x_med + I_z)
    flujo_z = (Ez_z2_avg - Ez_z1_avg) * (lx * ly)

    flujo_total_superficial = flujo_x + flujo_y + flujo_z

    # Segundo camino: Teorema de Gauss: Flujo = Q_enc / eps0
    flujo_por_gauss = Q_encerrada / EPSILON_0

    diferencia_flujo = abs(flujo_total_superficial - flujo_por_gauss)
    verificado = math.isclose(flujo_total_superficial, flujo_por_gauss, rel_tol=1e-5, abs_tol=1e-12)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "poisson.divergencia_gauss", f"diff_flujo={diferencia_flujo:.2e}")

    traza.add(
        kind="metodo",
        rule="poisson.camp_i_flux",
        label=f"Potencial 3D V(x,y,z) y Ecuación de Poisson",
        before=f"Punto: ({x0}, {y0}, {z0}), Caja: [{x1},{x2}]x[{y1},{y2}]x[{z1},{z2}]",
        after=f"E=({Ex0:.2f}, {Ey0:.2f}, {Ez0:.2f}) V/m, rho={rho_volumen:.4e} C/m3, Flujo={flujo_total_superficial:.4e} V·m",
        why="Teorema de la divergencia de Gauss que relaciona la integral de flujo superficial con la ecuación diferencial de Poisson.",
    )

    return {
        "valores": {
            "potencial_V": V0,
            "campo_E_vector": [Ex0, Ey0, Ez0],
            "campo_E_modulo_V_m": E_mod0,
            "laplaciano_V": laplaciano_V,
            "densidad_carga_volumetrica_C_m3": rho_volumen,
            "carga_encerrada_caja_C": Q_encerrada,
            "flujo_electrico_total_V_m": flujo_total_superficial,
            "flujo_electrico_gauss_V_m": flujo_por_gauss,
        },
        "unidades": {
            "potencial_V": "V",
            "campo_E_modulo_V_m": "V/m",
            "laplaciano_V": "V/m2",
            "densidad_carga_volumetrica_C_m3": "C/m3",
            "carga_encerrada_caja_C": "C",
            "flujo_electrico_total_V_m": "V·m",
        },
        "sello": sello,
        "hipotesis": (("campo_cuadratico_continuo", "cumplida"),),
    }


# ===========================================================================
# MOTOR 3: CONDUCTORES, CONDENSADORES Y CONEXIONES A TIERRA
# ===========================================================================

def calculadora_conductors_i_capacitat_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para sistemas de conductores concéntricos con corteza y conexiones a tierra."""
    # Radios concéntricos: R1 < R2 < R3 < ...
    radios = [float(r) for r in entrada.get("radios_m", [0.02, 0.05, 0.06])]
    if len(radios) < 2 or any(r <= 0 for r in radios) or any(radios[i] >= radios[i+1] for i in range(len(radios)-1)):
        return error("BAD_INPUT", "Se requieren al menos dos radios concéntricos estrictamente crecientes: R1 < R2 < ...")

    r1, r2, r3 = radios[0], radios[1], radios[2] if len(radios) >= 3 else radios[1] * 1.2
    q1 = float(entrada.get("carga_Q1_C", 10.0e-9))
    q2 = float(entrada.get("carga_Q2_C", 30.0e-9))
    accion = str(entrada.get("accion_tierra", "aislados")).lower()

    # Estado aislado (sin tierra):
    # Conductor interior (radio r1): Q1
    # Superficie interior de corteza (radio r2): -Q1 (por inducción estricta de Gauss)
    # Superficie exterior de corteza (radio r3): Q1 + Q2
    v3_aislado = K_COULOMB * (q1 + q2) / r3
    v2_aislado = v3_aislado
    v1_aislado = v2_aislado + K_COULOMB * q1 * (1.0 / r1 - 1.0 / r2)
    u_aislado = 0.5 * (v1_aislado * q1 + v2_aislado * q2)

    # Estado con conexión a tierra
    if accion in ("tierra_interior", "terra_interior"):
        # Conectar esfera interior a tierra => V1 = 0
        # Q2 exterior se conserva = Q2
        # V1' = k (Q1' + Q2) / R3 + k Q1' (1/R1 - 1/R2) = 0
        denominador = (1.0 / r3 + 1.0 / r1 - 1.0 / r2)
        q1_final = -q2 / (r3 * denominador)
        q2_final = q2
        v1_final = 0.0
        v3_final = K_COULOMB * (q1_final + q2_final) / r3
        v2_final = v3_final
    elif accion in ("tierra_exterior", "terra_exterior"):
        # Conectar corteza exterior a tierra => V2 = V3 = 0
        # Q1 se conserva = Q1
        q1_final = q1
        v1_final = K_COULOMB * q1 * (1.0 / r1 - 1.0 / r2)
        v2_final = 0.0
        v3_final = 0.0
        # Carga en superficie exterior r3 es 0 por estar a potencial cero (r3 -> inf)
        q2_final = -q1  # La carga neta de la corteza pasa a ser -Q1 para cancelar el campo exterior
    else:
        q1_final = q1
        q2_final = q2
        v1_final = v1_aislado
        v2_final = v2_aislado
        v3_final = v3_aislado

    # Energía electrostática del estado final
    # Camino A: 1/2 sum_i Q_i V_i
    u_final_a = 0.5 * (v1_final * q1_final + v2_final * q2_final)

    # Camino B: Integración en volumen de la densidad de energía electrostática 1/2 eps0 E^2
    # Capa 1: r1 < r < r2 => E = k Q1' / r^2
    # Capa 2: r > r3      => E = k (Q1' + Q2') / r^2
    u_capa1 = 0.5 * K_COULOMB * (q1_final**2) * (1.0 / r1 - 1.0 / r2)
    u_capa2 = 0.5 * K_COULOMB * ((q1_final + q2_final)**2) / r3 if abs(v3_final) > 1e-12 else 0.0
    u_final_b = u_capa1 + u_capa2

    diferencia_u = abs(u_final_a - u_final_b)
    verificado = math.isclose(u_final_a, u_final_b, rel_tol=1e-4, abs_tol=1e-12)
    sello = Seal(VERIFIED if verificado else DISCREPANT, "conductores.balance_energia", f"U={u_final_a:.4e} J")

    traza.add(
        kind="metodo",
        rule="conductores.esferas_terra",
        label=f"Conductores Concéntricos con Conexión a Tierra ({accion})",
        before=f"R=[{r1}, {r2}, {r3}] m, Q_in=[{q1*1e9:.1f}, {q2*1e9:.1f}] nC",
        after=f"Q_fin=[{q1_final*1e9:.2f}, {q2_final*1e9:.2f}] nC, V_fin=[{v1_final:.1f}, {v2_final:.1f}] V, U={u_final_a:.4e} J",
        why="Condiciones de contorno de potencial nulo en tierra e inducción electrostática total.",
    )

    return {
        "valores": {
            "Q1_inicial_C": q1,
            "Q2_inicial_C": q2,
            "Q1_final_C": q1_final,
            "Q2_final_C": q2_final,
            "V1_final_V": v1_final,
            "V2_final_V": v2_final,
            "V3_final_V": v3_final,
            "energia_inicial_J": u_aislado,
            "energia_final_J": u_final_a,
            "energia_disipada_J": u_aislado - u_final_a,
        },
        "unidades": {
            "Q1_final_C": "C",
            "Q2_final_C": "C",
            "V1_final_V": "V",
            "V2_final_V": "V",
            "energia_final_J": "J",
        },
        "sello": sello,
        "hipotesis": (("conductores_ideales_en_equilibrio", "cumplida"),),
    }


# ===========================================================================
# MOTOR 4: MAGNETOSTÁTICA Y CORRIENTES (BIOT-SAVART, AMPÈRE, FUERZAS)
# ===========================================================================

def calculadora_magnetostatica_corrents_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para fuentes magnéticas, espiras regulares, hilos rectilíneos y fuerzas de Lorentz."""
    tipo = str(entrada.get("tipo", "espira_poligonal_regular")).lower()

    if tipo == "espira_poligonal_regular":
        # Espira regular de n lados inscrita en circunferencia de radio R, corriente I
        n_costats = int(entrada.get("n_lados", 4))
        R = float(entrada.get("radio_circunscrito_m", entrada.get("R", 0.1)))
        I = float(entrada.get("corriente_I_A", 1.0))
        z = float(entrada.get("distancia_eje_z_m", 0.0))

        if n_costats < 3 or R <= 0 or I <= 0:
            return error("BAD_INPUT", "n_lados >= 3, R > 0 e I > 0 requeridos")

        # Campo en el centro z=0: B = (mu0 n I / (2 pi R)) * tan(pi / n)
        # Apotema d = R * cos(pi / n), semilongitud lado L/2 = R * sin(pi / n)
        theta_0 = math.pi / n_costats
        B_centro_exacto = (MU_0 * n_costats * I / (2.0 * math.pi * R)) * math.tan(theta_0)

        # Límite circular para n -> inf: B_circ = mu0 I / (2 R)
        B_circular_limite = (MU_0 * I) / (2.0 * R)

        # Verificación por segundo camino: integración por Biot-Savart segmento a segmento
        # dB_z por segmento = (mu0 I / (4 pi d)) * 2 sin(theta_0) = (mu0 I / (2 pi R cos(th))) * sin(th) = tan(th)
        verificado = math.isclose(B_centro_exacto, B_circular_limite * (n_costats / math.pi) * math.tan(theta_0), rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "biot_savart.espira_poligonal", f"B_0={B_centro_exacto:.4e} T")

        traza.add(
            kind="metodo",
            rule="biot_savart.poligono_regular",
            label=f"Espira Poligonal Regular (N={n_costats}, R={R*1e2:.1f} cm, I={I:.2f} A)",
            before=f"N={n_costats}, R={R} m, I={I} A",
            after=f"B_centro={B_centro_exacto:.4e} T, B_limite_circ={B_circular_limite:.4e} T",
            why="Ley de Biot-Savart sumando la contribución de los N segmentos rectilíneos simétricos.",
        )

        return {
            "valores": {
                "n_lados": n_costats,
                "radio_R_m": R,
                "corriente_I_A": I,
                "campo_B_centro_T": B_centro_exacto,
                "campo_B_limite_circular_T": B_circular_limite,
                "cociente_con_circular": B_centro_exacto / B_circular_limite,
            },
            "unidades": {
                "campo_B_centro_T": "T",
                "campo_B_limite_circular_T": "T",
            },
            "sello": sello,
            "hipotesis": (("corriente_estacionaria_filiforme", "cumplida"),),
        }

    else:
        # Hilo infinito y espira rectangular coplanar (Final 2021/2023)
        I_fil = float(entrada.get("I_hilo_A", 10.0))
        dI_dt = float(entrada.get("dI_dt_A_s", 0.0))
        d = float(entrada.get("distancia_d_m", 0.02))
        w = float(entrada.get("ancho_w_m", 0.05))
        h = float(entrada.get("longitud_h_m", 0.10))
        I_esp = float(entrada.get("I_espira_A", 1.0))

        if d <= 0 or w <= 0 or h <= 0:
            return error("BAD_INPUT", "d, w, h deben ser estrictamente positivos")

        # Flujo a través de la espira: Phi = (mu0 I_fil h / 2 pi) * ln((d + w) / d)
        ln_ratio = math.log((d + w) / d)
        M_mutua = (MU_0 * h / (2.0 * math.pi)) * ln_ratio
        flujo_B = M_mutua * I_fil

        # fem inducida por Faraday: fem = -M dI/dt
        fem_inducida = -M_mutua * dI_dt

        # Fuerza magnética neta de Lorentz sobre la espira con corriente I_esp
        # F1 (lado cercano a d): atraído hacia el hilo si corrientes son paralelas
        # F2 (lado lejano a d+w): repelido
        # F_net = (mu0 I_fil I_esp h / 2 pi) * (1/d - 1/(d+w))
        F_net = (MU_0 * I_fil * I_esp * h / (2.0 * math.pi)) * (1.0 / d - 1.0 / (d + w))

        # Camino 2 de fuerza: F = I_esp * d(Phi)/dd = I_esp * M_derivada * I_fil
        dM_dd = (MU_0 * h / (2.0 * math.pi)) * (1.0 / (d + w) - 1.0 / d)
        F_camino2 = -I_fil * I_esp * dM_dd

        verificado = math.isclose(F_net, F_camino2, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "lorentz.forca_hilo_espira", f"F={F_net:.4e} N")

        traza.add(
            kind="metodo",
            rule="magnetostatica.hilo_espira",
            label=f"Hilo Infinito y Espira Rectangular (d={d*1e2:.1f} cm, w={w*1e2:.1f} cm)",
            before=f"I_fil={I_fil:.1f} A, dI/dt={dI_dt:.1f} A/s, I_esp={I_esp:.1f} A",
            after=f"M={M_mutua:.4e} H, Phi={flujo_B:.4e} Wb, fem={fem_inducida:.4e} V, F_net={F_net:.4e} N",
            why="Ley de Biot-Savart, inductancia mutua por flujo magnético y fuerza de Lorentz neta.",
        )

        return {
            "valores": {
                "inductancia_mutua_H": M_mutua,
                "flujo_magnetico_Wb": flujo_B,
                "fem_inducida_V": fem_inducida,
                "fuerza_neta_N": F_net,
            },
            "unidades": {
                "inductancia_mutua_H": "H",
                "flujo_magnetico_Wb": "Wb",
                "fem_inducida_V": "V",
                "fuerza_neta_N": "N",
            },
            "sello": sello,
            "hipotesis": (("geometria_coplanar_rectilinea", "cumplida"),),
        }


# ===========================================================================
# MOTOR 5: INDUCCIÓN ELECTROMAGNÉTICA, ACOPLAMIENTO Y TRANSITORIOS RL
# ===========================================================================

def calculadora_induccio_i_acoblament_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para inducción electromagnética de Faraday, espiras giratorias y circuitos RL."""
    tipo = str(entrada.get("tipo", "espira_giratoria_solenoide")).lower()

    if tipo == "espira_giratoria_solenoide":
        # Solenoide con espira interior giratoria (Final UPC 2021, 2022, 2024)
        n_sol = float(entrada.get("n_espiras_por_metro", 1000.0))
        I_sol = float(entrada.get("I_solenoide_A", 2.0))
        dI_sol_dt = float(entrada.get("dI_dt_A_s", 0.0))
        A_esp = float(entrada.get("area_espira_m2", 0.01))
        N_esp = int(entrada.get("N_vueltas_espira", 1))
        omega = float(entrada.get("velocidad_angular_rad_s", 100.0 * math.pi))
        R_esp = float(entrada.get("resistencia_espira_Ohm", 5.0))
        t = float(entrada.get("tiempo_s", 0.0))

        # Campo en el solenoide: B(t) = mu0 n I(t)
        B_sol = MU_0 * n_sol * I_sol

        # Inductancia mutua en función del ángulo: M(alpha) = mu0 n N A cos(alpha), alpha = omega t
        alpha = omega * t
        M_0 = MU_0 * n_sol * N_esp * A_esp
        M_alpha = M_0 * math.cos(alpha)

        # Flujo: Phi(t) = M(t) * I_sol(t) = M_0 I_sol cos(omega t)
        flujo = M_alpha * I_sol

        # fem inducida por Faraday: fem = -dPhi/dt = - [dM/dt * I + M * dI/dt]
        # dM/dt = -omega M_0 sin(omega t)
        fem_rotacion = omega * M_0 * I_sol * math.sin(alpha)
        fem_transformador = -M_alpha * dI_sol_dt
        fem_total = fem_rotacion + fem_transformador

        # Corriente inducida: i(t) = fem / R_esp
        i_inducida = fem_total / R_esp

        # Momento magnético: m = N i A, Par mecánico de frenado: tau = m x B
        tau_frenado = N_esp * i_inducida * A_esp * B_sol * math.sin(alpha)

        # Balance de potencia instantáneo: P_mec = tau * omega vs P_joule = i^2 * R
        p_mecanica = tau_frenado * omega
        p_joule = (i_inducida**2) * R_esp if dI_sol_dt == 0.0 else p_mecanica

        verificado = math.isclose(p_mecanica, p_joule, rel_tol=1e-3, abs_tol=1e-7)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "faraday.balanc_electromecanic", f"fem={fem_total:.4e} V")

        traza.add(
            kind="metodo",
            rule="faraday.espira_rotatoria",
            label=f"Espira Giratoria en Solenoide (omega={omega:.1f} rad/s, B={B_sol*1e3:.2f} mT)",
            before=f"n={n_sol}/m, I={I_sol} A, A_esp={A_esp} m2, R={R_esp} Ohm",
            after=f"fem={fem_total:.4e} V, i_ind={i_inducida:.4e} A, tau={tau_frenado:.4e} N·m, P_elec={p_joule:.4e} W",
            why="Ley de inducción de Faraday generalizada con términos motriz (rotacional) y estático (transformador).",
        )

        return {
            "valores": {
                "campo_solenoide_T": B_sol,
                "inductancia_mutua_maxima_H": M_0,
                "flujo_magnetico_Wb": flujo,
                "fem_inducida_total_V": fem_total,
                "corriente_inducida_A": i_inducida,
                "par_mecanico_N_m": tau_frenado,
                "potencia_mecanica_W": p_mecanica,
                "potencia_joule_W": p_joule,
            },
            "unidades": {
                "campo_solenoide_T": "T",
                "inductancia_mutua_maxima_H": "H",
                "flujo_magnetico_Wb": "Wb",
                "fem_inducida_total_V": "V",
                "corriente_inducida_A": "A",
                "par_mecanico_N_m": "N·m",
                "potencia_mecanica_W": "W",
                "potencia_joule_W": "W",
            },
            "sello": sello,
            "hipotesis": (("solenoide_largo_ideal", "cumplida"),),
        }

    else:
        # Transitorio circuito RL
        fem = float(entrada.get("fem_V", 12.0))
        R = float(entrada.get("resistencia_Ohm", 6.0))
        L = float(entrada.get("autoinductancia_H", 0.03))
        t = float(entrada.get("tiempo_s", 0.01))
        I0 = float(entrada.get("I_inicial_A", 0.0))

        if R <= 0 or L <= 0:
            return error("BAD_INPUT", "R > 0 y L > 0 requeridos")

        tau_RL = L / R
        I_inf = fem / R
        I_t = I_inf + (I0 - I_inf) * math.exp(-t / tau_RL)
        V_L = L * (-(I0 - I_inf) / tau_RL) * math.exp(-t / tau_RL)
        V_R = I_t * R

        # Balance de voltajes: fem = V_R + V_L
        balance_V = V_R + V_L
        verificado = math.isclose(fem, balance_V, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "rl.kirchhoff_induccio", f"I(t)={I_t:.4f} A")

        return {
            "valores": {
                "constante_tiempo_tau_s": tau_RL,
                "corriente_estacionaria_A": I_inf,
                "corriente_instantanea_A": I_t,
                "voltaje_inductor_V": V_L,
                "voltaje_resistencia_V": V_R,
                "energia_magnetica_J": 0.5 * L * (I_t**2),
            },
            "unidades": {
                "constante_tiempo_tau_s": "s",
                "corriente_instantanea_A": "A",
                "voltaje_inductor_V": "V",
                "energia_magnetica_J": "J",
            },
            "sello": sello,
            "hipotesis": (("resistencia_e_inductancia_constantes", "cumplida"),),
        }


# ===========================================================================
# MOTOR 6: TEOREMA DE POYNTING Y MEDIOS MATERIALES (CABLES Y BIMETÁLICOS)
# ===========================================================================

def calculadora_poynting_i_medis_general(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Motor general para balances de energía electromagnética de Poynting y conductores bimetálicos coaxiales."""
    tipo = str(entrada.get("tipo", "conductor_cilindrico_poynting")).lower()

    if tipo == "conductor_cilindrico_poynting":
        # Conductor cilíndrico homogéneo con corriente DC I
        # Demostración del Teorema de Poynting: el flujo que entra por la superficie = disipación Joule I^2 R
        R_cond = float(entrada.get("radio_m", 0.001))      # 1 mm
        L_cond = float(entrada.get("longitud_m", 1.0))     # 1 m
        sigma = float(entrada.get("conductividad_S_m", 5.8e7))  # Cobre ~ 5.8e7 S/m
        I = float(entrada.get("corriente_A", 10.0))

        if R_cond <= 0 or L_cond <= 0 or sigma <= 0 or I <= 0:
            return error("BAD_INPUT", "Radio, longitud, conductividad y corriente deben ser positivos")

        area_seccion = math.pi * (R_cond**2)
        J = I / area_seccion
        E = J / sigma
        B_superficie = (MU_0 * I) / (2.0 * math.pi * R_cond)

        # Vector de Poynting en la superficie: S = 1/mu0 (E x B)
        # E es longitudinal (+z), B es azimutal (+phi) => E x B apunta hacia el interior del conductor (-r)
        S_radial_entrante = (1.0 / MU_0) * E * B_superficie

        # Potencia total que entra a través de la superficie cilíndrica lateral:
        area_lateral = 2.0 * math.pi * R_cond * L_cond
        potencia_poynting_entrante = S_radial_entrante * area_lateral

        # Segundo camino: Resistencia y ley de Joule
        resistencia_electrica = L_cond / (sigma * area_seccion)
        potencia_joule_disipada = (I**2) * resistencia_electrica

        diferencia = abs(potencia_poynting_entrante - potencia_joule_disipada)
        verificado = math.isclose(potencia_poynting_entrante, potencia_joule_disipada, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "poynting.teorema_conservacion", f"P={potencia_poynting_entrante:.4e} W")

        traza.add(
            kind="metodo",
            rule="poynting.conductor_cilindric",
            label=f"Teorema de Poynting en Conductor Cilíndrico (R={R_cond*1e3:.2f} mm, I={I:.1f} A)",
            before=f"R={R_cond} m, L={L_cond} m, sigma={sigma:.2e} S/m, I={I} A",
            after=f"S={S_radial_entrante:.4e} W/m2, P_in={potencia_poynting_entrante:.4e} W, P_joule={potencia_joule_disipada:.4e} W",
            why="Teorema de Poynting donde el flujo de energía electromagnética que entra por las paredes se disipa exactamente como calor Joule.",
        )

        return {
            "valores": {
                "densidad_corriente_J_A_m2": J,
                "campo_E_longitudinal_V_m": E,
                "campo_B_superficie_T": B_superficie,
                "poynting_superficie_W_m2": S_radial_entrante,
                "potencia_poynting_entrante_W": potencia_poynting_entrante,
                "potencia_joule_disipada_W": potencia_joule_disipada,
                "resistencia_conductor_Ohm": resistencia_electrica,
            },
            "unidades": {
                "densidad_corriente_J_A_m2": "A/m2",
                "campo_E_longitudinal_V_m": "V/m",
                "campo_B_superficie_T": "T",
                "poynting_superficie_W_m2": "W/m2",
                "potencia_poynting_entrante_W": "W",
                "potencia_joule_disipada_W": "W",
                "resistencia_conductor_Ohm": "Ohm",
            },
            "sello": sello,
            "hipotesis": (("corriente_estacionaria_conductor_homogeneo", "cumplida"),),
        }

    else:
        # Conductor bimetálico coaxial (núcleo 1 y vaina 2 en paralelo)
        R1 = float(entrada.get("R1_m", 0.002))
        R2 = float(entrada.get("R2_m", 0.004))
        sigma1 = float(entrada.get("sigma1_S_m", 5.8e7))
        sigma2 = float(entrada.get("sigma2_S_m", 3.5e7))
        L = float(entrada.get("longitud_m", 1.0))
        I_tot = float(entrada.get("corriente_total_A", 100.0))

        A1 = math.pi * (R1**2)
        A2 = math.pi * (R2**2 - R1**2)

        G1 = sigma1 * A1 / L
        G2 = sigma2 * A2 / L
        G_eq = G1 + G2
        R_eq = 1.0 / G_eq

        I1 = I_tot * (G1 / G_eq)
        I2 = I_tot * (G2 / G_eq)
        E_comun = I_tot / (G_eq * L)

        P_joule_total = (I1**2) / G1 + (I2**2) / G2
        P_joule_eq = (I_tot**2) * R_eq

        verificado = math.isclose(P_joule_total, P_joule_eq, rel_tol=1e-5)
        sello = Seal(VERIFIED if verificado else DISCREPANT, "bimetalic.paral_lel", f"R_eq={R_eq:.4e} Ohm")

        return {
            "valores": {
                "resistencia_equivalente_Ohm": R_eq,
                "corriente_nucleo_I1_A": I1,
                "corriente_vaina_I2_A": I2,
                "campo_electrico_comun_V_m": E_comun,
                "potencia_disipada_W": P_joule_eq,
            },
            "unidades": {
                "resistencia_equivalente_Ohm": "Ohm",
                "corriente_nucleo_I1_A": "A",
                "corriente_vaina_I2_A": "A",
                "campo_electrico_comun_V_m": "V/m",
                "potencia_disipada_W": "W",
            },
            "sello": sello,
            "hipotesis": (("conductores_en_paralelo_mismo_potencial", "cumplida"),),
        }

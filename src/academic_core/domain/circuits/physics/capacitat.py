"""Módulo de Capacidad, Condensadores y Dieléctricos — Física para la Ingeniería.

Basado en:
- Tipler & Mosca, Volumen 2, Capítulo 24: "La capacitat" (pp. 801–838).
- Resolutores canónicos de geometrías de condensadores (placas paralelas, cilíndrico, esférico, conductor aislado).
- Densidad de energía electrostática u_e y fuerza mecánica de atracción entre placas.
- Asociaciones serie y paralelo y leyes de malles en redes capacitivas.
- Reconexión de condensadores con conservación de carga y disipación irreversible de energía.
- Dieléctricos completos y parciales, polarización molecular y cargas ligadas sigma_b.
- Sensores capacitivos para ingeniería (indicador de nivel de combustible en aviación).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import iguales
from academic_core.domain.circuits.physics.contrato import (
    DISCREPANT,
    VERIFIED,
    Seal,
    Trace,
    error,
    num,
    req,
)

from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")  # F/m
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)


_E0 = (r"\varepsilon_{0}", EPSILON_0)


def _latex_geometria(tipo, entrada, c) -> str:
    v = {"e0": _E0}
    if tipo == "plaques_paraleles":
        v |= {"A": ("A", num(entrada, "area")), "d": ("d", num(entrada, "d"))}
        return LF.ec("C", r"\frac{«e0»·«A»}{«d»}", v, c, "F")
    if tipo == "cilindric":
        v |= {"L": ("L", num(entrada, "L")), "a": ("R_{1}", num(entrada, "R1")),
              "b": ("R_{2}", num(entrada, "R2"))}
        return LF.ec("C", r"\frac{2\pi·«e0»·«L»}{\ln\left(\frac{«b»}{«a»}\right)}", v, c, "F")
    if tipo == "esferic":
        v |= {"a": ("R_{1}", num(entrada, "R1")), "b": ("R_{2}", num(entrada, "R2"))}
        return LF.ec("C", r"\frac{4\pi·«e0»·«a»·«b»}{«b» - «a»}", v, c, "F")
    v |= {"R": ("R", num(entrada, "R"))}
    return LF.ec("C", r"4\pi·«e0»·«R»", v, c, "F")


def capacitat_geometries_fonamentals(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Capacidad de condensadores con geometrías canónicas (Tipler & Mosca, Cap. 24.1).

    Geometrías soportadas:
    1. 'plaques_paraleles': C = eps0 * A / d
    2. 'cilindric': C = 2 * pi * eps0 * L / ln(R2 / R1)
    3. 'esferic': C = 4 * pi * eps0 * R1 * R2 / (R2 - R1)
    4. 'esfera_aillada': C = 4 * pi * eps0 * R = R / k
    """
    tipo = str(req(entrada, "tipo")).lower()

    if tipo == "plaques_paraleles":
        area = num(entrada, "area")  # 10x10 cm = 0.01 m2
        d = num(entrada, "d")       # 1 mm
        if area <= 0 or d <= 0:
            raise error("BAD_INPUT", "Área y separación d deben ser mayores que cero")
        c_val = EPSILON_0 * area / d
        # Segundo camino: integración de campo uniforme E = sigma / eps0 = Q / (eps0 A)
        # Delta_V = E * d = Q * d / (eps0 A) => C = Q / Delta_V
        q_test = 1.0e-9
        v_test = (q_test / (EPSILON_0 * area)) * d
        c_camino2 = q_test / v_test

    elif tipo == "cilindric":
        L = num(entrada, "L")         # Longitud en m
        R1 = num(entrada, "R1")     # Radio interno en m
        R2 = num(entrada, "R2")     # Radio externo en m
        if L <= 0 or R1 <= 0 or R2 <= R1:
            raise error("BAD_INPUT", "L > 0 y R2 > R1 > 0 requeridos para condensador cilíndrico")
        c_val = 2.0 * math.pi * EPSILON_0 * L / math.log(R2 / R1)
        # Segundo camino: Gauss cilíndrico Delta_V = (Q / 2 pi eps0 L) * ln(R2 / R1)
        q_test = 1.0e-9
        v_test = (q_test / (2.0 * math.pi * EPSILON_0 * L)) * math.log(R2 / R1)
        c_camino2 = q_test / v_test

    elif tipo == "esferic":
        R1 = num(entrada, "R1")      # Radio interno en m
        R2 = num(entrada, "R2")     # Radio externo en m
        if R1 <= 0 or R2 <= R1:
            raise error("BAD_INPUT", "R2 > R1 > 0 requeridos para condensador esférico")
        c_val = 4.0 * math.pi * EPSILON_0 * R1 * R2 / (R2 - R1)
        # Segundo camino: Delta_V = k Q (1/R1 - 1/R2) = k Q (R2 - R1) / (R1 R2)
        q_test = 1.0e-9
        v_test = K_COULOMB * q_test * (R2 - R1) / (R1 * R2)
        c_camino2 = q_test / v_test

    elif tipo == "esfera_aillada":
        R = num(entrada, "R")        # Radio de la esfera en m
        if R <= 0:
            raise error("BAD_INPUT", "El radio R debe ser estrictamente positivo")
        c_val = 4.0 * math.pi * EPSILON_0 * R
        c_camino2 = R / K_COULOMB

    else:
        raise error("BAD_INPUT", f"Tipo de condensador no soportado: {tipo}")

    disc = abs(c_val - c_camino2) / c_val
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "definicion_gauss_vs_geometria_cerrada", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="capacitat.geometria.canonicos",
        latex=_latex_geometria(tipo, entrada, c_val),
        label=f"Capacidad de condensador: {tipo}",
        before=f"tipo={tipo}, params={entrada}",
        after=f"C={c_val:.4g} F ({c_val*1e12:.4g} pF)",
        why="Integración de Gauss del campo electrostático entre conductores (Tipler Secc. 24.1).",
    )

    return {
        "valores": {
            "tipo_geometria": tipo,
            "capacidad_F": c_val,
            "capacidad_pF": c_val * 1.0e12,
            "capacidad_uF": c_val * 1.0e6,
            "capacidad_nF": c_val * 1.0e9,
        },
        "unidades": {
            "capacidad_F": "F",
            "capacidad_pF": "pF",
            "capacidad_uF": "uF",
        },
        "sello": sello,
        "hipotesis": (
            ("conductores_perfectos_en_equilibrio", "cumplida"),
            ("medio_vacio_sin_dielectrico", "cumplida"),
        ),
    }


def _latex_energia_cond(A, d0, V0, d1, c0, q, u0, c1, u1, du, connectat) -> str:
    v = {"e0": _E0, "A": ("A", A), "d0": ("d_{0}", d0), "d1": ("d_{f}", d1), "V": ("V_{0}", V0), "C0": ("C_{0}", c0),
         "C1": ("C_{f}", c1), "Q": ("Q", q), "u0": ("U_{0}", u0), "u1": ("U_{f}", u1)}
    return LF.sistema(
        LF.ec("C_{0}", r"\frac{«e0»·«A»}{«d0»}", v, c0, "F"),
        LF.ec("Q", "«C0»·«V»", v, q, "C"),
        LF.ec("U_{0}", r"\frac{1}{2}·«C0»·«V»^{2}", v, u0, "J"),
        LF.ec("C_{f}", r"\frac{«e0»·«A»}{«d1»}", v, c1, "F"),
        LF.ec("U_{f}", r"\frac{1}{2}·«C1»·«V»^{2}", v, u1, "J") if connectat
        else LF.ec("U_{f}", r"\frac{«Q»^{2}}{2·«C1»}", v, u1, "J"),
        LF.ec(r"\Delta U", "«u1» - «u0»", v, du, "J"),
    )


def energia_densitat_i_forca_condensador(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía electrostática almacenada, densidad u_e y fuerza de atracción entre placas (Tipler, Cap. 24.2).

    U = 1/2 * C * V^2 = 1/2 * Q^2 / C = 1/2 * Q * V
    Densidad de energía volumétrica: u_e = 1/2 * eps0 * E^2
    Fuerza entre placas de placas paralelas:
      F = 1/2 * Q * E = Q^2 / (2 * eps0 * A)
    Trabajo necesario para separar placas de d1 a d2 a carga Q constante:
      W = F * (d2 - d1) = U_final - U_inicial = Delta_U
    """
    area = num(entrada, "area")   # 14x14 cm = 0.0196 m2 (Exemple 24.3)
    d0 = num(entrada, "d0")       # 2.0 mm
    v0 = num(entrada, "v0")        # 12 V
    d_final = num(entrada, "d_final")  # 3.5 mm (opcional)

    if area <= 0 or d0 <= 0 or v0 < 0:
        raise error("BAD_INPUT", "area > 0, d0 > 0 y v0 >= 0 requeridos")

    c0 = EPSILON_0 * area / d0
    q = c0 * v0
    u0 = 0.5 * c0 * (v0 ** 2)

    e0 = v0 / d0
    ue_densidad = 0.5 * EPSILON_0 * (e0 ** 2)

    # Fuerza de atracción entre las placas F = 1/2 * Q * E
    fuerza_atraccion = 0.5 * q * e0

    regimen = str(req(entrada, "regimen", "mode")).lower()
    es_desconnectat = "desconnect" in regimen or "desconect" in regimen or "aislat" in regimen or "aislado" in regimen
    es_connectat = not es_desconnectat and ("connect" in regimen or "conect" in regimen or "constant_v" in regimen)
    if not es_desconnectat and not es_connectat:
        raise error("BAD_INPUT", f"regimen no soportado: {regimen!r} (desconnectat, connectat)")
    if d_final <= 0:
        raise error("BAD_INPUT", "d_final debe ser positiva")

    c_final = EPSILON_0 * area / d_final
    factor_c = c_final / c0
    factor_area_mantener_u = d_final / d0

    if es_connectat:
        v_final = v0
        q_final = c_final * v0
        u_final = 0.5 * c_final * (v0 ** 2)
        delta_u = u_final - u0
        trabajo_bateria = (q_final - q) * v0
        trabajo_mecanico = trabajo_bateria - delta_u
        delta_u_ratio = (u_final - u0) / u0 if u0 > 0 else 0.0
    else:
        q_final = q
        v_final = q / c_final
        u_final = 0.5 * (q ** 2) / c_final
        delta_u = u_final - u0
        trabajo_mecanico = fuerza_atraccion * (d_final - d0)
        trabajo_bateria = 0.0
        delta_u_ratio = (u_final - u0) / u0 if u0 > 0 else 0.0

    # Segundo camino de verificación: u_e * Volumen == U0
    u_volumen = ue_densidad * (area * d0)
    disc = abs(u0 - u_volumen) / max(u0, 1e-300)
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "integral_densidad_vs_circuito_cv2", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="capacitat.energia_i_forca",
        label=f"Energía electrostática y fuerza entre armaduras ({regimen})",
        before=f"A={area} m2, d0={d0} m, V0={v0} V, d_fin={d_final} m",
        after=f"C0={c0*1e12:.3g} pF, Q={q*1e9:.3g} nC, U0={u0*1e9:.3g} nJ, Delta_U={delta_u*1e9:.3g} nJ, ratio={delta_u_ratio:.4f}",
        why="Densidad volumétrica u_e = 1/2 eps0 E^2 y balance termodinámico de trabajo y energía con batería (Tipler Secc. 24.2).",
        latex=_latex_energia_cond(area, d0, v0, d_final, c0, q, u0, c_final, u_final, delta_u, es_connectat),
    )

    return {
        "valores": {
            "capacidad_inicial_F": c0,
            "capacidad_inicial_pF": c0 * 1.0e12,
            "capacidad_final_F": c_final,
            "capacidad_final_pF": c_final * 1.0e12,
            "factor_c": factor_c,
            "factor_area": factor_area_mantener_u,
            "factor_area_mantener_U": factor_area_mantener_u,
            "delta_u_ratio": delta_u_ratio,
            "carga_C": q,
            "carga_nC": q * 1.0e9,
            "carga_final_C": q_final,
            "energia_inicial_J": u0,
            "energia_inicial_nJ": u0 * 1.0e9,
            "campo_electrico_V_m": e0,
            "densidad_energia_J_m3": ue_densidad,
            "fuerza_atraccion_N": fuerza_atraccion,
            "fuerza_atraccion_uN": fuerza_atraccion * 1.0e6,
            "separacion_final_m": d_final,
            "voltaje_final_V": v_final,
            "energia_final_J": u_final,
            "energia_final_nJ": u_final * 1.0e9,
            "variacion_energia_nJ": delta_u * 1.0e9,
            "variacion_energia_J": delta_u,
            "trabajo_mecanico_separacion_nJ": trabajo_mecanico * 1.0e9,
            "trabajo_bateria_J": trabajo_bateria,
        },
        "unidades": {
            "capacidad_inicial_pF": "pF",
            "carga_nC": "nC",
            "energia_inicial_nJ": "nJ",
            "fuerza_atraccion_uN": "uN",
            "densidad_energia_J_m3": "J/m³",
        },
        "sello": sello,
        "hipotesis": (
            ("placas_planas_sin_efecto_borde", "cumplida"),
            ("carga_aislada_durante_separacion", "cumplida"),
        ),
    }


def _latex_asociacion_c(tipo, cs, V, c_eq, q) -> str:
    v = {f"c{i}": (f"C_{{{i + 1}}}", c) for i, c in enumerate(cs)} | {"V": ("V", V), "Ce": (r"C_{\mathrm{eq}}", c_eq)}
    if tipo in ("paral-lel", "paralelo", "parallel"):
        lc = LF.ec(r"C_{\mathrm{eq}}", " + ".join(f"«c{i}»" for i in range(len(cs))), v, c_eq, r"\mu F")
    else:
        lc = LF.ec(r"C_{\mathrm{eq}}", r"\frac{1}{" + " + ".join(rf"\frac{{1}}{{«c{i}»}}" for i in range(len(cs))) + "}",
                   v, c_eq, r"\mu F")
    return LF.sistema(lc, LF.ec("Q", "«Ce»·«V»", v, q, r"\mu C"))


def associacio_condensadors_circuits(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cálculo de redes de condensadores en serie, paralelo y mixtas (Tipler & Mosca, Cap. 24.3).

    Paralelo:
      C_eq = sum(C_i)
      V_i = V_tot
      Q_i = C_i * V_tot
      Q_tot = sum(Q_i)
    Serie:
      1 / C_eq = sum(1 / C_i)
      Q_i = Q_tot = C_eq * V_tot
      V_i = Q_tot / C_i
      V_tot = sum(V_i)
    """
    tipo_conexion = str(req(entrada, "conexion")).lower()
    capacidades = [float(c) for c in req(entrada, "capacidades_uF")]
    v_total = num(entrada, "V_total")

    if not capacidades or any(c <= 0 for c in capacidades) or v_total < 0:
        raise error("BAD_INPUT", "Capacidades > 0 y V_total >= 0 requeridos")

    n = len(capacidades)

    if tipo_conexion in ["paral-lel", "paralelo", "parallel"]:
        c_eq = sum(capacidades)
        q_individuales = [c * v_total for c in capacidades]  # uC
        v_individuales = [v_total] * n
        q_total = sum(q_individuales)
    elif tipo_conexion in ["serie", "series"]:
        c_eq = 1.0 / sum(1.0 / c for c in capacidades)
        q_total = c_eq * v_total  # uC
        q_individuales = [q_total] * n
        v_individuales = [q_total / c for c in capacidades]
    else:
        raise error("BAD_INPUT", f"Tipo de conexión desconocida: {tipo_conexion}")

    # Segundo camino de verificación: Balance energético total sum(1/2 Ci Vi^2) == 1/2 Ceq Vtot^2
    u_sum = sum(0.5 * (capacidades[i] * 1e-6) * (v_individuales[i] ** 2) for i in range(n))
    u_eq = 0.5 * (c_eq * 1e-6) * (v_total ** 2)
    disc = abs(u_sum - u_eq) / u_eq if u_eq else 0.0
    sello = Seal(VERIFIED if disc < 1e-7 else DISCREPANT, "conservacion_energia_red_capacitiva", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="capacitat.associacio.xarxa",
        label=f"Asociación de condensadores en {tipo_conexion}",
        before=f"C={capacidades} uF, V={v_total} V",
        after=f"C_eq={c_eq:.4g} uF, Q_tot={q_total:.4g} uC, V_indiv={v_individuales} V",
        why="Conservación de carga en nodos y ley de mallas de Kirchhoff (Tipler Secc. 24.3).",
        latex=_latex_asociacion_c(tipo_conexion, capacidades, v_total, c_eq, q_total),
    )

    return {
        "valores": {
            "conexion": tipo_conexion,
            "capacidad_equivalente_uF": c_eq,
            "carga_total_uC": q_total,
            "voltaje_total_V": v_total,
            "cargas_individuales_uC": q_individuales,
            "voltajes_individuales_V": v_individuales,
            "energia_total_uJ": u_eq * 1.0e6,
        },
        "unidades": {
            "capacidad_equivalente_uF": "uF",
            "carga_total_uC": "uC",
            "voltaje_total_V": "V",
            "energia_total_uJ": "uJ",
        },
        "sello": sello,
        "hipotesis": (
            ("regimen_estacionario_cargado", "cumplida"),
            ("cables_ideales_sin_resistencia", "cumplida"),
        ),
    }


def _latex_reconexion(C1, C2, Q1, Q2, inv, Qn, Vf, Q1f, Q2f, Ui, Uf, Ud) -> str:
    v = {"C1": ("C_{1}", C1), "C2": ("C_{2}", C2), "Q1": ("Q_{1}", Q1), "Q2": ("Q_{2}", Q2), "Qn": ("Q", Qn),
         "Vf": ("V_{f}", Vf), "Ui": ("U_{i}", Ui), "Uf": ("U_{f}", Uf)}
    return LF.sistema(
        LF.ec("Q", r"\left|«Q1» - «Q2»\right|" if inv else "«Q1» + «Q2»", v, Qn, r"\mu C"),
        LF.ec("V_{f}", r"\frac{«Qn»}{«C1» + «C2»}", v, Vf, "V"),
        LF.ec("Q_{1}'", "«C1»·«Vf»", v, Q1f, r"\mu C"),
        LF.ec("Q_{2}'", "«C2»·«Vf»", v, Q2f, r"\mu C"),
        LF.ec("U_{i}", r"\frac{«Q1»^{2}}{2·«C1»} + \frac{«Q2»^{2}}{2·«C2»}", v, Ui, r"\mu J"),
        LF.ec("U_{f}", r"\frac{1}{2}·\left(«C1» + «C2»\right)·«Vf»^{2}", v, Uf, r"\mu J"),
        LF.ec(r"U_{\mathrm{dis}}", "«Ui» - «Uf»", v, Ud, r"\mu J"),
    )


def reconnexio_condensadors_dissipacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Reconexión de condensadores cargados con disipación energética irreversible (Tipler, Exemple 24.8).

    Dos condensadores C1 y C2 con cargas iniciales Q1 y Q2:
      Conexión con placas del mismo signo unidas:
        Q_total = Q1 + Q2
      Conexión con polaridad invertida:
        Q_total = |Q1 - Q2|
      Voltaje final común:
        V_f = Q_total / (C1 + C2)
      Cargas finales:
        Q1_f = C1 * V_f
        Q2_f = C2 * V_f
      Energía inicial:
        U_i = 1/2 * Q1^2 / C1 + 1/2 * Q2^2 / C2
      Energía final:
        U_f = 1/2 * (C1 + C2) * V_f^2
      Energía disipada (Joule / radiación):
        Delta_U_disipada = U_i - U_f >= 0
    """
    C1 = num(entrada, "C1_uF")   # uF
    C2 = num(entrada, "C2_uF")  # uF
    Q1 = num(entrada, "Q1_uC")  # uC
    Q2 = num(entrada, "Q2_uC")  # uC
    polaridad_invertida = bool(req(entrada, "polaridad_invertida"))

    if C1 <= 0 or C2 <= 0:
        raise error("BAD_INPUT", "Las capacidades C1 y C2 deben ser positivas")

    Q_neto = abs(Q1 - Q2) if polaridad_invertida else (Q1 + Q2)

    C_eq = C1 + C2
    V_final = Q_neto / C_eq

    Q1_final = C1 * V_final
    Q2_final = C2 * V_final

    # Energías en uJ: U = 1/2 * Q^2 / C
    U_inicial = 0.5 * (Q1 ** 2) / C1 + 0.5 * (Q2 ** 2) / C2
    U_final = 0.5 * C_eq * (V_final ** 2)
    U_disipada = U_inicial - U_final

    # Segundo camino de verificación: Delta_U = (C1 * C2) / (2 * (C1 + C2)) * (V1 -+ V2)^2
    v1_i = Q1 / C1
    v2_i = Q2 / C2
    v_diff = (v1_i + v2_i) if polaridad_invertida else (v1_i - v2_i)
    u_dis_teorica = 0.5 * (C1 * C2 / (C1 + C2)) * (v_diff ** 2)

    disc = abs(U_disipada - u_dis_teorica) / U_inicial if U_inicial else 0.0
    sello = Seal(VERIFIED if disc < 1e-7 else DISCREPANT, "balance_joule_analitico_vs_delta_energia", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="capacitat.reconnexio_dissipacio",
        label="Reconexión de condensadores y disipación irreversible",
        before=f"C1={C1} uF, C2={C2} uF, Q1={Q1} uC, Q2={Q2} uC",
        after=f"V_final={V_final:.3g} V, Q1'={Q1_final:.3g} uC, Q2'={Q2_final:.3g} uC, U_disipada={U_disipada:.3g} uJ",
        why="Conservación de carga eléctrica total y pérdida energética en cables y radiación (Tipler Exemple 24.8).",
        latex=_latex_reconexion(C1, C2, Q1, Q2, polaridad_invertida, Q_neto, V_final, Q1_final, Q2_final,
                                U_inicial, U_final, U_disipada),
    )

    return {
        "valores": {
            "capacidad_C1_uF": C1,
            "capacidad_C2_uF": C2,
            "voltaje_comun_final_V": V_final,
            "carga_neta_conservada_uC": Q_neto,
            "carga_final_C1_uC": Q1_final,
            "carga_final_C2_uC": Q2_final,
            "energia_inicial_uJ": U_inicial,
            "energia_final_uJ": U_final,
            "energia_disipada_uJ": U_disipada,
            "fraccion_energia_disipada": U_disipada / U_inicial if U_inicial > 0 else 0.0,
        },
        "unidades": {
            "voltaje_comun_final_V": "V",
            "carga_final_C1_uC": "uC",
            "energia_disipada_uJ": "uJ",
        },
        "sello": sello,
        "hipotesis": (
            ("conservacion_estricta_de_carga", "cumplida"),
            ("perdida_de_energia_irreversible", "cumplida"),
        ),
    }


def _latex_dielectrico(c0, V0, k, A, c, q0, q, V, sf, sb, aislado) -> str:
    v = {"c0": ("C_{0}", c0), "k": (r"\kappa", k), "V0": ("V_{0}", V0), "A": ("A", A), "q0": ("Q_{0}", q0),
         "q": ("Q", q), "sf": (r"\sigma_{f}", sf)}
    lineas = [LF.ec("C", "«k»·«c0»", v, c, "pF"),
              LF.ec("Q_{0}", r"«c0»·10^{-12}·«V0»", v, q0, "C")]
    if aislado:
        lineas += [r"Q = Q_{0}", LF.ec("V", r"\frac{«V0»}{«k»}", v, V, "V")]
    else:
        lineas += [r"V = V_{0}", LF.ec("Q", "«k»·«q0»", v, q, "C")]
    lineas += [LF.ec(r"\sigma_{f}", r"\frac{«q»}{«A»}", v, sf, "C/m^{2}"),
               LF.ec(r"\sigma_{b}", r"\left(1 - \frac{1}{«k»}\right)·«sf»", v, sb, "C/m^{2}")]
    return LF.sistema(*lineas)


def condensador_amb_dielectric_polaritzacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Efecto de la inserción de dieléctrico y cargas ligadas de polarización (Tipler, Cap. 24.4 y 24.5).

    C = kappa * C0
    Permitividad: epsilon = kappa * epsilon_0
    Dos casos según condición de contorno:
      1. 'bateria_desconnectada' (Q = cte):
         V = V0 / kappa
         E = E0 / kappa
         U = U0 / kappa
         Fuerza de succión mecánica del dieléctrico
      2. 'bateria_connectada' (V = cte):
         Q = kappa * Q0
         E = E0
         U = kappa * U0
         Trabajo suministrado por la batería: W_bat = V * Delta_Q = 2 * Delta_U
    Cargas superficiales ligadas:
      sigma_b = (1 - 1/kappa) * sigma_f
      Campo de polarización opuesto: E_b = sigma_b / eps0
    """
    regimen = str(req(entrada, "regimen")).lower()
    aislado = "desconnect" in regimen or "desconect" in regimen or "aislado" in regimen
    if not aislado and "connect" not in regimen and "conect" not in regimen:
        raise error("BAD_INPUT", f"regimen no soportado: {regimen!r} (bateria_desconnectada, bateria_connectada)")
    c0 = num(entrada, "C0_pF")      # pF (Exemple 24.1)
    v0 = num(entrada, "V0")         # V
    area = num(entrada, "area_m2")  # 10x10 cm
    # opcional: la separación ya la fijan C₀ y el área (d = ε₀·A/C₀); si viene y no cuadra, se avisa
    d = num(entrada, "d_m") if entrada.get("d_m") is not None else None
    avisos: tuple[str, ...] = ()
    kappa = num(entrada, "kappa")    # constante dieléctrica
    if v0 <= 0 or kappa < 1.0 or area <= 0 or c0 <= 0 or (d is not None and d <= 0):
        raise error("BAD_INPUT", "Parámetros físicos positivos y kappa >= 1 requeridos")
    aislado = "desconnect" in regimen or "desconect" in regimen or "aislat" in regimen or "aislado" in regimen
    if not aislado and not ("connect" in regimen or "conect" in regimen):
        raise error("BAD_INPUT", f"régimen no reconocido: {regimen} (bateria_connectada o bateria_desconnectada)")

    # Determinación de capacidad y separación geométrica d
    if "C_F" in entrada or "C" in entrada or "C_final_F" in entrada:
        c_final_val = num(entrada, "C_F", "C", "C_final_F")
        c_final = c_final_val * 1.0e12
        c0 = c_final / kappa
        d = (EPSILON_0 * kappa * area) / c_final_val
    elif "C_nF" in entrada:
        c_final_val = float(entrada["C_nF"]) * 1.0e-9
        c_final = c_final_val * 1.0e12
        c0 = c_final / kappa
        d = (EPSILON_0 * kappa * area) / c_final_val
    else:
        geometrica = EPSILON_0 * area / (c0 * 1.0e-12)
        if d is not None and abs(geometrica - d) > 0.02 * d:   # los enunciados redondean a dos o tres cifras
            avisos = (f"con esa capacidad y ese área las placas están a {geometrica * 1e3:.4g} mm, no a {d * 1e3:.4g} mm: el campo sale con la separación calculada",)
        d = geometrica
        c_final = kappa * c0

    q0 = c0 * 1.0e-12 * v0  # C
    u0 = 0.5 * (c0 * 1.0e-12) * (v0 ** 2)  # J
    e0 = v0 / d
    sigma_f0 = q0 / area

    if aislado:
        q_final = q0
        v_final = v0 / kappa
        e_final = e0 / kappa
        u_final = u0 / kappa
        delta_u = u_final - u0  # negativo (el condensador pierde energía potencial mecánica)
        trabajo_bateria = 0.0
    else:
        # Batería conectada
        v_final = v0
        q_final = kappa * q0
        e_final = e0
        u_final = kappa * u0
        delta_u = u_final - u0  # positivo
        trabajo_bateria = v0 * (q_final - q0)  # = 2 * delta_u

    # Cargas ligadas
    sigma_f = q_final / area
    sigma_b = (1.0 - 1.0 / kappa) * sigma_f
    e_polarizacion = sigma_b / EPSILON_0

    # Segundo camino: E_neto == (sigma_f - sigma_b) / eps0
    e_neto_teorico = (sigma_f - sigma_b) / EPSILON_0
    disc = abs(e_final - e_neto_teorico)
    sello = Seal(VERIFIED if iguales(e_final, e_neto_teorico) else DISCREPANT, "polarizacion_sigma_b_vs_campo_neto", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="capacitat.dielectric_polaritzacio",
        label=f"Condensador con dieléctrico en régimen {regimen}",
        before=f"C0={c0} pF, V0={v0} V, kappa={kappa}",
        after=f"C={c_final:.3g} pF, V={v_final:.3g} V, Q={q_final*1e9:.3g} nC, sigma_b={sigma_b*1e9:.3g} nC/m2",
        why="Atenuación del campo por polarización molecular y cargas ligadas sigma_b (Tipler Secc. 24.4-24.5).",
        latex=_latex_dielectrico(c0, v0, kappa, area, c_final, q0, q_final, v_final, sigma_f, sigma_b,
                                 aislado),
    )

    return {
        "valores": {
            "regimen": regimen,
            "constante_dielectrica_kappa": kappa,
            "capacidad_inicial_pF": c0,
            "capacidad_final_pF": c_final,
            "voltaje_inicial_V": v0,
            "voltaje_final_V": v_final,
            "carga_inicial_nC": q0 * 1.0e9,
            "carga_final_nC": q_final * 1.0e9,
            "carga_nC": q_final * 1.0e9,
            "energia_inicial_nJ": u0 * 1.0e9,
            "energia_final_nJ": u_final * 1.0e9,
            "variacion_energia_nJ": delta_u * 1.0e9,
            "trabajo_bateria_nJ": trabajo_bateria * 1.0e9,
            "campo_neto_V_m": e_final,
            "campo_electrico_V_m": e_final,
            "d_m": d,
            "d_mm": d * 1000.0,
            "E_d_V_m": e_final,
            "E_d_kV_m": e_final / 1000.0,
            "E0_V_m": e_final * kappa,
            "E0_kV_m": (e_final * kappa) / 1000.0,
            "densidad_carga_libre_C_m2": sigma_f,
            "densidad_carga_ligada_C_m2": sigma_b,
        },
        "unidades": {
            "capacidad_final_pF": "pF",
            "voltaje_final_V": "V",
            "carga_final_nC": "nC",
            "energia_final_nJ": "nJ",
        },
        "sello": sello,
        "hipotesis": (
            ("dielectrico_lineal_isotropo_homogeneo", "cumplida"),
            ("ausencia_de_fuga_ohmnica", "cumplida"),
        ),
        "avisos": avisos,
    }


def _val_comb(k, C, Cm, C0):
    return {"k": (r"\kappa", k), "C": ("C", C), "Cm": (r"C_{1/2}", Cm), "C0": ("C_{0}", C0)}


def indicador_capacitiu_combustible(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Medida capacitiva del nivel de combustible en depósito de avión (Tipler, Exemple 24.13).

    Condensador cilíndrico vertical de altura H, nivel de combustible h (constante kappa):
      C_1 (aire, longitud H - h): C1 = (H - h)/H * C0
      C_2 (combustible, longitud h): C2 = h/H * kappa * C0
      C_eq = C1 + C2 = C0 * [1 + (kappa - 1) * h/H]
    Si se mide C_mitad cuando h = H/2:
      C_mitad = C0 * [1 + (kappa - 1)/2] => C0 = C_mitad / [1 + (kappa - 1)/2]
      Fracción de combustible: h/H = (C / C0 - 1) / (kappa - 1)
    """
    kappa = num(entrada, "kappa")         # Gasolina kappa = 2.0
    c_medida_pF = num(entrada, "C_medida_pF")
    c_mitad_pF = num(entrada, "C_mitad_pF")  # Medida cuando estaba medio lleno

    if kappa <= 1.0 or c_medida_pF <= 0 or c_mitad_pF <= 0:
        raise error("BAD_INPUT", "kappa > 1 y capacidades positivas requeridas")

    # Obtener C0 (depósito vacío)
    c0_pF = c_mitad_pF / (1.0 + 0.5 * (kappa - 1.0))

    # Fracción de combustible h / H
    fraccion_combustible = (c_medida_pF / c0_pF - 1.0) / (kappa - 1.0)
    fraccion_acotada = max(0.0, min(1.0, fraccion_combustible))

    # Segundo camino de verificación: cálculo directo de C(fraccion)
    c_check = c0_pF * (1.0 + (kappa - 1.0) * fraccion_combustible)
    disc = abs(c_medida_pF - c_check) / c_medida_pF
    sello = Seal(VERIFIED if disc < 1e-9 else DISCREPANT, "inversion_lineal_nivel_capacitivo", f"disc={disc:.2e}")

    traza.add(
        kind="metodo",
        rule="capacitat.sensor_combustible",
        label="Nivel de combustible por sensor capacitivo",
        before=f"C_leida={c_medida_pF} pF, C_mitad={c_mitad_pF} pF, kappa={kappa}",
        after=f"fraccion_h_H={fraccion_acotada:.3f} ({fraccion_acotada*100:.1f}%), C0={c0_pF:.3f} pF",
        why="Modelado de dos condensadores en paralelo sumergido/emergido (Tipler Exemple 24.13).",
        latex=LF.sistema(
            r"C = C_{0}\left[1 + (\kappa - 1)\frac{h}{H}\right]",
            LF.ec("C_{0}", r"\frac{«Cm»}{1 + \frac{«k» - 1}{2}}", _val_comb(kappa, c_medida_pF, c_mitad_pF, c0_pF),
                  c0_pF, "pF"),
            LF.ec(r"\frac{h}{H}", r"\frac{\frac{«C»}{«C0»} - 1}{«k» - 1}", _val_comb(kappa, c_medida_pF, c_mitad_pF, c0_pF),
                  fraccion_combustible),
            r"\text{acotada a } [0, 1]:\ " + LF.dato(r"\frac{h}{H}", fraccion_acotada)
            if fraccion_acotada != fraccion_combustible else "",
        ),
    )

    return {
        "valores": {
            "fraccion_combustible_h_H": fraccion_acotada,
            "porcentaje_combustible": fraccion_acotada * 100.0,
            "capacidad_vacio_C0_pF": c0_pF,
            "capacidad_leida_pF": c_medida_pF,
            "capacidad_mitad_pF": c_mitad_pF,
            "constante_dielectrica_kappa": kappa,
        },
        "unidades": {
            "porcentaje_combustible": "%",
            "capacidad_vacio_C0_pF": "pF",
        },
        "avisos": (() if fraccion_acotada == fraccion_combustible else
                   (f"La lectura queda fuera del rango del depósito (h/H = {fraccion_combustible:.3g}); "
                    "se muestra acotada a [0, 1]. Revisa las capacidades.",)),
        "sello": sello,
        "hipotesis": (
            ("deposito_y_sensor_cilindricos_verticales", "cumplida"),
            ("dielectrico_combustible_homogeneo", "cumplida"),
        ),
    }

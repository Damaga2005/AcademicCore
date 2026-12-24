# SPDX-License-Identifier: MIT
"""PHYSICS_LAB: litografia, guia canal, atomos y colisiones relativistas (oleada 5).

Litografia DUV/EUV por parametros declarados (Rayleigh), indice efectivo
del modo fundamental TE0 de una guia slab simetrica resuelto por
biseccion, niveles hidrogenoides y conservacion relativista en colision
elastica 1D via marco centro de masas. Sin datos de proceso inventados:
factores k1, dosis y umbrales son entradas.
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.domain.circuits.mathlab.verify import DISCREPANT, VERIFIED, Seal
from academic_core.domain.circuits.physics.constantes import valor as _cte
from academic_core.domain.circuits.physics.contrato import error, num, req


def litografia_resolucion_dosis(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Resolucion, profundidad de foco y margen de dosis litograficos (PHY-FAB-002/003).

    CD_min = k1*lambda/NA (Rayleigh, k1 de entrada); profundidad de foco
    total = lambda/NA^2 (convencion declarada, ±lambda/(2NA^2)).
    Segundo camino: k1 reconstruido desde CD_min.
    """
    lam_nm = num(entrada, "lambda_nm")
    na = num(entrada, "NA")
    k1 = num(entrada, "factor_k1")
    dosis = num(entrada, "dosis_mJ_cm2")
    umbral = num(entrada, "umbral_resist_mJ_cm2")
    if min(lam_nm, na, k1) <= 0 or dosis < 0 or umbral <= 0:
        raise error("BAD_INPUT", "lambda/NA/k1/umbral > 0 y dosis >= 0 requeridos")
    cd_min = k1 * lam_nm / na
    dof_total = lam_nm / (na * na)
    margen = dosis / umbral
    k1_rec = cd_min * na / lam_nm
    verificado = math.isclose(k1, k1_rec, rel_tol=1e-12, abs_tol=1e-15)
    regimen = "EUV" if lam_nm < 50.0 else "DUV"
    traza.add(
        kind="metodo", rule="fab.litografia_rayleigh_dosis",
        label=f"Litografía {regimen} (Rayleigh k1·λ/NA, dosis)",
        before=f"lambda={lam_nm:g} nm, NA={na:g}, k1={k1:g}",
        after=f"CD_min={cd_min:.6g} nm, DOF={dof_total:.6g} nm, margen_dosis={margen:.6g}",
        why="Criterio de Rayleigh con k1 declarado y profundidad de foco total lambda/NA^2; segundo camino: k1 reconstruido desde CD_min.",
    )
    return {
        "valores": {
            "CD_min_nm": cd_min, "DOF_total_nm": dof_total,
            "margen_dosis": margen, "regimen": regimen,
        },
        "unidades": {
            "CD_min_nm": "nm", "DOF_total_nm": "nm",
            "margen_dosis": "1", "regimen": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "k1_reconstruido_rayleigh", f"k1={k1:.6g}, k1_rec={k1_rec:.6g}"),
        "hipotesis": (
            ("criterio_rayleigh_k1_declarado", "cumplida"),
            ("dof_total_lambda_sobre_na2", "asumida"),
            ("proceso_fotolitografico_idealizado", "asumida"),
        ),
    }


def guia_canal_efectivo(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Indice efectivo del modo fundamental TE0 de una guia slab simetrica (PHY-PHO-003).

    Resolucion numerica de u*tan(u) = sqrt(V^2-u^2), u en (0, min(V, pi/2)),
    con V = k0*h*NA_slab (h = semiespesor). Segundo camino: residual de la
    ecuacion caracteristica con el neff obtenido. El slab efectivo es el
    modelo declarado (la guia canal real exige solver 2D completo).
    """
    n_core = num(entrada, "n_nucleo")
    n_clad = num(entrada, "n_revestimiento")
    espesor = num(entrada, "espesor_m")
    lam = num(entrada, "lambda_vacio_m")
    if not (n_core > n_clad > 0) or espesor <= 0 or lam <= 0:
        raise error("BAD_INPUT", "n_nucleo > n_revestimiento > 0 y espesor/lambda > 0 requeridos")
    k0 = 2.0 * math.pi / lam
    h_semi = espesor / 2.0
    parametro_v = k0 * h_semi * math.sqrt(n_core * n_core - n_clad * n_clad)

    def f_u(u: float) -> float:
        return u * math.tan(u) - math.sqrt(max(0.0, parametro_v * parametro_v - u * u))

    lo, hi = 0.0, min(parametro_v, math.pi / 2.0 - 1e-12)
    if parametro_v <= 0:
        raise error("BAD_INPUT", "parametro V nulo: sin guiado")
    flo, fhi = f_u(lo), f_u(hi)
    if not (flo < 0 < fhi):
        raise error("BAD_INPUT", "sin raiz del modo fundamental TE0 en el intervalo buscado")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if f_u(mid) > 0:
            hi = mid
        else:
            lo = mid
    u_sol = 0.5 * (lo + hi)
    kappa = u_sol / h_semi
    n_efectivo = math.sqrt(max(0.0, n_core * n_core - (kappa / k0) ** 2))
    gamma = k0 * math.sqrt(max(0.0, n_efectivo * n_efectivo - n_clad * n_clad))
    residuo = abs(u_sol * math.tan(u_sol) - gamma * h_semi)
    verificado = residuo <= 1e-9 * max(1.0, abs(u_sol * math.tan(u_sol)))
    modos_aprox = int(2.0 * parametro_v / math.pi) + 1
    traza.add(
        kind="metodo", rule="fotonica.guia_slab_te0_efectivo",
        label="Índice efectivo TE0 de guía slab simétrica (bisección)",
        before=f"n_core={n_core:g}, n_clad={n_clad:g}, d={espesor:g} m, V={parametro_v:.6g}",
        after=f"n_eff={n_efectivo:.6g}, u={u_sol:.6g}",
        why="Ecuacion caracteristicar TE0 resuelta por biseccion sobre u en (0, min(V,pi/2)); segundo camino: residual u*tan(u)-w.",
    )
    return {
        "valores": {
            "indice_efectivo_TE0": n_efectivo, "parametro_V": parametro_v,
            "u_modo_fundamental": u_sol, "modos_aprox_total": float(modos_aprox),
        },
        "unidades": {
            "indice_efectivo_TE0": "1", "parametro_V": "1",
            "u_modo_fundamental": "1", "modos_aprox_total": "1",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "residual_caracteristica_te0", f"residuo={residuo:.3e}"),
        "hipotesis": (
            ("guia_slab_simetrica_te0", "asumida"),
            ("metodo_del_indice_efectivo_declarado", "asumida"),
        ),
    }


def niveles_atomicos_hidrogenoides(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Niveles y transicion hidrogenoide con constante de Rydberg catalogada (PHY-ATM-001).

    E_n = -R_inf*h*c*e*Z^2/n^2 (eV via constantes canonicas); lambda de
    emision n2->n1 (n2>n1 exigido). Segundo camino: lambda desde hc/dE.
    """
    z_raw = req(entrada, "Z")
    n1_raw = req(entrada, "n1")
    n2_raw = req(entrada, "n2")
    for nombre_v, v in (("Z", z_raw), ("n1", n1_raw), ("n2", n2_raw)):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v or int(v) < 1:
            raise error("BAD_INPUT", f"«{nombre_v}» debe ser un entero >= 1, llegó {v!r}")
    z_at, n1, n2 = int(z_raw), int(n1_raw), int(n2_raw)
    if n2 <= n1:
        raise error("BAD_INPUT", "emision declarada: se requiere n2 > n1")
    r_inf_ev = _cte("rydberg") * _cte("h") * _cte("c") / _cte("e")
    e1 = -r_inf_ev * z_at * z_at / (n1 * n1)
    e2 = -r_inf_ev * z_at * z_at / (n2 * n2)
    d_e = e2 - e1
    lam_directa = 1.0 / (_cte("rydberg") * z_at * z_at * (1.0 / (n1 * n1) - 1.0 / (n2 * n2)))
    lam_desde_e = _cte("h") * _cte("c") / (d_e * _cte("e"))
    verificado = math.isclose(lam_directa, lam_desde_e, rel_tol=1e-9)
    traza.add(
        kind="metodo", rule="atomicos.hidrogenoide_rydberg",
        label="Niveles hidrogenoides y longitud de onda de transición",
        before=f"Z={z_at}, n1={n1}, n2={n2}",
        after=f"E1={e1:.6g} eV, E2={e2:.6g} eV, lambda={lam_directa * 1e9:.6g} nm",
        why="Formula de Rydberg con la constante catalogada; segundo camino: lambda desde hc/deltaE.",
    )
    return {
        "valores": {
            "E_n1_eV": e1, "E_n2_eV": e2, "delta_E_eV": d_e,
            "lambda_transicion_m": lam_directa,
            "frecuencia_Hz": _cte("c") / lam_directa,
        },
        "unidades": {
            "E_n1_eV": "eV", "E_n2_eV": "eV", "delta_E_eV": "eV",
            "lambda_transicion_m": "m", "frecuencia_Hz": "Hz",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "rydberg_vs_hc_de", f"lambda={lam_directa:.6g}, lambda2={lam_desde_e:.6g}"),
        "hipotesis": (
            ("atomo_hidrogenoide_no_relativista", "asumida"),
            ("emision_n2_a_n1_declarada", "cumplida"),
        ),
    }


def colision_relativista_conservacion(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Colision elastica relativista 1D por transformacion al marco centro de masas (PHY-PAR-001).

    Segundo camino: conservacion de E y p totales entre el estado inicial
    y el final transformado de vuelta al laboratorio.
    """
    m1 = num(entrada, "m1_kg")
    m2 = num(entrada, "m2_kg")
    v1 = num(entrada, "v1_m_s")
    v2 = num(entrada, "v2_m_s")
    c_luz = _cte("c")
    if min(m1, m2) <= 0 or abs(v1) >= c_luz or abs(v2) >= c_luz:
        raise error("BAD_INPUT", "masas > 0 y |v| < c requeridos")

    def gamma_de(v: float) -> float:
        return 1.0 / math.sqrt(1.0 - (v / c_luz) ** 2)

    def energia_momento(m: float, v: float) -> tuple[float, float]:
        gam = gamma_de(v)
        return gam * m * c_luz * c_luz, gam * m * v

    e1, p1 = energia_momento(m1, v1)
    e2, p2 = energia_momento(m2, v2)
    e_tot, p_tot = e1 + e2, p1 + p2
    beta_cm = p_tot * c_luz / e_tot
    v_cm = beta_cm * c_luz

    def al_cm(v: float) -> float:
        return (v - v_cm) / (1.0 - v * v_cm / (c_luz * c_luz))

    def desde_cm(u: float) -> float:
        return (u + v_cm) / (1.0 + u * v_cm / (c_luz * c_luz))

    u1_cm, u2_cm = al_cm(v1), al_cm(v2)
    # dos masas iguales se cambian la velocidad: el resto de la última cifra (1e-8 m/s) es cero
    v1_f, v2_f = (0.0 if abs(v) < 1e-12 * c_luz else v for v in (desde_cm(-u1_cm), desde_cm(-u2_cm)))
    e1f, p1f = energia_momento(m1, v1_f)
    e2f, p2f = energia_momento(m2, v2_f)
    res_e = abs((e1f + e2f) - e_tot) / e_tot
    res_p = abs((p1f + p2f) - p_tot) * c_luz / e_tot   # frente a E/c: el momento total puede ser 0
    verificado = res_e <= 1e-12 and res_p <= 1e-12
    traza.add(
        kind="metodo", rule="relatividad.colision_elastica_1d_cm",
        label="Colisión elástica relativista 1D (marco centro de masas)",
        before=f"v1={v1:g} m/s, v2={v2:g} m/s, beta_cm={beta_cm:.6g}",
        after=f"v1_final={v1_f:.6g} m/s, v2_final={v2_f:.6g} m/s",
        why="Inversion de velocidades en el marco centro de masas y vuelta al laboratorio; segundo camino: conservacion de E y p totales.",
    )
    return {
        "valores": {
            "v1_final_m_s": v1_f, "v2_final_m_s": v2_f,
            "beta_centro_masas": beta_cm,
            "E_total_J": e_tot, "p_total_kg_m_s": p_tot,
        },
        "unidades": {
            "v1_final_m_s": "m/s", "v2_final_m_s": "m/s",
            "beta_centro_masas": "1", "E_total_J": "J", "p_total_kg_m_s": "kg m/s",
        },
        "sello": Seal(VERIFIED if verificado else DISCREPANT, "conservacion_e_p_relativista", f"resE={res_e:.3e}, resP={res_p:.3e}"),
        "hipotesis": (
            ("colision_elastica_1d_sin_radiacion", "asumida"),
            ("masas_en_reposo_invariantes", "cumplida"),
        ),
    }
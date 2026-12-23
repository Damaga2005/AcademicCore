# SPDX-License-Identifier: MIT
"""Módulo de Medios Dieléctricos y Magnéticos en la Materia — Física para la Ingeniería.

Cubre:
- Condensadores multicapa con múltiples dieléctricos y cálculo de cargas ligadas (Final 2024 P2, M. Net Cap 6).
- Cortezas y esferas dieléctricas con carga puntual o volumétrica, D, E, P y cargas ligadas (Final 2023 P6, Final 2021 P6).
- Condensador con placa conductora intermedia insertada en régimen aislado y conectado (Parcial 2025 P3, Parcial 2024 P4).
- Conductor bimetálico coaxial o en serie (Ni / Cu) con reparto de corriente y potencial (Final 2022 P2, Parcial 2020 P4).
- Cable coaxial: distribución de campo magnético, densidad de energía y autoinducción (Final 2021 P3, Final 2022 P4).
- Tubo coaxial conductor con vector de Poynting y balance de pérdidas Joule (Final 2024 P3, M. Net Cap 4 P17).
- Cilindro con corriente azimutal variable, campo inducido de Faraday y balance de Poynting (Final 2023 P3, M. Net Cap 4 P18).
"""

from __future__ import annotations

import math
from typing import Any

from academic_core.domain.circuits.mathlab.contrato import Graph, Serie
from academic_core.domain.circuits.physics import latex_fisica as LF
from academic_core.domain.circuits.physics.contraste import contraste, iguales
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

from academic_core.domain.circuits.physics.constantes import valor as _cte
EPSILON_0 = _cte("eps0")  # F/m
MU_0 = 4.0 * math.pi * 1e-7   # H/m
K_COULOMB = 1.0 / (4.0 * math.pi * EPSILON_0)  # ~8.98755e9 N m^2 / C^2


_MU = (r"\mu_{0}", MU_0)
_E0 = (r"\varepsilon_{0}", EPSILON_0)


def _latex_multicapa(area, capes, C, q, dv, U, q_dado) -> str:
    val = {"e0": _E0, "A": ("A", area), "C": ("C", C), "Q": ("Q", q), "V": (r"\Delta V", dv)}
    terminos = []
    for i, c in enumerate(capes, 1):
        val |= {f"d{i}": (f"d_{{{i}}}", c["d"]), f"k{i}": (rf"\varepsilon_{{r{i}}}", c["eps_r"])}
        terminos.append(rf"\frac{{«d{i}»}}{{«k{i}»}}")
    return LF.sistema(
        LF.ec("C", r"\frac{«e0»·«A»}{" + " + ".join(terminos) + "}", val, C, "F"),
        LF.ec(r"\Delta V", r"\frac{«Q»}{«C»}", val, dv, "V") if q_dado else LF.ec("Q", "«C»·«V»", val, q, "C"),
        LF.ec("U", r"\frac{1}{2}·«Q»·«V»", val, U, "J"),
    )


def condensador_multicapa_dielectrics(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Condensador plano-paralelo con múltiples capas dieléctricas (Final 29/05/2024 P2)."""
    area = num(entrada, "A")
    capes_in = entrada.get("capes")

    if capes_in and isinstance(capes_in, list):
        capes = [{"d": float(c["d"]), "eps_r": float(c["eps_r"])} for c in capes_in]
    else:
        d1 = num(entrada, "d1")
        d2 = num(entrada, "d2")
        eps_r1 = num(entrada, "eps_r1")
        eps_r2 = num(entrada, "eps_r2")
        capes = [{"d": d1, "eps_r": eps_r1}, {"d": d2, "eps_r": eps_r2}]

    if area <= 0 or any(c["d"] <= 0 or c["eps_r"] < 1.0 for c in capes):
        raise error("BAD_INPUT", "Área y espesores deben ser > 0, permitividades relativas >= 1.0")

    # Suma de d_i / eps_ri
    suma_d_eps = sum(c["d"] / c["eps_r"] for c in capes)
    d_total = sum(c["d"] for c in capes)
    capacitat = (EPSILON_0 * area) / suma_d_eps

    q_val = entrada.get("Q")
    v_val = entrada.get("V")

    if q_val is not None:
        q_lliure = float(q_val)
        delta_v = q_lliure / capacitat
    elif v_val is not None:
        delta_v = float(v_val)
        q_lliure = capacitat * delta_v
    else:
        raise falta("Q", "V")

    densitat_lliure = q_lliure / area
    d_modul = densitat_lliure  # D = sigma_f uniforme

    camps_e: list[float] = []
    polaritzacions: list[float] = []
    caigudes_v: list[float] = []

    for c in capes:
        e_i = d_modul / (EPSILON_0 * c["eps_r"])
        p_i = d_modul * (1.0 - 1.0 / c["eps_r"])
        camps_e.append(e_i)
        polaritzacions.append(p_i)
        caigudes_v.append(e_i * c["d"])

    delta_v_camino2 = sum(caigudes_v)

    # Densidades de carga de polarización superficial en interfases
    # Placa izquierda (x=0): -P_1
    sigma_b_0 = -polaritzacions[0]
    # Interfase entre capa 1 y 2: P_1 - P_2
    sigma_b_interfase = polaritzacions[0] - polaritzacions[1] if len(polaritzacions) >= 2 else 0.0
    # Placa derecha: +P_last
    sigma_b_final = polaritzacions[-1]

    sigma_b_interfases = [polaritzacions[i] - polaritzacions[i + 1] for i in range(len(polaritzacions) - 1)]
    suma_sigma_b = sigma_b_0 + sum(sigma_b_interfases) + sigma_b_final
    energia = 0.5 * q_lliure * delta_v
    energia_camino2 = 0.5 * capacitat * delta_v**2

    diferencia_v = abs(delta_v - delta_v_camino2)
    diferencia_u = abs(energia - energia_camino2)
    sello = Seal(
        VERIFIED if (iguales(delta_v, delta_v_camino2) and iguales(energia, energia_camino2) and abs(suma_sigma_b) <= 1e-9 * max(map(abs, polaritzacions))) else DISCREPANT,
        "condensador.multicapa.dielectrics.gauss",
        f"disc_v={diferencia_v:.2e}, disc_u={diferencia_u:.2e}, sum_sig_b={suma_sigma_b:.2e}",
    )

    traza.add(
        kind="metodo",
        rule="dielectrics.condensador_multicapa",
        latex=_latex_multicapa(area, capes, capacitat, q_lliure, delta_v, energia, q_val is not None or v_val is None),
        label="Condensador plano-paralelo con dieléctricos múltiples",
        before=f"A={area} m^2, capes={capes}, Q={q_lliure:.3e} C",
        after=f"C={capacitat:.4e} F, Delta_V={delta_v:.4f} V, U={energia:.4e} J",
        why="Desplazamiento uniforme D = sigma_f, E_i = D / (eps_0 * eps_ri) y asociación en serie.",
    )

    # Generación de la gráfica de perfil de potencial V(x)
    xs: list[float] = [0.0]
    ys: list[float] = [delta_v]
    x_curr = 0.0
    v_curr = delta_v
    for i, c in enumerate(capes):
        # 10 puntos por capa
        for step in range(1, 11):
            dx = (c["d"] / 10.0) * step
            x_pt = x_curr + dx
            v_pt = v_curr - camps_e[i] * dx
            xs.append(x_pt)
            ys.append(v_pt)
        x_curr += c["d"]
        v_curr -= camps_e[i] * c["d"]

    grafica = Graph(
        series=(Serie(xs=tuple(xs), ys=tuple(ys), name="V(x)"),),
        x_label="x (m)",
        y_label="V (V)",
        description="Perfil lineal a trozos del potencial V(x) en el condensador multicapa",
    )

    return {
        "valores": {
            "capacitat_F": capacitat,
            "diferencia_potencial_V": delta_v,
            "desplacament_D_C_m2": d_modul,
            "camps_E_V_m": camps_e,
            "polaritzacions_P_C_m2": polaritzacions,
            "sigma_b_inicial_C_m2": sigma_b_0,
            "sigma_b_interfase_C_m2": sigma_b_interfase,
            "sigma_b_interfases_C_m2": sigma_b_interfases,
            "sigma_b_final_C_m2": sigma_b_final,
            "energia_J": energia,
            "sigma_b_total_C_m2": suma_sigma_b,
        },
        "unidades": {
            "capacitat_F": "F",
            "diferencia_potencial_V": "V",
            "desplacament_D_C_m2": "C/m^2",
            "sigma_b_inicial_C_m2": "C/m^2",
            "sigma_b_interfase_C_m2": "C/m^2",
            "sigma_b_final_C_m2": "C/m^2",
            "energia_J": "J",
            "sigma_b_total_C_m2": "C/m^2",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (
            ("aproximacio_pla_infinit_despreciar_efectes_vora", "cumplida"),
            ("dielectrics_lineals_homogenis_isotrops", "cumplida"),
        ),
    }


def _vesc(k, q, r1, r2, er, v2):
    return {"k": ("k", k), "Q": ("Q", q), "R1": ("R_{1}", r1), "R2": ("R_{2}", r2), "er": (r"\varepsilon_{r}", er),
            "V2": (r"V(R_{2})", v2), "e0": _E0}


def escorca_dielectrica_carrega_puntual(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Escorça o esfera dielèctrica concèntrica amb càrrega puntual (Final 13/06/2023 P6)."""
    r1 = num(entrada, "R1")
    r2 = num(entrada, "R2")
    eps_r = num(entrada, "eps_r")
    q = num(entrada, "Q")

    if r1 <= 0 or r2 <= r1 or eps_r < 1.0 or q == 0:
        raise error("BAD_INPUT", "R1 > 0, R2 > R1, eps_r >= 1.0 y Q != 0 requeridos")

    # Cargas de polarización en superficies
    area1 = 4.0 * math.pi * r1**2
    area2 = 4.0 * math.pi * r2**2
    p1 = (1.0 - 1.0 / eps_r) * (q / area1)
    p2 = (1.0 - 1.0 / eps_r) * (q / area2)

    sigma_b_r1 = -p1  # normal hacia el interior de la corteza
    sigma_b_r2 = +p2  # normal hacia el exterior de la corteza
    q_b_total = sigma_b_r1 * area1 + sigma_b_r2 * area2

    # Potenciales
    k = K_COULOMB
    v_r2 = (k * q) / r2
    v_r1 = v_r2 + (k * q / eps_r) * (1.0 / r1 - 1.0 / r2)
    delta_v_diel = v_r1 - v_r2

    # Capacidad del sistema esférico concéntrico con dieléctrico
    c_esf = (4.0 * math.pi * EPSILON_0 * eps_r * r1 * r2) / (r2 - r1)
    delta_v_camino2 = q / c_esf

    diferencia_v = abs(delta_v_diel - delta_v_camino2)
    sello = Seal(
        VERIFIED if (iguales(delta_v_diel, delta_v_camino2) and abs(q_b_total) <= 1e-9 * abs(q)) else DISCREPANT,
        "escorca.dielectrica.gauss.polaritzacio",
        f"disc_v={diferencia_v:.2e}, q_b_tot={q_b_total:.2e}",
    )

    traza.add(
        kind="metodo",
        rule="dielectric.escorca_esferica.gauss",
        latex=LF.sistema(
            LF.ec(r"V(R_{2})", r"\frac{«k»·«Q»}{«R2»}", _vesc(k, q, r1, r2, eps_r, v_r2), v_r2, "V"),
            LF.ec(r"V(R_{1})", r"«V2» + \frac{«k»·«Q»}{«er»}·\left(\frac{1}{«R1»} - \frac{1}{«R2»}\right)", _vesc(k, q, r1, r2, eps_r, v_r2),
                  v_r1, "V"),
            LF.ec("C", r"\frac{4\pi·«e0»·«er»·«R1»·«R2»}{«R2» - «R1»}", _vesc(k, q, r1, r2, eps_r, v_r2), c_esf, "F")),
        label="Corteza dieléctrica con carga central",
        before=f"R1={r1} m, R2={r2} m, eps_r={eps_r}, Q={q:.3e} C",
        after=f"V(R2)={v_r2:.2f} V, V(R1)={v_r1:.2f} V, C={c_esf:.4e} F",
        why="Teorema de Gauss para D, campo E = D / (eps_0*eps_r), cargas ligadas en R1 y R2.",
    )

    # Gráfica de E(r) y V(r)
    rs: list[float] = []
    es: list[float] = []
    for step in range(1, 100):
        r_eval = (r2 * 1.8 / 100.0) * step
        rs.append(r_eval)
        if r_eval < r1:
            e_val = (k * abs(q)) / r_eval**2
        elif r_eval < r2:
            e_val = (k * abs(q)) / (eps_r * r_eval**2)
        else:
            e_val = (k * abs(q)) / r_eval**2
        es.append(e_val)

    grafica = Graph(
        series=(Serie(xs=tuple(rs), ys=tuple(es), name="E(r)"),),
        x_label="r (m)",
        y_label="E (V/m)",
        description="Perfil radial del campo eléctrico con discontinuidades en las fronteras dieléctricas",
    )

    return {
        "valores": {
            "V_R2_V": v_r2,
            "V_R1_V": v_r1,
            "delta_V_diel_V": delta_v_diel,
            "sigma_b_R1_C_m2": sigma_b_r1,
            "sigma_b_R2_C_m2": sigma_b_r2,
            "capacitat_F": c_esf,
        },
        "unidades": {
            "V_R2_V": "V",
            "V_R1_V": "V",
            "delta_V_diel_V": "V",
            "sigma_b_R1_C_m2": "C/m^2",
            "sigma_b_R2_C_m2": "C/m^2",
            "capacitat_F": "F",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (
            ("simetria_esferica_perfecta", "cumplida"),
            ("dielectric_homogeni_isotrop", "cumplida"),
        ),
    }


def condensador_amb_placa_conductora_intermitja(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Placa conductora intermedia introducida en condensador plano (Parcial 09/04/2025 P3)."""
    lado = num(entrada, "L")
    d = num(entrada, "d")
    t = num(entrada, "t")
    modo = str(req(entrada, "mode")).lower()
    x_pen = num(entrada, "x")  # penetración parcial

    if lado <= 0 or d <= 0 or t <= 0 or t >= d or x_pen < 0 or x_pen > lado:
        raise error("BAD_INPUT", "L > 0, d > t > 0, 0 <= x <= L requeridos")

    area = lado**2
    c0 = (EPSILON_0 * area) / d

    v0 = num(entrada, "V0")
    q0 = c0 * v0

    # Capacidad totalmente introducida
    c_tot = (EPSILON_0 * area) / (d - t)
    factor_c = d / (d - t)

    # Capacidad con penetración x
    c_x = (EPSILON_0 * lado / d) * (lado + (t / (d - t)) * x_pen)
    fuerza_x = 0.5 * (v0**2) * (EPSILON_0 * lado * t) / (d * (d - t))

    if modo not in ("desconnectat", "desconectado", "aillat", "connectat", "connectado", "conectado", "bateria"):
        raise error("BAD_INPUT", f"mode «{modo}» no soportado (desconnectat, connectat)")
    if modo in ("desconnectat", "desconectado", "aillat"):
        # Q = Q0 constante
        q_final = q0
        v_final = q0 / c_tot
        u_inicial = 0.5 * q0 * v0
        u_final = 0.5 * (q0**2) / c_tot
        delta_u = u_final - u_inicial
        # Camino 2: delta_u = - 1/2 Q0 V0 (t/d)
        delta_u_camino2 = -0.5 * q0 * v0 * (t / d)
        sello = Seal(VERIFIED if iguales(delta_u, delta_u_camino2) else DISCREPANT, "placa.conductora.aillat", f"U_fin={u_final:.4e}")
    elif modo in ("connectat", "connectado", "conectado", "bateria"):
        # V = V0 constante
        v_final = v0
        q_final = c_tot * v0
        u_inicial = 0.5 * c0 * v0**2
        u_final = 0.5 * c_tot * v0**2
        delta_u = u_final - u_inicial
        w_font = (q_final - q0) * v0
        w_mec = w_font - delta_u
        sello = Seal(VERIFIED if iguales(w_mec, delta_u) else DISCREPANT, "placa.conductora.connectat", f"U_fin={u_final:.4e}")

    traza.add(
        kind="metodo",
        rule="condensador.placa_conductora.intermitja",
        latex=LF.sistema(
            LF.ec("C_{0}", r"\frac{«e0»·«L»^{2}}{«d»}", {"e0": _E0, "L": ("L", lado), "d": ("d", d)}, c0, "F"),
            LF.ec("C", r"\frac{«e0»·«L»^{2}}{«d» - «t»}", {"e0": _E0, "L": ("L", lado), "d": ("d", d), "t": ("t", t)}, c_tot, "F"),
            LF.ec("V", r"\frac{«Q0»}{«C»}", {"Q0": ("Q_{0}", q0), "C": ("C", c_tot)}, v_final, "V") if modo in ("desconnectat", "desconectado", "aillat")
            else LF.ec("Q", "«C»·«V0»", {"C": ("C", c_tot), "V0": ("V_{0}", v0)}, q_final, "C")),
        label=f"Placa conductora en condensador ({modo})",
        before=f"C0={c0:.3e} F, V0={v0} V, Q0={q0:.3e} C, t={t} m",
        after=f"C={c_tot:.3e} F (x{factor_c:.2f}), V_fin={v_final:.2f} V, Q_fin={q_final:.3e} C",
        why="Reducción del espesor efectivo de aire d' = d - t y aumento de capacidad.",
    )

    if modo in ("desconnectat", "desconectado", "aillat"):
        fuerza_x *= (q0 / c_x / v0) ** 2 if v0 != 0 else 0.0  # aislado: la tensión con penetración x es Q0/C(x)

    # Gráfica de C(x)
    xs_p: list[float] = []
    cs_p: list[float] = []
    for step in range(21):
        x_val = (lado / 20.0) * step
        c_val = (EPSILON_0 * lado / d) * (lado + (t / (d - t)) * x_val)
        xs_p.append(x_val)
        cs_p.append(c_val)

    grafica = Graph(
        series=(Serie(xs=tuple(xs_p), ys=tuple(cs_p), name="C(x)"),),
        x_label="x (m)",
        y_label="C (F)",
        description="Capacidad del condensador en función de la penetración de la placa metálica",
    )

    return {
        "valores": {
            "C0_F": c0,
            "C_total_F": c_tot,
            "factor_increment_C": factor_c,
            "C_penetracio_x_F": c_x,
            "V_final_V": v_final,
            "Q_final_C": q_final,
            "energia_final_J": u_final,
            "energia_inicial_J": u_inicial,
            "razon_energia_final_inicial": u_final / u_inicial if u_inicial else 0.0,
            "razon_carga_final_inicial": q_final / q0 if q0 else 0.0,
            "forca_atractiva_N": fuerza_x,
        },
        "unidades": {
            "C0_F": "F",
            "C_total_F": "F",
            "factor_increment_C": "-",
            "C_penetracio_x_F": "F",
            "V_final_V": "V",
            "Q_final_C": "C",
            "energia_final_J": "J",
            "energia_inicial_J": "J",
            "razon_energia_final_inicial": "-",
            "razon_carga_final_inicial": "-",
            "forca_atractiva_N": "N",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (
            ("espesor_de_placa_uniforme", "cumplida"),
            ("aproximacio_pla_infinit", "cumplida"),
        ),
    }


def conductor_bimetal_lic_coaxial_paral_lel(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Conductor bimetálico coaxial o en serie (Final 03/06/2022 P2, Parcial 15/04/2020 P4)."""
    modo = str(req(entrada, "mode")).lower()

    if modo == "paral_lel":
        # Final 2022 P2: Ni (núcleo) + Cu (recubrimiento), L=1m, Delta_V=10V
        l_cable = num(entrada, "L")
        r1 = num(entrada, "R1")  # 0.2 mm diametro -> 0.1 mm radio
        gruix = num(entrada, "gruix")
        r2 = r1 + gruix  # radio exterior
        sigma1 = num(entrada, "sigma1")  # Ni
        sigma2 = num(entrada, "sigma2")  # Cu
        delta_v = num(entrada, "Delta_V")

        if l_cable <= 0 or r1 <= 0 or gruix <= 0 or delta_v <= 0 or sigma1 <= 0 or sigma2 <= 0:
            raise error("BAD_INPUT", "Parámetros geométricos y tensión deben ser > 0")

        area1 = math.pi * r1**2
        area2 = math.pi * (r2**2 - r1**2)

        campo_e = delta_v / l_cable
        j1 = sigma1 * campo_e
        j2 = sigma2 * campo_e

        i1 = j1 * area1
        i2 = j2 * area2
        i_tot = i1 + i2

        r_eq = delta_v / i_tot
        r1_val = l_cable / (sigma1 * area1)
        r2_val = l_cable / (sigma2 * area2)
        r_eq_camino2 = (r1_val * r2_val) / (r1_val + r2_val)

        diferencia_r = abs(r_eq - r_eq_camino2)
        sello = Seal(VERIFIED if iguales(r_eq, r_eq_camino2) else DISCREPANT, "bimetal_lic.paral_lel", f"Req={r_eq:.4f}")

        traza.add(
            kind="metodo",
            rule="conduccio.bimetal_lic_paral_lel",
            latex=LF.sistema(
                LF.ec("E", r"\frac{«V»}{«L»}", {"V": (r"\Delta V", delta_v), "L": ("L", l_cable)}, campo_e, "V/m"),
                LF.ec("I_{1}", r"«s1»·«E»·\pi·«R1»^{2}", {"s1": (r"\sigma_{1}", sigma1), "E": ("E", campo_e), "R1": ("R_{1}", r1)}, i1, "A"),
                LF.ec("I_{2}", r"«s2»·«E»·\pi·\left(«R2»^{2} - «R1»^{2}\right)", {"s2": (r"\sigma_{2}", sigma2), "E": ("E", campo_e),
                      "R1": ("R_{1}", r1), "R2": ("R_{2}", r2)}, i2, "A"),
                LF.ec(r"R_{\mathrm{eq}}", r"\frac{«V»}{«I1» + «I2»}", {"V": (r"\Delta V", delta_v), "I1": ("I_{1}", i1), "I2": ("I_{2}", i2)},
                      r_eq, r"\Omega")),
            label="Conductor bimetálico en paralelo",
            before=f"L={l_cable} m, R1={r1*1e3:.2f} mm, R2={r2*1e3:.2f} mm, V={delta_v} V",
            after=f"I1={i1:.3f} A, I2={i2:.3f} A, Itot={i_tot:.3f} A, Req={r_eq:.4f} Ohm",
            why="Campo longitudinal común E = Delta_V / L, densidades j = sigma*E y suma de corrientes.",
        )

        return {
            "valores": {
                "camp_E_V_m": campo_e,
                "j1_A_m2": j1,
                "j2_A_m2": j2,
                "I1_A": i1,
                "I2_A": i2,
                "I_total_A": i_tot,
                "resistencia_total_Ohm": r_eq,
            },
            "unidades": {
                "camp_E_V_m": "V/m",
                "j1_A_m2": "A/m^2",
                "j2_A_m2": "A/m^2",
                "I1_A": "A",
                "I2_A": "A",
                "I_total_A": "A",
                "resistencia_total_Ohm": "Ohm",
            },
            "sello": sello,
            "hipotesis": (("regimen_estacionario", "cumplida"), ("campo_longitudinal_homogeneo", "cumplida")),
        }
    elif modo == "serie":
        # Parcial 2020 P4: dos barretes en serie con I=1A, R1=0.3mm, R2=0.2mm, L1=L2=2m, V(unión)=0
        l_tram = num(entrada, "l")
        r1 = num(entrada, "R1")
        r2 = num(entrada, "R2")
        sigma = num(entrada, "sigma")
        corrent = num(entrada, "I")

        if l_tram <= 0 or r1 <= 0 or r2 <= 0 or sigma <= 0:
            raise error("BAD_INPUT", "longitud, radios y conductividad deben ser > 0")
        a1 = math.pi * r1**2
        a2 = math.pi * r2**2
        j1 = corrent / a1
        j2 = corrent / a2
        e1 = j1 / sigma
        e2 = j2 / sigma

        v_extremo_izq = e1 * l_tram   # V > 0
        v_extremo_der = -e2 * l_tram  # V < 0
        delta_v_total = e1 * l_tram + e2 * l_tram

        # la potencia que entra es el calor que se hace en cada barra, σE² por su volumen
        sello = contraste("barretes.serie.seccio_variable", f"E1={e1:.3e}, E2={e2:.3e}", (corrent * delta_v_total, sigma * l_tram * (e1**2 * a1 + e2**2 * a2)), (v_extremo_izq - v_extremo_der, corrent * l_tram / sigma * (1.0 / a1 + 1.0 / a2)))
        traza.add(
            kind="metodo",
            rule="conduccio.serie_seccio_variable",
            latex=LF.sistema(
                LF.ec("E_{1}", r"\frac{«I»}{«s»·\pi·«R1»^{2}}", {"I": ("I", corrent), "s": (r"\sigma", sigma), "R1": ("R_{1}", r1)}, e1, "V/m"),
                LF.ec("E_{2}", r"\frac{«I»}{«s»·\pi·«R2»^{2}}", {"I": ("I", corrent), "s": (r"\sigma", sigma), "R2": ("R_{2}", r2)}, e2, "V/m"),
                LF.ec(r"\Delta V", r"\left(«E1» + «E2»\right)·«l»", {"E1": ("E_{1}", e1), "E2": ("E_{2}", e2), "l": ("l", l_tram)},
                      delta_v_total, "V")),
            label="Barritas conductoras en serie de distinta sección",
            before=f"I={corrent} A, R1={r1*1e3:.2f} mm, R2={r2*1e3:.2f} mm, l={l_tram} m",
            after=f"E1={e1:.4f} V/m, E2={e2:.4f} V/m, V_esq={v_extremo_izq:.4f} V, V_dreta={v_extremo_der:.4f} V",
            why="Continuidad de la corriente I = j*A y ley de Ohm local j = sigma*E.",
        )

        # Gráfica de perfil lineal por tramos de V(x) con unión en x=l a 0 V
        xs_s = [0.0, l_tram, 2.0 * l_tram]
        ys_s = [v_extremo_izq, 0.0, v_extremo_der]
        grafica = Graph(
            series=(Serie(xs=tuple(xs_s), ys=tuple(ys_s), name="V(x)"),),
            x_label="x (m)",
            y_label="V (V)",
            description="Perfil de potencial con dos pendientes correspondientes a -E1 y -E2",
        )

        return {
            "valores": {
                "j1_A_m2": j1,
                "j2_A_m2": j2,
                "E1_V_m": e1,
                "E2_V_m": e2,
                "V_extrem_esquerre_V": v_extremo_izq,
                "V_extrem_dret_V": v_extremo_der,
                "Delta_V_total_V": delta_v_total,
            },
            "unidades": {
                "j1_A_m2": "A/m^2",
                "j2_A_m2": "A/m^2",
                "E1_V_m": "V/m",
                "E2_V_m": "V/m",
                "V_extrem_esquerre_V": "V",
                "V_extrem_dret_V": "V",
                "Delta_V_total_V": "V",
            },
            "grafica": grafica,
            "sello": sello,
            "hipotesis": (("corriente_estacionaria_unidimensional", "cumplida"),),
        }
    raise error("BAD_INPUT", f"mode «{modo}» no soportado (paral_lel, serie)")


def cable_coaxial_energia_magnetica_densitat(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Energía magnética, densidad volumétrica y autoinducción en cable coaxial (Final 03/06/2022 P4)."""
    a = num(entrada, "a")
    b = num(entrada, "b")
    i_val = num(entrada, "I")
    l_val = num(entrada, "L")
    tipo_interior = str(req(entrada, "tipus_interior")).lower()
    if tipo_interior not in ("massis", "buit", "lamina_fina"):
        raise error("BAD_INPUT", f"tipus_interior no soportado: {tipo_interior!r} (massis, buit, lamina_fina)")

    if a <= 0 or b <= a or i_val <= 0 or l_val <= 0:
        raise error("BAD_INPUT", "a > 0, b > a, I > 0 y L > 0 requeridos")

    # Si conductor interior es macizo:
    # r < a: B = mu_0 * I * r / (2 * pi * a^2)
    # a < r < b: B = mu_0 * I / (2 * pi * r)
    # r > b: B = 0
    u_int_per_l = (MU_0 * i_val**2) / (16.0 * math.pi) if tipo_interior == "massis" else 0.0
    u_gap_per_l = (MU_0 * i_val**2) / (4.0 * math.pi) * math.log(b / a)
    u_tot_per_l = u_int_per_l + u_gap_per_l
    u_total = u_tot_per_l * l_val

    # Coeficiente de autoinducción L = 2 U / I^2
    autoinduccio_per_l = 2.0 * u_tot_per_l / (i_val**2)
    autoinduccio_total = autoinduccio_per_l * l_val

    # Camino 2 por integración de flujo magnético
    # Phi_ext = mu_0 * I / (2 * pi) * ln(b/a)
    # Phi_int = mu_0 * I / (8 * pi)
    l_camino2_per_l = (MU_0 / (2.0 * math.pi)) * ((0.25 if tipo_interior == "massis" else 0.0) + math.log(b / a))
    diferencia_l = abs(autoinduccio_per_l - l_camino2_per_l)

    sello = Seal(VERIFIED if iguales(autoinduccio_per_l, l_camino2_per_l) else DISCREPANT, "cable.coaxial.energia.autoinduccio", f"L'={autoinduccio_per_l:.4e} H/m")

    traza.add(
        kind="metodo",
        rule="magnetisme.coaxial.densitat_energia",
        latex=LF.sistema(
            LF.ec(r"\frac{U_{\mathrm{int}}}{L}", r"\frac{«mu»·«I»^{2}}{16\pi}", {"mu": _MU, "I": ("I", i_val)}, u_int_per_l, "J/m")
            if tipo_interior == "massis" else r"\text{interior hueco: } U_{\mathrm{int}} = 0",
            LF.ec(r"\frac{U_{\mathrm{gap}}}{L}", r"\frac{«mu»·«I»^{2}}{4\pi}·\ln\frac{«b»}{«a»}", {"mu": _MU, "I": ("I", i_val), "a": ("a", a),
                  "b": ("b", b)}, u_gap_per_l, "J/m"),
            LF.ec(r"\frac{L'}{l}", r"\frac{2·«u»}{«I»^{2}}", {"u": (r"\frac{U}{L}", u_tot_per_l), "I": ("I", i_val)}, autoinduccio_per_l, "H/m")),
        label="Densidad de energía magnética y autoinducción en cable coaxial",
        before=f"a={a} m, b={b} m, I={i_val} A, L={l_val} m, tipus={tipo_interior}",
        after=f"Um/L={u_tot_per_l:.4e} J/m, L'/l={autoinduccio_per_l:.4e} H/m",
        why="Integración volumétrica de B^2 / (2 mu_0) en el interior macizo y en el espacio entre conductores.",
    )

    # Gráfica de B(r)
    rs_c: list[float] = []
    bs_c: list[float] = []
    for step in range(1, 100):
        r_eval = (b * 1.5 / 100.0) * step
        rs_c.append(r_eval)
        if r_eval < a:
            b_val = (MU_0 * i_val * r_eval) / (2.0 * math.pi * a**2) if tipo_interior == "massis" else 0.0
        elif r_eval < b:
            b_val = (MU_0 * i_val) / (2.0 * math.pi * r_eval)
        else:
            b_val = 0.0
        bs_c.append(b_val)

    grafica = Graph(
        series=(Serie(xs=tuple(rs_c), ys=tuple(bs_c), name="B(r)"),),
        x_label="r (m)",
        y_label="B (T)",
        description="Perfil del campo magnético coaxial con retorno por la cubierta exterior",
    )

    return {
        "valores": {
            "energia_magnetica_interna_per_L_J_m": u_int_per_l,
            "energia_magnetica_gap_per_L_J_m": u_gap_per_l,
            "energia_magnetica_total_per_L_J_m": u_tot_per_l,
            "energia_magnetica_total_J": u_total,
            "autoinduccio_per_L_H_m": autoinduccio_per_l,
            "autoinduccio_total_H": autoinduccio_total,
        },
        "unidades": {
            "energia_magnetica_interna_per_L_J_m": "J/m",
            "energia_magnetica_gap_per_L_J_m": "J/m",
            "energia_magnetica_total_per_L_J_m": "J/m",
            "energia_magnetica_total_J": "J",
            "autoinduccio_per_L_H_m": "H/m",
            "autoinduccio_total_H": "H",
        },
        "grafica": grafica,
        "sello": sello,
        "hipotesis": (("corriente_estacionaria_uniforme", "cumplida"), ("linea_infinita_sin_efectos_extremos", "cumplida")),
    }


def cable_coaxial_poynting_dissipacio(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Tubo cilíndrico conductor exterior con flujo de Poynting y balance Joule (Final 29/05/2024 P3)."""
    a = num(entrada, "a")
    b = num(entrada, "b")
    sigma = num(entrada, "sigma")
    i_val = num(entrada, "I")
    l_val = num(entrada, "L")

    if a <= 0 or b <= a or sigma <= 0 or i_val <= 0 or l_val <= 0:
        raise error("BAD_INPUT", "a > 0, b > a, sigma > 0, I > 0 y L > 0 requeridos")

    area_tub = math.pi * (b**2 - a**2)
    j = i_val / area_tub
    e_long = j / sigma

    # Campos magnéticos en las fronteras
    b_a = (MU_0 * i_val) / (2.0 * math.pi * a)
    b_b = 0.0

    # Vector de Poynting S = (E x B) / mu_0
    # En r = a: S(a) apunta hacia dentro del metal (+r)
    s_a = (e_long * b_a) / MU_0
    s_b = 0.0

    # Potencia total que entra por la superficie interior r = a
    area_lateral_a = 2.0 * math.pi * a * l_val
    potencia_poynting = s_a * area_lateral_a

    # Pérdidas óhmicas de Joule P = I^2 * R
    r_tub = l_val / (sigma * area_tub)
    potencia_joule = i_val**2 * r_tub

    diferencia_p = abs(potencia_poynting - potencia_joule)
    sello = Seal(VERIFIED if iguales(potencia_poynting, potencia_joule) else DISCREPANT, "tub.coaxial.poynting.joule", f"P={potencia_poynting:.4e} W")

    traza.add(
        kind="metodo",
        rule="electromagnetisme.poynting.tub_conductor",
        latex=LF.sistema(
            LF.ec("E", r"\frac{«I»}{«s»·\pi·\left(«b»^{2} - «a»^{2}\right)}", {"I": ("I", i_val), "s": (r"\sigma", sigma), "a": ("a", a),
                  "b": ("b", b)}, e_long, "V/m"),
            LF.ec("B(a)", r"\frac{«mu»·«I»}{2\pi·«a»}", {"mu": _MU, "I": ("I", i_val), "a": ("a", a)}, b_a, "T"),
            LF.ec("S(a)", r"\frac{«E»·«B»}{«mu»}", {"E": ("E", e_long), "B": ("B(a)", b_a), "mu": _MU}, s_a, "W/m^{2}"),
            LF.ec("P", r"«S»·2\pi·«a»·«L»", {"S": ("S(a)", s_a), "a": ("a", a), "L": ("L", l_val)}, potencia_poynting, "W"),
            LF.ec("P_{J}", r"«I»^{2}·\frac{«L»}{«s»·\pi·\left(«b»^{2} - «a»^{2}\right)}", {"I": ("I", i_val), "L": ("L", l_val),
                  "s": (r"\sigma", sigma), "a": ("a", a), "b": ("b", b)}, potencia_joule, "W")),
        label="Flujo de Poynting y conservación de energía en conductor óhmico",
        before=f"a={a} m, b={b} m, sigma={sigma} S/m, I={i_val} A",
        after=f"S(a)={s_a:.4e} W/m^2, Pot_Poynting={potencia_poynting:.4e} W, Pot_Joule={potencia_joule:.4e} W",
        why="El flujo del vector de Poynting entrant per la superfície interior coincideix exactament amb la dissipació Joule I^2 R.",
    )

    return {
        "valores": {
            "densitat_corrent_j_A_m2": j,
            "camp_electric_E_V_m": e_long,
            "camp_magnetic_B_a_T": b_a,
            "camp_magnetic_B_b_T": b_b,
            "vector_poynting_S_a_W_m2": s_a,
            "resistencia_tub_Ohm": r_tub,
            "resistencia_Ohm": r_tub,
            "potencia_poynting_entrant_W": potencia_poynting,
            "potencia_joule_dissipada_W": potencia_joule,
        },
        "unidades": {
            "densitat_corrent_j_A_m2": "A/m^2",
            "camp_electric_E_V_m": "V/m",
            "camp_magnetic_B_a_T": "T",
            "camp_magnetic_B_b_T": "T",
            "vector_poynting_S_a_W_m2": "W/m^2",
            "resistencia_tub_Ohm": "Ohm",
            "resistencia_Ohm": "Ohm",
            "potencia_poynting_entrant_W": "W",
            "potencia_joule_dissipada_W": "W",
        },
        "sello": sello,
        "hipotesis": (
            ("teorema_poynting_conservacio_estricta", "cumplida"),
            ("tub_conductor_homogeni", "cumplida"),
        ),
    }


def cilindre_corrent_azimutal_faraday_poynting(entrada: dict[str, Any], traza: Trace) -> dict[str, Any]:
    """Cilindro con corriente azimutal variable, inducción de Faraday y Poynting (Final 13/06/2023 P3)."""
    r_val = num(entrada, "R")
    l_val = num(entrada, "L")
    a_coef = num(entrada, "a")  # js(t) = a * t en A/(m s)
    t_val = num(entrada, "t")

    if r_val <= 0 or l_val <= 0 or a_coef <= 0 or t_val <= 0:
        raise error("BAD_INPUT", "R > 0, L > 0, a > 0 y t > 0 requeridos")

    # Campo magnético por Ampère en el interior
    # js = a * t => B = mu_0 * a * t hacia +x
    b_in = MU_0 * a_coef * t_val

    # Campo eléctrico por Faraday-Lenz en la superficie r = R
    # E(R) = - (mu_0 * a * R) / 2 hacia phi_hat
    e_r = (MU_0 * a_coef * r_val) / 2.0

    # Vector de Poynting S = (E x B) / mu_0 en r = R
    # S(R) = - (mu_0 * a^2 * R * t) / 2 radial hacia dentro (-r_hat)
    s_r = 0.5 * MU_0 * (a_coef**2) * r_val * t_val

    # Flujo de Poynting hacia el interior a través de la superficie cilíndrica 2 * pi * R * L
    area_lat = 2.0 * math.pi * r_val * l_val
    potencia_poynting_in = s_r * area_lat

    # Tasa de aumento de energía magnética acumulada dU_m/dt
    # U_m(t) = 0.5 * mu_0 * (a*t)^2 * (pi * R^2 * L) => dU_m/dt = pi * mu_0 * a^2 * R^2 * L * t
    derivada_energia_magnetica = math.pi * MU_0 * (a_coef**2) * (r_val**2) * l_val * t_val

    diferencia_p = abs(potencia_poynting_in - derivada_energia_magnetica)
    sello = Seal(VERIFIED if iguales(potencia_poynting_in, derivada_energia_magnetica) else DISCREPANT, "azimutal.faraday.poynting.balanc", f"dUm/dt={derivada_energia_magnetica:.4e}")

    traza.add(
        kind="metodo",
        rule="electromagnetisme.faraday_poynting_cilindre",
        latex=LF.sistema(
            LF.ec("B", "«mu»·«a»·«t»", {"mu": _MU, "a": ("a", a_coef), "t": ("t", t_val)}, b_in, "T"),
            LF.ec("E(R)", r"\frac{«mu»·«a»·«R»}{2}", {"mu": _MU, "a": ("a", a_coef), "R": ("R", r_val)}, e_r, "V/m"),
            LF.ec("S(R)", r"\frac{1}{2}·«mu»·«a»^{2}·«R»·«t»", {"mu": _MU, "a": ("a", a_coef), "R": ("R", r_val), "t": ("t", t_val)},
                  s_r, "W/m^{2}"),
            LF.ec("P", r"«S»·2\pi·«R»·«L»", {"S": ("S(R)", s_r), "R": ("R", r_val), "L": ("L", l_val)}, potencia_poynting_in, "W")),
        label="Inducción de Faraday y flujo de Poynting en cilindro azimutal",
        before=f"R={r_val} m, L={l_val} m, js(t)={a_coef}*t, t={t_val} s",
        after=f"B_in={b_in:.4e} T, E(R)={e_r:.4e} V/m, S(R)={s_r:.4e} W/m^2, Pot_in={potencia_poynting_in:.4e} W",
        why="El flujo de potencia entrante por el vector de Poynting alimenta exactamente el crecimiento de energía magnética dUm/dt.",
    )

    return {
        "valores": {
            "camp_magnetic_interior_B_T": b_in,
            "camp_electric_induit_E_R_V_m": e_r,
            "vector_poynting_S_R_W_m2": s_r,
            "potencia_entrant_Poynting_W": potencia_poynting_in,
            "taxa_energia_magnetica_dUm_dt_W": derivada_energia_magnetica,
        },
        "unidades": {
            "camp_magnetic_interior_B_T": "T",
            "camp_electric_induit_E_R_V_m": "V/m",
            "vector_poynting_S_R_W_m2": "W/m^2",
            "potencia_entrant_Poynting_W": "W",
            "taxa_energia_magnetica_dUm_dt_W": "W",
        },
        "sello": sello,
        "hipotesis": (("solenoide_ideal_sin_efectos_borde", "cumplida"), ("campo_exterior_nulo", "cumplida")),
    }

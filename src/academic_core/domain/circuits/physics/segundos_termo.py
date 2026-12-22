# SPDX-License-Identifier: MIT
"""Segundos caminos de termodinámica, calor y estadística."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, rk4, segundo

PI = math.pi
R_GAS = 8.31446261815324
KB = 1.380649e-23
NA = 6.02214076e23
SIGMA = 5.670374419e-8
H = 6.62607015e-34
CLUZ = 299792458.0


def _kelvin(e, clave):
    return float(e[clave]) + (0.0 if e["en_kelvin"] else 273.15)


@segundo("atmosfera_barometrica_distribucion", "equilibrio hidrostático dp = −ρg dz integrado")
def atmosfera(e, v):
    M, g, z, r0 = (float(e[k]) for k in ("M_mol", "g", "z", "rho_0"))
    T = _kelvin(e, "T")
    rho = rk4(lambda _z, y: [-M * g / (R_GAS * T) * y[0]], [r0], z, 400)[0]
    return {"densidad_altura_rho_z": rho, "temperatura_K": T, "fraccion_densidad": rho / r0,
            "altura_escala_H_m": z / math.log(r0 / rho)}


@segundo("distribucion_maxwell_boltzmann_velocidades", "momentos de la distribución integrados numéricamente", 1e-5)
def maxwell_v(e, v):
    T, M, vq = _kelvin(e, "T"), float(e["M_mol"]), float(e["v"])
    a = M / (2 * R_GAS * T)
    top = 12 / math.sqrt(a)
    g = lambda s: s * s * math.exp(-a * s * s)  # noqa: E731
    N = integral(g, 0.0, top, 2000)
    media = integral(lambda s: s * g(s), 0.0, top, 2000) / N
    cuad = integral(lambda s: s * s * g(s), 0.0, top, 2000) / N
    moda = raiz(lambda s: derivada(g, s, 1e-3 / math.sqrt(a)), 0.3 / math.sqrt(a), 2.0 / math.sqrt(a), 60)
    return {"rapidez_media_v_m_s": media, "rapidez_rms_m_s": math.sqrt(cuad), "rapidez_mas_probable_v_p_m_s": moda,
            "densidad_probabilidad_f_v": g(vq) / N, "energia_cinetica_molar_J_mol": 0.5 * M * cuad}


@segundo("niveles_poblacion_boltzmann", "ocupación que hace estacionaria la ecuación de balance detallado")
def niveles(e, v):
    g1, g2, dE, T, N1 = (float(e[k]) for k in ("g1", "g2", "delta_E_eV", "T", "N1"))
    T = T if e["en_kelvin"] else T + 273.15
    EJ = dE * 1.602176634e-19
    # dS/dN = k ln(g/N) por nivel: en equilibrio ΔS = ΔE/T
    lnr = raiz(lambda x: math.log(g2 / g1) - x - EJ / (KB * T), -800.0, 800.0)
    r = math.exp(lnr)
    return {"razon_poblaciones_N2_N1": r, "poblacion_superior_N2": N1 * r, "poblacion_total": N1 * (1 + r),
            "delta_E_J": EJ}


@segundo("entropia_boltzmann", "∫p dV/T en la isoterma reversible")
def entropia(e, v):
    if str(e["modo"]) != "expansion_volumen":
        raise ValueError("solo expansión")
    n, V1, V2 = float(e["n"]), float(e["V1"]), float(e["V2"])
    dS = integral(lambda V: n * R_GAS / V, V1, V2, 2000)
    return {"delta_S_J_K": dS, "delta_S_macro_J_K": dS, "numero_moleculas_N": n * NA,
            "ln_razon_microestados": dS / KB}


@segundo("equiparticion_energia_gas", "calor integrado y adiabática para obtener γ", 1e-5)
def equiparticion(e, v):
    f = {"monoatomico": 3, "diatomico": 5}[str(e["tipo"])]
    n, T = float(e["n"]), float(e["T"])
    cv = sum(0.5 * R_GAS for _ in range(f))
    U = integral(lambda _t: n * cv, 0.0, T)
    cp = derivada(lambda t: U / T * t + n * R_GAS * t, T, 1e-2) / n
    return {"cv_molar": cv, "cp_molar": cp, "coeficiente_adiabatico_gamma": cp / cv, "energia_interna_U_J": U,
            "energia_media_por_particula_J": U / (n * NA)}


@segundo("gas_ideal_estado", "moléculas contadas con la presión cinética p = N k T / V")
def gas(e, v):
    p, V, T = float(e["p"]), float(e["V"]), float(e["T"])
    N = raiz(lambda x: x * KB * T / V - p, 0.0, 1e30)
    return {"numero_moleculas_N": N, "moles_n": N / NA, "volumen_litros": V * 1000,
            "presion_atm": p / 101325, "temperatura_C": T - 273.15}


@segundo("oscilaciones_piston_gas", "rigidez como derivada de la fuerza del gas y oscilación integrada", 1e-5)
def piston(e, v):
    g, h, A, m, gam = (float(e[k]) for k in ("g", "h", "A", "m", "gamma"))
    p0 = m * g / A
    salida = {"presion_equilibrio_Pa": p0}
    for nombre, n in (("isoterma", 1.0), ("adiabatica", gam)):
        F = lambda x, n=n: p0 * (h / (h + x)) ** n * A - m * g  # noqa: E731
        k = -derivada(F, 0.0, h * 1e-3)
        w = math.sqrt(k / m)
        salida[f"frecuencia_angular_{nombre}_rad_s"] = w
        salida[f"frecuencia_lineal_{nombre}_Hz"] = w / (2 * PI)
    salida["periodo_isotermo_s"] = 2 * PI / salida["frecuencia_angular_isoterma_rad_s"]
    salida["periodo_adiabatico_s"] = 2 * PI / salida["frecuencia_angular_adiabatica_rad_s"]
    return salida


@segundo("proceso_termodinamico", "trabajo como área bajo la isoterma y primer principio", 1e-6)
def proceso(e, v):
    if str(e["proceso"]) != "isotermo":
        raise ValueError("solo isotermo")
    n, p1, V1, V2 = (float(e[k]) for k in ("n", "p1", "V1", "V2"))
    p = lambda V: p1 * V1 / V  # noqa: E731
    W = integral(p, V1, V2, 2000)
    return {"p2_Pa": p(V2), "T1_K": p1 * V1 / (n * R_GAS), "trabajo_realizado_por_gas_J": W,
            "trabajo_W_IUPAC_J": -W, "calor_Q_J": W, "variacion_entropia_gas_Delta_S_J_K": W / (p1 * V1 / (n * R_GAS))}


@segundo("conduccion_cilindrica_transitorio", "resistencia como suma de capas cilíndricas y enfriamiento integrado", 1e-5)
def cilindro(e, v):
    rho, cp, R1, R2, L, k, Ti, Te = (float(e[x]) for x in (
        "densidad_fluido", "calor_especifico_fluido", "R1", "R2", "L", "conductividad", "T_inicial", "T_exterior"))
    R = integral(lambda r: 1 / (k * 2 * PI * r * L), R1, R2)
    m = rho * L * integral(lambda r: 2 * PI * r, 0.0, R1)
    C = m * cp
    tau = R * C
    T1 = rk4(lambda _t, y: [(Te - y[0]) / (R * C)], [Ti], tau, 400)[0]
    medido = -tau / math.log((Te - T1) / (Te - Ti))
    return {"resistencia_termica": R, "masa_fluido_kg": m, "capacidad_calorifica_fluido": C,
            "constante_tiempo_tau_s": medido, "corriente_termica_inicial_W": abs(Te - Ti) / R}


@segundo("conduccion_termica_fourier", "temperatura interior buscada hasta que el flujo es continuo")
def fourier(e, v):
    S, dT, L, k = (float(e[x]) for x in ("S", "delta_T", "espesor", "conductividad"))
    q = lambda a, b: k * S * (a - b) / (L / 2)  # noqa: E731
    Tm = raiz(lambda t: q(dT, t) - q(t, 0.0), -abs(dT), 2 * abs(dT))
    I = q(dT, Tm)
    return {"corriente_termica_I_W": I, "resistencia_termica_total": dT / I, "conductancia_termica_total": I / dT,
            "flujo_por_unidad_area": I / S}


@segundo("conveccion_termica", "calor acumulado en un segundo sumado por elementos de área")
def conveccion(e, v):
    h, S, TH, T0 = (float(e[x]) for x in ("h", "S", "T_H", "T_0"))
    P = integral(lambda _a: h * (TH - T0), 0.0, S)
    return {"potencia_convectiva_W": P, "resistencia_convectiva": (TH - T0) / P, "salto_termico": TH - T0}


@segundo("equilibrio_termico_contacto", "intercambio de calor integrado hasta igualar temperaturas", 1e-6)
def contacto(e, v):
    CA, CB = float(e["C_A"]), float(e["C_B"])
    TA, TB = _kelvin(e, "T_A"), _kelvin(e, "T_B")
    Tf = raiz(lambda t: integral(lambda _x: CA, TA, t, 2) + integral(lambda _x: CB, TB, t, 2), min(TA, TB), max(TA, TB))
    dS = integral(lambda t: CA / t, TA, Tf, 2000) + integral(lambda t: CB / t, TB, Tf, 2000)
    return {"temperatura_equilibrio_K": Tf, "temperatura_equilibrio_C": Tf - 273.15,
            "calores_transferidos_J.A": CA * (Tf - TA), "calores_transferidos_J.B": CB * (Tf - TB),
            "variacion_entropia_universo": dS, "capacidad_calorifica_total": CA + CB}


def _planck_l(lam, T):
    x = H * CLUZ / (lam * KB * T)
    return 2 * H * CLUZ ** 2 / lam ** 5 / math.expm1(x)


@segundo("ley_desplazamiento_wien", "máximos de la ley de Planck buscados numéricamente", 1e-5)
def wien(e, v):
    T = float(e["T"])
    lam0 = 2.9e-3 / T
    lm = raiz(lambda x: derivada(lambda y: _planck_l(y, T), x, x * 1e-4), 0.5 * lam0, 1.6 * lam0, 60)
    nu = lambda f: f ** 3 / math.expm1(H * f / (KB * T))  # noqa: E731
    f0 = 2.8 * KB * T / H
    fm = raiz(lambda x: derivada(nu, x, x * 1e-4), 0.5 * f0, 1.6 * f0, 60)
    return {"lambda_max_metros": lm, "frecuencia_pico_Hz": fm, "frecuencia_en_lambda_max_Hz": CLUZ / lm}


@segundo("radiacion_stefan_boltzmann", "ley de Planck integrada en longitud de onda y ángulo", 1e-5)
def stefan(e, v):
    TH, TC = _kelvin(e, "T_H"), _kelvin(e, "T_C")
    r, l, em = float(e["r"]), float(e["l"]), float(e["emisividad"])
    A = integral(lambda _z: 2 * PI * r, 0.0, l) + 2 * integral(lambda s: 2 * PI * s, 0.0, r)  # lateral y tapas

    def M(T):  # λ = lam_p·u/(1−u)
        lp = 2.9e-3 / T
        f = lambda u: _planck_l(lp * u / (1 - u), T) * lp / (1 - u) ** 2 if 0.01 < u < 0.999 else 0.0  # noqa: E731
        return PI * integral(f, 0.0, 0.999999, 4000)

    return {"area_superficie_A": A, "potencia_emitida_W": em * A * M(TH), "potencia_absorbida_W": em * A * M(TC),
            "potencia_neta_radiada_W": em * A * (M(TH) - M(TC)), "temperatura_caliente_K": TH,
            "temperatura_fria_K": TC}


@segundo("calculadora_termodinamica_processos_cicles_general", "calores de las isotermas como área bajo p(V)")
def carnot_general(e, v):
    if str(e["tipo"]) != "ciclo_carnot":
        raise ValueError("solo Carnot")
    TH, TC, V1, V2, n = (float(e[x]) for x in ("temperatura_alta_TH_K", "temperatura_baja_TC_K", "volumen_V1_m3",
                                               "volumen_V2_m3", "moles_n"))
    gam = {"monoatomico": 5 / 3, "diatomico": 7 / 5}[str(e["tipo_gas"])]
    f = (TH / TC) ** (1 / (gam - 1))
    Qh = integral(lambda V: n * R_GAS * TH / V, V1, V2, 2000)
    Qc = integral(lambda V: n * R_GAS * TC / V, V1 * f, V2 * f, 2000)
    return {"calor_absorbido_Qin_J": Qh, "calor_cedido_Qout_J": Qc, "trabajo_neto_W_J": Qh - Qc,
            "rendimiento_termico": 1 - Qc / Qh}


@segundo("ciclos_termicos_avanzados", "estados del ciclo hallados con la entropía constante", 1e-6)
def diesel(e, v):
    if str(e["modo"]) != "diesel":
        raise ValueError("solo Diesel")
    T1, r, rc, g, R = (float(e[x]) for x in ("T1_K", "relacion_compresion", "relacion_corte", "gamma", "R_J_kgK"))
    cv_, cp = R / (g - 1), g * R / (g - 1)
    s = lambda T, vol: cv_ * math.log(T) + R * math.log(vol)  # noqa: E731
    v1, v2 = 1.0, 1.0 / r
    T2 = raiz(lambda T: s(T, v2) - s(T1, v1), T1, T1 * 100)
    v3, T3 = v2 * rc, T2 * rc
    T4 = raiz(lambda T: s(T, v1) - s(T3, v3), 1.0, T3)
    qin, qout = integral(lambda _t: cp, T2, T3), integral(lambda _t: cv_, T1, T4)
    return {"T2_K": T2, "T3_K": T3, "T4_K": T4, "q_in_J_kg": qin, "q_out_J_kg": qout,
            "trabajo_neto_J_kg": qin - qout, "rendimiento": 1 - qout / qin}


@segundo("intercambiador_calor_ntu", "perfiles de temperatura integrados a lo largo del intercambiador", 1e-6)
def intercambiador(e, v):
    if str(e["tipo_flujo"]) != "contracorriente":
        raise ValueError("solo contracorriente")
    mh, ch, mc, cc, UA, Thi, Tci = (float(e[x]) for x in (
        "m_caliente_kg_s", "cp_caliente_J_kgK", "m_frio_kg_s", "cp_frio_J_kgK", "UA_WK", "T_caliente_in_K",
        "T_frio_in_K"))
    Ch, Cc = mh * ch, mc * cc
    f = lambda _x, y: [-UA * (y[0] - y[1]) / Ch, -UA * (y[0] - y[1]) / Cc]  # noqa: E731
    pasos = max(200, int(100 * UA / min(Ch, Cc)))
    if UA > 10 * min(Ch, Cc):
        raise ValueError("NTU demasiado grande para integrar los perfiles")
    Tco = raiz(lambda t: rk4(f, [Thi, t], 1.0, pasos)[1] - Tci, Tci, Thi, 60)
    Tho = rk4(f, [Thi, Tco], 1.0, pasos)[0]
    Q = Ch * (Thi - Tho)
    return {"T_caliente_out_K": Tho, "T_frio_out_K": Tco, "Q_W": Q,
            "efectividad": Q / (min(Ch, Cc) * (Thi - Tci))}


@segundo("exergia_flujo_gas_ideal", "trabajo máximo como ∫(1 − T0/T)δq por un camino reversible")
def exergia(e, v):
    T, p, T0, p0, cp, R, m = (float(e[x]) for x in ("T_K", "p_Pa", "T0_K", "p0_Pa", "cp_J_kgK", "R_J_kgK", "m_kg"))
    ex = integral(lambda t: cp * (1 - T0 / t), T0, T, 2000) + T0 * integral(lambda q: R / q, p0, p, 2000)
    ds = integral(lambda t: cp / t, T0, T, 2000) - integral(lambda q: R / q, p0, p, 2000)
    dh = integral(lambda _t: cp, T0, T)
    return {"exergia_especifica_J_kg": ex, "exergia_total_J": m * ex, "variacion_entropia_especifica_J_kgK": ds,
            "variacion_entalpia_especifica_J_kg": dh}


#: IAPWS-IF97, región 4 (línea de saturación)
_N4 = (0.11670521452767e4, -0.72421316703206e6, -0.17073846940092e2, 0.12020824702470e5,
       -0.32325550322333e7, 0.14915108613530e2, -0.48232657361591e4, 0.40511340542057e6,
       -0.23855557567849, 0.65017534844798e3)


def _psat_if97(T: float) -> float:
    n = _N4
    th = T + n[8] / (T - n[9])
    A = th * th + n[0] * th + n[1]
    B = n[2] * th * th + n[3] * th + n[4]
    C = n[5] * th * th + n[6] * th + n[7]
    return (2 * C / (-B + math.sqrt(B * B - 4 * A * C))) ** 4


@segundo("propiedades_saturacion_agua", "presión de IAPWS-IF97 y Clapeyron con los volúmenes", 2e-3)
def saturacion(e, v):
    if v["interpolado"]:
        raise ValueError("entre puntos de la tabla la interpolación lineal no admite esta prueba")
    T = float(e["T_C"]) + 273.15
    hfg = T * derivada(_psat_if97, T, 0.1) * 1000.0 * (v["volumen_vapor_m3_kg"] - v["volumen_liquido_m3_kg"])
    return {"presion_MPa": _psat_if97(T), "entalpia_vaporizacion_kJ_kg": hfg,
            "entropia_vaporizacion_kJ_kgK": hfg / T}


@segundo("superconductor_criticos", "curvas empíricas recuperadas de su ecuación implícita")
def superconductor(e, v):
    Tc, T, B0, l0, B = (float(e[x]) for x in ("Tc_K", "T_K", "Bc0_T", "lambda0_nm", "B_aplicado_T"))
    t = T / Tc
    Bc = raiz(lambda b: b / B0 + t * t - 1.0, 0.0, B0)
    lam = raiz(lambda x: (l0 / x) ** 2 + t ** 4 - 1.0, l0, l0 * 1e3)
    return {"Bc_T": Bc, "lambda_L_T_nm": lam}


@segundo("cambio_fase_energia", "calor y entropía acumulados grado a grado (∫dQ y ∫dQ/T)")
def cambio_fase(e, v):
    m, cl, ti, tf, L, cv, tn = (float(e[k]) for k in (
        "m_kg", "cp_liquido_J_kgK", "T_inicial_K", "T_fusion_K", "calor_latente_J_kg", "cp_vapor_J_kgK",
        "T_final_K"))
    Q = integral(lambda _t: m * cl, ti, tf) + m * L + integral(lambda _t: m * cv, tf, tn)
    salida = {"Q_total_J": Q}
    if ti > 0:
        S = integral(lambda t: m * cl / t, ti, tf) + m * L / tf + integral(lambda t: m * cv / t, tf, tn)
        salida["delta_S_J_K"] = S
        if "T_foco_K" in e:
            salida["delta_S_universo_J_K"] = S - Q / float(e["T_foco_K"])
    return salida

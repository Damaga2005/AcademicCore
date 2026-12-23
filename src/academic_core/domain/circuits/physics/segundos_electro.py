# SPDX-License-Identifier: MIT
"""Segundos caminos de electrostática, corriente continua, magnetismo e inducción."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, rk4, segundo

PI = math.pi
MU0 = 1.25663706212e-6
EPS0 = 8.8541878128e-12
E_CARGA = 1.602176634e-19
KE = 1 / (4 * PI * EPS0)


def _orbita(q, m, B, v, t):
    """Lorentz integrado: estado [x, y, vx, vy] con B según z."""
    return rk4(lambda _s, y: [y[2], y[3], q * B * y[3] / m, -q * B * y[2] / m], [0.0, 0.0, v, 0.0], t, 400)


def _periodo(q, m, B, v):
    T0 = 2 * PI * m / (abs(q) * B)
    # vuelve a vy = 0 tras una vuelta completa
    return raiz(lambda t: _orbita(q, m, B, v, t)[3], 0.75 * T0, 1.25 * T0, 40)


@segundo("ciclotro_energia_i_frequencia", "integración de la órbita de Lorentz", 1e-6)
def ciclotron(e, v):
    m, q, B, R, dV = (float(e[k]) for k in ("m", "q", "B", "R", "Delta_V_gap"))
    vmax = raiz(lambda u: m * u / (abs(q) * B) - R, 0.0, 3e8)
    T = _periodo(q, m, B, vmax)
    K = integral(lambda u: m * u, 0.0, vmax, 4)
    return {"periode_s": T, "frequencia_Hz": 1 / T, "v_max_m_s": vmax, "K_max_J": K,
            "n_voltes_requerides": K / (2 * abs(q) * dV)}


@segundo("moviment_carrega_camp_magnetic", "integración de la órbita de Lorentz", 1e-6)
def carga_en_B(e, v):
    m, q, B, u, th = (float(e[k]) for k in ("m", "q", "B", "v", "theta_deg"))
    perp, par = u * math.sin(math.radians(th)), u * math.cos(math.radians(th))
    T = _periodo(q, m, B, perp)
    medio = _orbita(q, m, B, perp, T / 2)
    return {"periode_s": T, "frequencia_Hz": 1 / T, "radi_orbita_m": math.hypot(medio[0], medio[1]) / 2,
            "pas_helix_m": par * T, "energia_cinetica_J": integral(lambda s: m * s, 0.0, u, 4)}


@segundo("espectrometre_masses_separacio_isotops", "aceleración por trabajo y semicírculo integrado", 1e-6)
def espectrometro(e, v):
    V, B, q, m1, m2 = (float(e[k]) for k in ("Delta_V", "B", "q", "m1", "m2"))
    radios = []
    for m in (m1, m2):
        u = raiz(lambda s: 0.5 * m * s * s - abs(q) * abs(V), 0.0, 3e8)
        medio = _orbita(abs(q), m, B, u, _periodo(q, m, B, u) / 2)
        radios.append(math.hypot(medio[0], medio[1]) / 2)
    return {"r1_m": radios[0], "r2_m": radios[1], "separacio_radis_m": abs(radios[1] - radios[0]),
            "separacio_impacte_detector_mm": 2000 * abs(radios[1] - radios[0])}


@segundo("experiment_thomson_relacio_qm", "trayectoria integrada en las placas y deriva recta", 1e-6)
def thomson(e, v):
    E, B, x1, x2, q, m = (float(e[k]) for k in ("E", "B", "x1", "x2", "q", "m"))
    v0 = raiz(lambda u: abs(q) * u * B - abs(q) * E, 1.0, 3e8)
    y, vy = rk4(lambda _t, s: [s[1], abs(q) * E / m], [0.0, 0.0], x1 / v0, 100)
    y2 = vy * (x2 / v0)
    return {"v0_m_s": v0, "delta_y1_mm": 1000 * y, "delta_y2_mm": 1000 * y2, "delta_y_total_m": y + y2}


@segundo("moment_dipolar_magnetic_i_efecte_hall", "par como suma de fuerzas sobre los elementos de la espira", 1e-6)
def dipolo(e, v):
    if str(e["mode"]) != "dipol_espira":
        raise ValueError("solo la espira")
    N, I, a, B, th = (float(e[k]) for k in ("N", "I", "radi", "B", "theta_deg"))

    def par(angulo):
        bx, bz = B * math.sin(angulo), B * math.cos(angulo)

        def dtau(f):  # componente y de r × (I dl × B)
            x, y = a * math.cos(f), a * math.sin(f)
            dl = (-a * math.sin(f), a * math.cos(f), 0.0)
            F = (I * (dl[1] * bz), I * (dl[2] * bx - dl[0] * bz), I * (-dl[1] * bx))
            return 0.0 * y - x * F[2]

        return N * integral(dtau, 0.0, 2 * PI, 200)

    t = math.radians(th)
    tau = abs(par(t))
    U = -integral(lambda s: -abs(par(s)), PI / 2, t)
    mu = tau / (B * math.sin(t))
    return {"parell_torsio_tau_N_m": tau, "moment_dipolar_mu_A_m2": mu, "energia_potencial_U_J": U}


@segundo("selector_velocitats_wien", "integración de la trayectoria en campos cruzados")
def wien(e, v):
    E, B, q, u = (float(e[k]) for k in ("E", "B", "q", "v_particula"))
    vs = raiz(lambda s: q * E - q * s * B, 0.0, 3e8)
    return {"velocitat_selector_m_s": vs, "desviacio_detectada": abs(u - vs) > 1e-3 * vs}


@segundo("capacitat_geometries_fonamentals", "campo de la carga unidad e integración de la diferencia de potencial")
def capacidad(e, v):
    if str(e["tipo"]) != "plaques_paraleles":
        raise ValueError("solo placas")
    A, d = float(e["area"]), float(e["d"])
    V = integral(lambda _x: (1.0 / A) / EPS0, 0.0, d)
    return {"capacidad_F": 1.0 / V, "capacidad_pF": 1e12 / V, "capacidad_nF": 1e9 / V}


@segundo("condensador_amb_dielectric_polaritzacio", "carga conservada y energía integrada al cargar")
def dielectrico(e, v):
    if str(e["regimen"]) != "bateria_desconnectada":
        raise ValueError("solo batería desconectada")
    C0, V0, k = float(e["C0_pF"]) * 1e-12, float(e["V0"]), float(e["kappa"])
    Q = C0 * V0
    Cf = k * C0
    Vf = raiz(lambda s: Cf * s - Q, 0.0, 10 * V0 + 1)
    U = lambda C: integral(lambda q: q / C, 0.0, Q, 4)  # noqa: E731
    return {"capacidad_final_pF": Cf * 1e12, "voltaje_final_V": Vf, "carga_final_nC": Q * 1e9,
            "energia_inicial_nJ": U(C0) * 1e9, "energia_final_nJ": U(Cf) * 1e9,
            "variacion_energia_nJ": (U(Cf) - U(C0)) * 1e9}


@segundo("energia_densitat_i_forca_condensador", "energía como integral de la densidad del campo")
def energia_c(e, v):
    if str(e["regimen"]) != "desconnectat":
        raise ValueError("solo desconectado")
    A, d0, V0, df = (float(e[k]) for k in ("area", "d0", "v0", "d_final"))
    Q = integral(lambda _x: EPS0 * A, 0.0, 1.0) * V0 / d0
    E = Q / (EPS0 * A)
    U = lambda d: integral(lambda _z: 0.5 * EPS0 * E * E * A, 0.0, d)  # noqa: E731
    return {"carga_C": Q, "capacidad_inicial_F": Q / V0, "capacidad_final_F": Q / (E * df),
            "energia_inicial_J": U(d0), "campo_electrico_V_m": E}


@segundo("indicador_capacitiu_combustible", "dos condensadores en paralelo y búsqueda del nivel")
def combustible(e, v):
    k, Cm, Ch = float(e["kappa"]), float(e["C_medida_pF"]), float(e["C_mitad_pF"])
    C0 = raiz(lambda c: 0.5 * c + 0.5 * k * c - Ch, 0.0, 10 * Ch)
    x = raiz(lambda f: (1 - f) * C0 + f * k * C0 - Cm, 0.0, 1.0)  # fuera de [0, 1] no aplica
    return {"capacidad_vacio_C0_pF": C0, "fraccion_combustible_h_H": x, "porcentaje_combustible": 100 * x}


@segundo("adaptacio_galvanometre_amperimetre_voltimetre", "leyes de Kirchhoff resueltas para la resistencia añadida")
def galvanometro(e, v):
    Rg, Ifs, tope = float(e["Rg"]), float(e["Ifs"]), float(e["escala_max"])
    if str(e["tipus"]) != "amperimetre":
        raise ValueError("solo amperímetro")
    Rs = raiz(lambda r: Ifs * Rg - (tope - Ifs) * r, 0.0, Rg * 1e6)
    Vfs = Ifs * Rg
    return {"R_shunt_Ohm": Rs, "R_amperimetre_total_Ohm": Vfs / tope, "caiguda_tensio_fons_escala_V": Vfs}


@segundo("associacio_resistencies_xarxes", "análisis nodal de la red")
def resistencias(e, v):
    if str(e["mode"]) != "paral_lel":
        raise ValueError("solo paralelo")
    R, V = [float(x) for x in e["resistencies"]], float(e["V"])
    I = [raiz(lambda i, r=r: i * r - V, 0.0, V / r * 10 + 1) for r in R]
    return {"corrents_branques_A": I, "corrent_total_A": sum(I), "Req_Ohm": V / sum(I),
            "potencies_W": [V * i for i in I], "potencia_total_W": sum(V * i for i in I)}


@segundo("balanc_potencia_fem_bateria", "ley de mallas y balance de energía en el tiempo")
def bateria(e, v):
    fem, r, R, Ah = (float(e[k]) for k in ("fem", "r_int", "R_carrega", "capacitat_Ah"))
    I = raiz(lambda i: fem - i * r - i * R, 0.0, fem / min(r + R, 1.0) * 10 + 1)
    t = integral(lambda _q: 1.0 / I, 0.0, Ah * 3600.0, 4)
    return {"corrent_A": I, "voltatge_borns_V": I * R, "potencia_carrega_W": I * I * R,
            "potencia_interna_W": I * I * r, "potencia_quimica_W": I * I * (r + R),
            "rendiment_percentatge": 100 * R / (R + r), "autonomia_hores": t / 3600.0,
            "carrega_maxima_C": I * t, "energia_emmagatzemada_J": fem * I * t}


@segundo("resistencia_geometria_temperatura", "suma de tramos en serie con la resistividad integrada en T")
def hilo(e, v):
    if "R0_Ohm" in e:
        R0, al, T, T0 = (float(e[k]) for k in ("R0_Ohm", "alpha", "T", "T0"))
        return {"resistencia_Ohm": R0 + integral(lambda _t: R0 * al, T0, T)}
    if str(e["geometria"]) != "fil_longitudinal":
        raise ValueError("solo hilo")
    L, r0, I = (float(e[k]) for k in ("L", "rho0", "I"))
    al, T, T0 = (float(e[k]) if k in e else 0.0 for k in ("alpha", "T", "T0"))
    A = float(e["area"]) if "area" in e else integral(lambda r: 2 * PI * r, 0.0, float(e["diametro_m"]) / 2)
    rho = r0 + integral(lambda _t: r0 * al, T0, T)
    R = integral(lambda _x: rho / A, 0.0, L)
    return {"resistivitat_Ohm_m": rho, "resistencia_Ohm": R, "conductivitat_S_m": 1 / rho,
            "caiguda_potencial_V": I * R, "camp_electric_V_m": I * R / L, "potencia_dissipada_W": I * I * R}


@segundo("velocitat_deriva_densitat_corrent", "tiempo que tarda en cruzar la sección la carga móvil de un tramo")
def deriva(e, v):
    q, I, a, n, L = (float(e[k]) for k in ("q", "I", "radi", "n", "L"))
    A = integral(lambda r: 2 * PI * r, 0.0, a)
    Qm = n * abs(q) * A  # carga móvil por metro
    t = Qm * L / I
    return {"vd_m_s": L / t, "densitat_corrent_J_A_m2": I / A, "carrega_per_metre_C_m": Qm, "temps_transit_s": t}


@segundo("calculadora_electromagnetisme_canonico_pau", "aceleración por trabajo y órbita integrada")
def pau(e, v):
    if str(e["modo"]) != "particula_en_campos":
        raise ValueError("solo la partícula")
    q, m, V, B = (float(e[k]) for k in ("q_C", "m_kg", "delta_V_acelerador_V", "B_T"))
    u = raiz(lambda s: 0.5 * m * s * s - q * V, 0.0, 3e8)
    T = _periodo(q, m, B, u)
    medio = _orbita(q, m, B, u, T / 2)
    return {"velocidad_m_s": u, "energia_cinetica_J": q * V, "fuerza_lorentz_N": abs(q) * u * B,
            "radio_curvatura_R_m": math.hypot(medio[0], medio[1]) / 2, "periodo_ciclotron_s": T}


@segundo("equilibri_conductors_esferics_connectats", "reparto que iguala los potenciales integrados desde lejos")
def esferas(e, v):
    R1, R2, Q = float(e["R1"]), float(e["R2"]), float(e["Q_total"])
    pot = lambda q, R: integral(lambda u: KE * q / R, 0.0, 1.0)  # noqa: E731  (E·dr con r = R/u)
    q1 = raiz(lambda x: pot(x, R1) - pot(Q - x, R2), min(0.0, Q), max(0.0, Q))
    return {"carga_esfera_1_C": q1, "carga_esfera_2_C": Q - q1, "potencial_comun_V": pot(q1, R1),
            "campo_superficial_1_V_m": KE * q1 / R1 ** 2, "campo_superficial_2_V_m": KE * (Q - q1) / R2 ** 2,
            "densidad_superficial_1_C_m2": q1 / (4 * PI * R1 ** 2),
            "densidad_superficial_2_C_m2": (Q - q1) / (4 * PI * R2 ** 2)}


@segundo("ruptura_dielectrica_van_der_graaff", "carga cuyo campo superficial por Gauss alcanza la rigidez")
def graaff(e, v):
    R, Em = float(e["R"]), float(e["E_max"])
    Q = raiz(lambda q: q / (EPS0 * 4 * PI * R * R) - Em, 0.0, 1.0)
    V = integral(lambda u: Q / (4 * PI * EPS0 * R), 0.0, 1.0)
    return {"carga_maxima_C": Q, "potencial_maximo_V": V, "densidad_superficial_maxima_C_m2": Q / (4 * PI * R * R)}


@segundo("magnetisme_materia_susceptibilitat_curie", "corriente de magnetización que completa la ley de Ampère")
def ferro(e, v):
    if str(e["mode"]) != "solenoide_nucli_ferro":
        raise ValueError("solo solenoide con núcleo")
    n, I, Bt = float(e["n"]), float(e["I"]), float(e["B_total"])
    Bapp = raiz(lambda b: b * 1.0 - MU0 * n * I * 1.0, 0.0, 1e3)  # Ampère en un rectángulo de 1 m
    M = raiz(lambda m: MU0 * (n * I + m) - Bt, 0.0, 1e9)
    return {"B_app_T": Bapp, "magnetitzacio_M_A_m": M, "susceptibilitat_chi_m": M / (n * I),
            "Km_permeabilitat_relativa": 1 + M / (n * I)}


@segundo("autoinduccio_geometries_canoniques", "energía del campo para 1 A")
def auto(e, v):
    if str(e["tipo"]) != "solenoide":
        raise ValueError("solo solenoide")
    Km, N, l, A = (float(e[k]) for k in ("Km", "N", "l", "area"))
    H = N / l
    W = integral(lambda _x: 0.5 * Km * MU0 * H * H * A, 0.0, l)
    return {"L_H": 2 * W, "n_espires_per_metre": H}


@segundo("energia_densitat_magnetica_inductor", "trabajo v·i integrado mientras sube la corriente")
def inductor(e, v):
    L, I = float(e["L"]), float(e["I"])
    i = lambda t: I * (3 * t * t - 2 * t ** 3)  # noqa: E731
    W = integral(lambda t: L * derivada(i, t, 1e-3) * i(t), 0.0, 1.0)
    return {"energia_magnetica_J": W}


@segundo("inductancia_mutua_solenoides", "flujo del campo de una bobina a través de la otra")
def mutua(e, v):
    l, N1, r1, N2, r2 = (float(e[k]) for k in ("l", "N1", "r1", "N2", "r2"))
    if r1 > r2:
        raise ValueError("se espera la bobina 1 dentro")
    flujo = lambda B, R: integral(lambda r: B * 2 * PI * r, 0.0, R)  # noqa: E731
    M = N1 * flujo(MU0 * N2 / l, r1)
    L1, L2 = N1 * flujo(MU0 * N1 / l, r1), N2 * flujo(MU0 * N2 / l, r2)
    return {"M_H": M, "L1_H": L1, "L2_H": L2, "coeficient_acoblament_k": M / math.sqrt(L1 * L2)}


@segundo("llei_faraday_camp_induit_no_conservatiu", "flujo integrado y derivado, y circulación del campo")
def faraday(e, v):
    R, dB, r, N = (float(e[k]) for k in ("R_regio", "dB_dt", "r", "N"))
    flujo = lambda t: integral(lambda s: dB * t * 2 * PI * s, 0.0, min(r, R))  # noqa: E731
    fem = N * abs(derivada(flujo, 1.0, 1e-3))
    E = raiz(lambda x: x * 2 * PI * r - fem / N, 0.0, fem / r + 1)
    return {"FEM_modul_V": fem, "E_nc_V_m": E, "dPhi_dt_Wb_s": fem / N, "ubicacio_interior": r < R}

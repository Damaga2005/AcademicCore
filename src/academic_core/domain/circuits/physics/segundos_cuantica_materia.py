# SPDX-License-Identifier: MIT
"""Segundos caminos de cuántica, estado sólido y materiales."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, rk4, segundo

PI = math.pi
H = 6.62607015e-34
HBAR = H / (2 * PI)
CLUZ = 299792458.0
QE = 1.602176634e-19
ME = 9.1093837015e-31
KB = 1.380649e-23
KB_EV = KB / QE


@segundo("degeneracion_sistema_cuantico", "estados contados uno a uno")
def degeneracion(e, v):
    if str(e["sistema"]) != "hidrogenoide":
        raise ValueError("solo hidrogenoide")
    n = int(e["n_principal"])
    if not 1 <= n <= 200:
        raise ValueError("demasiados estados para contarlos")
    cuenta = sum(1 for l in range(n) for _m in range(-l, l + 1))
    return {"degeneracion": cuenta, "degeneracion_enumerada": cuenta}


@segundo("operadores_escalera_armonico", "matrices de a y a† multiplicadas en una base truncada")
def escalera(e, v):
    m, f, n = float(e["masa_kg"]), float(e["frecuencia_Hz"]), int(e["n"])
    if not 0 <= n <= 30:
        raise ValueError("base truncada demasiado grande")
    w, N = 2 * PI * f, n + 4
    a = [[math.sqrt(j) if j == i + 1 else 0.0 for j in range(N)] for i in range(N)]
    ad = [list(c) for c in zip(*a)]
    mul = lambda x, y: [[sum(x[i][k] * y[k][j] for k in range(N)) for j in range(N)] for i in range(N)]  # noqa: E731
    X = [[math.sqrt(HBAR / (2 * m * w)) * (a[i][j] + ad[i][j]) for j in range(N)] for i in range(N)]
    P = [[math.sqrt(HBAR * m * w / 2) * (ad[i][j] - a[i][j]) for j in range(N)] for i in range(N)]  # P/i
    return {"coeficiente_bajar": a[n - 1][n] if n else 0.0, "coeficiente_subir": ad[n + 1][n],
            "x2_esperado_m2": mul(X, X)[n][n], "p2_esperado_kg2_m2_s2": -mul(P, P)[n][n],
            "conmutador_a_ada": mul(a, ad)[n][n] - mul(ad, a)[n][n]}


@segundo("rotor_rigido_energetico", "autovalor de L² por cociente de Rayleigh del polinomio de Legendre", 1e-6)
def rotor(e, v):
    l = int(e["l"])
    if "momento_inercia_kg_m2" in e:
        I = float(e["momento_inercia_kg_m2"])
    else:  # las dos masas respecto a su centro de masas
        m1, m2, r = (float(e[k]) for k in ("masa1_u", "masa2_u", "distancia_m"))
        x1 = r * m2 / (m1 + m2)
        I = 1.66053906660e-27 * (m1 * x1 ** 2 + m2 * (r - x1) ** 2)
    if not 0 <= l <= 15:
        raise ValueError("polinomio de grado demasiado alto")

    def P(x):
        a, b = 1.0, x
        for k in range(1, l):
            a, b = b, ((2 * k + 1) * x * b - k * a) / (k + 1)
        return a if l == 0 else b

    def lam(q):
        nonlocal l
        guardado, l = l, q
        num = integral(lambda x: (1 - x * x) * derivada(P, x, 1e-3) ** 2, -1.0, 1.0)
        den = integral(lambda x: P(x) ** 2, -1.0, 1.0)
        l = guardado
        return num / den

    E = HBAR ** 2 * lam(l) / (2 * I)
    salida = {"energia_J": E, "energia_eV": E / QE, "degeneracion": sum(1 for _ in range(-l, l + 1))}
    if l:
        salida["espaciado_al_anterior_J"] = E - HBAR ** 2 * lam(l - 1) / (2 * I)
    return salida


@segundo("calculadora_efecte_fotoelectric_compton", "balances de energía y momento resueltos", 1e-5)
def foton(e, v):
    lam, W, th = float(e["lambda_incidente_m"]), float(e["trabajo_extraccion_ev"]), float(e["angulo_compton_deg"])
    th = math.radians(th)
    E = H * CLUZ / lam
    K = E - W * QE
    u = raiz(lambda s: ME * CLUZ ** 2 * (1 / math.sqrt(1 - (s / CLUZ) ** 2) - 1) - K, 0.0, CLUZ * (1 - 1e-12))
    mc2 = ME * CLUZ ** 2

    def conserva(Es):  # electrón: (E_e)² = (pc)² + (mc²)²
        Ee = E + mc2 - Es
        px, py = E - Es * math.cos(th), -Es * math.sin(th)
        return Ee ** 2 - px ** 2 - py ** 2 - mc2 ** 2

    Es = raiz(conserva, 0.5 * E, E * (1 - 1e-12))
    return {"e_fot_ev": E / QE, "k_max_ev": K / QE, "potencial_frenado_v": K / QE,
            "velocidad_electron_m_s": u, "frecuencia_umbral_hz": W * QE / H, "lambda_umbral_nm": H * CLUZ / (W * QE) * 1e9,
            "lambda_dispersada_pm": H * CLUZ / Es * 1e12}


@segundo("calculadora_schrodinger_pou_i_tunel", "método de disparo en el pozo y onda integrada en la barrera", 1e-5)
def schrodinger(e, v):
    m, a, n = float(e["masa_particula_kg"]), float(e["ancho_pozo_nm"]) * 1e-9, int(e["nivel_n"])
    V0, E, L = float(e["v0_barrera_ev"]) * QE, float(e["e_particula_ev"]) * QE, float(e["ancho_barrera_nm"]) * 1e-9

    def psi_fin(Eev):  # ψ'' = −2mE/ħ² ψ, x en unidades de a
        k2 = 2 * m * Eev * QE / HBAR ** 2 * a * a
        return rk4(lambda _x, y: [y[1], -k2 * y[0]], [0.0, 1.0], 1.0, 400)[0]

    base = (PI * HBAR) ** 2 / (2 * m * a * a) / QE
    En = raiz(psi_fin, base * (n - 0.5) ** 2, base * (n + 0.5) ** 2, 60)
    E1 = raiz(psi_fin, base * 0.25, base * 2.25, 60)
    # barrera: se integra desde la onda transmitida hacia atrás
    k = math.sqrt(2 * m * E) / HBAR
    q2 = 2 * m * (V0 - E) / HBAR ** 2
    f = lambda _s, y: [-y[1] * L, -q2 * y[0] * L]  # noqa: E731
    salida = {"energia_nivel_ev": En, "delta_e_n_a_1_ev": En - E1,
              "lambda_fot_transicion_nm": H * CLUZ / ((En - E1) * QE) * 1e9}
    if 0 < q2 and math.sqrt(q2) * L < 10:  # barreras más opacas no se pueden integrar con precisión
        y = rk4(f, [1.0 + 0j, 1j * k], 1.0, 400)
        A = 0.5 * (y[0] + y[1] / (1j * k))
        salida["coeficiente_transmision_tunel"] = 1.0 / abs(A) ** 2
    return salida


def _nc(m_estrella, T):
    """N_c integrando densidad de estados por la cola de Boltzmann (E = kT·u²)."""
    g = lambda E: (2 * m_estrella / HBAR ** 2) ** 1.5 * math.sqrt(E) / (2 * PI ** 2)  # noqa: E731
    kT = KB * T
    return integral(lambda u: g(kT * u * u) * math.exp(-u * u) * 2 * kT * u, 0.0, 7.0, 2000)


@segundo("masas_efectivas_dos", "integral de la densidad de estados hasta recuperar Nc", 1e-6)
def masas(e, v):
    Nc, T = float(e["Nc_m3"]), float(e["T_K"])
    m = raiz(lambda x: _nc(x * ME, T) - Nc, 1e-3, 100.0, 80) * ME
    return {"masa_dos_kg": m, "masa_dos_relativa_me": m / ME, "Nc_reconstruido_m3": Nc}


def _portadores(ni, Nd, Na):
    """n, p de la neutralidad de carga con n·p = ni²."""
    neto = Nd - Na
    mayor = 0.5 * (abs(neto) + math.sqrt(neto * neto + 4 * ni * ni))
    return (mayor, ni * ni / mayor) if neto >= 0 else (ni * ni / mayor, mayor)


@segundo("calculadora_semiconductors_fermi_i_dopatge", "neutralidad de carga y ocupación resueltas", 1e-4)
def dopaje(e, v):
    Nc, Nv, mun, mup, T, Eg, Nd, Na = (float(e[k]) for k in (
        "nc_efectivo_m3", "nv_efectivo_m3", "mu_n_movilidad", "mu_p_movilidad", "temperatura_k", "bandgap_ev",
        "nd_donantes_m3", "na_aceptores_m3"))
    kT = KB_EV * T
    # nivel intrínseco: n = p
    Ei = raiz(lambda E: math.log(Nc) - (Eg - E) / kT - math.log(Nv) + E / kT, 0.0, Eg)
    ni = Nc * math.exp(-(Eg - Ei) / kT)
    n, p = _portadores(ni, Nd, Na)
    EF = raiz(lambda E: math.log(Nc) - (Eg - E) / kT - math.log(n), -Eg, 2 * Eg)
    sigma = QE * (n * mun + p * mup)
    return {"concentracion_intrinseca_m3": ni, "concentracion_electrones_m3": n, "concentracion_huecos_m3": p,
            "delta_ef_respecto_ei_ev": EF - Ei, "conductividad_s_m": sigma, "resistividad_ohm_m": 1 / sigma}


@segundo("semiconductor_canonico", "neutralidad de carga y relación de ocupación resueltas", 1e-6)
def canonico(e, v):
    T, Nd, Na = float(e["T_K"]), float(e["Nd_m3"]), float(e["Na_m3"])
    ni = v["ni_m3"]
    kT = KB_EV * T
    x = raiz(lambda s: 2 * ni * math.sinh(s / kT) - (Nd - Na), -2.0, 2.0)
    Nc, Nv, Eg = v["Nc_m3"], v["Nv_m3"], v["Eg_eV"]
    return {"n_m3": ni * math.exp(x / kT), "p_m3": ni * math.exp(-x / kT), "EF_menos_Ei_eV": x,
            "ni_m3": math.sqrt(Nc * Nv * math.exp(-Eg / kT))}


@segundo("recombinacion_srh", "ocupación de la trampa estacionaria en las ecuaciones de captura")
def srh(e, v):
    ni, n, p, tn, tp = (float(e[k]) for k in ("ni_m3", "n_m3", "p_m3", "tau_n_s", "tau_p_s"))
    Un = lambda f: (n * (1 - f) - ni * f) / tn  # noqa: E731
    Up = lambda f: (p * f - ni * (1 - f)) / tp  # noqa: E731
    f = raiz(lambda s: Un(s) - Up(s), 0.0, 1.0)
    return {"recombinacion_neta_m3_s": Un(f)}


@segundo("cuasi_fermi_no_equilibrio", "cuasiniveles que reproducen cada población")
def cuasi(e, v):
    ni, n, p, T = (float(e[k]) for k in ("ni_m3", "n_m3", "p_m3", "T_K"))
    kT = KB_EV * T
    a = raiz(lambda x: math.log(ni) + x / kT - math.log(n), -3.0, 3.0)
    b = raiz(lambda x: math.log(ni) + x / kT - math.log(p), -3.0, 3.0)
    return {"EF_n_menos_Ei_eV": a, "Ei_menos_EF_p_eV": b, "delta_EF_eV": a + b}


@segundo("transporte_semiconductor_canonico", "carga que cruza la sección y campo Hall que anula la deriva lateral", 1e-6)
def transporte(e, v):
    T, Nd, Na, mun, mup, E, I, B, t = (float(e[k]) for k in (
        "T_K", "Nd_m3", "Na_m3", "movilidad_e_cm2_Vs", "movilidad_h_cm2_Vs", "campo_e_V_m", "corriente_A",
        "B_T", "espesor_m"))
    mun, mup = mun * 1e-4, mup * 1e-4
    n, p = _portadores(v["ni_m3"], Nd, Na)
    J = QE * n * (mun * E) + QE * p * (mup * E)
    ancho = 0.01
    salida = {"n_m3": n, "p_m3": p, "conductividad_S_m": J / E, "resistividad_ohm_m": E / J,
              "velocidad_deriva_electrones_m_s": -mun * E}
    if n > 1e6 * p:  # un solo portador: el campo Hall equilibra la fuerza magnética
        u = -I / (QE * n * ancho * t)
        EH = raiz(lambda s: s - u * B, -1e9, 1e9)
        salida |= {"voltaje_hall_V": EH * ancho, "coeficiente_hall_m3_C": EH / (B * I / (ancho * t))}
    return salida


@segundo("difusion_arrhenius", "ecuación de difusión integrada en diferencias finitas", 2e-3)
def difusion(e, v):
    D0, Q, T, t, x = (float(e[k]) for k in ("D0_m2_s", "Q_J_mol", "T_K", "t_s", "x_evaluacion_m"))
    D = D0 * math.exp(-Q / (8.31446261815324 * T))
    L = math.sqrt(D * t)
    n, largo = 240, 12.0
    dx = largo / n
    pasos = int(1.0 / (0.4 * dx * dx)) + 1
    r = 1.0 / pasos / (dx * dx)
    c = [1.0] + [0.0] * n
    for _ in range(pasos):
        c = [1.0] + [c[i] + r * (c[i + 1] - 2 * c[i] + c[i - 1]) for i in range(1, n)] + [0.0]
    s = x / L / dx
    i = int(s)
    return {"D_m2_s": D, "longitud_difusion_m": L, "concentracion_relativa_en_x": c[i] + (s - i) * (c[i + 1] - c[i])}


@segundo("vacantes_concentracion", "energía libre mínima en el límite diluido", 1e-6)
def vacantes(e, v):
    Hf, Sf, T, N = (float(e[k]) for k in ("H_formacion_eV", "entropia_formacion_eV_K", "T_K", "densidad_atomica_m3"))
    # dG/dn = H − T·S + kT·ln(n/N) = 0, con n ≪ N
    lnx = raiz(lambda u: Hf - T * Sf + KB_EV * T * u, -200.0, 10.0)
    x = math.exp(lnx)
    return {"fraccion_vacantes": x, "numero_por_m3": N * x}


@segundo("fracciones_fase_palanca", "balance de masa y de soluto resuelto")
def palanca(e, v):
    c0, a, b = (float(e[k]) for k in ("composicion_global", "composicion_fase_alfa", "composicion_fase_beta"))
    fa = raiz(lambda f: f * a + (1 - f) * b - c0, -1.0, 2.0)
    return {"fraccion_alfa": fa, "fraccion_beta": 1 - fa}

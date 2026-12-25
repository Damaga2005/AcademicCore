# SPDX-License-Identifier: MIT
"""Segundos caminos de electrostática, circuitos y magnetostática: sumas directas e integraciones."""

from __future__ import annotations

import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import cruz, derivada, integral, norma, raiz, rk4, segundo

PI = math.pi
EPS0 = 8.8541878128e-12
MU0 = 1.25663706212e-6
KE = 1 / (4 * PI * EPS0)


def _v(x):
    return np.array([float(c) for c in x] + [0.0] * (3 - len(x)))


def _potencial(cargas, p):
    return sum(KE * q / float(np.linalg.norm(p - r)) for q, r in cargas)


@segundo("dipol_electric_eixos", "gradiente numérico del potencial de las dos cargas", 1e-6)
def dipolo(e, v):
    Q, a, p = float(e["Q"]), float(e["a"]), _v(e["punto"])
    cargas = [(Q, np.array([0, 0, a])), (-Q, np.array([0, 0, -a]))]
    d = min(float(np.linalg.norm(p - r)) for _, r in cargas)
    if d <= 0 or a <= 0:
        return {}
    E = [-derivada(lambda s, i=i: _potencial(cargas, p + s * np.eye(3)[i]), 0.0, d * 1e-3) for i in range(3)]
    salida = {"potencial_exacto_V": _potencial(cargas, p), "momento_dipolar_p_C_m": 2 * abs(Q) * a}
    if norma(E) > 0:
        salida["campo_electrico_modulo_N_C"] = norma(E)
    return salida


@segundo("potencial_sistema_carregues_puntuals", "suma carga a carga del potencial y de los vectores de campo", 1e-8)
def puntuales(e, v):
    p = _v(e["punto"])
    cargas = [(float(c["q"]), _v(c["pos"])) for c in e["cargas"]]
    E = sum(KE * q * (p - r) / np.linalg.norm(p - r) ** 3 for q, r in cargas)
    return {"potencial_V": _potencial(cargas, p), "campo_electrico_modulo_N_C": float(np.linalg.norm(E))}


@segundo("multipolos_cargas_puntuales", "polinomios de Legendre de la biblioteca numérica", 1e-8)
def multipolos(e, v):
    p = _v(e["punto_campo_m"])
    d = float(np.linalg.norm(p))
    cargas = [(float(q), _v(r)) for q, r in zip(e["cargas_C"], e["posiciones_m"])]
    terminos = []
    for l in range(4):
        total = 0.0
        for q, r in cargas:
            a = float(np.linalg.norm(r))
            coseno = float(r @ p) / (a * d) if a else 0.0
            total += KE * q * a ** l / d ** (l + 1) * float(np.polynomial.legendre.legval(coseno, [0] * l + [1]))
        terminos.append(total)
    nombres = ("monopolo", "dipolo", "cuadrupolo", "octupolo")
    salida = {f"potencial_{n}_V": t for n, t in zip(nombres, terminos) if abs(t) > 1e-9 * abs(sum(terminos))}
    salida["potencial_exacto_V"] = _potencial(cargas, p)
    return salida


@segundo("singularidades_campos_electrostaticos", "gradiente numérico del potencial", 1e-6)
def singular(e, v):
    q, r = float(e["carga_C"]), float(e["radio_m"])
    if e["tipo"] != "punto" or r <= 0:
        return {}
    V = lambda x: KE * q / x  # noqa: E731
    return {"potencial_V": V(r), "campo_electrico_V_m": -derivada(V, r, r * 1e-3)}


@segundo("energia_electrostica_sistema_puntual", "trabajo de traer las cargas una a una", 1e-9)
def ensamblaje(e, v):
    puestas, W = [], 0.0
    for c in e["cargas"]:
        q, r = float(c["q"]), _v(c["pos"])
        if puestas:
            W += q * _potencial(puestas, r)
        puestas.append((q, r))
    return {"energia_electrostatica_U_J": W, "trabajo_ensamblaje_W_J": W}


@segundo("potencial_distribucions_continues_canoniques", "integración de los elementos de carga", 1e-7)
def continuas(e, v):
    R, Q, z = float(e["radio"]), float(e["Q"]), float(e["distancia"])
    g = str(e["geometria"]).lower()
    if z <= 0 or R <= 0:
        return {}
    if g == "anell":
        V = integral(lambda a: KE * Q / (2 * PI) / math.hypot(R, z), 0, 2 * PI, 100)
        E = integral(lambda a: KE * Q / (2 * PI) * z / math.hypot(R, z) ** 3, 0, 2 * PI, 100)
    elif g == "disc":
        sigma = Q / (PI * R * R)
        V = integral(lambda r: KE * sigma * 2 * PI * r / math.hypot(r, z), 0, R, 2000)
        E = integral(lambda r: KE * sigma * 2 * PI * r * z / math.hypot(r, z) ** 3, 0, R, 2000)
    else:
        return {}
    return {"potencial_V": V, "campo_electrico_componente_N_C": E}


@segundo("associacio_condensadors_circuits", "reparto de carga y tensión resuelto condensador a condensador", 1e-9)
def condensadores(e, v):
    C = [float(c) for c in e["capacidades_uF"]]
    V = float(e["V_total"])
    if V == 0:
        return {}
    modo = str(e["conexion"]).lower()
    if modo.startswith("par"):
        q = [c * V for c in C]
        total = sum(q)
    else:
        total = raiz(lambda x: sum(x / c for c in C) - V, -abs(V) * max(C) * 2, abs(V) * max(C) * 2)
        q = [total] * len(C)
    return {"carga_total_uC": total, "capacidad_equivalente_uF": total / V,
            "energia_total_uJ": sum(0.5 * x * x / c for x, c in zip(q, C))}


@segundo("reconnexio_condensadors_dissipacio", "tensión común que conserva la carga", 1e-9)
def reconexion(e, v):
    C1, C2, Q1, Q2 = (float(e[c]) for c in ("C1_uF", "C2_uF", "Q1_uC", "Q2_uC"))
    neta = Q1 - Q2 if e["polaridad_invertida"] else Q1 + Q2
    tope = (abs(Q1) + abs(Q2)) / min(C1, C2) + 1
    V = raiz(lambda x: (C1 + C2) * x - neta, -tope, tope)
    antes = Q1 * Q1 / (2 * C1) + Q2 * Q2 / (2 * C2)
    despues = 0.5 * (C1 + C2) * V * V
    return {"voltaje_comun_final_V": V, "carga_final_C1_uC": C1 * V, "carga_final_C2_uC": C2 * V,
            "energia_final_uJ": despues, "energia_disipada_uJ": antes - despues}


@segundo("maxima_transferencia_potencia", "búsqueda numérica del máximo de la potencia en la carga", 1e-6)
def maxima_potencia(e, v):
    f, r = float(e["fem"]), float(e["r_int"])
    if f == 0 or r <= 0:
        return {}
    P = lambda R: R * (f / (R + r)) ** 2  # noqa: E731
    R = raiz(lambda x: derivada(P, x, 1e-4 * r), 0.05 * r, 20 * r)
    return {"R_optima_Ohm": R, "potencia_maxima_W": P(R), "corrent_a_Pmax_A": f / (R + r)}


@segundo("lleis_kirchhoff_malles_nusos", "corrientes de malla", 1e-9)
def mallas(e, v):
    E1, R1, E2, R2, E3, R3 = (float(e[c]) for c in ("E1", "R1", "E2", "R2", "E3", "R3"))
    ja, jb = np.linalg.solve([[R1 + R2, -R2], [-R2, R2 + R3]], [E1 - E2, E2 - E3])
    i1, i2, i3 = float(ja), float(jb - ja), float(-jb)
    return {"I1_A": i1, "I2_A": i2, "I3_A": i3, "V_nudo_superior_V": E1 - R1 * i1}


@segundo("transitori_circuit_rc_carrega_descarrega", "integración de la ecuación del circuito", 1e-7)
def rc(e, v):
    R, C, f, t = (float(e[c]) for c in ("R", "C", "fem", "t"))
    if e["mode"] != "carrega" or t <= 0 or t > 30 * R * C or f == 0:
        return {}
    q, w = rk4(lambda s, y: [(f - y[0] / C) / R, f * (f - y[0] / C) / R], [0.0, 0.0], t, 600)
    i = (f - q / C) / R
    return {"Q_t_C": q, "I_t_A": i, "V_C_V": q / C, "V_R_V": i * R, "energia_condensador_t_J": q * q / (2 * C)}


@segundo("forca_lorentz_particula_i_fil", "componentes del producto vectorial", 1e-9)
def lorentz(e, v):
    if not e["mode"].startswith("particula"):
        return {}
    q = float(e["q"])
    F = [q * c for c in cruz(_v(e["v_vec"]).tolist(), _v(e["B_vec"]).tolist())]
    if e["mode"] == "particula_con_masa":
        F = [f + q * float(c) for f, c in zip(F, e["E_vec"], strict=True)]
    return {"F_x_N": F[0], "F_y_N": F[1], "F_z_N": F[2], "F_modul_N": norma(F)}


@segundo("biot_savart_carrega_i_element_corrent", "producto vectorial de Biot y Savart", 1e-7)
def biot_elemento(e, v):
    if e["mode"] != "element_corrent":
        return {}
    r = _v(e["r_vec"]).tolist()
    dB = [MU0 / (4 * PI) * float(e["I"]) * c / norma(r) ** 3 for c in cruz(_v(e["dl_vec"]).tolist(), r)]
    return {"dB_x_T": dB[0], "dB_y_T": dB[1], "dB_z_T": dB[2], "dB_modul_T": norma(dB)}


def _campo_segmento(a, b, p, I, n=4000):
    """Suma de Biot y Savart a lo largo del segmento ab, evaluada en p."""
    t = (np.arange(n) + 0.5) / n
    dl = (b - a) / n
    r = p - (a + t[:, None] * (b - a))
    return MU0 * I / (4 * PI) * np.sum(np.cross(dl, r) / np.linalg.norm(r, axis=1)[:, None] ** 3, axis=0)


@segundo("espira_circular_i_bobina_helmholtz", "suma de Biot y Savart sobre la espira", 1e-5)
def espira(e, v):
    R, I, N, z = (float(e[c]) for c in ("R", "I", "N", "z"))
    if e["helmholtz"] or R <= 0:
        return {}
    a = np.linspace(0, 2 * PI, 2881)
    pts = np.stack([R * np.cos(a), R * np.sin(a), np.zeros_like(a)], axis=1)

    def campo(h):
        medio = (pts[1:] + pts[:-1]) / 2
        r = np.array([0, 0, h]) - medio
        return float(N * MU0 * I / (4 * PI) * np.sum(
            np.cross(pts[1:] - pts[:-1], r)[:, 2] / np.linalg.norm(r, axis=1) ** 3))

    return {"B_eix_T": campo(z), "B_centre_T": campo(0.0), "moment_dipolar_mu_A_m2": N * I * PI * R * R}


@segundo("camp_fil_rectilini_i_espira_poligonal", "suma de Biot y Savart sobre los cuatro lados", 1e-5)
def cuadrada(e, v):
    if e["mode"] != "espira_quadrada":
        return {}
    I, L = float(e["I"]), float(e["L"])
    s = L / 2
    v_ = [np.array(p, float) for p in ((s, -s, 0), (s, s, 0), (-s, s, 0), (-s, -s, 0))]
    lados = [float(_campo_segmento(a, b, np.zeros(3), I)[2]) for a, b in zip(v_, v_[1:] + v_[:1])]
    return {"B_per_costat_T": lados[0], "B_total_T": sum(lados)}


@segundo("forca_entre_fils_paral_lels_i_balanca_corrent", "fuerza I L × B del campo del otro hilo", 1e-6)
def hilos(e, v):
    if e["mode"] != "dos_fils":
        return {}
    I1, I2, d, L = (float(e[c]) for c in ("I1", "I2", "distancia", "L"))
    largo = 2000 * d
    # malla densa cerca del punto de evaluación: tramos de longitud creciente
    cortes = [-largo / 2] + [s * d for s in (-200, -20, -2, 0, 2, 20, 200)] + [largo / 2]
    B = sum(_campo_segmento(np.array([0, 0, p]), np.array([0, 0, q]), np.array([d, 0, 0]), I1)
            for p, q in zip(cortes, cortes[1:]))
    F = abs(I2) * float(np.linalg.norm(B))
    return {"dF_dl_N_m": F, "F_total_N": F * L}


@segundo("llei_ampere_geometries_simetriques", "integración de la densidad de corriente encerrada", 1e-8)
def ampere(e, v):
    if e["tipo"] != "fil_cilindric":
        return {}
    I, R, r = float(e["I"]), float(e["R"]), float(e["r"])
    if r <= 0 or R <= 0:
        return {}
    J = I / (PI * R * R)
    dentro = integral(lambda s: J * 2 * PI * s, 0.0, min(r, R), 100)
    return {"corrent_tancat_A": dentro, "B_T": MU0 * abs(dentro) / (2 * PI * r)}


@segundo("solenoide_camp_interior_i_extrems", "integración de las espiras que forman el solenoide", 1e-7)
def solenoide(e, v):
    N, L, R, I, z = (float(e[c]) for c in ("N", "L", "R", "I", "z"))
    campo = lambda x: integral(  # noqa: E731
        lambda s: N / L * MU0 * I * R * R / (2 * (R * R + (x - s) ** 2) ** 1.5), -L / 2, L / 2, 4000)
    return {"B_z_T": campo(z), "B_centro_T": campo(0.0), "B_extremo_T": campo(L / 2)}


@segundo("fem_moviment_vareta_rails_frenat", "simulación del frenado de la varilla", 1e-6)
def varilla(e, v):
    B, l, vel, R, m = (float(e[c]) for c in ("B", "l", "v", "R", "m"))
    if B * l == 0 or vel == 0:
        return {}
    tau = m * R / (B * l) ** 2
    f = lambda s, y: [y[1], -(B * l) * (B * l * y[1] / R) / m]  # noqa: E731
    x, fin = rk4(f, [0.0, vel], 30 * tau, 3000)
    flujo = lambda t: B * l * vel * t  # noqa: E731
    fem = derivada(flujo, 0.0, 1e-3)
    return {"fem_V": abs(fem), "corrent_A": abs(fem) / R, "potencia_W": fem * fem / R,
            "distancia_parada_total_m": abs(x), "forca_frenat_N": m * abs(f(0, [0, vel])[1])}


@segundo("generador_corrent_altern_i_bobina_giratoria", "derivada numérica del flujo", 1e-6)
def generador(e, v):
    if e["mode"] != "generador_ca":
        return {}
    N, B, A, f = (float(e[c]) for c in ("N", "B", "area", "frequencia_Hz"))
    if f <= 0:
        return {}
    w = 2 * PI * f
    fem = lambda t: -N * derivada(lambda s: B * A * math.cos(w * s), t, 1e-4 / f)  # noqa: E731
    pico = abs(fem(0.25 / f))
    rms = math.sqrt(integral(lambda t: fem(t) ** 2, 0, 1 / f, 200) * f)
    return {"fem_max_V": pico, "fem_rms_V": rms}


@segundo("transitori_circuit_rl_i_superconductivitat", "integración de la ecuación del circuito", 1e-7)
def rl(e, v):
    if e["mode"] != "transitori_rl" or e.get("tipus") != "establiment":
        return {}
    f, R, L, t = (float(e[c]) for c in ("fem", "R", "L", "t"))
    if t <= 0 or R <= 0 or t > 30 * L / R or f == 0:
        return {}
    (i,) = rk4(lambda s, y: [(f - R * y[0]) / L], [0.0], t, 600)
    return {"I_t_A": i, "V_R_V": R * i, "V_L_V": f - R * i, "dI_dt_A_s": (f - R * i) / L}


@segundo("equacions_maxwell_sistema_integral", "constantes del vacío obtenidas de μ0 y c", 1e-8)
def constantes(e, v):
    c = 299792458.0
    return {"c_m_s": 1 / math.sqrt(MU0 * EPS0), "eps0_SI": 1 / (MU0 * c * c), "impedancia_buit_eta0_Ohm": MU0 * c}

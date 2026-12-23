# SPDX-License-Identifier: MIT
"""Segundos caminos de ondas electromagnéticas, radiación y niveles moleculares."""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, rk4, segundo

PI = math.pi
MU0 = 1.25663706212e-6
EPS0 = 8.8541878128e-12
CLUZ = 299792458.0
H = 6.62607015e-34
QE = 1.602176634e-19


def _media(f):
    """Promedio en un periodo (fase de 0 a 2π)."""
    return integral(f, 0.0, 2 * PI, 400) / (2 * PI)


@segundo("ona_electromagnetica_propagacio_arbitraria", "promedios temporales de E×H y de la energía del campo", 1e-6)
def propagacion(e, v):
    er, mr, E0 = float(e["eps_r"]), float(e["mu_r"]), float(e["E0"])
    c = 1.0 / math.sqrt(er * EPS0 * mr * MU0)
    B0 = float(e["B0"]) if "B0" in e else E0 / c
    S = _media(lambda f: E0 * math.cos(f) * B0 * math.cos(f) / (mr * MU0))
    u = 0.5 * er * EPS0 * E0 ** 2 + 0.5 * B0 ** 2 / (mr * MU0)  # valor de pico
    return {"velocitat_llum_c_m_s": c, "vector_poynting_mitja_W_m2": S, "impedancia_onda_Ohm": mr * MU0 * c,
            "vector_poynting_maxim_W_m2": E0 * B0 / (mr * MU0), "densitat_energia_u_em_J_m3": u}


@segundo("ona_electromagnetica_plana_relacions", "ecuación de Faraday derivada numéricamente y valores eficaces", 1e-5)
def plana(e, v):
    if str(e["polaritzacio"]) != "lineal":
        raise ValueError("solo lineal")
    E0, f = float(e["E0"]), float(e["frequencia_Hz"])
    w = 2 * PI * f
    k = w * math.sqrt(EPS0 * MU0)
    dEdx = derivada(lambda x: E0 * math.cos(k * x), PI / 2 / k, 1e-3 / k)
    B0 = -dEdx / w
    rms = math.sqrt(_media(lambda s: math.cos(s) ** 2))
    return {"B0_T": B0, "E_rms_V_m": E0 * rms, "B_rms_T": B0 * rms, "longitud_ona_m": 2 * PI / k,
            "k_rad_m": k, "omega_rad_s": w}


@segundo("espectre_freq_i_propagacio_medi", "número de onda como raíz de la ecuación de ondas en el medio", 1e-6)
def medio(e, v):
    mr, c, f, er = float(e["mu_r"]), float(e["c"]), float(e["frecuencia"]), float(e["epsilon_r"])
    w = 2 * PI * f
    k0 = raiz(lambda k: k * k - (w / c) ** 2, 1e-9, 10 * w / c)
    k = raiz(lambda q: q * q - er * mr * (w / c) ** 2, 1e-9, 100 * w / c)
    return {"k_0_rad_m": k0, "lambda_0_m": 2 * PI / k0, "k_medio_rad_m": k, "lambda_medio_m": 2 * PI / k,
            "velocidad_fase_m_s": w / k, "indice_refraccion": k / k0}


@segundo("flux_potencia_superficie_finita_apertura", "Poynting promediado e integrado en la apertura", 1e-6)
def flujo(e, v):
    c, P, A = float(e["c"]), float(e["potencia_total_W"]), float(e["area_m2"])
    k = [float(e[x]) for x in ("kx", "ky", "kz")]
    n = [float(x) for x in e["normal_superficie"]]
    km = math.sqrt(sum(x * x for x in k))
    u = [x / km for x in k]
    cos_ = abs(sum(a * b for a, b in zip(u, n))) / math.sqrt(sum(x * x for x in n))
    Z = MU0 * c
    flujo_ = lambda E0: integral(lambda _a: _media(lambda s: (E0 * math.cos(s)) ** 2 / Z) * cos_, 0.0, A, 2)  # noqa: E731
    E0 = raiz(lambda x: flujo_(x) - P, 0.0, 1e6, 80)
    return {"E0_V_m": E0, "k_modulo_rad_m": km, "frecuencia_hz": c * km / (2 * PI), "longitud_onda_m": 2 * PI / km,
            "u_k": u}


@segundo("conversio_temporal_fasorial_i_poynting", "coeficientes de Fourier de la señal en el tiempo", 1e-6)
def fasor(e, v):
    if str(e["modo"]) != "fasor_a_temporal":
        raise ValueError("solo fasor a temporal")
    salida = {}
    for eje in "xyz":
        z = complex(float(e[f"E{eje}_re"]), float(e[f"E{eje}_im"]))
        s = lambda t, z=z: (z * cmath.exp(1j * t)).real  # noqa: E731
        a = 2 * _media(lambda t: s(t) * math.cos(t))
        b = 2 * _media(lambda t: s(t) * math.sin(t))
        salida[f"amplitud_A{eje}"] = math.hypot(a, b)
        if abs(z) > 0:
            salida[f"fase_phi{eje}_rad"] = math.atan2(-b, a)
    return salida


@segundo("difraccio_obertura_i_criteri_ona_plana", "primer cero de la función de Airy hallado numéricamente", 3e-3)
def airy(e, v):
    c, f, D = float(e["c"]), float(e["frecuencia"]), float(e["diametro_apertura"])
    lam = c / f
    J1 = lambda x: integral(lambda t: math.cos(t - x * math.sin(t)), 0.0, PI, 200) / PI  # noqa: E731
    x1 = raiz(J1, 2.0, 5.0, 60)
    theta = x1 * lam / (PI * D)  # ángulo pequeño, como el enunciado
    return {"longitud_onda_m": lam, "angulo_divergencia_rad": theta}


@segundo("corrent_desplacament_camp_induit_condensador", "carga de las placas derivada y Ampère-Maxwell")
def desplazamiento(e, v):
    R, I, r = float(e["R_placa"]), float(e["I"]), float(e["r"])
    E = lambda t: I * t / (EPS0 * PI * R * R)  # noqa: E731
    dE = derivada(E, 1.0, 1e-3)
    Id = EPS0 * dE * integral(lambda s: 2 * PI * s, 0.0, min(r, R))
    B = raiz(lambda x: x * 2 * PI * r - MU0 * Id, 0.0, 1.0, 80)
    return {"B_T": B, "Id_encerrada_r_A": Id, "Id_total_A": EPS0 * dE * PI * R * R, "dE_dt_V_m_s": dE,
            "ubicacio_interior": r < R}


@segundo("pressio_radiacio_i_propulsio_fotonica", "momento de los fotones absorbidos y movimiento integrado", 1e-6)
def propulsion(e, v):
    P, m, d = float(e["potencia_W"]), float(e["massa_kg"]), float(e["distancia_m"])
    if str(e["superficie"]) != "absorbent":
        raise ValueError("solo absorbente")
    lam = 5e-7
    F = (P / (H * CLUZ / lam)) * (H / lam)  # fotones por segundo × momento de cada uno
    a = F / m
    t = raiz(lambda s: rk4(lambda _t, y: [y[1], a], [0.0, 0.0], s, 20)[0] - d, 1.0, 1e7)
    return {"forca_fotonica_N": F, "acceleracio_m_s2": a, "temps_arribada_s": t, "velocitat_final_mm_s": a * t * 1000}


ETA0 = MU0 * CLUZ


def _unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def _cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


@segundo("vector_poynting_i_intensitat", "amplitud que da esa intensidad promediando en el tiempo", 1e-6)
def intensidad(e, v):
    I = float(e["I"])
    E0 = raiz(lambda x: _media(lambda s: (x * math.cos(s)) ** 2 / ETA0) - I, 0.0, 1e7)
    B0 = E0 / CLUZ
    ue = _media(lambda s: 0.5 * EPS0 * (E0 * math.cos(s)) ** 2)
    um = _media(lambda s: 0.5 * (B0 * math.cos(s)) ** 2 / MU0)
    return {"E0_V_m": E0, "B0_T": B0, "E_rms_V_m": E0 / math.sqrt(2), "densitat_electrica_J_m3": ue,
            "densitat_magnetica_J_m3": um, "densitat_energia_mitjana_J_m3": ue + um}


@segundo("ona_plana_triada_ortogonal_camp_i_propagacio", "E×H promediado en el tiempo con los campos reconstruidos", 1e-5)
def triada(e, v):
    c, H0, f = float(e["c"]), float(e["H0"]), float(e["frecuencia"])
    uh, ue = _unit([float(x) for x in e["dir_H"]]), _unit([float(x) for x in e["dir_E"]])
    Z = MU0 * c
    E0 = Z * H0
    S = [_media(lambda s, i=i: _cruz([E0 * x * math.cos(s) for x in ue], [H0 * x * math.cos(s) for x in uh])[i])
         for i in range(3)]
    k = 2 * PI * f / c
    return {"E0_V_m": E0, "u_E": ue, "u_H": uh, "u_k": _unit(S), "k_modulo_rad_m": k,
            "densidad_potencia_media_W_m2": math.sqrt(sum(x * x for x in S)), "vector_poynting_medio": S}


@segundo("calculadora_emissio_superficial_corrent", "salto de H en la lámina y potencia por las dos caras", 1e-3)
def lamina_k(e, v):
    c, n, K = float(e["c"]), float(e["n"]), float(e["K0_A_m"])
    H0 = raiz(lambda h: h - (-h) - K, 0.0, 10 * K)
    E0 = H0 * MU0 * c / n
    S = max(E0 * math.cos(s / 100) * H0 * math.cos(s / 100) for s in range(629))  # valor de pico
    return {"H_pico_A_m": H0, "E_pico_V_m": E0, "densidad_potencia_semiespacio_W_m2": S,
            "densidad_potencia_total_W_m2": 2 * S}


@segundo("calculadora_polsos_electromagnetics", "integral de la envolvente gaussiana", 1e-5)
def pulso(e, v):
    if str(e["envolvente"]) != "gaussiana":
        raise ValueError("solo gaussiana")
    fw, U, fr, A = (float(e[k]) for k in ("T_fwhm_s", "energia_pulso_J", "f_rep_hz", "area_m2"))
    # campo E(t) = exp(−(t/T0)²), con su anchura a media altura; la potencia es E²
    T0 = raiz(lambda T: math.exp(-(fw / 2 / T) ** 2) - 0.5, fw * 1e-2, fw * 10)
    ancho = integral(lambda u: math.exp(-u * u) ** 2, -8.0, 8.0) * T0
    P = U / ancho
    return {"T0_s": T0, "duracion_efectiva_s": ancho, "potencia_pico_W": P,
            "potencia_media_W": integral(lambda u: P * math.exp(-2 * u * u), -8.0, 8.0) * T0 * fr,
            "fluencia_J_m2": U / A, "densidad_poynting_pico_W_m2": P / A}


@segundo("ona_pulsada_parametres_i_fwhm", "integral de la envolvente gaussiana sobre el haz", 1e-5)
def pulso_haz(e, v):
    if str(e["perfil"]) != "gaussia":
        raise ValueError("solo gaussiana")
    fw, fr, Pm, D, n = (float(e[k]) for k in ("T_fwhm", "f_rep", "potencia_mitjana_W", "diametre_mm", "n"))
    T0 = raiz(lambda T: math.exp(-(fw / 2 / T) ** 2) - 0.5, fw * 1e-2, fw * 10)
    U = Pm / fr
    P = U / (integral(lambda u: math.exp(-u * u), -8.0, 8.0) * T0)
    A = integral(lambda r: 2 * PI * r, 0.0, D / 2000.0)
    return {"T0_s": T0, "energia_pols_J": U, "potencia_pic_W": P, "fluencia_J_m2": U / A,
            "densitat_poynting_pic_W_m2": P / A}


@segundo("calculadora_sensors_triangulacio_multicami", "instante en que el frente de onda pasa por cada sensor", 1e-6)
def sensores(e, v):
    if str(e["modo"]) != "matriz_sensores":
        raise ValueError("solo matriz de sensores")
    c, n = float(e["c"]), float(e["n"])
    u = _unit([float(x) for x in e["direccion_onda"]])
    pos = [[float(x) for x in p] for p in e["sensores_posiciones"]]
    t = [raiz(lambda s, p=p: sum(a * b for a, b in zip(u, p)) - c / n * s, -1.0, 1.0) for p in pos]
    return {"u_p": u, "retardos_relativos_s": [x - t[0] for x in t]}


@segundo("escalfament_termic_pols_electromagnetic", "absorción integrada a lo largo de la altura", 1e-3)
def calentamiento(e, v):
    cp, r, h, dT, al, fa = (float(e[k]) for k in ("calor_especific_J_kg_K", "radi_cilindre_m", "altura_H_m",
                                                  "delta_T_K", "alpha_espacial_m1", "fraccio_absorbida"))
    A = integral(lambda s: 2 * PI * s, 0.0, r)
    m = 1000.0 * integral(lambda _z: A, 0.0, h)
    Q = m * integral(lambda _t: cp, 0.0, dT)
    Ui = Q / fa
    return {"massa_aigua_g": m * 1000, "calor_absorbit_J": Q, "energia_em_incident_J": Ui,
            "fluencia_incident_J_m2": Ui / A}


@segundo("lamina_corrent_emissio_ones_hertz", "divisor resuelto y salto de H en la lámina", 1e-3)
def hertz(e, v):
    L, Rg, V, z2, z3 = (float(e[k]) for k in ("costat_lamina_m", "resistencia_generador_Ohm", "V_pic_V",
                                              "z_sensor2_m", "z_sensor3_m"))
    I = raiz(lambda i: V - Rg * i, 0.0, V)
    K = I / L
    H0 = raiz(lambda h: 2 * h - K, 0.0, 10 * K)
    return {"I_pic_A": I, "K_pic_A_m": K, "H_pic_0_A_m": H0, "E_pic_0_V_m": ETA0 * H0,
            "poynting_pic_0_W_m2": ETA0 * H0 * H0, "tau_retard_sensor2_s": abs(z2) / CLUZ,
            "tau_retard_sensor3_s": abs(z3) / CLUZ}

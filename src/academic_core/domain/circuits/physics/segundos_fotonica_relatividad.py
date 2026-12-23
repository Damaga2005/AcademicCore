# SPDX-License-Identifier: MIT
"""Segundos caminos de guías de onda, fibra, medios con pérdidas, mecánica y relatividad."""

from __future__ import annotations

import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, norma, raiz, rk4, segundo

PI = math.pi
EPS0 = 8.8541878128e-12
MU0 = 1.25663706212e-6
H, HBAR, C0, QE, KB = 6.62607015e-34, 1.054571817e-34, 299792458.0, 1.602176634e-19, 1.380649e-23
UMA = 1.66053906660e-27


@segundo("calculadora_guia_ones_rectangular_i_slab", "derivada de la dispersión y potencia integrada en la sección", 1e-6)
def guia(e, v):
    if e["tipo_guia"] != "rectangular_metalica" or e["modo_operacion"] != "TE10":
        return {}
    c, er, mr, a, b, f, P = (float(e[k]) for k in ("c", "epsilon_r", "mu_r", "a_m", "b_m", "frecuencia_hz",
                                                   "potencia_W"))
    u = c / math.sqrt(er * mr)
    k = lambda x: 2 * PI * x / u  # noqa: E731
    fc = u / (2 * a)
    if f <= fc:
        return {}
    beta = lambda x: math.sqrt(k(x) ** 2 - (PI / a) ** 2)  # noqa: E731
    bt, w = beta(f), 2 * PI * f
    mu = mr * 4e-7 * PI
    Z = w * mu / bt
    unidad = integral(lambda y: integral(lambda x: math.sin(PI * x / a) ** 2 / (2 * Z), 0, a, 200), 0, b, 2)
    return {"beta_rad_m": bt, "lambda_g_m": 2 * PI / bt, "velocidad_fase_m_s": w / bt,
            "velocidad_grupo_m_s": 2 * PI / derivada(beta, f, f * 1e-4), "impedancia_modo_ohm": Z,
            "E0_pico_V_m": math.sqrt(P / unidad)}


@segundo("litografia_resolucion_dosis", "apertura y diferencia de fases en el borde del foco", 1e-9)
def litografia(e, v):
    lam, NA, k1, d, u = (float(e[c]) for c in ("lambda_nm", "NA", "factor_k1", "dosis_mJ_cm2", "umbral_resist_mJ_cm2"))
    return {"CD_min_nm": raiz(lambda x: x * NA / lam - k1, 0.0, 100 * lam, 80), "DOF_total_nm": lam / NA / NA,
            "margen_dosis": raiz(lambda x: x * u - d, 0.0, 100.0, 80)}


@segundo("guia_canal_efectivo", "integración del perfil transversal y empalme con la onda evanescente", 1e-6)
def slab(e, v):
    n1, n2, d, lam = (float(e[c]) for c in ("n_nucleo", "n_revestimiento", "espesor_m", "lambda_vacio_m"))
    if not (n1 > n2 > 0 and d > 0 and lam > 0):
        return {}
    k0 = 2 * PI / lam
    h = d / 2
    V = k0 * h * math.sqrt(n1 * n1 - n2 * n2)

    def fallo(u):
        gam = math.sqrt(max(V * V - u * u, 0.0))
        E, dE = rk4(lambda s, y: [y[1], -u * u * y[0]], [1.0, 0.0], 1.0, 60)
        return dE + gam * E

    u = raiz(fallo, 1e-9, min(V, PI / 2 - 1e-9), 60)
    neff = math.sqrt(n1 * n1 - (u / (k0 * h)) ** 2)
    return {"indice_efectivo_TE0": neff, "parametro_V": V, "u_modo_fundamental": u}


@segundo("fibra_dispersion_modal", "rayos extremos exactos (el motor usa la aproximación de guiado débil)", 2e-2)
def fibra(e, v):
    n1, n2, a, lam, L = (float(e[c]) for c in ("n1", "n2", "radio_nucleo_m", "lambda_vacio_m", "longitud_m"))
    if not n1 > n2 > 0 or n1 / n2 > 1.02:  # la aproximación del motor solo vale en guiado débil
        return {}
    NA = n1 * math.cos(math.asin(n2 / n1))
    lento = L / (n2 / n1) * n1 / C0  # rayo en el ángulo crítico
    return {"apertura_numerica": NA, "parametro_V": 2 * PI / lam * a * NA, "tau_modal_s": lento - L * n1 / C0,
            "tau_cromatica_s": float(e["D_cromatica_ps_nm_km"]) * float(e["delta_lambda_nm"]) * L / 1000 * 1e-12}


@segundo("enlace_optico_modulado", "potencias lineales etapa a etapa", 1e-9)
def enlace(e, v):
    p = 1e-3 * 10 ** (float(e["potencia_fuente_dBm"]) / 10)
    p *= 10 ** (-float(e["atenuacion_fibra_dB"]) / 10) * 10 ** (-float(e["perdida_insercion_dB"]) / 10)
    p *= 10 ** (float(e["ganancia_dB"]) / 10)
    m, R = float(e["profundidad_modulacion"]), float(e["responsividad_A_W"])
    onda = [R * p * (1 + m * math.sin(2 * PI * i / 360)) for i in range(360)]
    return {"potencia_salida_mW": p * 1e3, "corriente_media_A": sum(onda) / 360, "corriente_pico_A": max(onda),
            "corriente_valle_A": min(onda)}


@segundo("calculadora_medis_amb_perdues_general", "partes real e imaginaria del índice complejo por el módulo", 1e-6)
def perdidas(e, v):
    f, er, td, s, mr, c = (float(e[k]) for k in ("frecuencia_hz", "epsilon_r", "tan_delta", "conductividad_S_m",
                                                  "mu_r", "c"))
    w = 2 * PI * f
    re, im = mr * er, mr * (er * td + s / (w * EPS0))
    nr = math.sqrt((math.hypot(re, im) + re) / 2)
    ni = math.sqrt((math.hypot(re, im) - re) / 2)
    if nr <= 0 or ni <= 0:
        return {}
    return {"alpha_atenuacion_Np_m": w / c * ni, "beta_fase_rad_m": w / c * nr, "longitud_onda_medio_m": c / f / nr,
            "impedancia_intrinseca_ohm.modulo": 4e-7 * PI * c * mr / math.hypot(nr, ni)}


@segundo("calculadora_cinematica_mru_mrua_parabolico", "integración numérica del tiro", 1e-8)
def tiro(e, v):
    if e["modo"] != "tiro_parabolico":
        return {}
    x0, y0, v0, th, g, t = (float(e[c]) for c in ("x0", "y0", "v0", "angulo_deg", "g", "t"))
    th = math.radians(th)
    if g <= 0 or v0 * math.sin(th) <= 0:
        return {}
    f = lambda s, y: [y[2], y[3], 0.0, -g]  # noqa: E731
    ini = [x0, y0, v0 * math.cos(th), v0 * math.sin(th)]
    x, y, vx, vy = rk4(f, ini, t, 50)
    ta = raiz(lambda s: rk4(f, ini, s, 50)[3], 0.0, 2 * v0 / g, 60)
    salida = {"x_actual_m": x, "y_actual_m": y, "vx_actual_m_s": vx, "altura_maxima_y_max_m": rk4(f, ini, ta, 50)[1]}
    if abs(vy) > 1e-9 * abs(v0):  # en el vértice no hay escala relativa con la que comparar
        salida["vy_actual_m_s"] = vy
    return salida


@segundo("calculadora_moviment_circular_mcu_mcua", "integración del giro y derivada de la trayectoria", 1e-5)
def circular(e, v):
    R, w0, al, t, th0 = (float(e[c]) for c in ("radio_m", "omega0_rad_s", "alpha_rad_s2", "t", "theta0_deg"))
    if e["modo"] != "mcua" or t <= 0:
        return {}
    ang = lambda s: math.radians(th0) + integral(lambda u: w0 + al * u, 0, s, 20)  # noqa: E731
    pos = lambda s: np.array([R * math.cos(ang(s)), R * math.sin(ang(s))])  # noqa: E731
    h = 1e-4
    acc = (pos(t + h) - 2 * pos(t) + pos(t - h)) / h ** 2
    return {"theta_final_rad": ang(t), "omega_final_rad_s": derivada(ang, t, 1e-3),
            "v_lineal_m_s": float(np.linalg.norm((pos(t + h) - pos(t - h)) / (2 * h))),
            "aceleracion_total_m_s2": float(np.linalg.norm(acc))}


@segundo("calculadora_fisica_relativista_especial", "transformación de Lorentz de sucesos", 1e-9)
def relatividad(e, v):
    b, m, tau, L = (float(e[c]) for c in ("beta", "masa_en_reposo_kg", "tiempo_propio_s", "longitud_propia_m"))
    if not 0 <= b < 1:
        return {}
    eta = math.atanh(b)
    boost = np.array([[math.cosh(eta), math.sinh(eta)], [math.sinh(eta), math.cosh(eta)]])
    ct, _ = boost @ [C0 * tau, 0.0]
    E, pc = boost @ [m * C0 * C0, 0.0]
    # la varilla se mide con los dos extremos simultáneos en el laboratorio
    inv = np.linalg.inv(boost)
    paso = float(inv[1] @ [0.0, 1.0])
    return {"tiempo_dilatado_s": float(ct) / C0, "longitud_contraida_m": L / paso,
            "momento_lineal_relativista_kg_m_s": float(pc) / C0, "energia_total_J": float(E)}


@segundo("niveles_atomicos_hidrogenoides", "equilibrio del átomo de Bohr resuelto para el radio", 1e-3)
def bohr(e, v):
    Z, n1, n2 = (int(e[c]) for c in ("Z", "n1", "n2"))
    m, k = 9.1093837015e-31, 1 / (4 * PI * EPS0)

    def energia(n):
        # m v r = n ħ y m v²/r = k Z e²/r² → mínimo de la energía en r
        E = lambda lr: (n * HBAR) ** 2 / (2 * m * math.exp(2 * lr)) - k * Z * QE ** 2 / math.exp(lr)  # noqa: E731
        lr = raiz(lambda x: derivada(E, x, 1e-4), math.log(1e-13), math.log(1e-7), 100)
        return E(lr)

    d = energia(n2) - energia(n1)
    if d == 0:
        return {}
    return {"E_n1_eV": energia(n1) / QE, "E_n2_eV": energia(n2) / QE, "delta_E_eV": d / QE,
            "frecuencia_Hz": abs(d) / H, "lambda_transicion_m": H * C0 / abs(d)}


@segundo("colision_relativista_conservacion", "rapidez del centro de masas y reflexión en él", 1e-6)
def choque_rel(e, v):
    m1, m2, v1, v2 = (float(e[c]) for c in ("m1_kg", "m2_kg", "v1_m_s", "v2_m_s"))
    P4 = lambda m, u: np.array([m * C0 / math.sqrt(1 - (u / C0) ** 2), m * u / math.sqrt(1 - (u / C0) ** 2)])  # noqa
    total = P4(m1, v1) + P4(m2, v2)
    b = float(total[1] / total[0])
    g = 1 / math.sqrt(1 - b * b)
    L = np.array([[g, -g * b], [-g * b, g]])
    finales = [np.linalg.inv(L) @ ((L @ P4(m, u)) * [1, -1]) for m, u in ((m1, v1), (m2, v2))]
    f1, f2 = (float(C0 * p[1] / p[0]) for p in finales)
    salida = {"beta_centro_masas": b, "E_total_J": float(total[0]) * C0, "p_total_kg_m_s": float(total[1])}
    if m1 == m2 and v2 == 0:
        salida["v2_final_m_s"] = f2
    else:
        salida.update(v1_final_m_s=f1, v2_final_m_s=f2)
    return salida


@segundo("magnetizacion_langevin_brillouin", "promedio de Boltzmann integrado sobre las orientaciones", 1e-8)
def langevin(e, v):
    if e["modo"] != "langevin":
        return {}
    m, B, T, Ms = (float(e[c]) for c in ("momento_magnetico_medio_J_T", "B_T", "T_K", "magnetizacion_saturacion_A_m"))
    x = m * B / (KB * T)
    if not 0 < x < 200:
        return {}
    peso = lambda u: math.exp(x * (u - 1))  # noqa: E731
    media = integral(lambda u: u * peso(u), -1, 1, 4000) / integral(peso, -1, 1, 4000)
    return {"argumento_alpha": x, "magnetizacion_relativa_M_sobre_Ms": media, "magnetizacion_A_m": Ms * media}


@segundo("viscoelasticidad_kelvin_voigt", "integración de la ecuación constitutiva", 1e-8)
def kelvin(e, v):
    E, eta, s, t = (float(e[c]) for c in ("modulo_elastico_Pa", "viscosidad_Pa_s", "tension_aplicada_Pa", "t_s"))
    if E <= 0 or eta <= 0 or t <= 0 or t > 50 * eta / E:
        return {}
    (eps,) = rk4(lambda u, y: [(s - E * y[0]) / eta], [0.0], t, 600)
    return {"deformacion": eps, "deformacion_asintotica": raiz(lambda x: E * x - s, -1e3, 1e3, 100)}


@segundo("tensor_tensiones_3d_principales", "raíces del polinomio característico", 1e-7)
def tensor3(e, v):
    xx, yy, zz, xy, xz, yz = (float(e[c]) for c in ("sxx_Pa", "syy_Pa", "szz_Pa", "sxy_Pa", "sxz_Pa", "syz_Pa"))
    I1 = xx + yy + zz
    I2 = xx * yy + yy * zz + zz * xx - xy * xy - yz * yz - xz * xz
    I3 = float(np.linalg.det([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]]))
    r = sorted(float(x.real) for x in np.roots([1.0, -I1, I2, -I3]))
    return {"tension_principal_max_Pa": r[2], "tension_principal_media_Pa": r[1], "tension_principal_min_Pa": r[0],
            "tension_von_mises_Pa": math.sqrt(I1 * I1 - 3 * I2), "criterio_tresca_Pa": r[2] - r[0]}


@segundo("aberraciones_seidel_aplicacion", "polinomio de aberración evaluado en el borde de la pupila", 1e-9)
def polinomio_seidel(e, v):
    W040, W131, W222, W220, W311, h, lam = (float(e[c]) for c in (
        "W040_esferica_lambdas", "W131_coma_lambdas", "W222_astigmatismo_lambdas", "W220_curvatura_campo_lambdas",
        "W311_distorsion_lambdas", "altura_campo_relativa", "longitud_onda_nm"))

    def W(rho, t):
        c = math.cos(t)
        return (W040 * rho ** 4 + W131 * h * rho ** 3 * c + W222 * (h * rho * c) ** 2 + W220 * (h * rho) ** 2
                + W311 * h ** 3 * rho * c)

    return {"W_borde_theta0_lambdas": W(1, 0), "W_borde_theta90_lambdas": W(1, PI / 2),
            "W_borde_theta180_lambdas": W(1, PI), "W_borde_theta0_nm": W(1, 0) * lam}


@segundo("oscilador_cuantico_armonico", "integración de las funciones de Hermite", 1e-6)
def hermite(e, v):
    m, f, n = float(e["masa_kg"]), float(e["frecuencia_Hz"]), int(e["n"])
    if not (m > 0 and f > 0 and 0 <= n <= 20):
        return {}
    w = 2 * PI * f
    x0 = math.sqrt(HBAR / (m * w))
    coef = [0] * n + [1]
    psi = lambda s: float(np.polynomial.hermite.hermval(s, coef)) * math.exp(-s * s / 2)  # noqa: E731
    lim = math.sqrt(2 * n + 1) + 7
    N = integral(lambda s: psi(s) ** 2, -lim, lim, 1500)
    x2 = integral(lambda s: s * s * psi(s) ** 2, -lim, lim, 1500) / N
    p2 = integral(lambda s: derivada(psi, s, 1e-4) ** 2, -lim, lim, 1500) / N
    E = HBAR * w * (x2 + p2) / 2
    return {"energia_nivel_J": E, "incertidumbre_posicion_m": x0 * math.sqrt(x2),
            "incertidumbre_momento_kg_m_s": HBAR / x0 * math.sqrt(p2),
            "producto_incertidumbre_J_s": HBAR * math.sqrt(x2 * p2)}


@segundo("dinamica_inversa_fuerza_variable", "ajuste de una parábola a cada terna y trabajo del impulso", 1e-8)
def inversa(e, v):
    t, x, m = [float(a) for a in e["tiempos_s"]], [float(a) for a in e["posiciones_m"]], float(e["masa_kg"])
    ac = [2 * float(np.polyfit(np.array(t[i - 1:i + 2]) - t[i], x[i - 1:i + 2], 2)[0]) for i in range(1, len(t) - 1)]
    return {"aceleracion_maxima_abs_m_s2": max(map(abs, ac)), "fuerza_maxima_abs_N": m * max(map(abs, ac))}


@segundo("dinamica_inversa_analitica", "derivadas numéricas de la posición", 1e-6)
def inversa_an(e, v):
    c, m, t = [float(a) for a in e["coeficientes_posicion"]], float(e["masa_kg"]), float(e["t_evaluacion_s"])
    x = lambda s: sum(a * s ** k for k, a in enumerate(c))  # noqa: E731
    vel = derivada(x, t, 1e-3)
    ac = derivada(lambda s: derivada(x, s, 1e-3), t, 1e-3)
    return {"posicion_m": x(t), "velocidad_m_s": vel, "aceleracion_m_s2": ac, "fuerza_N": m * ac,
            "energia_cinetica_J": 0.5 * m * vel * vel}

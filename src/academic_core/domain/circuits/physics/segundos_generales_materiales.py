# SPDX-License-Identifier: MIT
"""Segundos caminos de calculadoras generales, óptica, materiales, órbitas y fluidos."""

from __future__ import annotations

import cmath
import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, norma, raiz, rk4, segundo

PI = math.pi
EPS0 = 8.8541878128e-12
MU0 = 1.25663706212e-6
KE = 1 / (4 * PI * EPS0)
QE, HBAR, ME = 1.602176634e-19, 1.054571817e-34, 9.1093837015e-31
KB, H, C0 = 1.380649e-23, 6.62607015e-34, 299792458.0
G = 6.6743e-11


def _rot(dy, y0, t, n=400):
    return rk4(dy, y0, t, n)


@segundo("calculadora_conductors_i_capacitat_general", "sistema lineal de cargas y potenciales", 1e-8)
def conductores(e, v):
    R1, R2, R3 = (float(r) for r in e["radios_m"])
    Q1, Q2 = float(e["carga_Q1_C"]), float(e["carga_Q2_C"])
    if e["accion_tierra"] != "tierra_interior":
        return {}
    V1 = lambda q: KE * (q / R1 - q / R2 + (q + Q2) / R3)  # noqa: E731
    escala = abs(Q1) + abs(Q2) + 1e-12
    q = raiz(V1, -100 * escala, 100 * escala)
    return {"Q1_final_C": q, "V2_final_V": KE * (q + Q2) / R3}


@segundo("calculadora_magnetostatica_corrents_general", "suma de Biot y Savart sobre los lados", 1e-5)
def magnetostatica(e, v):
    if e["tipo"] != "espira_poligonal_regular":
        return {}
    n, R, I, z = int(e["n_lados"]), float(e["radio_circunscrito_m"]), float(e["corriente_I_A"]), float(
        e["distancia_eje_z_m"])
    if not 3 <= n <= 60 or R <= 0:
        return {}
    a = np.linspace(0, 2 * PI, n + 1)
    V = np.stack([R * np.cos(a), R * np.sin(a), np.zeros(n + 1)], axis=1)
    t = (np.arange(2000) + 0.5) / 2000

    def campo(h):
        total = 0.0
        for p, q in zip(V[:-1], V[1:]):
            r = np.array([0, 0, h]) - (p + t[:, None] * (q - p))
            total += np.sum(np.cross((q - p) / len(t), r)[:, 2] / np.linalg.norm(r, axis=1) ** 3)
        return float(MU0 * I / (4 * PI) * total)

    return {"campo_B_centro_T": campo(0.0), "campo_B_eje_T": campo(z), "apotema_m": norma((V[0] + V[1]) / 2),
            "longitud_costat_m": norma(V[1] - V[0])}


@segundo("calculadora_induccio_i_acoblament_general", "derivada numérica del flujo de la espira girando", 1e-6)
def induccion(e, v):
    if e["tipo"] != "espira_giratoria_solenoide" or float(e["dI_dt_A_s"]):
        return {}
    n, I, A, N, w, R, t = (float(e[c]) for c in (
        "n_espiras_por_metro", "I_solenoide_A", "area_espira_m2", "N_vueltas_espira", "velocidad_angular_rad_s",
        "resistencia_espira_Ohm", "tiempo_s"))
    if w == 0 or R <= 0:
        return {}
    B = MU0 * n * I
    flujo = lambda s: N * B * A * math.cos(w * s)  # noqa: E731
    fem = -derivada(flujo, t, 1e-4 / w)
    return {"campo_solenoide_T": B, "inductancia_mutua_maxima_H": flujo(0.0) / I if I else 0.0,
            "fem_inducida_total_V": fem, "corriente_inducida_A": fem / R, "potencia_joule_W": fem * fem / R}


@segundo("calculadora_poynting_i_medis_general", "flujo de E×H por la superficie del conductor", 1e-9)
def poynting(e, v):
    if e["tipo"] != "conductor_cilindrico_poynting":
        return {}
    r, L, s, I = (float(e[c]) for c in ("radio_m", "longitud_m", "conductividad_S_m", "corriente_A"))
    R = L / (s * integral(lambda x: 2 * PI * x, 0, r, 4))
    E, H_ = I * R / L, I / (2 * PI * r)
    return {"resistencia_conductor_Ohm": R, "campo_E_longitudinal_V_m": E, "poynting_superficie_W_m2": E * H_,
            "potencia_poynting_entrante_W": E * H_ * 2 * PI * r * L, "potencia_joule_disipada_W": I * I * R}


@segundo("calculadora_distribucio_lineal_general", "suma de los elementos de carga del arco", 1e-7)
def lineal(e, v):
    if e["tipo"] != "arco":
        return {}
    t1, t2, R, a, om, p0 = (float(e[c]) for c in ("theta_1", "theta_2", "R", "a", "omega", "phi_0"))
    lam = lambda t: a * math.sin(om * t + p0)  # noqa: E731
    Q = integral(lambda t: lam(t) * R, t1, t2, 400)
    Ex = integral(lambda t: -KE * lam(t) * math.cos(t) / R, t1, t2, 400)
    Ey = integral(lambda t: -KE * lam(t) * math.sin(t) / R, t1, t2, 400)
    return {"carrega_total_Q_C": Q, "potencial_centre_V": KE * Q / R, "Ex_centre_V_m": Ex, "Ey_centre_V_m": Ey}


@segundo("calculadora_cinematica_general_3d", "integración del movimiento", 1e-8)
def cinematica(e, v):
    if e["tipo"] != "tiro_parabolico":
        return {}
    a = np.array(e["aceleracion_m_s2"], float)
    y0 = list(e["posicion_inicial_m"]) + list(e["velocidad_inicial_m_s"])
    y = _rot(lambda s, y: [y[3], y[4], y[5], *a], [float(c) for c in y0], float(e["tiempo_s"]), 50)
    vel = np.array(y[3:])
    rap = float(np.linalg.norm(vel))
    if rap == 0:
        return {}
    at = float(vel @ a) / rap
    return {"posicion_r_m": y[:3], "velocidad_v_m_s": y[3:], "aceleracion_tangencial_m_s2": at,
            "aceleracion_normal_m_s2": math.sqrt(max(float(a @ a) - at * at, 0.0))}


@segundo("calculadora_sistemes_particules_colisions_general", "momento y restitución como sistema lineal", 1e-9)
def colision(e, v):
    if e["modo"] != "colision_1d":
        return {}
    m1, m2, u1, u2, ec = (float(e[c]) for c in ("m1_kg", "m2_kg", "v1_inicial_m_s", "v2_inicial_m_s",
                                                "coeficiente_restitucion_e"))
    a, b = np.linalg.solve([[m1, m2], [-1.0, 1.0]], [m1 * u1 + m2 * u2, ec * (u1 - u2)])
    return {"v1_final_m_s": float(a), "v2_final_m_s": float(b), "impulso_transmitido_N_s": float(m1 * (a - u1)),
            "energia_cinetica_final_J": float(0.5 * (m1 * a * a + m2 * b * b))}


@segundo("precesion_y_rotacion_libre", "integración de las ecuaciones de Euler", 1e-7)
def precesion(e, v):
    if e["modo"] != "libre":
        return {}
    I = [float(e[f"I{i}_kg_m2"]) for i in (1, 2, 3)]
    y = _euler(I, e["omega_inicial_rad_s"], float(e["t_evaluacion_s"]))
    return {"omega1_en_t_rad_s": y[0], "omega2_en_t_rad_s": y[1], "omega3_rad_s": y[2]}


def _euler(I, w0, t):
    f = lambda s, w: [(I[1] - I[2]) * w[1] * w[2] / I[0], (I[2] - I[0]) * w[2] * w[0] / I[1],  # noqa: E731
                      (I[0] - I[1]) * w[0] * w[1] / I[2]]
    return _rot(f, [float(c) for c in w0], t, 600)


@segundo("rotacion_libre_euler_general", "conservación de energía y del momento angular", 1e-7)
def euler_libre(e, v):
    I = [float(e[f"I{i}_kg_m2"]) for i in (1, 2, 3)]
    w0 = [float(c) for c in e["omega_inicial_rad_s"]]
    y = _euler(I, w0, float(e["t_evaluacion_s"]))
    return {"omega1_en_t_rad_s": y[0], "omega2_en_t_rad_s": y[1], "omega3_en_t_rad_s": y[2],
            "modulo_L_kg_m2_s": norma([a * b for a, b in zip(I, y)])}


@segundo("ondas_dispersion_viga", "derivadas numéricas de la relación de dispersión", 1e-6)
def viga(e, v):
    EI, rA, k = float(e["E_Pa"]) * float(e["I_m4"]), float(e["rhoA_kg_m"]), float(e["k_m1"])
    if k <= 0 or EI <= 0 or rA <= 0:
        return {}
    # EI ∂⁴y/∂x⁴ + ρA ∂²y/∂t² = 0 con y = cos(kx − ωt)
    w = lambda q: math.sqrt(EI * q ** 4 / rA)  # noqa: E731
    return {"omega_rad_s": w(k), "velocidad_fase_m_s": w(k) / k, "velocidad_grupo_m_s": derivada(w, k, k * 1e-3)}


@segundo("calculadora_snell_reflexio_total", "principio de Fermat y ecuaciones de Fresnel", 1e-6)
def snell(e, v):
    n1, n2, g = float(e["n1"]), float(e["n2"]), math.radians(float(e["angulo_incidencia_deg"]))
    if n1 <= 0 or n2 <= 0 or not 0 < g < PI / 2 or n1 * math.sin(g) >= n2:
        return {}
    xa = math.tan(g)  # el rayo parte de (0, 1) y cruza la interfaz en x = tan i
    t = math.asin(n1 * math.sin(g) / n2)
    xb = xa + math.tan(t)
    camino = lambda x: n1 * math.hypot(x, 1) + n2 * math.hypot(xb - x, 1)  # noqa: E731
    x = raiz(lambda s: derivada(camino, s, 1e-4), 0.0, xb)
    tt = math.atan2(xb - x, 1)
    ci, ct = math.cos(g), math.cos(tt)
    R = 0.5 * (((n1 * ci - n2 * ct) / (n1 * ci + n2 * ct)) ** 2 + ((n2 * ci - n1 * ct) / (n2 * ci + n1 * ct)) ** 2)
    return {"angulo_refraccion_deg": math.degrees(tt), "reflectancia_R": R, "transmitancia_T": 1 - R}


@segundo("calculadora_lents_primes_i_dioptres", "trazado de dos rayos principales", 1e-9)
def lente(e, v):
    if e["tipo"] != "lente_delgada" or "altura_objeto_y_m" not in e:
        return {}
    f, s, y = float(e["distancia_focal_f_m"]), float(e["posicion_objeto_s_m"]), float(e["altura_objeto_y_m"])
    if y == 0 or f == 0:
        return {}
    # rayo por el centro: y2 = (y/s)·x ; rayo paralelo: y2 = y − (y/f)·x
    x, y2 = np.linalg.solve([[-y / s, 1.0], [y / f, 1.0]], [0.0, y])
    return {"posicion_imagen_s_prima_m": float(x), "altura_imagen_y_prime_m": float(y2),
            "aumento_lateral_m": float(y2 / y)}


@segundo("calculadora_optica_matricial_abcd", "trazado de dos rayos a través de los elementos", 1e-9)
def abcd(e, v):
    def trazar(y, th):
        for el in e["elementos"]:
            if el["tipo"] == "propagacion":
                y += float(el["d"]) * th
            elif el["tipo"] == "lente":
                th -= y / float(el["f"])
            else:
                raise KeyError
        return y, th

    A, C = trazar(1.0, 0.0)
    B, D = trazar(0.0, 1.0)
    return {"A": A, "B": B, "C": C, "D": D}


@segundo("aberracion_esferica_lente", "intersección vectorial del rayo con la superficie esférica", 1e-7)
def aberracion(e, v):
    n, f, y = float(e["indice_n"]), float(e["focal_paraxial_m"]), float(e["altura_rayo_m"])
    R = (n - 1) * f
    if not 0 < y < R or n <= 1:
        return {}
    radio = float(e["radio_lente_m"])
    t = R - math.sqrt(R * R - radio * radio)  # espesor; la cara convexa recibe el rayo, la plana lo devuelve
    centro = np.array([R, 0.0])
    punto = np.array([R - math.sqrt(R * R - y * y), y])
    normal = (punto - centro) / R  # apunta hacia el aire
    d = np.array([1.0, 0.0])
    ci = -float(d @ normal)
    dentro = d / n + (ci / n - math.sqrt(1 - (1 - ci * ci) / n ** 2)) * normal
    y_salida = punto[1] + dentro[1] * (t - punto[0]) / dentro[0]
    seno = n * dentro[1]  # Snell en la cara plana: se conserva la componente tangencial
    foco = t - y_salida * math.sqrt(1 - seno * seno) / seno
    paraxial = R / (n - 1) + t * (1 - 1 / n)
    return {"focal_marginal_m": float(foco), "aberracion_longitudinal_m": float(paraxial - foco)}


@segundo("dispersion_vidrio_catalogo", "coeficientes de Sellmeier publicados del N-BK7", 2e-5)
def sellmeier(e, v):
    if e["vidrio"] != "N-BK7":
        return {}
    l2 = float(e["longitud_onda_um"]) ** 2
    n = math.sqrt(1 + sum(b * l2 / (l2 - c) for b, c in (
        (1.03961212, 0.00600069867), (0.231792344, 0.0200179144), (1.01046945, 103.560653))))
    return {"indice_n": n}


@segundo("cristalografia_reticular", "recuento de la red y distancia entre planos", 1e-9)
def cristal(e, v):
    a, hkl = float(e["constante_red_m"]), [int(e[c]) for c in ("h", "k", "l")]
    base = {"fcc": [(0, 0, 0), (.5, .5, 0), (.5, 0, .5), (0, .5, .5)], "bcc": [(0, 0, 0), (.5, .5, .5)],
            "sc": [(0, 0, 0)]}.get(str(e["estructura"]).lower())
    if not base or not any(hkl) or a <= 0:
        return {}
    vecinos = [norma([a * (p[i] + d[i]) for i in range(3)]) for p in base
               for d in np.ndindex(3, 3, 3) for d in [tuple(x - 1 for x in d)] if any(np.add(p, d))]
    r = min(vecinos) / 2
    reciproco = [2 * PI * c / a for c in hkl]
    return {"espaciado_d_hkl_m": 2 * PI / norma(reciproco), "densidad_atomica_m3": len(base) / a ** 3,
            "factor_empaquetamiento": len(base) * 4 / 3 * PI * r ** 3 / a ** 3}


@segundo("banda_parabolica_dos", "recuento de estados en el espacio k", 1e-6)
def banda(e, v):
    m, k, E = float(e["masa_efectiva_rel"]) * ME, float(e["k_m1"]), float(e["E_evaluacion_eV"]) * QE
    if E <= 0 or m <= 0:
        return {}
    Ek = lambda q: (HBAR * q) ** 2 / (2 * m)  # noqa: E731
    estados = lambda en: raiz(lambda q: Ek(q) - en, 0.0, 1e12, 100) ** 3 / (3 * PI ** 2)  # noqa: E731
    return {"energia_en_k_eV": Ek(k) / QE, "velocidad_grupo_m_s": derivada(Ek, k, k * 1e-3) / HBAR,
            "dos_en_E_por_J_m3": derivada(estados, E, E * 1e-3)}


@segundo("union_pn_canonica", "integración de Poisson en la zona de carga espacial", 1e-6)
def union(e, v):
    Nd, Na, Vr, T = float(e["Nd_m3"]), float(e["Na_m3"]), float(e["V_aplicada_V"]), float(e["T_K"])
    ni = v["ni_m3"]
    if e.get("material_id") != "Si":
        return {}
    eps = 11.7 * EPS0
    Vbi = KB * T / QE * math.log(Nd * Na / ni ** 2)

    def caida(W):
        xp = W * Nd / (Na + Nd)
        campo = lambda x: -QE * Na * (x + xp) / eps if x < 0 else -QE * (Na * xp - Nd * x) / eps  # noqa: E731
        return -integral(campo, -xp, 0.0, 20) - integral(campo, 0.0, W - xp, 20)

    W = raiz(lambda x: caida(x) - (Vbi + Vr), 1e-12, 1e-2, 100)
    return {"Vbi_V": Vbi, "anchura_W_m": W, "xn_m": W * Na / (Na + Nd), "Emax_V_m": QE * Na * W * Nd / (Na + Nd) / eps}


@segundo("heterounion_bandas", "posiciones de los bordes de banda respecto al vacío", 1e-9)
def heterounion(e, v):
    c1, c2 = -float(e["afinidad1_eV"]), -float(e["afinidad2_eV"])
    val1, val2 = c1 - v["Eg1_eV"], c2 - v["Eg2_eV"]
    return {"dEc_eV": c2 - c1, "dEv2_menos_Ev1_eV": val2 - val1}


@segundo("contacto_metal_semiconductor", "alineación de niveles respecto al vacío", 1e-9)
def metal(e, v):
    phi, chi, Eg, pos = (float(e[c]) for c in ("trabajo_metal_eV", "afinidad_electronica_eV", "Eg_eV",
                                                "posicion_fermi_desde_banda_eV"))
    if e["tipo"] != "n":
        return {}
    ec, ev, fermi_m = -chi, -chi - Eg, -phi
    fermi_s = ec - pos
    return {"barrera_n_eV": ec - fermi_m, "barrera_p_eV": fermi_m - ev, "tension_incorporada_Vbi_eV": fermi_s - fermi_m}


@segundo("calculadora_gravitacio_kepler_orbites", "integración de media órbita", 1e-6)
def kepler(e, v):
    M, rp, ra, r = float(e["masa_central_kg"]), float(e["r_periapsis_m"]), float(e["r_apoapsis_m"]), float(e["r_eval_m"])
    mu = G * M
    if not 0 < rp < ra:
        return {}
    # v en los ápsides: conservación de la energía y del momento angular
    vp = raiz(lambda x: x * x / 2 - mu / rp - ((x * rp / ra) ** 2 / 2 - mu / ra), 1.0, math.sqrt(2 * mu / rp), 100)
    a = (rp + ra) / 2

    def f(s, y):
        d3 = math.hypot(y[0], y[1]) ** 3
        return [y[2], y[3], -mu * y[0] / d3, -mu * y[1] / d3]

    T0 = 2 * PI * math.sqrt(a ** 3 / mu)
    medio = raiz(lambda t: _rot(f, [rp, 0.0, 0.0, vp], t, 300)[1], 0.3 * T0, 0.7 * T0, 40)
    return {"v_periapsis_m_s": vp, "v_apoapsis_m_s": vp * rp / ra, "periodo_orbital_s": 2 * medio,
            "v_escape_eval_m_s": math.sqrt(2 * integral(lambda u: mu, 0, 1 / r, 4)),
            "momento_angular_especifico_m2_s": rp * vp}


@segundo("potencial_efectivo_orbita", "raíces numéricas de la energía radial", 1e-7)
def efectivo(e, v):
    mu, h, eps, r = (float(e[c]) for c in ("mu_m3_s2", "h_especifico_m2_s", "eps_energia_J_kg", "r_m"))
    U = lambda x: h * h / (2 * x * x) - mu / x  # noqa: E731
    r0 = h * h / mu
    if not U(r0) < eps < 0:
        return {}
    return {"U_efectivo_en_r_J_kg": U(r), "r_periapsis_m": raiz(lambda x: U(x) - eps, r0 / 3, r0, 100),
            "r_apoapsis_m": raiz(lambda x: U(x) - eps, r0, -2 * mu / eps, 100)}


@segundo("calculadora_maniobres_hohmann", "integración de la elipse de transferencia", 1e-6)
def hohmann(e, v):
    mu, r1, r2 = G * float(e["masa_central_kg"]), float(e["r_inicial_m"]), float(e["r_final_m"])
    if not 0 < r1 < r2:
        return {}
    vc1, vc2 = math.sqrt(mu / r1), math.sqrt(mu / r2)
    vt = raiz(lambda x: x * x / 2 - mu / r1 - ((x * r1 / r2) ** 2 / 2 - mu / r2), vc1, math.sqrt(2 * mu / r1), 100)

    def f(s, y):
        d3 = math.hypot(y[0], y[1]) ** 3
        return [y[2], y[3], -mu * y[0] / d3, -mu * y[1] / d3]

    T0 = PI * math.sqrt(((r1 + r2) / 2) ** 3 / mu)
    t = raiz(lambda s: _rot(f, [r1, 0.0, 0.0, vt], s, 500)[1], 0.5 * T0, 1.5 * T0, 34)
    d1, d2 = vt - vc1, vc2 - vt * r1 / r2
    return {"delta_v1_m_s": d1, "delta_v2_m_s": d2, "delta_v_total_m_s": d1 + d2, "tiempo_transferencia_s": t}


@segundo("navier_stokes_canal_2d", "serie analítica transitoria del flujo de Couette", 2e-2)
def couette(e, v):
    if e["modo"] != "couette":
        return {}
    Hc, rho, mu, dt, n, U = (float(e[c]) for c in ("altura_canal_m", "densidad_kg_m3", "viscosidad_dinamica_Pa_s",
                                                    "dt_s", "pasos_temporales", "velocidad_pared_superior_m_s"))
    ny, nu, t = int(e["ny"]), mu / rho, dt * n

    def u(y):
        s = y / Hc
        return U * (s + sum(2 * (-1) ** k / (k * PI) * math.sin(k * PI * s) * math.exp(-nu * (k * PI / Hc) ** 2 * t)
                            for k in range(1, 60)))

    celdas = [u((j + 0.5) * Hc / ny) for j in range(ny)]
    return {"velocidad_maxima_m_s": max(celdas), "velocidad_media_m_s": sum(celdas) / ny}


@segundo("elasticidad_deformacion", "integración de la fuerza durante el alargamiento", 1e-9)
def traccion(e, v):
    if e["modo"] != "traccion":
        return {}
    N, L, A, E = (float(e[c]) for c in ("N", "L_m", "area_m2", "E_Pa"))
    alarg = raiz(lambda d: E * A * d / L - N, -abs(N) * L / (E * A) * 2 - 1e-12, abs(N) * L / (E * A) * 2 + 1e-12, 100)
    return {"alargamiento_m": alarg, "deformacion_unitaria": alarg / L, "tension_Pa": E * alarg / L,
            "energia_deformacion_J": integral(lambda d: E * A * d / L, 0, alarg, 4)}


@segundo("fuerza_hidrostatica_plana", "integración de la presión franja a franja", 1e-9)
def hidrostatica(e, v):
    if "profundidad_agua_m" in e:
        rho, g, b, H = (float(e[c]) for c in ("densidad_kg_m3", "g_m_s2", "ancho_m", "profundidad_agua_m"))
        F = integral(lambda z: rho * g * z * b, 0.0, H, 20)
        zcp = integral(lambda z: rho * g * z * z * b, 0.0, H, 20) / F
        return {"fuerza_N": F, "profundidad_centro_presion_m": zcp}
    rho, g, b, L, hc = (float(e[c]) for c in ("densidad_kg_m3", "g_m_s2", "ancho_m", "longitud_m",
                                              "profundidad_centroide_m"))
    s = math.sin(math.radians(float(e["angulo_inclinacion_grados"])))
    p = lambda x: rho * g * (hc + x * s)  # noqa: E731  x medido desde el centroide
    F = integral(lambda x: p(x) * b, -L / 2, L / 2, 20)
    if F == 0:
        return {}
    xcp = integral(lambda x: x * p(x) * b, -L / 2, L / 2, 20) / F
    return {"fuerza_N": F, "profundidad_centro_presion_m": hc + xcp * s}


@segundo("perdida_carga_darcy", "perfil de Hagen-Poiseuille integrado", 1e-8)
def darcy(e, v):
    if e["modo"] != "laminar":
        return {}
    D, L, V, rho, mu, g = (float(e[c]) for c in ("diametro_m", "longitud_m", "velocidad_m_s", "densidad_kg_m3",
                                                 "viscosidad_dinamica_pa_s", "g_m_s2"))
    R = D / 2
    media_unit = integral(lambda r: (R * R - r * r) / (4 * mu) * 2 * PI * r, 0, R, 200) / (PI * R * R)
    dp = V / media_unit * L
    return {"caida_presion_Pa": dp, "perdida_carga_m": dp / (rho * g),
            "factor_friccion": dp / (L / D * rho * V * V / 2) if V else 0.0, "numero_reynolds": rho * V * D / mu}


@segundo("elasticidad_poisson_corte", "ley de Hooke tridimensional resuelta como sistema", 1e-9)
def poisson(e, v):
    E, nu, s, t = (float(e[c]) for c in ("E_Pa", "coeficiente_poisson", "tension_axial_Pa", "tension_cortante_Pa"))
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    C = [[lam + 2 * mu, lam, lam], [lam, lam + 2 * mu, lam], [lam, lam, lam + 2 * mu]]
    ex, ey, _ = np.linalg.solve(C, [s, 0.0, 0.0])
    hidro = np.linalg.solve(C, [1.0, 1.0, 1.0])
    return {"deformacion_axial": float(ex), "deformacion_lateral": float(ey), "modulo_corte_G_Pa": mu,
            "modulo_bulk_K_Pa": float(1 / hidro.sum()), "distorsion_cortante": t / mu}


@segundo("tensor_tensiones_2d", "autovalores del tensor y giro por matriz de rotación", 1e-9)
def tensor(e, v):
    sx, sy, txy, sz, g = (float(e[c]) for c in ("sigma_xx_Pa", "sigma_yy_Pa", "tau_xy_Pa", "sigma_zz_Pa",
                                                "angulo_grados"))
    S = np.array([[sx, txy], [txy, sy]])
    s2, s1 = np.linalg.eigvalsh(S)
    a = math.radians(g)
    R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
    T = R @ S @ R.T
    tres = np.array([[sx, txy, 0], [txy, sy, 0], [0, 0, sz]])
    dev = tres - np.trace(tres) / 3 * np.eye(3)
    return {"sigma1_Pa": float(s1), "sigma2_Pa": float(s2), "sigma_x_prima_Pa": float(T[0, 0]),
            "tau_xprima_yprima_Pa": float(T[0, 1]), "sigma_von_mises_Pa": math.sqrt(1.5 * float(np.sum(dev * dev)))}


@segundo("histeresis_magnetica_puntos", "integral de línea del ciclo por tramos", 1e-9)
def histeresis(e, v):
    p = [(float(h), float(b)) for h, b in e["puntos_H_B"]]
    lazo = list(zip(p, p[1:] + p[:1]))
    area = abs(sum((b2 - b1) * (h1 + h2) / 2 for (h1, b1), (h2, b2) in lazo))
    return {"perdida_por_ciclo_J_m3": area}


@segundo("plasticidad_endurecimiento_puntos", "integración de la curva interpolada", 1e-6)
def plasticidad(e, v):
    E, sy = float(e["E_Pa"]), float(e["limite_elastico_Pa"])
    pts = [(float(d), float(s)) for d, s in e["puntos_tension_deformacion"]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    if len(pts) < 2 or abs(ys[1] - sy) > 1e-9 * sy or abs(xs[1] - sy / E) > 1e-9 * sy / E:
        return {}  # la energía elástica σy²/2E exige que el primer tramo sea el elástico
    total = sum(integral(lambda x: float(np.interp(x, xs, ys)), a, b, 4) for a, b in zip(xs, xs[1:]))
    elast = sy * sy / (2 * E)
    return {"energia_por_unidad_volumen_J_m3": total, "energia_elastica_J_m3": elast,
            "energia_plastica_J_m3": total - elast}


@segundo("calculadora_incidencia_oblicua_i_conductors", "condiciones de contorno resueltas como sistema", 1e-7)
def oblicua(e, v):
    if e["tipo_medio_2"] != "dielectrico":
        return {}
    n1, n2, g, P = (float(e[c]) for c in ("n1", "n2", "angulo_incidencia_deg", "potencia_incidente_W_m2"))
    ti = math.radians(g)
    kx = n1 * math.sin(ti)
    if kx >= n2:
        return {}
    ci, ct = math.cos(ti), cmath.sqrt(n2 * n2 - kx * kx).real / n2
    # TE: continuidad de Ey y Hx. TM: continuidad de Ex y Hy.
    rte, tte = np.linalg.solve([[-1.0, 1.0], [n1 * ci, n2 * ct]], [1.0, n1 * ci])
    rtm, ttm = np.linalg.solve([[ci, ct], [-n1, n2]], [ci, n1])
    return {"angulo_refraccion_deg": math.degrees(math.acos(ct)), "rho_TE.re": float(rte), "tau_TE.re": float(tte),
            "rho_TM.modulo": abs(float(rtm)), "tau_TM.re": float(ttm), "reflectividad_TE_R": float(rte) ** 2,
            "reflectividad_TM_R": float(rtm) ** 2}

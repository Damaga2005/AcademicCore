# SPDX-License-Identifier: MIT
"""Segundos caminos de ondas planas, interfaces, radar y óptica de polarización."""

from __future__ import annotations

import cmath
import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, norma, raiz, segundo

PI = math.pi
EPS0 = 8.8541878128e-12
MU0 = 1.25663706212e-6
C0 = 299792458.0
H, KB = 6.62607015e-34, 1.380649e-23


def _c(x):
    if isinstance(x, dict):
        return complex(x["re"], x["im"])
    if isinstance(x, (list, tuple)):
        return complex(x[0], x[1])
    return complex(x)


def _vec(x):
    return np.array([_c(a) for a in x])


def _eta0(c):
    return 4e-7 * PI * c


@segundo("ona_plana_direccio_arbitraria_i_retards", "ecuación de Faraday y proyección de cada sensor", 2e-3)
def direccion(e, v):
    k = np.array(e["u_p"], float)
    k /= np.linalg.norm(k)
    E = np.array(e["u_e"], float)
    E = E / np.linalg.norm(E) * float(e["E0"])
    u = C0 / float(e["n"])
    mu = MU0
    Hf = np.cross(k, E) / (mu * u)  # ∇×E = −μ ∂H/∂t
    S = float(np.linalg.norm(np.cross(E, Hf)))  # valor instantáneo de pico
    ret = [float(k @ np.array(p, float)) / u for p in e["sensors_pos"]]
    return {"H0_A_m": float(np.linalg.norm(Hf)), "densitat_poynting_W_m2": S, "retards_sensors_s": ret,
            "v_prop_m_s": u}


@segundo("incidencia_normal_dielectric_reflexio_transmissio", "continuidad de E y H resuelta como sistema", 1e-9)
def normal(e, v):
    n1, n2, E = float(e["n1"]), float(e["n2"]), float(e["E_inc_pic"])
    if E == 0:
        return {}
    er, et = np.linalg.solve([[1.0, -1.0], [n1, n2]], [-E, n1 * E])
    R = (er / E) ** 2
    return {"E_ref_pic_V_m": float(er), "E_tra_pic_V_m": float(et), "reflectancia_R": float(R),
            "transmitancia_T": float(1 - R),
            "retard_eco_s": 2 * abs(float(e["z_interficie_m"]) - float(e["z_sensor_m"])) / C0 * n1}


def _rebotes(n0, n1, n2, E, ida_vuelta=4):
    """Ecos sucesivos de una lámina siguiendo un pulso de cara a cara."""
    f = lambda a, b: ((a - b) / (a + b), 2 * a / (a + b))  # noqa: E731
    r01, t01 = f(n0, n1)
    r10, t10 = f(n1, n0)
    r12, t12 = f(n1, n2)
    refl, trans, pulso = [r01 * E], [], t01 * E
    for _ in range(ida_vuelta):
        trans.append(pulso * t12)
        atras = pulso * r12
        refl.append(atras * t10)
        pulso = atras * r10
    return refl, trans


@segundo("multiples_reflexions_slab_dielectric", "seguimiento del pulso en cada cara", 1e-9)
def lamina(e, v):
    n0, n1, d, D, E = (float(e[c]) for c in ("n0", "n1", "grosor_d_m", "distancia_antenas_m", "E_in_V"))
    refl, trans = _rebotes(n0, n1, n0, E)
    return {"ecos_reflexio_CH1_V": refl[:len(v["ecos_reflexio_CH1_V"])],
            "ecos_transmissio_CH2_V": trans[:len(v["ecos_transmissio_CH2_V"])], "t_transito_muestra_s": d * n1 / C0}


@segundo("calculadora_medis_estratificats_slabs", "seguimiento del pulso en cada cara", 1e-9)
def estratos(e, v):
    c, n0, n1, n2, d, E = (float(e[k]) for k in ("c", "n0", "n1", "n2", "grosor_d_m", "E_incidente_V"))
    refl, trans = _rebotes(n0, n1, n2, E)
    return {"amplitud_eco_r1_V": refl[0], "amplitud_eco_r2_V": refl[1], "amplitud_eco_r3_V": refl[2],
            "amplitud_transmision_t1_V": trans[0], "amplitud_transmision_t2_V": trans[1],
            "tiempo_transito_ida_s": d * n1 / c}


@segundo("radar_pulsat_abast_atenuacio_i_ambiguitat", "integración del pulso y búsqueda del alcance", 1e-6)
def radar(e, v):
    c, n, al, A, Um, E, T, rho = (float(e[k]) for k in (
        "c_m_s", "n", "alpha_Np_m", "area_rx_m2", "u_min_J", "E_pk_V_m", "T_fwhm_s", "rho_target"))
    if not e.get("fwhm_en_camp") or al < 0:
        return {}
    eta = _eta0(c) / n
    sigma = T / (2 * math.sqrt(2 * math.log(2)))  # FWHM del campo gaussiano
    flu = integral(lambda t: (E * math.exp(-t * t / (2 * sigma * sigma))) ** 2 / eta, -8 * sigma, 8 * sigma, 2000)
    margen = lambda L: math.log(rho * flu * A / Um) - 4 * al * L  # noqa: E731
    if margen(0) <= 0 or margen(1e4) >= 0:
        return {}
    L = raiz(margen, 0.0, 1e4, 100)
    t = 2 * L * n / c
    return {"fluencia_tx_J_m2": flu, "L_max_m": L, "T_vol_max_s": t, "f_rep_max_Hz": 1 / t}


@segundo("triangulacio_radar_directe_i_reflexio_terra", "corte de los dos rayos fijados por sus ángulos", 2e-3)
def radar_tri(e, v):
    h, t1, t2 = (float(e[k]) for k in ("H_torre_m", "theta1_deg", "theta2_deg"))
    a, b = math.tan(math.radians(t1)), math.tan(math.radians(t2 - 90.0))
    if not b > a > 0:
        return {}
    # directo: z − h = x·a ; reflejado (antena imagen): z + h = x·b
    x, z = np.linalg.solve([[-a, 1.0], [-b, 1.0]], [h, -h])
    recorrido = float(e["c_m_s"]) * float(e["delta_T_s"])  # el enunciado sobredetermina la figura
    if abs(math.hypot(x, z + h) - math.hypot(x, z - h) - recorrido) > 2e-3 * recorrido:
        return {}
    return {"H_avio_m": float(z), "L_distancia_horitzontal_m": float(x),
            "longitud_raig_directe_m": math.hypot(x, z - h), "longitud_raig_reflectit_m": math.hypot(x, z + h)}


@segundo("ona_plana_1d_harmonico_medi", "relaciones de Maxwell con los vectores del enunciado", 1e-7)
def plana_1d(e, v):
    c, f, H0, n = (float(e[k]) for k in ("c", "frecuencia", "H0", "n"))
    k = {"+z": (0, 0, 1), "-z": (0, 0, -1), "+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0),
         "-y": (0, -1, 0)}[e["direccion"]]
    h = np.array(e["dir_H"], float)
    h /= np.linalg.norm(h)
    eta = _eta0(c) / n
    E = -eta * np.cross(k, H0 * h)
    S = np.cross(E, H0 * h) / 2
    return {"amplitud_E0_V_m": float(np.linalg.norm(E)), "direccion_E": [float(x) for x in E / np.linalg.norm(E)],
            "vector_poynting_medio": [float(x) for x in S], "longitud_onda_m": c / n / f,
            "numero_onda_k_rad_m": 2 * PI * f * n / c}


@segundo("ona_plana_3d_complexa_transversalitat", "transversalidad resuelta como ecuación para la componente libre", 1e-7)
def plana_3d(e, v):
    c, n = float(e["c"]), float(e["n"])
    k = np.array(e["k_vec"], float)
    Ey, Ez = complex(e["Ey_re"], e["Ey_im"]), complex(e["Ez_re"], e["Ez_im"])
    Ex = -(k[1] * Ey + k[2] * Ez) / k[0]
    E = np.array([Ex, Ey, Ez])
    eta = _eta0(c) / n
    S = float(np.sum(np.abs(E) ** 2)) / (2 * eta)
    u = k / np.linalg.norm(k)
    return {"D_re": float(Ex.real), "D_im": float(Ex.imag), "densidad_potencia_media_W_m2": S,
            "vector_poynting_medio": [float(S * x) for x in u],
            "frecuencia_hz": float(np.linalg.norm(k)) * c / n / (2 * PI)}


@segundo("ona_plana_condicions_contorn_fase_i_polaritzacio", "potencia media y ecuación de Faraday", 1e-6)
def contorno_fase(e, v):
    c, n, f, P = (float(e[k]) for k in ("c", "n", "frecuencia", "potencia_media"))
    eta = _eta0(c) / n
    fijo, por_a = _vec(e["campo_fijo"]), _vec(e["campo_por_A"])
    total = 2 * eta * P / float(e["E0"]) ** 2
    resto = total - float(np.sum(np.abs(fijo) ** 2))
    if resto <= 0:
        return {}
    modulo = math.sqrt(resto / float(np.sum(np.abs(por_a) ** 2)))
    u = np.array(e["direccion_propagacion"], float)
    u /= np.linalg.norm(u)
    return {"modulo_A": modulo, "k_modulo_rad_m": 2 * PI * f * n / c, "alpha_rad_m": 2 * PI * f * n / c * abs(u[1])}


@segundo("calculadora_ona_plana_general", "ecuación de Faraday componente a componente", 1e-7)
def plana_general(e, v):
    c, f, er, mr = (float(e[k]) for k in ("c", "frecuencia", "epsilon_r", "mu_r"))
    k = np.array(e["k_vec"], float)
    E = np.array([_c(e["campo_E"][x]) for x in ("Ex", "Ey", "Ez")])
    w = 2 * PI * f
    # solo con k coherente con la frecuencia y sin reescalado por potencia
    if "escalar_por_potencia" in e or abs(np.linalg.norm(k) / (w * math.sqrt(er * mr) / c) - 1) > 1e-6:
        return {}
    mu = 4e-7 * PI * mr
    Hf = np.cross(k, E) / (w * mu)
    S = np.real(np.cross(E, np.conj(Hf))) / 2
    salida = {"vector_poynting_medio": [float(x) for x in S], "longitud_onda_m": 2 * PI / float(np.linalg.norm(k))}
    for i, eje in enumerate("xyz"):
        salida[f"H{eje}_re"], salida[f"H{eje}_im"] = float(Hf[i].real), float(Hf[i].imag)
    return salida


@segundo("inversio_parametres_ona_plana_i_potencia", "transversalidad y potencia con los parámetros devueltos", 1e-6)
def inversion(e, v):
    c, f, P = (float(e[k]) for k in ("c", "frecuencia", "potencia_media"))
    k = 2 * PI * f / c
    campo = _vec(e["campo_fijo"]) + v["parametro_a"] * _vec(e["campo_por_a"])
    E0 = math.sqrt(2 * P * _eta0(c)) / float(np.linalg.norm(campo))
    fija = np.array(e["direccion_fija"], float)
    por_c = np.array(e["direccion_por_c"], float)
    u = fija + v["parametro_c"] * por_c
    u /= np.linalg.norm(u)
    return {"k_modulo_rad_m": k, "E0_V_m": E0, "u_k": [float(x) for x in u]}


@segundo("ona_plana_medi_permetivitat_i_potencia_ajustada", "relación de dispersión y potencia del fasor", 1e-7)
def medio(e, v):
    c, er, ky, P = (float(e[k]) for k in ("c", "epsilon_r", "k_y", "potencia_sobre_eta"))
    n = math.sqrt(er)
    eta = _eta0(c) / n
    E = _vec(e["campo"])
    escala = math.sqrt(2 * eta * (P * eta) / float(np.sum(np.abs(E) ** 2)))
    return {"indice_refraccion": n, "impedancia_intrinseca_ohm": eta, "frecuencia_hz": ky * c / n / (2 * PI),
            "E0_V_m": escala, "potencia_media_W_m2": P * eta}


@segundo("condiciones_contorno_em_general", "proyectores normal y tangente", 1e-9)
def contorno(e, v):
    n = np.array(e["normal"], float)
    n /= np.linalg.norm(n)
    P = np.eye(3) - np.outer(n, n)
    E1, E2, H1, H2, D1, D2, B1, B2, K = (_vec(e[k]) for k in (
        "E1", "E2", "H1", "H2", "D1", "D2", "B1", "B2", "corriente_superficial_A_m"))
    rho = _c(e["carga_superficial_C_m2"])
    res = {"residuo_E_tangencial_V_m": (np.linalg.norm(P @ (E2 - E1)), np.linalg.norm(E1) + np.linalg.norm(E2)),
           "residuo_H_tangencial_A_m": (np.linalg.norm(np.cross(n, H2 - H1) - K),
                                        np.linalg.norm(H1) + np.linalg.norm(H2)),
           "residuo_D_normal_C_m2": (abs(n @ (D2 - D1) - rho), np.linalg.norm(D1) + np.linalg.norm(D2)),
           "residuo_B_normal_T": (abs(n @ (B2 - B1)), np.linalg.norm(B1) + np.linalg.norm(B2))}
    return {k: (0.0 if x <= 1e-9 * s else float(x)) for k, (x, s) in res.items()}


@segundo("calculadora_camps_curvilinis_i_vectors", "proyección por mínimos cuadrados", 1e-9)
def proyeccion(e, v):
    if e["modo"] != "descomposicio_ortogonal":
        return {}
    w, u = np.array(e["v"], float), np.array(e["u"], float)
    k = float(np.linalg.lstsq(u[:, None], w, rcond=None)[0][0])
    return {"p_paralelo": [float(k * x) for x in u], "q_ortogonal": [float(x) for x in w - k * u],
            "norma_p": norma(k * u), "norma_q": norma(w - k * u)}


@segundo("calculadora_polaritzacio_i_cascada_retardadors", "parámetros de Stokes por las matrices de Pauli", 1e-8)
def stokes(e, v):
    E = np.array([_c(e["campo_E"]["Ex"]), _c(e["campo_E"]["Ey"])])
    pauli = [np.eye(2), np.diag([1, -1]), np.array([[0, 1], [1, 0]]), np.array([[0, -1j], [1j, 0]])]
    S = [float(np.real(np.conj(E) @ m @ E)) for m in pauli]
    eta = float(e["impedancia_intrinseca_ohm"])
    psi = math.degrees(math.atan2(S[2], S[1]) / 2)
    return {"stokes_S0": S[0], "stokes_S1": S[1], "stokes_S2": S[2], "potencia_inicial_W_m2": S[0] / (2 * eta),
            "inclinacion_eje_mayor_psi_deg": abs(psi) if abs(abs(psi) - 90) < 1e-9 else psi}


@segundo("calculadora_electrostatica_continua_simetries", "integración de la densidad y del campo", 1e-7)
def esfera(e, v):
    if e["simetria"] != "esferica" or float(e["radio_interior_m"]) != 0:
        return {}
    R, r, n, r0 = float(e["radio_exterior_m"]), float(e["r_eval_m"]), float(e["perfil"]["n"]), float(
        e["perfil"]["rho_0"])
    if n != 2 or not 0 < r <= R:
        return {}
    rho = lambda s: r0 * (s / R) ** n  # noqa: E731
    if abs(v["rho_0_C_m3"] - r0) > 1e-9 * abs(r0):
        return {}
    Q = lambda x: integral(lambda s: rho(s) * 4 * PI * s * s, 0, x, 400)  # noqa: E731
    E = lambda x: Q(x) / (4 * PI * EPS0 * x * x)  # noqa: E731
    Vs = Q(R) / (4 * PI * EPS0 * R)
    return {"carga_total_Q": Q(R), "E_eval_V_m": E(r), "V_eval_V": Vs + integral(E, r, R, 100), "V_superficie_V": Vs}


@segundo("calculadora_potencial_camp_3d_poisson", "derivadas numéricas del potencial", 1e-6)
def poisson(e, v):
    c = {k: float(x) for k, x in e["coeficientes"].items()}

    def V(p):
        x, y, z = p
        return (c["x3"] * x ** 3 + c["y3"] * y ** 3 + c["z3"] * z ** 3 + c["x2"] * x * x + c["y2"] * y * y
                + c["z2"] * z * z + c["xy"] * x * y + c["yz"] * y * z + c["xz"] * x * z + c["x"] * x + c["y"] * y
                + c["z"] * z + c["c"])

    p = np.array(e["punto_evaluacion"], float)
    E = [-derivada(lambda s, i=i: V(p + s * np.eye(3)[i]), 0.0, 1e-3) for i in range(3)]
    return {"potencial_V": V(p), "campo_E_vector": E, "campo_E_modulo_V_m": norma(E)}


@segundo("calculadora_polaritzacio_malus_brewster", "anulación del coeficiente de reflexión de Fresnel", 1e-7)
def brewster(e, v):
    if e["modo"] != "brewster":
        return {}
    n1, n2 = float(e["n1"]), float(e["n2"])

    def rp(a):
        t = math.asin(n1 * math.sin(a) / n2)
        return n2 * math.cos(a) - n1 * math.cos(t)

    a = raiz(rp, 1e-6, min(PI / 2 - 1e-9, math.asin(min(n2 / n1, 1.0))), 100)
    return {"angulo_brewster_deg": math.degrees(a),
            "angulo_transmitido_deg": math.degrees(math.asin(n1 * math.sin(a) / n2))}


@segundo("calculadora_radiacio_cos_negre_planck", "integración numérica del espectro de Planck", 1e-5)
def planck(e, v):
    T, em, A, lam = (float(e[k]) for k in ("temperatura_k", "emisividad", "area_m2", "lambda_eval_m"))
    if T <= 0 or lam <= 0:
        return {}
    L = lambda l: 2 * H * C0 ** 2 / l ** 5 / math.expm1(H * C0 / (l * KB * T))  # noqa: E731
    total = PI * 2 * (KB * T) ** 4 / (H ** 3 * C0 ** 2) * integral(
        lambda x: x ** 3 / math.expm1(x) if x else 0.0, 0.0, 60.0, 3000)
    pico = raiz(lambda l: derivada(L, l, l * 1e-5), 1e-3 / T, 8e-3 / T, 80)
    return {"intensidad_total_w_m2": em * total, "potencia_total_w": em * total * A, "lambda_max_m": pico}


@segundo("masa_variable_general", "ecuación del cohete en cada intervalo", 1e-6)
def cohete(e, v):
    t, m, F = (list(map(float, e[k])) for k in ("tiempos_s", "masas_kg", "fuerzas_externas_N"))
    u, vel = float(e["velocidad_escape_relativa_m_s"]), float(e["velocidad_inicial_m_s"])
    if any(F):
        return {}
    for a, b in zip(m, m[1:]):
        vel += u * math.log(a / b)
    return {"velocidad_final_m_s": vel, "delta_v_total_m_s": vel - float(e["velocidad_inicial_m_s"])}


@segundo("periodo_oscilacion_cuadratura", "integración del movimiento en el potencial muestreado", 3e-3)
def periodo(e, v):
    m, E = float(e["masa_kg"]), float(e["energia_J"])
    xs, us = zip(*[(float(a), float(b)) for a, b in e["muestras_potencial"]])
    x1, x2 = v["x_retorno_izquierdo_m"], v["x_retorno_derecho_m"]
    U = lambda x: float(np.interp(x, xs, us))  # noqa: E731
    medio, semi = (x1 + x2) / 2, (x2 - x1) / 2
    # x = centro + semiancho·sen θ quita la singularidad de los puntos de retorno
    g = lambda th: semi * math.cos(th) / math.sqrt(max(2 * (E - U(medio + semi * math.sin(th))) / m, 1e-300))  # noqa
    n = 4000
    return {"periodo_s": 2 * sum(g(-PI / 2 + (i + 0.5) * PI / n) for i in range(n)) * PI / n}


@segundo("rankine_sobrecalentado", "calor cedido como T·Δs en el condensador", 3e-3)
def rankine(e, v):
    if float(e["temperatura_condensador_C"]) != 25.0:
        return {}
    from academic_core.domain.circuits.physics.calculadoras import calcular

    estado = calcular({"operacion": "propiedades_sobrecalentado_agua", "entrada": {
        "presion_MPa": e["presion_caldera_MPa"], "T_C": e["temperatura_sobrecalentada_C"]}}).valores
    # tabla de saturación a 25 °C: s_f, h_f, v_f y presión
    sf, hf, vf, p = 0.3672, 104.83, 0.001003, 0.0031699
    bomba = vf * (float(e["presion_caldera_MPa"]) - p) * 1e3
    q = estado["entalpia_kJ_kg"] - hf - bomba
    cedido = 298.15 * (estado["entropia_kJ_kgK"] - sf)
    return {"rendimiento": 1 - cedido / q, "trabajo_neto_kJ_kg": q - cedido}


@segundo("reconstruccio_ona_restriccions_geometriches", "amplitud hallada con el Poynting promediado en un periodo", 2e-3)
def reconstruccion(e, v):
    f, P, ang, c = (float(e[k]) for k in ("frecuencia", "potencia_media", "angulo_y_rad", "c"))
    if P <= 0:
        return {}
    w, mu = 2 * PI * f, 4e-7 * PI
    u = np.array([math.sin(ang), math.cos(ang), 0.0])
    pol = np.cross(u, [0.0, 0.0, 1.0])  # en el plano XY y perpendicular a k
    k = (w / c) * u
    fases = np.cos(np.arange(64) * 2 * PI / 64)

    def falta(E0):
        E = E0 * pol
        H = np.cross(k, E) / (w * mu)  # Faraday
        return float(np.mean([np.dot(np.cross(E * t, H * t), u) for t in fases])) / P - 1.0

    E0 = raiz(falta, 0.0, 10 * math.sqrt(P * mu * c) + 1.0, 80)
    E, H = E0 * pol, np.cross(k, E0 * pol) / (w * mu)
    return {"k0_rad_m": float(np.linalg.norm(k)), "Ex_V_m": float(E[0]), "Ey_V_m": float(E[1]),
            "Hz_A_m": float(H[2]), "E0_modulo_V_m": E0}

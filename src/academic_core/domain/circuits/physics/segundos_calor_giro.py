# SPDX-License-Identifier: MIT
"""Segundos caminos de giro, rodadura, ciclos e intercambiadores: los modos sueltos que ninguna otra comprobación mira."""

from __future__ import annotations

import math

from .constantes import CATALOGO
from .segundo_camino import derivada, integral, otro_modo, raiz, rk4
from .segundos_otros_modos import _nums, _solo

PI = math.pi
_c = lambda k: CATALOGO[k].valor  # noqa: E731


# --- giro y rodadura ---------------------------------------------------------

@otro_modo("masa_reducida_y_dos_cuerpos", "órbita de los dos cuerpos integrada hasta que vuelven a cruzar el eje", 1e-6)
def dos_cuerpos(e, v):
    _solo(e, "modo", "gravitatorio")
    M1, m2, R = _nums(e, "M1", "m2", "R")
    G = _c("G")
    x1 = raiz(lambda q: M1 * q - m2 * (R - q), 0.0, R)
    acerca = G * (M1 + m2) / R ** 2                       # con qué aceleración se acercan si se sueltan
    f = lambda _s, y: [y[2], y[3], *(-G * (M1 + m2) * q / math.hypot(y[0], y[1]) ** 3 for q in y[:2])]  # noqa: E731
    escala = math.sqrt(2 * R / acerca)                    # lo que tardarían en caer: solo da la escala de tiempo
    # la velocidad con la que, un poco después, siguen a la misma distancia
    s = raiz(lambda u: math.hypot(*rk4(f, [R, 0.0, 0.0, u], escala / 10, 12)[:2]) - R, 0.1 * R / escala, 5 * R / escala, 45)
    cuarto = raiz(lambda t: rk4(f, [R, 0.0, 0.0, s], t, 60)[0], 0.5 * R / s, 2.5 * R / s, 40)
    return {"distancia_CM_a_centro1_km": x1 / 1000, "periodo_segundos": 4 * cuarto}


@otro_modo("calculadora_solido_rigido_rodadura_general", "momento de inercia integrado y rozamiento buscado hasta que el giro acompaña al avance", 1e-6)
def rodadura(e, v):
    forma = _solo(e, "geometria", "esfera_hueca", "cilindro_solido", "aro", "otro")
    g, m, R, ang, h, mus, muc = _nums(e, "gravedad_m_s2", "masa_kg", "radio_m", "angulo_plano_deg", "altura_descenso_m",
                                      "coeficiente_rozamiento_estatico", "coeficiente_rozamiento_cinetico")
    I = {"esfera_hueca": lambda: integral(lambda t: m / 2 * math.sin(t) * (R * math.sin(t)) ** 2, 0.0, PI),
         "cilindro_solido": lambda: integral(lambda r: m * 2 * r / R ** 2 * r * r, 0.0, R),
         "aro": lambda: integral(lambda _t: m * R * R / (2 * PI), 0.0, 2 * PI),
         "otro": lambda: float(e["factor_inercia_beta"]) * m * R * R}[forma]()
    peso, normal = m * g * math.sin(math.radians(ang)), m * g * math.cos(math.radians(ang))
    f = raiz(lambda q: (peso - q) / m - q * R / I * R, 0.0, peso)
    desliza = f > mus * normal
    f = muc * normal if desliza else f
    a = (peso - f) / m
    t = raiz(lambda s: rk4(lambda _s, y: [y[1], a], [0.0, 0.0], s, 4)[0] - h / math.sin(math.radians(ang)), 0.0, 10 * math.sqrt(2 * h / a) / math.sin(math.radians(ang)))
    return {"momento_inercia_cm_kg_m2": I, "aceleracion_centro_masas_m_s2": a, "aceleracion_angular_rad_s2": f * R / I, "fuerza_rozamiento_N": f,
            "desliza": desliza, "velocidad_tras_descenso_h_m_s": a * t}


@otro_modo("precesion_y_rotacion_libre", "eje del peón seguido paso a paso con el par del peso", 1e-6)
def peon(e, v):
    _solo(e, "modo", "peon")
    m, d, I3, w, g = _nums(e, "masa_kg", "distancia_cm_m", "I3_kg_m2", "omega_spin_rad_s", "g_m_s2")
    L = I3 * w
    par = lambda n: (-d * n[1] * m * g * -1, d * n[0] * m * g * -1)  # noqa: E731  r × (0, 0, −mg), con r = d·n
    f = lambda _s, y: [q / L for q in par(y)]  # noqa: E731
    t = L / (m * g * d) / 10
    x, y = rk4(f, [1.0, 0.0], t, 50)
    ritmo = abs(math.atan2(y, x)) / t
    return {"frecuencia_precesion_rad_s": ritmo, "periodo_precesion_s": 2 * PI / ritmo}


@otro_modo("rodadura_rueda", "inercia integrada y rozamiento límite repartido entre avance y giro", 1e-6)
def rueda(e, v):
    _solo(e, "tipo_rueda", "cilindro_macizo")
    M, R, mu, g = _nums(e, "M", "R", "mu", "g")
    I = integral(lambda r: M * 2 * r / R ** 2 * r * r, 0.0, R)
    fr = mu * M * g
    a = raiz(lambda x: I * x / R ** 2 - fr, 0.0, 1e4 * (1 + mu * g))
    F = M * a + fr
    return {"I_CM": I, "I_O": I + M * R * R, "fraccion_rozamiento_Fr_sobre_F": fr / F, "fuerza_maxima_sin_deslizar": F,
            "aceleracion_maxima_sin_deslizar": a, "fuerza_rozamiento_maxima": fr}


# --- gases y ciclos ----------------------------------------------------------

def _politropico(p1: float, V1: float, V2: float, m: float, n: float, cv: float) -> tuple[float, ...]:
    """El gas llevado de V1 a V2 a pasos: (p2, T1, T2, trabajo que hace, ΔU, ΔS)."""
    R = _c("R")
    # dp = −m·p/V dV;  dW = p dV;  dS = n·cv·dT/T + p dV/T
    def paso(s, y):
        V, p = V1 + s * (V2 - V1), y[0]
        dV = V2 - V1
        dp = -m * p / V * dV
        T, dT = p * V / (n * R), (dp * V + p * dV) / (n * R)
        return [dp, p * dV, n * cv * dT, (n * cv * dT + p * dV) / T]
    p2, W, dU, dS = rk4(paso, [p1, 0.0, 0.0, 0.0], 1.0, 400)
    return p2, p1 * V1 / (n * R), p2 * V2 / (n * R), W, dU, dS


@otro_modo("calculadora_termodinamica_processos_cicles_general", "gas llevado de un volumen a otro en pasos pequeños", 1e-7)
def politropico_general(e, v):
    _solo(e, "tipo", "proceso_politropico")
    f = {"monoatomico": 3, "diatomico": 5}[str(e["tipo_gas"])]
    p2, T1, T2, W, dU, _dS = _politropico(*_nums(e, "presion_P1_Pa", "volumen_V1_m3", "volumen_V2_m3", "exponente_politropico_m", "moles_n"), f / 2 * _c("R"))
    return {"P2_Pa": p2, "T1_K": T1, "T2_K": T2, "trabajo_W_J": W, "variacion_energia_interna_J": dU, "calor_transferido_Q_J": dU + W}


@otro_modo("proceso_termodinamico", "gas llevado de un volumen a otro en pasos pequeños", 1e-7)
def politropico(e, v):
    _solo(e, "proceso", "politropico")
    p1, V1, V2, m, n, f = _nums(e, "p1", "V1", "V2", "indice_politropico", "n", "grados_libertad")
    p2, _T1, T2, W, dU, dS = _politropico(p1, V1, V2, m, n, f / 2 * _c("R"))
    return {"p2_Pa": p2, "T2_K": T2, "trabajo_realizado_por_gas_J": W, "trabajo_W_IUPAC_J": -W, "calor_Q_J": dU + W,
            "variacion_energia_interna_Delta_U_J": dU, "variacion_entropia_gas_Delta_S_J_K": dS}


@otro_modo("ley_desplazamiento_wien", "temperatura buscada hasta que el máximo de la ley de Planck cae ahí", 1e-5)
def wien_desde_onda(e, v):
    lam = float(e["lambda_max"])
    h, c, k = _c("h"), _c("c"), _c("k_B")
    planck = lambda x, T: x ** -5 / math.expm1(h * c / (x * k * T))  # noqa: E731
    T0 = h * c / (5 * k * lam)
    T = raiz(lambda t: derivada(lambda x: planck(x * lam, t) / planck(lam, t), 1.0, 1e-3), 0.7 * T0, 1.5 * T0, 60)
    nu = lambda f: f ** 3 / math.expm1(h * f / (k * T))  # noqa: E731
    f0 = 2.8 * k * T / h
    return {"temperatura_K": T, "frecuencia_pico_Hz": raiz(lambda q: derivada(lambda x: nu(x * f0) / nu(f0), q, 1e-3), 0.5, 1.6, 60) * f0, "frecuencia_en_lambda_max_Hz": c / lam}


@otro_modo("distribucion_maxwell_boltzmann_energias", "integración numérica de la distribución de energías", 1e-5)
def mb_energias_julios(e, v):
    _solo(e, "unidades_energia", "j")
    T, U0 = _nums(e, "T", "U0")
    kt, qe = _c("k_B") * T, _c("e")
    if not 0 <= U0 <= 60 * kt:
        raise KeyError("barrera demasiado alta para integrar la cola")
    dens = lambda s: s * s * math.exp(-s * s)  # noqa: E731
    total = integral(dens, 0, 9, 2000)
    return {"energia_media_eV": kt / qe * integral(lambda s: s * s * dens(s), 0, 9, 2000) / total, "k_B_T_J": kt,
            "probabilidad_superar_barrera": integral(dens, math.sqrt(U0 / kt), 9, 2000) / total}


@otro_modo("ciclos_termicos_avanzados", "compresión y expansión a pasos, dT/T = (γ−1)/γ·dp/p, y calor sumado", 1e-7)
def brayton(e, v):
    _solo(e, "modo", "brayton")
    T1, rp, T3, g, cp = _nums(e, "T1_K", "relacion_presiones", "T3_K", "gamma", "cp_J_kgK")
    adiabatica = lambda T, a, b: rk4(lambda s, y: [(g - 1) / g * y[0] / (a + s * (b - a)) * (b - a)], [T], 1.0, 600)[0]  # noqa: E731
    T2, T4 = adiabatica(T1, 1.0, rp), adiabatica(T3, rp, 1.0)
    qin, qout = integral(lambda _t: cp, T2, T3, 4), integral(lambda _t: cp, T1, T4, 4)
    return {"T2_K": T2, "T4_K": T4, "q_in_J_kg": qin, "q_out_J_kg": qout, "trabajo_neto_J_kg": qin - qout, "rendimiento": (qin - qout) / qin}


@otro_modo("ciclos_termicos_avanzados", "calor de las dos isotermas integrado, con el regenerador devolviendo el de las isocoras", 1e-8)
def stirling(e, v):
    _solo(e, "modo", "stirling")
    TH, TC, Q = _nums(e, "T_caliente_K", "T_fria_K", "Q_caliente_J")
    por_isoterma = lambda T: integral(lambda x: T / x, 1.0, 2.0, 200)  # noqa: E731  ∫p dV de 1 mol entre V y 2V, en unidades de R
    n = Q / por_isoterma(TH)
    fuera = n * por_isoterma(TC)
    return {"q_out_J_kg": fuera, "trabajo_neto_J_kg": Q - fuera, "rendimiento": (Q - fuera) / Q}


# --- intercambiadores --------------------------------------------------------

def _corrientes(e) -> tuple[float, ...]:
    mh, ch, mc, cc, UA, Thi, Tci = _nums(e, "m_caliente_kg_s", "cp_caliente_J_kgK", "m_frio_kg_s", "cp_frio_J_kgK", "UA_WK", "T_caliente_in_K", "T_frio_in_K")
    if UA > 10 * min(mh * ch, mc * cc):
        raise KeyError("NTU demasiado grande para integrar los perfiles")
    return mh * ch, mc * cc, UA, Thi, Tci


def _salidas(Ch, Cc, Thi, Tci, Tho) -> dict[str, float]:
    Q = Ch * (Thi - Tho)
    return {"T_caliente_out_K": Tho, "T_frio_out_K": Tci + Q / Cc, "Q_W": Q, "efectividad": Q / (min(Ch, Cc) * (Thi - Tci))}


@otro_modo("intercambiador_calor_ntu", "temperaturas de los dos fluidos seguidas a lo largo del intercambiador", 1e-7)
def paralelo(e, v):
    _solo(e, "tipo_flujo", "paralelo")
    Ch, Cc, UA, Thi, Tci = _corrientes(e)
    Tho = rk4(lambda _s, y: [-UA * (y[0] - y[1]) / Ch, UA * (y[0] - y[1]) / Cc], [Thi, Tci], 1.0, 400)[0]
    return _salidas(Ch, Cc, Thi, Tci, Tho)


# --- lo que otra comprobación hace solo para otro caso -------------------------

@otro_modo("equiparticion_energia_gas", "calor a volumen y a presión constante derivado de la energía de seis grados de libertad", 1e-7)
def poliatomico(e, v):
    _solo(e, "tipo", "poliatomico")
    n, T = _nums(e, "n", "T")
    k, NA = _c("k_B"), _c("N_A")
    por_molecula = lambda t: sum(  # noqa: E731  ⟨½·m·w²⟩ de cada grado, promediado con el factor de Boltzmann
        k * t * integral(lambda x: x * x / 2 * math.exp(-x * x / 2), -12, 12, 240) / integral(lambda x: math.exp(-x * x / 2), -12, 12, 240) for _ in range(6))
    U = lambda t: n * NA * por_molecula(t)  # noqa: E731
    h = T / 100
    cv = (U(T + h) - U(T - h)) / (2 * h) / n
    cp = cv + k * NA
    return {"cv_molar": cv, "cp_molar": cp, "coeficiente_adiabatico_gamma": cp / cv, "energia_interna_U_J": U(T), "energia_media_por_particula_J": por_molecula(T)}


@otro_modo("tension_superficial_presion", "trabajo de hinchar: Δp = dE_superficie/dV", 1e-6)
def pompa_y_chorro(e, v):
    modo = _solo(e, "modo", "burbuja_jabon", "chorro_cilindrico")
    g, R = _nums(e, "gamma_N_m", "radio_m")
    area = (lambda r: 2 * 4 * PI * r * r) if modo == "burbuja_jabon" else (lambda r: 2 * PI * r)          # la pompa tiene dos caras; el chorro, por metro
    volumen = (lambda r: 4 * PI * r ** 3 / 3) if modo == "burbuja_jabon" else (lambda r: PI * r * r)
    return {"presion_interior_exceso_Pa": g * derivada(area, R, R * 1e-3) / derivada(volumen, R, R * 1e-3)}

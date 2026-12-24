# SPDX-License-Identifier: MIT
"""Segundos caminos de los modos que la comprobación principal de su operación no cubre (ver ``segundo_camino``).

Ninguno usa la fórmula cerrada del motor: integran la ecuación de movimiento o del circuito, buscan la raíz de la
condición física, suman el campo o siguen los rayos. Con otro modo lanzan ``KeyError`` y se prueba el siguiente.
"""

from __future__ import annotations

import math


from .constantes import CATALOGO
from .segundo_camino import cruz, derivada, integral, norma, otro_modo, raiz, rk4

PI = math.pi
_c = lambda k: CATALOGO[k].valor  # noqa: E731


def _solo(e, clave: str, *modos: str) -> str:
    modo = str(e[clave]).lower()
    if modo not in modos:
        raise KeyError(modo)
    return modo


def _nums(e, *claves: str) -> list[float]:
    return [float(e[k]) for k in claves]


# --- mecánica ----------------------------------------------------------------

@otro_modo("calculadora_cinematica_mru_mrua_parabolico", "velocidad sumada instante a instante", 1e-9)
def mru(e, v):
    _solo(e, "modo", "mru")
    x0, vel, t = _nums(e, "x0", "v", "t")
    return {"x_final_m": rk4(lambda _s, _y: [vel], [x0], t, 50)[0], "distancia_recorrida_m": integral(lambda _s: abs(vel), 0.0, t, 20)}


@otro_modo("calculadora_moviment_circular_mcu_mcua", "derivadas de la posición y vuelta completa buscada", 1e-5)
def mcu(e, v):
    _solo(e, "modo", "mcu")
    R, w, t = _nums(e, "radio_m", "omega_rad_s", "t")
    if w <= 0:
        raise KeyError("giro parado")
    pos = lambda s: (R * math.cos(w * s), R * math.sin(w * s))  # noqa: E731
    h = 1e-3 / w
    T = raiz(lambda s: pos(s)[1], 1.5 * PI / w, 2.5 * PI / w)              # vuelve a cruzar el eje x
    return {"v_lineal_m_s": norma([(q - p) / (2 * h) for p, q in zip(pos(t - h), pos(t + h), strict=True)]), "aceleracion_centripeta_m_s2": norma([(p - 2 * m + q) / h ** 2 for p, m, q in zip(pos(t - h), pos(t), pos(t + h), strict=True)]),
            "periodo_s": T, "frecuencia_hz": 1 / T, "rpm": 60 / T, "vueltas_recorridas": t / T}


@otro_modo("trabajo_y_potencia", "suma de F·dr a lo largo del camino", 1e-9)
def trabajo_constante(e, v):
    _solo(e, "modo", "fuerza_constante")
    F, a, b = ([float(x) for x in e[k]] for k in ("F", "r_inicial", "r_final"))
    r = lambda s: [p + s * (q - p) for p, q in zip(a, b, strict=True)]  # noqa: E731
    potencia = lambda s: float(sum(f * derivada(lambda q, k=k: float(r(q)[k]), s, 1e-2) for k, f in enumerate(F)))  # noqa: E731
    W = integral(potencia, 0.0, 1.0, 20)
    # el producto escalar puede ser la resta de números grandes: ahí la comparación relativa no dice nada
    if abs(W) < 1e-6 * norma(F) * norma([q - p for p, q in zip(a, b, strict=True)]):
        raise KeyError("trabajo casi nulo")
    return {"trabajo": W}


@otro_modo("pendulo_vertical_huygens", "trabajo del peso sumado desde lo alto, donde la cuerda queda sin tensión", 1e-7)
def pendulo_vuelta(e, v):
    _solo(e, "modo", "vuelta_completa")
    g, m, R = _nums(e, "g", "m", "R")
    cima = raiz(lambda u: m * u * u / R - m * g, 0.0, 10 * math.sqrt(g * R))
    baja = lambda th: math.sqrt(cima ** 2 + 2 * integral(lambda x: g * R * math.sin(x), 0.0, th))  # noqa: E731
    fondo = baja(PI)
    dif = (m * g + m * fondo ** 2 / R) - (m * cima ** 2 / R - m * g)
    return {"velocidad_minima_cima_vA": cima, "velocidad_minima_intermedio_vC": baja(PI / 2), "velocidad_minima_fondo_vB": fondo,
            "diferencia_tension_TB_TA_N": dif, "diferencia_tension_en_mg": dif / (m * g)}


def _inercia(tipo: str, M: float, R: float) -> float:
    """∫ r² dm, sumando capas."""
    if tipo == "anillo":
        return M * R * R
    if tipo == "cilindro_macizo":
        return integral(lambda r: r * r * M * 2 * r / R ** 2, 0.0, R)
    # esferas: distancia al eje z, R·sen θ
    corteza = lambda a: a * a * integral(lambda t: math.sin(t) ** 3 / 2, 0.0, PI)  # noqa: E731
    return M * corteza(R) if tipo == "esfera_hueca" else integral(lambda r: corteza(r) * M * 3 * r * r / R ** 3, 0.0, R)


_CUERPOS = ("cilindro_macizo", "anillo", "esfera_maciza", "esfera_hueca")


@otro_modo("cilindro_deslizamiento_a_rodadura", "traslación y giro integrados hasta que se cumple v = ωR", 1e-6)
def deslizamiento(e, v):
    tipo = _solo(e, "tipo", *_CUERPOS)
    g, v0, mu, R, M = _nums(e, "g", "v0", "mu", "R", "M")
    a, al = -mu * g, mu * M * g * R / _inercia(tipo, M, R)
    estado = lambda t: rk4(lambda _t, y: [y[1], a, al], [0.0, v0, 0.0], t, 50)  # noqa: E731
    t = raiz(lambda s: estado(s)[1] - estado(s)[2] * R, 0.0, v0 / (mu * g), 60)
    x, vf, wf = estado(t)
    return {"tiempo_hasta_rodadura_s": t, "velocidad_rodadura_final_m_s": vf, "velocidad_angular_final_rad_s": wf, "distancia_deslizada_m": x}


@otro_modo("energia_solido_rodante", "descenso integrado con las fuerzas y el giro", 1e-6)
def rodante(e, v):
    tipo = _solo(e, "tipo", *_CUERPOS)
    g, m, R, h = _nums(e, "g", "m", "R", "h")
    I = _inercia(tipo, m, R)
    # bajando en vertical la misma altura con rodadura: m·a = m·g − F, F·R = I·a/R
    a = raiz(lambda x: m * g - I * x / R ** 2 - m * x, 0.0, g)
    vf = rk4(lambda _s, y: [y[1], a], [0.0, 0.0], raiz(lambda t: rk4(lambda _s, y: [y[1], a], [0.0, 0.0], t, 20)[0] - h, 0.0, 2 * math.sqrt(2 * h / a), 60), 20)[1]
    return {"v_CM": vf, "energia_cinetica_traslacion": 0.5 * m * vf ** 2, "energia_cinetica_rotacion": 0.5 * I * (vf / R) ** 2}


@otro_modo("calculadora_camp_gravitatori_newtonia", "radio buscado hasta que la órbita dura lo pedido", 1e-6)
def geoestacionario(e, v):
    _solo(e, "modo", "geoestacionario")
    GM, R, T = float(e["G"]) * float(e["M_central_kg"]), float(e["R_cuerpo_m"]), float(e["periodo_sideral_s"])
    w = 2 * PI / T
    r = raiz(lambda s: s * w * w - GM / (s * s), R, 1e4 * R)               # aceleración del giro = gravedad
    pot = lambda s: -integral(lambda u: GM / (s / u) ** 2 * s / u ** 2, 1e-9, 1.0)  # noqa: E731  (∫_s^∞ g dr con r = s/u)
    return {"radio_orbita_r_m": r, "altura_h_km": (r - R) / 1000.0, "velocidad_orbital_m_s": w * r, "gravedad_altura_gh_m_s2": w * w * r, "potencial_orbita_J_kg": pot(r)}


# --- ondas -------------------------------------------------------------------

@otro_modo("oscilador_armonico_simple", "ecuación del oscilador integrada durante un periodo", 1e-6)
def oscilador(e, v):
    m = float(e["m"])
    A = float(e["A"]) if e.get("A") is not None else v["amplitud_A"]
    k = float(e["k"]) if e.get("k") is not None else m * float(e["omega0"]) ** 2
    escala = math.sqrt(m / k)
    f = lambda _t, y: [y[1], -k / m * y[0]]  # noqa: E731
    cuarto = raiz(lambda t: rk4(f, [A, 0.0], t, 400)[0], 0.0, 3.0 * escala, 50)    # de un extremo al centro
    centro = abs(rk4(f, [A, 0.0], cuarto, 400)[1])
    fuerza = lambda x: k * x  # noqa: E731
    return {"periodo_T0": 4 * cuarto, "frecuencia_f0": 1 / (4 * cuarto), "omega0": PI / 2 / cuarto, "velocidad_maxima_v0": centro,
            "aceleracion_maxima_a0": fuerza(A) / m, "energia_mecanica_total": integral(fuerza, 0.0, A), "U_a_mitad_amplitud": integral(fuerza, 0.0, A / 2)}


@otro_modo("calculadora_ones_estacionaries_tubs", "modo n como raíz de las condiciones de contorno", 1e-9)
def cavidad(e, v):
    tipo = _solo(e, "sistema", "tub_obert_tancat", "corda_fixa_fixa", "corda_tensada")
    L, n = float(v["longitud_L_m"]), int(v["armonico_n"])
    if tipo == "tub_obert_tancat":
        # nodo de presión en el extremo abierto y vientre en el cerrado: cos(kL) = 0
        modo = lambda j: raiz(lambda q: math.cos(q * L), (j - 1) * PI / L, j * PI / L)  # noqa: E731
    else:
        modo = lambda j: raiz(lambda q: math.sin(q * L), (j - 0.5) * PI / L, (j + 0.5) * PI / L)  # noqa: E731
    if e.get("velocidad_propagacion_m_s") is not None:
        c = float(e["velocidad_propagacion_m_s"])
    else:  # la onda que corre por la cuerda: tensión = masa por metro · velocidad²
        T, mu = float(e["tension_N"]), float(e["masa_cuerda_kg"]) / L
        c = raiz(lambda q: mu * q * q - T, 0.0, 2 * math.sqrt(T / mu) + 1.0)
    return {"frecuencia_fundamental_hz": c * modo(1) / (2 * PI), "frecuencia_armonico_hz": c * modo(n) / (2 * PI), "longitud_onda_armonico_m": 2 * PI / modo(n)}


@otro_modo("calculadora_vibracions_ones_harmonica_optica", "derivadas numéricas de la onda", 1e-5)
def onda(e, v):
    _solo(e, "modo", "onda_armonica")
    A, x, t = _nums(e, "amplitud_m", "x_posicion_m", "t_tiempo_s")
    T, lam = v["periodo_s"], v["longitud_onda_m"]
    signo = -1.0 if str(e["sentido"]) == "+x" else 1.0
    fase0 = math.radians(float(e["fase_inicial_deg"]))
    y = lambda q, s: A * math.sin(2 * PI * (s / T + signo * q / lam) + fase0)  # noqa: E731
    if abs(y(x, t) - v["elongacion_y_m"]) > 1e-9 * A:
        raise KeyError("otra elección de origen")
    vel = derivada(lambda s: y(x, s), t, T / 200)
    # en una cresta la altura casi no cambia y no se puede seguir: se sigue el punto, entre los de media onda, que está más cerca de cero
    x = min((x + i * lam / 16 for i in range(8)), key=lambda q: abs(y(q, t)))
    # cuánto hay que correrse para ver, un poco después, la misma altura
    dt = T / 50
    dx = raiz(lambda q: y(x + q, t + dt) - y(x, t), 0.0, -signo * lam / 25)
    salida = {"velocidad_propagacion_m_s": abs(dx) / dt}
    if abs(vel) > 1e-3 * A / T:
        salida["velocidad_transversal_m_s"] = vel
    return salida


# --- calor -------------------------------------------------------------------

@otro_modo("equilibrio_termico_contacto", "intercambio de calor integrado hasta igualar temperaturas", 1e-6)
def contacto_masas(e, v):
    CA, CB = (float(e[f"masa_{x}_kg"]) * float(e[f"calor_especifico_{x}_J_kgK"]) for x in "AB")
    TA, TB = (float(e[f"T_{x}"]) + (0.0 if e["en_kelvin"] else 273.15) for x in "AB")
    Tf = raiz(lambda t: integral(lambda _x: CA, TA, t, 2) + integral(lambda _x: CB, TB, t, 2), min(TA, TB), max(TA, TB))
    return {"temperatura_equilibrio_K": Tf, "calores_transferidos_J.A": CA * (Tf - TA), "calores_transferidos_J.B": CB * (Tf - TB),
            "variacion_entropia_universo": integral(lambda t: CA / t, TA, Tf, 2000) + integral(lambda t: CB / t, TB, Tf, 2000)}


@otro_modo("proceso_termodinamico", "gas llevado de un estado a otro en pasos pequeños, sumando p·dV y n·Cv·dT", 1e-6)
def proceso(e, v):
    tipo = _solo(e, "proceso", "isobaro", "isocoro", "adiabatico")
    n, cv = float(e["n"]), float(e["grados_libertad"]) / 2 * _c("R")
    T1, T2, p1, V1, V2 = (float(v[k]) for k in ("T1_K", "T2_K", "p1_Pa", "V1_m3", "V2_m3"))
    nR = n * _c("R")
    if tipo == "adiabatico":  # n·Cv·dT = −p·dV
        T = rk4(lambda s, y: [-nR * y[0] / (V1 + s) / (n * cv)], [T1], V2 - V1, 2000)[0]
        W = integral(lambda t: n * cv, T, T1, 2)
        return {"T1_K": p1 * V1 / nR, "T2_K": T, "p2_Pa": nR * T / V2, "trabajo_realizado_por_gas_J": W, "variacion_energia_interna_Delta_U_J": -W}
    dU = integral(lambda _t: n * cv, T1, T2, 2)
    W = integral(lambda _V: p1, V1, V2, 2) if tipo == "isobaro" else 0.0
    dS = integral(lambda t: (n * cv + (nR if tipo == "isobaro" else 0.0)) / t, T1, T2, 2000)
    return {"T1_K": p1 * V1 / nR, "p2_Pa": nR * T2 / V2, "trabajo_realizado_por_gas_J": W, "variacion_energia_interna_Delta_U_J": dU, "calor_Q_J": dU + W,
            "variacion_entropia_gas_Delta_S_J_K": dS}


# --- electricidad y magnetismo -----------------------------------------------

@otro_modo("capacitat_geometries_fonamentals", "campo de la carga unidad e integración de la diferencia de potencial", 1e-6)
def condensador_curvo(e, v):
    tipo = _solo(e, "tipo", "cilindric", "esferic", "esfera_aillada")
    eps = _c("eps0")
    if tipo == "esfera_aillada":
        R = float(e["R"])
        V = integral(lambda u: 1.0 / (4 * PI * eps * R), 0.0, 1.0, 2)      # ∫_R^∞ dr/(4πε₀r²) con r = R/u
    else:
        a, b = _nums(e, "R1", "R2")
        area = (lambda r: 2 * PI * r * float(e["L"])) if tipo == "cilindric" else (lambda r: 4 * PI * r * r)
        V = integral(lambda s: math.exp(s) / (eps * area(math.exp(s))), math.log(a), math.log(b), 2000)
    return {"capacidad_F": 1 / V, "capacidad_pF": 1e12 / V}


@otro_modo("associacio_resistencies_xarxes", "análisis nodal de la red", 1e-9)
def divisor(e, v):
    _solo(e, "mode", "divisor_tensio")
    Vin, R1, R2 = _nums(e, "Vin", "R1", "R2")
    RL = float(e["RL"]) if e.get("RL") is not None else math.inf
    return {"Vout_V": raiz(lambda u: (Vin - u) / R1 - u / R2 - u / RL, min(0.0, Vin), max(0.0, Vin))}


@otro_modo("transitori_circuit_rc_carrega_descarrega", "integración de la ecuación del circuito", 1e-7)
def rc_descarga(e, v):
    _solo(e, "mode", "descarrega")
    R, C, V0, t = _nums(e, "R", "C", "V0", "t")
    if not 0 < t <= 30 * R * C:
        raise KeyError("fuera del intervalo integrable")
    q, w = rk4(lambda _s, y: [-y[0] / (R * C), (y[0] / C) ** 2 / R], [C * V0, 0.0], t, 2000)
    return {"Q_t_C": q, "I_t_A": q / C / R, "V_C_V": q / C, "energia_dissipada_J": w}


@otro_modo("adaptacio_galvanometre_amperimetre_voltimetre", "malla de Kirchhoff resuelta para la resistencia añadida", 1e-9)
def voltimetro(e, v):
    _solo(e, "tipus", "voltimetre")
    Rg, Ifs, tope = _nums(e, "Rg", "Ifs", "escala_max")
    Rs = raiz(lambda r: tope - Ifs * Rg - Ifs * r, 0.0, 10 * tope / Ifs)
    return {"R_serie_Ohm": Rs, "R_voltimetre_total_Ohm": Rs + Rg}


@otro_modo("forca_lorentz_particula_i_fil", "suma de I·dL × B a lo largo del hilo", 1e-9)
def hilo(e, v):
    _solo(e, "mode", "fil")
    I, L, B, th = _nums(e, "I", "L", "B", "theta_deg")
    campo = [B * math.cos(math.radians(th)), B * math.sin(math.radians(th)), 0.0]
    if abs(math.sin(math.radians(th))) < 1e-6:
        raise KeyError("hilo paralelo al campo")
    trozo = cruz([I * L / 100, 0.0, 0.0], campo)
    return {"F_modul_N": norma([math.fsum([x] * 100) for x in trozo])}


# --- óptica ------------------------------------------------------------------

@otro_modo("calculadora_vibracions_ones_harmonica_optica", "rayos muy pegados al eje reflejados en la esfera", 1e-5)
def espejo(e, v):
    _solo(e, "modo", "optica_geometrica")
    _solo(e, "submodo", "espejo")
    R, s, y = _nums(e, "radio_curvatura_R_m", "s_objeto_m", "y_objeto_m")

    def corte(h: float) -> float:
        """Rayo que sale del pie del objeto, da en el espejo a altura h y vuelve a cruzar el eje."""
        x = R - math.copysign(math.sqrt(R * R - h * h), R)
        largo = math.hypot(x - s, h)
        d, n = ((x - s) / largo, h / largo), ((x - R) / R, h / R)
        doble = 2 * (d[0] * n[0] + d[1] * n[1])
        r = (d[0] - doble * n[0], d[1] - doble * n[1])
        return x - h * r[0] / r[1]

    imagen = corte(1e-4 * min(abs(R), abs(s)))
    # el rayo al vértice sale con el mismo ángulo por el otro lado del eje
    return {"distancia_imagen_s_prime_m": imagen, "aumento_lateral_m": -imagen / s, "altura_imagen_y_prime_m": -y * imagen / s}


@otro_modo("instrumentos_opticos_aumentos", "ángulo con que llega al ojo un rayo del objeto, frente a mirarlo sin aparato", 1e-9)
def microscopio(e, v):
    _solo(e, "modo", "microscopio")
    f1, f2, tubo, ver = _nums(e, "focal_objetivo_m", "focal_ocular_m", "distancia_tubo_m", "distancia_observacion_m")
    y = 1e-6
    # objetivo: imagen intermedia a f1 + tubo; el rayo que entra paralelo al eje cruza el foco
    intermedia = y * (1 - (f1 + tubo) / f1)
    # ocular: objeto a la distancia cuya imagen virtual cae donde se observa
    s = raiz(lambda q: 1 / q - 1 / f2 - 1 / ver, 1e-9 * f2, f2)
    return {"aumento_objetivo": intermedia / y, "aumento_ocular": (1 / s) / (1 / ver), "aumento": intermedia / s / (y / ver)}


@otro_modo("calculadora_polaritzacio_malus_brewster", "campo proyectado sobre cada polarizador, promediando la luz natural", 1e-9)
def malus(e, v):
    _solo(e, "modo", "ley_malus")
    I0, angulos, natural = float(e["intensidad_incidente_W_m2"]), [math.radians(float(a)) for a in e["angulos_polarizadores_deg"]], bool(e["haz_inicial_no_polarizado"])
    if not natural:
        raise KeyError("hace falta la dirección del haz")

    def sale(polarizacion: float) -> float:
        campo = (math.cos(polarizacion), math.sin(polarizacion))
        for a in angulos:
            eje = (math.cos(a), math.sin(a))
            largo = campo[0] * eje[0] + campo[1] * eje[1]
            campo = (largo * eje[0], largo * eje[1])
        return campo[0] ** 2 + campo[1] ** 2

    total = I0 * sum(sale(PI * k / 180) for k in range(180)) / 180
    if total < 1e-9 * I0:
        raise KeyError("cruzados: no pasa luz")
    return {"intensidad_transmitida_final_W_m2": total, "transmitancia_total": total / I0}


# --- física moderna ----------------------------------------------------------

@otro_modo("calculadora_fisica_nuclear_i_particules", "órbitas con nh/2π de momento angular sujetas por la fuerza de Coulomb", 1e-6)
def bohr(e, v):
    _solo(e, "modo", "bohr")
    hbar, h, me, q, c, ke = _c("hbar"), _c("h"), _c("m_e"), _c("e"), _c("c"), 1 / (4 * PI * _c("eps0"))

    def orbita(n: int) -> tuple[float, float]:
        vel = lambda r: n * hbar / (me * r)  # noqa: E731
        r = raiz(lambda x: me * vel(x) ** 2 / x - ke * q * q / x ** 2, 1e-12, 1e-6)
        return r, (0.5 * me * vel(r) ** 2 - ke * q * q / r) / q

    (r1, e1), (r2, e2) = orbita(int(e["n1"])), orbita(int(e["n2"]))
    return {"radio_orbita_n1_m": r1, "radio_orbita_n2_m": r2, "energia_nivel_n1_eV": e1, "energia_nivel_n2_eV": e2, "longitud_onda_foton_m": h * c / ((e2 - e1) * q)}


@otro_modo("calculadora_fisica_nuclear_i_particules", "dN/dt = −λN integrada, con λ buscada en la semivida", 1e-6)
def radiactividad(e, v):
    _solo(e, "modo", "radiactividad")
    t, T, N0 = _nums(e, "t_tiempo_s", "periodo_semidesintegracion_s", "N0_nucleos_iniciales")
    if t > 60 * T:
        raise KeyError("no queda nada que integrar")
    queda = lambda lam, s: rk4(lambda _s, y: [-lam * y[0]], [1.0], s, 100 + int(100 * s / T))[0]  # noqa: E731
    lam = raiz(lambda x: queda(x, T) - 0.5, 0.0, 2 / T, 60)
    N = N0 * queda(lam, t)
    return {"constante_radiactiva_lambda_s1": lam, "nucleos_remanentes_N_t": N, "actividad_inicial_A0_Bq": lam * N0, "actividad_actual_A_t_Bq": lam * N, "vida_media_tau_s": 1 / lam}

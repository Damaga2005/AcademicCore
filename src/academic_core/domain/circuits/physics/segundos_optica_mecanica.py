# SPDX-License-Identifier: MIT
"""Segundos caminos de óptica, oscilaciones, membranas, rodadura, inercia y choques."""

from __future__ import annotations

import cmath
import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, rk4, segundo

PI = math.pi
CLUZ = 299792458.0


@segundo("calculadora_difraccio_fraunhofer_i_xarxes", "máximo de la suma de fasores de todas las rendijas", 1e-5)
def red(e, v):
    if str(e["tipo"]) != "red_difraccion":
        raise ValueError("solo red")
    lam, dl, m, N = float(e["longitud_onda_m"]), float(e["densidad_lineas_por_mm"]), int(e["orden_m"]), \
        int(e["numero_lineas_iluminadas"])
    d = 1e-3 / dl
    if not 2 <= N <= 2000 or abs(m) > 20:
        raise ValueError("demasiadas rendijas para sumar fasor a fasor")

    def pendiente(th):  # derivada de |Σ e^{ik d n senθ}|² cerca del orden m
        f = lambda t: abs(sum(cmath.exp(2j * PI * d * n * math.sin(t) / lam) for n in range(N))) ** 2  # noqa: E731
        return derivada(f, th, 1e-6)

    guess = math.asin(m * lam / d)
    paso = lam / (N * d) / 4
    th = raiz(pendiente, guess - paso, guess + paso, 40)
    return {"espaciado_red_d_m": d, "angulo_orden_m_deg": math.degrees(th), "poder_resolucion_R": m * N}


@segundo("calculadora_interferencia_young_films", "distancias a cada rendija y primer máximo buscado", 1e-4)
def young(e, v):
    if str(e["modo"]) != "doble_rendija":
        raise ValueError("solo doble rendija")
    lam, D, d, y = (float(e[k]) for k in ("longitud_onda_m", "distancia_pantalla_m", "separacion_rendijas_d_m",
                                          "posicion_y_m"))
    camino = lambda s: math.hypot(D, s + d / 2) - math.hypot(D, s - d / 2)  # noqa: E731
    dy = raiz(lambda s: camino(s) - lam, 0.0, 10 * lam * D / d)
    return {"interfranja_Delta_y_m": dy, "desfase_rad": 2 * PI * camino(y) / lam}


@segundo("oscilador_armonico_simple", "ecuación del oscilador integrada durante un periodo", 1e-5)
def mas(e, v):
    m, v0, a0 = float(e["m"]), float(e["v0"]), float(e["a0"])
    w = a0 / v0
    A = v0 / w
    k = raiz(lambda q: q * A / m - a0, 0.0, 1e6)
    f = lambda _t, y: [y[1], -k / m * y[0]]  # noqa: E731
    T = raiz(lambda t: rk4(f, [0.0, v0], t, 1000)[0], 0.75 * 2 * PI / w, 1.25 * 2 * PI / w, 50)
    E = 0.5 * m * v0 ** 2
    media = integral(lambda t: 0.5 * m * (v0 * math.cos(2 * PI * t / T)) ** 2, 0.0, T) / T
    return {"k": k, "periodo_T0": T, "frecuencia_f0": 1 / T, "omega0": 2 * PI / T, "amplitud_A": A,
            "energia_mecanica_total": E, "energia_cinetica_media": media}


@segundo("batidos_ondas", "suma de las dos señales y periodo de su envolvente", 1e-9)
def batidos(e, v):
    A, f1, f2, t = (float(e[k]) for k in ("A", "f1_Hz", "f2_Hz", "t_s"))
    fb = abs(f1 - f2)
    valor = A * (math.cos(2 * PI * f1 * t) + math.cos(2 * PI * f2 * t))
    salida = {"frecuencia_batido_Hz": fb, "frecuencia_media_Hz": 0.5 * (f1 + f2), "periodo_batido_s": 1 / fb}
    if abs(valor) > 1e-9:
        salida["valor_en_t"] = valor
    return salida


@segundo("espectro_ruido_acustico", "potencias sumadas de señales incoherentes", 1e-5)
def espectro(e, v):
    L = [float(x[0] if isinstance(x, list) else x) for x in e["niveles_banda_dB"]]
    amp = [math.sqrt(2) * 10 ** (x / 20) for x in L]
    # media temporal del cuadrado de tonos de frecuencias 1, 2, 3… (cruzados de media nula)
    cuad = integral(lambda t: sum(a * math.sin((i + 1) * t) for i, a in enumerate(amp)) ** 2, 0.0, 2 * PI, 2000) / (2 * PI)
    return {"nivel_total_dB": 10 * math.log10(cuad), "nivel_coherente_cota_dB": 20 * math.log10(sum(amp) / math.sqrt(2)),
            "banda_dominante_dB": max(L)}


@segundo("membrana_circular_modos", "cero de Bessel hallado desde su representación integral", 1e-4)
def membrana_c(e, v):
    T, s, R, m, n = (float(e[k]) for k in ("tension_superficial_N_m", "densidad_superficial_kg_m2", "radio_m",
                                           "modo_angular", "modo_radial"))
    m, n = int(m), int(n)
    if not (0 <= m <= 10 and 1 <= n <= 10):
        raise ValueError("modo fuera del alcance de la búsqueda")
    J = lambda x: integral(lambda t: math.cos(m * t - x * math.sin(t)), 0.0, PI, 100) / PI  # noqa: E731
    ceros, x, ant = [], 0.3, J(0.3)
    while len(ceros) < n:
        sig = J(x + 0.2)
        if ant * sig < 0:
            ceros.append(raiz(J, x, x + 0.2, 60))
        x, ant = x + 0.2, sig
    c = math.sqrt(T / s)
    w = ceros[-1] * c / R
    return {"cero_de_bessel": ceros[-1], "omega_rad_s": w, "frecuencia_Hz": w / (2 * PI), "velocidad_onda_m_s": c}


@segundo("membrana_rectangular_modos", "frecuencia que anula la ecuación de ondas del modo", 1e-6)
def membrana_r(e, v):
    T, s, a, b, m, n = (float(e[k]) for k in ("tension_superficial_N_m", "densidad_superficial_kg_m2", "ancho_m",
                                              "alto_m", "modo_m", "modo_n"))
    u = lambda x, y: math.sin(m * PI * x / a) * math.sin(n * PI * y / b)  # noqa: E731
    x0, y0 = a / (2 * m), b / (2 * n)
    lap = derivada(lambda x: derivada(lambda z: u(z, y0), x, a * 1e-3), x0, a * 1e-3) + \
        derivada(lambda y: derivada(lambda z: u(x0, z), y, b * 1e-3), y0, b * 1e-3)
    w = math.sqrt(-T * lap / (s * u(x0, y0)))
    return {"omega_rad_s": w, "frecuencia_Hz": w / (2 * PI), "velocidad_onda_m_s": math.sqrt(T / s)}


@segundo("tension_superficial_presion", "trabajo de inflar: Δp = dE_superficie/dV", 1e-6)
def laplace(e, v):
    g, R, modo = float(e["gamma_N_m"]), float(e["radio_m"]), str(e["modo"])
    caras = {"gota": 1, "burbuja": 2}[modo]
    E = lambda r: caras * g * 4 * PI * r * r  # noqa: E731
    V = lambda r: 4 * PI * r ** 3 / 3  # noqa: E731
    return {"presion_interior_exceso_Pa": derivada(E, R, R * 1e-3) / derivada(V, R, R * 1e-3)}


@segundo("cilindro_deslizamiento_a_rodadura", "traslación y giro integrados hasta que se cumple v = ωR", 1e-6)
def deslizamiento(e, v):
    if str(e["tipo"]) != "cilindro_macizo":
        raise ValueError("solo cilindro macizo")
    g, v0, mu, R, M = (float(e[k]) for k in ("g", "v0", "mu", "R", "M"))
    I = integral(lambda r: r * r * M * 2 * r / R ** 2, 0.0, R)
    a, al = -mu * g, mu * M * g * R / I
    estado = lambda t: rk4(lambda _t, y: [y[1], a, al], [0.0, v0, 0.0], t, 50)  # noqa: E731
    t = raiz(lambda s: estado(s)[1] - estado(s)[2] * R, 0.0, v0 / (mu * g), 60)
    x, vf, wf = estado(t)
    return {"tiempo_hasta_rodadura_s": t, "velocidad_rodadura_final_m_s": vf, "velocidad_angular_final_rad_s": wf,
            "fraccion_velocidad_remanente": vf / v0, "aceleracion_lineal_deslizamiento": a,
            "distancia_deslizada_m": x}  # recorrido del centro mientras desliza


@segundo("momento_inercia_compuesto", "integrales de r² dm del aro y de cada radio")
def compuesto(e, v):
    Ma, Mr, N, R = float(e["M_anillo"]), float(e["M_radio"]), int(e["N_radios"]), float(e["R"])
    Ia = integral(lambda t: R * R * Ma / (2 * PI), 0.0, 2 * PI)
    Ir = N * integral(lambda x: x * x * Mr / R, 0.0, R)
    I, M = Ia + Ir, Ma + N * Mr
    return {"I_anillo": Ia, "I_radios_total": Ir, "I_total": I, "masa_total": M, "radio_de_giro": math.sqrt(I / M)}


@segundo("teorema_steiner", "r² dm de un disco con ese I_CM integrado desde el eje desplazado")
def steiner(e, v):
    I, M, d = float(e["I_CM"]), float(e["M"]), float(e["d"])
    R = math.sqrt(2 * I / M)  # disco con el mismo momento central
    anillo = lambda r: integral(lambda t: (r * r + d * d - 2 * r * d * math.cos(t)) / (2 * PI), 0.0, 2 * PI, 40)  # noqa: E731
    Io = integral(lambda r: anillo(r) * M * 2 * r / R ** 2, 0.0, R, 100)
    return {"I_O": Io, "termino_steiner_Md2": Io - I}


@segundo("rodadura_rueda", "traslación y giro de la rueda resueltos con la fuerza de rozamiento límite", 1e-6)
def rueda(e, v):
    if str(e["tipo_rueda"]) != "anillo":
        raise ValueError("solo aro")
    M, R, mu, g = (float(e[k]) for k in ("M", "R", "mu", "g"))
    I = integral(lambda _t: M * R * R / (2 * PI), 0.0, 2 * PI)
    fr = mu * M * g
    # fuerza F en el eje: M a = F − f, I a/R = f R
    a = raiz(lambda x: I * x / R ** 2 - fr, 0.0, 1e4)
    F = M * a + fr
    return {"I_CM": I, "I_O": I + M * R * R, "fraccion_rozamiento_Fr_sobre_F": fr / F,
            "fuerza_maxima_sin_deslizar": F, "aceleracion_maxima_sin_deslizar": a, "fuerza_rozamiento_maxima": fr}


@segundo("umbral_produccion_relativista", "energía cuya masa invariante iguala la de los productos", 1e-6)
def umbral(e, v):
    mp, mb, Mt = (float(e[k]) for k in ("masa_proyectil_kg", "masa_blanco_kg", "masa_total_productos_kg"))
    c2 = CLUZ ** 2

    def s(K):
        E = mp * c2 + K
        pc2 = E * E - (mp * c2) ** 2
        return (E + mb * c2) ** 2 - pc2 - (Mt * c2) ** 2

    K = raiz(s, 0.0, 1e3 * Mt * c2)
    if K < 1e-9 * mp * c2:
        raise ValueError("umbral por debajo del redondeo")
    return {"E_umbral_cinetica_J": K, "E_umbral_total_J": K + mp * c2,
            "momento_en_umbral_kg_m_s": math.sqrt((K + mp * c2) ** 2 - (mp * c2) ** 2) / CLUZ}


@segundo("secciones_eficaces_reaccion", "atenuación del haz integrada a través del blanco", 1e-5)
def secciones(e, v):
    E, S, Ei, n, L = (e[k] for k in ("energias_MeV", "secciones_barn", "energia_incidente_MeV",
                                     "numero_densidad_m3", "grosor_blanco_m"))
    i = next(k for k in range(1, len(E)) if E[k] >= Ei)
    sb = S[i - 1] + (S[i] - S[i - 1]) * (Ei - E[i - 1]) / (E[i] - E[i - 1])
    sm = sb * 1e-28
    queda = rk4(lambda _x, y: [-n * sm * y[0]], [1.0], L, 200)[0]
    return {"seccion_eficaz_barn": sb, "seccion_eficaz_m2": sm, "probabilidad_reaccion": 1 - queda,
            "camino_libre_medio_m": -L / math.log(queda)}


@segundo("aberracion_cromatica_lente", "rayo paralelo trazado con la refracción paraxial en la cara curva", 1e-6)
def cromatica(e, v):
    R, h = float(e["radio_curvatura_m"]), float(e["altura_rayo_m"])
    focos = []
    for clave in ("indice_azul", "indice_rojo"):
        n = float(e[clave])
        # cara plana: nada; cara curva vidrio→aire: n·i = r
        i = h / R
        giro = n * i - i
        focos.append(h / giro)
    return {"focal_azul_m": focos[0], "focal_roja_m": focos[1], "delta_focal_m": focos[1] - focos[0]}


@segundo("calculadora_vibracions_ones_harmonica_optica", "dos rayos principales trazados por la lente", 1e-6)
def lente(e, v):
    if str(e["modo"]) != "optica_geometrica" or str(e["submodo"]) != "lente":
        raise ValueError("solo lente")
    f, s, y = float(e["focal_imagen_f_prime_m"]), float(e["s_objeto_m"]), float(e["y_objeto_m"])
    # rayo por el centro: recta y(x) = (y/s)·x.  Rayo paralelo: sale por el foco imagen: y(x) = y·(1 − x/f)
    x = raiz(lambda t: (y / s) * t - y * (1 - t / f), -100.0, 100.0) if s < -f else None
    if x is None:
        raise ValueError("imagen virtual")
    return {"distancia_imagen_s_prime_m": x, "potencia_optica_dioptrias": 1 / f}

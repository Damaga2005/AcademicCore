# SPDX-License-Identifier: MIT
"""Segundos caminos de fluidos, sólidos que ruedan, dinámica vectorial y metrología."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import derivada, integral, raiz, rk4, segundo

PI = math.pi


@segundo("calculadora_hidrodinamica_bernoulli_poiseuille", "continuidad y energía por unidad de volumen resueltas")
def bernoulli(e, v):
    g, z1, z2, rho, mu, d1, d2, v1, p1 = (float(e[k]) for k in (
        "gravedad_g_m_s2", "altura_1_m", "altura_2_m", "densidad_fluido_kg_m3", "viscosidad_dinamica_pa_s",
        "diametro_1_m", "diametro_2_m", "velocidad_1_m_s", "presion_1_pa"))
    area = lambda d: integral(lambda r: 2 * PI * r, 0.0, d / 2)  # noqa: E731
    Q = area(d1) * v1
    v2 = raiz(lambda u: area(d2) * u - Q, 0.0, 1e4)
    p2 = raiz(lambda p: (p + 0.5 * rho * v2 ** 2 + rho * g * z2) - (p1 + 0.5 * rho * v1 ** 2 + rho * g * z1),
              -1e8, 1e8)
    return {"caudal_m3_s": Q, "velocidad_2_m_s": v2, "caudal_masico_kg_s": rho * Q, "presion_2_kpa": p2 / 1000,
            "delta_p_venturi_kpa": (p1 - p2) / 1000, "numero_reynolds_1": rho * v1 * d1 / mu}


@segundo("calculadora_hidrostatica_arquimedes", "presión integrada con la profundidad y empuje sobre un cubo")
def arquimedes(e, v):
    p0, g, rho, h, V, rc = (float(e[k]) for k in (
        "presion_superficie_pa", "gravedad_g_m_s2", "densidad_fluido_kg_m3", "profundidad_h_m",
        "volumen_cuerpo_m3", "densidad_cuerpo_kg_m3"))
    p = lambda z: integral(lambda _s: rho * g, 0.0, z)  # noqa: E731
    lado = V ** (1 / 3)
    peso = rc * V * g
    # calado d de un cubo flotante: fuerza de presión en la base = peso
    d = raiz(lambda s: p(s) * lado * lado - peso, 0.0, lado) if rc < rho else lado
    empuje = p(d) * lado * lado
    return {"presion_manometrica_kpa": p(h) / 1000, "presion_absoluta_kpa": (p0 + p(h)) / 1000,
            "peso_real_cuerpo_n": peso, "empuje_arquimedes_n": empuje, "volumen_sumergido_m3": d * lado * lado,
            "fraccion_sumergida_pct": 100 * d / lado}


@segundo("vasos_comunicantes_estratificados", "equilibrio de presiones en el fondo y conservación del volumen")
def vasos(e, v):
    rd, rl, A1, A2, Vd, Vl = (float(e[k]) for k in (
        "densidad_liquido_denso_kg_m3", "densidad_liquido_ligero_kg_m3", "seccion_rama1_m2",
        "seccion_rama2_m2", "volumen_total_denso_m3", "volumen_total_ligero_m3"))
    hl = Vl / A2
    h1 = raiz(lambda h: rd * h - (rd * (Vd - A1 * h) / A2 + rl * hl), 0.0, Vd / A1)
    h2 = (Vd - A1 * h1) / A2
    return {"altura_interfaz_rama1_m": h1, "altura_interfaz_rama2_m": h2, "altura_columna_ligera_m": hl,
            "diferencia_niveles_m": abs(h1 - h2)}


@segundo("energia_solido_rodante", "momento de inercia integrado y conservación de la energía")
def rodante(e, v):
    if str(e["tipo"]) != "esfera_maciza":
        raise ValueError("solo esfera maciza")
    g, m, R, h = (float(e[k]) for k in ("g", "m", "R", "h"))
    rho = m / (4 * PI * R ** 3 / 3)
    I = integral(lambda z: 0.5 * rho * PI * (R * R - z * z) ** 2, -R, R)
    u = raiz(lambda s: 0.5 * m * s * s + 0.5 * I * (s / R) ** 2 - m * g * h, 0.0, math.sqrt(4 * g * h))
    Kt, Kr = 0.5 * m * u * u, 0.5 * I * (u / R) ** 2
    return {"v_CM": u, "velocidad_angular_omega": u / R, "energia_cinetica_traslacion": Kt,
            "energia_cinetica_rotacion": Kr, "fraccion_traslacion": Kt / (Kt + Kr),
            "energia_potencial_inicial": m * g * h}


@segundo("curva_peraltada_rozamiento", "equilibrio de fuerzas resuelto para la velocidad en cada límite")
def peralte(e, v):
    if e["cilindro_vertical"]:
        raise ValueError("solo la curva peraltada")
    g, R, th, mu = (float(e[k]) for k in ("g", "R", "theta_grados", "mu_e"))
    th = math.radians(th)

    def vel(f):  # f = roz/N, positivo hacia el centro (pendiente abajo)
        N = 1.0 / (math.cos(th) - f * math.sin(th))  # N/(mg)
        return math.sqrt(R * g * N * (math.sin(th) + f * math.cos(th)))

    salida = {"velocidad_optima_m_s": vel(0.0), "velocidad_maxima_m_s": vel(mu),
              "velocidad_angular_optima_rad_s": vel(0.0) / R}
    if math.tan(th) > mu:
        salida["velocidad_minima_m_s"] = vel(-mu)
    return salida


@segundo("impulso_y_momento_lineal", "movimiento integrado con la fuerza media")
def impulso(e, v):
    m, dt = float(e["m"]), float(e["delta_t"])
    vi, vf = [float(x) for x in e["v_inicial"]], [float(x) for x in e["v_final"]]
    F = [raiz(lambda f, i=i: rk4(lambda _t, y: [f / m], [vi[i]], dt, 20)[0] - vf[i], -1e9, 1e9) for i in range(3)]
    J = [integral(lambda _t, i=i: F[i], 0.0, dt, 4) for i in range(3)]
    return {"fuerza_media": F, "impulso": J, "p_inicial": [m * x for x in vi],
            "p_final": [m * vi[i] + J[i] for i in range(3)], "impulso_modulo": math.hypot(*J)}


@segundo("leyes_newton", "trayectoria integrada bajo cada fuerza y superpuesta", 1e-6)
def newton(e, v):
    m = float(e["m"])
    fs = [[float(x) for x in f] for f in e["fuerzas"]]
    if "gravedad_m_s2" in e:  # con g declarada, el peso es una fuerza más (hacia −y)
        fs.append([0.0, -m * float(e["gravedad_m_s2"]), 0.0])
    pos = [0.0, 0.0, 0.0]
    for f in fs:
        for i in range(3):
            pos[i] += rk4(lambda _t, y, i=i, f=f: [y[1], f[i] / m], [0.0, 0.0], 1.0, 50)[0]
    a = [2 * x for x in pos]
    return {"aceleracion": a, "aceleracion_modulo": math.hypot(*a), "fuerza_resultante": [m * x for x in a],
            "fuerza_modulo": m * math.hypot(*a)}


@segundo("calibracion_instrumento", "sesgo que minimiza los residuos cuadráticos")
def calibracion(e, v):
    err = [float(l) - float(r) for l, r in zip(e["lecturas"], e["referencias"])]
    S = lambda c: sum((x - c) ** 2 for x in err)  # noqa: E731
    sesgo = raiz(lambda c: derivada(S, c, 1e-3), min(err) - 1, max(err) + 1)
    n = len(err)
    return {"sesgo_medio": sesgo, "correccion_recomendada": -sesgo,
            "incertidumbre_tipoA": math.sqrt(S(sesgo) / (n - 1) / n), "error_maximo_abs": max(map(abs, err))}


@segundo("propagacion_errores", "derivadas parciales numéricas", 1e-6)
def propagacion(e, v):
    if str(e["operacion"]) != "producto":
        raise ValueError("solo producto")
    a, b, da, db = (float(e[k]) for k in ("a", "b", "delta_a", "delta_b"))
    fa = derivada(lambda x: x * b, a, 1e-3)
    fb = derivada(lambda x: a * x, b, 1e-3)
    u = abs(fa) * da + abs(fb) * db
    return {"resultado": a * b, "incertidumbre_absoluta": u, "incertidumbre_gaussiana": math.hypot(fa * da, fb * db),
            "error_relativo_porcentaje": 100 * u / abs(a * b)}


@segundo("instrumentos_opticos_aumentos", "rayo oblicuo trazado por las dos lentes")
def telescopio(e, v):
    if str(e["modo"]) != "telescopio":
        raise ValueError("solo telescopio")
    f1, f2 = float(e["focal_objetivo_m"]), float(e["focal_ocular_m"])
    y, th = 0.0, 0.01
    th -= y / f1
    y += th * (f1 + f2)
    th -= y / f2
    return {"aumento": th / 0.01}

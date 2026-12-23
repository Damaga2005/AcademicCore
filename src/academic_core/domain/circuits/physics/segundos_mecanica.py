# SPDX-License-Identifier: MIT
"""Segundos caminos de cinemática, dinámica, sólido rígido y gravitación."""

from __future__ import annotations

import math

from academic_core.domain.circuits.physics.segundo_camino import (
    cruz, derivada, integral, norma, raiz, rk4, segundo,
)

PI = math.pi
G = 6.6743e-11


@segundo("cinematica_polar", "derivadas numéricas de la posición cartesiana", 1e-5)
def polar(e, v):
    r, phi, dr, dphi, ddr, ddphi = (float(e[k]) for k in ("r", "phi", "dr_dt", "dphi_dt", "d2r_dt2", "d2phi_dt2"))
    rr = lambda t: r + dr * t + 0.5 * ddr * t * t  # noqa: E731
    ff = lambda t: phi + dphi * t + 0.5 * ddphi * t * t  # noqa: E731
    xy = (lambda t: rr(t) * math.cos(ff(t)), lambda t: rr(t) * math.sin(ff(t)))
    vel = [derivada(f, 0.0, 1e-3) for f in xy]
    acc = [derivada(lambda t, f=f: derivada(f, t, 1e-3), 0.0, 1e-3) for f in xy]
    ur, uf = (math.cos(phi), math.sin(phi)), (-math.sin(phi), math.cos(phi))
    esc = lambda a, b: a[0] * b[0] + a[1] * b[1]  # noqa: E731
    return {"v_r": esc(vel, ur), "v_phi": esc(vel, uf), "celeridad": norma(vel),
            "a_r": esc(acc, ur), "a_phi": esc(acc, uf), "a_modulo": norma(acc)}


@segundo("cruce_rio_relativo", "simulación de las dos trayectorias y búsqueda del rumbo sin deriva")
def rio(e, v):
    W, u, b = float(e["ancho"]), float(e["v_rio"]), float(e["v_barca"])
    if e["en_kmh"]:
        u, b = u / 3.6, b / 3.6

    def deriva(angulo):
        t = W / (b * math.cos(angulo))
        return (u - b * math.sin(angulo)) * t, t

    x, t = deriva(0.0)
    salida = {"menor_tiempo.tiempo_segundos": t, "menor_tiempo.desviacion_aguas_abajo_metros": x,
              "menor_tiempo.velocidad_tierra_m_s": math.hypot(u, b)}
    if b > u:
        ang = raiz(lambda a: deriva(a)[0], 0.0, PI / 2 - 1e-9)
        salida["cruce_enfrente.angulo_aguas_arriba_rad"] = ang
        salida["cruce_enfrente.tiempo_segundos"] = deriva(ang)[1]
    return salida


@segundo("hodografa_trayectoria", "poligonal recorrida punto a punto y área por triángulos")
def hodografa(e, v):
    pts = [[float(x) for x in p] for p in e["velocidades_m_s"]]
    largo = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    area = sum(0.5 * (a[0] * b[1] - a[1] * b[0]) for a, b in zip(pts, pts[1:]))
    giro = 0.0
    for a, b in zip(pts, pts[1:]):
        d = math.atan2(b[1], b[0]) - math.atan2(a[1], a[0])
        giro += (d + PI) % (2 * PI) - PI
    return {"longitud_hodografa_m_s": largo, "area_barrida_m2_s2": area, "angulo_total_giro_rad": giro,
            "rapidez_maxima_m_s": max(map(norma, pts)), "rapidez_minima_m_s": min(map(norma, pts))}


@segundo("movimiento_relativo_rotatorio", "derivada numérica de la posición en ejes fijos (Rodrigues)", 1e-5)
def rotatorio(e, v):
    va, aa, rp, vr, ar, w, al = ([float(x) for x in e[k]] for k in
                                 ("v_a", "a_a", "r_prime", "v_rel", "a_rel", "omega", "alpha"))
    if norma(cruz(w, al)) > 1e-12:
        raise ValueError("el eje cambia de dirección")
    eje = w if norma(w) else al
    n = [x / norma(eje) for x in eje] if norma(eje) else [0.0, 0.0, 1.0]
    w0, a0 = sum(x * y for x, y in zip(w, n)), sum(x * y for x, y in zip(al, n))

    def pos(t):
        th = w0 * t + 0.5 * a0 * t * t
        p = [rp[i] + vr[i] * t + 0.5 * ar[i] * t * t for i in range(3)]
        c, s = math.cos(th), math.sin(th)
        np_ = cruz(n, p)
        pr = sum(x * y for x, y in zip(n, p))
        return [va[i] * t + 0.5 * aa[i] * t * t + p[i] * c + np_[i] * s + n[i] * pr * (1 - c) for i in range(3)]

    vel = [derivada(lambda t, i=i: pos(t)[i], 0.0, 1e-3) for i in range(3)]
    acc = [derivada(lambda t, i=i: derivada(lambda s: pos(s)[i], t, 1e-3), 0.0, 1e-3) for i in range(3)]
    return {"v_absoluta": vel, "a_absoluta": acc}


@segundo("calculadora_dinamica_newton_general", "integración del movimiento y lectura de la aceleración", 1e-6)
def newton(e, v):
    g, m, ang, me, mc, F = (float(e[k]) for k in (
        "gravedad_m_s2", "masa_kg", "angulo_plano_deg", "coeficiente_rozamiento_estatico",
        "coeficiente_rozamiento_cinetico", "fuerza_externa_paralela_N"))
    if mc > me:
        raise ValueError("rozamientos no físicos")
    th = math.radians(ang)
    peso = [0.0, -m * g]
    t_ = [math.cos(th), math.sin(th)]  # rampa arriba
    n_ = [-math.sin(th), math.cos(th)]
    paralelo = peso[0] * t_[0] + peso[1] * t_[1] + F
    N = -(peso[0] * n_[0] + peso[1] * n_[1])
    if abs(paralelo) <= me * N:
        roz, a = -paralelo, 0.0  # el motor cuenta positivo hacia abajo de la rampa
    else:
        roz = -math.copysign(mc * N, paralelo)
        _x, vel = rk4(lambda _t, y: [y[1], (paralelo + roz) / m], [0.0, 0.0], 1.0, 200)
        a = -vel
    return {"fuerza_normal_N": N, "peso_paralelo_N": abs(peso[0] * t_[0] + peso[1] * t_[1]),
            "fuerza_rozamiento_estatico_max_N": me * N, "fuerza_rozamiento_real_N": roz, "aceleracion_m_s2": a,
            "en_movimiento": abs(paralelo) > me * N}


@segundo("calculadora_energia_pozo_potencial_general", "derivadas numéricas del potencial y búsqueda del equilibrio", 1e-5)
def pozo(e, v):
    c = {k: float(x) for k, x in e["coeficientes_U"].items()}
    m, x, E = float(e["masa_kg"]), float(e["x_eval_m"]), float(e["energia_mecanica_E_J"])
    U = lambda s: c["x4"] * s ** 4 + c["x3"] * s ** 3 + c["x2"] * s ** 2 + c["x1"] * s + c["c"]  # noqa: E731
    d1 = derivada(U, x, 1e-3)
    d2 = derivada(lambda s: derivada(U, s, 1e-3), x, 1e-3)
    salida = {"energia_potencial_J": U(x), "fuerza_conservativa_N": -d1, "derivada_segunda_U": d2}
    if E >= U(x):
        salida["velocidad_m_s"] = math.sqrt(2 * (E - U(x)) / m)
    return salida


@segundo("calculadora_solido_rigido_rodadura_general", "momento de inercia integrado y energía al bajar h", 1e-5)
def rodadura(e, v):
    if str(e["geometria"]) != "esfera_solida":
        raise ValueError("solo esfera maciza")
    g, m, R, ang, h = (float(e[k]) for k in ("gravedad_m_s2", "masa_kg", "radio_m", "angulo_plano_deg",
                                             "altura_descenso_m"))
    rho = m / (4 * PI * R ** 3 / 3)
    # discos apilados
    I = integral(lambda z: 0.5 * rho * PI * (R * R - z * z) ** 2, -R, R)
    vel = raiz(lambda u: 0.5 * m * u * u + 0.5 * I * (u / R) ** 2 - m * g * h, 0.0, math.sqrt(4 * g * h))
    th = math.radians(ang)
    a = vel * vel / (2 * h / math.sin(th))
    f = m * g * math.sin(th) - m * a
    if f > float(e["coeficiente_rozamiento_estatico"]) * m * g * math.cos(th):
        raise ValueError("desliza: la conservación de la energía de rodadura pura no aplica")
    return {"momento_inercia_cm_kg_m2": I, "aceleracion_centro_masas_m_s2": a, "fuerza_rozamiento_N": f,
            "aceleracion_angular_rad_s2": a / R, "velocidad_tras_descenso_h_m_s": vel, "desliza": False}


@segundo("tensor_inercia_rotacion_3d", "integrales del tensor sobre el volumen del paralelepípedo")
def tensor(e, v):
    m, a, b, c = (float(e[k]) for k in ("masa_kg", "a_m", "b_m", "c_m"))
    w = [float(x) for x in e["omega_rad_s"]]
    medio = [integral(lambda x, L=L: x * x / L, -L / 2, L / 2, 8) for L in (a, b, c)]  # <x²>
    I = [m * (medio[1] + medio[2]), m * (medio[0] + medio[2]), m * (medio[0] + medio[1])]
    Lv = [I[i] * w[i] for i in range(3)]
    return {"Ixx_kg_m2": I[0], "Iyy_kg_m2": I[1], "Izz_kg_m2": I[2], "Lx": Lv[0], "Ly": Lv[1], "Lz": Lv[2],
            "modulo_L": norma(Lv), "energia_rotacional_J": 0.5 * sum(Lv[i] * w[i] for i in range(3))}


@segundo("calculadora_camp_gravitatori_newtonia", "órbita buscada por equilibrio y potencial integrado desde lejos")
def satelite(e, v):
    if str(e["modo"]) != "satelite_orbita":
        raise ValueError("solo órbita de satélite")
    Gc, M, R, h, m = (float(e[k]) for k in ("G", "M_central_kg", "R_cuerpo_m", "altura_km", "m_satelite_kg"))
    r = R + 1000.0 * h
    g = lambda s: Gc * M / (s * s)  # noqa: E731
    # V(r) = −∫_r^∞ g ds, con s = r/u
    V = lambda s: -integral(lambda u: g(s / u) * s / (u * u), 1e-9, 1.0)  # noqa: E731
    vel = raiz(lambda u: m * u * u / r - m * g(r), 0.0, 1e6)
    return {"radio_orbita_r_m": r, "gravedad_superficie_g0_m_s2": g(R), "gravedad_altura_gh_m_s2": g(r),
            "potencial_superficie_J_kg": V(R), "potencial_orbita_J_kg": V(r), "velocidad_orbital_m_s": vel}


@segundo("mareas_potencial_efectivo", "diferencia del campo del astro entre dos puntos", 2e-2)
def mareas(e, v):
    M, d, R = (float(e[k]) for k in ("M_fuente_kg", "distancia_m", "radio_cuerpo_m"))
    g = lambda s: G * M / (s * s)  # noqa: E731
    axial = R * -derivada(g, d, d * 1e-3)
    return {"aceleracion_marea_axial_m_s2": axial, "aceleracion_marea_transversal_m_s2": g(d) * R / d,
            "aceleracion_exacta_eje_m_s2": g(d - R) - g(d)}

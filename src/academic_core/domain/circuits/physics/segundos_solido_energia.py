# SPDX-License-Identifier: MIT
"""Segundos caminos de sólido rígido, choques, pozos de potencial y volúmenes de control."""

from __future__ import annotations

import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import cruz, integral, raiz, rk4, segundo

PI = math.pi


def _v3(x):
    return [float(c) for c in x] + [0.0] * (3 - len(x))


@segundo("centro_de_masas_continuo", "integración numérica sobre la geometría", 1e-8)
def cm_continuo(e, v):
    if e["geometria"] != "alambre_semicircular":
        return {}
    R = float(e["R"])
    y = integral(lambda a: R * math.sin(a), 0, PI, 200) / integral(lambda a: 1.0, 0, PI, 200)
    return {"y_CM": y, "factor_R": y / R}


@segundo("momento_cinetico_sistema", "suma de los momentos de las dos masas en el sistema laboratorio", 1e-9)
def cinetico_sistema(e, v):
    m, R, w = float(e["m_particula"]), float(e["R"]), float(e["omega_z"])
    rc, vc = _v3(e["r_CM"]), _v3(e["v_CM"])
    total = [0.0, 0.0, 0.0]
    for s in (1, -1):
        rel = [s * R, 0.0, 0.0]
        pos = [a + b for a, b in zip(rc, rel)]
        vel = [a + b for a, b in zip(vc, cruz([0.0, 0.0, w], rel))]
        total = [a + m * b for a, b in zip(total, cruz(pos, vel))]
    return {"L_total_SLAB": total}


@segundo("centro_masas_barra_no_uniforme", "integración numérica de la densidad lineal", 1e-9)
def barra(e, v):
    L, M, k = float(e["L"]), float(e["M"]), float(e["k"])
    forma = lambda x: 1.0 + k * x  # noqa: E731
    total = integral(forma, 0, L, 200)
    x = integral(lambda s: s * forma(s), 0, L, 200) / total
    return {"x_CM": x, "fraccion_L": x / L, "lambda_0": M / total}


@segundo("momento_inercia_geometrias", "integración numérica de r² sobre el cuerpo", 1e-7)
def inercia(e, v):
    tipo, M = str(e["tipo"]).lower(), float(e["M"])
    d = {k: float(e[k]) for k in ("R", "L", "a", "b", "R1", "R2") if k in e}

    def media(f, pesos, a, b):
        return integral(lambda s: f(s) * pesos(s), a, b) / integral(pesos, a, b)

    if tipo in ("barra_centro", "barra_extremo"):
        L = d["L"]
        a = -L / 2 if tipo == "barra_centro" else 0.0
        r2 = media(lambda x: x * x, lambda x: 1.0, a, a + L)
    elif tipo in ("disco_eje", "cilindro_macizo_eje"):
        r2 = media(lambda r: r * r, lambda r: r, 0, d["R"])
    elif tipo == "disco_diametro":
        r2 = media(lambda r: r * r, lambda r: r, 0, d["R"]) * media(
            lambda a: math.sin(a) ** 2, lambda a: 1.0, 0, 2 * PI)
    elif tipo == "cilindro_macizo_transversal":
        r2 = media(lambda r: r * r, lambda r: r, 0, d["R"]) * media(
            lambda a: math.sin(a) ** 2, lambda a: 1.0, 0, 2 * PI) + media(
            lambda z: z * z, lambda z: 1.0, -d["L"] / 2, d["L"] / 2)
    elif tipo == "corteza_cilindrica":
        r2 = media(lambda a: d["R"] ** 2, lambda a: 1.0, 0, 2 * PI)
    elif tipo == "cilindro_hueco":
        r2 = media(lambda r: r * r, lambda r: r, d["R1"], d["R2"])
    elif tipo == "esfera_maciza":
        R = d["R"]
        r2 = media(lambda z: (R * R - z * z) / 2, lambda z: R * R - z * z, -R, R)
    elif tipo == "esfera_hueca":
        r2 = media(lambda a: (d["R"] * math.sin(a)) ** 2, math.sin, 0, PI)
    elif tipo == "lamina_delgada":
        r2 = sum(media(lambda x: x * x, lambda x: 1.0, -c / 2, c / 2) for c in (d["a"], d["b"]))
    elif tipo == "cono_eje":
        R = d["R"]
        r2 = media(lambda s: (R * s) ** 2 / 2, lambda s: s * s, 0, 1)
    else:
        return {}
    return {"momento_inercia_I": M * r2}


@segundo("rodadura_billar", "sistema de traslación y rotación resuelto numéricamente", 1e-9)
def billar(e, v):
    M, R, h, F, mu, g = (float(e[k]) for k in ("M", "R", "h", "F", "mu", "g"))
    I = 0.4 * M * R * R
    # incógnitas (a, Fr): M a - Fr = F ; I a / R + Fr R = F h
    a, fr = np.linalg.solve([[M, -1.0], [I / R, R]], [F, F * h])
    salida = {"aceleracion_CM": float(a)}
    if abs(fr) > 1e-9 * abs(F):
        salida["fuerza_rozamiento_Fr"] = float(fr)
        salida["fuerza_maxima_sin_deslizar"] = mu * M * g * F / abs(float(fr))
    return salida


@segundo("rodadura_plano_inclinado", "sistema de traslación y rotación resuelto numéricamente", 1e-8)
def plano(e, v):
    g, M, R, mu = (float(e[k]) for k in ("g", "M", "R", "mu"))
    th = math.radians(float(e["theta_grados"]))
    beta = {"esfera_maciza": 0.4, "esfera_hueca": 2 / 3, "cilindro_macizo": 0.5, "disco": 0.5,
            "aro": 1.0, "cilindro_hueco": 1.0, "cilindro_delgado": 1.0}[str(e["tipo"]).lower()]
    I = beta * M * R * R

    def resolver(ang):
        return np.linalg.solve([[M, 1.0], [I / R, -R]], [M * g * math.sin(ang), 0.0])

    a, fr = resolver(th)
    if fr > mu * M * g * math.cos(th):
        return {}
    limite = raiz(lambda x: resolver(x)[1] - mu * M * g * math.cos(x), 0.0, PI / 2 - 1e-9, 80)
    return {"aceleracion_CM": float(a), "fuerza_rozamiento_Fr": float(fr), "fuerza_normal": M * g * math.cos(th),
            "angulo_maximo_rodadura_grados": math.degrees(limite)}


@segundo("frenado_zapata_cilindro", "integración del giro hasta que se detiene", 1e-9)
def zapata(e, v):
    M, R, rpm, mu, F = (float(e[k]) for k in ("M", "R", "rpm", "mu", "F"))
    I = M * integral(lambda r: r ** 3, 0, R) / integral(lambda r: r, 0, R)
    par, w0 = mu * F * R, rpm * PI / 30
    if par <= 0 or w0 <= 0:
        return {}
    giro = lambda t: rk4(lambda s, y: [y[1], -par / I], [0.0, w0], t, 100)  # noqa: E731
    t = raiz(lambda s: giro(s)[1], 0.0, 2 * w0 * I / par, 60)
    angulo = giro(t)[0]
    return {"tiempo_frenado_segundos": t, "angulo_girado_rad": angulo, "numero_vueltas": angulo / (2 * PI),
            "energia_cinetica_disipada_J": par * angulo, "momento_inercia_I": I}


@segundo("atwood_con_inercia_polea", "conservación de la energía y segunda ley en cada masa", 1e-9)
def atwood(e, v):
    g, m1, m2, M, R, h = (float(e[k]) for k in ("g", "m1", "m2", "M_polea", "R", "h"))
    if m1 == m2 or h <= 0:
        return {}
    I = 0.5 * M * R * R
    v2 = 2 * abs(m2 - m1) * g * h / (m1 + m2 + I / R ** 2)
    a = v2 / (2 * h)
    s = 1 if m2 > m1 else -1
    return {"velocidad_final_v_m_s": math.sqrt(v2), "aceleracion_a_m_s2": a,
            "tension_cuerda_m1_T1_N": m1 * (g + s * a), "tension_cuerda_m2_T2_N": m2 * (g - s * a)}


@segundo("teorema_konig_energia", "energía interna por velocidades relativas entre parejas", 1e-9)
def konig(e, v):
    p = [(float(x["m"]), _v3(x["v"])) for x in e["particulas"]]
    M = sum(m for m, _ in p)
    interna = sum(a * b * math.dist(u, w) ** 2 for i, (a, u) in enumerate(p) for b, w in p[i + 1:]) / (2 * M)
    total = sum(0.5 * m * sum(c * c for c in u) for m, u in p)
    return {"energia_cinetica_interna_SCM": interna, "energia_cinetica_total": total,
            "energia_cinetica_CM_orbital": total - interna}


def _choque(m1, m2, u1, u2, ec):
    """Momento lineal y coeficiente de restitución como sistema lineal."""
    return [float(x) for x in np.linalg.solve([[m1, m2], [-1.0, 1.0]], [m1 * u1 + m2 * u2, ec * (u1 - u2)])]


@segundo("colision_dos_cuerpos_1d", "momento y restitución resueltos como sistema", 1e-9)
def choque_1d(e, v):
    m1, m2, u1, u2, ec = (float(e[k]) for k in ("m1", "m2", "v1i", "v2i", "e"))
    a, b = _choque(m1, m2, u1, u2, ec)
    return {"v1f": a, "v2f": b, "energia_cinetica_final": 0.5 * (m1 * a * a + m2 * b * b)}


@segundo("colision_masa_pesada", "límite de dos cuerpos con una masa 10¹² veces mayor", 1e-9)
def choque_pesada(e, v):
    vx, vy, V, ec = (float(e[k]) for k in ("v_xi", "v_yi", "V0_x", "e"))
    a, _ = _choque(1.0, 1e12, vx, V, ec)
    return {"v_xf": a, "celeridad_final": math.hypot(a, vy), "celeridad_inicial": math.hypot(vx, vy)}


@segundo("choque_con_muelle_1d", "simulación del choque a través del muelle", 1e-6)
def muelle(e, v):
    m1, m2, u1, u2, k = (float(e[c]) for c in ("m1", "m2", "v1i", "v2i", "k"))
    if u1 <= u2 or k <= 0:
        return {}
    mu = m1 * m2 / (m1 + m2)
    w = math.sqrt(k / mu)

    def estado(t):
        # y = (compresión, v1, x2, v2): la fuerza solo depende de la compresión
        return rk4(lambda s, y: [y[1] - y[2], -k * y[0] / m1, k * y[0] / m2], [0.0, u1, u2], t, 400)

    maximo = estado(PI / (2 * w))
    fin = estado(PI / w)
    cero = 1e-9 * (abs(u1) + abs(u2))
    v1f, v2f = (0.0 if abs(x) < cero else x for x in (fin[1], fin[2]))
    return {"compresion_maxima_muelle_m": maximo[0], "velocidad_v1f_SLAB": v1f, "velocidad_v2f_SLAB": v2f,
            "velocidad_CM": maximo[1]}


@segundo("balance_volumen_control", "búsqueda de la entalpía de salida que cierra la energía", 1e-9)
def control(e, v):
    m, hi, ki, pi, ko, po, q, w = (float(e[k]) for k in (
        "mdot_in_kg_s", "h_in_J_kg", "ke_in_J_kg", "pe_in_J_kg", "ke_out_J_kg", "pe_out_J_kg", "Q_dot_W", "W_dot_W"))
    entra = m * (hi + ki + pi) + q
    escala = abs(entra) / m + abs(w) / m + abs(ko) + abs(po) + 1
    return {"h_out_J_kg": raiz(lambda h: m * (h + ko + po) + w - entra, -10 * escala, 10 * escala)}


@segundo("numeros_adimensionales", "cocientes de resistencias, tiempos característicos y fuerzas", 1e-9)
def adimensionales(e, v):
    ks, kf, L, h, rho, cp, mu, u, t, beta, dT, g = (float(e[k]) for k in (
        "k_solido_W_mK", "k_fluido_W_mK", "L_m", "h_W_m2K", "densidad_kg_m3", "cp_J_kgK",
        "viscosidad_dinamica_pa_s", "velocidad_m_s", "tiempo_s", "beta_K", "delta_T_K", "g_m_s2"))
    alfa, nu = kf / rho / cp, mu / rho
    salida = {"Biot": (L / ks) / (1 / h) if h else 0.0, "Nusselt": (L / kf) / (1 / h) if h else 0.0,
              "Fourier": t / (L * L / alfa), "Prandtl": nu / alfa, "Reynolds": (rho * u * u) / (mu * u / L) if u else 0.0,
              "Grashof": (g * beta * dT) * L ** 3 / nu ** 2, "Peclet": (L * L / alfa) / (L / u) if u else 0.0}
    return {k: x for k, x in salida.items() if k in v}


@segundo("analisis_pozo_potencial_1d", "búsqueda numérica del mínimo, la curvatura y los retornos", 1e-6)
def pozo(e, v):
    if e["tipo"] != "racional_upc":
        return {}
    m, E = float(e["m"]), float(e["E"])
    if not -1 < E < 0:
        return {}
    U = lambda x: -2 * x / (x * x + 1)  # noqa: E731
    x0 = raiz(lambda x: U(x + 1e-6) - U(x - 1e-6), 0.2, 3.0)
    k = (U(x0 + 1e-4) - 2 * U(x0) + U(x0 - 1e-4)) / 1e-8
    return {"potencial_minimo": U(x0), "constante_elastica_efectiva_k": k, "frecuencia_angular_omega0": math.sqrt(k / m),
            "velocidad_maxima": math.sqrt(2 * (E - U(x0)) / m),
            "puntos_retorno": [raiz(lambda x: U(x) - E, 1e-9, 1.0), raiz(lambda x: U(x) - E, 1.0, 1e9)]}

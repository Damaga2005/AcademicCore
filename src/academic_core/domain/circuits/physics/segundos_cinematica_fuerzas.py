# SPDX-License-Identifier: MIT
"""Segundos caminos de cinemática, fuerzas, equilibrio y trabajo."""

from __future__ import annotations

import math

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import (
    cruz, derivada, integral, norma, raiz, rk4, segundo,
)


def _v3(x):
    return [float(c) for c in x] + [0.0] * (3 - len(x))


@segundo("analisis_datos_discretos_1d", "desplazamiento reconstruido sumando velocidad por intervalo")
def datos_1d(e, v):
    t, x = e["t"], e["x"]
    pasos = [vi * (b - a) for vi, a, b in zip(v["v_instantaneas"], t, t[1:])]
    total = sum(pasos)
    return {"desplazamiento_total": total, "v_media_global": total / (t[-1] - t[0])}


@segundo("integrar_aceleracion_1d", "integración numérica de la aceleración (Runge-Kutta)")
def integrar_1d(e, v):
    if e["tipo"] != "lineal":
        return {}
    al, t = float(e["alpha"]), float(e["t"])
    x, vel = rk4(lambda s, y: [y[1], al * s], [float(e["x0"]), float(e["v0"])], t, 200)
    return {"x": x, "v": vel, "a": al * t}


@segundo("componentes_intrinsecas", "derivada numérica del módulo de la velocidad", 1e-5)
def intrinsecas(e, v):
    vel, ac = _v3(e["v"]), _v3(e["a"])
    modulo = lambda t: norma([a + b * t for a, b in zip(vel, ac)])  # noqa: E731
    h = 1e-3 * norma(vel) / norma(ac)
    at = derivada(modulo, 0.0, h)
    an = math.sqrt(max(norma(ac) ** 2 - at * at, 0.0))
    return {"a_t": at, "a_n": an, "radio_curvatura_rho": modulo(0.0) ** 2 / an}


@segundo("gravedad_efectiva", "gradiente numérico del potencial gravitatorio", 1e-6)
def gravedad(e, v):
    R, h, g0, m = (float(e[k]) for k in ("R_T", "h", "g0", "m"))
    U = lambda r: -g0 * R * R / r  # noqa: E731
    g = derivada(U, R + h, R * 1e-3)
    pendiente = derivada(lambda z: derivada(U, z, R * 1e-3), R, R * 1e-3)
    return {"g_exacto": g, "g_aprox": g0 + pendiente * h, "peso_exacto": m * g}


@segundo("cuna_sin_rozamiento", "búsqueda de la aceleración que anula la componente a lo largo del plano")
def cuna(e, v):
    al, m, g = math.radians(float(e["alpha_grados"])), float(e["m"]), float(e["g"])
    a = raiz(lambda x: g * math.sin(al) - x * math.cos(al), 0.0, 100 * g)
    return {"aceleracion_necesaria": a, "fuerza_normal": m * (g * math.cos(al) + a * math.sin(al))}


@segundo("friccion_viscosa_1d", "integración numérica de m dv/dt = -b v", 1e-6)
def viscosa(e, v):
    m, b, v0, t = (float(e[k]) for k in ("m", "b", "v0", "t"))
    f = lambda s, y: [y[1], -b / m * y[1]]  # noqa: E731
    x, vel = rk4(f, [0.0, v0], t, 1000)
    lejos, _ = rk4(f, [0.0, v0], 30 * m / b, 3000)
    return {"posicion_t": x, "velocidad_t": vel, "aceleracion_t": -b / m * vel,
            "distancia_asintotica_max": lejos, "constante_tiempo_tau": t / math.log(v0 / vel)}


@segundo("escalera_apoyada_estatica", "equilibrio de momentos resuelto numéricamente")
def escalera(e, v):
    g, L, M, mu = (float(e[k]) for k in ("g", "L", "M", "mu"))
    mp, lp = float(e["M_persona"]), float(e["L_persona"])
    al = math.radians(float(e["alpha_grados"]))
    momento = lambda n2: n2 * L * math.sin(al) - (M * L / 2 + mp * lp) * g * math.cos(al)  # noqa: E731
    n2 = raiz(momento, 0.0, 100 * (M + mp) * g / math.tan(al))
    n1 = (M + mp) * g
    return {"normal_pared_N2": n2, "normal_suelo_N1": n1, "coeficiente_rozamiento_minimo": n2 / n1,
            "fuerza_rozamiento_maxima": mu * n1, "escalera_estable": n2 <= mu * n1}


@segundo("viga_biapoyada_cargas", "momentos respecto de cada apoyo e integración del cortante")
def viga(e, v):
    L, x = float(e["L_m"]), float(e["x_seccion_m"])
    cargas = [(float(a), float(p)) for a, p in e["cargas"]]
    total = sum(p for _, p in cargas)
    rb = raiz(lambda r: r * L - sum(a * p for a, p in cargas), -10 * total - 1, 10 * total + 1)
    ra = total - rb
    cortes = sorted({0.0, x, *(a for a, _ in cargas if 0 < a < x)})
    momento = sum((ra - sum(p for a, p in cargas if a <= i)) * (s - i) for i, s in zip(cortes, cortes[1:]))
    return {"reaccion_izquierda_N": ra, "reaccion_derecha_N": rb,
            "cortante_en_x_N": ra - sum(p for a, p in cargas if a <= x), "momento_en_x_N_m": momento}


def _equilibrio(e, dim):
    conocidas = [sum(float(f[k]) for f in e["fuerzas_conocidas_N"]) for k in range(dim)]
    A = np.array([[float(d[k]) / norma(d) for d in e["direcciones"]] for k in range(dim)])
    sol = np.linalg.lstsq(A, -np.array(conocidas), rcond=None)[0]
    escala = max(abs(x) for x in conocidas)
    return {f"magnitud_{i + 1}_N": float(s) for i, s in enumerate(sol) if abs(s) > 1e-9 * escala}


@segundo("equilibrio_general_2d", "mínimos cuadrados del sistema de fuerzas")
def equilibrio_2d(e, v):
    return _equilibrio(e, 2)


@segundo("equilibrio_general_3d", "mínimos cuadrados del sistema de fuerzas")
def equilibrio_3d(e, v):
    return _equilibrio(e, 3)


@segundo("momento_cinetico_particula", "giro del vector de posición a lo largo de la trayectoria", 1e-6)
def momento_particula(e, v):
    r, vel, m = _v3(e["r"]), _v3(e["v"]), float(e["m"])
    d = norma(r)
    seno = norma(cruz(r, vel)) / (d * norma(vel))
    salida = {"momento_cinetico_modulo": m * d * norma(vel) * seno, "momento_inercia_origen": m * d * d,
              "distancia_origen": d}
    if r[2] == 0 and vel[2] == 0:
        h = 1e-3 * d / norma(vel)
        ang = lambda t: math.atan2(  # noqa: E731
            r[0] * (r[1] + vel[1] * t) - r[1] * (r[0] + vel[0] * t),
            r[0] * (r[0] + vel[0] * t) + r[1] * (r[1] + vel[1] * t))
        salida["velocidad_angular_z"] = derivada(ang, 0.0, h)
    return salida


@segundo("momento_fuerza_y_fuerzas_centrales", "derivada numérica del momento cinético y del área barrida", 1e-5)
def momento_fuerza(e, v):
    r, vel, F, m = _v3(e["r"]), _v3(e["v"]), _v3(e["F"]), float(e["m"])
    pos = lambda t: [a + b * t + 0.5 * c / m * t * t for a, b, c in zip(r, vel, F)]  # noqa: E731
    mom = lambda t: cruz(pos(t), [m * (b + c / m * t) for b, c in zip(vel, F)])  # noqa: E731
    h = 1e-3
    tau = [derivada(lambda t, k=k: mom(t)[k], 0.0, h) for k in range(3)]
    area = derivada(lambda t: math.copysign(0.5 * norma(cruz(r, pos(t))), t), 1e-2, 1e-3)
    salida = {"momento_fuerza_modulo": norma(tau), "momento_cinetico_modulo": norma(mom(0.0))}
    if norma(tau) <= 1e-9:
        salida["velocidad_areolar"] = area
    return salida


@segundo("rotacion_radio_variable", "trabajo de la tensión integrado al acortar el radio")
def radio_variable(e, v):
    m, R1, R2, w1 = (float(e[k]) for k in ("m", "R1", "R2", "omega1"))
    L = m * w1 * R1 * R1
    T = lambda r: L * L / (m * r ** 3)  # noqa: E731
    W = integral(T, R2, R1, 400)
    k1 = 0.5 * m * (w1 * R1) ** 2
    w2 = math.sqrt(2 * (k1 + W) / (m * R2 * R2))
    return {"trabajo_realizado_por_tension": W, "omega2_rad_s": w2, "v2": w2 * R2,
            "tension_final_T2": m * (w2 * R2) ** 2 / R2, "tension_inicial_T1": m * (w1 * R1) ** 2 / R1}


@segundo("trabajo_y_potencia", "integral de la potencia a lo largo de la trayectoria", 1e-6)
def trabajo_potencia(e, v):
    if e["modo"] != "trayectoria_cuadratica":
        return {}
    m, t1, t2 = float(e["m"]), float(e["t1"]), float(e["t2"])
    x = lambda t: float(e["cx2"]) * t * t + float(e["cx1"]) * t  # noqa: E731
    y = lambda t: float(e["cy2"]) * t * t + float(e["cy1"]) * t  # noqa: E731
    h = max(abs(t2 - t1), 1.0) * 1e-2
    vel = lambda t: (derivada(x, t, h), derivada(y, t, h))  # noqa: E731
    acc = lambda t: tuple(derivada(lambda s, k=k: vel(s)[k], t, h) for k in (0, 1))  # noqa: E731
    pot = lambda t: m * sum(a * b for a, b in zip(acc(t), vel(t)))  # noqa: E731
    return {"trabajo": integral(pot, t1, t2, 100), "potencia_t1": pot(t1), "potencia_t2": pot(t2),
            "v_inicial": norma(vel(t1)), "v_final": norma(vel(t2))}


@segundo("trabajo_circulacion_poligonal", "integral de línea numérica del campo en los cuatro lados")
def circulacion(e, v):
    c, a = float(e["c"]), float(e["a"])
    F = lambda x, y: (0.0, c * x)  # F = c·x j (ejemplo UPC 3.e3)  # noqa: E731
    esquinas = [(-a, 0.0), (2 * a, 0.0), (2 * a, a), (-a, a), (-a, 0.0)]

    def lado(p, q):
        dx, dy = q[0] - p[0], q[1] - p[1]
        return integral(lambda s: sum(f * d for f, d in zip(F(p[0] + s * dx, p[1] + s * dy), (dx, dy))), 0, 1, 20)

    tramos = [lado(p, q) for p, q in zip(esquinas, esquinas[1:])]
    return {"W_BC": tramos[1], "W_DA": tramos[3], "trabajo_cerrado_total": sum(tramos),
            "flujo_rotacional_stokes": sum(tramos)}


@segundo("pendulo_vertical_huygens", "integración numérica de la oscilación hasta el punto más bajo")
def pendulo_huygens(e, v):
    if str(e["modo"]).lower() not in ("suelta_con_angulo", "oscilacion"):
        return {}
    g, m, R = float(e["g"]), float(e["m"]), float(e["R"])
    th0 = math.radians(float(e["theta0_grados"]))
    if not 0 < th0 <= math.pi:
        return {}
    f = lambda s, y: [y[1], -g / R * math.sin(y[0])]  # noqa: E731
    paso = math.sqrt(R / g) / 400
    y, t = [th0, 0.0], 0.0
    for _ in range(4000):
        sig = rk4(f, y, paso, 1)
        if sig[0] <= 0:
            frac = raiz(lambda h: rk4(f, y, h, 1)[0], 0.0, paso, 60)
            y = rk4(f, y, frac, 1)
            break
        y, t = sig, t + paso
    else:
        return {}
    vel = abs(y[1]) * R
    return {"velocidad_fondo_m_s": vel, "tension_fondo_N": m * g + m * vel * vel / R,
            "aceleracion_normal_fondo": vel * vel / R}


def _despegue(g, R, v0):
    """Ángulo desde la cima en el que se anula la normal, con la velocidad integrada de la fuerza tangencial."""
    v2 = lambda th: v0 * v0 + 2 * integral(lambda a: g * math.sin(a) * R, 0.0, th, 40)  # noqa: E731
    th = raiz(lambda a: g * math.cos(a) - v2(a) / R, 0.0, math.pi / 2, 80)
    return th, math.sqrt(v2(th))


@segundo("despegue_cupula_esferica", "búsqueda del ángulo en que se anula la normal")
def cupula(e, v):
    g, R = float(e["g"]), float(e["R"])
    th, vel = _despegue(g, R, 0.0)
    return {"angulo_despegue_rad": th, "velocidad_despegue_m_s": vel,
            "aceleracion_tangencial_despegue": g * math.sin(th), "aceleracion_normal_despegue": vel * vel / R}


@segundo("talud_cilindrico_despegue", "búsqueda del despegue y vuelo integrado hasta el suelo", 1e-6)
def talud(e, v):
    g, r, v0 = float(e["g"]), float(e["r"]), float(e["v0"])
    if v0 * v0 >= g * r or v0 < 0:
        return {}
    th, vc = _despegue(g, r, v0)
    x0, y0 = r * math.sin(th), r * math.cos(th)
    vx, vy = vc * math.cos(th), -vc * math.sin(th)
    vuelo = lambda t: rk4(lambda s, y: [y[1], 0.0, y[3], -g], [x0, vx, y0, vy], t, 50)  # noqa: E731
    t = raiz(lambda s: vuelo(s)[2], 1e-9, 10 * math.sqrt(r / g) + 10, 80)
    fin = vuelo(t)
    # el motor mide este ángulo desde la horizontal
    return {"angulo_despegue_rad": math.pi / 2 - th, "velocidad_despegue_vc_m_s": vc, "velocidad_impacto_x_m_s": fin[1],
            "velocidad_impacto_y_m_s": fin[3], "velocidad_impacto_modulo_m_s": math.hypot(fin[1], fin[3])}


@segundo("potencial_lennard_jones", "derivadas numéricas del potencial")
def lennard(e, v):
    U0, x0, m, x, vel = (float(e[k]) for k in ("U0", "x0", "m", "x", "v"))
    U = lambda z: U0 * ((x0 / z) ** 12 - 2 * (x0 / z) ** 6)  # noqa: E731
    k = derivada(lambda z: derivada(U, z, 1e-4 * x0), x0, 1e-3 * x0)
    return {"potencial_U_J": U(x), "fuerza_F_N": -derivada(U, x, 1e-4 * x), "constante_elastica_k_N_m": k,
            "frecuencia_angular_omega0_rad_s": math.sqrt(k / m), "energia_mecanica_J": U(x) + 0.5 * m * vel * vel}

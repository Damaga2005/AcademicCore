# SPDX-License-Identifier: MIT
"""Segundos caminos de oscilaciones, tratamiento de datos, integradores, difusión y dos cuerpos."""

from __future__ import annotations

import cmath
import math
import statistics

try:
    import numpy as np
except ImportError:  # pragma: no cover - entorno sin dependencias científicas (CI-16)
    np = None  # type: ignore[assignment]

from academic_core.domain.circuits.physics.segundo_camino import raiz, rk4, segundo

PI = math.pi


def _maximo(f, a, b, pasos=200):
    r = (math.sqrt(5) - 1) / 2
    for _ in range(pasos):
        c, d = b - r * (b - a), a + r * (b - a)
        if f(c) >= f(d):
            b = d
        else:
            a = c
    return 0.5 * (a + b)


@segundo("oscilador_amortiguado", "simulación del movimiento y medida de pseudoperiodo y decaimiento", 1e-6)
def amortiguado(e, v):
    m, k, b = float(e["m"]), float(e["k"]), float(e["b"])
    if not 0 < b * b < 4 * m * k * 0.98:
        return {}
    f = lambda s, y: [y[1], -(k * y[0] + b * y[1]) / m]  # noqa: E731
    paso = 2 * PI * math.sqrt(m / k) / 200
    y, t, maximos = [1.0, 0.0], 0.0, []
    for _ in range(5000):
        sig = rk4(f, y, paso, 1)
        if y[1] > 0 >= sig[1]:  # máximo de la posición: velocidad que pasa por cero
            h = raiz(lambda h, y=y: rk4(f, y, h, 1)[1], 0.0, paso, 60)
            maximos.append((t + h, rk4(f, y, h, 1)[0]))
            if len(maximos) == 2:
                break
        y, t = sig, t + paso
    if len(maximos) < 2:
        return {}
    periodo, razon = maximos[1][0] - maximos[0][0], maximos[0][1] / maximos[1][1]
    return {"pseudoperiodo_T_prime": periodo, "decaimiento_logaritmico_delta": math.log(razon),
            "frecuencia_exacta_omega_prime": 2 * PI / periodo,
            "perdida_energia_por_ciclo_exacta": 1 - razon ** -2}


@segundo("oscilador_forzado_estacionario", "impedancia compleja y búsqueda numérica de resonancia y cortes")
def forzado(e, v):
    m, k, b, F0, w = (float(e[c]) for c in ("m", "k", "b", "F0", "omega"))
    if b <= 0 or w <= 0:
        return {}
    X = lambda s: F0 / complex(k - m * s * s, b * s)  # noqa: E731
    potencia = lambda s: 0.5 * b * abs(s * X(s)) ** 2  # noqa: E731
    w0 = math.sqrt(k / m)
    pico = potencia(w0)
    salida = {"amplitud_posicion_A": abs(X(w)), "amplitud_velocidad_v0": w * abs(X(w)),
              "amplitud_aceleracion_a0": w * w * abs(X(w)), "potencia_media_absorbida": potencia(w),
              "frecuencia_corte_inferior_wc1": raiz(lambda s: potencia(s) - pico / 2, w0 * 1e-6, w0),
              "frecuencia_corte_superior_wc2": raiz(lambda s: potencia(s) - pico / 2, w0, 100 * w0 + 10 * b / m)}
    if b * b < 2 * m * k * 0.9:
        wr = _maximo(lambda s: abs(X(s)), 1e-9, 2 * w0)
        salida["amplitud_maxima_posicion"] = abs(X(wr))
    return salida


@segundo("osciladores_acoplados_modos_normales", "autovalores numéricos de la matriz M⁻¹K", 1e-9)
def acoplados(e, v):
    m1, m2, k1, k2, k3 = (float(e[c]) for c in ("m1_kg", "m2_kg", "k1_N_m", "k2_N_m", "k3_N_m"))
    A = np.array([[(k1 + k2) / m1, -k2 / m1], [-k2 / m2, (k2 + k3) / m2]])
    # el modo lento sale de la matriz inversa: en la directa, un modo mucho más rápido se come sus cifras
    inversa, vec_lento = np.linalg.eig(np.linalg.inv(A))
    directa, vec_rapido = np.linalg.eig(A)
    a, b = int(np.argmax(inversa.real)), int(np.argmax(directa.real))
    lam, vec = np.array([1 / inversa[a], directa[b]]), np.column_stack([vec_lento[:, a], vec_rapido[:, b]])
    salida = {}
    for i, j in enumerate((0, 1), 1):
        salida[f"frecuencia_modo{i}_Hz"] = math.sqrt(lam.real[j]) / (2 * PI)
        salida[f"relacion_modo{i}_x2_x1"] = float(vec[1, j].real / vec[0, j].real)
    return salida


def _transmisibilidad(fn, fe, zeta):
    """Amplitud de la masa sobre una base que vibra, resuelta como sistema lineal en (seno, coseno)."""
    wn, w = 2 * PI * fn, 2 * PI * fe
    k, c = wn * wn, 2 * zeta * wn
    A = np.array([[k - w * w, -c * w], [c * w, k - w * w]])
    a, b = np.linalg.solve(A, np.array([k, c * w]))
    return float(math.hypot(a, b))


@segundo("aislamiento_vibraciones_transmisibilidad", "respuesta de la masa a la vibración de la base", 1e-9)
def aislamiento(e, v):
    T = _transmisibilidad(float(e["frecuencia_natural_Hz"]), float(e["frecuencia_excitacion_Hz"]),
                          float(e["amortiguamiento_relativo"]))
    return {"transmisibilidad": T, "ganancia_dB": 20 * math.log10(T)}


@segundo("transmisibilidad_vibracion", "respuesta de la masa a la vibración de la base", 1e-9)
def transmisibilidad(e, v):
    return {"transmisibilidad": _transmisibilidad(float(e["f_natural_Hz"]), float(e["f_excitacion_Hz"]),
                                                  float(e["zeta"]))}


@segundo("estadistica_experimental", "biblioteca estadística estándar", 1e-9)
def estadistica(e, v):
    x = [float(a) for a in e["muestras"]]
    s = statistics.stdev(x)
    return {"media_muestral": statistics.fmean(x), "desviacion_estandar_s": s,
            "error_estandar_media": s / math.sqrt(len(x))}


@segundo("regresion_experimental", "mínimos cuadrados matriciales", 1e-8)
def regresion(e, v):
    x, y = np.array(e["x_datos"], float), np.array(e["y_datos"], float)
    A = np.vstack([x, np.ones_like(x)]).T
    coef = np.linalg.lstsq(A, y, rcond=None)[0]
    res = y - A @ coef
    cov = np.linalg.inv(A.T @ A) * float(res @ res) / (len(x) - 2)
    return {"pendiente": float(coef[0]), "intercepto": float(coef[1]),
            "error_estandar_pendiente": math.sqrt(cov[0, 0]), "error_estandar_intercepto": math.sqrt(cov[1, 1]),
            "r_cuadrado": float(np.corrcoef(x, y)[0, 1] ** 2),
            "prediccion_en_x": float(coef[0] * float(e["x_evaluacion"]) + coef[1])}


@segundo("integrador_edo_convergencia", "solución por el autovalor imaginario del oscilador", 1e-9)
def integrador(e, v):
    if e["modo"] != "oscilador_armonico":
        return {}
    w, x0, v0, t = (float(e[c]) for c in ("omega0_rad_s", "x0", "v0", "t_final_s"))
    return {"x_final_exacto": (complex(x0, -v0 / w) * cmath.exp(1j * w * t)).real}


def _laplaciano(n, dx, izquierda, derecha):
    """Segunda derivada en los n nodos interiores y el término que aportan los bordes."""
    A = (np.diag([-2.0] * n) + np.diag([1.0] * (n - 1), 1) + np.diag([1.0] * (n - 1), -1)) / dx ** 2
    b = np.zeros(n)
    b[0] += izquierda / dx ** 2
    b[-1] += derecha / dx ** 2
    return A, b


@segundo("simulacion_calor_1d_explicita", "solución exacta en el tiempo por autovectores de la malla", 2e-3)
def calor_1d(e, v):
    D, L, Ti, Ta, Tb, t = (float(e[c]) for c in ("difusividad_m2_s", "longitud_m", "T_inicial_K",
                                                "T_izquierda_K", "T_derecha_K", "t_final_s"))
    n = int(e["n_puntos"])
    if not 5 <= n <= 201 or n % 2 == 0:
        return {}
    A, b = _laplaciano(n - 2, L / (n - 1), Ta, Tb)
    estacionaria = np.linalg.solve(A, -b)
    lam, Q = np.linalg.eigh(A)
    T = estacionaria + Q @ (np.exp(D * lam * t) * (Q.T @ (np.full(n - 2, Ti) - estacionaria)))
    return {"T_centro_K": float(T[(n - 3) // 2])}


@segundo("simulacion_calor_2d_explicita", "solución exacta en el tiempo por autovectores de la malla", 2e-3)
def calor_2d(e, v):
    D, Lx, Ly, Ti, t = (float(e[c]) for c in ("difusividad_m2_s", "longitud_x_m", "longitud_y_m",
                                             "T_inicial_K", "t_final_s"))
    iz, de, ar, ab = (float(e[f"T_borde_{c}_K"]) for c in ("izquierda", "derecha", "arriba", "abajo"))
    nx, ny = int(e["n_puntos_x"]), int(e["n_puntos_y"])
    if not (5 <= nx <= 31 and 5 <= ny <= 31 and nx % 2 and ny % 2):
        return {}
    Ax, bx = _laplaciano(nx - 2, Lx / (nx - 1), iz, de)
    Ay, by = _laplaciano(ny - 2, Ly / (ny - 1), ab, ar)
    lx, Qx = np.linalg.eigh(Ax)
    ly, Qy = np.linalg.eigh(Ay)
    fuente = bx[:, None] * np.ones(ny - 2) + np.ones(nx - 2)[:, None] * by
    g = Qx.T @ fuente @ Qy
    suma = lx[:, None] + ly[None, :]
    estacionaria = -g / suma
    inicial = Qx.T @ np.full((nx - 2, ny - 2), Ti) @ Qy
    T = Qx @ (estacionaria + np.exp(D * suma * t) * (inicial - estacionaria)) @ Qy.T
    return {"T_centro_K": float(T[(nx - 3) // 2, (ny - 3) // 2])}


@segundo("centro_de_masas_discreto", "composición sucesiva de dos cuerpos")
def cm_discreto(e, v):
    M, r = 0.0, [0.0, 0.0, 0.0]
    u = [0.0, 0.0, 0.0]
    for p in e["particulas"]:
        m = float(p["m"])
        M += m
        pos = [float(c) for c in p["r"]] + [0.0] * (3 - len(p["r"]))
        vel = [float(c) for c in p["v"]] + [0.0] * (3 - len(p["v"]))
        r = [a + m / M * (b - a) for a, b in zip(r, pos)]
        u = [a + m / M * (b - a) for a, b in zip(u, vel)]
    return {"masa_total_MCM": M, "r_CM": r, "v_CM": u, "P_CM": [M * a for a in u]}


@segundo("masa_reducida_y_dos_cuerpos", "modo relativo de las dos masas por autovalores", 1e-8)
def dos_cuerpos(e, v):
    if e["modo"] != "resorte_acoplado":
        return {}
    m1, m2, k, d = (float(e[c]) for c in ("m1", "m2", "k", "delta"))
    lam = np.linalg.eigvals(np.array([[k / m1, -k / m1], [-k / m2, k / m2]]))
    w = math.sqrt(max(lam.real))
    v1 = w * abs(d) * m2 / (m1 + m2)
    v2 = v1 * m1 / m2
    return {"frecuencia_angular_omega": w, "v1_maxima": v1, "v2_maxima": v2,
            "energia_mecanica_total": 0.5 * m1 * v1 ** 2 + 0.5 * m2 * v2 ** 2}

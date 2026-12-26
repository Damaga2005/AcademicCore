# SPDX-License-Identifier: MIT
"""La solución de cada ejercicio de Física escrita a mano: ``(tema, nivel, nº) → fórmula con los datos en el SI``.

No usa nada del motor ni de sus unidades: sirve para contrastarlo.
"""

from __future__ import annotations

from math import asin, atan, cos, exp, hypot, log, log10, pi, sin, sqrt, tan

c, h, e, kB, eps0, mu0, R, u = 2.99792458e8, 6.62607015e-34, 1.602176634e-19, 1.380649e-23, 8.8541878128e-12, 1.25663706212e-6, 8.314462618, 1.66053906660e-27
K = 1 / (4 * pi * 8.8541878128e-12)

#: unidad → cuánto vale en el SI (los ángulos, en radianes)
SI = {
    "": 1, "m": 1, "cm": 1e-2, "mm": 1e-3, "µm": 1e-6, "nm": 1e-9, "km": 1e3, "m²": 1, "cm²": 1e-4, "mm²": 1e-6, "L": 1e-3, "s": 1, "ms": 1e-3, "min": 60, "h": 3600,
    "m/s": 1, "km/h": 1 / 3.6, "km/s": 1e3, "m/s²": 1, "rad/s": 1, "rad/s²": 1, "rpm": 2 * pi / 60, "°": pi / 180, "rad": 1, "″": pi / 648000, "kg": 1, "g": 1e-3, "t": 1e3, "u": 1.66053906660e-27, "kg/s": 1,
    "N": 1, "N/m": 1, "mN/m": 1e-3, "g/m": 1e-3, "kg·m²": 1, "kg/m³": 1, "Pa": 1, "kPa": 1e3, "GPa": 1e9, "J": 1, "µJ": 1e-6, "nJ": 1e-9, "eV": 1.602176634e-19, "MeV": 1.602176634e-13, "MeV/nucleón": 1.602176634e-13,
    "W": 1, "W/m²": 1, "W/(m·K)": 1, "J/(kg·K)": 1, "kJ/kg": 1e3, "mol": 1, "K": 1, "K⁻¹": 1, "Hz": 1, "MHz": 1e6, "dB": 1, "%": 1e-2, "N·m²/kg²": 1,
    "C": 1, "nC": 1e-9, "µC": 1e-6, "nC/m": 1e-9, "nC/m²": 1e-9, "V": 1, "kV": 1e3, "V/m": 1, "N/C": 1, "mV/m": 1e-3, "MV/m": 1e6, "F": 1, "pF": 1e-12, "µF": 1e-6, "Ω": 1, "kΩ": 1e3, "Ω·m": 1, "MS/m": 1e6,
    "A": 1, "µA": 1e-6, "T": 1, "mT": 1e-3, "T/s": 1, "H": 1, "mH": 1e-3, "líneas/mm": 1e3, "líneas": 1, "pm": 1e-12,
}


def si(value: float, unit: str) -> float:
    return value + 273.15 if unit == "°C" else value * SI[unit]


def _slab(m1, v1, m2, v2, k):
    return abs(v1 - v2) * sqrt(m1 * m2 / (m1 + m2) / k)


def _series(*cs):
    return 1 / sum(1 / x for x in cs)


def _image(s, f):
    return 1 / (1 / f - 1 / s)


def _gyro(m, q, V, B):
    return 2 * sqrt(2 * m * V / q) / B


def _bernoulli(d1, rho, v, p, d2):
    return p + rho * (v**2 - (v * (d1 / d2) ** 2) ** 2) / 2


KNOWN = {
    ("cinematica", "facil"): (lambda v, t: v * t, lambda v0, a, t: v0 + a * t, lambda R, w: w * R),
    ("cinematica", "media"): (lambda h, g: sqrt(2 * h / g), lambda v0, a: v0**2 / 2 / a, lambda w0, al, t: w0 * t + al * t**2 / 2, lambda v0, y0, g: y0 + v0**2 / 2 / g),
    ("cinematica", "dificil"): (
        lambda v0, th, y0, g: v0 * cos(th) * (v0 * sin(th) + sqrt((v0 * sin(th)) ** 2 + 2 * g * y0)) / g,
        lambda vb, d, vr: d / sqrt(vb**2 - vr**2), lambda R, al, t: hypot(al * R, (al * t) ** 2 * R)),
    ("dinamica", "facil"): (lambda m, v, t: m * v / t, lambda m, th, g: m * g * cos(th)),
    ("dinamica", "media"): (lambda m, th, mu, g: g * (sin(th) - mu * cos(th)), lambda R, th, g: sqrt(R * g * tan(th)), lambda m, v0, b, t: v0 * exp(-b * t / m)),
    ("dinamica", "dificil"): (lambda R, th, mu, g: sqrt(R * g * (tan(th) + mu) / (1 - mu * tan(th))), lambda M, m1, m2, g: abs(m1 - m2) * g / (m1 + m2 + M / 2)),
    ("energia", "facil"): (lambda R, g: sqrt(2 * g * R), lambda Fx, Fy, d: Fx * d),
    ("energia", "media"): (lambda m, R, th, g: m * g * (3 - 2 * cos(th)), lambda R, g: sqrt(5 * g * R)),
    ("energia", "dificil"): (lambda R, g: sqrt(2 * g * R / 3), _slab),
    ("choques", "facil"): (lambda m1, v1, m2: m1 * v1 / (m1 + m2), lambda m1, v1, m2: m1 * v1 / (m1 + m2)),
    ("choques", "media"): (lambda m1, v1, m2: (m1 - m2) / (m1 + m2) * v1, lambda m1, m2, k: 2 * pi * sqrt(m1 * m2 / (m1 + m2) / k)),
    ("choques", "dificil"): (lambda m1, v1, m2, v2, e: (m1 * v1 + m2 * v2 + m1 * e * (v1 - v2)) / (m1 + m2), lambda m1, v1, m2: -m1 * m2 / (m1 + m2) * v1**2 / 2),
    ("rotacion", "facil"): (lambda M, R: M * R**2 / 2, lambda M, I, d: I + M * d**2),
    ("rotacion", "media"): (lambda h, g: sqrt(10 * g * h / 7), lambda w, R1, R2: w * (R1 / R2) ** 2),
    ("rotacion", "dificil"): (lambda M, th, g: M * g * sin(th) / 3, lambda v0, mu, g: 2 * v0 / (7 * mu * g), lambda M, R, n, F, mu: M * R * n / (2 * mu * F)),
    ("ondas", "facil"): (lambda L, g: 2 * pi * sqrt(L / g), lambda m, k: 2 * pi * sqrt(m / k), lambda f, l: f * l),
    ("ondas", "media"): (lambda mu, T, f: sqrt(T / mu) / f, lambda m, k, A: A * sqrt(k / m), lambda f, vs, v: f * v / (v - vs), lambda L, v: v / 4 / L),
    ("ondas", "dificil"): (lambda m, k, b: 2 * pi / sqrt(k / m - (b / 2 / m) ** 2), lambda m, k, b, F, w: F / hypot(k - m * w**2, b * w), lambda P, r: 10 * log10(P / (4 * pi * r**2) / 1e-12)),
    ("calor", "facil"): (lambda S, e, k, dT: k * S * dT / e, lambda V, p, T: p * V / R / T),
    ("calor", "media"): (lambda mA, TA, mB, TB, c: (mA * TA + mB * TB) / (mA + mB), lambda TH, TC: 1 - TC / TH, lambda p, V1, V2: p * (V2 - V1)),
    ("calor", "dificil"): (lambda n, p, V1, V2: p * V1 / n / R * (V1 / V2) ** 0.4, lambda n, p, V1, V2: p * V1 * log(V2 / V1), lambda m, T1, T2, cl, L, cv: m * (cl * (373.15 - T1) + L + cv * (T2 - 373.15))),
    ("gravitacion", "facil"): (lambda h, rho, g: rho * g * h, lambda r, ga: 2 * ga / r),
    ("gravitacion", "media"): (lambda h, G, M, R: sqrt(G * M / (R + h)), lambda d1, v, d2: v * (d1 / d2) ** 2, lambda L, A, F, E: F * L / A / E),
    ("gravitacion", "dificil"): (lambda G, M, R, T: (G * M * T**2 / 4 / pi**2) ** (1 / 3) - R, _bernoulli, lambda b, L, h, rho, g: h + L**2 / 12 / h),
    ("electrostatica", "facil"): (lambda q, r: K * q / r**2, lambda s: s / 2 / eps0),
    ("electrostatica", "media"): (lambda R, Q, z: K * Q * z / (z**2 + R**2) ** 1.5, lambda R, E: E * R**2 / K, lambda l, r: 2 * K * l / r),
    ("electrostatica", "dificil"): (lambda R, Q, r: K * Q * r / R**3, lambda R1, R2, Q: Q * R2 / (R1 + R2), lambda R, Q, z: 2 * K * Q / R**2 * (1 - z / hypot(z, R))),
    ("condensadores", "facil"): (lambda A, d: eps0 * A / d, _series),
    ("condensadores", "media"): (lambda C, V, k: V / k, lambda C1, C2, V: _series(C1, C2) * V**2 / 2, lambda L, a, b: 2 * pi * eps0 * L / log(b / a)),
    ("condensadores", "dificil"): (lambda A, d0, V, d1: eps0 * A / d0 * V**2 / 2 * (d1 / d0 - 1), lambda C1, Q1, C2, Q2: Q1**2 / 2 / C1 + Q2**2 / 2 / C2 - (Q1 + Q2) ** 2 / 2 / (C1 + C2), lambda A, d1, e1, d2, e2: eps0 * A / (d1 / e1 + d2 / e2)),
    ("corriente", "facil"): (lambda R1, R2, V: V * R2 / (R1 + R2), _series),
    ("corriente", "media"): (lambda E, r, R: E * R / (R + r), lambda L, A, rho, T0, al, T: rho * L / A * (1 + al * (T - T0)), lambda C, V, R, t: V * exp(-t / R / C)),
    ("corriente", "dificil"): (lambda E, C, R, t: E / R * exp(-t / R / C), lambda Rg, I, V: V / I - Rg, lambda E, r: E**2 / 4 / r),
    ("magnetismo", "facil"): (lambda I, r: mu0 * I / 2 / pi / r, lambda L, I, B, th: B * I * L * sin(th)),
    ("magnetismo", "media"): (lambda m, q, v, B: m * v / q / B, lambda L, R, N, I: mu0 * N * I / L, lambda L, d, I1, I2: mu0 * I1 * I2 * L / 2 / pi / d),
    ("magnetismo", "dificil"): (lambda q, m1, m2, V, B: abs(_gyro(m2, q, V, B) - _gyro(m1, q, V, B)), lambda R, I, r: mu0 * I * r / 2 / pi / R**2, lambda R, B, m, q: (q * B * R) ** 2 / 2 / m),
    ("induccion", "facil"): (lambda l, v, B: B * l * v, lambda L, I: L * I**2 / 2),
    ("induccion", "media"): (lambda N, A, f, B: N * B * A * 2 * pi * f, lambda N, l, A: mu0 * N**2 * A / l, lambda R, dB, r: r * dB / 2),
    ("induccion", "dificil"): (lambda E, L, R, t: E / R * (1 - exp(-R * t / L)), lambda l, v, R, B: (B * l) ** 2 * v / R, lambda N, A, R, B: 2 * N * B * A / R),
    ("ondas_em", "facil"): (lambda E: E / c, lambda f: c / f),
    ("ondas_em", "media"): (lambda I: sqrt(2 * I / c / eps0), lambda n1, n2: ((n1 - n2) / (n1 + n2)) ** 2, lambda P: 2 * P / c),
    ("ondas_em", "dificil"): (lambda f, s: 1 / sqrt(pi * f * mu0 * s), lambda R, I, r: mu0 * I * r / 2 / pi / R**2, lambda a, f, E: 2 * pi * f * E / c * pi * a**2),
    ("optica", "facil"): (lambda n, i: asin(sin(i) / n), lambda F, f: -F / f),
    ("optica", "media"): (_image, lambda n: asin(1 / n), lambda s, R: -_image(s, R / 2) / s),
    ("optica", "dificil"): (lambda A, n: 2 * asin(n * sin(A / 2)) - A, lambda fo, fe, L, d: -L / fo * (1 + d / fe), lambda R, n, s: n / ((n - 1) / R - 1 / s)),
    ("optica_ondulatoria", "facil"): (lambda l, d, D: l * D / d, lambda n: atan(n)),
    ("optica_ondulatoria", "media"): (lambda N, l, m: asin(m * l * N), lambda a, l, D: 2 * D * tan(asin(l / a)), lambda I, th: I / 2 * cos(th) ** 2),
    ("optica_ondulatoria", "dificil"): (lambda D, l: 1.22 * l / D, lambda ns, n, l: l / 4 / n, lambda N, G, l, m: l / m / N),
    ("moderna", "facil"): (lambda T: 2.897771955e-3 / T, lambda l: h * c / l, lambda b, t: t / sqrt(1 - b**2)),
    ("moderna", "media"): (lambda W, l: h * c / l - W, lambda n2, n1: 1 / (1.0973731568e7 * (1 / n1**2 - 1 / n2**2)), lambda T, t: 0.5 ** (t / T)),
    ("moderna", "dificil"): (
        lambda Z, A, m: (Z * 1.007276466621 * u + (A - Z) * 1.00866491595 * u - m) * c**2 / A, lambda th: h / 9.1093837015e-31 / c * (1 - cos(th)),
        lambda m, b: (1 / sqrt(1 - b**2) - 1) * m * c**2, lambda m, a, n: (n * h / a) ** 2 / 8 / m),
}

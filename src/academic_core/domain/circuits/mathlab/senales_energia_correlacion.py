# SPDX-License-Identifier: MIT
"""Energia, potencia y correlacion, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_energia_correlacion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: periodo_comun, ck_base, energia, clasificar, potencia_sinusoide, energia_eco, correlacion_rect, correlacion_exp, densidad_desde_tf, retardo_por_pico.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab.senales_base import _Q, _error, _fmt_q, _no
from academic_core.domain.circuits.mathlab.senales_biblioteca import (
    Segmento,
    _eval_senal,
    _ruptura_principal,
    exp_causal,
    rect,
    tf_exp,
    tf_rect,
    tf_tri,
    tri,
)
from academic_core.domain.circuits.mathlab.trace import Trace


def periodo_comun(T1, T2) -> Fraction:
    """Periodo de la suma de dos periódicas: mcm de T1 y T2 racionales.

    Con T1 = p1/q1 y T2 = p2/q2 reducidas: mcm = mcm(p1,p2)/mcd(q1,q2).
    """
    from math import gcd
    a, b = _Q(T1), _Q(T2)
    if a <= 0 or b <= 0:
        raise _error("BAD_INPUT", "periodos no positivos")
    num = abs(a.numerator * b.numerator) // gcd(abs(a.numerator), abs(b.numerator))
    den = gcd(a.denominator, b.denominator)
    return Fraction(num, den)


def ck_base(base: list[dict], T0, K: int = 5,
            trace: Trace | None = None) -> dict:
    """c_k = (1/T0)·X_b(k/T0) por el método de la señal base (§4.15, fila 4).

    ``base``: pulsos de un periodo como en :func:`biblioteca` (con t0 dentro
    del periodo). Devuelve k, c_k (complejos), potencia y armónicos nulos.
    """
    trace = trace if trace is not None else Trace()
    T0 = _Q(T0)
    if not T0 > 0:
        raise _error("BAD_INPUT", "periodo no positivo")
    if not base:
        raise _error("BAD_INPUT", "señal base vacía")
    trace.metodo("sen.periodica",
                 "c_k = (1/T0)·X_b(k/T0): TF del pulso base en vez de la "
                 "integral de periodo",
                 why="cuando los pulsos son básicos (Π, Λ, exponencial), su TF "
                     "es cerrada y el método de la señal base evita integrar "
                     "el periodo (§4.15, fila 4)")
    trace.hipotesis("sen.periodica_base", "pulsos sin solape entre periodos",
                    "cumple (se comprueba por los extremos)")
    for p in base:
        t0, T = _Q(p.get("t0", 0)), _Q(p.get("T", 1))
        if abs(float(t0)) + float(T) / (2 if p.get("tipo") == "rect" else 1) > float(T0) / 2 + 1e-9 \
                and p.get("tipo") in ("rect", "tri"):
            trace.aviso("sen.periodica_solape",
                        f"el pulso en t0 = {_fmt_q(t0)} puede solaparse entre periodos")
    f0 = 1 / float(T0)
    cks = {}
    for k in range(-K, K + 1):
        f = k * f0
        Xb = 0j
        for p in base:
            tipo = p.get("tipo", "rect")
            A, t0, T = p.get("A", 1), p.get("t0", 0), p.get("T", 1)
            if tipo == "rect":
                Xb += tf_rect(f, A, t0, T)
            elif tipo == "tri":
                Xb += tf_tri(f, A, t0, T)
            elif tipo == "exp":
                Xb += tf_exp(f, A, t0, T)
            else:
                raise _error("BAD_INPUT", f"pulso base desconocido: {tipo}")
        cks[k] = Xb / float(T0)
    P = sum(abs(c) ** 2 for c in cks.values())
    nulos = [k for k, c in cks.items() if abs(c) < 1e-9 * max(1.0, abs(cks.get(0, 1.0)))]
    # segundo camino: Parseval P = (1/T0)∫|x|² por cuadratura fina
    segs: list[Segmento] = []
    for p in base:
        tipo = p.get("tipo", "rect")
        A, t0, T = _Q(p.get("A", 1)), _Q(p.get("t0", 0)), _Q(p.get("T", 1))
        if tipo == "rect":
            segs.append(rect(t0 - T / 2, t0 + T / 2, A))
        elif tipo == "tri":
            segs.extend(tri(t0, T, A))
        else:
            segs.append(exp_causal(t0, T, A))
    n = 4000
    h = float(T0) / n
    t_ini = -float(T0) / 2
    pot_t = sum(_eval_senal(segs, t_ini + (i + 0.5) * h) ** 2 for i in range(n)) * h / float(T0)
    # la suma truncada a ±K subestima: se compara con tolerancia de cola
    if P > pot_t * (1 + 1e-6) + 1e-9:
        raise _error("DISCREPANT", f"Parseval: Σ|c_k|² = {P:.6g} > P_tiempo = {pot_t:.6g}")
    trace.verificacion("sen.periodica_parseval",
                       f"P = Σ|c_k|² = {P:.6g} ≤ P_tiempo = {pot_t:.6g} (cola fuera de ±{K})")
    return {"ck": cks, "potencia": P, "potencia_tiempo": pot_t, "nulos": nulos, "T0": T0}


# ---------------------------------------------------------------------------
# energía, potencia y Parseval (§4.15, fila 5)
# ---------------------------------------------------------------------------

def energia(senal: list[Segmento], trace: Trace | None = None) -> dict:
    """E = ∫|x|² por tramos, con Plancherel como segundo camino."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.energia", "E = ∫|x|² tramo a tramo (fórmulas de la biblioteca)",
                 why="la energía de pulsos es cerrada; la TF da el segundo "
                     "camino por Plancherel E = ∫|X|² (§4.15, fila 5)")
    E = Fraction(0)
    for s in senal:
        if s.r is not None and s.r != 0:
            if not s.r < 0:
                raise _no("energía de cola no integrable")
            T = -Fraction(1, 1) / s.r
            E += s.c0 * s.c0 * T / 2
        elif s.c1 == 0:
            E += s.c0 * s.c0 * (s.b - s.a)
        else:
            E += _energia_lineal_exacta(s)
    # segundo camino: cuadratura fina
    pts = _ruptura_principal([s for s in senal if s.b is not None])
    if pts:
        lo, hi = float(min(pts)), float(max(pts))
        if any(s.b is None for s in senal):
            hi = lo + 20
        n = 3000
        h = (hi - lo) / n
        num = sum(_eval_senal(senal, lo + (k + 0.5) * h) ** 2 for k in range(n)) * h
        if abs(num - float(E)) > 1e-4 * max(1.0, abs(float(E))):
            raise _error("DISCREPANT", f"E = {float(E):.6g} frente a {num:.6g}")
        trace.verificacion("sen.energia_cuadratura", f"E = {_fmt_q(E)}")
    return {"energia": E}


def _energia_lineal_exacta(s: Segmento) -> Fraction:
    """∫(c0+c1·t)² exacta en [a, b]."""
    a, b = s.a, s.b
    return (s.c0 * s.c0 * (b - a) + s.c0 * s.c1 * (b * b - a * a)
            + s.c1 * s.c1 * (b * b * b - a * a * a) / 3)


def _cuad_cuadrado(s: Segmento) -> Fraction:
    return _energia_lineal_exacta(s)


def clasificar(senal: list[Segmento], T0=None) -> str:
    """Energía finita, potencia finita o ninguna (§4.15, fila 5)."""
    egang = energia(senal)["energia"]
    ifegang = float(egang) < 1e18
    if any(s.b is None for s in senal):
        return "energia_finita" if ifegang else "ninguna"
    if T0 is not None:
        return "potencia_finita"
    return "energia_finita" if ifegang else "ninguna"


def potencia_sinusoide(A, trace: Trace | None = None) -> Fraction:
    """P = A²/2 de una sinusoide de amplitud A."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.potencia_sinusoide", "P = (1/T)∫A²cos²(ωt)dt = A²/2",
                 why="la media de cos² en un periodo es ½")
    A = _Q(A)
    P = A * A / 2
    # segundo camino: la media de A²cos² en un periodo por cuadratura (16 puntos
    # equiespaciados integran cos² exactamente)
    media = sum(float(A) ** 2 * math.cos(2 * math.pi * k / 16) ** 2 for k in range(16)) / 16
    if abs(media - float(P)) > 1e-12 * max(1.0, float(P)):
        raise _error("DISCREPANT", "la media de A²cos² no es A²/2")
    trace.verificacion("sen.potencia_media", f"P = A²/2 = {P}")
    return P


def energia_eco(E_x, a, trace: Trace | None = None) -> Fraction:
    """E_y = E_x·(1+a²) para y = x + a·x(t−T) sin solape (§4.15, fila 5)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.energia_eco", "E_y = ∫(x + a·x_T)² = E_x + a²E_x + 2a·r_x(T)",
                 why="desarrollar el cuadrado: el término cruzado es la autocorrelación "
                     "en el retardo")
    trace.hipotesis("sen.eco_sin_solape", "x y su copia retardada no se solapan: r_x(T) = 0",
                    "supuesto (con solape hay que sumar 2a·r_x(T))")
    Ex, a = _Q(E_x), _Q(a)
    if Ex < 0:
        raise _error("BAD_INPUT", "E_x ≥ 0")
    E = Ex * (1 + a ** 2)
    trace.verificacion("sen.energia_eco_ok",
                       f"E_y = E_x·(1 + a²) = {E}, válido solo bajo la hipótesis de no solape")
    return E


# ---------------------------------------------------------------------------
# correlación y densidad espectral (§4.15, fila 6)
# ---------------------------------------------------------------------------

def correlacion_rect(A, T, taus: list[float] | None = None) -> dict:
    """r(τ) = A²·(T − |τ|) para |τ| < T (Π de ancho T)."""
    A, T = _Q(A), _Q(T)
    if taus is None:
        taus = [-float(T), -float(T) / 2, 0.0, float(T) / 2, float(T)]
    r = {}
    for tau in taus:
        t = float(tau)
        r[tau] = float(A * A) * max(0.0, float(T) - abs(t))
    E = float(A * A * T)
    if abs(r[0.0] - E) > 1e-9:
        raise _error("DISCREPANT", "r(0) ≠ E")
    for tau, v in r.items():
        if v > r[0.0] * (1 + 1e-9):
            raise _error("DISCREPANT", f"|r({tau})| > r(0) (Schwarz)")
    return {"r": r, "E": E}


def correlacion_exp(A, T, taus: list[float] | None = None) -> dict:
    """r(τ) = (A²T/2)·e^{−|τ|/T} (exponencial causal)."""
    A, T = _Q(A), _Q(T)
    if taus is None:
        taus = [0.0, float(T) / 2, float(T), 2 * float(T)]
    r = {t: float(A * A * T) / 2 * math.exp(-abs(float(t)) / float(T)) for t in taus}
    return {"r": r, "E": float(A * A * T) / 2}


def densidad_desde_tf(Xs: list[complex], trace: Trace | None = None) -> list[float]:
    """S_x = |X|² punto a punto (Wiener-Khinchin, §4.15 fila 6)."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.densidad", "S_x(f) = |X(f)|² punto a punto",
                 why="la densidad de energía es el módulo al cuadrado de la TF: "
                     "Wiener-Khinchin determinista")
    S = [abs(X) ** 2 for X in Xs]
    if any(abs(s - (X * X.conjugate()).real) > 1e-12 * max(1.0, s) for s, X in zip(S, Xs)):
        raise _error("DISCREPANT", "|X|² ≠ X·X*")
    trace.verificacion("sen.densidad_ok", "S = X·X* ≥ 0 en cada punto")
    return S


def retardo_por_pico(r_xy: dict[float, float]) -> float:
    """Retardo τ del pico de r_yx (atenuación + retardo)."""
    return max(r_xy, key=lambda t: r_xy[t])

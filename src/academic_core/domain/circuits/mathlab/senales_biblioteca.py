# SPDX-License-Identifier: MIT
"""Biblioteca de senales y transformadas elementales, en el bloque escindido de ``senales.py``.

Spec: MATH_LAB ML-14 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``senales_biblioteca.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Segmento, rect, tri, exp_causal, integral_rect, energia_rect, integral_tri, energia_tri, integral_exp, energia_exp, tf_rect, tf_tri, tf_exp, biblioteca.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab.senales_base import (
    _Q,
    INF,
    _error,
    _fmt_q,
    sinc,
)
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass
class Segmento:
    a: Fraction | None  # None = −∞
    b: Fraction | None  # None = +∞
    c0: Fraction = Fraction(0)
    c1: Fraction = Fraction(0)
    r: Fraction | None = None  # tasa exponencial (None o 0 = polinomio)
    origen: Fraction | None = None  # las exponenciales causales miden t − origen

    def eval(self, t: float) -> float:
        if self.r is not None and self.r != 0:
            t0 = float(self.origen) if self.origen is not None else 0.0
            v = float(self.c0) + float(self.c1) * (t - t0)
            return v * math.exp(float(self.r) * (t - t0))
        return float(self.c0) + float(self.c1) * t

    def contiene(self, t: Fraction) -> bool:
        if self.a is not None and t < self.a:
            return False
        if self.b is not None and t >= self.b:
            return False
        return True

    def texto(self) -> str:
        base = ""
        if self.c1 == 0:
            base = _fmt_q(self.c0)
        elif self.c0 == 0:
            base = f"{_fmt_q(self.c1)}·t"
        else:
            s = "+" if self.c1 > 0 else "−"
            base = f"{_fmt_q(self.c0)} {s} {_fmt_q(abs(self.c1))}·t"
        if self.r is not None and self.r != 0:
            if self.origen is not None:
                return f"({base})·e^({_fmt_q(self.r)}·(t−{_fmt_q(self.origen)}))"
            return f"({base})·e^({_fmt_q(self.r)}·t)"
        return base


def rect(a, b, A=1) -> Segmento:
    """Pulso rectangular Π: altura A en [a, b)."""
    A, a, b = _Q(A), _Q(a), _Q(b)
    if not b > a:
        raise _error("BAD_INPUT", f"rect: se necesita a < b (a = {a}, b = {b})")
    return Segmento(a, b, A, Fraction(0), None)


def tri(t0, T, A=1) -> list[Segmento]:
    """Pulso triangular Λ: pico A en t0, soporte [t0−T, t0+T] (ancho 2T)."""
    A, t0, T = _Q(A), _Q(t0), _Q(T)
    if not T > 0:
        raise _error("BAD_INPUT", f"tri: se necesita T > 0 (T = {T})")
    # subida: A·(t − (t0−T))/T ; bajada: A·((t0+T) − t)/T
    return [Segmento(t0 - T, t0, -A * (t0 - T) / T, A / T, None),
            Segmento(t0, t0 + T, A * (t0 + T) / T, -A / T, None)]


def exp_causal(t0, T, A=1) -> Segmento:
    """Exponencial causal A·e^{−(t−t0)/T}·u(t−t0), T > 0."""
    A, t0, T = _Q(A), _Q(t0), _Q(T)
    if not T > 0:
        raise _error("BAD_INPUT", f"exp: se necesita T > 0 (T = {T})")
    return Segmento(t0, INF, A, Fraction(0), -Fraction(1, 1) / T, origen=t0)


def _eval_senal(segs: list[Segmento], t: float) -> float:
    return sum(s.eval(t) for s in segs
               if (s.a is None or t >= float(s.a) - 1e-12)
               and (s.b is None or t < float(s.b) - 1e-12))


def _soporte(segs: list[Segmento]) -> tuple[Fraction | None, Fraction | None]:
    a = min((s.a for s in segs if s.a is not None), default=None)
    b = max((s.b for s in segs if s.b is not None), default=None)
    if any(s.b is None for s in segs):
        b = None
    return a, b


def _ruptura_principal(segs: list[Segmento]) -> list[Fraction]:
    pts = set()
    for s in segs:
        if s.a is not None:
            pts.add(s.a)
        if s.b is not None:
            pts.add(s.b)
    return sorted(pts)


# ---------------------------------------------------------------------------
# biblioteca: integrales, energías y TF de cada pulso (§4.15, fila 1)
# ---------------------------------------------------------------------------

def integral_rect(A, T) -> Fraction:
    return _Q(A) * _Q(T)


def energia_rect(A, T) -> Fraction:
    A, T = _Q(A), _Q(T)
    return A * A * T


def integral_tri(A, T) -> Fraction:
    return _Q(A) * _Q(T)


def energia_tri(A, T) -> Fraction:
    A, T = _Q(A), _Q(T)
    return Fraction(2, 3) * A * A * T


def integral_exp(A, T) -> Fraction:
    return _Q(A) * _Q(T)


def energia_exp(A, T) -> Fraction:
    A, T = _Q(A), _Q(T)
    return A * A * T / 2


def tf_rect(f: float, A, t0, T) -> complex:
    """X(f) = A·T·sinc(f·T)·e^{−j2πf·t0} (pulso centrado en t0, ancho T)."""
    return complex(float(_Q(A)) * float(_Q(T)) * sinc(f * float(_Q(T))), 0.0) \
        * cmath.exp(-1j * 2 * math.pi * f * float(_Q(t0)))


def tf_tri(f: float, A, t0, T) -> complex:
    """X(f) = A·T·sinc²(f·T)·e^{−j2πf·t0} (Λ = Π ∗ Π normalizado)."""
    s = sinc(f * float(_Q(T)))
    return complex(float(_Q(A)) * float(_Q(T)) * s * s, 0.0) \
        * cmath.exp(-1j * 2 * math.pi * f * float(_Q(t0)))


def tf_exp(f: float, A, t0, T) -> complex:
    """X(f) = A·T/(1 + j2πfT)·e^{−j2πf·t0} (causal)."""
    A, T = float(_Q(A)), float(_Q(T))
    return (A * T / (1 + 1j * 2 * math.pi * f * T)) \
        * cmath.exp(-1j * 2 * math.pi * f * float(_Q(t0)))


def biblioteca(pulsos: list[dict], trace: Trace | None = None) -> dict:
    """Energía e integral de una suma de pulsos + su TF en f = 0.

    Cada pulso: {"tipo": "rect"|"tri"|"exp", "A", "t0", "T"} con T = ancho
    (rect), semi-ancho (tri) o constante de tiempo (exp).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.biblioteca",
                 "pulsos → integral y energía por fórmulas cerradas; TF por la tabla",
                 why="cada pulso básico tiene su integral, su energía y su TF "
                     "en forma cerrada (§4.15, fila 1); la tabla es el método "
                     "directo y la cuadratura fina el segundo camino")
    if not pulsos:
        raise _error("BAD_INPUT", "faltan los pulsos de la señal")
    E = Fraction(0)
    S = Fraction(0)
    for p in pulsos:
        tipo = p.get("tipo", "rect")
        A, t0, T = _Q(p.get("A", 1)), _Q(p.get("t0", 0)), _Q(p.get("T", 1))
        if not T > 0:
            raise _error("BAD_INPUT", f"pulso {tipo}: se necesita T > 0")
        trace.hipotesis(f"sen.pulso_{tipo}", f"T = {_fmt_q(T)} > 0",
                        "cumple" if T > 0 else "falla")
        if tipo == "rect":
            S += integral_rect(A, T)
            E += energia_rect(A, T)
        elif tipo == "tri":
            S += integral_tri(A, T)
            E += energia_tri(A, T)
        elif tipo == "exp":
            S += integral_exp(A, T)
            E += energia_exp(A, T)
        else:
            raise _error("BAD_INPUT", f"pulso desconocido: {tipo} (rect, tri, exp)")
        trace.regla("sen.biblioteca_pulso",
                    f"{tipo} A={_fmt_q(A)} t0={_fmt_q(t0)} T={_fmt_q(T)}: "
                    f"∫ = {_fmt_q(S)}, E parcial = {_fmt_q(E)}",
                    why="se suma pulso a pulso; los soportes disjuntos no se "
                        "exigen: la energía cruzada se avisa abajo")
    # segundo camino: cuadratura fina de la suma de pulsos
    segs: list[Segmento] = []
    for p in pulsos:
        tipo = p.get("tipo", "rect")
        A, t0, T = _Q(p.get("A", 1)), _Q(p.get("t0", 0)), _Q(p.get("T", 1))
        if tipo == "rect":
            segs.append(rect(t0 - T / 2, t0 + T / 2, A))
        elif tipo == "tri":
            segs.extend(tri(t0, T, A))
        else:
            segs.append(exp_causal(t0, T, A))
    # soportes: rect [t0 ± T/2], tri [t0 ± T], exp [t0, ∞)
    soportes = []
    for p in pulsos:
        tipo = p.get("tipo", "rect")
        t0, T = float(_Q(p.get("t0", 0))), float(_Q(p.get("T", 1)))
        soportes.append((t0 - T / 2, t0 + T / 2) if tipo == "rect" else
                        (t0 - T, t0 + T) if tipo == "tri" else (t0, math.inf))
    solapan = any(max(u[0], v[0]) < min(u[1], v[1])
                  for i, u in enumerate(soportes) for v in soportes[i + 1:])
    # cuadratura de Gauss-Legendre (5 nodos, solo interiores) entre puntos de
    # ruptura: exacta para x² de pulsos lineales y sin evaluar en los saltos
    cortes = set()
    for sg in segs:
        cortes.add(float(sg.a))
        if sg.b is not None:
            cortes.add(float(sg.b))
    for p, sop in zip(pulsos, soportes):
        if sop[1] == math.inf:
            T = float(_Q(p.get("T", 1)))
            cortes.update(sop[0] + k * T / 4 for k in range(1, 161))   # e^(−80) despreciable
    cortes = sorted(cortes)
    nodos = ((0.0, 128 / 225), (0.5384693101056831, 0.4786286704993665),
             (-0.5384693101056831, 0.4786286704993665),
             (0.9061798459386640, 0.2369268850561891),
             (-0.9061798459386640, 0.2369268850561891))
    num_E = num_S = 0.0
    for u, v in zip(cortes, cortes[1:]):
        c, r = (u + v) / 2, (v - u) / 2
        for x, w in nodos:
            val = _eval_senal(segs, c + r * x)
            num_E += w * r * val * val
            num_S += w * r * val
    if abs(num_S - float(S)) > 1e-7 * max(1.0, abs(float(S))):
        raise _error("DISCREPANT", f"∫x por tabla {float(S):.9g} ≠ cuadratura {num_S:.9g}")
    if solapan:
        # con solape la energía NO es la suma de energías: falta el término
        # cruzado 2∫xᵢxⱼ. Se da la de la cuadratura, que sí lo incluye.
        trace.aviso("sen.solape",
                    f"los pulsos se solapan: la suma de energías {float(E):.6g} "
                    f"omite la energía cruzada; E = ∫x² = {num_E:.9g} (cuadratura)")
        E = num_E
    elif abs(num_E - float(E)) > 1e-7 * max(1.0, abs(float(E))):
        raise _error("DISCREPANT", f"E por tabla {float(E):.9g} ≠ cuadratura {num_E:.9g}")
    trace.verificacion("sen.biblioteca_cuadratura",
                       f"E = {_fmt_q(E) if isinstance(E, Fraction) else f'{E:.9g}'}, "
                       f"∫ = {_fmt_q(S)}"
                       + (" (con solape: E por cuadratura)" if solapan
                          else ", tabla y cuadratura coinciden"))
    return {"integral": S, "energia": E, "solapan": solapan}

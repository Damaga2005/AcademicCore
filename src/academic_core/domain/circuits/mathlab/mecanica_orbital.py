# SPDX-License-Identifier: MIT
"""Kepler, orbitas y visibilidad, en el bloque escindido de ``fisica.py`` (§17).

Spec: MATH_LAB ML-22, §4.19 física auxiliar (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``fisica.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: kepler, orbita, visibilidad, orbita_elipse.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab.fisica_base import _coinciden, _error, _f
from academic_core.domain.circuits.mathlab.trace import Trace


def kepler(M, e, trace: Trace | None = None) -> dict:
    """M = E − e·senE con 0 ≤ e < 1: bisección + Newton, sustitución final."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.kepler", "barrido de signo + Newton (§4.7): monótona con "
                 "una sola raíz en [0, 2π]",
                 why="M(E) es estrictamente creciente si e < 1: la bisección "
                     "encierra y Newton remata")
    M, e = _f(M), _f(e)
    if not 0 <= e < 1:
        raise _error("BAD_INPUT", "órbita ligada: 0 ≤ e < 1")
    lo, hi = 0.0, 2 * math.pi
    Mm = M % (2 * math.pi)
    f = lambda E: E - e * math.sin(E) - Mm
    for _ in range(100):
        m = (lo + hi) / 2
        if f(lo) * f(m) <= 0:
            hi = m
        else:
            lo = m
    E = (lo + hi) / 2
    for _ in range(20):
        E -= f(E) / (1 - e * math.cos(E))
    if abs(E - e * math.sin(E) - Mm) > 1e-12:
        raise _error("DISCREPANT", "E no cumple Kepler al sustituir")
    if e == 0 and abs(E - Mm) > 1e-12:
        raise _error("DISCREPANT", "e = 0 no da el círculo")
    trace.verificacion("sen.kepler_sustitucion", f"E = {E:.10g} cumple M = E − e·senE")
    return {"E": E}


def orbita(a, M_central=5.972e24, m=1000.0, trace: Trace | None = None) -> dict:
    """Circular: v, T² ∝ a³ y energía −GMm/2a."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.orbita", "gravitación = centrípeta; T de la circunferencia",
                 why="la órbita circular sale de igualar fuerzas, sin integrar")
    a = _f(a)
    if not a > 0:
        raise _error("BAD_INPUT", "a > 0")
    GM = 6.67430e-11 * _f(M_central)
    v = math.sqrt(GM / a)
    T = 2 * math.pi * math.sqrt(a ** 3 / GM)
    E = -GM * _f(m) / (2 * a)
    # segundos caminos: E = ½mv² − GMm/a y la 3.ª ley T²/a³ = 4π²/GM
    _coinciden("energía orbital", E, 0.5 * _f(m) * v * v - GM * _f(m) / a)
    _coinciden("3.ª ley de Kepler", T * T / a ** 3, 4 * math.pi ** 2 / GM)
    trace.verificacion("sen.orbita_kepler3", f"T²/a³ = {T*T/a**3:.6g} = 4π²/GM")
    return {"v": v, "T": T, "E": E}


def visibilidad(R, h, trace: Trace | None = None) -> dict:
    """Visibilidad esférica: cosθ = R/(R+h) y fracción del casquete."""
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.visibilidad", "tangencia geométrica: el horizonte ve el "
                 "casquete con cosθ = R/(R+h)",
                 why="pura geometría esférica: el rayo tangente fija el ángulo")
    R, h = _f(R), _f(h)
    if not (R > 0 and h > 0):
        raise _error("BAD_INPUT", "R, h > 0")
    th = math.acos(R / (R + h))
    # segundo camino: el área del casquete 2πR²(1 − cosθ) entre la de la esfera
    _coinciden("fracción visible", h / (2 * (R + h)),
               2 * math.pi * R * R * (1 - math.cos(th)) / (4 * math.pi * R * R))
    trace.verificacion("sen.visibilidad_h0", "h → 0 da θ → 0 (horizonte nulo)")
    return {"theta": th, "fraccion": h / (2 * (R + h))}


def orbita_elipse(rp, ra, m, E=None, L=None, trace: Trace | None = None) -> dict:
    """Órbita newtoniana dada por sus ápsides: a, e, v, U, C con controles.

    Con L: C = L²/(m·a(1−e²)) y E = −C/2a se comprueba si se da E.
    Con E (sin L): C = −2aE y L = √(m·C·a(1−e²)).
    """
    trace = trace if trace is not None else Trace()
    trace.metodo("sen.orbita_elipse",
                 "a y e de los ápsides; C de L (o de E); v = L/mr; U = E − Ek",
                 why="la elipse dada fija la geometría y L (o E) fija la "
                     "dinámica: cada una comprueba a la otra (§4.19)")
    rp, ra, m = _f(rp), _f(ra), _f(m)
    if not (0 < rp < ra and m > 0):
        raise _error("BAD_INPUT", "0 < rp < ra y m > 0")
    a = (rp + ra) / 2
    e = (ra - rp) / (ra + rp)
    if L is not None:
        L = _f(L)
        C = L * L / (m * a * (1 - e * e))
        E_calc = -C / (2 * a)
        if E is not None and abs(_f(E) - E_calc) > 1e-9 * max(1.0, abs(E_calc)):
            raise _error("DISCREPANT", "E y L no son de la misma órbita")
        E = E_calc
    elif E is not None:
        E = _f(E)
        C = -2 * a * E
        if not C > 0:
            raise _error("BAD_INPUT", "ligada: E < 0")
        L = math.sqrt(m * C * a * (1 - e * e))
    else:
        raise _error("BAD_INPUT", "da E o L (una de las dos)")
    vp, va = L / (m * rp), L / (m * ra)
    Up, Ua = E - m * vp * vp / 2, E - m * va * va / 2
    # segundo camino: L constante en los ápsides ya es el control; además
    # U = −C/r en ambos (potencial newtoniano)
    if abs(Up + C / rp) > 1e-9 * max(1.0, abs(Up)) or \
            abs(Ua + C / ra) > 1e-9 * max(1.0, abs(Ua)):
        raise _error("DISCREPANT", "U no es −C/r en los ápsides")
    trace.verificacion("sen.orbita_energia",
                       f"a = {a:.6g} m, e = {e:.6g}, C = {C:.6g} J·m")
    return {"a": a, "e": e, "C": C, "L": L, "E": E, "vp": vp, "va": va,
            "Up": Up, "Ua": Ua}

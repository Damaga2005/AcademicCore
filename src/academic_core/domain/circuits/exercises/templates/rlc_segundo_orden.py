# SPDX-License-Identifier: MIT
"""Plantilla ``rlc-segundo-orden``: f0, ζ, polos y sobreoscilación de un RLC serie (§15.3).

Hacia atrás: se eligen ζ y f0 objetivo; L en E12, C = 1/(ω0²L) y R = 2ζ√(L/C)
se llevan a E12 y **todo lo que se pide se calcula con los valores ya
normalizados** (el ζ real no es el de partida). Se evita ζ a menos de 3 % de 1.
Segundo camino: las raíces de s² + (R/L)s + 1/(LC) en ``cmath`` (floats) frente
a ω0 y ζ de la clave. Mezcla tipos: numérico, ``funcion-transferencia``
(polos) y ``verdadero-falso-justificado`` (¿subamortiguado?).
"""

from __future__ import annotations

import cmath
import math
from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import (
    Plantilla, a_e12, e12, registra, texto,
)

ZETAS = {1: [0.5], 2: [0.3, 0.5, 0.7], 3: [0.2, 0.5, 2.0], 4: [0.1, 0.25, 0.7, 3.0],
         5: [0.05, 0.15, 0.9, 1.1, 5.0]}


def _poles(R, L, C):
    b, c0 = R / L, 1 / (L * C)
    d = cmath.sqrt(b * b - 4 * c0)
    return (-b + d) / 2, (-b - d) / 2


def _num(x: float) -> str:
    return f"{x:.9g}"


def _txt_polo(p: complex) -> str:
    if p.imag == 0:
        return _num(p.real)
    return f"{_num(p.real)}{'+' if p.imag > 0 else '-'}j{_num(abs(p.imag))}"


def _genera(rng, nivel, trampas):
    for _ in range(200):
        z = rng.choice(ZETAS[nivel])
        f0 = Fraction(rng.choice([1, 2, 5])) * Fraction(10) ** rng.randint(2, 2 + nivel // 2 + 1)
        l = e12(rng, -3, -2)                          # 10 mH .. 820 mH  (10·1e-3 … 82·1e-2)
        c = a_e12(Fraction(1 / ((2 * math.pi * float(f0)) ** 2 * float(l))))
        r = a_e12(Fraction(2 * z * math.sqrt(float(l) / float(c))))
        zeta = float(r) / 2 * math.sqrt(float(c) / float(l))
        if abs(zeta - 1) > 0.03 and r > 0:
            break
    else:   # pragma: no cover - 200 intentos sin ζ válido no ocurre con estas tablas
        raise ValueError("sin ζ válido")
    sub = zeta < 1
    p1, p2 = _poles(float(r), float(l), float(c))
    polos = [_txt_polo(p1), _txt_polo(p2)]
    objetivos = [
        {"id": "f0", "magnitud": "f0", "unidad": "Hz", "puntos": 2,
         "formula": "f0 = 1/(2*pi*sqrt(L*C))", "pista": "ω0 = 1/√(LC); f0 = ω0/2π."},
        {"id": "zeta", "magnitud": "zeta", "unidad": "1", "puntos": 2,
         "formula": "zeta = (R/2)*sqrt(C/L)", "pista": "ζ = R/2·√(C/L)."},
        {"id": "polos", "tipo": "funcion-transferencia", "puntos": 3, "polos": polos, "tol": "2%",
         "pista": "Raíces de s² + (R/L)s + 1/(LC)."},
        {"id": "sub", "tipo": "verdadero-falso-justificado", "puntos": 3,
         "afirmacion": "El circuito es subamortiguado.", "verdadera": sub,
         "razones": {"a": "ζ < 1: los polos son complejos conjugados",
                     "b": "ζ > 1: los polos son reales y distintos",
                     "c": "un RLC serie siempre oscila",
                     "d": "ζ depende solo de L y C"},
         "validas": ["a"] if sub else ["b"]},
    ]
    if sub:
        objetivos.insert(3, {"id": "mp", "magnitud": "Mp", "unidad": "1", "puntos": 2,
                             "formula": "Mp = exp(-pi*zeta/sqrt(1-zeta*zeta))",
                             "arrastre": True, "pista": "Mp = e^(−πζ/√(1−ζ²))."})
    return {"enunciado": "Un circuito RLC serie se excita con un escalón y se mide en el "
                         "condensador. Calcula f0, ζ, los polos y, si procede, la sobreoscilación; "
                         "indica si es subamortiguado.",
            "datos": {"R": texto(r, "ohm"), "L": texto(l, "H"), "C": texto(c, "F")},
            "objetivos": objetivos, "dificultad": nivel, "bloque": "CI-FE-RLC"}


def _verifica(ej, crudo):
    R, L, C = (float(ej.datos[k].to_base()) for k in "RLC")
    p1, p2 = _poles(R, L, C)
    w0 = abs(p1) if p1.imag else math.sqrt(abs(p1 * p2))
    zeta = -(p1 + p2).real / 2 / w0
    f0 = w0 / (2 * math.pi)
    assert abs(float(ej.objetivo("f0").referencia) - f0) <= 1e-9 * f0, "f0"
    assert abs(float(ej.objetivo("zeta").referencia) - zeta) <= 1e-9 * zeta, "zeta"
    sub = zeta < 1
    assert ej.objetivos[[o.id for o in ej.objetivos].index("sub")].verdadera == sub, "subamortiguado"
    if sub:
        mp = math.exp(-math.pi * zeta / math.sqrt(1 - zeta ** 2))
        assert abs(float(ej.objetivo("mp").referencia) - mp) <= 1e-9 * mp, "Mp"
    # la respuesta correcta ha de ser aceptada por el corrector (cierra el círculo)
    from academic_core.domain.circuits.exercises import corrige
    r = corrige(ej, {"polos": "polos = " + _txt_polo(p1) + ", " + _txt_polo(p2)})
    paso = next(p for p in r.por_paso if p.id == "polos")
    assert paso.estado == "correcto", f"los polos de la clave no se corrigen como correctos: {paso.notas}"


registra(Plantilla("rlc-segundo-orden", 1, (), _genera, _verifica,
                   "ζ objetivo (0,5 en el nivel 1; de 0,05 a 5 en el 5) y f0 de 100 Hz a 50 kHz"))

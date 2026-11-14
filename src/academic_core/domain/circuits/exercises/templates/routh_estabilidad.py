# SPDX-License-Identifier: MIT
"""Plantilla ``routh-estabilidad``: rango de K estable de s³ + a·s² + b·s + K (§15.3).

Hacia atrás: se eligen a y b enteros y K_max = a·b sale del criterio de
Routh (0 < K < a·b). Se pide K_max (numérico) y si un K de prueba, a ≥ 10 %
de K_max, estabiliza (``verdadero-falso-justificado``). Segundo camino: un
Durand-Kerner propio en ``complex`` que calcula las raíces para K de prueba y
para K = 0,9·K_max (debe ser estable) y 1,1·K_max (inestable): comprueba el
criterio sin usar Routh.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.exercises.templates import Plantilla, registra

AB = {1: (2, 4), 2: (3, 6), 3: (4, 10), 4: (6, 15), 5: (8, 25)}


def raices(coef: list) -> list:
    """Durand-Kerner sobre ``complex`` (coef de mayor a menor grado, mónico)."""
    n = len(coef) - 1
    z = [(0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(2000):
        nuevo = []
        for i in range(n):
            p = 0j
            for c in coef:
                p = p * z[i] + c
            d = 1 + 0j
            for j in range(n):
                if j != i:
                    d *= z[i] - z[j]
            nuevo.append(z[i] - p / d)
        if max(abs(a - b) for a, b in zip(nuevo, z)) < 1e-13:
            return nuevo
        z = nuevo
    raise AssertionError("Durand-Kerner no converge")


def estable(a: float, b: float, k: float) -> bool:
    return all(r.real < 0 for r in raices([1, a, b, k]))


def _genera(rng, nivel, trampas):
    lo, hi = AB[nivel]
    a, b = rng.randint(lo, hi), rng.randint(lo, hi)
    kmax = a * b
    kt = Fraction(kmax) * rng.choice([Fraction(1, 4), Fraction(1, 2), Fraction(3, 4),
                                       Fraction(5, 4), Fraction(3, 2), 2])
    ok = kt < kmax
    return {"enunciado": f"La ecuación característica de un lazo es s³ + {a}s² + {b}s + K = 0. "
                         "Halla el valor máximo de K para el que el sistema es estable (K > 0) y "
                         f"decide si con K = {kt} lo es.",
            "datos": {"a": str(a), "b": str(b)},
            "objetivos": [
                {"id": "kmax", "magnitud": "Kmax", "unidad": "1", "puntos": 6, "formula": "Kmax = a*b",
                 "pista": "Primera columna de Routh: la fila de s¹ es (a·b − K)/a > 0."},
                {"id": "estable", "tipo": "verdadero-falso-justificado", "puntos": 4,
                 "afirmacion": f"El sistema es estable con K = {kt}.", "verdadera": ok,
                 "razones": {"a": "K < a·b: la primera columna de Routh no cambia de signo",
                             "b": "K > a·b: aparece un cambio de signo en la primera columna",
                             "c": "con todos los coeficientes positivos siempre es estable",
                             "d": "estable porque K es positivo"},
                 "validas": ["a"] if ok else ["b"]}],
            "solucion": {"a": a, "b": b, "k": str(kt)},
            "dificultad": nivel, "bloque": "CI-FE-ROUTH"}


def _verifica(ej, crudo):
    a, b, k = crudo["solucion"]["a"], crudo["solucion"]["b"], Fraction(crudo["solucion"]["k"])
    kmax = float(ej.objetivo("kmax").referencia)
    assert estable(a, b, 0.9 * kmax), "con 0,9·Kmax debería ser estable"
    assert not estable(a, b, 1.1 * kmax), "con 1,1·Kmax debería ser inestable"
    veredicto = ej.objetivos[1].verdadera
    assert estable(a, b, float(k)) == veredicto, "el verdadero/falso de la clave"


registra(Plantilla("routh-estabilidad", 1, (), _genera, _verifica,
                   "magnitud de los coeficientes a y b (2–4 en el nivel 1; 8–25 en el 5)"))

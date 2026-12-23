# SPDX-License-Identifier: MIT
"""Segundos caminos: cada uno vuelve a obtener magnitudes del resultado por una ruta distinta.

Una comprobación es una función ``(entrada, valores) -> {clave: valor}`` que llega a esos valores
sin usar la fórmula del motor (integración o derivación numérica, búsqueda de raíces, balances,
sumas de fasores…). El marco compara: todo cuadra → «verificado»; algo no cuadra → «solo numérico»
con el motivo; no se puede aplicar a esos datos → el sello se queda como estaba. «Verificado» se
refiere a las magnitudes que la comprobación recalcula, y el detalle dice cuántas son.
"""

from __future__ import annotations

import math
from typing import Any, Callable

from academic_core.domain.circuits.mathlab.verify import DISCREPANT, NUMERIC_ONLY, VERIFIED, Seal

#: operación → (comprobación, descripción del camino, tolerancia relativa)
SEGUNDOS: dict[str, tuple[Callable[[dict, dict], dict], str, float]] = {}

#: operación → comprobaciones de sus otros modos; se prueban cuando la principal no es aplicable a esos datos
MODOS: dict[str, list[tuple[Callable[[dict, dict], dict], str, float]]] = {}

_NO_APLICABLE = (KeyError, TypeError, ValueError, ArithmeticError, StopIteration, IndexError, AttributeError)


def segundo(operacion: str, descripcion: str, tol: float = 1e-6):
    def registra(funcion):
        if operacion in SEGUNDOS:
            raise ValueError(f"segundo camino repetido: {operacion}")
        SEGUNDOS[operacion] = (funcion, descripcion, tol)
        return funcion
    return registra


def otro_modo(operacion: str, descripcion: str, tol: float = 1e-6):
    """Como :func:`segundo`, para un modo de la operación que su comprobación principal no cubre."""
    def registra(funcion):
        MODOS.setdefault(operacion, []).append((funcion, descripcion, tol))
        return funcion
    return registra


def leer(valores: dict[str, Any], clave: str) -> Any:
    """``"menor_tiempo.tiempo_segundos"`` entra en los diccionarios anidados."""
    x: Any = valores
    for parte in clave.split("."):
        x = x[int(parte)] if isinstance(x, (list, tuple)) else x[parte]
    return x


def cuadra(obtenido: Any, esperado: Any, tol: float) -> bool:
    if isinstance(esperado, (bool, str)) or esperado is None:
        return obtenido == esperado
    if isinstance(esperado, (list, tuple)):
        if len(obtenido) != len(esperado):
            return False
        escala = max((abs(x) for x in esperado), default=0.0)
        return all(abs(o - x) <= tol * escala + 1e-300 if escala else abs(o - x) <= 1e-12
                   for o, x in zip(obtenido, esperado))
    if isinstance(obtenido, bool) or not isinstance(obtenido, (int, float, complex)):
        return False
    if esperado == 0:
        return abs(obtenido) <= 1e-9
    return abs(obtenido - esperado) <= tol * abs(esperado)


def discrepancias(operacion: str, entrada: dict[str, Any], valores: dict[str, Any]) -> tuple[int, list[str]]:
    """(magnitudes recalculadas, claves que no cuadran). Lanza si no es aplicable."""
    return _compara(SEGUNDOS[operacion], entrada, valores)


def _compara(camino, entrada: dict[str, Any], valores: dict[str, Any]) -> tuple[int, list[str]]:
    funcion, _, tol = camino
    esperados = funcion(entrada, valores)
    if not esperados:
        raise KeyError("la comprobación no recalcula nada con estos datos")
    return len(esperados), [k for k, x in esperados.items() if not cuadra(leer(valores, k), x, tol)]


def aplicar(operacion: str, sello: Seal | None, entrada: dict[str, Any],
            valores: dict[str, Any]) -> Seal | None:
    """Sube un «solo numérico» a «verificado» si el segundo camino coincide.

    Si no coincide, el sello queda en «solo numérico» y lo dice (a un «verificado» lo baja). Nunca
    declara «discrepa»: con datos extremos un método numérico pierde precisión y eso no demuestra que
    el motor esté mal. En los ejemplos, la puerta y las pruebas exigen coincidencia.
    """
    if sello is None or sello.verdict == DISCREPANT:
        return sello
    for camino in ([SEGUNDOS[operacion]] if operacion in SEGUNDOS else []) + (MODOS[operacion] if operacion in MODOS else []):
        try:
            cuantas, malas = _compara(camino, entrada, valores)
        except _NO_APLICABLE:
            continue
        descripcion = camino[1]
        break
    else:
        return sello
    if not malas and sello.verdict != NUMERIC_ONLY:
        return sello
    de = sum(1 for x in valores.values() if isinstance(x, (int, float)) and not isinstance(x, bool))
    return Seal(NUMERIC_ONLY if malas else VERIFIED, "segundo_camino",
                f"{descripcion}: con estos datos no coincide en {', '.join(malas)}; sin decidir" if malas else
                f"{descripcion} ({cuantas} magnitudes recalculadas de {max(de, cuantas)})")


# --- utilidades numéricas ----------------------------------------------------

def integral(f: Callable[[float], float], a: float, b: float, n: int = 400) -> float:
    """Simpson compuesto."""
    h = (b - a) / n
    s = f(a) + f(b)
    for i in range(1, n):
        s += f(a + i * h) * (4 if i % 2 else 2)
    return s * h / 3.0


def derivada(f: Callable[[float], float], x: float, h: float) -> float:
    """Diferencia centrada de cinco puntos."""
    return (8 * (f(x + h) - f(x - h)) - (f(x + 2 * h) - f(x - 2 * h))) / (12 * h)


def raiz(f: Callable[[float], float], a: float, b: float, pasos: int = 200) -> float:
    """Bisección."""
    fa = f(a)
    if fa * f(b) > 0:
        raise ValueError("sin cambio de signo")
    for _ in range(pasos):
        m = 0.5 * (a + b)
        if m == a or m == b:  # el intervalo ya no se puede partir en coma flotante
            break
        fm = f(m)
        if fa * fm <= 0:
            b = m
        else:
            a, fa = m, fm
    return 0.5 * (a + b)


def rk4(f: Callable[[float, list[float]], list[float]], y: list[float], t: float, n: int = 2000) -> list[float]:
    """y(t) partiendo de y(0)."""
    h = t / n
    y = list(y)
    for i in range(n):
        s = i * h
        k1 = f(s, y)
        k2 = f(s + h / 2, [a + h / 2 * b for a, b in zip(y, k1)])
        k3 = f(s + h / 2, [a + h / 2 * b for a, b in zip(y, k2)])
        k4 = f(s + h, [a + h * b for a, b in zip(y, k3)])
        y = [a + h / 6 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(y, k1, k2, k3, k4)]
    return y


def norma(v) -> float:
    return math.sqrt(sum(x * x for x in v))


def cruz(a, b) -> list[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

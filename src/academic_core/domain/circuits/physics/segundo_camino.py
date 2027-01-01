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
    s_odd = 0.0
    for i in range(1, n, 2):
        s_odd += f(a + i * h)
    s_even = 0.0
    for i in range(2, n, 2):
        s_even += f(a + i * h)
    return (f(a) + f(b) + 4.0 * s_odd + 2.0 * s_even) * h / 3.0


def derivada(f: Callable[[float], float], x: float, h: float) -> float:
    """Diferencia centrada de cinco puntos."""
    return (8 * (f(x + h) - f(x - h)) - (f(x + 2 * h) - f(x - 2 * h))) / (12 * h)


def raiz(f: Callable[[float], float], a: float, b: float, pasos: int = 200) -> float:
    """Bisección."""
    # Método de Brent acotado (interpolación cuadrática inversa / secante con salvaguarda de bisección).
    fa = f(a)
    if fa == 0.0:
        return float(a)
    fb = f(b)
    if fb == 0.0:
        return float(b)
    if fa * fb > 0:
        raise ValueError("sin cambio de signo")
    a = float(a)
    b = float(b)
    c, fc = a, fa
    d = e = b - a
    eps = 2.220446049250313e-16
    for _ in range(pasos):
        if (fb > 0.0 and fc > 0.0) or (fb < 0.0 and fc < 0.0):
            c, fc = a, fa
            d = e = b - a
        if abs(fc) < abs(fb):
            a, b, c = b, c, b
            fa, fb, fc = fb, fc, fb
        tol = 2.0 * eps * abs(b) + 1e-300
        m = 0.5 * (c - b)
        if abs(m) <= tol or fb == 0.0:
            return b
        if abs(e) >= tol and abs(fa) > abs(fb):
            s = fb / fa
            if a == c:
                p = 2.0 * m * s
                q = 1.0 - s
            else:
                q = fa / fc
                r = fb / fc
                p = s * (2.0 * m * q * (q - r) - (b - a) * (r - 1.0))
                q = (q - 1.0) * (r - 1.0) * (s - 1.0)
            if p > 0.0:
                q = -q
            p = abs(p)
            if 2.0 * p < min(3.0 * m * q - abs(tol * q), abs(e * q)):
                e = d
                d = p / q
            else:
                d = e = m
        else:
            d = e = m
        a, fa = b, fb
        if abs(d) > tol:
            b += d
        else:
            b += tol if m > 0.0 else -tol
        if b == a:
            return b
        fb = f(b)
    return 0.5 * (b + c)


def rk4(f: Callable[[float, list[float]], list[float]], y: list[float], t: float, n: int = 2000) -> list[float]:
    """y(t) partiendo de y(0)."""
    h = t / n
    h2 = 0.5 * h
    h6 = h / 6.0
    dim = len(y)
    if dim == 2:
        y0, y1 = y[0], y[1]
        for i in range(n):
            s = i * h
            s2 = s + h2
            k1 = f(s, [y0, y1])
            k2 = f(s2, [y0 + h2 * k1[0], y1 + h2 * k1[1]])
            k3 = f(s2, [y0 + h2 * k2[0], y1 + h2 * k2[1]])
            k4 = f(s + h, [y0 + h * k3[0], y1 + h * k3[1]])
            y0 += h6 * (k1[0] + 2.0 * (k2[0] + k3[0]) + k4[0])
            y1 += h6 * (k1[1] + 2.0 * (k2[1] + k3[1]) + k4[1])
        return [y0, y1]
    if dim == 4:
        y0, y1, y2, y3 = y[0], y[1], y[2], y[3]
        for i in range(n):
            s = i * h
            s2 = s + h2
            k1 = f(s, [y0, y1, y2, y3])
            k2 = f(s2, [y0 + h2 * k1[0], y1 + h2 * k1[1], y2 + h2 * k1[2], y3 + h2 * k1[3]])
            k3 = f(s2, [y0 + h2 * k2[0], y1 + h2 * k2[1], y2 + h2 * k2[2], y3 + h2 * k2[3]])
            k4 = f(s + h, [y0 + h * k3[0], y1 + h * k3[1], y2 + h * k3[2], y3 + h * k3[3]])
            y0 += h6 * (k1[0] + 2.0 * (k2[0] + k3[0]) + k4[0])
            y1 += h6 * (k1[1] + 2.0 * (k2[1] + k3[1]) + k4[1])
            y2 += h6 * (k1[2] + 2.0 * (k2[2] + k3[2]) + k4[2])
            y3 += h6 * (k1[3] + 2.0 * (k2[3] + k3[3]) + k4[3])
        return [y0, y1, y2, y3]
    if dim == 6:
        y0, y1, y2, y3, y4, y5 = y[0], y[1], y[2], y[3], y[4], y[5]
        for i in range(n):
            s = i * h
            s2 = s + h2
            k1 = f(s, [y0, y1, y2, y3, y4, y5])
            k2 = f(s2, [y0 + h2 * k1[0], y1 + h2 * k1[1], y2 + h2 * k1[2],
                        y3 + h2 * k1[3], y4 + h2 * k1[4], y5 + h2 * k1[5]])
            k3 = f(s2, [y0 + h2 * k2[0], y1 + h2 * k2[1], y2 + h2 * k2[2],
                        y3 + h2 * k2[3], y4 + h2 * k2[4], y5 + h2 * k2[5]])
            k4 = f(s + h, [y0 + h * k3[0], y1 + h * k3[1], y2 + h * k3[2],
                           y3 + h * k3[3], y4 + h * k3[4], y5 + h * k3[5]])
            y0 += h6 * (k1[0] + 2.0 * (k2[0] + k3[0]) + k4[0])
            y1 += h6 * (k1[1] + 2.0 * (k2[1] + k3[1]) + k4[1])
            y2 += h6 * (k1[2] + 2.0 * (k2[2] + k3[2]) + k4[2])
            y3 += h6 * (k1[3] + 2.0 * (k2[3] + k3[3]) + k4[3])
            y4 += h6 * (k1[4] + 2.0 * (k2[4] + k3[4]) + k4[4])
            y5 += h6 * (k1[5] + 2.0 * (k2[5] + k3[5]) + k4[5])
        return [y0, y1, y2, y3, y4, y5]
    y = list(y)
    for i in range(n):
        s = i * h
        s2 = s + h2
        k1 = f(s, y)
        k2 = f(s2, [a + h2 * b for a, b in zip(y, k1)])
        k3 = f(s2, [a + h2 * b for a, b in zip(y, k2)])
        k4 = f(s + h, [a + h * b for a, b in zip(y, k3)])
        y = [a + h6 * (b + 2.0 * (c + d) + e) for a, b, c, d, e in zip(y, k1, k2, k3, k4)]
    return y


def norma(v) -> float:
    return math.sqrt(sum(x * x for x in v))


def cruz(a, b) -> list[float]:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

"""Los cambios de signo que caen fuera de la ventana de búsqueda.

``x·ln x = 1000`` tiene su solución en 190, y buscando solo entre −50 y 50 se contestaba «sin solución». Aquí se camina
desde el borde de la ventana hacia fuera, cada paso un 2 % más largo, hasta ``LEJOS``. Es una búsqueda, no una prueba: dos
ceros más juntos que un paso, o uno que toca el eje sin cruzarlo, no se ven, y por eso la lista sigue sin ser completa.
"""

from __future__ import annotations

import math

from academic_core.domain.circuits.mathlab import expresiones_ast as E
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_walk

LEJOS = 1e9
PASO = 1.02
RUIDO = 1e-10                                                # por debajo de esto, comparado con lo que se resta, es redondeo
_OSCILAN = {"sin", "cos", "tan", "cot", "sec", "csc", "floor", "ceil", "frac", "mod"}


def oscila(e: E.Expr, var: str) -> bool:
    """Si lleva un seno, una tangente o una parte entera de la incógnita: lejos tendría ceros sin fin."""
    return any(isinstance(n, E.Call) and n.name in _OSCILAN and var in mvexpr_walk.variables(n) for n in mvexpr_walk._walk(e))


def dicho(e: E.Expr, var: str) -> str:
    """Lo que se añade a «buscadas entre −50 y 50»."""
    return "" if oscila(e, var) else " y, más lejos, solo donde el signo cambia"


def _tamano(e: E.Expr, var: str, x: float) -> float:
    """Lo grande que es lo que se suma y se resta: el valor de ``e`` solo se cree si no es una miseria a su lado."""
    if isinstance(e, (E.Add, E.Sub)):
        return _tamano(e.left, var, x) + _tamano(e.right, var, x)
    if isinstance(e, E.Neg):
        return _tamano(e.arg, var, x)
    if isinstance(e, E.Mul):
        return _tamano(e.left, var, x) * _tamano(e.right, var, x)
    if isinstance(e, E.Div):
        abajo = mvexpr_evaluacion_especiales.valor_real(e.right, {var: x})
        return _tamano(e.left, var, x) / abs(abajo) if abajo else math.inf
    v = mvexpr_evaluacion_especiales.valor_real(e, {var: x})
    return math.inf if v is None else abs(v)


def cambios(e: E.Expr, var: str, borde: float) -> list[float]:
    """Dónde cambia de signo ``e`` entre ``borde`` y ``LEJOS``, a los dos lados, sin contar asíntotas."""
    if oscila(e, var):
        return []

    def valor(x: float) -> float | None:
        try:
            v = mvexpr_evaluacion_especiales.valor_real(e, {var: x})
            return None if v is None or not math.isfinite(v) else v
        except (ArithmeticError, ValueError):
            return None

    def fiable(x: float) -> float | None:
        v = valor(x)
        try:
            return v if v is not None and abs(v) > RUIDO * _tamano(e, var, x) else None
        except (ArithmeticError, ValueError):
            return None

    salida = []
    for lado in (-1.0, 1.0):
        x, antes = borde, None
        while x < LEJOS:
            v = fiable(lado * x)
            if v is not None:
                if antes is not None and (antes[1] > 0) != (v > 0):
                    c = _cruce(valor, antes[0], lado * x, antes[1])
                    if c is not None:
                        salida.append(c)
                antes = (lado * x, v)
            elif valor(lado * x) is None:
                antes = None                                 # ahí no existe: lo de antes y lo de después no se comparan
            x *= PASO
    return sorted(salida)


def _cruce(valor, a: float, b: float, va: float) -> float | None:
    """El cero entre ``a`` y ``b``, o None si lo que hay es un salto."""
    vb = valor(b)
    tope = max(abs(va), abs(vb or 0.0))
    for _ in range(200):
        m = (a + b) / 2
        if m in (a, b):
            break
        v = valor(m)
        if v is None:
            return None
        if v == 0:
            return m
        if (v > 0) == (va > 0):
            a, va = m, v
        else:
            b = m
    return a if abs(va) <= 1e-6 * tope else None


__all__ = ["LEJOS", "cambios", "dicho", "oscila"]

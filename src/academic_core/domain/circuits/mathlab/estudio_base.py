# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``estudio.py``.

Spec: MATH_LAB ML-2 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``estudio_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Tramo.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_valor_exacto,
)
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _limpio(e: expresiones_ast.Expr) -> expresiones_ast.Expr:
    from academic_core.domain.circuits.mathlab import limites_pliega_tasas

    return limites_pliega_tasas._limpio(e)


def _valor(e: expresiones_ast.Expr, var: str, x: float) -> float | None:
    try:
        v = mvexpr_evaluacion_especiales.valor_real(e, {var: x})
    except (OverflowError, ValueError, ZeroDivisionError):
        return None
    return None if v is None else float(v)


def _texto_punto(r: RZ.Raiz | None, lado: str = "") -> str:
    if r is None:
        return "−∞" if lado == "izq" else "+∞"
    if not r.exacta:
        return f"≈{r.x:.10g}"
    texto = mvexpr_presentacion.pretty(r.valor)
    return f"{texto} ≈ {r.x:.7g}" if "W(" in texto or "Wm1(" in texto else texto      # la W no está en la calculadora


def _texto_valor(y: expresiones_ast.Expr) -> str:
    """El valor de f en un punto; si se calculó con decimales, con ≈ y no como la fracción de dieciséis cifras que lo guarda."""
    abajo = Fraction(y.value).denominator if isinstance(y, expresiones_ast.Num) else 1
    if abajo > 10**9 and not abajo & (abajo - 1):            # un decimal guardado en binario: 1/10¹² es exacto y se queda como está
        return f"≈{float(y.value):.10g}"
    return mvexpr_presentacion.pretty(y)


# ---------------------------------------------------------------------------
# where the function may stop being defined
# ---------------------------------------------------------------------------


def _fronteras(e: expresiones_ast.Expr) -> list[expresiones_ast.Expr]:
    """Expressions whose zeros are the only candidates for domain boundaries."""
    return [g for g, _ in _fronteras_con_tipo(e)]


def _fronteras_con_tipo(e: expresiones_ast.Expr) -> list[tuple[expresiones_ast.Expr, bool]]:
    """(g, excluye): ``excluye`` cuando un cero de g NUNCA está en el dominio (un
    denominador, ln(0), el coseno de una tangente). Decidirlo evaluando f en el
    cero en coma flotante falla: tg(π/2 redondeado) = 1.6·10¹⁶ es «finito» y el
    dominio de tg salía ℝ."""
    salida: list[tuple[expresiones_ast.Expr, bool]] = []

    def recorre(n: expresiones_ast.Expr):
        if isinstance(n, expresiones_ast.Div):
            salida.append((n.right, True))
        if isinstance(n, expresiones_ast.Pow):
            k = mvexpr_valor_exacto.exact_value(n.exponent)
            if k is not None and k < 0:
                salida.append((n.base, True))
            if k is not None and Fraction(k).denominator % 2 == 0:
                salida.append((n.base, False))
            if k is None:
                salida.append((n.base, False))
        if isinstance(n, expresiones_ast.Root) and n.degree % 2 == 0:
            salida.append((n.radicand, False))
        if isinstance(n, expresiones_ast.Call):
            a = n.args[0] if n.args else None
            if n.name in ("ln", "log", "log10"):
                salida.append((a, True))
            if n.name in ("sqrt", "raiz", "raiz2"):
                salida.append((a, False))
            if n.name in ("asin", "acos"):
                salida.extend([(expresiones_ast.Sub(a, expresiones_ast.Num(Fraction(1))), False),
                               (expresiones_ast.Add(a, expresiones_ast.Num(Fraction(1))), False)])
            if n.name in ("tan", "sec"):
                salida.append((expresiones_ast.Call("cos", (a,)), True))
            if n.name in ("cot", "csc"):
                salida.append((expresiones_ast.Call("sin", (a,)), True))
        for hijo in _hijos(n):
            recorre(hijo)

    recorre(e)
    return salida


def _hijos(n: expresiones_ast.Expr):
    if isinstance(n, (expresiones_ast.Add, expresiones_ast.Sub, expresiones_ast.Mul, expresiones_ast.Div)):
        return (n.left, n.right)
    if isinstance(n, expresiones_ast.Neg):
        return (n.arg,)
    if isinstance(n, expresiones_ast.Pow):
        return (n.base, n.exponent)
    if isinstance(n, expresiones_ast.Root):
        return (n.radicand,)
    if isinstance(n, expresiones_ast.Call):
        return n.args
    return ()


def _une_raices(listas: list[RZ.Ceros]) -> tuple[list[RZ.Raiz], bool, list[str]]:
    puntos: dict[float, RZ.Raiz] = {}
    completo, avisos = True, []
    for c in listas:
        completo &= c.completo
        avisos += list(c.avisos)
        for r in c.raices:
            clave = round(r.x, 9)
            if clave not in puntos or (r.exacta and not puntos[clave].exacta):
                puntos[clave] = r
    return sorted(puntos.values(), key=lambda r: r.x), completo, list(dict.fromkeys(avisos))


@dataclass(frozen=True)
class Tramo:
    """(a, b) with a, b None for ±∞; ``cerrado_*`` when the endpoint itself belongs."""

    a: RZ.Raiz | None
    b: RZ.Raiz | None
    cerrado_a: bool = False
    cerrado_b: bool = False

    def texto(self) -> str:
        return (("[" if self.cerrado_a else "(") + _texto_punto(self.a, "izq") + ", "
                + _texto_punto(self.b, "der") + ("]" if self.cerrado_b else ")"))

    def medio(self) -> float:
        if self.a is None and self.b is None:
            return 0.0
        if self.a is None:
            return self.b.x - 1
        if self.b is None:
            return self.a.x + 1
        return (self.a.x + self.b.x) / 2

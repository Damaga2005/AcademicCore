# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``distribuciones.py``.

Spec: MATH_LAB ML-12 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``distribuciones_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Punto, Tramo, Impulso, Distribucion, normaliza_escalon.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError

PROXIMIDAD = 1e-12
#: highest derivative of δ accepted
MAX_ORDEN = 4


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


# ---------------------------------------------------------------------------
# exact positions
# ---------------------------------------------------------------------------


class Punto:
    """An exact real position (``1/2``, ``sqrt(2)``), ordered by its value."""

    __slots__ = ("expr", "x", "aproximado")

    def __init__(self, valor, aproximado: bool = False):
        self.aproximado = aproximado
        if isinstance(valor, Punto):
            self.expr, self.x, self.aproximado = valor.expr, valor.x, valor.aproximado
            return
        expr = valor if isinstance(valor, mx.Expr) else mx.num(Fraction(valor))
        x = mx.valor_real(expr, {})
        if x is None:
            raise _error("BAD_INPUT", f"«{mx.text(expr)}» no es un número real")
        exacto = mx.exact_value(expr)
        self.expr = mx.num(exacto) if exacto is not None else expr
        self.x = float(x)

    @property
    def racional(self) -> Fraction | None:
        return None if self.aproximado else mx.exact_value(self.expr)

    def mas(self, d: Fraction) -> "Punto":
        if self.aproximado:
            return Punto(mx.Num(Fraction(self.x) + d), aproximado=True)
        q = self.racional
        return Punto(q + d) if q is not None else Punto(mx.Add(self.expr, mx.num(d)))

    def __eq__(self, otro) -> bool:
        if not isinstance(otro, Punto):
            try:
                otro = Punto(otro)
            except Exception:  # noqa: BLE001
                return NotImplemented
        return abs(self.x - otro.x) <= PROXIMIDAD * max(1.0, abs(self.x))

    def __hash__(self) -> int:
        return hash(round(self.x, 9))

    def __lt__(self, otro) -> bool:
        return self != otro and self.x < Punto(otro).x

    def __le__(self, otro) -> bool:
        return self == otro or self.x < Punto(otro).x

    def __gt__(self, otro) -> bool:
        return self != otro and self.x > Punto(otro).x

    def __ge__(self, otro) -> bool:
        return self == otro or self.x > Punto(otro).x

    def __str__(self) -> str:
        return f"≈{self.x:.12g}" if self.aproximado else mx.text(self.expr)

    __repr__ = __str__


# ---------------------------------------------------------------------------
# the object
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tramo:
    desde: Punto | None        # None = −∞
    hasta: Punto | None        # None = +∞
    expr: mx.Expr

    def contiene(self, x: float) -> bool:
        return (self.desde is None or self.desde.x < x) and (self.hasta is None or x < self.hasta.x)


@dataclass(frozen=True)
class Impulso:
    posicion: Punto
    area: mx.Expr
    orden: int = 0          # 0: δ, 1: δ′, …


_PRIMAS = {0: "", 1: "′", 2: "″", 3: "‴"}


def _primas(k: int) -> str:
    return _PRIMAS.get(k, f"⁽{k}⁾")


@dataclass(frozen=True)
class Distribucion:
    var: str
    tramos: tuple[Tramo, ...] = ()               # disjoint, sorted, zero outside
    impulsos: tuple[Impulso, ...] = ()           # sorted by (position, order)

    def texto(self) -> str:
        partes = []
        for t in self.tramos:
            if _es_cero(t.expr):
                continue
            a = "−∞" if t.desde is None else str(t.desde)
            b = "+∞" if t.hasta is None else str(t.hasta)
            partes.append(f"{mx.text(t.expr)} en ({a}, {b})")
        for imp in self.impulsos:
            delta = f"δ{_primas(imp.orden)}({_desplazado(self.var, imp.posicion)})"
            if imp.posicion.aproximado:
                a = mx.valor_real(imp.area, {})
                partes.append(f"≈{a:.10g}·{delta}")
                continue
            v = mx.exact_value(imp.area)
            if v == 1:
                partes.append(delta)
            elif v == -1:
                partes.append("−" + delta)
            else:
                partes.append(f"{_texto_area(imp.area)}·{delta}")
        return " + ".join(partes).replace("+ −", "− ") if partes else "0"

    @property
    def aproximada(self) -> bool:
        """Some position is only known numerically (a root isolated by Sturm)."""
        return any(i.posicion.aproximado for i in self.impulsos) or any(
            p is not None and p.aproximado for t in self.tramos for p in (t.desde, t.hasta))

    def ordinaria(self, t) -> mx.Expr | None:
        x = Punto(t).x
        for tramo in self.tramos:
            if tramo.contiene(x):
                return tramo.expr
        return None


def _desplazado(var: str, t0: Punto) -> str:
    q = t0.racional
    if q is not None:
        if q == 0:
            return var
        return f"{var} − {q}" if q > 0 else f"{var} + {-q}"
    texto = str(t0)
    if t0.aproximado:
        return f"{var} − ({texto})"
    if texto.startswith("-"):
        return f"{var} + {texto[1:]}"
    return f"{var} − {texto}"


def _texto_area(area: mx.Expr) -> str:
    texto = mx.text(area)
    v = mx.exact_value(area)
    if v is not None and v.denominator == 1:
        return texto
    return texto if isinstance(area, (mx.Sym, mx.Const)) else f"({texto})"


def _es_cero(e: mx.Expr) -> bool:
    v = mx.exact_value(e)
    if v is not None:
        return v == 0
    if mx.variables(e):
        return False
    z = mx.evaluate(e)
    return z is not None and abs(z) < 1e-14


def _limpio(e: mx.Expr) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    return LM._limpio(e)


def _suma(a: mx.Expr, b: mx.Expr) -> mx.Expr:
    if _es_cero(a):
        return b
    if _es_cero(b):
        return a
    return _limpio(mx.Add(a, b))


def _en(e: mx.Expr, var: str, t0: Punto) -> mx.Expr:
    return _limpio(mx.substitute(e, var, t0.expr))


# ---------------------------------------------------------------------------
# reading the text
# ---------------------------------------------------------------------------


_DISTRIBUCION = re.compile(r"(delta|δ|u|escalon|heaviside)\s*('*)\s*\(", re.IGNORECASE)

# El escalón se escribe u(...) dentro de expr, pero mx.parse no conoce u como
# función (u es una variable muda legítima en los cambios de variable). Esta
# reescritura se aplica solo donde el sentido es inequívoco: la f de una
# convolución con impulsos, donde f es una señal y no lleva variables mudas.
_ESCALON_U = re.compile(r"(?<![A-Za-z_0-9])[uU]\s*\(")


def normaliza_escalon(texto: str) -> str:
    """u(...) / U(...) -> escalon(...), el resto del texto sin tocar."""
    return _ESCALON_U.sub("escalon(", texto)


def _fusionar(tramos) -> tuple[Tramo, ...]:
    """Adjacent pieces with the same formula are one piece."""
    salida: list[Tramo] = []
    for t in tramos:
        if salida and mx.text(salida[-1].expr) == mx.text(t.expr):
            salida[-1] = Tramo(salida[-1].desde, t.hasta, t.expr)
        else:
            salida.append(t)
    return tuple(salida)


def _coef(c: Fraction) -> str:
    if c == 1:
        return ""
    return f"{c}·" if c.denominator == 1 else f"({c})·"


def _normalizar(var: str, piezas, impulsos) -> Distribucion:
    cortes = sorted({x for p in piezas for x in (p.desde, p.hasta) if x is not None},
                    key=lambda p: p.x)
    bordes: list[Punto | None] = [None] + cortes + [None]
    tramos = []
    for i in range(len(bordes) - 1):
        a, b = bordes[i], bordes[i + 1]
        if a is not None and b is not None:
            medio = (a.x + b.x) / 2
        elif a is None and b is None:
            medio = 0.0
        elif a is None:
            medio = b.x - 1
        else:
            medio = a.x + 1
        total: mx.Expr = mx.num(0)
        for p in piezas:
            if p.contiene(medio):
                total = _suma(total, p.expr)
        tramos.append(Tramo(a, b, total))
    juntos: dict[tuple[Punto, int], mx.Expr] = {}
    for imp in impulsos:
        clave = (imp.posicion, imp.orden)
        juntos[clave] = _suma(juntos.get(clave, mx.num(0)), imp.area)
    lista = sorted(((p, k, a) for (p, k), a in juntos.items() if not _es_cero(a)),
                   key=lambda pka: (pka[0].x, -pka[1]))
    return Distribucion(var, _fusionar(tramos), tuple(Impulso(p, a, k) for p, k, a in lista))

# SPDX-License-Identifier: MIT
"""Nodos del ast de expresiones multivariantes, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``expresiones_ast.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Expr, Num, Sym, Const, Add, Sub, Mul, Div, Pow, Neg, Call, Root, Integral, Limit, Sum, RootSum, RealRoot, Derivative, invalid, no_rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from academic_core.errors import UnsupportedError, ValidationError


class Expr:
    """Base of all nodes (frozen dataclasses below)."""

    # El hash memorizado va en un slot y no en ``__dict__``: hay código que
    # reconstruye nodos con ``type(n)(**n.__dict__)``.
    __slots__ = ("_h",)

    def __getstate__(self) -> dict:
        # copy/pickle llevan solo los campos: el hash de un str cambia por proceso.
        return dict(self.__dict__)


@dataclass(frozen=True)
class Num(Expr):
    """Exact rational.

    A ``float`` is accepted and converted through its exact binary value, rather
    than refused: refusing gives ``'float' object has no attribute 'numerator'``
    three frames away from the mistake, and accepting gives the only thing a float
    can honestly become here — a rational, however ugly. Nothing downstream ever
    sees the float again, so it cannot quietly propagate.
    """

    value: Fraction

    def __post_init__(self) -> None:
        v = self.value
        t = type(v)
        if t is Fraction:
            return
        if t is int:
            object.__setattr__(self, "value", Fraction(v))
        elif t is float:
            object.__setattr__(self, "value", Fraction(v))
        elif isinstance(v, float):
            object.__setattr__(self, "value", Fraction(v))
        elif isinstance(v, int):
            object.__setattr__(self, "value", Fraction(v))
        elif not isinstance(v, Fraction):
            raise no_rule(
                f"un número exacto tiene que ser Fraction o int; llegó "
                f"{t.__name__}")

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            v = self.value
            h = hash((Num, v._numerator, v._denominator))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Num:
            return NotImplemented
        a, b = self.value, other.value
        return a._numerator == b._numerator and a._denominator == b._denominator


@dataclass(frozen=True)
class Sym(Expr):
    """A variable or named constant defined by the student (§8.1)."""

    name: str

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Sym, self.name))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Sym:
            return NotImplemented
        return self.name == other.name


@dataclass(frozen=True)
class Const(Expr):
    """``pi``, ``e`` or ``i`` — exact, never a decimal."""

    name: str

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Const, self.name))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Const:
            return NotImplemented
        return self.name == other.name


@dataclass(frozen=True)
class Add(Expr):
    left: Expr
    right: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Add, self.left, self.right))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Add:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.left == other.left and self.right == other.right


@dataclass(frozen=True)
class Sub(Expr):
    left: Expr
    right: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Sub, self.left, self.right))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Sub:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.left == other.left and self.right == other.right


@dataclass(frozen=True)
class Mul(Expr):
    left: Expr
    right: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Mul, self.left, self.right))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Mul:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.left == other.left and self.right == other.right


@dataclass(frozen=True)
class Div(Expr):
    left: Expr
    right: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Div, self.left, self.right))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Div:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.left == other.left and self.right == other.right


@dataclass(frozen=True)
class Pow(Expr):
    base: Expr
    exponent: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Pow, self.base, self.exponent))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Pow:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.base == other.base and self.exponent == other.exponent


@dataclass(frozen=True)
class Neg(Expr):
    arg: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Neg, self.arg))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Neg:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.arg == other.arg


@dataclass(frozen=True)
class Call(Expr):
    """A registered function; ``args`` is non-empty and bounded."""

    name: str
    args: tuple[Expr, ...]

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Call, self.name, self.args))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Call:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.name == other.name and self.args == other.args


@dataclass(frozen=True)
class Root(Expr):
    """Exact ``degree``-th root. ``sqrt(x)`` is ``Root(2, x)``."""

    degree: int
    radicand: Expr

    def __hash__(self) -> int:
        try:
            return self._h
        except AttributeError:
            h = hash((Root, self.degree, self.radicand))
            object.__setattr__(self, "_h", h)
            return h

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if type(other) is not Root:
            return NotImplemented
        try:
            if self._h != other._h:
                return False
        except AttributeError:
            pass
        return self.degree == other.degree and self.radicand == other.radicand


@dataclass(frozen=True)
class Integral(Expr):
    """``integral(integrand, var)`` (indefinite) or with ``lower``/``upper``.

    ``None`` bounds mean "indefinite" / "not stated": the object can be shown
    and printed, but it is not a value.
    """

    integrand: Expr
    var: str
    lower: Expr | None = None
    upper: Expr | None = None


@dataclass(frozen=True)
class Limit(Expr):
    """``limit(expr, var, point[, side])``; ``side`` is ``""``, ``"+"`` or ``"-"``."""

    expr: Expr
    var: str
    point: Expr
    side: str = ""


@dataclass(frozen=True)
class Sum(Expr):
    body: Expr
    var: str
    lower: Expr
    upper: Expr


@dataclass(frozen=True)
class RootSum(Expr):
    """Σ over the roots: ``cuerpo(r)`` summed for every root ``r`` of ``poli``.

    ``poli`` is an EXPR in ``var`` (a polynomial; parsed and printed like any
    other, so ``parse(text(e)) == e`` keeps holding), ``var`` is bound in
    ``cuerpo`` like in :class:`Sum`. The engine builds it for partial fractions
    whose denominator has no closed-form roots (degree ≥ 5): with P squarefree,
    ∫N/P = Σ_r N(r)/P′(r)·ln|y−r| is exact, and this node writes exactly that.

    It evaluates to the REAL part of the sum — which is always a real primitive
    (d/dy Re = Re d/dy = Re f = f for real f), while the imaginary part varies.
    The displayed form is the complex sum, like Mathematica: what you read is
    the exact specification, what the seal checks is its real part.
    """

    poli: Expr
    var: str
    cuerpo: Expr


@dataclass(frozen=True)
class RealRoot(Expr):
    """The ``indice``-th REAL root (1-based, ascending) of the polynomial ``poli``.

    An exact number like √2 is: a polynomial plus which of its real roots. The
    equation solver builds it for irreducible factors of degree ≥ 5, where Abel–
    Ruffini leaves no radical formula in general, so «the 1st real root of
    x⁵ − x − 1» IS the exact answer (Mathematica's ``Root``, SymPy's ``CRootOf``).
    ``var`` is bound in ``poli``; the index is certified by Sturm when it is built.
    """

    poli: Expr
    var: str
    indice: int


@dataclass(frozen=True)
class Derivative(Expr):
    expr: Expr
    var: str
    order: int = 1


def invalid(reason: str, message: str) -> ValidationError:
    return ValidationError(f"{reason}: {message}")


def no_rule(message: str) -> UnsupportedError:
    return UnsupportedError(f"NO_RULE: {message}")

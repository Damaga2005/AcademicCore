# SPDX-License-Identifier: MIT
"""Integrales hasta el infinito con letras: ∫₀^∞ e^(−ax) dx = 1/a si a > 0.

La primitiva se lleva al infinito término a término: una exponencial que decae gana a cualquier potencia, seno o coseno. Lo que no encaja se rechaza.
Se comprueba dando números a las letras y midiendo el área con un cambio de variable, que no usa la primitiva.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales, mvexpr_presentacion, mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as P
from academic_core.errors import AcademicCoreError, UnsupportedError

_CERO = A.Num(Fraction(0))
#: lo que hace un trozo: se queda en un valor, se va a 0 más deprisa que cualquier potencia, o crece como mucho como una potencia
FIJO, DECAE, LENTO = "fijo", "decae", "lento"


def _no(m: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {m}")


def _signo(p: P.Polynomial, condiciones: list[str]) -> int:
    """El signo de un coeficiente si todas sus letras son positivas; 0 si depende de cuáles sean."""
    signos = {c > 0 for c in p.values() if c}
    if len(signos) != 1 or P.atoms_of(p):
        return 0
    condiciones += [f"Si {v} > 0" for v in sorted(P.all_vars(p))]
    return 1 if signos.pop() else -1


def _signo_de(e: A.Expr, condiciones: list[str]) -> int:
    """Lo mismo para algo con raíces: √a·b."""
    if isinstance(e, (A.Mul, A.Div)):
        return _signo_de(e.left, condiciones) * _signo_de(e.right, condiciones)
    if isinstance(e, A.Neg):
        return -_signo_de(e.arg, condiciones)
    if isinstance(e, A.Root):
        return 1 if _signo_de(e.radicand, condiciones) > 0 else 0
    return 1 if e == A.Const("pi") else _signo(P.as_poly(e), condiciones)


def _principal(e: A.Expr, x: str, condiciones: list[str]) -> tuple[int, int]:
    """(grado, signo del término que manda) de un polinomio en x; puede ir dividido por algo sin x."""
    if isinstance(e, A.Div) and not mvexpr_walk.depends(e.right, x):
        g, s = _principal(e.left, x, condiciones)
        return g, s * _signo_de(e.right, condiciones)
    if isinstance(e, A.Mul) and not mvexpr_walk.depends(e.left, x):
        g, s = _principal(e.right, x, condiciones)
        return g, s * _signo_de(e.left, condiciones)
    p = P.as_poly(e)
    if any(x in t for t in P.atoms_of(p)):
        return 0, 0
    g = P.degree_in(p, x)
    return g, _signo({tuple((v, k) for v, k in m if v != x): c for m, c in p.items() if P.mono_exp(m, x) == g}, condiciones)


def _manda(e: A.Expr, x: str) -> tuple[Fraction, A.Expr] | None:
    """(grado, coeficiente) del término que manda: en √(4x² + a²), (1, √4)."""
    if isinstance(e, A.Mul):
        a, b = _manda(e.left, x), _manda(e.right, x)
        return None if a is None or b is None else (a[0] + b[0], A.Mul(a[1], b[1]))
    if isinstance(e, A.Root) and e.degree == 2 and mvexpr_walk.depends(e, x):
        r = _manda(e.radicand, x)
        return None if r is None else (r[0] / 2, A.Root(2, r[1]))
    if not mvexpr_walk.depends(e, x):
        return Fraction(0), e
    p = P.as_poly(e)
    if any(x in P.atom_text(t) for t in P.atoms_of(p)):
        return None
    g = P.degree_in(p, x)
    return Fraction(g), P.ordenado({tuple((v, k) for v, k in m if v != x): c for m, c in p.items() if P.mono_exp(m, x) == g})


def _cociente(e: A.Div, x: str, condiciones: list[str]) -> A.Expr | None:
    """x/√(x² + a²) va a 1: el cociente de los que mandan. Solo si arriba no manda más que abajo."""
    if not any(isinstance(n, A.Root) and mvexpr_walk.depends(n, x) for n in mvexpr_walk._walk(e.right)) or (a := _manda(e.left, x)) is None or (b := _manda(e.right, x)) is None or a[0] > b[0]:
        return None
    raices = [n.radicand for n in mvexpr_walk._walk(b[1]) if isinstance(n, A.Root)]
    if any(_signo_de(r, condiciones) <= 0 for r in raices):
        return None                                         # √(a² − x²) no existe en el infinito
    return A.Div(a[1], b[1]) if a[0] == b[0] else _CERO


def al_infinito(e: A.Expr, x: str, condiciones: list[str]) -> tuple[str, A.Expr]:
    """Qué hace e cuando x → +∞."""
    if not mvexpr_walk.depends(e, x):
        return FIJO, e
    if isinstance(e, A.Sym) or isinstance(e, A.Call) and e.name in ("sin", "cos"):
        return LENTO, _CERO
    if isinstance(e, A.Neg):
        k, v = al_infinito(e.arg, x, condiciones)
        return k, A.Neg(v)
    if isinstance(e, (A.Add, A.Sub)):
        (k1, v1), (k2, v2) = al_infinito(e.left, x, condiciones), al_infinito(e.right, x, condiciones)
        if LENTO in (k1, k2):
            return LENTO, _CERO
        return (DECAE, _CERO) if k1 == k2 == DECAE else (FIJO, type(e)(v1, v2))
    if isinstance(e, A.Mul):
        (k1, v1), (k2, v2) = al_infinito(e.left, x, condiciones), al_infinito(e.right, x, condiciones)
        if DECAE in (k1, k2):
            return DECAE, _CERO
        return (LENTO, _CERO) if LENTO in (k1, k2) else (FIJO, A.Mul(v1, v2))
    exponente = e.exponent if isinstance(e, A.Pow) and e.base == A.Const("e") else e.args[0] if isinstance(e, A.Call) and e.name == "exp" else None
    if exponente is not None:
        g, s = _principal(exponente, x, condiciones)
        if g and s < 0:
            return DECAE, _CERO
        raise _no("la exponencial crece, o no se sabe si crece")
    if isinstance(e, A.Call) and e.name in ("atan", "erf"):
        g, s = _principal(e.args[0], x, condiciones)
        if g and s:
            v = A.Num(Fraction(s)) if e.name == "erf" else A.Mul(A.Num(Fraction(s, 2)), A.Const("pi"))
            return FIJO, v
    if isinstance(e, A.Div) and mvexpr_walk.depends(e.right, x) and (v := _cociente(e, x, condiciones)) is not None:
        return FIJO, v
    if isinstance(e, A.Div):
        k, v = al_infinito(e.left, x, condiciones)
        if not mvexpr_walk.depends(e.right, x):
            return (k, A.Div(v, e.right)) if k == FIJO else (k, _CERO)
        if isinstance(e.right, A.Call) and e.right.name == "exp":
            return al_infinito(A.Mul(e.left, A.Call("exp", (A.Neg(e.right.args[0]),))), x, condiciones)
        if k == FIJO and _principal(e.right, x, condiciones)[1]:
            return FIJO, _CERO
    if isinstance(e, A.Pow) and isinstance(e.exponent, A.Num):
        if e.exponent.value > 0:
            k, v = al_infinito(e.base, x, condiciones)
            return (FIJO, A.Pow(v, e.exponent)) if k == FIJO else (k, _CERO)
        if _principal(e.base, x, condiciones)[1]:
            return FIJO, _CERO
    raise _no(f"no se sabe qué hace {mvexpr_presentacion.pretty(e)} en el infinito")


def limite(F: A.Expr, x: str, hacia_menos: bool, condiciones: list[str]) -> A.Expr:
    if hacia_menos:
        F = mvexpr_walk.substitute(F, x, A.Neg(A.Sym(x)))
    k, v = al_infinito(F, x, condiciones)
    if k == LENTO:
        raise _no("la primitiva no se queda en ningún valor en el infinito")
    return v


def area(f: A.Expr, x: str, a: float | None, b: float | None, env: dict[str, float], n: int = 4000) -> float | None:
    """El área con x = c ± t/(1 − t) y la regla de Simpson; ``None`` en un extremo es infinito. Doblando n tiene que salir lo mismo."""
    def g(t: float) -> float:
        v = mvexpr_evaluacion_especiales.valor_real(f, env | {x: t})
        if v is None:
            raise ValueError
        return float(v)

    def medio(c: float, s: int, n: int) -> float:
        def h(t: float) -> float:
            u = max(1 - t, 1e-7)                            # en t = 1, el valor al que tiende
            return g(c + s * (1 - u) / u) / (u * u)
        return sum((1 if i in (0, n) else 4 if i % 2 else 2) * h(i / n) for i in range(n + 1)) / (3 * n)

    def todo(n: int) -> float:
        if a is None and b is None:
            return medio(0.0, 1, n) + medio(0.0, -1, n)
        return medio(a, 1, n) if b is None else medio(b, -1, n)
    try:
        fino, basto = todo(n), todo(n // 2)
    except (ValueError, OverflowError, ZeroDivisionError, AcademicCoreError):
        return None
    return fino if math.isfinite(fino) and abs(fino - basto) < 1e-6 * (1 + abs(fino)) else None


def area_entre(f: A.Expr, x: str, a: float, b: float, env: dict[str, float]) -> float | None:
    """El área entre dos números, amontonando los puntos en los extremos (tanh-sinh): vale con √(a² − x²) o x^0,7, donde Simpson se queda corto."""
    def suma(h: float) -> float:
        total = 0.0
        for k in range(-int(3.6 / h), int(3.6 / h) + 1):
            s = math.pi / 2 * math.sinh(k * h)
            peso = math.pi / 2 * math.cosh(k * h) / math.cosh(s) ** 2
            lejos = 2 / (1 + math.exp(2 * abs(s))) * (b - a) / 2        # distancia al extremo más cercano, sin restar
            t = b - lejos if k > 0 else a + lejos
            if t in (a, b):
                continue
            v = mvexpr_evaluacion_especiales.valor_real(f, env | {x: t})
            if v is None:
                raise ValueError
            total += peso * float(v)
        return total * h * (b - a) / 2
    try:
        fino, basto = suma(0.05), suma(0.1)
    except (ValueError, OverflowError, ZeroDivisionError, AcademicCoreError):
        return None
    return fino if math.isfinite(fino) and abs(fino - basto) < 1e-7 * (1 + abs(fino)) else None


__all__ = ["al_infinito", "area", "area_entre", "limite"]

# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``varias.py``.

Spec: MATH_LAB ML-5 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``varias_base.py``; el código se mueve sin cambios.

Incluye: Helpers compartidos: _error, _no, _num, _a_num, _a_frac, _eval_exacta, _d, _es_cero_racional, _prelin, _lin, _nodos_mv, _direcciones, _subexpresiones, _acotada, _reemplaza.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _num(q) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    return LM._num(q)


def _a_num(valor) -> mx.Expr:
    """int/Fraction/str/expr → expresión exacta."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM

    if isinstance(valor, mx.Expr):
        return valor
    if isinstance(valor, Fraction):
        return LM._num(valor)
    if isinstance(valor, int):
        return LM._num(Fraction(valor))
    return mx.parse(str(valor))


def _a_frac(valor, que: str) -> Fraction:
    """int/Fraction/float/str numérico/expr exacta → Fraction; si no, BAD_INPUT."""
    if isinstance(valor, Fraction):
        return valor
    if isinstance(valor, int):
        return Fraction(valor)
    if isinstance(valor, float):
        return Fraction(valor)
    if isinstance(valor, str):
        try:
            return Fraction(valor)
        except (ValueError, ZeroDivisionError):
            raise _error("BAD_INPUT", f"«{valor}» no es un número para {que}") from None
    if isinstance(valor, mx.Expr):
        v = mx.exact_value(valor)
        if v is None:
            raise _error("BAD_INPUT", f"«{mx.text(valor)}» no es un número exacto para {que}")
        return Fraction(v)
    raise _error("BAD_INPUT", f"«{valor}» no es un número para {que}")


def _eval_exacta(e: mx.Expr, punto: dict[str, mx.Expr]):
    """Sustituir y plegar a número exacto; None si no es exacto."""
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import trig as T

    v = e
    for nombre, val in punto.items():
        v = mx.substitute(v, nombre, _a_num(val))
    v = LM._limpio(T.simplify(v))
    return mx.exact_value(v)


# ---------------------------------------------------------------------------
# linealidad en varias variables (para gradientes y Lagrange lineales)
# ---------------------------------------------------------------------------


def _d(f: mx.Expr, v: str, trace: Trace | None = None) -> mx.Expr:
    """Parcial plegada a forma presentable (2·x, no 2·x¹+0)."""
    from academic_core.domain.circuits.mathlab import derive_mv as DM
    from academic_core.domain.circuits.mathlab import limites_termino_principal as LM
    from academic_core.domain.circuits.mathlab import multiple as MI

    return MI._bonito(LM._limpio(DM.differentiate(f, v, trace)))


def _es_cero_racional(e: mx.Expr) -> bool:
    """0 idéntico como función racional en alguna variable libre."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        if P.is_zero(P.as_poly(e)):
            return True
    except Exception:  # noqa: BLE001 - no es polinómica: se intenta racional
        pass
    for var in sorted(mx.variables(e)):
        try:
            razon = P.as_ratio(e, var)
        except Exception:  # noqa: BLE001
            razon = None
        if razon is not None and P.is_zero(razon.numerator):
            return True
    return False


def _prelin(e: mx.Expr) -> mx.Expr:
    """Div(a, c) con c constante exacta → a·(1/c), para que el polinomio lo vea."""
    if isinstance(e, mx.Div):
        c = mx.exact_value(e.right)
        if c is not None and c != 0 and not mx.variables(e.right):
            return mx.Mul(_prelin(e.left), mx.Num(Fraction(1) / Fraction(c)))
        return mx.Div(_prelin(e.left), _prelin(e.right))
    if isinstance(e, mx.Mul):
        return mx.Mul(_prelin(e.left), _prelin(e.right))
    if isinstance(e, (mx.Add, mx.Sub)):
        return type(e)(_prelin(e.left), _prelin(e.right))
    if isinstance(e, mx.Neg):
        return mx.Neg(_prelin(e.arg))
    return e


def _lin(e: mx.Expr, incognitas: set[str]) -> tuple[dict[str, Fraction], Fraction] | None:
    """e = Σ cᵢ·uᵢ + c₀ por forma normal de polinomio; None si no es lineal exacta."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    try:
        p = P.as_poly(_prelin(e))
    except Exception:  # noqa: BLE001 - no polinómica: no lineal
        return None
    out: dict[str, Fraction] = {}
    const = Fraction(0)
    for mono, c in p.items():
        d = dict(mono)
        try:
            coef = Fraction(c)
        except (TypeError, ValueError, ArithmeticError):
            return None
        if set(d) - incognitas:
            return None
        grado = sum(d.values())
        if grado == 0:
            const += coef
        elif grado == 1:
            u = next(k for k, v in d.items() if v)
            if d[u] != 1:
                return None
            out[u] = out.get(u, Fraction(0)) + coef
        else:
            return None
    return out, const


def _nodos_mv(e):
    yield e
    for h in ("left", "right", "arg", "base", "exponent", "radicand"):
        c = getattr(e, h, None)
        if isinstance(c, mx.Expr):
            yield from _nodos_mv(c)
    for a in getattr(e, "args", ()) or ():
        if isinstance(a, mx.Expr):
            yield from _nodos_mv(a)


def _direcciones(n: int) -> list[tuple[float, ...]]:
    """Direcciones unitarias bien repartidas en ℝ² (720) o ℝ³ (espiral de Fibonacci)."""
    if n == 2:
        return [(math.cos(2 * math.pi * k / 720), math.sin(2 * math.pi * k / 720))
                for k in range(720)]
    out = []
    m = 2000
    for k in range(m):
        zc = 1 - 2 * (k + 0.5) / m
        r = math.sqrt(1 - zc * zc)
        th = math.pi * (3 - math.sqrt(5)) * k
        out.append((r * math.cos(th), r * math.sin(th), zc))
    return out


def _subexpresiones(e, vars):
    vistos = []
    for n in _nodos_mv(e):
        if n is e or not (mx.variables(n) & vars) or isinstance(n, mx.Sym):
            continue
        if not any(mx.text(n) == mx.text(v) for v in vistos):
            vistos.append(n)
    vistos.sort(key=lambda n: -len(mx.text(n)))
    return vistos


def _acotada(g: mx.Expr, vars: list[str], trace: Trace) -> None:
    """{g ≤ 0} acotado: la parte de mayor grado de g (polinómica) es > 0 en todas las
    direcciones (y de grado par)."""
    from academic_core.domain.circuits.mathlab import polinomios_multivariables as Pm

    try:
        p = Pm.as_poly(g)
    except Exception:  # noqa: BLE001
        p = None
    if p is None or Pm.atoms_of(p) or len(vars) not in (2, 3):
        raise _no("['region', g] necesita g polinómica en 2 o 3 variables")
    d = max(Pm.mono_degree(m) for m in p)
    top = {m: c for m, c in p.items() if Pm.mono_degree(m) == d}
    malos = 0
    for u in _direcciones(len(vars)):
        val = sum(float(c) * math.prod(u[i] ** Pm.mono_exp(m, v) for i, v in enumerate(vars))
                  for m, c in top.items())
        if val <= 1e-9:
            malos += 1
    if d % 2 or malos:
        raise _no("{g ≤ 0} no es acotado (la parte de mayor grado de g no es definida "
                  "positiva): Weierstrass no aplica")
    trace.hipotesis("weierstrass_mv", "{g ≤ 0} compacto",
                    "cerrado (g continua) y acotado (parte de mayor grado de g > 0 en "
                    "toda dirección)")


def _reemplaza(e, w, por):
    if mx.text(e) == mx.text(w):
        return por
    if isinstance(e, (mx.Add, mx.Sub, mx.Mul, mx.Div)):
        return type(e)(_reemplaza(e.left, w, por), _reemplaza(e.right, w, por))
    if isinstance(e, mx.Neg):
        return mx.Neg(_reemplaza(e.arg, w, por))
    if isinstance(e, mx.Pow):
        return mx.Pow(_reemplaza(e.base, w, por), _reemplaza(e.exponent, w, por))
    if isinstance(e, mx.Root):
        return mx.Root(e.degree, _reemplaza(e.radicand, w, por))
    if isinstance(e, mx.Call):
        return mx.Call(e.name, tuple(_reemplaza(a, w, por) for a in e.args))
    return e

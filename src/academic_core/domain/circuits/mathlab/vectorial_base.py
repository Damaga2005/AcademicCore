# SPDX-License-Identifier: MIT
"""Helpers y constantes compartidos, en el bloque escindido de ``vectorial.py``.

Spec: MATH_LAB ML-7 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``vectorial_base.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Valor.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import multiple_base, multiple_integrando
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.errors import UnsupportedError, ValidationError

COORDS = ("x", "y", "z")


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _d(e: mx.Expr, v: str) -> mx.Expr:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    return multiple_integrando._limpio(DM.differentiate(e, v))


def _vec(F) -> list[mx.Expr]:
    if not isinstance(F, (list, tuple)) or len(F) not in (2, 3):
        raise _error("BAD_INPUT", "un campo o una parametrización es una lista de 2 o 3 "
                                  "componentes")
    return [multiple_base.leer(c) for c in F]


def _txt(v) -> str:
    return "(" + ", ".join(mx.text(c) for c in v) + ")"


def _sustituye(e: mx.Expr, r: list[mx.Expr]) -> mx.Expr:
    """e(x, y, z) con (x, y, z) = r(t) (simultánea, por nombres temporales)."""
    tmp = {c: f"__{c}" for c in COORDS[:len(r)]}
    for c, t in tmp.items():
        e = mx.substitute(e, c, mx.Sym(t))
    for (c, t), rc in zip(tmp.items(), r):
        e = mx.substitute(e, t, rc)
    return e


def _suma(xs: list[mx.Expr]) -> mx.Expr:
    total = xs[0]
    for x in xs[1:]:
        total = mx.Add(total, x)
    return total


def _producto_escalar(a, b) -> mx.Expr:
    return _suma([mx.Mul(x, y) for x, y in zip(a, b)])


def _vectorial(a, b) -> list[mx.Expr]:
    return [mx.Sub(mx.Mul(a[1], b[2]), mx.Mul(a[2], b[1])),
            mx.Sub(mx.Mul(a[2], b[0]), mx.Mul(a[0], b[2])),
            mx.Sub(mx.Mul(a[0], b[1]), mx.Mul(a[1], b[0]))]


def _norma(v: list[mx.Expr], limites) -> mx.Expr:
    """|v| exacta: si la suma de cuadrados es un monomio cuadrado perfecto
    (sen²u, 2u², 4…) se saca de la raíz con el signo que tiene en la región."""


    R = multiple_integrando._limpio(_suma([mx.Pow(c, mx.Num(2)) for c in v]))
    try:
        rac = multiple_integrando._racional(R)
    except Exception:  # noqa: BLE001
        rac = None
    if isinstance(rac, mx.Div) and mx.variables(rac.right):
        # √(N/D) = √N/√D, con N y D del signo que tienen en la región (> 0)
        n, d = multiple_integrando._limpio(rac.left), multiple_integrando._limpio(rac.right)
        if _signos(d, limites) <= {-1, 0}:
            n, d = multiple_integrando._limpio(mx.Neg(n)), multiple_integrando._limpio(mx.Neg(d))
        n = multiple_integrando._limpio(multiple_integrando._pitagoras(n))
        if _signos(d, limites) <= {1, 0} and _signos(n, limites) <= {1, 0}:
            return multiple_integrando._limpio(mx.Div(_raiz_de(n, limites), _raiz_de(d, limites)))
    return _raiz_de(R, limites)


def _raiz_de(R: mx.Expr, limites) -> mx.Expr:
    from fractions import Fraction

    from academic_core.domain.circuits.mathlab import polinomios_multivariables as P

    raiz = mx.Root(2, R)
    largos = sorted(n for n in mx.variables(R) if len(n) > 1)
    libres = [c for c in "ABCDFGHJKLMNOPQRSTUVW" if c not in mx.variables(R)]
    ida = dict(zip(largos, libres))
    Rr = R
    for n, c in ida.items():
        Rr = mx.substitute(Rr, n, mx.Sym(c))
    try:
        p = P.as_poly(Rr)
    except Exception:  # noqa: BLE001
        return multiple_integrando._limpio(raiz)
    resto = None
    if len(p) != 1:
        # factor monomio cuadrado común: √(u²·(4u² + 1)) = |u|·√(4u² + 1)
        nombres = {n for m in p for n, _ in m}
        comun = []
        for n in sorted(nombres):
            e = min(P.mono_exp(m, n) for m in p)
            if e >= 2:
                comun.append((n, e - e % 2))
        if not comun:
            return multiple_integrando._limpio(raiz)
        cm = tuple(comun)
        resto = {P.mono_div(m, cm): cc for m, cc in p.items()}
        resto_e = P.to_expr(resto)
        for n, cc in ida.items():
            resto_e = mx.substitute(resto_e, cc, mx.Sym(n))
        p = {cm: Fraction(1)}
    (mono, c), = p.items()
    if c <= 0 or any(e % 2 for _, e in mono):
        return multiple_integrando._limpio(raiz)
    rc = multiple_base.leer(1)
    num, den = c.numerator, c.denominator
    import math
    rn, rd = math.isqrt(num), math.isqrt(den)
    k = (multiple_base.leer(Fraction(rn, rd)) if rn * rn == num and rd * rd == den
         else mx.Root(2, multiple_base.leer(c)))
    g = P.to_expr({tuple((n, e // 2) for n, e in mono): Fraction(1)}) if mono else rc
    for n, cc in ida.items():
        g = mx.substitute(g, cc, mx.Sym(n))
    signos = _signos(g, limites)
    if signos == {1} or signos == {1, 0}:
        out = mx.Mul(k, g)
    elif signos <= {-1, 0}:
        out = mx.Neg(mx.Mul(k, g))
    else:
        out = mx.Mul(k, mx.Call("abs", (g,)))
    if resto is not None:
        out = mx.Mul(out, mx.Root(2, resto_e))
    return multiple_integrando._limpio(out)


def _signos(g: mx.Expr, limites) -> set[int]:
    """Signo de g en una rejilla de la región (límites constantes o dependientes)."""
    L = [(str(v), multiple_base.leer(a), multiple_base.leer(b)) for v, a, b in limites]
    out: set[int] = set()

    def rec(k: int, env: dict):
        if k < 0:
            val = mx.valor_real(g, env)
            if val is not None:
                out.add(0 if abs(val) < 1e-12 else (1 if val > 0 else -1))
            return
        v, a, b = L[k]
        fa, fb = float(mx.valor_real(a, env)), float(mx.valor_real(b, env))
        for i in range(1, 24):
            rec(k - 1, {**env, v: fa + (fb - fa) * i / 24})
    rec(len(L) - 1, {})
    return out


@dataclass(frozen=True)
class Valor:
    exacto: mx.Expr | None
    numerico: float

    def texto(self) -> str:
        return multiple_base.Resultado(self.exacto, self.numerico, True).texto()


def _suma_valores(vals: list[multiple_base.Resultado]) -> Valor:
    num = sum(v.numerico for v in vals)
    if all(v.exacto is not None for v in vals):
        return Valor(multiple_integrando._limpio(_suma([v.exacto for v in vals])), num)
    return Valor(None, num)

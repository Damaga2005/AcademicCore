# SPDX-License-Identifier: MIT
"""Impresion, latex y vista previa, en el bloque escindido de ``mvexpr.py``.

Spec: MATH_LAB ML-0 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``mvexpr_presentacion.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: superindice, text, pretty, latex, preview.
"""

from __future__ import annotations

import functools

from fractions import Fraction
from functools import lru_cache
from academic_core.errors import ValidationError
from academic_core.domain.circuits.mathlab.mvexpr_base import (MAX_TEXT)
from academic_core.domain.circuits.mathlab.expresiones_ast import (Add, Call, Const, Derivative, Div, Expr, Integral, Limit, Mul, Neg, Num, Pow, RealRoot, Root, RootSum, Sub, Sum, Sym, invalid, no_rule)
from academic_core.domain.circuits.mathlab.mvexpr_parser import (parse)


_PREC = {Add: 1, Sub: 1, Mul: 2, Div: 2, Neg: 3, Pow: 4}
_LATEX_FN = {
    "cot": r"\cot", "sec": r"\sec", "csc": r"\csc",
    "sin": r"\sin", "cos": r"\cos", "tan": r"\tan", "asin": r"\arcsen", "acos": r"\arccos",
    "atan": r"\arctan", "sinh": r"\operatorname{senh}", "cosh": r"\operatorname{cosh}",
    "tanh": r"\operatorname{tanh}", "coth": r"\operatorname{cothg}",
    "sech": r"\operatorname{sech}", "csch": r"\operatorname{csch}",
    "asinh": r"\operatorname{arcsenh}", "acosh": r"\operatorname{arccosh}",
    "atanh": r"\operatorname{arctanh}",
    "exp": r"\exp", "ln": r"\ln", "log10": r"\log_{10}",
    "log": r"\log", "abs": r"\left|", "sign": r"\operatorname{sgn}", "floor": r"\lfloor",
    "ceil": r"\rceil",
}
_PRETTY_FN = {
    "cot": "cotg", "sec": "sec", "csc": "cosec",
    "sin": "sen", "cos": "cos", "tan": "tan", "asin": "arcsen", "acos": "arccos",
    "atan": "arctan", "sinh": "senh", "cosh": "cosh", "tanh": "tanh",
    "coth": "cotgh", "sech": "sech", "csch": "cschg",
    "asinh": "arcsenh", "acosh": "arccosh", "atanh": "arctanh",
    "exp": "exp",
    "ln": "ln", "log10": "log₁₀", "log": "log", "abs": "|", "sign": "sgn",
    "floor": "⌊", "ceil": "⌉",
}
_SUP = {"0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
        "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹", "-": "⁻", "n": "ⁿ"}


def superindice(n) -> str:
    """−2 → ⁻², para escribir exponentes sueltos («Σ n⁻²») sin montar la potencia.

    Un número que no quepa en superíndice (o que no sea entero) se devuelve tal
    cual: es mejor un ``−2`` legible que un superíndice equivocado.
    """
    s = str(n)
    if s and all(c in _SUP for c in s) and len(s) <= 2:
        return "".join(_SUP[c] for c in s)
    return s


def _prec(e: Expr) -> int:
    if isinstance(e, (int, Fraction)):
        return 1 if e < 0 else (2 if Fraction(e).denominator != 1 else 5)
    if isinstance(e, Num):
        return 1 if e.value < 0 else (2 if e.value.denominator != 1 else 5)
    if isinstance(e, (Sym, Const)):
        return 5
    return _PREC.get(type(e), 5)


def _frac(v: Fraction) -> str:
    return str(v.numerator) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"


@functools.lru_cache(maxsize=32768)
def _print(e: Expr, power: str, style: str) -> str:
    def wrap(child: Expr, need: int, strict: bool = False) -> str:
        s = _print(child, power, style)
        p = _prec(child)
        return f"({s})" if p < need or (strict and p == need) else s

    if isinstance(e, (int, Fraction)):
        # exact_value() returns a bare Fraction; printing it must not raise. A bare
        # int is accepted for the same reason and not for symmetry's sake: `text(2)`
        # raising while `text(Fraction(2, 1))` returns "2" is the kind of asymmetry
        # that turns a caller's ordinary `0` into «no se sabe imprimir int» from
        # four frames away, which is exactly how a Taylor centre of 0 failed.
        return _frac(Fraction(e))
    if isinstance(e, Num):
        return _frac(e.value)
    if isinstance(e, Sym):
        return e.name
    if isinstance(e, Const):
        if style == "pretty":
            return {"pi": "π", "e": "e", "i": "i", "gamma": "γ", "oo": "∞"}.get(e.name, e.name)
        return e.name
    if isinstance(e, Neg):
        if style == "latex":
            return "-" + wrap(e.arg, 2)
        return "-" + wrap(e.arg, 2)
    if isinstance(e, Pow):
        base = wrap(e.base, 5)
        if style == "latex":
            return f"{base}^{{{_print(e.exponent, power, style)}}}"
        if style == "pretty" and isinstance(e.exponent, Num) and e.exponent.value.denominator == 1:
            digits = str(abs(int(e.exponent.value)))
            if all(d in _SUP for d in digits) and len(digits) <= 2:
                # the superscript minus: a plain "-" printed x^(-1) as «x-¹», which
                # reads as x minus one (found 2026-10-06)
                sign = "⁻" if e.exponent.value < 0 else ""
                return f"{base}{sign}{''.join(_SUP[d] for d in digits)}"
        return f"{base}{power}{wrap(e.exponent, 4 if power == '^' else 5)}"
    if isinstance(e, Root):
        inner = _print(e.radicand, power, style)
        if style == "latex":
            return rf"\sqrt[{e.degree}]{{{inner}}}" if e.degree != 2 else rf"\sqrt{{{inner}}}"
        if e.degree == 2:
            if style != "pretty":
                return f"sqrt({inner})"
            # «√x² + 1» reads as (√x²) + 1: a compound radicand keeps its
            # parentheses (found 2026-10-06). Un Call también: «√exp(1)» se
            # lee como √·exp·1, no como √(exp(1)) — los paréntesis que trae
            # la llamada no son los del radicando.
            if isinstance(e.radicand, (Sym, Num, Const)) and not (
                    isinstance(e.radicand, Num) and e.radicand.value.denominator != 1):
                return f"√{inner}"
            return f"√({inner})"
        return f"raiz({inner}, {e.degree})"
    if isinstance(e, Call):
        if e.name == "abs":
            if style == "text":
                # the canonical form must round-trip through parse(), and "|x|"
                # is not in the grammar, so the call form is kept here
                return f"abs({_print(e.args[0], power, style)})"
            # the bars already delimit the argument: «|(x - 1)|» is noise
            inner = _print(e.args[0], power, style)
            if style == "latex":
                return rf"\left|{inner}\right|"
            return f"|{inner}|"
        if e.name == "factorial" and len(e.args) == 1 and style == "pretty":
            dentro = _print(e.args[0], power, style)
            return f"{dentro}!" if isinstance(e.args[0], Sym) or dentro.isdigit() else f"({dentro})!"
        if e.name in ("floor", "ceil") and len(e.args) == 1 and style != "text":      # ⌊x/2⌋: el corchete se abre y se cierra
            dentro = _print(e.args[0], power, style)
            if style == "latex":
                return rf"\left\l{e.name}{dentro}\right\r{e.name}" if dentro.startswith("\\") else rf"\left\l{e.name} {dentro}\right\r{e.name}"
            return f"⌊{dentro}⌋" if e.name == "floor" else f"⌈{dentro}⌉"
        name = _LATEX_FN.get(e.name, e.name) if style == "latex" else (
            _PRETTY_FN.get(e.name, e.name) if style == "pretty" else e.name)
        args = ", ".join(_print(a, power, style) for a in e.args)
        if style == "latex" and e.name == "log" and len(e.args) == 2:
            return rf"\log_{{{_print(e.args[0], power, style)}}} {_print(e.args[1], power, style)}"
        if style == "pretty" and len(e.args) == 1 and isinstance(e.args[0], Call)                 and e.args[0].name == "abs":
            return f"{name}{args}"      # ln|x - 1|, como en la pizarra
        if style == "pretty" and e.name == "log" and len(e.args) == 2:
            return f"log_{_print(e.args[0], power, style)}({_print(e.args[1], power, style)})"
        return f"{name}({args})"
    if isinstance(e, Add):
        derecha = wrap(e.right, 1)
        if style == "pretty" and derecha.startswith("-"):
            # «t + -t²» se lee mal: en pantalla es «t - t²». Solo el primer término
            # de la derecha lleva el signo, así que quitarlo es exacto. «text» no se
            # toca: tiene que volver a leerse como el mismo árbol
            return f"{wrap(e.left, 1)} - {derecha[1:]}"
        return f"{wrap(e.left, 1)} + {derecha}"
    if isinstance(e, Sub):
        return f"{wrap(e.left, 1)} - {wrap(e.right, 1, strict=True)}"
    if isinstance(e, Mul):
        dot = "·" if style == "pretty" else "*"
        return f"{wrap(e.left, 2)}{dot}{wrap(e.right, 2)}"
    if isinstance(e, Div):
        # the denominator always needs its parentheses when it is a product,
        # otherwise "x^2/(3y)" would read as "x^2/3 * y"
        # a negated denominator too: x/(-(2*t^2)) printed «x/-2*t^2» reads back as
        # (x/−2)·t² (found 2026-10-06, it changed values inside _canon)
        den = wrap(e.right, 2, strict=True)
        if isinstance(e.right, Neg) and not den.startswith("("):
            den = f"({den})"
        return f"{wrap(e.left, 2)}/{den}"
    if isinstance(e, Integral):
        body = _print(e.integrand, power, style)
        lo = _print(e.lower, power, style) if e.lower is not None else None
        hi = _print(e.upper, power, style) if e.upper is not None else None
        if style == "pretty":
            bounds = f"[{lo},{hi}]" if lo is not None and hi is not None else ""
            return f"∫{bounds} {body} d{e.var}"
        if lo is None or hi is None:
            return f"integral({body}, {e.var})"
        return f"integral({body}, {e.var}, {lo}, {hi})"
    if isinstance(e, Limit):
        body, point = _print(e.expr, power, style), _print(e.point, power, style)
        side = e.side or ""
        if style == "pretty":
            # the side goes after the point: x -> 0+, never x+ -> 0
            return f"lím {e.var}→{point}{side} {body}"
        tail = f", '{side}'" if side else ""
        return f"limite({body}, {e.var}, {point}{tail})"
    if isinstance(e, Sum):
        body = _print(e.body, power, style)
        lo, hi = _print(e.lower, power, style), _print(e.upper, power, style)
        if style == "pretty":
            return f"Σ[{lo},{hi}]{e.var} {body}"
        return f"suma({body}, {e.var}, {lo}, {hi})"
    if isinstance(e, Derivative):
        body = _print(e.expr, power, style)
        order = max(e.order, 1)
        if style == "pretty":
            if order == 1:
                return f"d{body}/d{e.var}"
            num = "".join(_SUP[d] for d in str(order)) if all(d in _SUP for d in str(order)) else str(order)
            return f"d{num}{body}/d{e.var}{num}"
        tail = "" if order == 1 else f", {order}"
        return f"derivada({body}, {e.var}{tail})"
    if isinstance(e, RootSum):
        poly = _print(e.poli, power, style)
        body = _print(e.cuerpo, power, style)
        if style == "pretty":
            return f"Σ[{e.var}←{poly}=0] {body}"
        if style == "latex":
            return rf"\sum_{{{e.var}: {poly} = 0}} {body}"
        return f"raizsuma({poly}, {e.var}, {body})"
    if isinstance(e, RealRoot):
        poly = _print(e.poli, power, style)
        if style == "pretty":
            sub = "".join("₀₁₂₃₄₅₆₇₈₉"[int(d)] for d in str(e.indice))
            return f"raíz{sub}({poly})"
        if style == "latex":
            return rf"\operatorname{{raíz}}_{{{e.indice}}}({poly})"
        return f"raizpol({poly}, {e.var}, {e.indice})"
    raise no_rule(f"no se sabe imprimir {type(e).__name__}")


@lru_cache(maxsize=8192)
def _text_cached(e: Expr) -> str:
    out = _print(e, "^", "text")
    if len(out) > MAX_TEXT:
        raise invalid("EXPRESSION_LIMIT", f"la expresión crece a más de {MAX_TEXT} caracteres")
    return out


def text(e: Expr) -> str:
    """Canonical ASCII form. ``parse(text(e)) == e`` for every node type.

    A bare ``int``/``Fraction`` is printed as well, and that is a contract rather
    than an accident: ``exact_value`` returns a ``Fraction``, so printing the answer
    of ``exact_value`` with ``text`` is a round trip the test suite performs on every
    exact value the engine produces. Refusing it here would have been tidier and
    wrong.
    """
    return _text_cached(e)


def pretty(e: Expr) -> str:
    """Unicode notation for the preview panel (§5.1)."""
    out = _print(e, "^", "pretty")
    if len(out) > MAX_TEXT:
        raise invalid("EXPRESSION_LIMIT", f"la expresión crece a más de {MAX_TEXT} caracteres")
    return out


def latex(e: Expr) -> str:
    """LaTeX para KaTeX: delega en ``latex_expr`` (Fase 2, tanda MathLab-A).

    El estilo ``"latex"`` de ``_print`` se conserva solo por compatibilidad interna;
    producía LaTeX que KaTeX rechaza (``\\arcsen``) y no tenía llamadores.
    """
    from academic_core.domain.circuits.mathlab import latex_expr

    return latex_expr.latex(e)


def preview(source: str) -> str:
    """Live preview for the formula editor: canonical form or a Spanish error.

    Never raises: the editor shows the message under the field (§5.1).
    """
    try:
        return pretty(parse(source))
    except ValidationError as exc:
        return f"⚠ {exc.message}"

# SPDX-License-Identifier: MIT
"""Una variable que toma unos pocos valores, dada por su tabla: media, varianza, desviación, F(x) y la probabilidad que falte."""

from __future__ import annotations

import math
import re
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast as A
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import polinomios_multivariables as PM
from academic_core.domain.circuits.mathlab import valores_exactos
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import AcademicCoreError, UnsupportedError, ValidationError


def _malo(t: str) -> ValidationError:
    return ValidationError("BAD_INPUT: " + t)


def _q(v: object, que: str) -> Fraction:
    try:
        return Fraction(str(v).strip().replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise _malo(f"{que} tiene que ser un número: «{v}»") from None


def _probabilidades(crudas: list[object], trace: Trace) -> tuple[list[Fraction], str, Fraction | None]:
    """Las probabilidades; si llevan una letra (k, 2k, 1/2 − k), sale de que suman 1."""
    exprs = []
    for p in crudas:
        try:
            exprs.append(mvexpr_parser.parse(str(p).strip().replace(",", ".")))
        except AcademicCoreError:
            raise _malo(f"no se entiende la probabilidad «{p}»") from None
    letras = sorted(set().union(*(mvexpr_walk.variables(e) for e in exprs)))
    if len(letras) > 1:
        raise UnsupportedError("UNSUPPORTED: con dos probabilidades sin saber hace falta otro dato, además de que suman 1")
    if not letras:
        return [_q(p, "cada probabilidad") for p in crudas], "", None
    k = letras[0]
    a = b = Fraction(0)
    partes = []
    for e in exprs:
        p = PM.as_poly(e)
        if p is None or any(m not in ((), ((k, 1),)) for m in p):
            raise UnsupportedError(f"UNSUPPORTED: {k} solo puede salir multiplicada por números")
        partes.append((Fraction(p.get(((k, 1),), 0)), Fraction(p.get((), 0))))
        a, b = a + partes[-1][0], b + partes[-1][1]
    if not a:
        raise _malo(f"{k} se va al sumar: no se puede despejar")
    valor = (1 - b) / a
    trace.regla("discreta.falta", f"{k} = {valor}", why="todas las probabilidades suman 1")
    return [u * valor + v for u, v in partes], k, valor


def calcula(valores: list[object], probabilidades: list[object], suceso: str = "", trace: Trace | None = None) -> dict[str, str]:
    trace = trace if trace is not None else Trace()
    x = [_q(v, "cada valor") for v in valores]
    if len(x) != len(probabilidades) or not x:
        raise _malo("hace falta una probabilidad por cada valor")
    if len(set(x)) != len(x):
        raise _malo("hay un valor repetido")
    trace.metodo("discreta.tabla", "E[X] = Σ x·P(X = x) y Var X = E[X²] − E[X]²", why="la media pesa cada valor con su probabilidad; la varianza, lo que se aparta de ella")
    p, letra, valor = _probabilidades(probabilidades, trace)
    if any(not 0 <= q <= 1 for q in p):
        raise _malo("alguna probabilidad sale negativa o mayor que 1" + (f" con {letra} = {valor}" if letra else ""))
    if sum(p) != 1:
        raise _malo(f"las probabilidades suman {sum(p)}, y tienen que sumar 1")
    media = sum((a * b for a, b in zip(x, p, strict=True)), Fraction(0))
    m2 = sum((a * a * b for a, b in zip(x, p, strict=True)), Fraction(0))
    var = m2 - media**2
    if var != sum(((a - media) ** 2 * b for a, b in zip(x, p, strict=True)), Fraction(0)):
        raise ValidationError("DISCREPANT: las dos fórmulas de la varianza no coinciden")
    trace.regla("discreta.momentos", f"E[X] = {media}; E[X²] = {m2}; Var X = {m2} − ({media})² = {var}")
    out: dict[str, str] = {}
    if suceso:
        out[suceso] = str(_suceso(suceso, x, p))
    if letra:
        out[letra] = str(valor)
    raiz = valores_exactos.exactos(A.Root(2, A.Num(var)))
    out |= {"E[X]": str(media), "Var X": str(var), "Desviación típica": "0" if not var else str(Fraction(math.isqrt(var.numerator), math.isqrt(var.denominator))) if _cuadrado(var) else f"{mvexpr_presentacion.pretty(raiz)} ≈ {math.sqrt(var):.10g}"}
    acumulada, trozos = Fraction(0), []
    for a, b in sorted(zip(x, p, strict=True)):
        acumulada += b
        trozos.append(f"{acumulada} desde {a}")
    out["F(x)"] = "0 al principio, " + ", ".join(trozos)
    return out


def _cuadrado(v: Fraction) -> bool:
    return math.isqrt(v.numerator) ** 2 == v.numerator and math.isqrt(v.denominator) ** 2 == v.denominator


def _suceso(texto: str, x: list[Fraction], p: list[Fraction]) -> Fraction:
    from academic_core.domain.circuits.mathlab import probabilidad_intervalos

    if m := re.fullmatch(r"P\(\s*X\s*=\s*([^|]+)\)", texto):
        v = _q(m[1], "el valor")
        return sum((b for a, b in zip(x, p, strict=True) if a == v), Fraction(0))
    dentro, dado = probabilidad_intervalos.lee_suceso(texto)

    def en(i: probabilidad_intervalos.Intervalo, v: Fraction) -> bool:
        return (i.lo is None or v > i.lo or i.lo_cerrado and v == i.lo) and (i.hi is None or v < i.hi or i.hi_cerrado and v == i.hi)

    abajo = sum((b for a, b in zip(x, p, strict=True) if dado is None or en(dado, a)), Fraction(0))
    if not abajo:
        raise _malo("lo que se da por sabido tiene probabilidad 0")
    return sum((b for a, b in zip(x, p, strict=True) if en(dentro, a) and (dado is None or en(dado, a))), Fraction(0)) / abajo


__all__ = ["calcula"]

# SPDX-License-Identifier: MIT
"""Ayudas de los tests de validacion: evalua/resuelve con el Math Lab del MOTOR (no es un modulo de pruebas; el nombre empieza por «_»)."""
from __future__ import annotations

import re
from fractions import Fraction

import academic_core.domain.circuits.mathlab as ML
from academic_core.domain.circuits.mathlab import mvexpr as mx


def calc(op, entrada, sellos=("verificado", "solo_numerico")):
    r = ML.calcular(ML.Peticion(op, entrada))
    assert r.sello.verdict in sellos, (op, entrada, r.sello)
    return r


def _num(txt):
    txt = txt.strip()
    if "≈" in txt:
        txt = txt.replace("−", "-")
        m = re.search(r"≈\s*([-+0-9.eE]+)(?:\s*([+-])\s*([0-9.eE]+)·i)?\s*$", txt)
        return complex(float(m.group(1)), (1 if m.group(2) != "-" else -1) * float(m.group(3) or 0))
    txt = txt.replace("·", "*")
    return complex(float(Fraction(txt))) if re.fullmatch(r"-?[0-9/.]+", txt) else complex(mx.evaluate(mx.parse(txt), {}))


def ev(expr) -> complex:
    """Valor de una expresion numerica por el evaluador del Math Lab (exacta; con ≈ si no es racional)."""
    r = calc("complejo", expr)
    if r.aproximado is not None:
        return complex(r.aproximado)
    return _num(r.exacto if isinstance(r.exacto, str) else str(r.exacto))


def evr(expr) -> float:
    return ev(expr).real


def resuelve(ecuacion, var=None):
    """Raices reales de una ecuacion en una incognita, ordenadas."""
    r = calc("resolver", {"ecuacion": ecuacion, "var": var} if var else ecuacion, sellos=("verificado",))
    out = []
    for t in r.exacto:
        t = t.split("=", 1)[1] if "=" in t and var else t
        out.append(_num(t).real)
    return sorted(out)


def derivada(expr, var, en):
    r = calc("derivar", {"expr": expr, "var": var}, sellos=("verificado",))
    return mx.valor_real(mx.parse(r.exacto.replace("·", "*").replace("²", "^2")), en)


def evq(expr) -> Fraction:
    """Valor EXACTO (racional) de una expresion por el Math Lab; falla si el resultado no es racional."""
    r = calc("complejo", expr)
    t = r.exacto if isinstance(r.exacto, str) else str(r.exacto)
    if "≈" in t or "√" in t or "π" in t:
        raise AssertionError(f"el resultado no es racional: {t}")
    return Fraction(t)

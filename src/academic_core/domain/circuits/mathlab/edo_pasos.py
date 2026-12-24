# SPDX-License-Identifier: MIT
"""Cómo se escriben los pasos de una ecuación diferencial: una frase, su fórmula y los nombres de la función y la variable que puso quien pregunta."""

from __future__ import annotations

import dataclasses
import re

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import mvexpr_presentacion

_ABC = "A-Za-zÀ-ÖØ-öø-ÿΑ-ω"


def tex(plantilla: str, **trozos) -> str:
    """La plantilla con ``<nombre>`` cambiado por la fórmula de cada expresión, o ``""`` si alguna no se puede escribir."""
    out = plantilla
    for nombre, e in trozos.items():
        t = e if isinstance(e, str) else LX.latex_o_vacio(e)
        if not t:
            return ""
        out = out.replace(f"<{nombre}>", t)
    return out


def texto(plantilla: str, **trozos) -> str:
    """Lo mismo en texto, para copiar los pasos."""
    for nombre, e in trozos.items():
        plantilla = plantilla.replace(f"<{nombre}>", e if isinstance(e, str) else mvexpr_presentacion.text(e))
    return plantilla


def paso(trace, regla: str, frase: str, formula: str, plano: str = "", why: str = "", **trozos) -> None:
    trace.regla(regla, frase, after=texto(plano or formula, **trozos), latex=tex(formula, **trozos), why=why)


def numero(c) -> str:
    """Un racional en LaTeX: −3/2 → -\\frac{3}{2}."""
    return str(c) if c.denominator == 1 else rf"{'-' if c < 0 else ''}\frac{{{abs(c.numerator)}}}{{{c.denominator}}}"


def polinomio(coefs: list, x: str = r"\lambda") -> str:
    """[2, 3, 1] → λ² + 3λ + 2, en LaTeX."""
    out = ""
    for k in range(len(coefs) - 1, -1, -1):
        c = coefs[k]
        if not c:
            continue
        a = abs(c)
        numero = "" if a == 1 and k else str(a) if a.denominator == 1 else rf"\frac{{{a.numerator}}}{{{a.denominator}}}"
        out += (" - " if c < 0 else " + " if out else "") + numero + ("" if k == 0 else x if k == 1 else f"{x}^{{{k}}}")
    return out.strip() or "0"


def con_nombre(texto_: str, funcion: str) -> str:
    """La «y» de una fórmula con el nombre de verdad de la función; la conjunción «y» se queda."""
    return re.sub(rf"(?<![{_ABC}\\])y(?=['′″‴’(²³^_·)/⁽]|\s*[=≠]|₀)|(?<=[·*(=+−/])y(?![{_ABC} ])|(?<=[=+\-−·] )y(?![{_ABC}])", funcion, texto_)


def renombra(trace, funcion: str) -> None:
    for i, s in enumerate(trace.steps):
        trace.steps[i] = dataclasses.replace(
            s, label=con_nombre(s.label, funcion), after=con_nombre(s.after, funcion), why=con_nombre(s.why, funcion),
            latex=re.sub(rf"(?<![{_ABC}\\])y(?![{_ABC}])", funcion, s.latex))


__all__ = ["tex", "texto", "paso", "polinomio", "con_nombre", "renombra"]

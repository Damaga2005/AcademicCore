# SPDX-License-Identifier: MIT
"""Desarrollo guiado de un resultado: datos → fórmula → cálculo → resultados → comprobación.

No recalcula nada: ordena lo que ya hay (la entrada, el catálogo de fórmulas, la traza del
motor, los valores y el sello). Se construye solo cuando alguien lo pide.
"""

from __future__ import annotations

from typing import Any

from academic_core.domain.circuits.mathlab.trace import METODO, REGLA, VERIFICACION, Trace
from academic_core.domain.circuits.physics.formulas import FORMULAS

#: elementos de una lista que se escriben antes de resumir el resto
MAX_ELEMENTOS = 8


def corto(valor: Any) -> str:
    if isinstance(valor, bool):
        return "sí" if valor else "no"
    if isinstance(valor, float):
        return f"{valor:.6g}"
    if isinstance(valor, complex):
        return f"{valor.real:.6g}{valor.imag:+.6g}j"
    if isinstance(valor, dict):
        partes = [f"{k}: {corto(v)}" for k, v in list(valor.items())[:MAX_ELEMENTOS]]
        if len(valor) > MAX_ELEMENTOS:
            partes.append(f"… ({len(valor)} en total)")
        return "{" + ", ".join(partes) + "}"
    if isinstance(valor, (list, tuple)):
        partes = [corto(v) for v in valor[:MAX_ELEMENTOS]]
        if len(valor) > MAX_ELEMENTOS:
            partes.append(f"… ({len(valor)} en total)")
        return "[" + ", ".join(partes) + "]"
    return str(valor)


def latex_de(formulas: tuple[str, ...]) -> str:
    if len(formulas) == 1:
        return formulas[0]
    return r"\begin{gathered}" + r"\\".join(formulas) + r"\end{gathered}"


def desarrollo(operacion: str, entrada: dict[str, Any], traza: Trace, valores: dict[str, Any],
               unidades: dict[str, str], sello: Any) -> Trace:
    """Traza nueva con los pasos de ``traza`` enmarcados; ``traza`` no se modifica."""
    guiada = Trace(level=traza.level)
    if entrada:
        guiada.add(REGLA, "fisica.guia.datos", "Datos del problema",
                   after="; ".join(f"{k} = {corto(v)}" for k, v in entrada.items()))
    formulas = FORMULAS.get(operacion)
    if formulas:
        guiada.add(METODO, "fisica.guia.formula", "Fórmulas que se aplican", latex=latex_de(formulas),
                   why="Relaciones generales de este cálculo, antes de sustituir los datos.")
    guiada.steps.extend(traza.steps)
    if valores:
        lineas = []
        for clave, valor in valores.items():
            unidad = (unidades[clave] if clave in unidades else "")
            lineas.append(f"{clave} = {corto(valor)}{' ' + unidad if unidad not in ('', '—') else ''}")
        guiada.add(REGLA, "fisica.guia.resultados", "Resultados", after="; ".join(lineas))
    if sello is not None:
        guiada.add(VERIFICACION, "fisica.guia.comprobacion", "Comprobación",
                   after=f"{sello.method}: {sello.detail}" if sello.detail else str(sello.method),
                   why="Resultado del segundo camino de verificación de la operación.")
    return guiada

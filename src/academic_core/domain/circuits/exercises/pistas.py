# SPDX-License-Identifier: MIT
"""CI-13 ola 10: pistas graduadas de un objetivo (§15.4.3, punto 5; §16).

Tres niveles, cada uno más revelador que el anterior:

1. **método**: la ``pista`` que el autor escribió para el objetivo (la de la
   plantilla, si es generado). Si no hay, lo dice: no se inventa una.
2. **valor esperado** del objetivo (en la unidad del objetivo; para los tipos
   no numéricos, la respuesta esperada).
3. **solución**: la cadena de pasos hasta ese objetivo con su fórmula y su
   valor (numéricos) o la respuesta esperada (resto).

En modo ``examen`` no hay pistas (§10.24): se rehúsa. Determinista: ningún
modelo de lenguaje interviene (§15.4). Un nivel pedido no se «gasta» ni resta
puntos aquí: lo que cuesta una pista es decisión de quien llama.
"""

from __future__ import annotations

from academic_core.domain.circuits.exercises.corrector import MODOS
from academic_core.domain.circuits.exercises.ejercicio import Ejercicio, Objetivo

NIVELES = (1, 2, 3)


class PistaDenegada(ValueError):
    pass


def _esperado(o) -> str:
    if isinstance(o, Objetivo):
        return o.muestra(o.referencia)
    return o.corrige("", {}).esperado


def pista(ej: Ejercicio, objetivo_id: str, nivel: int, modo: str = "estudio") -> str:
    if modo not in MODOS:
        raise PistaDenegada(f"modo desconocido {modo!r}")
    if modo == "examen":
        raise PistaDenegada("en modo examen no hay pistas")
    if nivel not in NIVELES:
        raise PistaDenegada(f"nivel de pista {nivel!r}: 1 (método), 2 (valor) o 3 (solución)")
    try:
        o = ej.objetivo(objetivo_id)
    except KeyError:
        raise PistaDenegada(f"objetivo {objetivo_id!r} desconocido") from None
    if nivel == 1:
        return o.pista or "Este objetivo no tiene pista de método."
    if nivel == 2:
        return f"{objetivo_id}: {_esperado(o)}"
    pasos = []
    for p in ej.objetivos:
        linea = f"{p.id}: "
        if isinstance(p, Objetivo) and p.formula is not None:
            linea += f"{p.formula.source} → "
        pasos.append(linea + _esperado(p))
        if p.id == objetivo_id:
            break
    return "\n".join(pasos)

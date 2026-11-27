# SPDX-License-Identifier: MIT
"""Fachada del laboratorio de Diseño Digital (Anexo C), sin Qt.

Convierte texto del alumno en resultados listos para mostrar: la reducción
algebraica con sus pasos (DL-1), la tabla de verdad y la corrección de un paso
propuesto (modo asistido). Los pasos se escriben con los **símbolos que usó el
alumno** (notación de origen, DL-0). Los errores llegan como ``ValidationError``
con mensaje en español; la UI no inventa mensajes.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.digital.boolean import (
    Notacion,
    parse_con_notacion,
    sigma_texto,
    to_text,
    truth_table,
    variables,
)
from academic_core.domain.digital.boolean.laws import LEYES
from academic_core.domain.digital.boolean.rewrite import (
    NO_OFRECIDAS,
    PasoAlgebra,
    comprobar_paso,
    formatear_paso,
)
from academic_core.domain.digital.boolean.simplify import simplificar

OBJETIVOS = (("sop", "Suma de productos (SOP)"), ("pos", "Producto de sumas (POS)"))


@dataclass(frozen=True)
class PasoVista:
    numero: int
    ley: str
    resumen: str        # una línea: «ley → expresión»
    detalle: str        # bloque de §4.6
    antes: str
    despues: str
    subtermino: str


@dataclass(frozen=True)
class ReduccionVista:
    original: str
    final: str
    sello: str
    pasos: tuple[PasoVista, ...]
    avisos: tuple[str, ...]
    minterminos: str
    parcial: bool


def _pasos(pasos: list[PasoAlgebra], notacion: Notacion) -> tuple[PasoVista, ...]:
    n = len(pasos)
    out = []
    for i, p in enumerate(pasos, 1):
        def T(e):
            return to_text(e, notacion=notacion)
        out.append(PasoVista(i, p.ley.nombre, f"{i}. {p.ley.nombre}: {T(p.despues)}",
                             formatear_paso(p, i, n, notacion=notacion), T(p.antes),
                             T(p.despues), T(p.sub_antes)))
    return tuple(out)


def reducir(texto: str, objetivo: str = "sop") -> ReduccionVista:
    """Reduce la expresión escrita por el alumno, con pasos verificados."""
    expr, nota = parse_con_notacion(texto)
    r = simplificar(expr, objetivo)
    res = r.resultado_contrato()
    names = variables(expr)
    mts = sigma_texto(truth_table(expr, names).minterms()) if names else ""
    return ReduccionVista(texto, to_text(r.final, notacion=nota), res.sello.as_text(),
                          _pasos(r.pasos, nota), tuple(r.avisos), mts, r.parcial)


def leyes_para_elegir() -> tuple[tuple[str, str], ...]:
    """(id, «Nombre: enunciado») de las leyes que el modo asistido ofrece."""
    return tuple((ley.id, f"{ley.nombre}: {ley.enunciado}") for ley in LEYES
                 if ley.id not in NO_OFRECIDAS)


def corregir_paso(antes: str, despues: str, ley_id: str | None = None) -> tuple[bool, str]:
    """(válido, mensaje) para el paso que propone el alumno (§4.5)."""
    v = comprobar_paso(antes, despues, ley_id or None)
    return v.valido, v.mensaje

# SPDX-License-Identifier: MIT
"""CI-14 (§16.1): adaptador de las trazas E0 (``ExecutionTrace``) a ``Explicable``.

Vive en la capa de aplicación porque el dominio de circuitos **no** importa la capa de trazas E0
(«los motores nunca importan la capa de trazas»); es presentación sobre una traza ya hecha: copia y
da formato, no recalcula.
"""

from __future__ import annotations

from academic_core.application.explain_render import show_value
from academic_core.domain.circuits.tutor.explicable import (
    NINGUNO, NO_VERIFICADO, NUMERICO, VERIFICADO, Explicable, ExplicableInvalido, PasoE, ResultadoE, SelloE,
)
from academic_core.domain.execution import EventKind, verification_kind


def desde_e0(trace) -> Explicable:
    """``ExecutionTrace`` (E0): STEP/VALUE/DECISION/WARNING/CHECK en orden."""
    pasos = []
    for e in trace.events:
        if e.kind in (EventKind.INPUT, EventKind.NORMALIZATION):
            continue
        k = len(pasos) + 1
        if e.kind is EventKind.CHECK:
            c = e.check
            pasos.append(PasoE(k, "CHECK", trace.operation, e.title,
                               "", f"{c.status.value}: obtenido {show_value(c.actual)}, "
                               f"esperado {show_value(c.expected)}", "", e.why or "", "", (),
                               c.detail or ""))
            continue
        despues = show_value(e.result) if e.result is not None else "; ".join(
            f"{n} = {show_value(v)}" for n, v in e.values[:6])
        fase = {"STEP": "SOLVE", "VALUE": "FORMULATE", "DECISION": "CHOOSE_METHOD",
                "WARNING": "ASSUME", "RESULT": "RESULT", "ERROR": "RESULT"}.get(e.kind.value, "SOLVE")
        pasos.append(PasoE(k, fase, trace.operation, e.title, "", despues, e.formula or "",
                           e.why or ""))
    if not pasos:
        raise ExplicableInvalido("la traza E0 no trae pasos")
    res = []
    if trace.result is not None:
        res.append(ResultadoE("resultado", show_value(trace.result), trace.result.unit,
                              show_value(trace.result)))
    kinds = [verification_kind(e.check) for e in trace.checks()]
    v = trace.verification.status.value
    if v == "PASS":
        sello = SelloE(VERIFICADO if "SYMBOLIC" in kinds else NUMERICO,
                       "comprobaciones de la traza E0",
                       f"{trace.verification.checks} comprobaciones, 0 fallidas")
    elif v == "FAIL":
        sello = SelloE(NO_VERIFICADO, "comprobaciones de la traza E0",
                       f"{trace.verification.failed} de {trace.verification.checks} fallaron")
    else:
        sello = SelloE(NINGUNO, "", "la traza no trae comprobaciones aplicables")
    return Explicable("e0", trace.operation, trace.operation, trace.operation, tuple(pasos),
                      tuple(res), (), sello, "", (), trace.digest(), ())



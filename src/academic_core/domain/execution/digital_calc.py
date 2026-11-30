# SPDX-License-Identifier: MIT
"""E0 de las calculadoras del laboratorio (DL-7, §12.1 ``digital.calc.*``).

``explicar_calculo(cid, valores, ejecutar)`` ejecuta la calculadora **una vez** (``ejecutar()``
devuelve su ``Resultado`` de DL-6) y anota lo que produjo: los pasos, los avisos, el valor y la
verificación por su segundo camino. La traza no rehace el cálculo ni inventa pasos.

- **INPUT**: cada campo (``v.<clave>``) como texto y el contexto (p. ej. el digest del diseño
  para las calculadoras que trabajan sobre el circuito).
- **STEP** por paso (hasta ``MAX_PASOS``, lo demás con aviso), **WARNING** por aviso.
- **RESULT**: el valor.
- **CHECK**: la verificación de la calculadora por otro método (``Resultado.verificado``):
  PASS, FAIL o ``NOT_APPLICABLE`` si no tiene segundo camino. Es la misma comprobación que el
  sello de la pestaña, registrada tal cual; su independencia es la que declara DL-6.

``reproducir_calculo(traza, ejecutar_por_id)`` vuelve a calcular desde las entradas
(``ejecutar_por_id(cid, valores, contexto)``); con ``replay`` de E0 se comparan.
"""

from __future__ import annotations

from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
    _invalid,
)
from academic_core.errors import AcademicCoreError

PREFIJO = "digital.calc."
MAX_PASOS = 400


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _corta(t: str) -> str:
    t = str(t)
    return t if len(t) <= 500 else t[:497] + "…"


def explicar_calculo(cid: str, valores: dict, ejecutar, contexto=()) -> ExecutionTrace:
    rec = TraceRecorder(PREFIJO + cid)
    ids = [rec.input(f"v.{k}", _txt(v), f"Campo {k}") for k, v in sorted(valores.items())]
    ids += [rec.input(k, _txt(v), f"Contexto {k}") for k, v in contexto]
    try:
        r = ejecutar()
    except AcademicCoreError as exc:
        rec.fail(exc, "La calculadora rechazó los datos", refs=tuple(ids))
        return rec.finish()
    prev = ids[-1] if ids else None
    for p in r.pasos[:MAX_PASOS]:
        prev = rec.event(EventKind.STEP, _corta(p), refs=(prev,) if prev else ())
    if len(r.pasos) > MAX_PASOS:
        rec.event(EventKind.WARNING, "Pasos no detallados", refs=(prev,) if prev else (),
                  why=f"Se detallan {MAX_PASOS} de {len(r.pasos)} pasos.")
    for a in r.avisos:
        rec.event(EventKind.WARNING, _corta(a), refs=(prev,) if prev else ())
    res = rec.event(EventKind.RESULT, _corta(f"{r.titulo}: {r.valor}"), refs=(rec.last,),
                    values=(("valor", _txt(r.valor)),), result=_txt(r.valor))
    metodo = r.metodo or "sin segundo camino"
    rec.check(f"verificación por otro método ({_corta(metodo)})",
              _txt({True: "coincide", False: "discrepa", None: "sin segundo camino"}[r.verificado]),
              _txt("coincide"), r.verificado, refs=(res,))
    return rec.finish()


def reproducir_calculo(traza: ExecutionTrace, ejecutar_por_id) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or not traza.operation.startswith(PREFIJO):
        raise _invalid("INVALID_TRACE", "no es una traza de calculadora del laboratorio")
    cid = traza.operation[len(PREFIJO):]
    valores = {k[2:]: v.text for k, v in traza.inputs if k.startswith("v.")}
    contexto = tuple((k, v.text) for k, v in traza.inputs if not k.startswith("v."))
    return explicar_calculo(cid, valores, lambda: ejecutar_por_id(cid, valores, contexto), contexto)

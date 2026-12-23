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

from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import recorta as _recorta
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
    _invalid,
)
from academic_core.errors import AcademicCoreError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "ex.calc.calculadora_rechazo_datos": "La calculadora rechazó los datos",
    "ex.calc.sin_segundo_camino": "sin segundo camino",
    "ex.calc.verificacion_otro_metodo": "verificación por otro método ({v})",
    "ex.calc.no_traza_calculadora_laboratorio": "no es una traza de calculadora del laboratorio",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.calc.a.pasos_no_detallados": "Pasos no detallados",
    "ex.calc.a.detallan_pasos": "Se detallan {max_pasos} de {n} pasos.",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.calc.b.campo": "Campo {k}",
    "ex.calc.b.contexto": "Contexto {k}",
}
registrar(TEXTOS)

PREFIJO = "digital.calc."
MAX_PASOS = 400


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _corta(t: str) -> str:
    t = t if isinstance(t, str) else str(t)          # un Mensaje sigue siendo Mensaje
    return _recorta(t)


def explicar_calculo(cid: str, valores: dict, ejecutar, contexto=()) -> ExecutionTrace:
    rec = TraceRecorder(PREFIJO + cid)
    ids = [rec.input(f"v.{k}", _txt(v), _m("ex.calc.b.campo", k=_v(k))) for k, v in sorted(valores.items())]
    ids += [rec.input(k, _txt(v), _m("ex.calc.b.contexto", k=_v(k))) for k, v in contexto]
    try:
        r = ejecutar()
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.calc.calculadora_rechazo_datos"), refs=tuple(ids))
        return rec.finish()
    prev = ids[-1] if ids else None
    for p in r.pasos[:MAX_PASOS]:
        prev = rec.event(EventKind.STEP, _corta(p), refs=(prev,) if prev else ())
    if len(r.pasos) > MAX_PASOS:
        rec.event(EventKind.WARNING, _m("ex.calc.a.pasos_no_detallados"), refs=(prev,) if prev else (),
                  why=_m("ex.calc.a.detallan_pasos", max_pasos=_v(MAX_PASOS), n=_v(len(r.pasos))))
    for a in r.avisos:
        rec.event(EventKind.WARNING, _corta(a), refs=(prev,) if prev else ())
    res = rec.event(EventKind.RESULT, _corta(_junto(r.titulo, ": ",
                                                    r.valor if isinstance(r.valor, str) else str(r.valor))), refs=(rec.last,),
                    values=(("valor", _txt(r.valor)),), result=_txt(r.valor))
    metodo = r.metodo or _m("ex.calc.sin_segundo_camino")
    rec.check(_m("ex.calc.verificacion_otro_metodo", v=_v(_corta(metodo))),
              _txt({True: "coincide", False: "discrepa", None: _m("ex.calc.sin_segundo_camino")}[r.verificado]),
              _txt("coincide"), r.verificado, refs=(res,))
    return rec.finish()


def reproducir_calculo(traza: ExecutionTrace, ejecutar_por_id) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or not traza.operation.startswith(PREFIJO):
        raise _invalid("INVALID_TRACE", _m("ex.calc.no_traza_calculadora_laboratorio"))
    cid = traza.operation[len(PREFIJO):]
    valores = {k[2:]: v.text for k, v in traza.inputs if k.startswith("v.")}
    contexto = tuple((k, v.text) for k, v in traza.inputs if not k.startswith("v."))
    return explicar_calculo(cid, valores, lambda: ejecutar_por_id(cid, valores, contexto), contexto)

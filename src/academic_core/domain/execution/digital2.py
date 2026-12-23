# SPDX-License-Identifier: MIT
"""E0 de la simulación del motor ampliado (DL-5) con causas (DL-7): operación ``digital.simulate``.

``explicar_simulacion(circuito, hasta)`` ejecuta el ``Simulador`` de DL-5 **una vez** con el
registro de causas (``digital2.pasos.historia``) y anota solo hechos de ese registro:

- **INPUT**: digest del circuito ``digital-circuit/2`` y el horizonte.
- **VALUE**: el circuito declarado (redes, puertas, estímulos); resumido si es grande.
- **STEP** por cada cambio de red (hasta ``MAX_DETALLE``): título y porqué con las plantillas
  de ``pasos.explicar``; ``refs`` al paso que lo causó (y a la puerta que lo pone).
- **RESULT**: digest de la traza ``digital-trace/2`` y número de eventos.
- **CHECK**:
  - la historia repuesta paso a paso da, al final de cada instante, lo mismo que la traza
    (``Traza.valor_en``), que el motor guarda por otro camino;
  - las entradas registradas en cada evento de puerta coinciden con el estado de la historia
    justo después del paso causa (o con el arranque);
  - registrar no altera la simulación (otra ejecución sin registro da el mismo digest);
  - el circuito vuelve igual de su JSON.

``reproducir(traza, circuito)`` exige el mismo digest de circuito y vuelve a ejecutar; ``replay``
de E0 compara las dos trazas. El motor F8-Q no se usa ni se toca.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.digital.digital2.motor import (
    Circuito,
    Simulador,
    circuito_a_json,
    circuito_desde_json,
    circuito_digest,
    tiempo,
)
from academic_core.domain.digital.digital2.pasos import explicar, historia
from academic_core.domain.digital.mensajes import Compuesto as _Compuesto
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import palabra as _palabra
from academic_core.domain.digital.mensajes import partir_lineas as _partir_lineas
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
    "ex.d2.explicar_simulacion_necesita_circuito": "explicar_simulacion necesita un Circuito de DL-5",
    "ex.d2.horizonte_vacio_hasta_agotar": "Horizonte (vacío: hasta agotar los eventos)",
    "ex.d2.simulacion_dirigida_eventos_motor": "Simulación dirigida por eventos (motor DL-5)",
    "ex.d2.orden_canonico_tiempo_secuencia": "Orden canónico (tiempo, secuencia); cada evento guarda el evento durante "
                                             "cuyo proceso se programó y las entradas con que se calculó.",
    "ex.d2.detallan_cambios_traza_completa": "Se detallan {max_detalle} de {n} cambios; la traza completa está en "
                                             "digital-trace/2 (digest del resultado).",
    "ex.d2.simulacion_cambios_red": "Simulación con {n} cambios de red",
    "ex.d2.entradas_cada_evento_estado": "entradas de cada evento = estado tras su causa",
    "ex.d2.simulacion_sin_registro_mismo": "simulación sin registro: mismo digest",
    "ex.d2.circuito_tras_ida_vuelta": "circuito tras ida y vuelta JSON",
    "ex.d2.no_traza": "no es una traza {operation}",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.d2.a.circuito_digital_circuit_2": "Circuito digital-circuit/2",
    "ex.d2.a.puerta_tplh_tphl": "Puerta {id}: {tipo}({v}) → {salida}, tplh {tplh}, tphl {tphl}, {modelo}",
    "ex.d2.a.circuito_resumido": "Circuito resumido",
    "ex.d2.a.describen_elementos": "Se describen {max_circuito} de {n} elementos.",
    "ex.d2.a.simulacion_detuvo": "La simulación se detuvo",
    "ex.d2.a.cambios_no_detallados": "Cambios no detallados",
    "ex.d2.a.historia_repuesta_digital_trace": "historia repuesta = digital-trace/2 en cada instante",
    "ex.d2.a.circuito_no_traza_digest": "el circuito no es el de la traza (digest distinto)",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.d2.b.estimulo": "Estímulo {id} → {red}: ",
    "ex.d2.b.pasos": "pasos {v}",
}
registrar(TEXTOS)

OPERATION = "digital.simulate"
MAX_DETALLE = 512
MAX_CIRCUITO = 96


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _t(x: Decimal) -> TraceValue:
    return TraceValue.of_number(x, "", ())


def _corta(texto: str) -> str:
    return _recorta(texto)


def explicar_simulacion(circuito: Circuito, hasta=None, nombres: dict | None = None) -> ExecutionTrace:
    if not isinstance(circuito, Circuito):
        raise _invalid("INVALID_INPUT", _m("ex.d2.explicar_simulacion_necesita_circuito"))
    rec = TraceRecorder(OPERATION)
    dig = circuito_digest(circuito)
    ins = [rec.input("circuit_digest", _txt(dig), _m("ex.d2.a.circuito_digital_circuit_2")),
           rec.input("hasta", _txt("" if hasta is None else format(tiempo(hasta, "hasta").normalize(), "f")),
                     _m("ex.d2.horizonte_vacio_hasta_agotar"))]
    conductor_ev: dict[str, str] = {}
    elementos = [*sorted(circuito.puertas.values(), key=lambda p: p.id),
                 *sorted(circuito.estimulos.values(), key=lambda e: e.id)]
    for el in elementos[:MAX_CIRCUITO]:
        if hasattr(el, "tipo"):
            t = (_m("ex.d2.a.puerta_tplh_tphl", id=_v(el.id), tipo=_v(el.tipo), v=_v(', '.join(el.entradas)),
                    salida=_v(el.salida), tplh=_v(el.tplh), tphl=_v(el.tphl), modelo=_palabra(el.modelo)))
        else:
            t = _junto(_m("ex.d2.b.estimulo", id=_v(el.id), red=_v(el.red)),
                       ", ".join(f"{v}@{x}" for x, v in el.cambios))
        conductor_ev[el.id] = rec.event(EventKind.VALUE, _corta(t), refs=(ins[0],))
    if len(elementos) > MAX_CIRCUITO:
        rec.event(EventKind.WARNING, _m("ex.d2.a.circuito_resumido"), refs=(ins[0],),
                  why=_m("ex.d2.a.describen_elementos", max_circuito=_v(MAX_CIRCUITO), n=_v(len(elementos))))
    try:
        h = historia(circuito, hasta=hasta)
    except AcademicCoreError as exc:
        rec.fail(exc, _m("ex.d2.a.simulacion_detuvo"), refs=tuple(ins))
        return rec.finish()
    sim_id = rec.event(EventKind.STEP, _m("ex.d2.simulacion_dirigida_eventos_motor"), refs=tuple(ins),
                       why=_m("ex.d2.orden_canonico_tiempo_secuencia"),
                       values=(("eventos", TraceValue.of_number(len(h))),
                               ("fin", _t(h.traza.fin))))
    ev_de_paso: dict[int, str] = {}
    cambios = [p for p in h.pasos if p.cambia]
    for p in cambios[:MAX_DETALLE]:
        cab, *resto = _partir_lineas(explicar(h, p.i, "paso", nombres))
        refs = [r for r in (ev_de_paso.get(p.causa) if p.causa is not None else None,
                            conductor_ev.get(p.conductor), sim_id) if r]
        ev_de_paso[p.i] = rec.event(
            EventKind.STEP, _corta(cab), refs=tuple(dict.fromkeys(refs)), why=_corta(_Compuesto(resto, " ")) or None,
            values=(("t", _t(p.t)), ("red", _txt(p.red)), ("antes", _txt(p.antes)),
                    ("despues", _txt(p.despues)), ("conductor", _txt(p.conductor))),
            result=_txt(p.despues))
    if len(cambios) > MAX_DETALLE:
        rec.event(EventKind.WARNING, _m("ex.d2.a.cambios_no_detallados"), refs=(sim_id,),
                  why=_m("ex.d2.detallan_cambios_traza_completa", max_detalle=_v(MAX_DETALLE), n=_v(len(cambios))))
    res = rec.event(EventKind.RESULT, _m("ex.d2.simulacion_cambios_red", n=_v(len(cambios))), refs=(rec.last,),
                    values=(("trace_digest", _txt(h.traza.digest)),
                            ("eventos", TraceValue.of_number(len(h)))),
                    result=_txt(h.traza.digest))
    # 1) historia repuesta == traza al final de cada instante
    malos = [(t, r) for t, est in h.tabla() for r in circuito.redes if est[r] != h.traza.valor_en(r, t)]
    rec.check(_m("ex.d2.a.historia_repuesta_digital_trace"), _txt(len(malos)), _txt(0),
              not malos, refs=(res,), detail=_corta(str(malos[:3])) if malos else "")
    # 2) entradas registradas == estado tras el paso causa
    incoh = []
    for p in h.pasos:
        if p.tipo != "puerta" or p.entradas is None:
            continue
        est = h.inicio if p.causa is None else h.estado(p.causa + 1)
        if any(est[r] != v for r, v in p.entradas):
            incoh.append(p.i)
    rec.check(_m("ex.d2.entradas_cada_evento_estado"), _txt(len(incoh)), _txt(0), not incoh,
              refs=(res,), detail=_m("ex.d2.b.pasos", v=_v(incoh[:5])) if incoh else "")
    # 3) registrar no altera la simulación
    otra = Simulador(circuito).ejecutar(hasta=hasta).digest
    rec.check(_m("ex.d2.simulacion_sin_registro_mismo"), _txt(otra), _txt(h.traza.digest),
              otra == h.traza.digest, refs=(res,))
    # 4) ida y vuelta del circuito
    rt = circuito_digest(circuito_desde_json(circuito_a_json(circuito)))
    rec.check(_m("ex.d2.circuito_tras_ida_vuelta"), _txt(rt), _txt(dig), rt == dig, refs=(ins[0],))
    return rec.finish()


def reproducir(traza: ExecutionTrace, circuito: Circuito, nombres: dict | None = None) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or traza.operation != OPERATION:
        raise _invalid("INVALID_TRACE", _m("ex.d2.no_traza", operation=_v(OPERATION)))
    rec = {n: v.text for n, v in traza.inputs}
    if rec.get("circuit_digest") != circuito_digest(circuito):
        raise _invalid("INVALID_TRACE", _m("ex.d2.a.circuito_no_traza_digest"))
    return explicar_simulacion(circuito, rec.get("hasta") or None, nombres)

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
from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
    _invalid,
)
from academic_core.errors import AcademicCoreError

OPERATION = "digital.simulate"
MAX_DETALLE = 512
MAX_CIRCUITO = 96


def _txt(x: object) -> TraceValue:
    return TraceValue.of_text(str(x)[:512])


def _t(x: Decimal) -> TraceValue:
    return TraceValue.of_number(x, "", ())


def _corta(texto: str) -> str:
    return texto if len(texto) <= 500 else texto[:497] + "…"


def explicar_simulacion(circuito: Circuito, hasta=None, nombres: dict | None = None) -> ExecutionTrace:
    if not isinstance(circuito, Circuito):
        raise _invalid("INVALID_INPUT", "explicar_simulacion necesita un Circuito de DL-5")
    rec = TraceRecorder(OPERATION)
    dig = circuito_digest(circuito)
    ins = [rec.input("circuit_digest", _txt(dig), "Circuito digital-circuit/2"),
           rec.input("hasta", _txt("" if hasta is None else format(tiempo(hasta, "hasta").normalize(), "f")),
                     "Horizonte (vacío: hasta agotar los eventos)")]
    conductor_ev: dict[str, str] = {}
    elementos = [*sorted(circuito.puertas.values(), key=lambda p: p.id),
                 *sorted(circuito.estimulos.values(), key=lambda e: e.id)]
    for el in elementos[:MAX_CIRCUITO]:
        if hasattr(el, "tipo"):
            t = (f"Puerta {el.id}: {el.tipo}({', '.join(el.entradas)}) → {el.salida}, "
                 f"tplh {el.tplh}, tphl {el.tphl}, {el.modelo}")
        else:
            t = f"Estímulo {el.id} → {el.red}: " + ", ".join(f"{v}@{x}" for x, v in el.cambios)
        conductor_ev[el.id] = rec.event(EventKind.VALUE, _corta(t), refs=(ins[0],))
    if len(elementos) > MAX_CIRCUITO:
        rec.event(EventKind.WARNING, "Circuito resumido", refs=(ins[0],),
                  why=f"Se describen {MAX_CIRCUITO} de {len(elementos)} elementos.")
    try:
        h = historia(circuito, hasta=hasta)
    except AcademicCoreError as exc:
        rec.fail(exc, "La simulación se detuvo", refs=tuple(ins))
        return rec.finish()
    sim_id = rec.event(EventKind.STEP, "Simulación dirigida por eventos (motor DL-5)", refs=tuple(ins),
                       why="Orden canónico (tiempo, secuencia); cada evento guarda el evento durante "
                           "cuyo proceso se programó y las entradas con que se calculó.",
                       values=(("eventos", TraceValue.of_number(len(h))),
                               ("fin", _t(h.traza.fin))))
    ev_de_paso: dict[int, str] = {}
    cambios = [p for p in h.pasos if p.cambia]
    for p in cambios[:MAX_DETALLE]:
        cab, *resto = explicar(h, p.i, "paso", nombres).split("\n")
        refs = [r for r in (ev_de_paso.get(p.causa) if p.causa is not None else None,
                            conductor_ev.get(p.conductor), sim_id) if r]
        ev_de_paso[p.i] = rec.event(
            EventKind.STEP, _corta(cab), refs=tuple(dict.fromkeys(refs)), why=_corta(" ".join(resto)) or None,
            values=(("t", _t(p.t)), ("red", _txt(p.red)), ("antes", _txt(p.antes)),
                    ("despues", _txt(p.despues)), ("conductor", _txt(p.conductor))),
            result=_txt(p.despues))
    if len(cambios) > MAX_DETALLE:
        rec.event(EventKind.WARNING, "Cambios no detallados", refs=(sim_id,),
                  why=f"Se detallan {MAX_DETALLE} de {len(cambios)} cambios; la traza completa "
                      "está en digital-trace/2 (digest del resultado).")
    res = rec.event(EventKind.RESULT, f"Simulación con {len(cambios)} cambios de red", refs=(rec.last,),
                    values=(("trace_digest", _txt(h.traza.digest)),
                            ("eventos", TraceValue.of_number(len(h)))),
                    result=_txt(h.traza.digest))
    # 1) historia repuesta == traza al final de cada instante
    malos = [(t, r) for t, est in h.tabla() for r in circuito.redes if est[r] != h.traza.valor_en(r, t)]
    rec.check("historia repuesta = digital-trace/2 en cada instante", _txt(len(malos)), _txt(0),
              not malos, refs=(res,), detail=_corta(str(malos[:3])) if malos else "")
    # 2) entradas registradas == estado tras el paso causa
    incoh = []
    for p in h.pasos:
        if p.tipo != "puerta" or p.entradas is None:
            continue
        est = h.inicio if p.causa is None else h.estado(p.causa + 1)
        if any(est[r] != v for r, v in p.entradas):
            incoh.append(p.i)
    rec.check("entradas de cada evento = estado tras su causa", _txt(len(incoh)), _txt(0), not incoh,
              refs=(res,), detail=f"pasos {incoh[:5]}" if incoh else "")
    # 3) registrar no altera la simulación
    otra = Simulador(circuito).ejecutar(hasta=hasta).digest
    rec.check("simulación sin registro: mismo digest", _txt(otra), _txt(h.traza.digest),
              otra == h.traza.digest, refs=(res,))
    # 4) ida y vuelta del circuito
    rt = circuito_digest(circuito_desde_json(circuito_a_json(circuito)))
    rec.check("circuito tras ida y vuelta JSON", _txt(rt), _txt(dig), rt == dig, refs=(ins[0],))
    return rec.finish()


def reproducir(traza: ExecutionTrace, circuito: Circuito, nombres: dict | None = None) -> ExecutionTrace:
    if not isinstance(traza, ExecutionTrace) or traza.operation != OPERATION:
        raise _invalid("INVALID_TRACE", f"no es una traza {OPERATION}")
    rec = {n: v.text for n, v in traza.inputs}
    if rec.get("circuit_digest") != circuito_digest(circuito):
        raise _invalid("INVALID_TRACE", "el circuito no es el de la traza (digest distinto)")
    return explicar_simulacion(circuito, rec.get("hasta") or None, nombres)

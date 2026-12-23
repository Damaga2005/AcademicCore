# SPDX-License-Identifier: MIT
"""E0 integration with the certified F8-Q digital engine + Logic Analyzer.

``explain_capture(circuit, config)`` runs the REAL certified path,
``LogicAnalyzer.capture`` (the Q1–Q3R simulator, then the Q5 analyzer),
exactly once. It records only facts that path produced or that the
circuit declares. There is no second simulator, and gates are never
re-evaluated to produce a result.

- **INPUT** — the replay inputs: optional context (e.g. the demo circuit
  key given by the application), then the capture configuration as
  canonical text.
- **VALUE** — the circuit as declared: nets with their initial state,
  gates (kind, pins, output), stimuli and probes. Large circuits are
  summarised, with a WARNING.
- **STEP "Simulación"** — the horizon, the source window, and the
  transitions per channel, taken from the simulator's ``DigitalTrace``.
- **STEP per transition** — ``channel: previous → new at t``, taken from
  the captured (or searched) trace, same-time order included. Each one
  refs the element that drives the net (gate or stimulus, from the
  circuit topology) and the channel's previous transition. Detail is
  capped at ``MAX_DETAILED_TRANSITIONS``; any overflow is stated in a
  WARNING, never hidden.
- **DECISION** — the trigger: the edge that fired, where and why, or
  ``NOT_TRIGGERED`` and why.
- **RESULT** — capture status, window, captured-trace digest.
- **CHECK**:
  - Q4 replay of the captured trace (``verify_replay``)
  - digest after a JSON round trip
  - ``verify_capture`` (re-analysis of the replayed source)
  - truth-table consistency per observed gate: at every settled instant,
    the certified ``DigitalComponent.evaluate`` of the observed inputs
    must equal the observed output. If an input is not observed the
    check is ``NOT_APPLICABLE``, with the reason.
- **ERROR** — a failed capture, with its D2 code.

``replay_capture(trace, circuit_factory)`` rebuilds the configuration
from the recorded inputs, asks the factory for a fresh circuit, re-runs,
and ``replay.compare`` checks the result. The factory is the
application's demo factory, or (E0.1) a ``digital-circuit/1`` document
whose digest is recorded as the ``circuit_digest`` context input.

E0.1 pedagogical mode (``pedagogical=True``, off by default, so E0
traces are byte-identical) adds the input ``mode = pedagogical`` and, after
the transitions, one causal STEP per detailed transition:

- **stimulus-driven net**: the stimulus edge that schedules exactly this
  (time, state), taken from the stimulus's declared ``edges()``.
- **gate-driven net**: the settled states of the gate inputs at that
  instant, read from the captured trace, and the certified
  ``DigitalComponent.evaluate`` of them. It refs the input transitions at
  the same instant, which are the causes. Same-instant intermediate
  transitions (zero-delay glitches) are stated as such: the engine does
  not expose its internal delta-cycle evaluation, so no cause is invented
  for them.
- An unprobed input net with no driver keeps its declared initial state
  (a topology fact). If an input net is not probed and is driven, a
  WARNING says the cause is not observable. The explanation never fills
  the gap.

E0.1-R+ delta causality (``delta=True``, input ``mode =
pedagogical-delta``): the certified ``DigitalSimulator`` is run once more,
observationally, on an exact ``digital-circuit/1`` twin, one public
``step()`` at a time. The sequence number of every processed event, and
the count of allocated sequences after each step (``i + queue.size()``),
identify the exact step during which the event was scheduled. That gives
the delta cause of every transition: the event being processed, and the
gate inputs right after it. This includes zero-delay glitches and
unprobed internal nets. A CHECK asserts that this run reproduces the
certified capture channel by channel. If it does not, or the run exceeds
``MAX_DELTA_STEPS``, the trace says ``UNOBSERVABLE_INTERNAL_DELTA`` and
falls back to stable-instant causality. The ``engineering/digital``
package is not modified.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.digital import (
    MAX_EVENTS,
    CaptureConfig,
    CaptureStatus,
    DigitalCircuit,
    DigitalSimulator,
    DigitalTrace,
    LogicAnalyzer,
    TriggerConfig,
    TriggerEdge,
    canonical_time,
    verify_capture,
    verify_replay,
)
from academic_core.domain.digital.mensajes import campo as _campo
from academic_core.domain.digital.mensajes import con_detalle as _con_detalle
from academic_core.domain.digital.mensajes import junto as _junto
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.domain.execution.model import (
    EventKind,
    ExecutionTrace,
    TraceRecorder,
    TraceValue,
    _invalid,
)


def _err(codigo: str, interno: str, msg):
    """Un error de la traza: ``str(exc)`` sigue con el texto en inglés del contrato E0 (otras
    pruebas lo buscan) y el texto para la persona va con plantilla en ``detalle`` (DL-13)."""
    return _con_detalle(_invalid(codigo, interno), msg)


#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    # el nombre de cada clase de estímulo del motor (en español, el de la clase, como lo
    # escribía la explicación; otro idioma puede darle un nombre propio)
    "ex.dig.clase.ConstantStimulus": "ConstantStimulus",
    "ex.dig.clase.ToggleStimulus": "ToggleStimulus",
    "ex.dig.clase.PulseStimulus": "PulseStimulus",
    "ex.dig.clase.PatternStimulus": "PatternStimulus",
    "ex.dig.e.necesita_circuito": "explain_capture necesita un DigitalCircuit y un CaptureConfig",
    "ex.dig.e.delta_pedagogico": "la causalidad delta es un modo pedagógico",
    "ex.dig.e.contexto_reservado": "{nombre} es un nombre de contexto reservado",
    "ex.dig.e.no_es_traza": "no es una traza {operacion}",
    "ex.dig.e.sin_configuracion": "a la traza le faltan las entradas de configuración de la captura",
    "ex.dig.e.modo_desconocido": "modo desconocido {modo}",
    "ex.dig.transicion_no_detallada": "La transición no está detallada en la traza (fuera de rango o por encima del "
                                      "límite de detalle).",
    "ex.dig.traza_sin_causa": "La traza no es pedagógica o no registra la causa de esta transición; no se inventa.",
    "ex.dig.contexto": "Contexto {name}",
    "ex.dig.configuracion": "Configuración {name}",
    "ex.dig.capturada": "capturada",
    "ex.dig.examinada_sin_captura": "examinada (sin captura)",
    "ex.dig.captura": "Captura {value}",
    "ex.dig.pines": "{output} = {value}(… {arity} pines)",
    "ex.dig.tiene_mas_elementos_describe": "Tiene más de {max_circuit_detail} elementos; se describe por recuento.",
    "ex.dig.red_estado_inicial": "Red {net_id} (estado inicial {name})",
    "ex.dig.tabla_verdad": "tabla de verdad de {component_id} ({value})",
    "ex.dig.entradas_no_observadas": "entradas no observadas: {v}",
    "ex.dig.salida_funcion_certificada_todos": "salida = función certificada en todos los instantes estables",
    "ex.dig.discrepancia_t_s": "discrepancia en t = {v} s",
    "ex.dig.solo_comprueban_primeras_puertas": "Solo se comprueban las {max_truth_checks} primeras puertas observadas "
                                               "de {n}.",
    "ex.dig.simulacion_dirigida_eventos": "Simulación dirigida por eventos",
    "ex.dig.motor_f8_q_procesa": "El motor F8-Q procesa los eventos en orden canónico (tiempo, secuencia, id) hasta el "
                                 "horizonte; solo las transiciones reales quedan registradas en su DigitalTrace.",
    "ex.dig.red_no_tiene_driver": "La red {net_id} no tiene driver declarado.",
    "ex.dig.detallan_transiciones_traza_traza": "Se detallan {detailed} de {total} transiciones de la traza {label}; "
                                                "la traza completa está en digital-trace/1 (ver digest del resultado).",
    "ex.dig.primera_transicion_canal_dentro": "Primera transición {value} del canal {channel} dentro de la ventana de "
                                              "armado {armed}; el estado inicial nunca dispara.",
    "ex.dig.sin_disparo": "Sin disparo en {channel}",
    "ex.dig.ninguna_transicion_dentro_not": "Ninguna transición {value} de {channel} dentro de {armed}: NOT_TRIGGERED "
                                            "es un resultado, no un error.",
    "ex.dig.digest_tras_ida_vuelta": "digest tras ida y vuelta JSON",
    "ex.dig.re_analisis_tras_replay": "re-análisis tras replay (verify_capture)",
    "ex.dig.solo_explican_primeras_transiciones": "Solo se explican las {max_causal} primeras transiciones detalladas.",
    "ex.dig.causa_t_s_estimulo": "Causa de {probe_id} → {name} en t = {when} s: estímulo {driver}",
    "ex.dig.estimulo_programa_flanco_t": "El estímulo {name} {driver} programa el flanco {name2} en t = {when} s sobre "
                                         "la red {net_id}.",
    "ex.dig.estimulo_no_declara_ese": "El estímulo {driver} no declara ese flanco; no se inventa una causa.",
    "ex.dig.t_s_transicion_transitoria": "{probe_id} → {name} en t = {when} s: transición transitoria",
    "ex.dig.estado_intermedio_tiempo_cero": "Estado intermedio de tiempo cero (delta): en el mismo instante la salida "
                                            "vuelve a cambiar. El motor no expone su evaluación interna delta a delta, "
                                            "así que no se inventa la causa.",
    "ex.dig.causa_t_s_no": "Causa de {probe_id} en t = {when} s no observable",
    "ex.dig.entradas_sin_sonda_no": "Entradas de {driver} sin sonda: {v}. No se inventa la causa.",
    "ex.dig.arranque_simulador_evaluacion_inicial": "en el arranque del simulador (evaluación inicial)",
    "ex.dig.causa_t_s_puerta": "Causa de {probe_id} → {name} en t = {when} s: puerta {driver}",
    "ex.dig.retardo_cero_puerta_re": "Retardo cero: {trigger}, la puerta {value} se re-evalúa con las entradas "
                                     "estables y su salida pasa a {name}.",
    "ex.dig.ejecucion_demasiado_larga": "{unobservable}: ejecución demasiado larga",
    "ex.dig.ejecucion_observacional_supera_eventos": "La ejecución observacional supera {max_delta_steps} eventos; se "
                                                     "usa la causalidad por instantes estables.",
    "ex.dig.ejecucion_observacional_reproduce_captura": "la ejecución observacional reproduce la captura certificada",
    "ex.dig.comprobacion_ejecucion_delta_identica": "Comprobación: ejecución delta idéntica a la captura",
    "ex.dig.ejecucion_observacional_difiere": "{unobservable}: la ejecución observacional difiere",
    "ex.dig.no_usa_vuelve_causalidad": "No se usa: se vuelve a la causalidad por instantes estables.",
    "ex.dig.transicion_no_pudo_emparejar": "La transición no se pudo emparejar con un evento procesado; no se inventa.",
    "ex.dig.causa_t_s_estimulo_2": "Causa de {probe_id} → {name} en t = {when} s: estímulo {stable_id}",
    "ex.dig.evento_procesado_secuencia_estimulo": "Evento #{v} procesado (secuencia {sequence}): el estímulo {name} "
                                                  "{stable_id} lo programó al arrancar para t = {when} s.",
    "ex.dig.estimulo_no_declara_ese_2": "El estímulo no declara ese flanco; no se inventa una causa.",
    "ex.dig.evento_lo_programo_no": "El evento lo programó {stable_id}, que no es una puerta ni un estímulo declarado.",
    "ex.dig.evaluacion_inicial_arranque_estados": "la evaluación inicial del arranque (estados iniciales)",
    "ex.dig.secuencia_evento_no_cae": "La secuencia del evento no cae en ningún paso observado; no se inventa la causa.",
    "ex.dig.evento_programado_secuencia": "el evento #{v} ({net_id} → {name}, programado por {stable_id}, secuencia "
                                          "{sequence})",
    "ex.dig.causa_t_s_puerta_2": "Causa de {probe_id} → {name} en t = {when} s: puerta {component_id}",
    "ex.dig.retardo_cero_paso_delta": "Retardo cero, paso delta: tras {trigger}, el motor re-evaluó {component_id} con "
                                      "esas entradas; su salida difería de la proyectada, así que programó este evento "
                                      "(secuencia {sequence}). ",
    "ex.dig.mismo_instante_vuelve_cambiar": "En el mismo instante vuelve a cambiar: es un estado transitorio (glitch) "
                                            "real.",
    # añadidas con el convertidor (DL-13 corte 21)
    "ex.dig.circuito_resumen": "Circuito (resumen)",
    "ex.dig.circuito_resumido": "Circuito resumido",
    "ex.dig.puerta_entrada_s": "Puerta {component_id}: {value} de {arity} entrada(s)",
    "ex.dig.estimulo": "Estímulo {stimulus_id} ({name}) en {net_id}",
    "ex.dig.sonda_red": "Sonda {probe_id} → red {net_id}",
    "ex.dig.comprobaciones_tabla_verdad_limitadas": "Comprobaciones de tabla de verdad limitadas",
    "ex.dig.modo_pedagogico_causalidad_delta": "Modo pedagógico (causalidad delta a delta)",
    "ex.dig.modo_pedagogico_causalidad": "Modo pedagógico (causalidad)",
    "ex.dig.captura_detuvo": "La captura se detuvo",
    "ex.dig.red_maneja": "La red {net_id} la maneja {driver}.",
    "ex.dig.transiciones_no_detalladas": "Transiciones no detalladas",
    "ex.dig.disparo": "Disparo {value} en {channel}",
    "ex.dig.reproduccion_digital_trace_1": "reproducción digital-trace/1 (verify_replay)",
    "ex.dig.causalidad_limitada": "Causalidad limitada",
    "ex.dig.cambiar_t_s": "al cambiar {v} en t = {when} s",
}
registrar(TEXTOS)


def _clase(x) -> str:
    """El nombre de la clase de ``x`` (un estímulo) como plantilla, o tal cual si no la hay."""
    n = type(x).__name__
    return _m(f"ex.dig.clase.{n}") if f"ex.dig.clase.{n}" in TEXTOS else n

OPERATION = "digital.logic-analyzer"
CONFIG_INPUTS = ("channels", "start", "end", "trigger_channel", "edge", "pre_trigger", "post_trigger",
                 "max_events")
MAX_DETAILED_TRANSITIONS = 512
MAX_CIRCUIT_DETAIL = 96  # nets + gates + stimuli + probes described one by one
MAX_TRUTH_CHECKS = 64
MAX_CAUSAL = 256  # causal explanations in pedagogical mode
MODE_INPUT = "mode"
DELTA_MODE = "pedagogical-delta"
MAX_DELTA_STEPS = 100_000  # observational delta run bound (beyond it: UNOBSERVABLE_INTERNAL_DELTA)
UNOBSERVABLE = "UNOBSERVABLE_INTERNAL_DELTA"
TIME = (0, 0, 1, 0, 0, 0, 0)  # SI exponents (kg, m, s, A, K, mol, cd) of seconds


def _t(value: Decimal) -> TraceValue:
    return TraceValue.of_number(value, "s", TIME)


def _txt(value: object) -> TraceValue:
    return TraceValue.of_text(str(value))


def config_inputs(config: CaptureConfig, max_events: int) -> tuple[tuple[str, str], ...]:
    """The capture configuration as canonical text (replay inputs)."""
    trig = config.trigger
    return (("channels", ",".join(config.channels)), ("start", canonical_time(config.start)),
            ("end", canonical_time(config.end)), ("trigger_channel", trig.channel if trig else ""),
            ("edge", trig.edge.value if trig else ""),
            ("pre_trigger", canonical_time(trig.pre_trigger) if trig else ""),
            ("post_trigger", canonical_time(trig.post_trigger) if trig else ""),
            ("max_events", str(max_events)))


def config_from_inputs(values: dict[str, str]) -> tuple[CaptureConfig, int]:
    trigger = None
    if values["trigger_channel"]:
        trigger = TriggerConfig(values["trigger_channel"], TriggerEdge(values["edge"]),
                                Decimal(values["pre_trigger"]), Decimal(values["post_trigger"]))
    config = CaptureConfig(tuple(values["channels"].split(",")), Decimal(values["start"]),
                           Decimal(values["end"]), trigger)
    return config, int(values["max_events"])


def _describe_circuit(rec: TraceRecorder, circuit: DigitalCircuit) -> dict[str, str]:
    """VALUE events for the declared circuit. Returns driver id -> event id."""
    nets, gates, stimuli, probes = circuit.nets(), circuit.components(), circuit.stimuli(), circuit.probes()
    ids: dict[str, str] = {}
    if len(nets) + len(gates) + len(stimuli) + len(probes) > MAX_CIRCUIT_DETAIL:
        rec.event(EventKind.VALUE, _m("ex.dig.circuito_resumen"),
                  values=(("nets", TraceValue.of_number(len(nets))), ("gates", TraceValue.of_number(len(gates))),
                          ("stimuli", TraceValue.of_number(len(stimuli))),
                          ("probes", TraceValue.of_number(len(probes)))))
        rec.event(EventKind.WARNING, _m("ex.dig.circuito_resumido"),
                  why=_m("ex.dig.tiene_mas_elementos_describe", max_circuit_detail=_v(MAX_CIRCUIT_DETAIL)))
        return ids
    for net in nets:
        rec.event(EventKind.VALUE, _m("ex.dig.red_estado_inicial", net_id=_v(net.net_id), name=_v(net.state.name)),
                  values=(("net", _txt(net.net_id)), ("initial", _txt(net.state.name))))
    for g in gates:
        pins = ", ".join(g.inputs)
        formula = f"{g.output} = {g.kind.value}({pins})"
        ids[g.component_id] = rec.event(
            EventKind.VALUE, _m("ex.dig.puerta_entrada_s", component_id=_v(g.component_id), value=_v(g.kind.value),
                                arity=_v(g.arity)),
            formula=formula if len(formula) <= 512 else _m("ex.dig.pines", output=_v(g.output), value=_v(g.kind.value),
                                                           arity=_v(g.arity)),
            values=(("kind", _txt(g.kind.value)), ("output", _txt(g.output)),
                    ("arity", TraceValue.of_number(g.arity))))
    for s in stimuli:
        edges = s.edges()
        ids[s.stimulus_id] = rec.event(
            EventKind.VALUE, _m("ex.dig.estimulo", stimulus_id=_v(s.stimulus_id), name=_v(_clase(s)),
                                net_id=_v(s.net_id)),
            values=(("net", _txt(s.net_id)), ("edges", TraceValue.of_number(len(edges))),
                    ("first_edge", _t(edges[0][0]) if edges else _txt("-"))))
    for p in probes:
        rec.event(EventKind.VALUE, _m("ex.dig.sonda_red", probe_id=_v(p.probe_id), net_id=_v(p.net_id)),
                  values=(("probe", _txt(p.probe_id)), ("net", _txt(p.net_id))))
    return ids


def _truth_checks(rec: TraceRecorder, circuit: DigitalCircuit, source: DigitalTrace, refs) -> None:
    observed = {c.net_id: c for c in source.channels}
    gates = [g for g in circuit.components() if g.output in observed]
    for g in gates[:MAX_TRUTH_CHECKS]:
        missing = sorted({n for n in g.inputs if n not in observed})
        what = _m("ex.dig.tabla_verdad", component_id=_v(g.component_id), value=_v(g.kind.value))
        if missing:
            rec.check(what, _txt("-"), _txt("-"), None, refs=refs,
                      detail=_m("ex.dig.entradas_no_observadas", v=_v(', '.join(missing)[:400])))
            continue
        nets = sorted({g.output, *g.inputs})
        # linear sweep over the observed transitions, in time order (per-net order kept)
        pending = sorted((s.time, net, k, s.state) for net in nets for k, s in enumerate(observed[net].samples))
        state = {net: observed[net].initial for net in nets}
        instants, mismatch, i = 0, None, 0
        times = [source.start] + [t for t, *_ in pending]
        for t in sorted(set(times)):
            while i < len(pending) and pending[i][0] == t:
                state[pending[i][1]] = pending[i][3]
                i += 1
            instants += 1
            if mismatch is None and g.evaluate(tuple(state[n] for n in g.inputs)) is not state[g.output]:
                mismatch = t
        ok = mismatch is None
        rec.check(what, TraceValue.of_number(instants if ok else 0),
                  TraceValue.of_number(instants), ok, refs=refs,
                  detail=(_m("ex.dig.salida_funcion_certificada_todos") if ok
                          else _m("ex.dig.discrepancia_t_s", v=_v(canonical_time(mismatch)))))
    if len(gates) > MAX_TRUTH_CHECKS:
        rec.event(EventKind.WARNING, _m("ex.dig.comprobaciones_tabla_verdad_limitadas"), refs=refs,
                  why=_m("ex.dig.solo_comprueban_primeras_puertas", max_truth_checks=_v(MAX_TRUTH_CHECKS),
                         n=_v(len(gates))))


def explain_capture(circuit: DigitalCircuit, config: CaptureConfig, *, context=(),
                    max_events: int = MAX_EVENTS, pedagogical: bool = False, delta: bool = False) -> ExecutionTrace:
    """Capture for real with ``LogicAnalyzer`` and return the ExecutionTrace of that run."""
    if not isinstance(circuit, DigitalCircuit) or not isinstance(config, CaptureConfig):
        raise _err("INVALID_INPUT", "explain_capture needs a DigitalCircuit and a CaptureConfig",
                   _m("ex.dig.e.necesita_circuito"))
    if delta and not pedagogical:
        raise _err("INVALID_INPUT", "delta causality is a pedagogical mode", _m("ex.dig.e.delta_pedagogico"))
    # E0.1-R+: an exact copy (digital-circuit/1 round trip) for the observational delta run, taken while fresh
    twin = _twin(circuit) if delta else None
    if any(name == MODE_INPUT for name, _ in context):
        raise _err("INVALID_INPUT", f"{MODE_INPUT!r} is a reserved context name",
                   _m("ex.dig.e.contexto_reservado", nombre=_campo(MODE_INPUT, repr)))
    rec = TraceRecorder(OPERATION)
    ctx_ids = [rec.input(name, _txt(value), _m("ex.dig.contexto", name=_v(name))) for name, value in context]
    if pedagogical:
        ctx_ids.append(rec.input(MODE_INPUT, _txt(DELTA_MODE if delta else "pedagogical"),
                                 _m("ex.dig.modo_pedagogico_causalidad_delta") if delta else _m("ex.dig.modo_pedagogico_causalidad")))
    cfg_ids = [rec.input(name, _txt(value), _m("ex.dig.configuracion", name=_v(name)))
               for name, value in config_inputs(config, max_events)]
    drivers = _describe_circuit(rec, circuit)
    try:
        result = LogicAnalyzer(max_events).capture(circuit, config)  # the certified path, run once
    except (ValueError, ArithmeticError) as exc:
        rec.fail(exc, _m("ex.dig.captura_detuvo"), refs=tuple(cfg_ids))
        return rec.finish()
    source = result.source
    sim_id = rec.event(
        EventKind.STEP, _m("ex.dig.simulacion_dirigida_eventos"), refs=tuple(ctx_ids + cfg_ids),
        why=_m("ex.dig.motor_f8_q_procesa"),
        values=(("horizon", _t(config.horizon)), ("source_start", _t(source.start)),
                ("source_end", _t(source.end)))
        + tuple((f"transitions.{c.probe_id}", TraceValue.of_number(len(c.samples))) for c in source.channels))
    shown = result.trace if result.trace is not None else source
    label = _m("ex.dig.capturada") if result.trace is not None else _m("ex.dig.examinada_sin_captura")
    detailed, trigger_event, total = 0, None, sum(len(c.samples) for c in shown.channels)
    transition_ids: dict[tuple[str, int], str] = {}  # (probe_id, sample index) -> event id
    for ch in shown.channels:
        driver = circuit.driver(ch.net_id)
        why = (_m("ex.dig.red_maneja", net_id=_v(ch.net_id), driver=_v(driver)) if driver else
               _m("ex.dig.red_no_tiene_driver", net_id=_v(ch.net_id)))
        samples, previous, prev_id, k = ch.samples, ch.initial, None, 0
        while k < len(samples) and detailed < MAX_DETAILED_TRANSITIONS:
            end = k  # samples are time-ordered: equal times form one contiguous run
            while end < len(samples) and samples[end].time == samples[k].time:
                end += 1
            for rank in range(end - k):
                if detailed >= MAX_DETAILED_TRANSITIONS:
                    break
                s = samples[k + rank]
                prev_id = rec.event(
                    EventKind.STEP,
                    f"{ch.probe_id}: {previous.name} → {s.state.name} en t = {canonical_time(s.time)} s",
                    refs=tuple(r for r in (drivers.get(driver), prev_id, sim_id) if r), why=why,
                    values=(("time", _t(s.time)), ("previous", _txt(previous.name)), ("new", _txt(s.state.name)),
                            ("same_time", _txt(f"{rank + 1}/{end - k}"))),
                    result=_txt(s.state.name))
                transition_ids[(ch.probe_id, k + rank)] = prev_id
                if result.trace is not None and ch.probe_id == result.trigger_channel and \
                        k + rank == result.trigger_index:
                    trigger_event = prev_id
                detailed += 1
                previous = s.state
            k = end
    if detailed < total:
        rec.event(EventKind.WARNING, _m("ex.dig.transiciones_no_detalladas"), refs=(sim_id,),
                  why=_m("ex.dig.detallan_transiciones_traza_traza", detailed=_v(detailed), total=_v(total),
                         label=_v(label)))
    if pedagogical and delta:
        _delta_causality(rec, circuit, twin, config, source, shown, transition_ids, drivers, max_events)
    elif pedagogical:
        _causality(rec, circuit, shown, transition_ids, drivers)
    if config.trigger is not None:
        trig = config.trigger
        armed = f"[{canonical_time(config.start)}, {canonical_time(config.end)}] s"
        if result.status is CaptureStatus.TRIGGERED:
            rec.event(EventKind.DECISION, _m("ex.dig.disparo", value=_v(result.trigger_edge.value),
                                             channel=_v(trig.channel)),
                      refs=tuple(r for r in (trigger_event, sim_id) if r),
                      why=_m("ex.dig.primera_transicion_canal_dentro", value=_v(trig.edge.value),
                             channel=_v(trig.channel), armed=_v(armed)),
                      values=(("edge", _txt(trig.edge.value)), ("fired", _txt(result.trigger_edge.value)),
                              ("time", _t(result.trigger_time)),
                              ("index", TraceValue.of_number(result.trigger_index)),
                              ("pre_trigger", _t(trig.pre_trigger)), ("post_trigger", _t(trig.post_trigger))))
        else:
            rec.event(EventKind.DECISION, _m("ex.dig.sin_disparo", channel=_v(trig.channel)), refs=(sim_id,),
                      why=_m("ex.dig.ninguna_transicion_dentro_not", value=_v(trig.edge.value),
                             channel=_v(trig.channel), armed=_v(armed)),
                      values=(("edge", _txt(trig.edge.value)),))
    values = [("status", _txt(result.status.value)), ("transitions", TraceValue.of_number(total))]
    if result.trace is not None:
        values += [("window_start", _t(result.trace.start)), ("window_end", _t(result.trace.end)),
                   ("trace_digest", _txt(result.trace.digest()))]
    result_id = rec.event(EventKind.RESULT, _m("ex.dig.captura", value=_v(result.status.value)), refs=(rec.last,),
                          values=tuple(values), result=_txt(result.status.value))
    if result.trace is not None:
        digest = result.trace.digest()
        try:
            replayed = verify_replay(result.trace).digest()
        except (ValueError, ArithmeticError) as exc:
            replayed = f"error {type(exc).__name__}"
        rec.check(_m("ex.dig.reproduccion_digital_trace_1"), _txt(replayed), _txt(digest),
                  replayed == digest, refs=(result_id,))
        round_trip = DigitalTrace.from_json(result.trace.to_json()).digest()
        rec.check(_m("ex.dig.digest_tras_ida_vuelta"), _txt(round_trip), _txt(digest), round_trip == digest,
                  refs=(result_id,))
    try:
        verify_capture(result)
        verified = "EQUIVALENT"
    except (ValueError, ArithmeticError):
        verified = "RESULT_DIFFERS"
    rec.check(_m("ex.dig.re_analisis_tras_replay"), _txt(verified), _txt("EQUIVALENT"),
              verified == "EQUIVALENT", refs=(result_id,))
    _truth_checks(rec, circuit, source, (result_id,))
    return rec.finish()


def replay_capture(trace: ExecutionTrace, circuit_factory) -> ExecutionTrace:
    """Re-run from the recorded inputs; ``circuit_factory(context: dict) -> DigitalCircuit``."""
    if not isinstance(trace, ExecutionTrace) or trace.operation != OPERATION:
        raise _err("INVALID_TRACE", f"not an {OPERATION} trace", _m("ex.dig.e.no_es_traza", operacion=OPERATION))
    recorded = {n: v.text for n, v in trace.inputs}
    if any(recorded.get(n) is None for n in CONFIG_INPUTS):
        raise _err("INVALID_TRACE", "the trace lacks the capture configuration inputs",
                   _m("ex.dig.e.sin_configuracion"))
    mode = recorded.get(MODE_INPUT)
    if mode not in (None, "pedagogical", DELTA_MODE):
        raise _err("INVALID_TRACE", f"unknown mode {mode[:32]!r}",
                   _m("ex.dig.e.modo_desconocido", modo=_campo(mode[:32], repr)))
    context = tuple((n, recorded[n]) for n, _ in trace.inputs if n not in CONFIG_INPUTS and n != MODE_INPUT)
    config, max_events = config_from_inputs(recorded)
    return explain_capture(circuit_factory(dict(context)), config, context=context, max_events=max_events,
                           pedagogical=mode in ("pedagogical", DELTA_MODE), delta=mode == DELTA_MODE)


def _settled(samples, initial, t) -> tuple:
    """(state after every sample with time <= t, indices of the samples exactly at t)."""
    state, at = initial, []
    for i, s in enumerate(samples):
        if s.time > t:
            break
        state = s.state
        if s.time == t:
            at.append(i)
    return state, at


def _causality(rec: TraceRecorder, circuit: DigitalCircuit, shown: DigitalTrace,
               transition_ids: dict, drivers: dict) -> None:
    """Pedagogical causal steps: why each detailed transition happened (observed facts only)."""
    by_net: dict[str, object] = {}
    for c in shown.channels:
        by_net.setdefault(c.net_id, c)
    gates = {g.component_id: g for g in circuit.components()}
    stimuli = {s.stimulus_id: s for s in circuit.stimuli()}
    done = 0
    pending = sorted(transition_ids.items(), key=lambda kv: int(kv[1][1:]))  # emission order
    for (probe_id, index), event_id in pending:
        if done >= MAX_CAUSAL:
            rec.event(EventKind.WARNING, _m("ex.dig.causalidad_limitada"),
                      why=_m("ex.dig.solo_explican_primeras_transiciones", max_causal=_v(MAX_CAUSAL)))
            return
        ch = next(c for c in shown.channels if c.probe_id == probe_id)
        s = ch.samples[index]
        driver = circuit.driver(ch.net_id)
        when = canonical_time(s.time)
        if driver in stimuli:
            stim = stimuli[driver]
            scheduled = (s.time, s.state) in stim.edges()
            rec.event(EventKind.STEP if scheduled else EventKind.WARNING,
                      _m("ex.dig.causa_t_s_estimulo", probe_id=_v(probe_id), name=_v(s.state.name), when=_v(when),
                         driver=_v(driver)),
                      refs=tuple(r for r in (event_id, drivers.get(driver)) if r),
                      why=(_m("ex.dig.estimulo_programa_flanco_t", name=_v(_clase(stim)), driver=_v(driver),
                              name2=_v(s.state.name), when=_v(when), net_id=_v(ch.net_id)) if scheduled else
                           _m("ex.dig.estimulo_no_declara_ese", driver=_v(driver))),
                      values=(("driver", _txt(driver)), ("kind", _txt("stimulus")), ("time", _t(s.time)),
                              ("new", _txt(s.state.name))),
                      result=_txt(s.state.name))
            done += 1
            continue
        gate = gates.get(driver)
        if gate is None:
            continue
        last_at_t = index + 1 >= len(ch.samples) or ch.samples[index + 1].time != s.time
        if not last_at_t:
            rec.event(EventKind.WARNING, _m("ex.dig.t_s_transicion_transitoria", probe_id=_v(probe_id),
                                            name=_v(s.state.name), when=_v(when)),
                      refs=tuple(r for r in (event_id, drivers.get(driver)) if r),
                      why=(_m("ex.dig.estado_intermedio_tiempo_cero")),
                      values=(("driver", _txt(driver)), ("time", _t(s.time))))
            done += 1
            continue
        # an unprobed net with no driver never changes (topology fact): its state is its declared initial state
        constant = {n: circuit.net(n).state for n in gate.inputs if n not in by_net and circuit.driver(n) is None}
        missing = sorted({n for n in gate.inputs if n not in by_net and n not in constant})
        if missing:
            rec.event(EventKind.WARNING, _m("ex.dig.causa_t_s_no", probe_id=_v(probe_id), when=_v(when)),
                      refs=tuple(r for r in (event_id, drivers.get(driver)) if r),
                      why=_m("ex.dig.entradas_sin_sonda_no", driver=_v(driver), v=_v(', '.join(missing)[:300])),
                      values=(("driver", _txt(driver)),))
            done += 1
            continue
        states, causes, changed = [], [], []
        for net in gate.inputs:
            if net in constant:
                states.append(constant[net])
                continue
            c = by_net[net]
            state, at = _settled(c.samples, c.initial, s.time)
            states.append(state)
            for i in at:
                ref = transition_ids.get((c.probe_id, i))
                if ref and ref not in causes and int(ref[1:]) < int(event_id[1:]):
                    causes.append(ref)
                if net not in changed:
                    changed.append(net)
        evaluated = gate.evaluate(tuple(states))
        pins = ", ".join(f"{n}={st.name}" for n, st in zip(gate.inputs, states))
        if len(pins) > 300:
            pins = pins[:297] + "…"
        trigger = (_m("ex.dig.cambiar_t_s", v=_v(', '.join(changed)[:120]), when=_v(when)) if changed
                   else _m("ex.dig.arranque_simulador_evaluacion_inicial"))
        rec.event(
            EventKind.STEP, _m("ex.dig.causa_t_s_puerta", probe_id=_v(probe_id), name=_v(s.state.name), when=_v(when),
                               driver=_v(driver)),
            refs=tuple(dict.fromkeys(r for r in (event_id, *causes[:32], drivers.get(driver)) if r)),
            formula=f"{gate.output} = {gate.kind.value}({pins})",
            why=(_m("ex.dig.retardo_cero_puerta_re", trigger=_v(trigger), value=_v(gate.kind.value),
                    name=_v(evaluated.name))),
            values=(("driver", _txt(driver)), ("kind", _txt(gate.kind.value)), ("time", _t(s.time)),
                    ("inputs", _txt(pins)), ("evaluated", _txt(evaluated.name)), ("observed", _txt(s.state.name)),
                    ("consistent", _txt("sí" if evaluated is s.state else "no"))),
            result=_txt(evaluated.name))
        done += 1


# ---------------------------------------------------------------- E0.1-R+ delta-level causality

def _twin(circuit: DigitalCircuit) -> DigitalCircuit:
    from academic_core.domain.circuits import digital_circuit

    return digital_circuit.circuit_from_json(digital_circuit.circuit_to_json(circuit))


def _observe_deltas(twin: DigitalCircuit, horizon: Decimal, max_events: int):
    """Run the CERTIFIED simulator on the exact twin, one public ``step()`` at a time.

    Only public API is read: ``step()``, ``queue.size()``/``peek()``,
    ``circuit.states()``/``fanout()``. After step i, ``i + queue.size()``
    events have been allocated a sequence number, so the events scheduled
    while processing step i are exactly those with a sequence in
    ``[allocated[i-1], allocated[i])``. Sequences below the start-up count
    were scheduled by the start-up evaluation. Nothing is simulated here.
    Returns None when the run exceeds ``MAX_DELTA_STEPS``."""
    initial = dict(twin.states())
    startup = sum(len(s.edges()) for s in twin.stimuli()) + sum(
        1 for g in twin.components()
        if g.evaluate(tuple(initial[n] for n in g.inputs)) is not initial[g.output])
    sim = DigitalSimulator(twin, max_events=max_events)
    steps, allocated, snapshots = [], [startup], []
    while True:
        if steps and (sim.queue.empty() or sim.queue.peek().time > horizon):
            break
        if len(steps) >= MAX_DELTA_STEPS:
            return None
        try:
            event = sim.step()
        except ValueError:  # EMPTY_QUEUE on the very first step: nothing ever happens
            break
        if event.time > horizon:
            break
        steps.append(event)
        allocated.append(len(steps) + sim.queue.size())
        snapshots.append({g.component_id: tuple(twin.state(n) for n in g.inputs) for g in twin.fanout(event.net_id)})
    return initial, startup, steps, allocated, snapshots


def _cause_of(seq: int, startup: int, allocated: list) -> int | None:
    """Index of the processed step during which sequence ``seq`` was scheduled (None = start-up)."""
    if seq < startup:
        return None
    for i in range(1, len(allocated)):
        if allocated[i - 1] <= seq < allocated[i]:
            return i - 1
    return -1


def _delta_causality(rec: TraceRecorder, circuit: DigitalCircuit, twin: DigitalCircuit, config: CaptureConfig,
                     source: DigitalTrace, shown: DigitalTrace, transition_ids: dict, drivers: dict,
                     max_events: int) -> None:
    observed = _observe_deltas(twin, config.horizon, max_events)
    if observed is None:
        rec.event(EventKind.WARNING, _m("ex.dig.ejecucion_demasiado_larga", unobservable=_v(UNOBSERVABLE)),
                  why=_m("ex.dig.ejecucion_observacional_supera_eventos", max_delta_steps=_v(MAX_DELTA_STEPS)))
        _causality(rec, circuit, shown, transition_ids, drivers)
        return
    initial, startup, steps, allocated, snapshots = observed
    # changes per net, in processing order: (event, step index)
    changes: dict[str, list] = {}
    state = dict(initial)
    for i, ev in enumerate(steps):
        if ev.state is not state[ev.net_id]:
            changes.setdefault(ev.net_id, []).append((ev, i))
            state[ev.net_id] = ev.state
    # the observational run must reproduce the certified capture exactly, channel by channel
    same = all([(ev.time, ev.state) for ev, _ in changes.get(c.net_id, ())] == [(x.time, x.state) for x in c.samples]
               for c in source.channels)
    rec.check(_m("ex.dig.ejecucion_observacional_reproduce_captura"), _txt("sí" if same else "no"),
              _txt("sí"), same, title=_m("ex.dig.comprobacion_ejecucion_delta_identica"))
    if not same:
        rec.event(EventKind.WARNING, _m("ex.dig.ejecucion_observacional_difiere", unobservable=_v(UNOBSERVABLE)),
                  why=_m("ex.dig.no_usa_vuelve_causalidad"))
        _causality(rec, circuit, shown, transition_ids, drivers)
        return
    event_of_step: dict[int, str] = {}  # step index -> detailed transition event id (probed nets only)
    for (probe_id, index), eid in transition_ids.items():
        ch = next(c for c in shown.channels if c.probe_id == probe_id)
        s = ch.samples[index]
        rank = sum(1 for x in ch.samples[:index] if x.time == s.time)
        at = [(ev, i) for ev, i in changes.get(ch.net_id, ()) if ev.time == s.time]
        if rank < len(at) and at[rank][0].state is s.state:
            event_of_step.setdefault(at[rank][1], eid)
    gates = {g.component_id: g for g in circuit.components()}
    stimuli = {x.stimulus_id: x for x in circuit.stimuli()}
    step_of_event = {v: k for k, v in event_of_step.items()}
    done = 0
    for (probe_id, index), eid in sorted(transition_ids.items(), key=lambda kv: int(kv[1][1:])):
        if done >= MAX_CAUSAL:
            rec.event(EventKind.WARNING, _m("ex.dig.causalidad_limitada"),
                      why=_m("ex.dig.solo_explican_primeras_transiciones", max_causal=_v(MAX_CAUSAL)))
            return
        done += 1
        k = step_of_event.get(eid)
        ch = next(c for c in shown.channels if c.probe_id == probe_id)
        s = ch.samples[index]
        when = canonical_time(s.time)
        if k is None:
            rec.event(EventKind.WARNING, f"{UNOBSERVABLE}: {probe_id} en t = {when} s",
                      refs=(eid,), why=_m("ex.dig.transicion_no_pudo_emparejar"))
            continue
        ev = steps[k]
        base = (("driver", _txt(ev.stable_id)), ("time", _t(ev.time)), ("sequence", TraceValue.of_number(ev.sequence)),
                ("delta_index", TraceValue.of_number(k + 1)))
        if ev.stable_id in stimuli:
            stim = stimuli[ev.stable_id]
            scheduled = (ev.time, ev.state) in stim.edges()
            rec.event(EventKind.STEP if scheduled else EventKind.WARNING,
                      _m("ex.dig.causa_t_s_estimulo_2", probe_id=_v(probe_id), name=_v(s.state.name), when=_v(when),
                         stable_id=_v(ev.stable_id)),
                      refs=tuple(r for r in (eid, drivers.get(ev.stable_id)) if r),
                      why=(_m("ex.dig.evento_procesado_secuencia_estimulo", v=_v(k + 1), sequence=_v(ev.sequence),
                              name=_v(_clase(stim)), stable_id=_v(ev.stable_id), when=_v(when)) if scheduled else
                           _m("ex.dig.estimulo_no_declara_ese_2")),
                      values=base + (("kind", _txt("stimulus")), ("new", _txt(s.state.name))),
                      result=_txt(s.state.name))
            continue
        gate = gates.get(ev.stable_id)
        if gate is None:
            rec.event(EventKind.WARNING, f"{UNOBSERVABLE}: {probe_id} en t = {when} s", refs=(eid,),
                      why=_m("ex.dig.evento_lo_programo_no", stable_id=_v(ev.stable_id)))
            continue
        cause = _cause_of(ev.sequence, startup, allocated)
        if cause is None:
            inputs = tuple(initial[n] for n in gate.inputs)
            trigger, refs = _m("ex.dig.evaluacion_inicial_arranque_estados"), ()
        elif cause < 0 or gate.component_id not in snapshots[cause]:
            rec.event(EventKind.WARNING, f"{UNOBSERVABLE}: {probe_id} en t = {when} s", refs=(eid,),
                      why=_m("ex.dig.secuencia_evento_no_cae"))
            continue
        else:
            p = steps[cause]
            inputs = snapshots[cause][gate.component_id]
            trigger = (_m("ex.dig.evento_programado_secuencia", v=_v(cause + 1), net_id=_v(p.net_id),
                          name=_v(p.state.name), stable_id=_v(p.stable_id), sequence=_v(p.sequence)))
            refs = tuple(r for r in (event_of_step.get(cause),) if r)
        evaluated = gate.evaluate(inputs)
        pins = ", ".join(f"{n}={st.name}" for n, st in zip(gate.inputs, inputs))
        if len(pins) > 300:
            pins = pins[:297] + "…"
        glitch = any(x.time == s.time for x in ch.samples[index + 1:])
        rec.event(
            EventKind.STEP, _m("ex.dig.causa_t_s_puerta_2", probe_id=_v(probe_id), name=_v(s.state.name), when=_v(when),
                               component_id=_v(gate.component_id)),
            refs=tuple(dict.fromkeys(r for r in (eid, *refs, drivers.get(gate.component_id)) if r)),
            formula=f"{gate.output} = {gate.kind.value}({pins})",
            why=_junto(_m("ex.dig.retardo_cero_paso_delta", trigger=_v(trigger),
                          component_id=_v(gate.component_id), sequence=_v(ev.sequence)),
                       _m("ex.dig.mismo_instante_vuelve_cambiar") if glitch else ""),
            values=base + (("kind", _txt(gate.kind.value)), ("inputs", _txt(pins)), ("evaluated", _txt(evaluated.name)),
                           ("observed", _txt(s.state.name)), ("consistent", _txt("sí" if evaluated is s.state
                                                                                 else "no")),
                           ("transient", _txt("sí" if glitch else "no"))),
            result=_txt(evaluated.name))

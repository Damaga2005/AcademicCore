# SPDX-License-Identifier: MIT
"""«Al documento» en los cronogramas, el paso entre dos relojes, los tiempos de una memoria, los latches y los contadores de rizado."""

from __future__ import annotations

from academic_core.application.lab_note import LabNote

from .item_picture import drawn
from .note_parts import some, tiles
from .qml_notes_machines import picture, waves
from .qml_path_items import PathItem


def _said(*texts) -> tuple[str, ...]:
    return tuple(t for t in texts if t)


def _wave(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["error"] and a["mode"] != "draw":       # dibujando, ese aviso es que aún no hay nada que corregir
        return None
    drawing, marks, plot = a["mode"] == "draw", v["marks"], b.plot
    given = (("Fichero", a["file"]),) if a["file"] else tuple((t["label"], f"{t['value']} ns") for t in a["times"])
    part = (f"En el dibujo se ve de {plot['ticks'][0][1]} a {plot['ticks'][-1][1]}.",) if v["zoomed"] and plot["ticks"] else ()
    if drawing:                                             # lo dibujado a mano y su corrección: la respuesta no se adelanta
        return LabNote("Cronograma dibujado", "Lógica digital, cronogramas", data=given, listings=(("El circuito", a["text"]),), pictures=waves(plot), remarks=part,
                       checks=tuple((g["good"], ". ".join((f"{g['name']}: {g['text']}", *g["why"]))) for g in v["grades"]))
    return LabNote("Cronograma", "Lógica digital, cronogramas", data=given, results=tiles(v["said"]), listings=(("El circuito", a["text"]),) if a["text"] and not a["file"] else (),
                   tables=(*some("Medidas", ["Señal", "Flancos", "Periodo", "Frecuencia", "Ciclo", "Pulso más corto"], v["measures"]), *some("En las marcas", marks["heads"], marks["rows"])),
                   checks=tuple((False, t) for t in v["lates"]), remarks=_said(*v["blips"], *v["notes"], marks["gap"], *part), pictures=waves(plot, marks=True))


def _serial(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"]:                                      # tampoco en un ejercicio sin acertar: daría la respuesta
        return None
    name = lambda rows, now: next((r["text"] for r in rows if r["id"] == now), now)  # noqa: E731
    given = [("Bus", name(a["protos"], a["proto"])), *((w["label"], name(w["options"], w["now"])) for w in a["wires"])]
    if a["proto"] == "uart":
        given += [("Velocidad", f"{a['bauds']} baudios" if a["bauds"] else "sin poner"), ("Bits", a["bits"]), ("Paridad", name(a["parities"], a["parity"])), ("Paradas", a["stops"]), *((("Línea", "invertida"),) if a["inverted"] else ())]
    elif a["proto"] == "spi":
        given += [("Modo", name(a["modes"], a["mode"])), ("Bits por palabra", a["word"]), ("Va primero", name(a["orders"], a["order"]))]
    return LabNote("Lo que manda un bus serie", "Lógica digital, cronogramas", data=tuple(given), results=(*tiles(v["facts"]), *((("Texto", v["text"]),) if v["text"] else ())),
                   tables=some("Lo leído", v["heads"], v["rows"]), remarks=_said(*v["notes"], v["few"]), pictures=waves(b.waves.plot, marks=True))


def _crossing(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    way = next(w["text"] for w in a["ways"] if w["id"] == a["way"])
    given = (("Cómo se avisa", way), ("Periodo de A (ns)", a["ta"]), ("Periodo de B (ns)", a["tb"]), ("B empieza en (ns)", a["off"]), ("Setup (ns)", a["setup"]), ("Hold (ns)", a["hold"]), ("Biestables en B", a["stages"]), ("Ciclos de A con aviso", a["at"]))
    return LabNote("Pasar un aviso de un reloj a otro", "Lógica digital, tiempos", data=given, tables=some("Las tres maneras, con los mismos avisos", ["", "Salen", "Llegan", "Tarda como mucho"], v["rows"]),
                   checks=((v["good"], v["said"]),), pictures=waves(b.waves),
                   remarks=_said(v["tip"], "Cada ciclo en alto de «B: aviso» es un aviso que ha llegado.", "Las líneas a trazos son los flancos en que la señal cambia demasiado cerca." if v["doubts"] else "", f"El dibujo es el trozo {v['page'] + 1} de {v['pages'] + 1}." if v["pages"] else ""))


def _memory(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    given = (("Reloj", a["clock"]), ("Ciclos por acceso", a["cycles"]), *((x["name"], x["value"]) for x in (*a["cpu"], *a["memory"], *a["glue"]) if x["value"]))
    return LabNote("Tiempos de la escritura en una memoria" if a["write"] else "Tiempos de la lectura de una memoria", "Lógica digital, tiempos", data=given, results=tiles(v["kpis"]),
                   tables=(*some("Lo que da el procesador (ns, tras empezar el ciclo)", ["Señal", "Ciclo", "Retardo"], [[s["name"], s["cycle"], s["delay"]] for s in a["signals"]]),
                           *some("El peor caso de cada camino", ["Camino", "Hay (ns)", "Pide", "Margen", "La cuenta"], [[r["name"], r["has"], r["need"], r["margin"], r["how"]] for r in v["rows"]]), *some("Según las esperas (ns)", v["heads"], v["plan"])),
                   checks=((v["good"], v["said"]),), pictures=waves(b.waves), remarks=("La línea a trazos marca " + ("cuándo sube WR." if a["write"] else "cuándo tiene que estar ya el dato."),) if v["rows"] else ())


def _latches(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    u, hold, net = a["unit"], a["what"] == "hold", b.picture
    given = (("Periodo con el que se mira", f"{a['period']} {u}" if a["period"] else "el suyo"), *((("Desfase entre relojes", f"{a['skew']} {u}"),) if a["skew"] else ()))
    own = {"loans": (*some(f"Quién toma prestado ({u})", ["Latch", "Se abre", "Llega", "Toma prestado", "Como mucho"], v["loans"]), *some(f"Un dato que sale de {v['start']} ({u})", ["", "Llega a", "Se abre", "Llega en", "Toma prestado", "Setup"], v["trip"])),
           "paths": (*some(f"Caminos, {'hold' if hold else 'setup'} ({u})", ["De → a", "Por", "Sobra"], v["rows"]), *some(f"El camino elegido, cada vez ({u})", ["Sale en", "Cierre anterior" if hold else "Se captura en", "Sobra"], v["windows"])),
           "speed": some("Cuánto puede tardar de más cada bloque", ["Bloque", "Le sobra"], v["margins"])}[a["section"]]
    return LabNote("Tiempos con latches y varios relojes", "Lógica digital, tiempos", data=given, results=tiles(v["facts"]),
                   tables=(*some(f"Relojes ({u})", ["Nombre", "Periodo", "Sube en", "Baja en"], a["clocks"]), *some("Biestables y latches", ["Nombre", "Le llega", "Tipo", "Reloj"], a["parts"]), *(t for x in a["times"] for t in some(f"{x['text']} ({u})", x["heads"], [x["row"]])),
                           *some(f"Lógica ({u})", ["Nombre", "Le llega", "Mín.", "Máx."], a["logic"]), *some(f"Entradas con reloj ({u})", ["Nombre", "Reloj", "Flanco", "Mín.", "Máx."], a["ins"]), *some(f"Salidas con reloj ({u})", ["Nombre", "Sale de", "Reloj", "Flanco", "Mín.", "Máx."], a["outs"]), *own),
                   checks=((v["good"], v["said"]),), remarks=_said(*(o["text"] for o in a["own"]), *((v["end"],) if a["section"] == "loans" else (v["steps"], v["needs"]) if a["section"] == "paths" else ()), *v["risky"]),
                   pictures=(*picture("El circuito, con su reloj debajo de cada nombre", drawn(PathItem, net, max(480, 110 * net.get("columns", 0)))), *waves(b.waves)))


def _ripple(b, _data) -> LabNote | None:
    v, a = b.view, b.ask
    if not v["ready"] or a["wrong"]:
        return None
    return LabNote("Contador de rizado", "Lógica digital, circuitos sin un solo reloj", data=tuple((f["label"], f"{f['value']} {f['unit']}") for f in a["fields"] if f["value"]), results=(*tiles(v["facts"]), *(((f"Después de {v['pulses']} pulsos", v["after"]),) if v["after"] else ())),
                   listings=(("Los biestables", a["text"]),),
                   tables=(*some("Por dónde pasa en cada cuenta", ["De", "Un instante en", "A", "Tarda"], v["steps"]), *some("Lo que divide cada salida", ["Salida", "Divide", "Con este reloj", "Tiempo a 1"], v["splits"]), *some(f"Picos al detectar {v['decode']} con una puerta", ["Al pasar de", "Aparece a los", "Dura"], v["glitches"])),
                   checks=((not v["slow"], v["late"]), *(((False, v["broken"]),) if v["broken"] else ())), remarks=_said(v["risk"], v["before"], v["start"], v["clean"], v["near"], f"Hay {v['more']} cuentas más." if v["more"] else "", "Todos los biestables tardan lo mismo y los cables nada."), pictures=waves(b.waves))


SOURCES = {"logicwaves": _wave, "logicserial": _serial, "logiccross": _crossing, "logicmemtime": _memory, "logicphases": _latches, "logicripple": _ripple}

__all__ = ["SOURCES"]

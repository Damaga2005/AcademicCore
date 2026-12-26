# SPDX-License-Identifier: MIT
"""Las secciones de dentro de los laboratorios, para llegar a ellas desde Ctrl+K o desde un enlace (``part:…``).

Cada una dice su pantalla y qué se le pide a su puente. Los nombres salen de las mismas listas que
enseña la pantalla; las de «Tiempos» y «Asíncronos», que están escritas en su QML, se repiten aquí."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from academic_core.application import circuit_simulate, circuit_transform, device_curves, filter_design, math_catalog, physics_catalog, signals_drill_forms


@dataclass(frozen=True)
class Section:
    key: str
    title: str
    where: str
    route: str
    asks: tuple[tuple, ...]                     # (puente, método, argumentos…), en orden
    words: str = ""                             # por lo que también se encuentra
    kind: str = "sección"


_LOGIC = "engineering/digital-logic"
_RECALL = {"states": ("Máquinas de estados", "moore mealy fsm automata diagrama"), "registers": ("Registros y contadores", "desplazamiento shift lfsr johnson"), "memory": ("Memorias", "ram rom"),
           "asmd": ("Control y datos", "asmd rtl microprograma"), "group": ("Varias máquinas a la vez", "concurrente comunicar"), "cpu": ("Procesador", "cpu ensamblador"),
           "pipe": ("Segmentación", "pipeline riesgos cpi mips"), "cache": ("Caché y páginas", "cache memoria virtual tlb"), "irq": ("Interrupciones", "prioridad rutina irq")}
_PACE = (("one", "Un solo reloj", "setup hold periodo camino critico frecuencia maxima"), ("phases", "Latches y varios relojes", "fases time borrowing"), ("cross", "Entre dos relojes", "metaestabilidad sincronizador mtbf cdc"),
         ("power", "Consumo", "potencia dinamica actividad"))
_NO_CLOCK = (("loops", "Circuitos asíncronos con realimentación", "carreras tabla de flujo modo fundamental"), ("ripple", "Contadores de rizado", "ripple asincrono"))


def _logic() -> list[Section]:
    from .qml_logic_cache import PARTS as CACHE
    from .qml_logic_calcs import LogicPlaceBridge
    from .qml_logic_memory import PARTS as MEMORY
    from .qml_logic_states import SECTIONS as MACHINE
    from .qml_logic_states import WAYS

    lab = "Lógica digital"
    words = {"table": "karnaugh simplificar quine minterminos", "draw": "puertas esquema dibujar", "waves": "cronograma latch biestable analizador logico csv vcd uart spi i2c bus serie baudios", "cmos": "cmos nmos pmos inversor", "photo": "foto imagen leer", "calcs": "binario hexadecimal complemento a dos bcd"}
    out = [Section(f"logic/{k}", t, lab, _LOGIC, (("logic", "go", k),), words.get(k, "")) for k, t in LogicPlaceBridge.PLACES]
    states = ("logic", "go", "states")
    out += [Section(f"logic/states/{k}", t, f"{lab} › Estados", _LOGIC, (states, ("logicregisters", "show", k)), w) for k, (t, w) in _RECALL.items()]
    fsm = (states, ("logicregisters", "show", "states"))
    out += [Section(f"logic/states/way/{k}", t, f"{lab} › Máquinas de estados", _LOGIC, (*fsm, ("logicstates", "way", k))) for k, t in WAYS if k in ("detector", "counter", "asm")]
    out += [Section(f"logic/states/see/{k}", t, f"{lab} › Máquinas de estados", _LOGIC, (*fsm, ("logicstates", "section", k)), "reducir minimizar" if k == "reduce" else "") for k, t in MACHINE if k != "build"]
    out += [Section(f"logic/memory/{k}", t, f"{lab} › Memorias", _LOGIC, (states, ("logicregisters", "show", "memory"), ("logicmemory", "go", k))) for k, t in MEMORY]
    out += [Section(f"logic/cache/{k}", t, f"{lab} › Caché y páginas", _LOGIC, (states, ("logicregisters", "show", "cache"), ("logiccache", "go", k)), "lru fifo optimo reemplazo" if k == "swap" else "") for k, t in CACHE if k != "cache"]
    for k, t, w in _PACE:
        asks = (("logic", "go", "times"), ("logicpower", "show", k == "power"), ("logiccross", "show", k == "cross"), *((("logicphases", "show", k == "phases"),) if k in ("one", "phases") else ()))
        out.append(Section(f"logic/times/{k}", t, f"{lab} › Tiempos", _LOGIC, asks, w))
    return out + [Section(f"logic/async/{k}", t, f"{lab} › Asíncronos", _LOGIC, (("logic", "go", "async"), ("logicripple", "show", k == "ripple")), w) for k, t, w in _NO_CLOCK]


def _signals() -> list[Section]:
    from . import qml_audio, qml_dft, qml_multiplex
    from .qml_comms import CommsBridge
    from .qml_samples import SamplesBridge

    out = [Section(f"signalex/{k}", f"Practicar: {t}", "Ejercicios de señales", "engineering/signals-drill", (("signalex", "pickTopic", k),), "ejercicios señales sistemas") for k, t in signals_drill_forms.TOPICS]
    out += [Section(f"conv/{k}", t, "Convolución y correlación", "engineering/convolution", (("conv", "setMode", k),)) for k, t in (("corr", "Correlación"),)]
    for tag, name, route, modes in (("mux", "Muestreo y modulación", "multiplex", qml_multiplex.MODES), ("dft", "Leer una DFT", "dft", qml_dft.MODES), ("ear", "Escuchar", "listen", qml_audio.MODES)):
        out += [Section(f"{tag}/{k}", t, name, f"engineering/{route}", ((tag, "setMode", k),)) for k, t in modes]
    for tag, bridge, route in (("comms", CommsBridge, "comms"), ("samples", SamplesBridge, "samples")):
        out += [Section(f"{tag}/{t.id}", t.name, bridge.TITLE, f"engineering/{route}", ((tag, "choose", t.id),), t.about) for t in bridge.TOOLS]
    return out


def _circuits() -> list[Section]:
    out = [Section(f"sim/{k}", t, "Simular y medir", "engineering/analysis", (("sim", "setKind", k),)) for k, t in circuit_simulate.KINDS]
    out += [Section(f"turn/{k}", t[0], "Transformar", "engineering/transform", (("turn", "setMode", k),), t[1]) for k, t in circuit_transform.MODES.items()]
    out += [Section(f"curves/{k}", t, "Dispositivos", "engineering/devices", (("curves", "setMode", k),)) for k, t in device_curves.MODES]
    out += [Section("control/states", "Variables de estado", "Control", "engineering/control", (("loop", "go", "states"),), "colocar polos, observador, lqr, controlabilidad, observabilidad, espacio de estados")]
    out += [Section("control/measured", "Modelo a partir de una medida", "Control", "engineering/control", (("loop", "go", "measured"),), "identificar sistema respuesta escalón constante de tiempo retardo curva de reacción ziegler-nichols función de transferencia csv")]
    out += [Section("control/around", "Linealizar", "Control", "engineering/control", (("loop", "go", "around"),), "sistema no lineal punto de trabajo equilibrio jacobiano taylor péndulo depósito pequeña señal modelo lineal")]
    out += [Section("power/cable", "Elegir un cable", "Energía y tecnología", "engineering/power", (("cable", "go", "cable"),), "sección conductor caída de tensión rebt baja tensión línea eléctrica cobre aluminio cortocircuito intensidad admisible")]
    return out + [Section(f"filters/{k}", t, "Analógico y filtros", "engineering/analog", (("filters", "setMode", k),), "filtro sallen-key") for k, t in filter_design.MODES]


def _maths() -> list[Section]:
    K, F = math_catalog, physics_catalog
    out = [Section("maths/graph", "Desde una gráfica", "Matemáticas", "learn/math", (("maths", "show", "graph"),), "función curva ajuste puntos"),
           Section("maths/drill", "Practicar Matemáticas", "Matemáticas", "learn/math", (("maths", "show", "drill"),), "ejercicios"),
           Section("physics/data", "Datos medidos", "Física", "learn/physics", (("physics", "go", "data"),), "ajuste tabla regresión laboratorio"),
           Section("physics/drill", "Practicar Física", "Física", "learn/physics", (("physics", "go", "drill"),), "ejercicios")]
    out += [Section(f"maths/{op}", K.name(op), f"Matemáticas · {K.BLOCKS[K.block_of(op)][0]}", "learn/math", (("maths", "show", "desk"), ("maths", "choose", op)), f"{op} {K.also(op)}", "operación") for op in K.shown()]
    return out + [Section(f"physics/{op}", F.TITLES[op], f"Física · {F.BLOCKS[i]}", "learn/physics", (("physics", "go", "desk"), ("physics", "choose", op)), F.also(op), "operación") for i, op in F.search("")]


@lru_cache(maxsize=1)
def sections() -> dict[str, Section]:
    return {s.key: s for s in (*_logic(), *_signals(), *_circuits(), *_maths())}


def visit(key: str, go: Callable[[str], None], bridge: Callable[[str], object]) -> bool:
    """Abre la pantalla y le pide la sección. ``False`` si ya no existe."""
    s = sections().get(key)
    if s is None:
        return False
    go(s.route)
    for name, method, *args in s.asks:
        getattr(bridge(name), method)(*args)
    return True


#: lo que un enunciado del buscador escribe en cada pantalla: (pantalla, ((puente, método, argumentos…), …)); «{k}» es el dato k
_TELL = {
    "logic": (_LOGIC, (("logic", "go", "table"), ("logictable", "go", "study"), ("logictable", "write", "{0}"))),
    "system": ("engineering/signals", (("dsys", "put", "system", "{0}"),)),
    "conv": ("engineering/convolution", (("conv", "setKind", "{2}"), ("conv", "setMode", "conv"), ("conv", "put", "first", "{0}"), ("conv", "put", "second", "{1}"))),
    "corr": ("engineering/convolution", (("conv", "setKind", "{2}"), ("conv", "setMode", "corr"), ("conv", "put", "first", "{0}"), ("conv", "put", "second", "{1}"))),
    "circular": ("engineering/convolution", (("conv", "setKind", "n"), ("conv", "setMode", "conv"), ("conv", "put", "first", "{0}"), ("conv", "put", "second", "{1}"), ("conv", "put", "points", "{2}"))),
    "dft": ("engineering/dft", (("dft", "setMode", "make"), ("dft", "put", "text", "{0}"), ("dft", "put", "window", "rect"), ("dft", "put", "L", "{1}"), ("dft", "put", "N", "{2}"), ("dft", "put", "fm", ""))),
    "fourier": ("engineering/fourier", (("fou", "put", "period", ""), ("fou", "setFilter", "none"), ("fou", "put", "signal", "{0}"))),
    "fourier_periodic": ("engineering/fourier", (("fou", "setFilter", "none"), ("fou", "put", "period", "{1}"), ("fou", "put", "signal", "{0}"))),
    "digital": (_LOGIC, (("logic", "go", "calcs"), ("logickit", "fill", "{0}", "{1}"))),
    "counter": (_LOGIC, (("logic", "go", "states"), ("logicregisters", "show", "states"), ("logicstates", "way", "counter"), ("logicstates", "count", "values", "{0}"), ("logicstates", "count", "direction", "{1}"))),
    "detector": (_LOGIC, (("logic", "go", "states"), ("logicregisters", "show", "states"), ("logicstates", "way", "detector"), ("logicstates", "detect", "pattern", "{0}"), ("logicstates", "detect", "overlap", "{1}"), ("logicstates", "detect", "kind", "{2}"))),
    "nyquist": ("engineering/multiplex", (("mux", "setMode", "band"), ("mux", "put", "unit", "{3}"), ("mux", "put", "lo", "{0}"), ("mux", "put", "hi", "{1}"), ("mux", "put", "fm", "{2}"))),
    "turns": ("engineering/multiplex", (("mux", "setMode", "turns"), ("mux", "put", "unit", "{5}"), *(("mux", "put", k, f"{{{i}}}") for i, k in enumerate(("count", "B", "fm", "bits", "extra"))))),
    "modulated": ("engineering/comms", (("comms", "choose", "analog"), *(("comms", "put", k, f"{{{i}}}") for i, k in enumerate(("kind", "ac", "fc", "fm", "depth"))))),
    "shannon": ("engineering/comms", (("comms", "choose", "digital"), ("comms", "put", "band", "{0}"), ("comms", "put", "ebn0", "{1}"))),
    "filter": ("engineering/analog", (("filters", "setMode", "{0}"), ("filters", "put", "tipo", "butterworth"), *(("filters", "put", k, f"{{{i}}}") for i, k in enumerate(("fp", "fs", "ap", "as", "spare", "n"), 1)))),
    "chebyshev": ("engineering/analog", (("filters", "setMode", "{0}"), ("filters", "put", "tipo", "chebyshev1"), *(("filters", "put", k, f"{{{i}}}") for i, k in enumerate(("fp", "fs", "ap", "as", "spare", "n"), 1)))),
    "filter_fir": ("engineering/filter", (("spec", "put", "method", "hamming"), ("spec", "put", "kind", "{0}"), ("spec", "put", "fm", "{1}"), ("spec", "put", "keep", "{2}"), ("spec", "put", "stop", "{3}"), ("spec", "put", "size", "{4}"))),
    "alias": ("engineering/multiplex", (("mux", "setMode", "tones"), ("mux", "put", "unit", "{2}"), ("mux", "put", "text", "{0}"), ("mux", "put", "fm", "{1}"))),
    "tool": ("{0}", (("kit", "fill", "{1}", "{2}"),)),
    "loop": ("engineering/control", (("loop", "study_plant", "{0}", {"kind": "none"}),)),
}


def tell(what: str, go: Callable[[str], None], bridge: Callable[[str], object]) -> bool:
    """``clase|[datos]``, como lo escribe ``statement_labs``: abre la pantalla y pone ahí esos datos."""
    kind, _bar, args = what.partition("|")
    if kind not in _TELL:
        return False
    route, asks = _TELL[kind]
    given = {f"{{{k}}}": str(v) for k, v in enumerate(json.loads(args))}
    go(given.get(route, route))
    for name, method, *rest in asks:
        getattr(bridge(name), method)(*(given.get(x, x) if isinstance(x, str) else x for x in rest))
    return True


__all__ = ["Section", "sections", "tell", "visit"]

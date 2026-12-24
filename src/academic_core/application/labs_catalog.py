# SPDX-License-Identifier: MIT
"""Catálogo de laboratorios y herramientas de la portada (UI-7): datos puros y búsqueda.

Textos y reparto por asignatura, de la maqueta (`ALLT` y `STOOL`). Las cifras no se escriben
aquí: las pone quien cuenta lo registrado en el motor (``counts``).
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Tool:
    id: str
    name: str
    group: str
    where: str  # rótulo corto a la derecha en las tarjetas de asignatura
    icon: str
    desc: str
    counted: str = ""  # sustituye a `desc` cuando se conocen las cifras


_BASIC, _CIRCUITS, _SYSTEMS = "Ciencias básicas", "Circuitos y electrónica", "Sistemas"
_MATH = ("álgebra, cálculo, lineal, vectorial, EDO y transformadas, probabilidad, "
         "numéricos… y ejercicios")
_PHYSICS = ("mecánica, termodinámica, electromagnetismo, ondas, óptica, cuántica… "
            "y datos medidos")

TOOLS: tuple[Tool, ...] = (
    Tool("math", "Matemáticas", _BASIC, "Matemáticas", "sigma", _MATH,
         "{ops} operaciones en {topics} temas: " + _MATH),
    Tool("physics", "Física", _BASIC, "Física", "atom", _PHYSICS,
         "{ops} operaciones en {topics} dominios: " + _PHYSICS),
    Tool("solve", "Resolver circuitos", _CIRCUITS, "Circuitos", "circuit",
         "dibuja o escribe el circuito: tensiones, corrientes, Thévenin, superposición, "
         "transitorios, H(s), punto Q, Av… con el método y los pasos"),
    Tool("simulate", "Simular y medir", _CIRCUITS, "Circuitos", "chart",
         "punto de trabajo, barrido DC, Bode y transitorio con sondas"),
    Tool("transform", "Transformar", _CIRCUITS, "Circuitos", "circuit",
         "el circuito redibujado para cada análisis: continua, pequeña señal, Laplace, "
         "Thévenin… paso a paso"),
    Tool("devices", "Dispositivos", _CIRCUITS, "Electrónica", "chip",
         "curvas I-V, punto Q de diodo, BJT y MOSFET, bandas de la unión PN"),
    Tool("analog", "Analógico y filtros", _CIRCUITS, "Electrónica", "wave",
         "op-amp, etapas, filtros, osciladores, A/D"),
    Tool("control", "Control", _CIRCUITS, "Electrónica", "target",
         "Routh, márgenes, lugar de las raíces, escalón"),
    Tool("measurement", "Medida e incertidumbre", _CIRCUITS, "Electrónica", "chart",
         "presupuesto GUM, sensores, instrumentos, ruido"),
    Tool("rf", "Alta frecuencia", _CIRCUITS, "Electrónica", "orbit",
         "carta de Smith, líneas, adaptación, guías"),
    Tool("power", "Energía y tecnología", _CIRCUITS, "Electrónica", "lab",
         "convertidores, magnéticos, térmica, EMC, baterías"),
    Tool("calculators", "Calculadoras", _CIRCUITS, "Circuitos", "lab",
         "las calculadoras del motor, por tema", "las {ops} calculadoras del motor, por tema"),
    Tool("signals", "Señales y sistemas", _SYSTEMS, "Lab. señales", "wave",
         "sistemas desde la ecuación, Fourier, convolución, FDM y muestreo, leer una DFT, audio"),
    Tool("digital", "Lógica digital", _SYSTEMS, "Lógica digital", "chip",
         "puertas, tablas de verdad, analizador lógico"),
    Tool("aerospace", "Aeroespacial", _SYSTEMS, "Aeroespacial", "orbit",
         "órbitas, maniobras, cobertura y balance de enlace"),
)
BY_ID = {t.id: t for t in TOOLS}

#: (nombre en la tarjeta de asignatura, icono, herramienta)
Link = tuple[str, str, str]


def _own(*ids: str) -> tuple[Link, ...]:
    return tuple((BY_ID[i].name, BY_ID[i].icon, i) for i in ids)


_CIRCUIT_LINKS = _own("solve", "transform", "simulate", "devices", "control", "calculators")
_SIGNAL_LINKS: tuple[Link, ...] = (
    ("Sistemas (ecuación, H(z), h[n])", "target", "signals"),
    ("Convolución y correlación", "wave", "signals"),
    ("Muestreo, modulación y FDM", "wave", "signals"),
    ("Señales y Fourier", "sigma", "signals"),
    ("Leer una DFT", "chart", "signals"),
    ("Aliasing y espectrograma", "chart", "signals"),
)

#: código GREELEC (ETSETB) → herramientas
PLAN_LINKS: dict[str, tuple[Link, ...]] = {
    "230913": _SIGNAL_LINKS,  # Senyals i Sistemes
    "230918": _SIGNAL_LINKS,  # Tractament del Senyal
    "230903": (("Cálculo", "sigma", "math"), ("Funciones", "chart", "math")),  # Càlcul
    "230904": (("Álgebra lineal", "sigma", "math"),),
    "230908": (("Vectorial", "sigma", "math"),),
    "230909": (("EDO y transformadas", "sigma", "math"),),
    "230914": (("Probabilidad", "chart", "math"),),
    "230902": (("Cinemática y datos", "atom", "physics"),),  # Física
    "230900": _CIRCUIT_LINKS,  # Components i Circuits Electrònics
    "230905": _CIRCUIT_LINKS,  # Anàlisi de Circuits
    "230910": _CIRCUIT_LINKS,  # Dispositius Electrònics
    "230915": _CIRCUIT_LINKS,  # Circuits Analògics
    "230301": _own("solve", "transform"),  # PSpice
    "230911": _own("digital"),  # Disseny Digital
    "230920": _own("simulate", "transform"),  # Sistemes de Mesura
}


def links_for(code: str, assigned: list[str] | None = None) -> tuple[Link, ...]:
    """Las elegidas a mano por el alumno; si no hay, las del plan; vacío si no se conoce."""
    chosen = _own(*(i for i in assigned or () if i in BY_ID))
    return chosen or PLAN_LINKS.get(code.strip(), ())


def norm(text: str) -> str:
    """Sin acentos ni mayúsculas."""
    return "".join(c for c in unicodedata.normalize("NFD", text)
                   if not unicodedata.combining(c)).lower()


def describe(tool: Tool, counts: dict[str, dict] | None = None) -> str:
    known = (counts or {}).get(tool.id)
    return tool.counted.format(**known) if known and tool.counted else tool.desc


def search(query: str, names: dict[str, tuple[str, ...]] | None = None
           ) -> list[tuple[Tool, tuple[str, ...]]]:
    """Herramientas donde está cada palabra de ``query``, con las operaciones que coinciden.

    ``names``: nombres de operaciones o calculadoras por herramienta. Las palabras se buscan
    todas en la ficha, o todas en el nombre de una misma operación.
    """
    words = norm(query).split()
    out = []
    for tool in TOOLS:
        in_card = all(w in norm(f"{tool.name} {tool.desc}") for w in words)
        hits = tuple(n for n in (names or {}).get(tool.id, ())
                     if words and all(w in norm(n) for w in words))
        if in_card or hits:
            out.append((tool, hits))
    return out

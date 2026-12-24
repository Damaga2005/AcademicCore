# SPDX-License-Identifier: MIT
"""Datos medidos: de una tabla del laboratorio a la ley que siguen y a la magnitud física que se buscaba, con su error."""

from __future__ import annotations

import math
import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field

from academic_core.application.physics_desk import quantity, rounded, shown, with_unit
from academic_core.application.physics_terms import unit_text
from academic_core.application.point_table import Table, parse
from academic_core.domain.circuits.physics import ajuste_leyes as A
from academic_core.domain.circuits.physics.unidades import parse_unidad
from academic_core.errors import ValidationError

MAX_POINTS = 2000
_H, _QE, _MU0, _KE, _R, _KB = 6.62607015e-34, 1.602176634e-19, 1.25663706212e-6, 8.9875517923e9, 8.31446261815324, 1.380649e-23
_KINDS = ("m", "s", "kg", "A", "K", "mol", "N", "J", "W", "Pa", "V", "Ω", "Hz", "C", "F", "H", "T", "m/s", "m/s²", "m²", "m³", "s²", "1/m", "V/m", "W/m²", "m²/s²", "1/s²", "1/K", "1/m²", "1/N", "1/V", "1/A", "1/Pa", "A/m", "kg/m³", "S")
_SCALED = frozenset("m s A N J W Pa V Ω Hz C F H T".split())
_PREFIX = ((1e12, "T"), (1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p"))

LAWS: dict[str, tuple[str, str, tuple[tuple[str, int, float], ...]]] = {   # nombre, fórmula, parámetros (símbolo, potencia de y, potencia de x)
    "proporcional": ("Proporcional", "Y = a\\,X", (("a", 1, -1),)),
    "recta": ("Recta", "Y = a\\,X + b", (("a", 1, -1), ("b", 1, 0))),
    "cuadrado": ("Proporcional al cuadrado", "Y = a\\,X^2", (("a", 1, -2),)),
    "parabola": ("Parábola", "Y = c_0 + c_1 X + c_2 X^2", (("c₀", 1, 0), ("c₁", 1, -1), ("c₂", 1, -2))),
    "raiz": ("Proporcional a la raíz", "Y = a\\sqrt{X}", (("a", 1, -0.5),)),
    "inversa": ("Inversamente proporcional", "Y = \\frac{a}{X}", (("a", 1, 1),)),
    "inversa_cuadrado": ("Inversa del cuadrado", "Y = \\frac{a}{X^2}", (("a", 1, 2),)),
    "potencia": ("Potencia", "Y = a\\,X^n", (("a", 1, 0), ("n", 0, 0))),
    "exponencial": ("Exponencial", "Y = A\\,e^{-X/\\tau}", (("A", 1, 0), ("τ", 0, 1))),
    "exponencial_nivel": ("Exponencial con fondo", "Y = A\\,e^{-X/\\tau} + C", (("A", 1, 0), ("C", 1, 0), ("τ", 0, 1))),
    "carga": ("Se acerca a un tope", "Y = A\\left(1 - e^{-X/\\tau}\\right)", (("A", 1, 0), ("τ", 0, 1))),
    "seno": ("Oscilación", "Y = C + A\\sin\\left(\\frac{2\\pi X}{T} + \\varphi\\right)", (("s", 1, 0), ("c", 1, 0), ("C", 1, 0), ("T", 0, 1))),
    "amortiguada": ("Oscilación amortiguada", "Y = C + A\\,e^{-X/\\tau}\\sin\\left(\\frac{2\\pi X}{T} + \\varphi\\right)", (("s", 1, 0), ("c", 1, 0), ("C", 1, 0), ("T", 0, 1), ("τ", 0, 1))),
    "campana": ("Pico (campana de Gauss)", "Y = C + A\\,e^{-(X-m)^2/2\\sigma^2}", (("A", 1, 0), ("C", 1, 0), ("m", 0, 1), ("σ", 0, 1))),
    "resonancia": ("Resonancia", "Y = \\frac{A}{\\sqrt{1 + Q^2\\left(\\frac{X}{X_0} - \\frac{X_0}{X}\\right)^2}}", (("A", 1, 0), ("x₀", 0, 1), ("Q", 0, 0))),
    "conjugadas": ("Lente o espejo", "\\frac{1}{X} + \\frac{1}{Y} = \\frac{1}{f}", (("f", 0, 1),)),
}

TURNS: dict[str, tuple[str, str, Callable, Callable]] = {   # rótulo con ·, tex con ·, función, derivada
    "": ("·", "·", lambda v: v, lambda _v: 1.0),
    "cuadrado": ("·²", "·^2", lambda v: v * v, lambda v: 2 * v),
    "raiz": ("√·", "\\sqrt{·}", math.sqrt, lambda v: 0.5 / math.sqrt(v)),
    "inversa": ("1/·", "\\frac{1}{·}", lambda v: 1 / v, lambda v: -1 / (v * v)),
    "inversa_cuadrado": ("1/·²", "\\frac{1}{·^2}", lambda v: 1 / (v * v), lambda v: -2 / v ** 3),
    "ln": ("ln ·", "\\ln ·", math.log, lambda v: 1 / v),
    "seno": ("sen ·", "\\sin ·", math.sin, math.cos),
}


@dataclass(frozen=True)
class Known:
    """Un dato que hace falta además de la tabla."""

    label: str
    unit: str
    default: str = ""


KNOWN: dict[str, Known] = {
    "g": Known("Gravedad g", "m/s²", "9,81"), "m": Known("Masa m", "kg"), "R": Known("Resistencia R", "Ω"), "L": Known("Longitud del hilo L", "m"), "S": Known("Sección S", "m²"),
    "A": Known("Área de las placas A", "m²"), "n": Known("Espiras por metro n", "1/m"), "TK": Known("Temperatura T", "K"), "P": Known("Potencia que recibe P", "W"), "mm": Known("Masa m", "kg"), "mu": Known("Masa por longitud µ", "kg/m"),
}


@dataclass(frozen=True)
class Out:
    label: str
    unit: str
    f: Callable                                             # (parámetros en SI, datos en SI) → valor
    needs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Meaning:
    law: str
    x: str
    y: str
    title: str
    outs: tuple[Out, ...]
    note: str = ""


def _m(law: str, x: str, y: str, title: str, *outs: Out, note: str = "") -> Meaning:
    return Meaning(law, x, y, title, outs, note)


_PI2 = 4 * math.pi ** 2
_CROSS = "La ordenada en el origen debería ser cero: si se aparta mucho de su error, hay un error sistemático."
#: Primero, lo más concreto. «*» vale para cualquier magnitud.
MEANINGS: tuple[Meaning, ...] = (
    _m("recta", "s", "m", "Movimiento a velocidad constante", Out("Velocidad", "m/s", lambda p, k: p[0]), Out("Posición inicial", "m", lambda p, k: p[1])),
    _m("proporcional", "s", "m", "Movimiento a velocidad constante", Out("Velocidad", "m/s", lambda p, k: p[0])),
    _m("parabola", "s", "m", "Movimiento con aceleración constante", Out("Aceleración", "m/s²", lambda p, k: 2 * p[2]), Out("Velocidad inicial", "m/s", lambda p, k: p[1]), Out("Posición inicial", "m", lambda p, k: p[0])),
    _m("cuadrado", "s", "m", "Movimiento acelerado desde el reposo", Out("Aceleración", "m/s²", lambda p, k: 2 * p[0])),
    _m("raiz", "m", "s", "Péndulo simple, o caída desde una altura", Out("Gravedad, si es el periodo de un péndulo", "m/s²", lambda p, k: _PI2 / p[0] ** 2), Out("Gravedad, si es el tiempo de caída", "m/s²", lambda p, k: 2 / p[0] ** 2)),
    _m("recta", "m", "s²", "Péndulo simple: T² = 4π²·L/g", Out("Gravedad", "m/s²", lambda p, k: _PI2 / p[0]), Out("Longitud que falta por contar", "m", lambda p, k: p[1] / p[0]), note="Si falta longitud, suele ser el radio de la bola: se midió solo el hilo."),
    _m("proporcional", "m", "s²", "Péndulo simple: T² = 4π²·L/g", Out("Gravedad", "m/s²", lambda p, k: _PI2 / p[0])),
    _m("recta", "s", "m/s", "Aceleración constante", Out("Aceleración", "m/s²", lambda p, k: p[0]), Out("Velocidad inicial", "m/s", lambda p, k: p[1])),
    _m("carga", "s", "m/s", "Caída con rozamiento", Out("Velocidad límite", "m/s", lambda p, k: p[0]), Out("Tiempo de relajación", "s", lambda p, k: p[1])),
    _m("recta", "m", "N", "Ley de Hooke", Out("Constante del muelle", "N/m", lambda p, k: p[0]), Out("Fuerza sin alargar", "N", lambda p, k: p[1]), note=_CROSS),
    _m("proporcional", "m", "N", "Ley de Hooke", Out("Constante del muelle", "N/m", lambda p, k: p[0])),
    _m("recta", "N", "m", "Ley de Hooke", Out("Constante del muelle", "N/m", lambda p, k: 1 / p[0]), Out("Longitud sin carga", "m", lambda p, k: p[1])),
    _m("recta", "kg", "m", "Muelle con pesas", Out("Constante del muelle", "N/m", lambda p, k: k["g"] / p[0], ("g",)), Out("Longitud sin carga", "m", lambda p, k: p[1])),
    _m("proporcional", "kg", "m", "Muelle con pesas", Out("Constante del muelle", "N/m", lambda p, k: k["g"] / p[0], ("g",))),
    _m("recta", "kg", "s²", "Masa que oscila en un muelle: T² = 4π²·m/k", Out("Constante del muelle", "N/m", lambda p, k: _PI2 / p[0]), Out("Masa que el muelle añade", "kg", lambda p, k: p[1] / p[0]), note="Un muelle con masa se mueve como si un tercio de ella colgara del extremo."),
    _m("raiz", "kg", "s", "Masa que oscila en un muelle", Out("Constante del muelle", "N/m", lambda p, k: _PI2 / p[0] ** 2)),
    _m("recta", "kg", "N", "Peso y masa", Out("Gravedad", "N/kg", lambda p, k: p[0]), note=_CROSS),
    _m("proporcional", "kg", "N", "Peso y masa", Out("Gravedad", "N/kg", lambda p, k: p[0])),
    _m("recta", "N", "N", "Fuerza de rozamiento", Out("Coeficiente de rozamiento", "", lambda p, k: p[0]), note=_CROSS),
    _m("proporcional", "N", "N", "Fuerza de rozamiento", Out("Coeficiente de rozamiento", "", lambda p, k: p[0])),
    _m("recta", "m/s²", "N", "Segunda ley de Newton", Out("Masa", "kg", lambda p, k: p[0]), Out("Rozamiento", "N", lambda p, k: p[1])),
    _m("proporcional", "m/s²", "N", "Segunda ley de Newton", Out("Masa", "kg", lambda p, k: p[0])),
    _m("recta", "N", "m/s²", "Segunda ley de Newton", Out("Masa", "kg", lambda p, k: 1 / p[0])),
    _m("proporcional", "N", "m/s²", "Segunda ley de Newton", Out("Masa", "kg", lambda p, k: 1 / p[0])),
    _m("recta", "m", "Pa", "Presión en un fluido", Out("Densidad", "kg/m³", lambda p, k: p[0] / k["g"], ("g",)), Out("Presión en la superficie", "Pa", lambda p, k: p[1])),
    _m("raiz", "N", "m/s", "Onda en una cuerda: v = √(T/µ)", Out("Masa por longitud", "kg/m", lambda p, k: 1 / p[0] ** 2)),
    _m("recta", "1/m", "Hz", "Ondas: f = v/λ", Out("Velocidad de la onda", "m/s", lambda p, k: p[0]), note=_CROSS),
    _m("proporcional", "1/m", "Hz", "Ondas: f = v/λ", Out("Velocidad de la onda", "m/s", lambda p, k: p[0])),
    _m("inversa", "m", "Hz", "Ondas: f = v/λ", Out("Velocidad de la onda, si x es la longitud de onda", "m/s", lambda p, k: p[0])),
    _m("inversa", "Hz", "m", "Ondas: λ = v/f", Out("Velocidad de la onda", "m/s", lambda p, k: p[0])),
    _m("recta", "A", "V", "Ley de Ohm, o una pila con su resistencia interna", Out("Resistencia (si V crece con I)", "Ω", lambda p, k: p[0]), Out("Resistencia interna de la pila (si V baja)", "Ω", lambda p, k: -p[0]), Out("Fem, o tensión con corriente nula", "V", lambda p, k: p[1]), Out("Resistividad", "Ω·m", lambda p, k: p[0] * k["S"] / k["L"], ("L", "S"))),
    _m("proporcional", "A", "V", "Ley de Ohm", Out("Resistencia", "Ω", lambda p, k: p[0]), Out("Resistividad", "Ω·m", lambda p, k: p[0] * k["S"] / k["L"], ("L", "S"))),
    _m("recta", "V", "A", "Ley de Ohm", Out("Resistencia", "Ω", lambda p, k: 1 / p[0]), Out("Corriente sin tensión", "A", lambda p, k: p[1]), note=_CROSS),
    _m("proporcional", "V", "A", "Ley de Ohm", Out("Resistencia", "Ω", lambda p, k: 1 / p[0])),
    _m("recta", "m", "Ω", "Resistencia de un hilo", Out("Resistencia por metro", "Ω/m", lambda p, k: p[0]), Out("Resistencia de los contactos", "Ω", lambda p, k: p[1]), Out("Resistividad", "Ω·m", lambda p, k: p[0] * k["S"], ("S",))),
    _m("proporcional", "m", "Ω", "Resistencia de un hilo", Out("Resistividad", "Ω·m", lambda p, k: p[0] * k["S"], ("S",))),
    _m("recta", "°C", "Ω", "Resistencia y temperatura", Out("Resistencia a 0 °C", "Ω", lambda p, k: p[1]), Out("Coeficiente de temperatura, desde 0 °C", "1/K", lambda p, k: p[0] / p[1])),
    _m("recta", "°C", "Pa", "Gas a volumen constante", Out("Cero absoluto", "°C", lambda p, k: -p[1] / p[0]), Out("Presión a 0 °C", "Pa", lambda p, k: p[1])),
    _m("recta", "°C", "m³", "Gas a presión constante", Out("Cero absoluto", "°C", lambda p, k: -p[1] / p[0]), Out("Volumen a 0 °C", "m³", lambda p, k: p[1])),
    _m("recta", "°C", "m", "Dilatación", Out("Coeficiente de dilatación lineal", "1/K", lambda p, k: p[0] / p[1]), Out("Longitud a 0 °C", "m", lambda p, k: p[1])),
    _m("inversa", "m³", "Pa", "Ley de Boyle", Out("Producto p·V", "J", lambda p, k: p[0]), Out("Cantidad de gas", "mol", lambda p, k: p[0] / (_R * k["TK"]), ("TK",))),
    _m("inversa", "Pa", "m³", "Ley de Boyle", Out("Producto p·V", "J", lambda p, k: p[0]), Out("Cantidad de gas", "mol", lambda p, k: p[0] / (_R * k["TK"]), ("TK",))),
    _m("recta", "J", "K", "Calentar un cuerpo", Out("Capacidad calorífica", "J/K", lambda p, k: 1 / p[0]), Out("Calor específico", "J/(kg·K)", lambda p, k: 1 / (p[0] * k["mm"]), ("mm",))),
    _m("recta", "J", "°C", "Calentar un cuerpo", Out("Capacidad calorífica", "J/K", lambda p, k: 1 / p[0]), Out("Calor específico", "J/(kg·K)", lambda p, k: 1 / (p[0] * k["mm"]), ("mm",))),
    _m("recta", "s", "°C", "Calentar a potencia constante", Out("Ritmo de calentamiento", "K/s", lambda p, k: p[0]), Out("Calor específico", "J/(kg·K)", lambda p, k: k["P"] / (p[0] * k["mm"]), ("P", "mm"))),
    _m("exponencial_nivel", "s", "°C", "Enfriamiento de Newton", Out("Constante de tiempo", "s", lambda p, k: p[2]), Out("Temperatura del ambiente", "°C", lambda p, k: p[1]), Out("Temperatura al empezar", "°C", lambda p, k: p[0] + p[1])),
    _m("recta", "V", "C", "Carga de un condensador", Out("Capacidad", "F", lambda p, k: p[0]), note=_CROSS),
    _m("proporcional", "V", "C", "Carga de un condensador", Out("Capacidad", "F", lambda p, k: p[0])),
    _m("exponencial", "s", "V", "Descarga de un condensador", Out("Constante de tiempo", "s", lambda p, k: p[1]), Out("Tensión al empezar", "V", lambda p, k: p[0]), Out("Capacidad", "F", lambda p, k: p[1] / k["R"], ("R",))),
    _m("exponencial", "s", "A", "Descarga de un condensador, o de una bobina", Out("Constante de tiempo", "s", lambda p, k: p[1]), Out("Capacidad, si es un condensador", "F", lambda p, k: p[1] / k["R"], ("R",)), Out("Inductancia, si es una bobina", "H", lambda p, k: p[1] * k["R"], ("R",))),
    _m("carga", "s", "V", "Carga de un condensador", Out("Constante de tiempo", "s", lambda p, k: p[1]), Out("Tensión final", "V", lambda p, k: p[0]), Out("Capacidad", "F", lambda p, k: p[1] / k["R"], ("R",))),
    _m("carga", "s", "A", "Corriente en una bobina", Out("Constante de tiempo", "s", lambda p, k: p[1]), Out("Corriente final", "A", lambda p, k: p[0]), Out("Inductancia", "H", lambda p, k: p[1] * k["R"], ("R",))),
    _m("inversa", "m", "F", "Condensador plano", Out("Permitividad entre las placas", "F/m", lambda p, k: p[0] / k["A"], ("A",))),
    _m("inversa", "m", "T", "Campo de un hilo recto: B = µ₀·I/(2π·r)", Out("Corriente", "A", lambda p, k: 2 * math.pi * p[0] / _MU0)),
    _m("recta", "A", "T", "Campo de un solenoide: B = µ₀·n·I", Out("Permeabilidad", "H/m", lambda p, k: p[0] / k["n"], ("n",)), Out("Espiras por metro, si es aire", "1/m", lambda p, k: p[0] / _MU0), Out("Campo sin corriente (el de la Tierra)", "T", lambda p, k: p[1])),
    _m("proporcional", "A", "T", "Campo de un solenoide: B = µ₀·n·I", Out("Permeabilidad", "H/m", lambda p, k: p[0] / k["n"], ("n",)), Out("Espiras por metro, si es aire", "1/m", lambda p, k: p[0] / _MU0)),
    _m("inversa", "m", "V", "Potencial de una carga", Out("Carga", "C", lambda p, k: p[0] / _KE)),
    _m("inversa_cuadrado", "m", "V/m", "Campo de una carga", Out("Carga", "C", lambda p, k: p[0] / _KE)),
    _m("inversa_cuadrado", "m", "W/m²", "Intensidad que se reparte en una esfera", Out("Potencia de la fuente", "W", lambda p, k: 4 * math.pi * p[0])),
    _m("inversa_cuadrado", "m", "*", "Se reparte en una esfera", Out("Valor a un metro", "y", lambda p, k: p[0])),
    _m("recta", "Hz", "V", "Efecto fotoeléctrico: e·V = h·ν − W", Out("Constante de Planck", "J·s", lambda p, k: p[0] * _QE), Out("Trabajo de extracción", "eV", lambda p, k: -p[1]), Out("Frecuencia umbral", "Hz", lambda p, k: -p[1] / p[0])),
    _m("conjugadas", "m", "m", "Lente convergente o espejo cóncavo", Out("Distancia focal", "m", lambda p, k: p[0]), Out("Potencia de la lente", "1/m", lambda p, k: 1 / p[0]), note="Las dos distancias, en positivo."),
    _m("recta", "1/m", "1/m", "Lente: 1/s' = 1/f − 1/s", Out("Distancia focal", "m", lambda p, k: 1 / p[1]), Out("Pendiente (debería ser −1)", "", lambda p, k: p[0])),
    _m("recta", "sen", "sen", "Ley de Snell", Out("Índice de refracción, si x es el seno del ángulo mayor", "", lambda p, k: 1 / p[0]), note=_CROSS),
    _m("proporcional", "sen", "sen", "Ley de Snell", Out("Índice de refracción, si x es el seno del ángulo mayor", "", lambda p, k: 1 / p[0])),
    _m("recta", "s", "ln", "Exponencial en escala logarítmica", Out("Constante de tiempo", "s", lambda p, k: -1 / p[0]), Out("Semivida", "s", lambda p, k: -math.log(2) / p[0])),
    _m("recta", "m", "ln", "Absorción en escala logarítmica", Out("Coeficiente de absorción", "1/m", lambda p, k: -p[0]), Out("Espesor que deja la mitad", "m", lambda p, k: -math.log(2) / p[0])),
    _m("recta", "ln", "ln", "Ley potencial en escala log-log", Out("Exponente", "", lambda p, k: p[0])),
    _m("potencia", "K", "*", "Radiación de un cuerpo caliente", Out("Exponente (4 en la ley de Stefan-Boltzmann)", "", lambda p, k: p[1])),
    _m("resonancia", "Hz", "*", "Resonancia de un circuito RLC o de un oscilador", Out("Frecuencia de resonancia", "Hz", lambda p, k: p[1]), Out("Factor de calidad", "", lambda p, k: abs(p[2])), Out("Ancho de banda (−3 dB)", "Hz", lambda p, k: p[1] / abs(p[2]))),
    _m("exponencial", "s", "*", "Decaimiento", Out("Constante de tiempo", "s", lambda p, k: p[1]), Out("Semivida", "s", lambda p, k: p[1] * math.log(2)), Out("Constante de desintegración", "1/s", lambda p, k: 1 / p[1])),
    _m("exponencial_nivel", "s", "*", "Decaimiento con fondo", Out("Constante de tiempo", "s", lambda p, k: p[2]), Out("Semivida", "s", lambda p, k: p[2] * math.log(2)), Out("Fondo", "y", lambda p, k: p[1])),
    _m("exponencial", "m", "*", "Absorción (Beer-Lambert)", Out("Coeficiente de absorción", "1/m", lambda p, k: 1 / p[1]), Out("Espesor que deja la mitad", "m", lambda p, k: p[1] * math.log(2)), Out("Valor sin absorbente", "y", lambda p, k: p[0])),
    _m("seno", "s", "*", "Oscilación", Out("Periodo", "s", lambda p, k: p[3]), Out("Frecuencia", "Hz", lambda p, k: 1 / p[3]), Out("Amplitud", "y", lambda p, k: math.hypot(p[0], p[1])), Out("Constante del muelle, si cuelga una masa", "N/m", lambda p, k: k["m"] * _PI2 / p[3] ** 2, ("m",)), Out("Longitud, si es un péndulo", "m", lambda p, k: k["g"] * p[3] ** 2 / _PI2, ("g",))),
    _m("amortiguada", "s", "*", "Oscilación amortiguada", Out("Periodo", "s", lambda p, k: p[3]), Out("Tiempo en que la amplitud baja a 1/e", "s", lambda p, k: p[4]), Out("Factor de calidad", "", lambda p, k: math.pi * p[4] / p[3]), Out("Amplitud al empezar", "y", lambda p, k: math.hypot(p[0], p[1])), Out("Frecuencia", "Hz", lambda p, k: 1 / p[3])),
    _m("seno", "m", "*", "Onda en el espacio", Out("Longitud de onda", "m", lambda p, k: p[3]), Out("Amplitud", "y", lambda p, k: math.hypot(p[0], p[1]))),
    _m("campana", "*", "*", "Pico", Out("Centro", "x", lambda p, k: p[2]), Out("Anchura a media altura", "x", lambda p, k: 2 * math.sqrt(2 * math.log(2)) * abs(p[3])), Out("Altura sobre el fondo", "y", lambda p, k: p[0])),
    _m("potencia", "*", "*", "Ley potencial", Out("Exponente", "", lambda p, k: p[1])),
)


@dataclass(frozen=True)
class Line:
    """Una magnitud con su error, ya escrita."""

    label: str
    text: str
    unit: str
    value: float
    u: float


@dataclass(frozen=True)
class Ask:
    text: str
    x: int = 0
    y: int = 1
    turn_x: str = ""
    turn_y: str = ""
    err_x: str = ""                                         # «0,01», «2 %», «col:2» o vacío
    err_y: str = ""
    law: str = ""
    known: tuple[tuple[str, str], ...] = ()
    target: str = ""                                        # valor aceptado de la primera magnitud


@dataclass
class Study:
    table: Table
    ask: Ask
    x_name: str = ""
    y_name: str = ""
    x_unit: str = ""
    y_unit: str = ""
    points: list[tuple[float, float]] = field(default_factory=list)
    ux: list[float] = field(default_factory=list)
    uy: list[float] = field(default_factory=list)
    fits: list[tuple[A.Ajustada, Meaning | None]] = field(default_factory=list)
    now: int = -1
    formula: str = ""
    params: list[Line] = field(default_factory=list)
    lines: list[Line] = field(default_factory=list)
    wants: list[tuple[str, Known, str]] = field(default_factory=list)
    verdict: list[tuple[str, str]] = field(default_factory=list)        # (nivel, texto)
    compared: str = ""
    dropped: int = 0

    @property
    def fit(self) -> A.Ajustada | None:
        return self.fits[self.now][0] if self.now >= 0 else None

    @property
    def meaning(self) -> Meaning | None:
        return self.fits[self.now][1] if self.now >= 0 else None


def kind(unit: str) -> tuple[str, float]:
    """La magnitud de una unidad y su factor a la unidad de referencia: «cm» → («m», 0,01)."""
    u = unit.strip()
    if not u:
        return "", 1.0
    if u in ("°C", "ºC", "C°", "celsius"):
        return "°C", 1.0
    info = parse_unidad(u)
    if info is None:
        return "?", 1.0
    if not any(info[0]):
        return "", info[1]
    for k in _KINDS:
        ref = parse_unidad(k)
        if ref and ref[0] == info[0]:
            return k, info[1] / ref[1]
    return "?", 1.0


def _error(spec: str, values: list[float], rows: list, unit: str, what: str) -> list[float]:
    s = spec.strip()
    if not s:
        return [0.0] * len(values)
    if s.startswith("col:"):
        i = int(s[4:])
        got = [r[i] for r in rows]
        if any(v is None or v < 0 for v in got):
            raise ValidationError(f"BAD_INPUT: en la columna de errores de {what} falta alguno, o es negativo")
        return got
    if s.endswith("%"):
        r = abs(quantity(s[:-1], "", f"el error de {what}")) / 100
        return [abs(v) * r for v in values]
    return [abs(quantity(s, unit, f"el error de {what}", "delta_T" if unit in ("K", "°C") else ""))] * len(values)


def _turned(unit: str, turn: str) -> str:
    if turn in ("ln", "seno") or not unit:
        return ""
    simple = bool(re.fullmatch(r"[^\W\d]+", unit))
    u = unit if simple else f"({unit})"
    return {"": unit, "cuadrado": f"{u}²", "raiz": f"√{u}", "inversa": f"1/{u}", "inversa_cuadrado": f"1/{u}²"}[turn]


def _tex_name(name: str, unit_like: str = "") -> str:
    greek = {"α": "\\alpha", "β": "\\beta", "γ": "\\gamma", "δ": "\\delta", "θ": "\\theta", "λ": "\\lambda", "µ": "\\mu", "μ": "\\mu", "ν": "\\nu", "ρ": "\\rho", "σ": "\\sigma", "τ": "\\tau", "φ": "\\varphi", "ω": "\\omega", "Δ": "\\Delta", "Φ": "\\Phi", "Ω": "\\Omega"}
    n = name.strip()
    if n in greek:
        return greek[n]
    if re.fullmatch(r"[A-Za-z]", n):
        return n
    m = re.fullmatch(r"([A-Za-z])_?(\w{1,3})", n)
    if m and (m[2].isdigit() or "_" in n):
        return f"{m[1]}_{{{m[2]}}}"
    return "\\text{" + re.sub(r"[^\w ,.'áéíóúñÁÉÍÓÚÑ-]", " ", n).strip() + "}"


def scaled(v: float, u: float, unit: str) -> tuple[float, float, str]:
    """El prefijo que deja la cifra entre 1 y 1000."""
    if unit in _SCALED and v and not 0.1 <= abs(v) < 1e4:
        k, p = next(((k, p) for k, p in _PREFIX if abs(v) >= k), _PREFIX[-1])
        return v / k, u / k, p + unit
    return v, u, unit


def line(label: str, v: float, u: float, unit: str) -> Line:
    v, u, unit = scaled(v, u, unit)
    if not math.isfinite(v):
        return Line(label, "no existe", "", v, u)
    if u and math.isfinite(u) and u < 1e4 * abs(v or u):
        a, b = rounded(v, u)
        return Line(label, f"{a} ± {b}", unit, v, u)
    return Line(label, shown(v, 5), unit, v, u)


def said(item: Line) -> str:
    return with_unit(f"({item.text})" if "±" in item.text and "·10" in item.text else item.text, item.unit)


def _si(law: str, p, fx: float, fy: float) -> list[float]:
    """Los parámetros con x e y en unidades SI."""
    spec = LAWS[law][2]
    out = [v * fy ** a * fx ** b for v, (_s, a, b) in zip(p, spec)]
    if law == "potencia":
        out[0] = p[0] * fy / fx ** p[1]
    return out


def _meaning(law: str, kx: str, ky: str) -> Meaning | None:
    return next((m for m in MEANINGS if m.law == law and m.x in (kx, "*") and m.y in (ky, "*") and (m.x == kx or kx not in ("", "ln", "sen") or m.law in ("campana", "potencia"))), None)


def _disguised(fit: A.Ajustada, X: list[float]) -> bool:
    """Una ley con su forma fuera de los datos es una recta o una parábola disfrazada: no se propone."""
    lo, hi = min(X), max(X)
    if fit.ley in ("carga", "exponencial_nivel"):
        return abs(fit.p[-1]) > 20 * (hi - lo)
    if fit.ley == "campana":
        return not lo <= fit.p[2] <= hi
    if fit.ley in ("seno", "amortiguada"):
        return abs(fit.p[3]) > 2 * (hi - lo)
    return fit.ley == "resonancia" and not lo <= fit.p[1] <= hi


def study(ask: Ask) -> Study:
    """Todo lo que se puede decir de una tabla de medidas."""
    table = parse(ask.text)
    out = Study(table, ask)
    n = len(table.columns)
    if n < 2:
        return out
    x, y = ask.x if ask.x < n else 0, ask.y if ask.y < n else 1
    rows = [r for r in table.rows if r[x] is not None and r[y] is not None]
    if len(rows) > MAX_POINTS:
        raise ValidationError(f"BAD_INPUT: son demasiadas medidas; el máximo es {MAX_POINTS}")
    cx, cy = table.columns[x], table.columns[y]
    rx, ry = [r[x] for r in rows], [r[y] for r in rows]
    ex, ey = _error(ask.err_x, rx, rows, cx.unit, cx.name), _error(ask.err_y, ry, rows, cy.unit, cy.name)
    (kx, fx), (ky, fy) = kind(cx.unit), kind(cy.unit)
    fix = fx if ask.turn_x == "seno" else 1.0
    fiy = fy if ask.turn_y == "seno" else 1.0
    (lx, _tx, gx, dx), (ly, _ty, gy, dy) = TURNS[ask.turn_x], TURNS[ask.turn_y]
    kept = []
    for a, b, u, v in zip(rx, ry, ex, ey):
        try:
            q = (gx(a * fix), gy(b * fiy), abs(dx(a * fix)) * u * fix if u else 0.0, abs(dy(b * fiy)) * v * fiy if v else 0.0)
        except (ValueError, ZeroDivisionError, OverflowError):
            continue
        if all(map(math.isfinite, q)):
            kept.append(q)
    out.dropped = len(rows) - len(kept)
    out.points, out.ux, out.uy = [(q[0], q[1]) for q in kept], [q[2] for q in kept], [q[3] for q in kept]
    out.x_name, out.y_name = lx.replace("·", cx.name), ly.replace("·", cy.name)
    out.x_unit, out.y_unit = _turned(unit_text(cx.unit), ask.turn_x), _turned(unit_text(cy.unit), ask.turn_y)
    if len(kept) < 3:
        return out

    def after(k: str, f: float, turn: str) -> tuple[str, float]:
        if turn in ("ln", "seno"):
            return ("ln" if turn == "ln" else "sen"), 1.0
        if not turn or k in ("", "?"):
            return k, f
        if turn == "raiz":
            return "?", math.sqrt(f)
        power = {"cuadrado": 2, "inversa": -1, "inversa_cuadrado": -2}[turn]
        name, extra = kind(_turned("K" if k == "°C" else k, turn))
        return name, f ** power * extra
    kx, fx = after(kx, fx, ask.turn_x)
    ky, fy = after(ky, fy, ask.turn_y)
    noise = max((max(map(abs, (q[1] for q in out.points))) * 1e-12, 1e-300))
    seen = []
    for law in LAWS:
        k = len(LAWS[law][2])
        if len(kept) <= k and law != ask.law or len(kept) < k:
            continue
        fit = A.ajustar(law, out.points, out.uy, out.ux)
        if fit is None or not all(math.isfinite(v) for v in fit.p):
            continue
        if law != ask.law and _disguised(fit, [q[0] for q in out.points]):
            continue
        seen.append((fit, _meaning(law, kx, ky)))
    if not seen:
        return out
    seen.sort(key=lambda s: s[0].bic)
    best = seen[0][0].bic
    if min(s[0].desviacion for s in seen) < noise:          # datos exactos: la más sencilla que pasa por todos
        seen.sort(key=lambda s: (s[0].desviacion > noise, len(s[0].p), s[0].bic))
        best = seen[0][0].bic
    out.fits = seen
    named = [i for i, s in enumerate(seen) if s[1] and s[1].x != "*" and (s[0].bic - best < 6 or s[0].desviacion < noise)]
    out.now = next((i for i, s in enumerate(seen) if s[0].ley == ask.law), named[0] if named else 0)
    _tell(out, (kx, fx), (ky, fy))
    return out


def _per(a: str, b: str, power: float) -> str:
    if not b or not power:
        return a
    simple = bool(re.fullmatch(r"[^\W\d]+", b))
    t = b if simple else f"({b})"
    exp = {1: "", 2: "²", 0.5: "^½"}.get(abs(power), f"^{abs(power):g}")
    if power > 0:
        return f"{a}·{t}{exp}" if a else f"{t}{exp}"
    return f"{a or '1'}/{t}{exp}"


def _tell(out: Study, x: tuple[str, float], y: tuple[str, float]) -> None:
    fit, meaning = out.fits[out.now]
    law, ask = fit.ley, out.ask
    cx, cy = (out.table.columns[i if i < len(out.table.columns) else j] for i, j in ((ask.x, 0), (ask.y, 1)))
    tx, ty = TURNS[ask.turn_x][1].replace("·", _tex_name(cx.name)), TURNS[ask.turn_y][1].replace("·", _tex_name(cy.name))
    inner = f"\\left({tx}\\right)" if ask.turn_x and law in ("cuadrado", "parabola", "inversa_cuadrado", "potencia") else tx
    out.formula = re.sub(r"X(?![_{])|X(?=_0)", lambda m: "@", LAWS[law][1]).replace("@_0", "@@").replace("@@", f"{tx}_0" if re.fullmatch(r"\\?\w+", tx) else "x_0").replace("@", inner).replace("Y", ty)
    if law in ("seno", "amortiguada"):
        amp, ph = A.derivado(fit, lambda p: math.hypot(p[0], p[1])), A.derivado(fit, lambda p: math.atan2(p[1], p[0]))
        out.params = [line("A", *amp, out.y_unit), line("φ", *ph, "rad")] + [line(s, fit.p[i], fit.u(i), out.y_unit if a else out.x_unit) for i, (s, a, _b) in enumerate(LAWS[law][2]) if i > 1]
    else:
        for i, (s, a, b) in enumerate(LAWS[law][2]):
            if law == "potencia" and i == 0:
                unit = f"{out.y_unit}/{out.x_unit}^n" if out.x_unit else out.y_unit
            else:
                unit = _per(out.y_unit if a else "", out.x_unit, b)
            out.params.append(line(s, fit.p[i], fit.u(i), unit))
    if meaning and "?" not in (x[0] if meaning.x != "*" else "", y[0] if meaning.y != "*" else ""):
        given = dict(ask.known)
        k: dict[str, float] = {}
        for name in dict.fromkeys(n for o in meaning.outs for n in o.needs):
            d = KNOWN[name]
            text = given.get(name, d.default)
            out.wants.append((name, d, text))
            if text.strip():
                k[name] = quantity(text, d.unit, f"«{d.label}»")
        for o in meaning.outs:
            if not set(o.needs) <= set(k):
                continue
            fx, fy = (1.0 if o.unit == "x" else x[1]), (1.0 if o.unit == "y" else y[1])
            try:
                v, u = A.derivado(fit, lambda p: o.f(_si(law, p, fx, fy), k))
            except (ZeroDivisionError, ValueError, OverflowError):
                continue
            unit = {"x": out.x_unit, "y": out.y_unit}.get(o.unit, o.unit)
            mine = next(((n, f) for (k_, f), n in ((y, out.y_unit), (x, out.x_unit)) if k_ == o.unit and n and k_ not in ("", "?")), None)
            if mine:                                        # en la unidad de la tabla: minutos, centímetros
                v, u, unit = v / mine[1], u / mine[1], mine[0]
            if "(si V" in o.label and v < 0:
                continue
            out.lines.append(line(o.label, v, u, unit))
    _judge(out)


def _judge(out: Study) -> None:
    fit = out.fit
    n = len(out.points)
    if fit.con_errores and fit.grados:
        p = A.probabilidad(fit.ji2, fit.grados)
        head = f"χ²/ν = {shown(fit.ji2 / fit.grados, 3)} con {fit.grados} grados de libertad"
        if p < 0.01:
            out.verdict.append(("bad", f"{head}: los puntos se apartan de la ley más de lo que explican tus errores. O la ley no es ésta, o los errores son mayores."))
        elif p > 0.995:
            out.verdict.append(("warn", f"{head}: los puntos caen mejor de lo que permiten tus errores. Seguramente los has puesto demasiado grandes."))
        else:
            out.verdict.append(("ok", f"{head}: la ley explica los datos dentro de tus errores (probabilidad {shown(100 * p, 2)} %)."))
    elif fit.grados:
        out.verdict.append(("ok", f"R² = {shown(fit.r2, 6)}. Sin errores de medida, los de los parámetros salen de lo que se dispersan los puntos y no se puede comprobar si la ley es la correcta."))
    else:
        out.verdict.append(("warn", "Hay tantos parámetros como medidas: la curva pasa por todas y no se puede dar error."))
    if A.rachas(fit.residuos) < 0.025 and fit.desviacion > 1e-12 * max(abs(y) for _x, y in out.points):
        out.verdict.append(("warn", "Los residuos no están repartidos al azar: van por zonas, señal de que a la ley le falta algo."))
    if fit.grados > 2:
        far = [i for i, r in enumerate(fit.normales) if abs(r) > 3]
        if far:
            out.verdict.append(("warn", ("La medida " if len(far) == 1 else "Las medidas ") + ", ".join(str(i + 1) for i in far[:5]) + (" está" if len(far) == 1 else " están") + " a más de tres desviaciones de la curva. Repásala antes de quitarla." if len(far) == 1 else " y ".join([", ".join(str(i + 1) for i in far[:5])]) + ": medidas a más de tres desviaciones de la curva. Repásalas antes de quitarlas."))
    if n < 6:
        out.verdict.append(("warn", f"Con {n} medidas casi cualquier curva encaja: elige la ley por la física, no por el ajuste."))
    if out.ask.target.strip() and out.lines:
        m = out.lines[0]
        ref = quantity(out.ask.target, m.unit, f"el valor aceptado de «{m.label}»")
        off = m.value - ref
        text = f"Se aparta un {shown(100 * abs(off / ref), 2)} % del aceptado" if ref else "Diferencia con el aceptado: " + with_unit(shown(off, 3), m.unit)
        if abs(off) <= 1e-9 * abs(ref):
            text = "Coincide con el aceptado."
        elif m.u:
            t = abs(off) / m.u
            text += f", {shown(t, 2)} veces su error: " + ("es compatible." if t <= 2 else "está en el límite." if t <= 3 else "no es compatible. Busca un error sistemático.")
        out.compared = text


def curve(out: Study, count: int = 300) -> list[tuple[float, float]]:
    """La ley, algo más allá de los datos y hasta el cero si está cerca."""
    X = [q[0] for q in out.points]
    lo, hi = min(X), max(X)
    wide = hi - lo
    a = 0.0 if 0 <= lo < 0.35 * wide else lo - 0.04 * wide
    b = hi + 0.04 * wide
    pts = []
    for i in range(count + 1):
        x = a + (b - a) * i / count
        try:
            y = A.valor(out.fit, x)
        except (ValueError, ZeroDivisionError, OverflowError):
            y = math.nan
        pts.append((x, y))
    return pts


def report(out: Study) -> str:
    """El resultado, para pegarlo en la memoria de la práctica."""
    fit = out.fit
    if fit is None:
        return ""
    title = LAWS[fit.ley][0] + (f" · {out.meaning.title}" if out.meaning else "")
    text = [title, "", f"{len(out.points)} medidas de {out.y_name}" + (f" ({out.y_unit})" if out.y_unit else "") + f" frente a {out.x_name}" + (f" ({out.x_unit})" if out.x_unit else ""), "", "Ajuste"]
    text += [f"  {p.label} = {said(p)}" for p in out.params]
    if out.lines:
        text += ["", "Resultados"] + [f"  {m.label} = {said(m)}" for m in out.lines]
    text += [f"  {out.compared}"] if out.compared else []
    text += ["", "Comprobación"] + [f"  {t}" for _l, t in out.verdict]
    return "\n".join([*text, "", "El ± es una incertidumbre típica (k = 1)."])


# -- prácticas -------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Practice:
    id: str
    name: str
    head: str
    make: Callable[[random.Random], list[tuple[float, ...]]]
    digits: tuple[int, ...]
    truth: str                                              # con qué se ha simulado
    turn_x: str = ""
    turn_y: str = ""
    err_x: str = ""
    err_y: str = ""
    law: str = ""
    target: str = ""


def _span(a: float, b: float, n: int) -> list[float]:
    return [a + (b - a) * i / (n - 1) for i in range(n)]


PRACTICES: tuple[Practice, ...] = (
    Practice("pendulo", "Péndulo: medir g", "L (m), T (s)", lambda r: [(x, 2 * math.pi * math.sqrt(x / 9.81) + r.gauss(0, 0.01)) for x in _span(0.2, 1.1, 10)], (3, 3), "g = 9,81 m/s² y 0,01 s de error al cronometrar", "", "cuadrado", "0,001", "0,01", "recta", "9,81"),
    Practice("muelle", "Muelle: ley de Hooke", "m (g), x (cm)", lambda r: [(x, x / 1000 * 9.81 / 25 * 100 + 12 + r.gauss(0, 0.1)) for x in _span(50, 400, 8)], (0, 1), "k = 25 N/m y 0,1 cm de error", err_y="0,1", law="recta"),
    Practice("caida", "Caída libre", "t (s), y (m)", lambda r: [(x, 4.905 * x * x + r.gauss(0, 0.01)) for x in _span(0.1, 0.8, 12)], (3, 3), "g = 9,81 m/s² y 1 cm de error", err_y="0,01", law="cuadrado", target="9,81"),
    Practice("pila", "Pila: fem y resistencia interna", "I (A), V (V)", lambda r: [(x, 4.5 - 1.3 * x + r.gauss(0, 0.01)) for x in _span(0.1, 1.2, 10)], (2, 3), "4,5 V, 1,3 Ω y 0,01 V de error", err_y="0,01", law="recta"),
    Practice("descarga", "Descarga de un condensador", "t (ms), V (V)", lambda r: [(x, 5 * math.exp(-x / 47) + r.gauss(0, 0.03)) for x in _span(0, 150, 16)], (0, 2), "τ = 47 ms y 0,03 V de error", err_y="0,03", law="exponencial"),
    Practice("enfriar", "Enfriamiento de Newton", "t (min), T (°C)", lambda r: [(x, 21 + 62 * math.exp(-x / 14) + r.gauss(0, 0.3)) for x in _span(0, 50, 18)], (1, 1), "21 °C de ambiente, τ = 14 min y 0,3 °C de error", err_y="0,3", law="exponencial_nivel"),
    Practice("lente", "Lente: distancia focal", "s (cm), s' (cm)", lambda r: [(x, 15 * x / (x - 15) + r.gauss(0, 0.3)) for x in (20, 22, 25, 30, 35, 40, 50, 60)], (1, 1), "f = 15 cm y 0,3 cm de error", err_y="0,3", law="conjugadas"),
    Practice("planck", "Fotoeléctrico: constante de Planck", "ν (THz), V (V)", lambda r: [(x, 4.135667e-3 * x - 1.9 + r.gauss(0, 0.02)) for x in (519, 549, 688, 740, 821)], (0, 2), "h = 6,626·10⁻³⁴ J·s, W = 1,9 eV y 0,02 V de error", err_y="0,02", law="recta", target="6,62607·10⁻³⁴"),
    Practice("boyle", "Ley de Boyle", "V (mL), p (kPa)", lambda r: [(x, 2432 / x + r.gauss(0, 0.8)) for x in _span(15, 50, 8)], (0, 1), "p·V = 2,432 J y 0,8 kPa de error", err_y="0,8", law="inversa"),
    Practice("rlc", "Resonancia de un RLC serie", "f (kHz), I (mA)", lambda r: [(x, 20 / math.sqrt(1 + 64 * (x / 5 - 5 / x) ** 2) + r.gauss(0, 0.15)) for x in _span(3.5, 6.8, 23)], (2, 2), "5 kHz, Q = 8 y 0,15 mA de error", err_y="0,15", law="resonancia"),
    Practice("amortiguado", "Oscilador amortiguado", "t (s), x (cm)", lambda r: [(x, 6 * math.exp(-x / 8) * math.sin(2 * math.pi * x / 1.6 + 1.2) + r.gauss(0, 0.1)) for x in _span(0, 12, 80)], (2, 2), "T = 1,6 s, τ = 8 s y 0,1 cm de error", err_y="0,1", law="amortiguada"),
    Practice("desintegracion", "Desintegración con fondo", "t (min), cuentas", lambda r: [(x, round(r.gauss(m := 900 * math.exp(-x / 3.7) + 40, math.sqrt(m)))) for x in _span(0, 24, 25)], (0, 0), "semivida 2,565 min, fondo 40 y error √N", err_y="raiz", law="exponencial_nivel"),
)


def practice(pid: str) -> tuple[Ask, str]:
    """Una práctica con datos simulados (siempre los mismos), y con qué se han simulado."""
    p = next(q for q in PRACTICES if q.id == pid)
    rows = p.make(random.Random(pid))
    counting = p.err_y == "raiz"
    body = [", ".join(f"{v:.{d}f}" for v, d in zip(r, p.digits)) + (f", {max(1.0, math.sqrt(r[1])):.1f}" if counting else "") for r in rows]
    return Ask("\n".join([p.head + (", ± cuentas" if counting else ""), *body]), 0, 1, p.turn_x, p.turn_y, p.err_x, "col:2" if counting else p.err_y, p.law, (), p.target), p.truth


def error_column(table: Table, of: int) -> int:
    """La columna que lleva los errores de otra, por su nombre: «± T», «ΔT», «σ_T», «u(T)», «error T». −1 si no hay."""
    name = table.columns[of].name.lower()
    marks = r"±|Δ|∆|σ|err(?:or)?|u|d|delta|sigma|inc(?:ertidumbre)?"
    for i, c in enumerate(table.columns):
        t = f"{c.name} {c.unit}" if c.name.lower() in ("u", "σ", "±") else c.name
        if i != of and re.fullmatch(rf"(?:{marks})[\s_.(]*(?:de |del |en )?{re.escape(name)}\)?", t, re.I):
            return i
    return -1


__all__ = ["Ask", "KNOWN", "Known", "LAWS", "Line", "MAX_POINTS", "MEANINGS", "Meaning", "PRACTICES", "Practice", "Study", "TURNS", "curve", "error_column", "kind", "line", "practice", "report", "said", "study"]

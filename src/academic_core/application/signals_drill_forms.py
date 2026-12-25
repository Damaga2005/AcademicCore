# SPDX-License-Identifier: MIT
"""Los ejercicios de Señales y sistemas: qué se pregunta en cada tema y dificultad. Los números de la solución son del motor
(``domain/signals``); aquí solo se eligen los datos, se redacta y se dice qué despiste da cada resultado equivocado."""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction as F
from random import Random

from academic_core.application.discrete_system import equation_text, num, transfer_text
from academic_core.domain.signals import calculators_suite as K
from academic_core.domain.signals import closed_convolution as C
from academic_core.domain.signals import piecewise_sequence as Q
from academic_core.domain.signals import sampling_rules as M
from academic_core.domain.signals import system_analysis as A
from academic_core.domain.signals import system_text as W
from academic_core.domain.signals.backend import backend
from academic_core.domain.signals.conv import db_to_mag, k_to_f, power_to_db
from academic_core.domain.signals.conv_view import circular_convolve_discrete
from academic_core.domain.signals.dft_model import zero_at
from academic_core.domain.signals.library import Tone, evaluate_tones
from academic_core.domain.signals.parameter_estimation import crlb_amplitude
from academic_core.domain.signals.windows import WindowKind, get_window_samples

LEVELS = (("facil", "Fácil"), ("media", "Media"), ("dificil", "Difícil"))
TOPICS = (("senales", "Periodo y energía"), ("convolucion", "Convolución"), ("propiedades", "Propiedades"), ("sistemas", "Sistemas y H(z)"), ("respuesta", "Respuesta en frecuencia"),
          ("muestreo", "Muestreo"), ("dft", "DFT y ventanas"), ("filtros", "Filtros"), ("cuantizacion", "Cuantificación"), ("multiplex", "Multiplexado y cambio de tasa"), ("ruido", "Ruido y estimación"))


@dataclass(frozen=True)
class Item:
    """``kind``: number (1 %), whole (exacto), seq (lista), complex, choice. ``slips``: [valor equivocado, qué ha pasado]."""

    ask: str
    kind: str
    value: object
    unit: str
    hints: tuple[str, ...]
    steps: tuple[tuple[str, str], ...]                      # (título, cuenta)
    slips: tuple[tuple[float, str], ...] = ()
    options: tuple[str, ...] = ()
    said: str = ""                                          # el nombre de lo que se pide: «y[n]», «f»
    open: tuple = ()                                        # (pantalla, textos)


def _listed(values, start: int = 0) -> str:
    return "{" + "; ".join(("↑" if start + i == 0 else "") + num(v) for i, v in enumerate(values)) + "}" + ("" if start <= 0 < start + len(values) else f", desde n = {num(start)}")


def _typed(values, start: int) -> str:
    """La misma lista como la lee la app: una δ por muestra."""
    return " + ".join(f"({v})·δ[n{-(start + i):+d}]" if start + i else f"({v})·δ[n]" for i, v in enumerate(values) if v)


def _whole_list(d: Random, n: int, top: int, below: bool = False) -> list[int]:
    out = [d.choice([v for v in range(-top if below else 1, top + 1) if v]) for _ in range(n)]
    return out


def _paren(v) -> str:
    return f"({num(v)})" if v < 0 else num(v)


def _products(x, h, a: int, b: int, n: int) -> str:
    """x[k]·h[n−k] en los k donde hay algo."""
    return " + ".join(f"{_paren(x[k - a])}·{_paren(h[n - k - b])}" for k in range(a, a + len(x)) if 0 <= n - k - b < len(h))


def _convolved(x, h, a: int, b: int) -> list:
    runs = C.convolve_runs(Q.read_run(_typed(x, a)).runs, Q.read_run(_typed(h, b)).runs)
    return [Q.value(runs, n) for n in range(a + b, a + b + len(x) + len(h) - 1)]


# -- Periodo y energía ----------------------------------------------------------------------------

def period_one(d: Random) -> Item:
    p, q = d.choice([(1, 8), (3, 10), (2, 9), (5, 12), (3, 16), (2, 15), (4, 25), (3, 7)])
    N = K.calc_c3_sinusoid_sum_period([p / q], digital=True).values["N0_samples"]
    return Item(f"¿Cuál es el periodo fundamental, en muestras, de x[n] = cos(2π·{p}·n/{q})?", "whole", N, "muestras", ("Tiene que caber un número entero de vueltas en un número entero de muestras.", "F₀·N₀ tiene que ser entero, con F₀ en forma de fracción irreducible."),
                (("La frecuencia", f"F₀ = {p}/{q}, irreducible"), ("El primer N₀ con F₀·N₀ entero", f"N₀ = {N}")), ((q / p, "Eso es 1/F₀. El periodo tiene que ser un número entero de muestras."),), said="N₀")


def energy_list(d: Random) -> Item:
    x = _whole_list(d, d.choice((3, 4, 5)), 5, True)
    E = K.calc_c22_energy_power_parseval(x).values["energy_time"]
    return Item(f"¿Qué energía tiene x[n] = {_listed(x)}? La flecha marca n = 0.", "number", E, "", ("La energía suma los cuadrados de las muestras.", "E = Σ|x[n]|²"), (("Suma de cuadrados", "E = " + " + ".join(f"{_paren(v)}²" for v in x) + f" = {num(E)}"),),
                ((sum(x), "Has sumado las muestras, no sus cuadrados."), (sum(map(abs, x)), "Has sumado los valores absolutos, no los cuadrados."), (E / len(x), "Eso es la potencia media en la lista: para la energía no se divide."), (math.sqrt(E), "Sobra la raíz: la energía es la suma de cuadrados.")), said="E")


def period_two(d: Random) -> Item:
    p, q = d.choice([(8, 12), (6, 10), (4, 6), (9, 12), (10, 15), (8, 20), (5, 7)])
    N = K.calc_c3_sinusoid_sum_period([1 / p, 1 / q], digital=True).values["N0_samples"]
    return Item(f"¿Cuál es el periodo fundamental de x[n] = cos(2πn/{p}) + 3·cos(2πn/{q})?", "whole", N, "muestras", ("Cada coseno tiene su periodo.", "La suma se repite cuando los dos dan vueltas enteras a la vez: el mínimo común múltiplo."),
                (("Los periodos", f"N₁ = {p}, N₂ = {q}"), ("El mínimo común múltiplo", f"N₀ = mcm({p}, {q}) = {N}")), ((p * q, "Ahí también se repite, pero no es la primera vez: es el producto, no el mínimo común múltiplo."), (max(p, q), "En ese tiempo solo se repite uno de los dos.")), said="N₀")


def power_tones(d: Random) -> Item:
    c, a, N = d.choice((1, 2, 3)), d.choice((2, 4, 6)), d.choice((5, 8, 10))
    x = [c + v for v in evaluate_tones([Tone(a, 1 / N)], 1.0, range(N))]
    P = K.calc_c22_energy_power_parseval(x).values["power"]
    return Item(f"¿Qué potencia media tiene x[n] = {c} + {a}·cos(2πn/{N})?", "number", P, "", ("Es periódica: basta con promediar |x[n]|² en un periodo.", "La potencia de una constante c es c²; la de A·cos, A²/2; y como sus frecuencias son distintas, se suman."),
                (("La constante", f"{c}² = {c * c}"), ("El coseno", f"{a}²/2 = {num(F(a * a, 2))}"), ("La suma", f"P = {num(P)}")), ((c * c + a * a, "La potencia de A·cos es A²/2, no A²."), ((c + a) ** 2, "Las potencias se suman, no las amplitudes."), (a * a / 2, "Falta la potencia de la constante."), (c + a * a / 2, "La constante también va al cuadrado.")), said="P")


def energy_decay(d: Random) -> Item:
    a, A0 = d.choice((F(1, 2), F(3, 5), F(4, 5), F(-1, 2), F(1, 3))), d.choice((1, 2, 3))
    h = W.rational((F(A0 * A0),), (F(1), -a * a))
    E = A.absolute_sum(h, A.closed_form(h)).exact
    return Item(f"¿Qué energía tiene x[n] = {A0}·({num(a)})ⁿ·u[n]?", "number", float(E), "", ("Al elevar al cuadrado sale otra progresión geométrica.", "Σ rⁿ = 1/(1 − r) desde n = 0, con r = a²"), (("Los cuadrados", f"|x[n]|² = {A0 * A0}·({num(a * a)})ⁿ"), ("La suma", f"E = {A0 * A0}/(1 − {num(a * a)}) = {num(E)}")),
                ((float(A0 / (1 - a)), "Has sumado x[n], no sus cuadrados."), (float(A0 / (1 - a * a)), "La amplitud también va al cuadrado."), (float(A0 * A0 / (1 - a)), "La razón de los cuadrados es a², no a.")), said="E")


# -- Convolución ----------------------------------------------------------------------------------

def _conv_item(d: Random, n: int, m: int, top: int, below: bool, moved: bool) -> Item:
    x, h = _whole_list(d, n, top, below), _whole_list(d, m, top, below)
    a, b = (d.choice((-2, -1, 1)), d.choice((-1, 0, 2))) if moved else (0, 0)
    y = _convolved(x, h, a, b)
    first, last = a + b, a + b + len(y) - 1
    asked = f"Escribe y[n] = x[n] ∗ h[n] desde n = {num(first)} hasta n = {num(last)}" if moved else "Escribe todas las muestras de y[n] = x[n] ∗ h[n]"
    turned = [F(v) for v in _convolved(x, h[::-1], a, 0)]
    slips = ((tuple(map(float, turned)), "Eso sale si no se da la vuelta a h[n]: es la correlación."),) if h != h[::-1] else ()
    return Item(f"x[n] = {_listed(x, a)}; h[n] = {_listed(h, b)}. La flecha marca n = 0. {asked}.", "seq", [float(v) for v in y], "", ("Dura una muestra menos que la suma de lo que duran las dos.", "Cada muestra de x[n] deja una copia de h[n] multiplicada por ella; se suman las copias.", f"La primera es {_products(x, h, a, b, first)} = {num(y[0])}."),
                (("Cuántas salen", f"{len(x)} + {len(h)} − 1 = {len(y)}, de n = {num(first)} a {num(last)}"), *((f"n = {num(k)}", f"{_products(x, h, a, b, k)} = {num(v)}") for k, v in enumerate(y, first))), slips, said="y[n]", open=("conv", {"first": _typed(x, a), "second": _typed(h, b)}))


def conv_short(d: Random) -> Item:
    return _conv_item(d, 3, 2, 4, d.random() < 0.4, False)


def conv_long(d: Random) -> Item:
    return _conv_item(d, d.choice((3, 4)), 3, 4, True, True)


def conv_length(d: Random) -> Item:
    a, b, L1, L2 = d.randint(-4, 3), d.randint(-3, 4), d.randint(3, 9), d.randint(3, 9)
    N = K.calc_c8_dft_size(L1, L2).values["N_min"]
    last = a + b + N - 1
    if d.random() < 0.5:
        return Item(f"x[n] vale algo distinto de 0 de n = {num(a)} a {num(a + L1 - 1)}, y h[n], de n = {num(b)} a {num(b + L2 - 1)}. ¿Cuál es la última n en la que y[n] = x[n] ∗ h[n] puede no ser 0?", "whole", last, "", ("Los principios se suman y los finales también.",), (("Los finales", f"{num(a + L1 - 1)} + {_paren(b + L2 - 1)} = {num(last)}"),),
                    ((last + 1, "Te sobra una: se suman los últimos instantes, no las duraciones."),), said="n")
    return Item(f"x[n] dura {L1} muestras y h[n], {L2}. ¿Cuántas dura, como mucho, su convolución?", "whole", N, "muestras", ("Prueba con dos señales de 2 muestras: ¿cuántas salen?", "L₁ + L₂ − 1"), (("La cuenta", f"{L1} + {L2} − 1 = {N}"),), ((L1 + L2, "Te sobra una: prueba con dos deltas, que duran 1 y dan otra delta."), (L1 * L2, "Las duraciones no se multiplican.")), said="L")


def conv_step(d: Random) -> Item:
    a, L, n = d.choice((F(1, 2), F(4, 5), F(9, 10), F(-1, 2))), d.choice((3, 4, 5)), d.randint(1, 8)
    first, second = f"p{L}[n]", f"({a})^n·u[n]"
    y = Q.value(C.convolve_runs(Q.read_run(first).runs, Q.read_run(second).runs), n)
    lo = max(0, n - L + 1)
    return Item(f"x[n] vale 1 de n = 0 a {L - 1} y 0 en el resto; h[n] = ({num(a)})ⁿ·u[n]. ¿Cuánto vale y[{n}], con y[n] = x[n] ∗ h[n]?", "number", float(y), "", ("y[n] suma las muestras de h por las que ha pasado el pulso.", f"y[{n}] = h[{lo}] + … + h[{n}]" if lo < n else f"y[{n}] = h[{n}]", "Σ aᵏ de k₁ a k₂ = (a^k₁ − a^(k₂+1))/(1 − a)"),
                (("Qué se solapa", f"k = 0…{min(n, L - 1)}: h[{n}−k] va de h[{lo}] a h[{n}]"), ("La suma", f"y[{n}] = " + " + ".join(_paren(a ** k) for k in range(lo, n + 1)) + f" = {num(y)}")), ((float(a ** n), "Eso es h[n] sola: hay que sumar las muestras que tapa el pulso."), (float(sum(a ** k for k in range(n + 1))), "Has sumado como si el pulso no se acabara.")), said=f"y[{n}]", open=("conv", {"first": first, "second": second}))


def conv_circular(d: Random) -> Item:
    N = 4
    x, h = _whole_list(d, 4, 3, True), _whole_list(d, 3, 3, True)
    r = circular_convolve_discrete([float(v) for v in x], [float(v) for v in h], N)
    lin = [int(round(v)) for v in r.linear_values]
    y = [float(v) for v in r.circular_values]
    return Item(f"x[n] = {_listed(x)} y h[n] = {_listed(h)}, las dos desde n = 0. Escribe su convolución circular de N = {N} puntos.", "seq", y, "", ("Haz la lineal y dobla lo que pase de N − 1.", f"La lineal dura {len(lin)}: las muestras {N} y {N + 1} caen encima de la 0 y la 1."), (("La lineal", _listed(lin)), ("Se pliega de 4 en 4", f"y[0] = {_paren(lin[0])} + {_paren(lin[4])}; y[1] = {_paren(lin[1])} + {_paren(lin[5])}"), ("La circular", _listed([int(v) for v in y]))),
                ((tuple(map(float, lin)), "Esa es la lineal: falta plegarla en 4 muestras."), (tuple(map(float, lin[:4])), "Has cortado la lineal: lo que se sale vuelve a entrar por el principio y se suma.")), said="y[n]")


def conv_auto(d: Random) -> Item:
    x = _whole_list(d, d.choice((3, 4)), 4, True)
    runs = Q.read_run(_typed(x, 0)).runs
    r = C.correlate_runs(runs, runs)
    m = d.choice((1, 2))
    rows = " + ".join(f"{_paren(x[n + m])}·{_paren(x[n])}" for n in range(len(x) - m))
    return Item(f"x[n] = {_listed(x)}. ¿Cuánto vale su autocorrelación r[{m}], con r[m] = Σ x[n+m]·x[n]?", "number", float(Q.value(r, m)), "", ("Desplaza una copia y multiplica donde coinciden.", f"Son {len(x) - m} productos."), (("Los productos", f"r[{m}] = {rows} = {num(Q.value(r, m))}"),), ((float(Q.value(r, 0)), "Eso es r[0], la energía."), (float(Q.value(C.convolve_runs(runs, runs), m)), "Eso es la convolución de x consigo misma: en la correlación no se da la vuelta a nada.")), said=f"r[{m}]", open=("corr", {"first": _typed(x, 0), "second": _typed(x, 0)}))


# -- Propiedades ----------------------------------------------------------------------------------

#: sistema, qué se pregunta → (respuesta, por qué)
_SYSTEMS = (
    ("y[n] = x[n]·cos(πn/4)", {"lineal": (True, "Un factor que no depende de x respeta la suma: a·x₁ + b·x₂ da a·y₁ + b·y₂."), "invariante": (False, "El factor cos(πn/4) cambia con n: retrasar x no es lo mismo que retrasar y."), "causal": (True, "Solo usa x en el instante actual."), "estable": (True, "|y[n]| ≤ |x[n]|.")}),
    ("y[n] = x[n]²", {"lineal": (False, "Con 2x sale 4y, no 2y."), "invariante": (True, "Hace lo mismo en cualquier n."), "causal": (True, "Solo usa x en el instante actual."), "estable": (True, "Si |x[n]| ≤ M, |y[n]| ≤ M².")}),
    ("y[n] = 3·x[n] + 2", {"lineal": (False, "Con x = 0 sale 2: un sistema lineal tiene que dar 0."), "invariante": (True, "El 3 y el 2 no dependen de n."), "causal": (True, "Solo usa x en el instante actual."), "estable": (True, "|y[n]| ≤ 3M + 2.")}),
    ("y[n] = n·x[n]", {"lineal": (True, "Multiplicar por n respeta la suma de entradas."), "invariante": (False, "El factor n cambia con el tiempo."), "causal": (True, "Solo usa x en el instante actual."), "estable": (False, "Con x[n] = 1, y[n] = n crece sin límite.")}),
    ("y[n] = x[−n]", {"lineal": (True, "Dar la vuelta respeta la suma de entradas."), "invariante": (False, "Al retrasar x, la salida se adelanta."), "causal": (False, "y[−1] necesita x[1], que es el futuro."), "estable": (True, "Son los mismos valores en otro orden.")}),
    ("y[n] = x[2n]", {"lineal": (True, "Quedarse con una de cada dos respeta la suma de entradas."), "invariante": (False, "Un retardo de 1 en x no da un retardo de 1 en y."), "causal": (False, "y[1] necesita x[2]."), "estable": (True, "Son valores de x.")}),
    ("y[n] = x[n+1] − x[n]", {"lineal": (True, "Es una suma de muestras por constantes."), "invariante": (True, "Los coeficientes no dependen de n."), "causal": (False, "Usa x[n+1], que aún no ha llegado."), "estable": (True, "|y[n]| ≤ 2M.")}),
    ("y[n] = Σ x[k], de k = −∞ a n", {"lineal": (True, "Una suma de muestras es lineal."), "invariante": (True, "Es convolucionar con u[n]."), "causal": (True, "Suma hasta el instante actual."), "estable": (False, "Con x[n] = u[n] sale n + 1, que crece sin límite.")}),
    ("y[n] = |x[n]|", {"lineal": (False, "Con −x sale y, no −y."), "invariante": (True, "Hace lo mismo en cualquier n."), "causal": (True, "Solo usa x en el instante actual."), "estable": (True, "|y[n]| = |x[n]|.")}),
    ("y[n] = e^(x[n])", {"lineal": (False, "Con x = 0 sale 1: un sistema lineal tiene que dar 0."), "invariante": (True, "Hace lo mismo en cualquier n."), "causal": (True, "Solo usa x en el instante actual."), "estable": (True, "|y[n]| ≤ e^M.")}),
    ("y[n] = x[n]·x[n−1]", {"lineal": (False, "Con 2x sale 4y, no 2y."), "invariante": (True, "Hace lo mismo en cualquier n."), "causal": (True, "Usa el instante actual y el anterior."), "estable": (True, "|y[n]| ≤ M².")}),
    ("y[n] = x[n−2] + u[n]", {"lineal": (False, "Con x = 0 sale u[n]: un sistema lineal tiene que dar 0."), "invariante": (False, "u[n] no se mueve aunque se retrase x."), "causal": (True, "Usa una muestra pasada."), "estable": (True, "|y[n]| ≤ M + 1.")}),
)
_TEST = {"lineal": "Prueba con x = 0 y con el doble de una entrada.", "invariante": "Retrasa la entrada y compara con retrasar la salida.", "causal": "Mira si hace falta alguna x de más adelante que n, también con n negativo.", "estable": "¿Puede salir algo que crece sin límite con una entrada acotada?"}
_YES = ("Sí", "No")


def _choice(ask: str, yes: bool, hints: tuple, steps: tuple, **more) -> Item:
    return Item(ask, "choice", _YES[not yes], "", hints, steps, options=_YES, **more)


def property_of(kinds: tuple[str, ...]):
    def form(d: Random) -> Item:
        text, facts = d.choice(_SYSTEMS)
        what = d.choice(kinds)
        yes, why = facts[what]
        return _choice(f"¿Es {what} el sistema {text}?", yes, (_TEST[what],), ((("Sí" if yes else "No") + ", porque…", why),))
    return form


def stable_impulse(d: Random) -> Item:
    a, back = d.choice((F(1, 2), F(-9, 10), F(3, 2), F(2), F(-5, 4))), d.random() < 0.5
    yes = abs(a) > 1 if back else abs(a) < 1
    return _choice(f"Un sistema lineal e invariante tiene h[n] = ({num(a)})ⁿ·u[{'−n' if back else 'n'}]. ¿Es estable?", yes, ("Es estable si Σ|h[n]| es finita.", "Mira hacia qué lado se alarga h[n] y si por ahí se va a 0."),
                   (("Hacia dónde se alarga", "Hacia n = " + ("−∞" if back else "∞")), ("Los valores", f"|{num(a)}|ⁿ " + ("se va a 0" if yes else "crece") + f" por ese lado: Σ|h[n]| {'es finita' if yes else '= ∞'}")))


# -- Sistemas y H(z) ------------------------------------------------------------------------------

def _first(h: W.Rational, count: int) -> list[float]:
    return [round(v, 12) for v in A.respond(h, [1.0], count)]


def recursion(d: Random) -> Item:
    a, b0, b1 = d.choice((F(1, 2), F(-1, 2), F(2), F(-1), F(1, 4))), d.choice((1, 2)), d.choice((0, 1, -1, 3))
    h = W.rational((F(b0), F(b1)), (F(1), -a))
    v = _first(h, 4)
    return Item(f"El sistema causal {equation_text(h)} está en reposo. Escribe h[0], h[1], h[2] y h[3].", "seq", v, "", ("h[n] es lo que sale con x[n] = δ[n].", "Pon x[0] = 1 y ve calculando hacia delante, con y[−1] = 0."),
                (("n = 0", f"h[0] = {num(b0)}"), *((f"n = {n}", f"h[{n}] = {num(a)}·{_paren(v[n - 1])}" + (f" + {_paren(b1)}" if n == 1 and b1 else "") + f" = {num(v[n])}") for n in (1, 2, 3))), said="h[n]", open=("system", equation_text(h)))


def dc_gain(d: Random) -> Item:
    a, b = d.choice((F(1, 2), F(4, 5), F(-1, 2), F(9, 10))), d.choice((1, 2, 3))
    h = W.rational((F(b),), (F(1), -a))
    v = A.Frequency(h).at(0.0).real
    return Item(f"El sistema causal {equation_text(h)} recibe x[n] = u[n]. ¿A qué valor tiende la salida?", "number", v, "", ("Cuando se estabiliza, y[n] = y[n−1].", "Es la ganancia en continua, H(z) en z = 1."), (("H(z)", transfer_text(h)), ("En z = 1", f"{b}/(1 − {_paren(a)}) = {num(v)}")),
                ((float(b / (1 + a)), "Repasa el signo: al pasar y[n−1] al otro lado queda 1 − a."), (float(b), "Eso es lo que sale en n = 0; luego la realimentación va sumando.")), said="y[∞]", open=("system", equation_text(h)))


def stable_poles(d: Random) -> Item:
    good = d.random() < 0.5
    if d.random() < 0.5:
        r1, r2 = (d.choice((F(1, 2), F(-4, 5), F(9, 10))), d.choice((F(-1, 2), F(1, 4))) if good else d.choice((F(3, 2), F(-6, 5))))
        den = (F(1), -(r1 + r2), r1 * r2)
    else:
        q = d.choice((F(81, 100), F(1, 2), F(16, 25))) if good else d.choice((F(5, 4), F(36, 25)))
        den = (F(1), F(-d.choice((1, -1))), q)
    h = W.rational((F(1),), den)
    poles = [abs(z) for g in A.root_groups(h.den) for z in g.points() for _ in range(g.times)]
    worst = max(poles)
    return _choice(f"¿Es estable el sistema causal con H(z) = {transfer_text(h)}?", worst < 1, ("Busca los polos: las raíces del denominador en z.", "Si es causal, es estable cuando todos los polos tienen módulo menor que 1."), (("Los polos", "|p| = " + "; ".join(num(p) for p in poles)), ("El más lejano", f"{num(worst)} {'< 1' if worst < 1 else '> 1'}: {'estable' if worst < 1 else 'inestable'}")), open=("system", transfer_text(h)))


def pole_size(d: Random) -> Item:
    q, p = d.choice((F(16, 25), F(81, 100), F(1, 4), F(49, 100))), d.choice((F(1), F(1, 2), F(-4, 5), F(-3, 5)))
    if p * p >= 4 * q:
        p = F(1, 2)
    h = W.rational((F(1),), (F(1), -p, q))
    v = max(g.radius for g in A.root_groups(h.den))
    return Item(f"Los polos de H(z) = {transfer_text(h)} son complejos. ¿Cuál es su módulo?", "number", v, "", ("Multiplica por z² y resuelve la ecuación de segundo grado.", "En dos polos conjugados, p·p* = |p|² es el término independiente."), (("En z", f"z² {'−' if p > 0 else '+'} {num(abs(p))}·z + {num(q)} = 0"), ("El producto de los polos", f"|p|² = {num(q)}, |p| = {num(v)}")), ((float(q), "Eso es |p|²: falta la raíz."),), said="|p|", open=("system", transfer_text(h)))


def inverse_z(d: Random) -> Item:
    r1, r2 = d.sample([F(1, 2), F(-1, 2), F(1, 4), F(2, 5), F(-1, 5), F(4, 5)], 2)
    n = d.choice((3, 4, 5))
    h = W.rational((F(1),), (F(1), -(r1 + r2), r1 * r2))
    v = _first(h, n + 1)[n]
    a, b = r1 / (r1 - r2), r2 / (r2 - r1)
    return Item(f"H(z) = 1/((1 − {_paren(r1)}·z⁻¹)·(1 − {_paren(r2)}·z⁻¹)), causal. ¿Cuánto vale h[{n}]?", "number", v, "", ("Sepárala en fracciones simples.", "A/(1 − p·z⁻¹) es A·pⁿ·u[n] si es causal.", f"En p = {num(r1)}, A = 1/(1 − {_paren(r2)}/{_paren(r1)}) = {num(a)}."),
                (("Fracciones simples", f"{num(a)}/(1 − {_paren(r1)}·z⁻¹) + {_paren(b)}/(1 − {_paren(r2)}·z⁻¹)"), ("De vuelta a n", f"h[n] = [{num(a)}·({num(r1)})ⁿ + {_paren(b)}·({num(r2)})ⁿ]·u[n]"), (f"n = {n}", f"h[{n}] = {num(v)}")), said=f"h[{n}]", open=("system", f"H(z) = 1/((1 − ({r1})z^-1)(1 − ({r2})z^-1))"))


def echo_inverse(d: Random) -> Item:
    a, L = d.choice((F(1, 2), F(-4, 5), F(3, 5), F(-3, 10))), d.choice((5, 8, 10))
    h = A.inverse(W.rational((F(1), *[F(0)] * (L - 1), a), (F(1),)))
    v = _first(h, 2 * L + 1)[2 * L]
    return Item(f"Un eco hace y[n] = x[n] {'+' if a > 0 else '−'} {num(abs(a))}·x[n−{L}]. Se deshace con su sistema inverso causal. ¿Cuánto vale la respuesta impulsional del inverso en n = {2 * L}?", "number", v, "", ("El inverso es 1/H(z).", f"1/(1 + a·z^−{L}) es una progresión geométrica de razón −a, con un valor cada {L} muestras."), (("El inverso", f"z[n] = y[n] {'−' if a > 0 else '+'} {num(abs(a))}·z[n−{L}]"), (f"n = {L}", num(-a)), (f"n = {2 * L}", f"({num(-a)})² = {num(v)}")), ((float(-a), f"Eso es en n = {L}: falta otra vuelta."), (float(a), "Es la segunda vuelta: la razón va al cuadrado.")), said=f"h[{2 * L}]")


# -- Respuesta en frecuencia ----------------------------------------------------------------------

def _wave(F0: F) -> str:
    top = F0 * 2
    return f"{'' if top.numerator == 1 else top.numerator}πn" + (f"/{top.denominator}" if top.denominator > 1 else "")


def fir_gain(d: Random) -> Item:
    b0, b1, half = d.choice((1, 2, 3)), d.choice((1, 2, -1, -2)), d.random() < 0.5
    if b0 == abs(b1) and half == (b1 > 0):
        b0 += 1
    h = W.rational((F(b0), F(b1)), (F(1),))
    v = abs(A.Frequency(h).at(0.5 if half else 0.0))
    what = "cos(πn)" if half else "una constante"
    other = abs(b0 + (b1 if half else -b1))
    return Item(f"¿Por cuánto multiplica {equation_text(h)} la amplitud de {what}?", "number", v, "", (f"Es |H(F)| en F = {'1/2, donde z = −1' if half else '0, donde z = 1'}.",), (("H(z)", transfer_text(h)), (f"En z = {'−1' if half else '1'}", f"|{b0} {'+' if (b1 > 0) != half else '−'} {abs(b1)}| = {num(v)}")), ((float(other), f"Eso es en F = {'0' if half else '1/2'}."),), said="|H(F)|", open=("system", equation_text(h)))


def tone_gain(d: Random) -> Item:
    a, F0, b = d.choice((F(1, 2), F(4, 5), F(-1, 2), F(9, 10))), d.choice((F(1, 4), F(1, 8), F(1, 6), F(1, 3))), d.choice((1, 2))
    h = W.rational((F(b),), (F(1), -a))
    v = abs(A.Frequency(h).at(float(F0)))
    return Item(f"El sistema causal {equation_text(h)} recibe cos({_wave(F0)}). ¿Qué amplitud tiene la salida cuando pasa el transitorio?", "number", v, "", ("Un coseno sale como coseno, de amplitud |H(F₀)|.", "|1 − a·e^(−jω)|² = 1 − 2a·cos ω + a²"), (("La frecuencia", f"ω = {_wave(F0).replace('n', '')}, F₀ = {num(F0)}"), ("El denominador", f"√(1 − 2·{_paren(a)}·cos ω + {num(a * a)}) = {num(b / v)}"), ("La amplitud", f"{b}/{num(b / v)} = {num(v)}")), ((float(b / (1 - a)), "Eso es la ganancia en continua."), (v * v, "Eso es |H|²: falta la raíz.")), said="|H(F₀)|", open=("system", equation_text(h)))


def value_at_quarter(d: Random) -> Item:
    b = [d.randint(-3, 4) for _ in range(3)]
    b[0], b[1] = b[0] or 1, b[1] or 2
    v = A.Frequency(W.rational(tuple(map(F, b)), (F(1),))).at(0.25)
    v = complex(round(v.real, 9) + 0.0, round(v.imag, 9) + 0.0)
    return Item(f"h[n] = {_listed(b)}. ¿Cuánto vale H(F) en F = 1/4? Escríbelo como a + bj.", "complex", [v.real, v.imag], "", ("H(F) = Σ h[n]·e^(−j2πFn)", "En F = 1/4, e^(−jπn/2) va dando 1, −j, −1, j…"), (("Los factores", "n = 0: 1; n = 1: −j; n = 2: −1"), ("La suma", f"{num(b[0])} + {_paren(b[1])}·(−j) + {_paren(b[2])}·(−1) = {said_complex(v)}")), (((v.real, -v.imag), "Repasa el signo de la j: el exponente es negativo."),), said="H(1/4)")


def removed(d: Random) -> Item:
    L, sign = d.choice((2, 3, 4, 5, 8)), d.choice((1, -1))
    h = W.rational((F(1), *[F(0)] * (L - 1), F(sign)), (F(1),))
    if sign < 0:                                            # la primera que no es la continua
        v = float(A.Frequency(h).extremes()[0].F or A.Frequency(h).extremes()[0].every)
    else:
        v = A.Frequency(h).extremes()[0].F
    good = F(v).limit_denominator(64)
    return Item(f"¿Qué frecuencia F elimina {equation_text(h)}? Di la menor{' por encima de 0' if sign < 0 else ''}, en ciclos por muestra.", "number", v, "", (f"Tiene que ser 1 {'+' if sign > 0 else '−'} e^(−j2πF·{L}) = 0.", f"El retardo de {L} muestras tiene que {'cambiar el signo: media vuelta' if sign > 0 else 'dejarla igual: una vuelta entera'}."), (("La condición", f"F·{L} = {'1/2' if sign > 0 else '1'}"), ("La menor", f"F = {num(good)}")),
                ((float(good) * (2 if sign > 0 else 0.5), "Esa sale con el doble de amplitud, no se elimina."), (2 * math.pi * v, "Eso es ω, en radianes por muestra: divide entre 2π.")), said="F", open=("system", equation_text(h)))


def average_null(d: Random) -> Item:
    L, fm = d.choice((4, 5, 8, 10, 20)), d.choice((1000, 2000, 8000, 10000))
    low = A.Frequency(W.rational((F(1, L),) * L, (F(1),))).size(1 / L)
    v = fm / L if low < 1e-9 else math.nan
    return Item(f"Una media móvil de {L} muestras trabaja a f_m = {fm} Hz. ¿Cuál es la frecuencia más baja que borra del todo?", "number", v, "Hz", ("Borra lo que cabe un número entero de veces en las muestras que promedia.", f"En {L} muestras tiene que caber un periodo justo."), (("El periodo", f"{L} muestras: F = 1/{L}"), ("En hercios", f"{fm}/{L} = {num(v)} Hz")), ((v / 2, "Con medio periodo la media no da 0."),), said="f")


def group_delay(d: Random) -> Item:
    L = d.choice((5, 7, 9, 11))
    half = [d.randint(1, 4) for _ in range(L // 2)]
    b = [*half, d.randint(3, 6), *half[::-1]]
    kind = A.linear_phase(W.rational(tuple(map(F, b)), (F(1),)))
    v = float(kind[1])
    return Item(f"h[n] = {_listed(b)}. ¿Cuántas muestras retrasa este filtro cualquier frecuencia (retardo de grupo)?", "number", v, "muestras", ("h[n] es simétrica: tiene fase lineal.", "El retardo es donde está el centro de simetría."), (("El centro", f"(L − 1)/2 = ({L} − 1)/2 = {num(v)}"),), ((L / 2, "El centro está en (L − 1)/2, no en L/2."), (float(L - 1), "Falta dividir entre 2.")), said="τ")


# -- Muestreo -------------------------------------------------------------------------------------

def _kilo(v: float) -> str:
    return num(v / 1000)


def apparent(d: Random) -> Item:
    fm = d.choice((8, 10, 16, 20, 48)) * 1000
    f = round(fm * d.choice((0.6, 0.7, 0.8, 0.9, 1.1, 1.2, 1.3)))
    v = K.calc_c1_frequencies(f, fm).values["f_apparent_hz"]
    k = round(f / fm)
    return Item(f"Un tono de {_kilo(f)} kHz se muestrea a {_kilo(fm)} kHz sin filtro previo. Al reconstruir, ¿qué frecuencia se oye?", "number", v, "Hz", ("Compárala con la mitad de la frecuencia de muestreo.", "Las réplicas están en |f − k·f_m|; se oye la que cae entre 0 y f_m/2."), (("La mitad", f"f_m/2 = {_kilo(fm / 2)} kHz, y el tono está por encima"), ("La réplica que cae dentro", f"|{_kilo(f)} − {k}·{_kilo(fm)}| = {_kilo(v)} kHz")), ((float(f), "Por encima de f_m/2 no se puede oír: se pliega."), (fm / 2, "Eso es el límite, no donde cae el tono."), (abs(f - fm / 2), "Se pliega alrededor de f_m/2: réstale el tono a f_m, no a f_m/2.")), said="f")


def least_rate(d: Random) -> Item:
    tones = sorted(d.sample((1, 2, 3, 5, 7, 8), 2))
    top = tones[1] * 1000
    v = 2 * float(K.calc_c1_frequencies(top, 1000 * top).values["f_hz"])
    return Item(f"x(t) = 4·cos(2π·{tones[0]}000t) + sen(2π·{tones[1]}000t). ¿A partir de qué frecuencia de muestreo no hay solapamiento?", "number", v, "Hz", ("Busca la frecuencia más alta.", "f_m > 2·f_máx"), (("La más alta", f"{tones[1]} kHz"), ("El doble", f"{num(v / 1000)} kHz")), ((float(top), "Falta el doble: hacen falta más de dos muestras por periodo."), (2000.0 * sum(tones), "Las frecuencias no se suman: manda la más alta."), (2 * math.pi * 2 * top, "Eso son rad/s.")), said="f_m")


def two_tones(d: Random) -> Item:
    fm = d.choice((8, 10, 12)) * 1000
    seen = d.choice((1, 2, 3)) * 1000
    k = d.choice((1, 2))
    lo, hi = k * fm - seen, k * fm + seen
    v = K.calc_c1_frequencies(hi, fm).values["f_apparent_hz"]
    return Item(f"Se muestrea a {_kilo(fm)} kHz y se ve un tono de {_kilo(v)} kHz. Se sabe que el de verdad está entre {_kilo(lo + 500)} y {_kilo(hi + 500)} kHz. ¿Cuál es?", "number", float(hi), "Hz", ("Los tonos que dan esas mismas muestras están en k·f_m ± f.", f"Escríbelos: {_kilo(seen)}, {_kilo(fm - seen)}, {_kilo(fm + seen)}…"), (("Los que se confunden", f"{k}·{_kilo(fm)} ± {_kilo(seen)}: {_kilo(lo)} y {_kilo(hi)} kHz"), ("El que cae en la banda", f"{_kilo(hi)} kHz")), ((float(lo), "Ese da las mismas muestras, pero queda fuera de la banda."),), said="f")


def band_rate(d: Random) -> Item:
    B = d.choice((2, 4, 5))
    lo = B * d.choice((3, 4, 5)) + d.choice((0, 1))
    hi = lo + B
    rows = M.valid_rates(F(lo * 1000), F(hi * 1000))
    v = float(min(r[1] for r in rows))
    n = max(r[0] for r in rows)
    return Item(f"Una señal real solo ocupa de {lo} a {hi} kHz. ¿Cuál es la menor frecuencia de muestreo con la que sus réplicas no se pisan?", "number", v, "Hz", ("Se puede muestrear por debajo del doble de la más alta, porque de 0 al principio de la banda no hay nada.", "2·f_alta/n ≤ f_m ≤ 2·f_baja/(n − 1)", "El mayor n posible es la parte entera de f_alta/B."), (("El mayor n", f"⌊{hi}/{B}⌋ = {n}"), ("La menor f_m", f"2·{hi}/{n} = {num(v / 1000)} kHz")),
                ((2000.0 * hi, "Con esa vale, pero se puede bastante menos: es una señal paso banda."), *(((2000.0 * B, "2B solo llega si f_alta es múltiplo del ancho de banda; aquí se pisarían."),) if v != 2000 * B else ())), said="f_m")


def droop(d: Random) -> Item:
    fm, r, order = d.choice((8, 10, 16)) * 1000, d.choice((F(1, 4), F(2, 5), F(3, 8), F(1, 5))), d.choice((1, 2))
    f = float(fm * r)
    v = -20 * math.log10(M.droop(f, fm, order))
    name = "un retenedor de orden cero (escalones)" if order == 1 else "interpolación lineal (une las muestras con rectas)"
    return Item(f"Un conversor D/A de {_kilo(fm)} kHz reconstruye con {name}. ¿Cuántos dB atenúa un tono de {_kilo(f)} kHz?", "number", v, "dB", ("El pulso del conversor pesa el espectro.", "Escalones: |sinc(f/f_m)|. Rectas: sinc²(f/f_m), con sinc(x) = sen(πx)/(πx)."), (("La cuenta", f"f/f_m = {num(r)}; sinc = {num(math.sqrt(M.droop(f, fm, 2)))}"), ("En dB", f"−20·log₁₀ = {num(v)} dB" if order == 1 else f"−20·log₁₀ de su cuadrado = {num(v)} dB")), ((v / 2, "Repasa si es sinc o sinc², y si son 20·log₁₀."), (v * 2, "Eso es con sinc²: el retenedor de orden cero da sinc.") if order == 1 else (v * 2, "Sobra un factor 2.")), said="Atenuación")


# -- DFT y ventanas -------------------------------------------------------------------------------

def said_complex(z: complex) -> str:
    a, b = z.real, z.imag
    if not b:
        return num(a)
    j = "j" if abs(b) == 1 else f"{num(abs(b))}j"
    return f"{'−' if b < 0 else ''}{j}" if not a else f"{num(a)} {'−' if b < 0 else '+'} {j}"


def dft_bin(d: Random) -> Item:
    N, k = d.choice((8, 10, 16, 20, 64, 100)), 0
    fm = N * d.choice((50, 100, 200))
    k = d.randint(1, N // 2 - 1)
    v = k_to_f(k, N, fm)
    return Item(f"Se hace una DFT de N = {N} puntos con f_m = {fm} Hz. ¿A qué frecuencia corresponde k = {k}?", "number", v, "Hz", ("Los N puntos se reparten de 0 a f_m.", "f = k·f_m/N"), (("Cada k", f"{fm}/{N} = {num(fm / N)} Hz"), (f"k = {k}", f"{num(v)} Hz")), ((v / 2, "Los N puntos cubren hasta f_m, no hasta f_m/2."), (float(fm - v), "Esa es la frecuencia negativa: k está por debajo de N/2.")), said="f")


def dft_four(d: Random) -> Item:
    x, k = [d.randint(-3, 5) for _ in range(4)], d.choice((1, 3))
    if x[0] == x[2] and x[1] == x[3]:
        x[0] += 1
    X = backend.fft([float(v) for v in x])
    v = complex(round(complex(X[k]).real, 9) + 0.0, round(complex(X[k]).imag, 9) + 0.0)
    w = ("1", "−j", "−1", "j") if k == 1 else ("1", "j", "−1", "−j")
    return Item(f"x[n] = {_listed(x)}. ¿Cuánto vale X[{k}], de su DFT de 4 puntos? Escríbelo como a + bj.", "complex", [v.real, v.imag], "", ("X[k] = Σ x[n]·e^(−j2πkn/4)", f"Con k = {k}, los factores son {', '.join(w)}."), (("Los factores", ", ".join(w)), ("La suma", " + ".join(f"{_paren(a)}·({b})" for a, b in zip(x, w, strict=True)) + f" = {said_complex(v)}")), (((v.real, -v.imag), "Repasa el signo de la j: el exponente es negativo."), ((float(sum(x)), 0.0), "Eso es X[0].")), said=f"X[{k}]")


def _window_name(kind: WindowKind) -> str:
    return {WindowKind.RECTANGULAR: "rectangular", WindowKind.HANN: "de Hann", WindowKind.HAMMING: "de Hamming"}[kind]


def peak_amplitude(d: Random) -> Item:
    L, a, kind = d.choice((32, 50, 64, 100)), d.choice((1, 2, 3, 5)), d.choice((WindowKind.RECTANGULAR, WindowKind.HANN))
    total = sum(get_window_samples(kind, L))
    r = K.calc_c7_windowed_peak_amplitude(a, L, kind)
    seen = round(r.values["peak_bilateral"], 2)
    v = 2 * seen / total
    return Item(f"Se enventana un coseno con una ventana {_window_name(kind)} de L = {L} muestras y en la DFT se ve un pico de altura {num(seen)}, justo en una k. ¿Qué amplitud tiene el coseno? (Σw[n] = {num(total)})", "number", v, "", ("Un coseno reparte su amplitud entre F₀ y −F₀.", "Altura del pico = A·Σw[n]/2"), (("Se despeja", f"A = 2·{num(seen)}/{num(total)} = {num(v)}"),), ((seen / total, "Falta el 2: la mitad de la amplitud está en la frecuencia negativa."), (seen, "Eso es la altura del pico; hay que quitar el efecto de la ventana.")), said="A")


def separate(d: Random) -> Item:
    fm, gap = d.choice((8000, 10000, 16000)), d.choice((40, 50, 80, 100, 200))
    kind = d.choice((WindowKind.RECTANGULAR, WindowKind.HANN))
    c = zero_at(kind, 1)
    v = math.ceil(c * fm / gap)
    return Item(f"Con f_m = {fm} Hz hay que distinguir dos tonos separados {gap} Hz con una ventana {_window_name(kind)}. ¿Cuántas muestras hacen falta para que uno caiga, como cerca, en el primer cero del otro?", "whole", v, "muestras", ("El primer cero de la ventana está a c·f_m/L, y la de Hann dobla a la rectangular.", f"Con esta, c = {c}: L ≥ {c}·f_m/Δf"), (("La cuenta", f"L ≥ {c}·{fm}/{gap} = {num(c * fm / gap)}"), ("Hacia arriba", f"L = {v}")), ((fm / gap * (3 - c), "Repasa el ancho del lóbulo de esa ventana: la rectangular tiene el primer cero en f_m/L y la de Hann, en 2f_m/L."),), said="L")


def size_for(d: Random) -> Item:
    a, b = d.randint(5, 60), d.randint(5, 60)
    r = K.calc_c8_dft_size(a, b).values
    return Item(f"x[n] dura {a} muestras y h[n], {b}. Se quiere hacer x ∗ h con DFT cuyo tamaño sea potencia de 2. ¿Cuál es el menor N que da la convolución lineal?", "whole", r["N_pow2"], "", ("La DFT hace una convolución circular: tiene que caber la lineal entera.", f"N ≥ {a} + {b} − 1"), (("Lo que dura", f"{a} + {b} − 1 = {r['N_min']}"), ("La potencia de 2 siguiente", str(r["N_pow2"]))), ((float(r["N_min"]), "Con ese N cabe, pero se pide una potencia de 2."),), said="N")


def image_bin(d: Random) -> Item:
    N, fm = d.choice((64, 128, 256)), d.choice((8000, 16000))
    k = d.randint(5, N // 2 - 5)
    f = k * fm / N
    r = K.calc_c1_frequencies(f, fm, N).values
    return Item(f"Un coseno de {num(f)} Hz se muestrea a {fm} Hz y se le hace una DFT de N = {N}. Sale un pico entre 0 y N/2, y otro. ¿En qué k está el otro?", "whole", r["k_image"], "", ("Un coseno tiene frecuencia positiva y negativa.", "La negativa sale en N − k."), (("El primero", f"k = f·N/f_m = {k}"), ("El otro", f"{N} − {k} = {r['k_image']}")), ((float(k), "Ese es el primero: se pide el de la frecuencia negativa."),), said="k")


# -- Filtros --------------------------------------------------------------------------------------

def decibels(d: Random) -> Item:
    down = d.choice((20, 26, 40, 46, 60, 6))
    v = db_to_mag(-down)
    a = d.choice((1, 2, 5, 10))
    return Item(f"Un filtro atenúa {down} dB. Entra un tono de amplitud {a}. ¿Qué amplitud sale?", "number", a * v, "", ("Para amplitudes, dB = 20·log₁₀(sale/entra).", f"sale = entra·10^(−{down}/20)"), (("El factor", f"10^(−{down}/20) = {num(v)}"), ("La salida", f"{a}·{num(v)} = {num(a * v)}")), ((a * v * v, "Eso es con 10·log₁₀, que es para potencias."), (a / v, "Atenúa: tiene que salir menos.")), said="A")


def _template(d: Random) -> tuple:
    fm, fp = 16000, d.choice((2000, 3000, 4000))
    return fm, fp, fp + d.choice((1000, 1500, 2000)), d.choice((0.5, 1, 2)), d.choice((30, 40, 50))


def _written(t: tuple) -> str:
    fm, fp, fa, ap, aa = t
    return f"Un paso bajo con f_m = {_kilo(fm)} kHz deja pasar hasta {_kilo(fp)} kHz con {num(ap)} dB como mucho, y desde {_kilo(fa)} kHz atenúa al menos {aa} dB"


def tolerance(d: Random) -> Item:
    aa = d.choice((20, 30, 40, 50, 60))
    v = K.calc_c10_filter_tolerances(alpha_p_db=1e-9, alpha_a_db=aa).values["delta_a"]
    return Item(f"En la banda eliminada, un filtro con ganancia 1 en la de paso atenúa {aa} dB. ¿Cuánto vale ahí |H| como mucho?", "number", v, "", ("Son dB de amplitud: 20·log₁₀.",), (("Se despeja", f"δ = 10^(−{aa}/20) = {num(v)}"),), ((v * v, "Eso es con 10·log₁₀, que es para potencias."),), said="δ")


def warp(d: Random) -> Item:
    fm, r = d.choice((8, 10, 16, 20)) * 1000, d.choice((F(1, 8), F(1, 5), F(1, 4), F(3, 10)))
    f = float(fm * r)
    v = K.calc_c13_bilinear_prewarp(f, fm).values["omega_norm"]
    return Item(f"Se diseña un filtro digital por la transformación bilineal, con Ω = tan(πF). Si el corte tiene que caer en {_kilo(f)} kHz y f_m = {_kilo(fm)} kHz, ¿qué Ω se usa en el analógico?", "number", v, "", ("Primero, F = f/f_m.",), (("F", f"{_kilo(f)}/{_kilo(fm)} = {num(r)}"), ("Ω", f"tan(π·{num(r)}) = {num(v)}")), ((math.tan(math.pi * float(r) * math.pi / 180), "Parece que tienes la calculadora en grados."), (math.pi * float(r), "Falta la tangente: es la que corrige la deformación.")), said="Ω")


def order_of(which: str, name: str):
    def form(d: Random) -> Item:
        t = _template(d)
        r = K.calc_c11_iir_min_order(t[1], t[2], t[3], t[4], t[0]).values
        op, oa = r["omega_p"], r["omega_a"]
        ratio = math.sqrt((10 ** (t[4] / 10) - 1) / (10 ** (t[3] / 10) - 1))
        curve = "log₁₀" if which == "butterworth" else "arcosh"
        other = "chebyshev1" if which == "butterworth" else "butterworth"
        real = (math.log(ratio) / math.log(oa / op)) if which == "butterworth" else math.acosh(ratio) / math.acosh(oa / op)
        return Item(f"{_written(t)}. ¿Qué orden mínimo necesita si es de {name}, hecho por la bilineal, con Ω = tan(πf/f_m)?", "whole", r[which], "", ("Pasa las dos frecuencias a Ω.", f"N ≥ {curve}√((10^(α_a/10) − 1)/(10^(α_p/10) − 1)) / {curve}(Ω_a/Ω_p)"), (("Las frecuencias", f"Ω_p = {num(op)}, Ω_a = {num(oa)}, cociente {num(oa / op)}"), ("Las atenuaciones", f"√(…) = {num(ratio)}"), ("El orden", f"N ≥ {num(real)}: N = {r[which]}")), ((float(r[other]), f"Ese es el de {'Chebyshev' if which == 'butterworth' else 'Butterworth'}."), (float(math.floor(real)), "Hay que redondear hacia arriba.")), said="N")
    return form


# -- Cuantificación -------------------------------------------------------------------------------

def step_size(d: Random) -> Item:
    b, V = d.choice((3, 4, 8, 10)), d.choice((1, 2, 5))
    v = K.calc_c18_quantization(b, v_min=-V, v_max=V).values["delta"]
    return Item(f"Un conversor A/D de {b} bits cubre de −{V} a {V} V. ¿Cuánto mide cada escalón?", "number", v, "V", (f"Con {b} bits hay 2^{b} niveles.", "Δ = margen/2^b"), (("Niveles", f"2^{b} = {2 ** b}"), ("Escalón", f"{2 * V}/{2 ** b} = {num(v)} V")), ((V / 2 ** b, f"El margen entero es de {2 * V} V."), (2 * V / b, "Los niveles son 2^b, no b."), (2 * V / (2 ** b - 1), "Aquí se divide entre 2^b niveles, no entre los huecos entre ellos.")), said="Δ")


def bit_rate(d: Random) -> Item:
    fm, b, c = d.choice((8, 16, 44.1, 48)), d.choice((8, 16, 24)), d.choice((1, 2))
    v = fm * 1000 * b * c
    return Item(f"Se graba en {'estéreo' if c == 2 else 'mono'} a {num(fm)} kHz con {b} bits por muestra. ¿Cuántos bits por segundo salen?", "number", v, "bit/s", ("Muestras por segundo × bits por muestra × canales.",), (("La cuenta", f"{num(fm * 1000)}·{b}·{c} = {v:,.0f}".replace(",", " ") + " bit/s"),), ((v / 2, "Son dos canales."),) if c == 2 else ((v / 8, "Eso son bytes por segundo."),), said="Tasa")


def bits_for(d: Random) -> Item:
    want = d.choice(range(35, 101, 5))
    b = K.calc_c18_quantization(target_sqnr_db=want).values["bits"]
    return Item(f"¿Cuántos bits necesita un conversor para que un seno que llena todo el margen tenga una relación señal a ruido de cuantificación de al menos {want} dB?", "whole", b, "bits", ("Cada bit añade unos 6 dB.", "SNR = 6,02·b + 1,76 dB"), (("Se despeja", f"b ≥ ({want} − 1,76)/6,02 = {num((want - 1.76) / 6.02)}"), ("Hacia arriba", f"b = {b}")), ((float(b - 1), "Hay que redondear hacia arriba."),), said="b")


def noise_power(d: Random) -> Item:
    b, V = d.choice((6, 8, 10)), d.choice((1, 2, 5))
    step = K.calc_c18_quantization(b, v_min=-V, v_max=V).values["delta"]
    v = step ** 2 / 12
    return Item(f"Un cuantificador uniforme de {b} bits cubre de −{V} a {V}. Si el error se reparte por igual en ±Δ/2, ¿qué potencia tiene?", "number", v, "", ("La potencia de algo uniforme entre −Δ/2 y Δ/2 es Δ²/12.",), (("El escalón", f"Δ = {2 * V}/{2 ** b} = {num(step)}"), ("La potencia", f"Δ²/12 = {num(v)}")), ((step ** 2, "Falta dividir entre 12."), (step / 12, "El escalón va al cuadrado.")), said="P")


# -- Multiplexado y cambio de tasa ----------------------------------------------------------------

def new_rate(d: Random) -> Item:
    fm, (up, down) = d.choice((8, 12, 24, 48)), d.choice(((3, 2), (2, 3), (1, 4), (4, 1), (3, 4), (2, 1)))
    v = K.calc_c19_multirate(fm * 1000, up, down).values["fm_out_hz"]
    words = f"se interpola por {up}" if down == 1 else f"se diezma por {down}" if up == 1 else f"se interpola por {up} y se diezma por {down}"
    return Item(f"Una señal a {fm} kHz {words}. ¿A qué frecuencia de muestreo queda?", "number", v, "Hz", ("Interpolar mete muestras y diezmar las quita.",), (("La cuenta", f"{fm}·{up}/{down} = {num(v / 1000)} kHz"),), ((fm * 1000 * down / up, "Al revés: interpolar sube la tasa y diezmar la baja."),), said="f_m")


def fdm(d: Random) -> Item:
    n, B, g = d.randint(3, 8), d.choice((3, 4, 5, 10)), d.choice((0, 0.5, 1))
    v = 1000 * (n * B + (n - 1) * g)
    return Item(f"Se ponen {n} canales de {B} kHz uno al lado de otro en frecuencia" + (f", con {num(g)} kHz de guarda entre cada dos" if g else "") + ". ¿Qué ancho de banda ocupan en total?", "number", v, "Hz", ("Hay una guarda menos que canales.",) if g else ("Se suman los anchos.",), (("Los canales", f"{n}·{B} = {n * B} kHz"), *((("Las guardas", f"{n - 1}·{num(g)} = {num((n - 1) * g)} kHz"),) if g else ()), ("En total", f"{num(v / 1000)} kHz")), ((1000.0 * n * (B + g), "Hay una guarda menos que canales."), (1000.0 * n * B, "Faltan las guardas.")) if g else (), said="B")


def tdm(d: Random) -> Item:
    n, B, b = d.choice((4, 8, 10, 24, 30)), d.choice((4, 5, 10)), d.choice((8, 12, 16))
    v = 2000 * B * n * b
    return Item(f"Se muestrean {n} señales de {B} kHz a la frecuencia mínima, con {b} bits por muestra, y se mandan por turnos por una sola línea. ¿Cuántos bits por segundo pasan?", "number", v, "bit/s", ("Cada señal necesita el doble de su ancho de banda en muestras por segundo.", f"En una trama hay {n} muestras de {b} bits."), (("Cada señal", f"{2 * B}000 muestras/s"), ("En total", f"{2 * B}000·{n}·{b} = {num(v / 1e6)} Mbit/s")), ((v / 2, "La frecuencia mínima es el doble del ancho de banda."), (v / n, "Eso es una sola señal."), (v / b, "Eso son muestras por segundo.")), said="Tasa")


def slot(d: Random) -> Item:
    n, fm = d.choice((4, 5, 8, 10)), d.choice((8, 10, 16, 20))
    v = 1 / (fm * 1000) / n
    return Item(f"{n} señales se muestrean a {fm} kHz y se mandan por turnos. ¿Cuánto puede durar como mucho cada pulso?", "number", v * 1e6, "µs", ("Todos los turnos tienen que caber en un periodo de muestreo.",), (("El periodo", f"1/{fm} kHz = {num(1000 / fm)} µs"), ("Entre los turnos", f"{num(1000 / fm)}/{n} = {num(v * 1e6)} µs")), ((1000 / fm, "Eso es el periodo entero: hay que repartirlo."),), said="D")


def cutoff(d: Random) -> Item:
    up, down = d.choice(((3, 2), (2, 3), (4, 3), (3, 4), (5, 2)))
    v = K.calc_c19_multirate(8000, up, down).values["cutoff_F_norm"]
    return Item(f"Para cambiar la tasa por {up}/{down} se interpola por {up}, se filtra y se diezma por {down}. ¿Qué frecuencia de corte F (en ciclos por muestra, a la tasa intermedia) tiene que tener el filtro?", "number", v, "", ("Tiene que quitar las réplicas de interpolar y evitar el solapamiento de diezmar.", "Manda el más exigente: 1/(2·máx(L, M))"), (("Las dos condiciones", f"1/(2·{up}) = {num(F(1, 2 * up))} y 1/(2·{down}) = {num(F(1, 2 * down))}"), ("La menor", num(v))), ((1 / (2 * min(up, down)), "Manda la más pequeña de las dos."), (1 / max(up, down), "La banda llega a 1/2, no a 1: falta un 2.")), said="F")


def resample(d: Random) -> Item:
    a, b = d.sample((8, 12, 16, 22.05, 24, 32, 44.1, 48, 96), 2)
    ratio = F(str(b)) / F(str(a))
    up = K.calc_c19_multirate(a * 1000, ratio.numerator, ratio.denominator).values["L_reduced"]
    return Item(f"Se quiere pasar una grabación de {num(a)} a {num(b)} kHz interpolando por L y diezmando por M. ¿Cuánto vale L, lo más pequeño posible?", "whole", up, "", ("L/M es el cociente entre la tasa nueva y la vieja.", "Simplifica la fracción hasta que no se pueda más."), (("El cociente", f"{num(b)}/{num(a)} = {ratio.numerator}/{ratio.denominator}"), ("L", str(up))), ((float(ratio.denominator), "Eso es M: la nueva va arriba."),), said="L")


# -- Ruido y estimación ---------------------------------------------------------------------------

def snr(d: Random) -> Item:
    a, s = d.choice((1, 2, 3, 4)), d.choice((F(1, 100), F(1, 50), F(1, 10), F(1, 2)))
    ratio = F(a * a, 2) / s
    v = power_to_db(float(ratio))
    return Item(f"A {a}·cos(2πF₀n) se le suma ruido de varianza σ² = {num(s)}. ¿Cuál es la relación señal a ruido en dB?", "number", v, "dB", ("Es un cociente de potencias.", "La de A·cos es A²/2; la del ruido, σ². Potencias: 10·log₁₀."), (("El cociente", f"({a * a}/2)/{num(s)} = {num(ratio)}"), ("En dB", f"10·log₁₀({num(ratio)}) = {num(v)} dB")), ((2 * v, "Son potencias: 10·log₁₀, no 20."), (v + 10 * math.log10(2), "La potencia de A·cos es A²/2."), (float(ratio), "Eso es el cociente: falta pasarlo a dB.")), said="SNR")


def averaged(d: Random) -> Item:
    N, s = d.choice((4, 10, 25, 50, 100)), d.choice((F(1), F(4), F(9), F(1, 4)))
    v = crlb_amplitude([1.0] * N, math.sqrt(s))
    return Item(f"x[n] = A + w[n], con w[n] ruido blanco gaussiano de varianza {num(s)}. Se estima A promediando {N} muestras. ¿Qué varianza tiene el estimador?", "number", v, "", ("La varianza de una suma de cosas independientes es la suma de las varianzas.", "Var = σ²/N, que es además la cota de Cramér-Rao."), (("La cuenta", f"{num(s)}/{N} = {num(v)}"),), ((math.sqrt(v), "Eso es la desviación típica: se pide la varianza."), (float(s), "Promediar reduce la varianza."), (float(s) / math.sqrt(N), "La que baja con √N es la desviación típica; la varianza baja con N.")), said="Var")


def noise_through(d: Random) -> Item:
    if d.random() < 0.5:
        b = _whole_list(d, 3, 3, True)
        h, text = [float(v) for v in b], f"h[n] = {_listed(b)}"
        gain = K.calc_c22_energy_power_parseval(h).values["energy_time"]
        line = " + ".join(f"{_paren(v)}²" for v in b)
        plain = float(sum(b)) ** 2
    else:
        a = d.choice((F(1, 2), F(4, 5), F(3, 5)))
        sq = W.rational((F(1),), (F(1), -a * a))
        text, gain, line, plain = f"h[n] = ({num(a)})ⁿ·u[n]", float(A.absolute_sum(sq, A.closed_form(sq)).exact), f"1/(1 − {num(a * a)})", float((1 / (1 - a)) ** 2)
    s = d.choice((1, 2, 3))
    v = s * gain
    return Item(f"Ruido blanco de media 0 y varianza {s} pasa por {text}. ¿Qué varianza tiene la salida?", "number", v, "", ("Las muestras del ruido no se parecen entre sí: solo se suman sus potencias.", "σ_y² = σ_x²·Σ h[n]²"), (("La energía de h[n]", f"{line} = {num(gain)}"), ("La salida", f"{s}·{num(gain)} = {num(v)}")), ((s * plain, "Se suman los cuadrados, no se eleva al cuadrado la suma."),) if abs(plain - gain) > 0.02 * gain else (), said="σ_y²")


def decay_time(d: Random) -> Item:
    tau, ratio = d.choice((2, 5, 10, 20)), d.choice((10, 100, 1000))
    v = K.calc_c23_effective_duration(tau, ratio).values["t_eff_s"]
    w = K.calc_c23_effective_duration(tau, ratio, is_power=True).values["t_eff_s"]
    return Item(f"h(t) = e^(−t/{tau})·u(t), con t en ms. ¿Cuánto tarda en caer a 1/{ratio} de su valor inicial?", "number", v, "ms", ("Iguala e^(−t/τ) = 1/k y toma logaritmos.",), (("Se despeja", f"t = {tau}·ln {ratio} = {num(v)} ms"),), ((w, "Eso es para la potencia, que cae el doble de rápido."), (tau * math.log10(ratio), "Es el logaritmo neperiano, no el decimal.")), said="t")


FORMS = {
    ("senales", "facil"): (period_one, energy_list), ("senales", "media"): (period_two, power_tones), ("senales", "dificil"): (energy_decay, decay_time),
    ("convolucion", "facil"): (conv_short, conv_length), ("convolucion", "media"): (conv_long, conv_step), ("convolucion", "dificil"): (conv_circular, conv_auto, conv_step),
    ("propiedades", "facil"): (property_of(("lineal", "causal")),), ("propiedades", "media"): (property_of(("invariante", "estable")),), ("propiedades", "dificil"): (stable_impulse, property_of(("invariante", "estable", "causal"))),
    ("sistemas", "facil"): (recursion, dc_gain), ("sistemas", "media"): (stable_poles, pole_size), ("sistemas", "dificil"): (inverse_z, echo_inverse),
    ("respuesta", "facil"): (fir_gain, group_delay), ("respuesta", "media"): (value_at_quarter, removed), ("respuesta", "dificil"): (tone_gain,),
    ("muestreo", "facil"): (apparent, least_rate), ("muestreo", "media"): (two_tones, droop), ("muestreo", "dificil"): (band_rate, droop),
    ("dft", "facil"): (dft_bin, image_bin), ("dft", "media"): (dft_four, size_for), ("dft", "dificil"): (peak_amplitude, separate),
    ("filtros", "facil"): (decibels, tolerance), ("filtros", "media"): (warp, average_null), ("filtros", "dificil"): (order_of("butterworth", "Butterworth"), order_of("chebyshev1", "Chebyshev I")),
    ("cuantizacion", "facil"): (step_size, bit_rate), ("cuantizacion", "media"): (bits_for,), ("cuantizacion", "dificil"): (noise_power, bits_for),
    ("multiplex", "facil"): (new_rate, fdm), ("multiplex", "media"): (tdm, slot), ("multiplex", "dificil"): (cutoff, resample),
    ("ruido", "facil"): (snr,), ("ruido", "media"): (averaged,), ("ruido", "dificil"): (noise_through,),
}

__all__ = ["FORMS", "LEVELS", "TOPICS", "Item", "said_complex"]

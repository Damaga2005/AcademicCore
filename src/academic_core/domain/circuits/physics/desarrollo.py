# SPDX-License-Identifier: MIT
"""El desarrollo con fórmulas de las operaciones cuya traza solo cuenta el método.

Cada operación se describe con sus símbolos y con las fórmulas que llevan de los
datos al resultado (:class:`Ley`; las tablas están en ``desarrollo_*.py``). De una
fórmula salen la forma simbólica, la misma con los números y el valor
(:func:`latex_fisica.ec`).

**Nada se enseña sin comprobar.** Antes de escribirla, la fórmula se evalúa aquí con
los datos de entrada (:func:`evalua`) y se compara con lo que ha dado el motor. Si no
coincide (el motor ha seguido otro camino: un caso que la tabla no cubre), la línea
se calla. Eso prueba que la fórmula da el mismo número que el motor, no que el motor
tenga razón.

Símbolo: ``"símbolo|ruta|unidad"``. La ruta busca en los resultados y luego en los
datos («estados.a.T_K»); admite un factor o un sumando («altura_km*1e3», «T_C+273.15»).
``=c`` toma la constante del catálogo y ``=0.4`` un número; vacía, el valor sale de la
propia fórmula (un paso intermedio que el motor no devuelve).

Línea: ``(título, símbolo que se halla, plantilla)``; sin símbolo es una ley escrita
tal cual, y sin título sigue el paso anterior.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from .constantes import CATALOGO
from .latex_fisica import ec

TOLERANCIA = 1e-6

Linea = tuple[str, str, str]


@dataclass(frozen=True)
class Ley:
    op: str
    simbolos: Mapping[str, str]
    lineas: Sequence[Linea]
    si: Mapping[str, object] = field(default_factory=dict)
    #: para lo que depende de cuántos datos hay: ``f(datos) → (símbolos, líneas)``
    segun: Callable[[Mapping], tuple[Mapping[str, str], Sequence[Linea]]] | None = None


# -- evaluar una plantilla -------------------------------------------------------------------------------------------------

_PIEZA = re.compile(r"\s+|\\[,;:!]|\\(?:left|right)(?![A-Za-z])|(?P<t>«\w+»|\\operatorname\{\w+\}|\\mathrm\{e\}|\\[A-Za-z]+|\d+(?:\.\d+)?|[-+*/^_(){}\[\]|·])")
_FUNCIONES = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan, "arcsin": math.asin, "arccos": math.acos, "arctan": math.atan,
    "ln": math.log, "log": math.log10, "exp": math.exp, "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "coth": lambda x: 1 / math.tanh(x),
}


class _Lector:
    """Descenso recursivo sobre el trozo de LaTeX que usan las plantillas."""

    def __init__(self, tex: str, valores: Mapping[str, float]) -> None:
        self.t: list[str] = []
        at = 0
        while at < len(tex):
            m = _PIEZA.match(tex, at)
            if m is None:
                raise ValueError(f"no se entiende «{tex[at:at + 12]}» en la plantilla")
            if m["t"]:
                self.t.append(m["t"])
            at = m.end()
        self.i, self.v = 0, valores

    def ve(self) -> str:
        return self.t[self.i] if self.i < len(self.t) else ""

    def toma(self, que: str = "") -> str:
        p = self.ve()
        if not p or (que and p != que):
            raise ValueError(f"se esperaba «{que}» y hay «{p}»")
        self.i += 1
        return p

    def suma(self) -> float:
        total = self.producto()
        while self.ve() in ("+", "-"):
            total += self.producto() if self.toma() == "+" else -self.producto()
        return total

    def producto(self) -> float:
        if self.ve() == "-":
            self.toma()
            return -self.producto()
        total = self.potencia()
        while (p := self.ve()) and p not in ("+", "-", ")", "}", "]") and not (p == "|" and self.barra):
            if p in ("·", "\\cdot", "\\times"):
                self.toma()
                total *= self.potencia()
            elif p == "/":
                self.toma()
                total /= self.potencia()
            else:
                total *= self.potencia()
        return total

    barra = 0

    def potencia(self) -> float:
        base = self.atomo()
        if self.ve() == "^":
            self.toma()
            base = base ** self.grupo()
        return base

    def grupo(self) -> float:
        self.toma("{")
        x = self.suma()
        self.toma("}")
        return x

    def atomo(self) -> float:
        p = self.toma()
        if p[0] == "«":
            return self.v[p[1:-1]]
        if p[0].isdigit():
            return float(p)
        if p == "(":
            antes, self.barra = self.barra, 0
            x = self.suma()
            self.toma(")")
            self.barra = antes
            return x
        if p == "|":
            self.barra += 1
            x = self.suma()
            self.barra -= 1
            self.toma("|")
            return abs(x)
        if p == "\\pi":
            return math.pi
        if p == "\\mathrm{e}":
            return math.e
        if p == "\\frac":
            a = self.grupo()
            return a / self.grupo()
        if p == "\\sqrt":
            n = 2.0
            if self.ve() == "[":
                self.toma()
                n = self.suma()
                self.toma("]")
            return self.grupo() ** (1 / n)
        nombre = p[1:].removeprefix("operatorname{").rstrip("}")
        if nombre in _FUNCIONES:
            n = 1.0
            if nombre == "log":                             # siempre con la base escrita: \\log_{10}
                self.toma("_")
                if self.grupo() != 10:
                    raise ValueError("solo se admite el logaritmo en base 10")
            if self.ve() == "^":
                self.toma()
                n = self.grupo()
            return _FUNCIONES[nombre](self.atomo()) ** n
        raise ValueError(f"no se entiende «{p}» en la plantilla")


def evalua(plantilla: str, valores: Mapping[str, float]) -> float:
    """El número que da la plantilla con esos valores (los ángulos, en radianes)."""
    lector = _Lector(plantilla, valores)
    x = lector.suma()
    if lector.ve():
        raise ValueError(f"sobra «{lector.ve()}» en la plantilla")
    if isinstance(x, complex):
        raise ValueError("la fórmula no da un número real")
    return x


# -- buscar los valores ----------------------------------------------------------------------------------------------------

_RUTA = re.compile(r"(?P<ruta>[^*+]+)(?:\*(?P<por>[-+.\de]+)|\+(?P<mas>-?[.\de]+))?$")


def _busca(donde: object, ruta: str) -> float | None:
    if isinstance(donde, Mapping) and ruta in donde:
        x = donde[ruta]
        return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None
    primero, _, resto = ruta.partition(".")
    if not resto:
        if isinstance(donde, (list, tuple)) and primero.isdigit() and int(primero) < len(donde):
            x = donde[int(primero)]
            return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None
        return None
    if isinstance(donde, Mapping):
        return _busca(donde.get(primero), resto)
    if isinstance(donde, (list, tuple)) and primero.isdigit() and int(primero) < len(donde):
        return _busca(donde[int(primero)], resto)
    return None


def _valor(ruta: str, *donde: Mapping) -> float | None:
    if ruta.startswith("="):
        nombre = ruta[1:]
        return CATALOGO[nombre].valor if nombre in CATALOGO else float(nombre)
    m = _RUTA.match(ruta)
    assert m is not None, ruta
    for d in donde:
        x = _busca(d, m["ruta"])
        if x is not None:
            return x * float(m["por"] or 1) + float(m["mas"] or 0)
    return None


def _igual(a: float, b: float) -> bool:
    if a == 0 or b == 0:
        return abs(a - b) < 1e-9
    return math.isclose(a, b, rel_tol=TOLERANCIA)


# -- escribir --------------------------------------------------------------------------------------------------------------

_USA = re.compile(r"«([^»]*)»")


def _aplica(ley: Ley, datos: Mapping, valores: Mapping, fuera: list | None) -> list[tuple[str, list[str]]]:
    try:
        simbolos, lineas = ley.segun(datos) if ley.segun else (ley.simbolos, ley.lineas)
    except KeyError:                                        # falta un dato del que depende la fórmula: no se inventa
        return []
    tabla = {n: (*s.split("|"), "", "")[:3] for n, s in simbolos.items()}
    ruta_de = {n: r for n, (_s, r, _u) in tabla.items()}
    hay: dict[str, float] = {}
    for n, ruta in ruta_de.items():
        x = _valor(ruta, valores, datos) if ruta else None
        if x is not None:
            hay[n] = x
    pasos: list[tuple[str, list[str]]] = []
    titulo, salidas = "", []

    def cierra() -> None:
        # una ley suelta sin ninguna cuenta debajo no es un paso
        if any(cuenta for cuenta, _t in salidas):
            pasos.append((titulo, [t for _c, t in salidas]))

    for nombre, que, plantilla in lineas:
        if nombre:
            cierra()
            titulo, salidas = nombre, []
        if not que:
            salidas.append((False, plantilla))
            continue
        simbolo, ruta, unidad = tabla[que]
        if ruta and (_valor(ruta, valores) is None or _valor(ruta, datos) is not None):
            continue                                        # el motor no lo da en este caso, o es un dato
        usa = _USA.findall(plantilla)
        if any(n not in hay for n in usa):
            continue
        try:
            x = evalua(plantilla, {n: math.radians(hay[n]) if tabla[n][2] == "°" else hay[n] for n in usa})
        except (ValueError, ZeroDivisionError, OverflowError) as error:
            if fuera is not None:
                fuera.append((que, str(error)))
            continue
        if unidad == "°":
            x = math.degrees(x)
        if not math.isfinite(x):
            continue
        # una resta que se anula deja restos de la última cifra: por debajo de 1e-12 de lo que se resta, es cero
        resto = 1e-12 * max((abs(hay[n]) for n in usa if tabla[n][2] == unidad), default=0.0) if re.search(r"\s[+-]\s", plantilla) else 0.0
        if abs(x) <= resto:
            x = 0.0
        if ruta and not _igual(x, hay[que]) and not (x == 0 and abs(hay[que]) <= resto):
            if fuera is not None:
                fuera.append((que, f"la fórmula da {x!r} y el motor {hay[que]!r}"))
            continue
        hay.setdefault(que, x)
        # sin el ruido de la última cifra, un 0,6 exacto se escribe «= 0,6» y no «≈»
        limpio = {n: float(f"{hay[n]:.12g}") for n in {*usa, que}} | ({que: 0.0} if x == 0 else {})
        salidas.append((True, ec(simbolo, plantilla, {n: (tabla[n][0], limpio[n], tabla[n][2]) for n in usa}, limpio[que], unidad)))
    cierra()
    return pasos


def leyes() -> dict[str, list[Ley]]:
    from . import (desarrollo_campos, desarrollo_guias, desarrollo_materia, desarrollo_mecanica, desarrollo_medida, desarrollo_moleculas,
                   desarrollo_ondas, desarrollo_ondas_planas, desarrollo_optica, desarrollo_relativista, desarrollo_seidel,
                   desarrollo_termica, desarrollo_vectores)

    todas: dict[str, list[Ley]] = {}
    for m in (desarrollo_mecanica, desarrollo_medida, desarrollo_ondas, desarrollo_ondas_planas, desarrollo_guias, desarrollo_optica, desarrollo_seidel, desarrollo_termica, desarrollo_campos,
              desarrollo_materia, desarrollo_moleculas, desarrollo_relativista, desarrollo_vectores):
        for ley in m.LEYES:
            todas.setdefault(ley.op, []).append(ley)
    return todas


_TODAS: dict[str, list[Ley]] = {}


def desarrollo(op: str, datos: Mapping, valores: Mapping, fuera: list | None = None) -> list[tuple[str, list[str]]]:
    """``[(título, [líneas en LaTeX])]``; vacío si no hay fórmulas para la operación.

    ``fuera`` recoge las líneas calladas por no coincidir con el motor.
    """
    if not _TODAS:
        _TODAS.update(leyes())
    pasos: list[tuple[str, list[str]]] = []
    for ley in _TODAS.get(op) or ():
        if all(datos.get(k) == v for k, v in ley.si.items()):
            pasos += _aplica(ley, datos, valores, fuera)
    return pasos


__all__ = ["Ley", "desarrollo", "evalua", "leyes"]

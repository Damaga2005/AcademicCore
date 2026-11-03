# SPDX-License-Identifier: MIT
"""CI-4 (§7.2 «Jerarquía»): biblioteca de bloques **de serie**.

Cuatro hojas que trae el laboratorio de fábrica, listas para colocar como
bloque `X` y reutilizar: la **etapa en emisor común** con polarización por
divisor, el **par diferencial** con resistencia de cola, el **espejo de
corriente** de dos transistores y el **Sallen-Key paso bajo** de ganancia
unidad. Cada valor de la hoja es una expresión sobre sus `.param` (§7.2), así
que cada instancia los cambia sin tocar la hoja (`params:` de SPICE).

**Honestidad de datos (§7.3).** Los transistores son **modelos docentes**,
no piezas comerciales: Ebers-Moll con los valores por defecto del editor
(`Is = 1e-14 A`, `βF = 100`, `βR = 1`; `Vt = kT/q` a 27 °C), sin efecto Early ni
capacidades. El op-amp del Sallen-Key es el **ideal** (nulor). Los valores de
R y C son de aula, elegidos para que el punto de trabajo caiga en activa con
12 V; no salen de ningún diseño publicado. Cada hoja lo dice en sus notas.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits.bloques import SubSheet
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import parse_quantity

#: Procedencia común (§7.3): modelo docente, no hoja de datos.
PROCEDENCIA = ("modelo docente (no es una pieza comercial): transistores Ebers-Moll con "
               "Is = 1e-14 A, βF = 100, βR = 1 y Vt = kT/q a 27 °C, sin Early ni "
               "capacidades; op-amp ideal")


def _bjt(polaridad: str = "NPN") -> dict:
    from academic_core.domain.circuits.circuits.spice_modelos import VT_TNOM
    from academic_core.domain.circuits.units import Quantity, parse_unit
    q = parse_quantity
    # Vt = kT/q a 27 °C (la TNOM de SPICE): el mismo que usa ngspice, para que
    # el bloque exportado simule igual allí
    return {"polarity": polaridad, "Is": q("1e-14 A"), "Bf": q("100"), "Br": q("1"),
            "Nf": q("1"), "Nr": q("1"), "Vt": Quantity(+VT_TNOM, parse_unit("V"))}


@dataclass(frozen=True)
class BloqueSerie:
    nombre: str
    titulo: str
    descripcion: str
    pines: tuple[tuple[str, str], ...]
    parametros: tuple[tuple[str, str], ...]
    #: (ref, tipo, {pin: red}, expresión del valor o "")
    piezas: tuple[tuple[str, str, dict, str], ...]
    #: posiciones de dibujo (x, y, rot) por ref, en rejilla
    dibujo: dict

    def hoja(self) -> SubSheet:
        """La hoja lista para la biblioteca del circuito (con sus `.param`)."""
        c = Circuit(self.nombre)
        for ref, tipo, pines, _expr in self.piezas:
            x, y, rot = self.dibujo.get(ref, (0, 0, 0))
            md = {"x": x, "y": y, "rot": rot}
            if tipo == "Q":
                c.add(Component(ref, "Q", None, dict(pines), _bjt(), md))
            elif tipo == "O":
                c.add(Component(ref, "O", None, dict(pines), {}, md))
            else:
                # valor provisional; `reemplaza_parametros` lo sustituye por el de la expresión
                c.add(Component(ref, tipo, parse_quantity("1 " + P.UNIDAD_BASE[tipo]),
                                dict(pines), {}, md))
        for ref, tipo, _pines, expr in self.piezas:
            if expr:
                c = _con_expr(c, ref, expr)
        c = P.reemplaza_parametros(c, dict(self.parametros))
        return SubSheet(self.nombre, self.pines, c, notas=f"{self.descripcion} {PROCEDENCIA}.")


def _con_expr(c: Circuit, ref: str, expr: str) -> Circuit:
    from dataclasses import replace
    out = Circuit(c.name)
    out.parametros = dict(c.parametros)
    for x in c.components:
        if x.ref == ref:
            x = replace(x, metadata={**x.metadata, P.EXPR: expr})
        out.add(x)
    return out


SERIE: dict[str, BloqueSerie] = {b.nombre: b for b in (
    BloqueSerie(
        "etapa_ec", "Etapa en emisor común",
        "Emisor común con polarización por divisor (R1 = rb1, R2 = rb2), R4 = re "
        "desacoplada por C2 = ce, acoplo de entrada C1 = cin y carga R3 = rc; la salida "
        "es el colector.",
        (("in", "l"), ("vcc", "l"), ("out", "r")),
        (("rb1", "47k"), ("rb2", "10k"), ("rc", "4k7"), ("re", "1k"),
         ("cin", "10u"), ("ce", "100u")),
        (("R1", "R", {"1": "vcc", "2": "b"}, "rb1"),
         ("R2", "R", {"1": "b", "2": "0"}, "rb2"),
         ("R3", "R", {"1": "vcc", "2": "out"}, "rc"),
         ("R4", "R", {"1": "e", "2": "0"}, "re"),
         ("C1", "C", {"1": "in", "2": "b"}, "cin"),
         ("C2", "C", {"1": "e", "2": "0"}, "ce"),
         ("Q1", "Q", {"C": "out", "B": "b", "E": "e"}, "")),
        {"Q1": (8, 4, 0), "R1": (4, 0, 90), "R2": (4, 8, 90), "R3": (8, 0, 90),
         "R4": (8, 8, 90), "C1": (0, 4, 0), "C2": (12, 8, 90)}),
    BloqueSerie(
        "par_diferencial", "Par diferencial",
        "Par de BJT NPN emparejados con cargas RC y resistencia de cola REE a la "
        "alimentación negativa.",
        (("inp", "l"), ("inn", "l"), ("vcc", "l"), ("vee", "l"), ("outp", "r"), ("outn", "r")),
        (("rc", "10k"), ("ree", "10k")),
        (("R1", "R", {"1": "vcc", "2": "outn"}, "rc"),
         ("R2", "R", {"1": "vcc", "2": "outp"}, "rc"),
         ("R3", "R", {"1": "e", "2": "vee"}, "ree"),
         ("Q1", "Q", {"C": "outn", "B": "inp", "E": "e"}, ""),
         ("Q2", "Q", {"C": "outp", "B": "inn", "E": "e"}, "")),
        {"Q1": (4, 4, 0), "Q2": (12, 4, 0), "R1": (4, 0, 90), "R2": (12, 0, 90),
         "R3": (8, 8, 90)}),
    BloqueSerie(
        "espejo_corriente", "Espejo de corriente",
        "Espejo simple de dos NPN: Q1 en diodo fija VBE y Q2 copia su corriente; "
        "la corriente de referencia entra por «ref».",
        (("ref", "l"), ("out", "r")),
        (),
        (("Q1", "Q", {"C": "ref", "B": "ref", "E": "0"}, ""),
         ("Q2", "Q", {"C": "out", "B": "ref", "E": "0"}, "")),
        {"Q1": (0, 4, 0), "Q2": (8, 4, 0)}),
    BloqueSerie(
        "sallen_key_pb", "Sallen-Key paso bajo (ganancia 1)",
        "Filtro activo de segundo orden, ganancia unidad, con op-amp ideal: "
        "H(s) = 1 / (s²·R1·R2·C1·C2 + s·C2·(R1+R2) + 1).",
        (("in", "l"), ("out", "r")),
        (("r1", "10k"), ("r2", "10k"), ("c1", "22n"), ("c2", "10n")),
        (("R1", "R", {"1": "in", "2": "a"}, "r1"),
         ("R2", "R", {"1": "a", "2": "b"}, "r2"),
         ("C1", "C", {"1": "a", "2": "out"}, "c1"),
         ("C2", "C", {"1": "b", "2": "0"}, "c2"),
         ("O1", "O", {"+": "b", "-": "out", "o": "out"}, "")),
        {"R1": (0, 4, 0), "R2": (4, 4, 0), "C1": (6, 0, 90), "C2": (8, 8, 90),
         "O1": (12, 4, 0)}),
)}


def catalogo_serie() -> list[dict]:
    """Lo que ve el alumno al elegir: nombre, título, pines, parámetros y procedencia."""
    return [{"nombre": b.nombre, "titulo": b.titulo, "descripcion": b.descripcion,
             "pines": [p for p, _ in b.pines], "parametros": dict(b.parametros),
             "procedencia": PROCEDENCIA}
            for b in SERIE.values()]


def hoja_serie(nombre: str) -> SubSheet:
    try:
        return SERIE[nombre].hoja()
    except KeyError:
        raise EntradaInvalida(
            f"no hay bloque de serie {nombre!r}; hay: {', '.join(sorted(SERIE))}") from None


def anade_a_biblioteca(biblioteca: dict, nombre: str) -> tuple[dict, str]:
    """La biblioteca con el bloque de serie añadido (sin pisar una hoja del alumno).

    Si ya hay una hoja con ese nombre y es la de serie, se reutiliza; si es otra
    distinta (el alumno la cambió o es suya), la de serie entra como
    `nombre_2`, `nombre_3`…: nunca se sustituye en silencio lo que ya había.
    Devuelve la biblioteca nueva y el nombre con que quedó.
    """
    from academic_core.domain.circuits.circuits.bloques import compara
    hoja = hoja_serie(nombre)
    out = dict(biblioteca)
    candidato, k = nombre, 1
    while candidato in out:
        if not compara(out[candidato], SubSheet(candidato, hoja.pins, hoja.circuito, hoja.notas)):
            return out, candidato
        k += 1
        candidato = f"{nombre}_{k}"
    out[candidato] = SubSheet(candidato, hoja.pins, hoja.circuito, hoja.notas)
    return out, candidato


__all__ = ["PROCEDENCIA", "SERIE", "BloqueSerie", "anade_a_biblioteca", "catalogo_serie",
           "hoja_serie"]

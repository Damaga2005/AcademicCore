# SPDX-License-Identifier: MIT
"""El circuito de un ejercicio de Circuitos: su netlist, para dibujarlo junto al enunciado y para abrirlo en Resolver.

El enunciado no siempre basta: «en el circuito…» sin circuito, o un amplificador que no dice si invierte. Aquí se
monta con los datos del ejercicio; si no se reconoce de qué circuito habla, no hay dibujo (``None``)."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from academic_core.application.circuit_examples import placed
from academic_core.application.circuit_files import sketch_of
from academic_core.application.circuit_sketch import Sketch, read

_VALUE = re.compile(r"\s*([+-]?[\d.]+(?:[eE][+-]?\d+)?)\s*(?:([GMkmuµnp]?)(?:ohm|Ω|V|A|F|H|s))?\s*")
_PREFIX = {"M": "meg", "µ": "u"}
_NOTE_BJT = "Resolver usa un transistor con V_BE variable, no los 0,7 V fijos del enunciado: los resultados se parecen, pero no coinciden."
_NOTE_DIODE = "Resolver usa un diodo de curva exponencial, no los 0,7 V fijos del enunciado: los resultados se parecen, pero no coinciden."


@dataclass(frozen=True)
class Figure:
    text: str               # la netlist
    asks: str               # lo que se pide, como se le pregunta a Resolver
    words: str = ""         # cómo está montado, si el enunciado no lo dice
    note: str = ""          # en qué se aparta Resolver del modelo del enunciado

    drawn: Sketch | None = None      # colocado a mano, si el automático no queda bien

    def sketch(self) -> Sketch | None:
        return self.drawn or sketch_of(self.text)


def _biased(text: str, refs: tuple, nets: tuple) -> Sketch:
    """Un transistor con su divisor, como en clase: la fuente a un lado y todo entre dos carriles."""
    supply, up, down, load, tail, device = refs
    top, gate, out, foot = nets
    return placed(text, {supply: (3, 2, 3, 14), up: (10, 2, 10, 8), down: (10, 8, 10, 14), device: (18, 6, 14, 8, 18, 10), load: (18, 2, 18, 6),
                         tail: (18, 10, 18, 14)}, [(3, 2, 18, 2), (3, 14, 18, 14), (10, 8, 14, 8), (18, 6, 21, 6), (18, 10, 21, 10)], (10, 14),
                  {top: (6, 2), gate: (12, 8), out: (21, 6), foot: (21, 10)})


def _spice(value: str) -> str:
    """``2.2 Mohm`` → ``2.2meg``; vacío si no es de las unidades que lleva una netlist."""
    m = _VALUE.fullmatch(value.replace("\u03bc", "\u00b5"))
    return m[1] + _PREFIX.get(m[2] or "", m[2] or "") if m else ""


def _divider(v: dict, _raw: dict) -> Figure:
    return Figure(f"V1 in 0 {v['Vs']}\nR1 in out {v['R1']}\nR2 out 0 {v['R2']}\nRL out 0 {v['RL']}", "V(out)")


def _ladder(v: dict, _raw: dict) -> Figure:
    lines, before, n = [f"V1 in 0 {v['Vs']}"], "in", 1
    while f"Rs{n}" in v:
        lines += [f"Rs{n} {before} n{n} {v[f'Rs{n}']}", f"Rp{n} n{n} 0 {v[f'Rp{n}']}"]
        before, n = f"n{n}", n + 1
    return Figure("\n".join(lines), f"Thevenin({before},0)")


def _rc(v: dict, _raw: dict) -> Figure:
    return Figure(f"V1 in 0 {v['V']}\nR1 in out {v['R']}\nC1 out 0 {v['C']}", f"x(C1), x(C1,{v['t1']})")


def _rlc(v: dict, _raw: dict) -> Figure:
    return Figure(f"V1 in 0 1\nR1 in a {v['R']}\nL1 a out {v['L']}\nC1 out 0 {v['C']}", "H(in,out), x(C1)")


def _bjt(v: dict, _raw: dict) -> Figure:
    text = (f"VCC vcc 0 {v['VCC']}\nR1 vcc b {v['R1']}\nR2 b 0 {v['R2']}\nRC vcc c {v['RC']}\nRE e 0 {v['RE']}\nQ1 c b e QN\n"
            f".model QN NPN(Bf={v['beta']})")
    return Figure(text, "Q, I(RC), V(c,e)", note=_NOTE_BJT, drawn=_biased(text, ("VCC", "R1", "R2", "RC", "RE", "Q1"), ("vcc", "b", "c", "e")))


def _mos(v: dict, _raw: dict) -> Figure:
    # I_D = K·(V_GS − V_t)² con K en mA/V²; en SPICE es KP/2·W/L
    text = (f"VDD vdd 0 {v['VDD']}\nRG1 vdd g {v['RG1']}\nRG2 g 0 {v['RG2']}\nRD vdd d {v['RD']}\nRS s 0 {v['RS']}\nM1 d g s s MN W=1u L=1u\n"
            f".model MN NMOS(Vto={v['Vt']} KP={2 * float(v['K']):g}m)")
    return Figure(text, "Q, I(RD), V(g,s), V(d,s)", drawn=_biased(text, ("VDD", "RG1", "RG2", "RD", "RS", "M1"), ("vdd", "g", "d", "s")))


def _opamp(v: dict, raw: dict) -> Figure:
    inverts = str(raw["objetivos"][0].get("formula", "")).replace(" ", "").startswith("G=-")
    source, foot, plus = ("in", "in", "0") if inverts else ("in", "0", "in")
    words = "Vin entra por R1 a la entrada −, la entrada + va a masa y Rf une la salida con la entrada −." if inverts else \
        "Vin entra por la entrada +, R1 va de la entrada − a masa y Rf une la salida con la entrada −."
    return Figure(f"V1 {source} 0 {v['Vin']}\nR1 {foot} n {v['R1']}\nRf n out {v['Rf']}\nO1 {plus} n out", "V(out)", words,
                  f"Resolver no satura el amplificador: si la salida pasa de {v['Vsat']} V, vale ±{v['Vsat']} V.")


def _sallen_key(v: dict, _raw: dict) -> Figure:
    return Figure(f"V1 in 0 AC 1\nR1 in a {v['R']}\nR2 a b {v['R']}\nC1 a out {v['C1']}\nC2 b 0 {v['C2']}\nO1 b out out", "H(in,out)",
                  "C1 une el punto entre las dos resistencias con la salida; C2 va de la entrada + a masa.")


_OF: dict[str, Callable[[dict, dict], Figure]] = {
    "divisor-cargado": _divider, "thevenin-n-nodos": _ladder, "rc-conmutacion": _rc, "rlc-segundo-orden": _rlc,
    "bjt-polarizacion": _bjt, "mos-polarizacion": _mos, "opamp-ganancia": _opamp, "filtro-sk": _sallen_key,
}


def _of_goal(raw: dict) -> Figure | None:
    """Los de diodos traen ya la netlist en el apartado de los estados."""
    text = next((g["circuito"] for g in raw["objetivos"] if g.get("tipo") == "region-de-trabajo" and g.get("circuito")), "")
    if not text:
        return None
    title, _nl, rest = text.strip().partition("\n")              # la primera línea de SPICE es el título
    lines, _extra, problems = read(rest)
    if problems:
        return None
    diodes = [x for x in lines if x.ref[0].upper() == "D"]
    words = " ".join(f"{x.ref}: ánodo en {x.nodes[0]}, cátodo en {x.nodes[1]}.".replace(" en 0", " en masa") for x in diodes)
    return Figure(rest.strip(), "Q, I(R1)" if any(x.ref == "R1" for x in lines) else "Q", words, _NOTE_DIODE if diodes else "")


def figure(raw: dict) -> Figure | None:
    """El circuito del ejercicio ``raw`` (``circuits-exercise/1``), o nada si no se sabe cuál es."""
    kind = str(raw.get("semilla") or "").partition("@")[0]
    try:
        if (build := _OF.get(kind)) is not None:
            return build({k: s for k, x in raw["datos"].items() if (s := _spice(str(x)))}, raw)
        return _of_goal(raw)
    except (KeyError, ValueError, IndexError, TypeError):
        return None

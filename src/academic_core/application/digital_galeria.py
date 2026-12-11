# SPDX-License-Identifier: MIT
"""Galería de circuitos de libro para el editor (DL-3, §6.2 «Ejemplos»).

Cada ejemplo es un ``DigitalDesign`` que se carga en el editor y se **modifica**.
Junto al constructor va un **oráculo aritmético** escrito en Python (sumas,
comparaciones, desplazamientos con enteros), independiente del álgebra de Boole
y del motor: las pruebas simulan cada ejemplo con el motor certificado F8-Q en
todas las combinaciones de entrada y lo comparan con ese oráculo.

Los ejemplos usan a propósito lo nuevo de DL-3: salidas explícitas, buses con
separadores y uniones, etiquetas de red y constantes. Quedan fuera los
secuenciales (biestable, contador: DL-8) y la ALU y el display de 7 segmentos
como bloques (DL-9).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from academic_core.application.digital_design import DigitalDesign, default_stim
from academic_core.domain.digital.mensajes import error as _err
from academic_core.domain.digital.mensajes import m as _m
from academic_core.domain.digital.mensajes import registrar
from academic_core.domain.digital.mensajes import valor as _v
from academic_core.errors import ValidationError

#: plantillas de los textos de este módulo (DL-13, `mensajes`)
TEXTOS = {
    "app.galeria.suma_tres_bits_acarreo": "Suma de tres bits con acarreo",
    "app.galeria.seleccion_como_bus_2": "Selección como bus de 2 bits y etiquetas de red",
    "app.galeria.acarreo_cascada_buses_3": "Acarreo en cascada con buses A[3:0], B[3:0], S[3:0]",
    "app.galeria.no_hay_ningun_ejemplo": "no hay ningún ejemplo «{eid}»",
    # añadidas con el convertidor (DL-13 corte 21)
    "app.galeria.a.habilitacion_e_bit_mas": "Con habilitación E; A es el bit de más peso",
    "app.galeria.a.constante_1": "Con una constante 1",
}
registrar(TEXTOS)


@dataclass(frozen=True)
class Ejemplo:
    id: str
    titulo: str
    descripcion: str
    construir: Callable[[], DigitalDesign]
    #: entradas planas (bits) → salidas planas esperadas; enteros, sin álgebra de Boole
    oraculo: Callable[[dict[str, int]], dict[str, int]]


class _Dib:
    """Constructor con ids legibles: coloca, renombra y cablea."""

    def __init__(self, nombre: str):
        self.d = DigitalDesign(nombre)
        self._k = 0

    def inp(self, eid: str, x: int, y: int, width: int = 1) -> str:
        tmp = self.d.add_input(x, y, width)
        self.d.set_stimulus(tmp, **default_stim(self._k))
        self._k += 1
        self.d.rename(tmp, eid)
        return eid

    def out(self, eid: str, src: str, x: int, y: int, width: int = 1) -> str:
        tmp = self.d.add_output(x, y, width)
        self.d.rename(tmp, eid)
        self.d.connect(src, eid, 0)
        return eid

    def g(self, kind: str, ins: list[str], x: int, y: int, eid: str | None = None) -> str:
        gid = self.d.add_gate(kind, x, y)
        if kind != "NOT" and len(ins) != self.d.elements[gid]["n"]:
            self.d.set_arity(gid, len(ins))
        if eid:
            self.d.rename(gid, eid)
            gid = eid
        for p, s in enumerate(ins):
            self.d.connect(s, gid, p)
        return gid

    def split(self, src: str, width: int, x: int, y: int) -> str:
        sid = self.d.add_split(width, x, y)
        self.d.connect(src, sid, 0)
        return sid

    def join(self, bits: list[str], x: int, y: int) -> str:
        jid = self.d.add_join(len(bits), x, y)
        for p, s in enumerate(bits):
            self.d.connect(s, jid, p)
        return jid

    def label(self, net: str, x: int, y: int, src: str | None = None) -> str:
        lid = self.d.add_label(net, x, y)
        if src is not None:
            self.d.connect(src, lid, 0)
        return lid


def _num(v: dict[str, int], bus: str, w: int) -> int:
    return sum(v[f"{bus}_{k}"] << k for k in range(w))


def _bits(bus: str, valor: int, w: int) -> dict[str, int]:
    return {f"{bus}_{k}": (valor >> k) & 1 for k in range(w)}


# -- ejemplos -------------------------------------------------------------------------------

def semisumador() -> DigitalDesign:
    b = _Dib("semisumador")
    b.inp("A", 1, 2)
    b.inp("B", 1, 6)
    b.out("S", b.g("XOR", ["A", "B"], 7, 1), 14, 2)
    b.out("Co", b.g("AND", ["A", "B"], 7, 6), 14, 7)
    return b.d


def _sumador_completo(b: _Dib, a: str, bb: str, c: str, x: int, y: int) -> tuple[str, str]:
    p = b.g("XOR", [a, bb], x, y)
    s = b.g("XOR", [p, c], x + 6, y)
    g1 = b.g("AND", [a, bb], x, y + 4)
    g2 = b.g("AND", [p, c], x + 6, y + 4)
    co = b.g("OR", [g1, g2], x + 12, y + 4)
    return s, co


def sumador_completo() -> DigitalDesign:
    b = _Dib("sumador-completo")
    for k, n in enumerate("ABC"):
        b.inp(n, 1, 2 + 4 * k)
    s, co = _sumador_completo(b, "A", "B", "C", 7, 2)
    b.out("S", s, 24, 2)
    b.out("Co", co, 24, 7)
    return b.d


def mux2() -> DigitalDesign:
    b = _Dib("multiplexor-2a1")
    b.inp("D0", 1, 1)
    b.inp("D1", 1, 5)
    b.inp("S", 1, 9)
    ns = b.g("NOT", ["S"], 6, 9)
    a0 = b.g("AND", ["D0", ns], 12, 1)
    a1 = b.g("AND", ["D1", "S"], 12, 5)
    b.out("Y", b.g("OR", [a0, a1], 18, 3), 25, 4)
    return b.d


def mux4() -> DigitalDesign:
    """Multiplexor 4 a 1 con la selección como bus de 2 bits y etiquetas de red."""
    b = _Dib("multiplexor-4a1")
    for k in range(4):
        b.inp(f"D{k}", 1, 1 + 5 * k)
    b.inp("S", 1, 23, width=2)
    sp = b.split("S", 2, 5, 22)
    b.label("s0", 9, 21, f"{sp}.0")
    b.label("s1", 9, 24, f"{sp}.1")
    r0, r1 = b.label("s0", 13, 28), b.label("s1", 13, 31)
    n0, n1 = b.g("NOT", [r0], 19, 28), b.g("NOT", [r1], 19, 31)
    sel = [[n1, n0], [n1, r0], [r1, n0], [r1, r0]]
    ands = [b.g("AND", [f"D{k}", *sel[k]], 27, 1 + 5 * k) for k in range(4)]
    b.out("Y", b.g("OR", ands, 34, 8), 41, 9)
    return b.d


def decodificador() -> DigitalDesign:
    b = _Dib("decodificador-2a4")
    b.inp("A", 1, 2)       # bit de más peso
    b.inp("B", 1, 6)
    b.inp("E", 1, 10)      # habilitación
    na, nb = b.g("NOT", ["A"], 6, 2), b.g("NOT", ["B"], 6, 6)
    combos = [(na, nb), (na, "B"), ("A", nb), ("A", "B")]
    for k, (x, y) in enumerate(combos):
        b.out(f"Y{k}", b.g("AND", [x, y, "E"], 14, 1 + 5 * k), 21, 2 + 5 * k)
    return b.d


def comparador() -> DigitalDesign:
    """Comparador de 2 bits con entradas de bus: A > B, A = B, A < B."""
    b = _Dib("comparador-2-bits")
    b.inp("A", 1, 2, width=2)
    b.inp("B", 1, 10, width=2)
    sa, sb = b.split("A", 2, 5, 2), b.split("B", 2, 5, 10)
    a0, a1, b0, b1 = f"{sa}.0", f"{sa}.1", f"{sb}.0", f"{sb}.1"
    na0, na1 = b.g("NOT", [a0], 10, 1), b.g("NOT", [a1], 10, 4)
    nb0, nb1 = b.g("NOT", [b0], 10, 9), b.g("NOT", [b1], 10, 12)
    e1 = b.g("XNOR", [a1, b1], 17, 6)
    e0 = b.g("XNOR", [a0, b0], 17, 11)
    gt1 = b.g("AND", [a1, nb1], 17, 1)
    gt0 = b.g("AND", [e1, a0, nb0], 24, 1)
    lt1 = b.g("AND", [na1, b1], 17, 16)
    lt0 = b.g("AND", [e1, na0, b0], 24, 15)
    b.out("GT", b.g("OR", [gt1, gt0], 31, 1), 38, 2)
    b.out("EQ", b.g("AND", [e1, e0], 24, 8), 38, 9)
    b.out("LT", b.g("OR", [lt1, lt0], 31, 15), 38, 16)
    return b.d


def sumador4() -> DigitalDesign:
    """Sumador de 4 bits con acarreo en cascada (ripple), buses A, B y S."""
    b = _Dib("sumador-4-bits")
    b.inp("A", 1, 2, width=4)
    b.inp("B", 1, 8, width=4)
    b.inp("C", 1, 14)
    sa, sb = b.split("A", 4, 5, 2), b.split("B", 4, 5, 8)
    c, sumas = "C", []
    for k in range(4):
        s, c = _sumador_completo(b, f"{sa}.{k}", f"{sb}.{k}", c, 10 + 20 * k, 20)
        sumas.append(s)
    b.out("S", b.join(sumas, 92, 4), 98, 4, width=4)
    b.out("Co", c, 98, 26)
    return b.d


def gray4() -> DigitalDesign:
    """Binario a Gray de 4 bits: G3 = B3, Gk = B(k+1) ⊕ Bk."""
    b = _Dib("binario-a-gray")
    b.inp("B", 1, 4, width=4)
    sp = b.split("B", 4, 5, 4)
    bits = [b.g("XOR", [f"{sp}.{k + 1}", f"{sp}.{k}"], 11, 1 + 4 * k) for k in range(3)]
    b.out("G", b.join([*bits, f"{sp}.3"], 18, 4), 24, 4, width=4)
    return b.d


def paridad() -> DigitalDesign:
    """Bit de paridad impar de 4 bits: P = A ⊕ B ⊕ C ⊕ D ⊕ 1 (con una constante)."""
    b = _Dib("paridad-impar")
    for k, n in enumerate("ABCD"):
        b.inp(n, 1, 1 + 4 * k)
    uno = b.d.add_const(1, 1, 17)
    b.out("P", b.g("XOR", ["A", "B", "C", "D", uno], 8, 7), 15, 8)
    return b.d


EJEMPLOS: tuple[Ejemplo, ...] = (
    Ejemplo("semisumador", "Semisumador", "S = A ⊕ B, Co = A·B", semisumador,
            lambda v: {"S": (v["A"] + v["B"]) & 1, "Co": (v["A"] + v["B"]) >> 1}),
    Ejemplo("sumador_completo", "Sumador completo", _m("app.galeria.suma_tres_bits_acarreo"),
            sumador_completo,
            lambda v: {"S": (v["A"] + v["B"] + v["C"]) & 1, "Co": (v["A"] + v["B"] + v["C"]) >> 1}),
    Ejemplo("mux2", "Multiplexor 2 a 1", "Y = D_S", mux2,
            lambda v: {"Y": v["D1"] if v["S"] else v["D0"]}),
    Ejemplo("mux4", "Multiplexor 4 a 1", _m("app.galeria.seleccion_como_bus_2"),
            mux4, lambda v: {"Y": v[f"D{_num(v, 'S', 2)}"]}),
    Ejemplo("decodificador", "Decodificador 2 a 4", _m("app.galeria.a.habilitacion_e_bit_mas"),
            decodificador,
            lambda v: {f"Y{k}": int(v["E"] == 1 and 2 * v["A"] + v["B"] == k) for k in range(4)}),
    Ejemplo("comparador", "Comparador de 2 bits", "A > B, A = B y A < B con buses", comparador,
            lambda v: {"GT": int(_num(v, "A", 2) > _num(v, "B", 2)),
                       "EQ": int(_num(v, "A", 2) == _num(v, "B", 2)),
                       "LT": int(_num(v, "A", 2) < _num(v, "B", 2))}),
    Ejemplo("sumador4", "Sumador de 4 bits", _m("app.galeria.acarreo_cascada_buses_3"),
            sumador4,
            lambda v: {**_bits("S", (_num(v, "A", 4) + _num(v, "B", 4) + v["C"]) & 15, 4),
                       "Co": (_num(v, "A", 4) + _num(v, "B", 4) + v["C"]) >> 4}),
    Ejemplo("gray4", "Binario a Gray (4 bits)", "G = B ⊕ (B >> 1)", gray4,
            lambda v: _bits("G", _num(v, "B", 4) ^ (_num(v, "B", 4) >> 1), 4)),
    Ejemplo("paridad", "Paridad impar (4 bits)", _m("app.galeria.a.constante_1"), paridad,
            lambda v: {"P": 1 - (v["A"] + v["B"] + v["C"] + v["D"]) % 2}),
)


def ejemplo(eid: str) -> DigitalDesign:
    for e in EJEMPLOS:
        if e.id == eid:
            return e.construir()
    raise _err(ValidationError, "INVALID_DESIGN", _m("app.galeria.no_hay_ningun_ejemplo", eid=_v(eid)))


__all__ = ["EJEMPLOS", "Ejemplo", "ejemplo"]

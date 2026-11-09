# SPDX-License-Identifier: MIT
"""CI-3 (M6, §6.6.5): el transformado en `s` dibujado, ahora con dependientes.

El dibujo numérico (`a_laplace`, un `s` real) y el simbólico
(`a_laplace_simbolico`, `grafo_simbolico`) rehusaban todo lo que no fuera R, L,
C, V e I. Ahora admiten E, G, H, F, el op-amp ideal O y el transformador ideal T,
que en `s` no cambian. Cuando H o F miden la corriente de una L o un C, el
transformado lleva un amperímetro de 0 V atribuido a ese almacenador.

Oráculos: el segundo camino del propio dibujo (el transformado resistivo lo
resuelve el DC exacto en el numérico; las etiquetas dan el valor exacto en cuatro
`s` reales en el simbólico) y, además, que el `V(s)` del motor de Laplace evaluado
en `s = 8` coincide con la tensión del transformado dibujado resuelto en DC.

No cubre: la representación gráfica en el lienzo (Qt) de esos símbolos.
"""

from __future__ import annotations

from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import dibujo as B
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.circuits.solver import resolver_dc
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines, par=None):
    return Component(ref, tipo, q(valor) if valor else None, pines, par or {})


def mixto():
    c = Circuit("mixto")
    c.add(comp("V1", "V", "1 V", {"+": "a", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(comp("L1", "L", "1 H", {"1": "b", "2": "0"}))
    c.add(comp("C1", "C", "1 uF", {"1": "a", "2": "m"}))
    c.add(comp("R5", "R", "1 kohm", {"1": "m", "2": "0"}))
    c.add(comp("H1", "H", "500 ohm", {"+": "d", "-": "0"}, {"control_ref": "L1"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "d", "2": "0"}))
    c.add(comp("F1", "F", "10", {"+": "0", "-": "e"}, {"control_ref": "C1"}))
    c.add(comp("R3", "R", "100 ohm", {"1": "e", "2": "0"}))
    c.add(comp("E1", "E", "2", {"+": "g", "-": "0"}, {"cp": "d", "cn": "0"}))
    c.add(comp("R4", "R", "1 kohm", {"1": "g", "2": "0"}))
    c.add(comp("G1", "G", "0.01 S", {"+": "h", "-": "0"}, {"cp": "e", "cn": "0"}))
    c.add(comp("R6", "R", "100 ohm", {"1": "h", "2": "0"}))
    c.add(comp("T1", "T", "2", {"1": "h", "2": "0", "3": "k", "4": "0"}))
    c.add(comp("R7", "R", "1 kohm", {"1": "k", "2": "0"}))
    c.add(comp("R8", "R", "1 kohm", {"1": "g", "2": "n"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "o"}))
    c.add(comp("R9", "R", "2 kohm", {"1": "n", "2": "o"}))
    return c


COND = {"L1": "2 mA", "C1": "1 V"}


def test_dibujo_numerico_con_dependientes_coincide_con_laplace():
    c = mixto()
    t = B.a_laplace(c, "8", COND)
    assert t.aplicable, t.motivo_no
    por = {s.ref: s for s in t.sustituciones}
    assert set(por) == {"V1", "L1", "C1"}           # las dependientes no cambian
    assert "amperímetro" in por["L1"].despues and "amperímetro" in por["C1"].despues
    v = resolver_dc(t.circuito).solucion.tensiones
    iniciales = {"L1": Fraction(2, 1000), "C1": Fraction(1)}
    for nudo in ("d", "e", "g", "h", "k", "o"):
        vs = LC.tension_en_s(c, nudo, iniciales)
        assert LC._coincide(vs.evalua(Fraction(8)), Fraction(v[nudo])), nudo


def test_dibujo_simbolico_con_dependientes_se_certifica():
    t = B.a_laplace_simbolico(mixto(), COND)
    assert t.aplicable, t.motivo_no
    assert "4 punto(s)" in t.datos["comprobacion"]
    etiq = t.datos["etiquetas"]
    assert etiq["E1"] == "E1" and etiq["T1"] == "T1" and etiq["O1"] == "ideal"
    por = {c.ref: c for c in t.circuito.components}
    assert por["E1"].parameters["cp"] == "d"
    # H y F miden la corriente de L1 y C1 con un amperímetro de 0 V en serie
    amp = {por["H1"].parameters["control_ref"], por["F1"].parameters["control_ref"]}
    assert all(por[a].type == "V" and etiq[a] == "0" for a in amp)
    origen = {e["ref"]: e["origen"] for e in t.datos["grafo"]["elementos"]}
    assert {origen[a] for a in amp} == {"L1", "C1"}


def test_los_pasos_del_simbolico_con_dependientes():
    pasos = B.pasos(mixto(), "laplace_simbolico", condiciones=COND)
    assert pasos[-1].indice >= 3


def test_el_diodo_sigue_fuera_del_dibujo():
    c = mixto()
    c.add(Component("D1", "D", None, {"A": "k", "K": "0"}))
    assert not B.a_laplace(c, "8").aplicable
    t = B.a_laplace_simbolico(c)
    assert not t.aplicable and "D" in t.motivo_no

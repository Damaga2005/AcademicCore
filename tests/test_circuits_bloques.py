# SPDX-License-Identifier: MIT
"""CI-4 A1 ola 1: bloques (jerarquía §7.7) — modelo, formato y aplanado.

Un bloque es una hoja con interfaz de pines vista como símbolo. Aquí se fija
el tipo `X` (pines por instancia), la `SubSheet`, el formato `circuits/1` con
`bloques`, el aviso ante hoja desconocida/ciclo/profundidad y el `.subckt`;
todo sin UI (la ola de edición llega después). La mitad son casos malos.
"""

from __future__ import annotations

import pytest

from academic_core.domain.engineering.circuit import (
    BLOCK, Circuit, CircuitError, Component, block_interface, pin_order,
)
from academic_core.domain.engineering.circuits import editor as E
from academic_core.domain.engineering.circuits.bloques import (
    SubSheet, aplanar, subckt_text,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.schematic import (
    EsquemaEntry, SchematicDoc,
)
from academic_core.domain.engineering.units import parse_quantity as q


def comp(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def instancia(ref, nombre, interfaz, nodos, md=None):
    """Una instancia de bloque: ``interfaz`` es [(pin, lado)] y ``nodos`` las redes."""
    return Component(ref, BLOCK, None,
                     {p: n for (p, _), n in zip(interfaz, nodos)},
                     {"sheet": nombre,
                      "pins": [[p, lado] for p, lado in interfaz]},
                     md or {})


IFACE = [("in", "l"), ("gnd", "l"), ("out", "r")]


def hoja_div() -> SubSheet:
    """Tres resistencias en serie: in → mid (interna) → out, con retorno `gnd`."""
    c = Circuit("div")
    c.add(comp("R1", "R", "1 kohm", {"1": "in", "2": "mid"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "mid", "2": "out"}))
    c.add(comp("R3", "R", "1 kohm", {"1": "out", "2": "gnd"}))
    return SubSheet("div", tuple(IFACE), c)


def raiz_con_un_divisor() -> Circuit:
    c = Circuit("raiz")
    c.add(comp("V1", "V", "9 V", {"+": "n1", "-": "0"}))
    c.add(instancia("X1", "div", IFACE, ["n1", "0", "n2"]))
    c.add(comp("R9", "R", "2 kohm", {"1": "n2", "2": "0"}))
    return c


# ---------------------------------------------------------------------------
# El tipo X: pines por instancia
# ---------------------------------------------------------------------------
def test_un_bloque_declara_sus_pines_y_su_hoja():
    x = instancia("X1", "div", IFACE, ["n1", "0", "n2"])
    assert block_interface(x) == IFACE
    assert pin_order(x) == ("in", "gnd", "out")
    assert x.pins == {"in": "n1", "gnd": "0", "out": "n2"}
    c = Circuit("c")
    c.add(x)
    assert "X1 in=n1 gnd=0 out=n2 div" in c.to_netlist()


def test_un_bloque_sin_hoja_se_rechaza():
    with pytest.raises(CircuitError, match="sin hoja"):
        Component("X1", BLOCK, None, {"p": "n1"}, {"pins": [["p", "l"]]})


def test_un_bloque_sin_pines_se_rechaza():
    with pytest.raises(CircuitError, match="al menos un pin"):
        Component("X1", BLOCK, None, {}, {"sheet": "div"})


def test_un_bloque_no_lleva_valor():
    with pytest.raises(CircuitError, match="no lleva valor"):
        Component("X1", BLOCK, q("1 kohm"), {"p": "n1"},
                  {"sheet": "div", "pins": [["p", "l"]]})


def test_una_interfaz_mal_formada_se_rechaza():
    with pytest.raises(CircuitError, match="inválido"):
        Component("X1", BLOCK, None, {"p": "n1"},
                  {"sheet": "div", "pins": [["p", "x"]]})


def test_la_interfaz_no_puede_contradecir_a_los_pines():
    with pytest.raises(CircuitError, match="no casa"):
        Component("X1", BLOCK, None, {"p": "n1"},
                  {"sheet": "div", "pins": [["otro", "l"]]})


def test_la_ida_y_vuelta_del_netlist_y_el_storage():
    c = Circuit("c")
    c.add(instancia("X1", "div", IFACE, ["n1", "0", "n2"]))
    otro = Circuit.from_netlist(c.to_netlist())
    x = otro.components[0]
    assert x.type.upper() == BLOCK and x.pins == {"in": "n1", "gnd": "0", "out": "n2"}
    assert x.parameters["sheet"] == "div"
    # el netlist no lleva los lados; se derivan de forma determinista
    assert block_interface(x) == [("gnd", "l"), ("in", "l"), ("out", "r")]
    # el storage sí es fiel a la interfaz declarada
    fiel = Circuit.from_storage(c.to_storage())
    assert block_interface(fiel.components[0]) == IFACE
    assert fiel.to_storage() == c.to_storage()


def test_un_pin_de_bloque_sin_name_net_se_rechaza():
    texto = "* c [engcircuit/6.0]\nX1 n1 n2 div\n.end\n"
    with pytest.raises(CircuitError, match="name=net"):
        Circuit.from_netlist(texto)


# ---------------------------------------------------------------------------
# SubSheet y .subckt
# ---------------------------------------------------------------------------
def test_la_subhoja_valida_su_interfaz():
    c = Circuit("d")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    with pytest.raises(EntradaInvalida, match="nombre de bloque inválido"):
        SubSheet("1malo", (("a", "l"),), c)
    with pytest.raises(EntradaInvalida, match="pines repetidos"):
        SubSheet("d", (("a", "l"), ("a", "r")), c)
    with pytest.raises(EntradaInvalida, match="lado"):
        SubSheet("d", (("a", "arriba"),), c)
    with pytest.raises(EntradaInvalida, match="necesita pines"):
        SubSheet("d", (), c)


def test_un_pin_puede_quedar_desconectado_dentro_de_la_hoja():
    # Un pin es un puerto: sigue siendo válido aunque nada cuelgue de su red
    # (pasa al borrar la última pieza de esa red al editar la hoja).
    c = Circuit("d")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    hoja = SubSheet("d", (("a", "l"), ("suelto", "r")), c)
    assert hoja.interfaz == ("a", "suelto")


def test_el_subckt_lleva_interfaz_y_cuerpo():
    texto = subckt_text(hoja_div())
    lineas = texto.splitlines()
    assert lineas[0] == ".subckt div in gnd out"
    assert lineas[-1] == ".ends div"
    assert "R1 in mid 1kohm" in lineas
    assert not any(ln.startswith("* ") for ln in lineas)   # sin cabecera
    assert ".end" not in [ln.strip() for ln in lineas]


# ---------------------------------------------------------------------------
# Aplanar
# ---------------------------------------------------------------------------
def test_aplanar_sustituye_el_bloque_y_prefija_lo_interno():
    plano = aplanar(raiz_con_un_divisor(), {"div": hoja_div()})
    por_ref = {c.ref: c for c in plano.components}
    assert sorted(por_ref) == ["R1", "R2", "R3", "R9", "V1"]
    assert all(c.type.upper() != BLOCK for c in plano.components)
    assert por_ref["R1"].pins == {"1": "n1", "2": "X1_mid"}       # in→n1; mid interna: prefijada
    assert por_ref["R2"].pins == {"1": "X1_mid", "2": "n2"}       # out→n2
    assert por_ref["R3"].pins == {"1": "n2", "2": "0"}            # gnd→0 (puerto)
    assert por_ref["V1"].pins == {"+": "n1", "-": "0"}            # arriba, intacto
    assert plano.validate() == []


def test_dos_instancias_de_la_misma_hoja_no_chocan():
    raiz = Circuit("raiz")
    raiz.add(instancia("X1", "div", IFACE, ["a", "0", "b"]))
    raiz.add(instancia("X2", "div", IFACE, ["c", "0", "d"]))
    plano = aplanar(raiz, {"div": hoja_div()})
    assert sorted(c.ref for c in plano.components) == ["R1", "R2", "R3", "R4", "R5", "R6"]
    redes = {n for c in plano.components for n in c.pins.values()}
    assert {"X1_mid", "X2_mid", "a", "b", "c", "d"} <= redes


def test_aplanar_conserva_valores_y_parametros():
    inner = Circuit("f")
    inner.add(comp("L1", "L", "1 mH", {"1": "p", "2": "r"}, params={"foo": "bar"}))
    hoja = SubSheet("f", (("p", "l"), ("r", "r")), inner)
    top = Circuit("t")
    top.add(instancia("X1", "f", [("p", "l"), ("r", "r")], ["n", "m"]))
    l1 = aplanar(top, {"f": hoja}).components[0]
    assert l1.value.compact() == "1mH"
    assert l1.parameters.get("foo") == "bar"


def test_aplanar_anida_y_avisa_al_pasarse_de_profundidad():
    inner = Circuit("inner")
    inner.add(comp("R1", "R", "1 kohm", {"1": "p", "2": "r"}))
    mid = Circuit("mid")
    mid.add(instancia("X1", "inner", [("p", "l"), ("r", "r")], ["a", "b"]))
    top = Circuit("top")
    top.add(instancia("X1", "mid", [("a", "l"), ("b", "r")], ["n", "m"]))
    bib = {"inner": SubSheet("inner", (("p", "l"), ("r", "r")), inner),
           "mid": SubSheet("mid", (("a", "l"), ("b", "r")), mid)}
    with pytest.raises(EntradaInvalida, match="profundidad"):
        aplanar(top, bib, limite=1)
    plano = aplanar(top, bib, limite=2)          # dos niveles: cabe
    assert [c.ref for c in plano.components] == ["R1"]
    assert plano.components[0].pins == {"1": "n", "2": "m"}
    with pytest.raises(EntradaInvalida, match="positivo"):
        aplanar(top, bib, limite=0)


def test_aplanar_rechaza_ciclo_y_hoja_desconocida():
    a = Circuit("a")
    a.add(instancia("X1", "b", [("p", "l")], ["p"]))
    b = Circuit("b")
    b.add(instancia("X1", "a", [("p", "l")], ["p"]))
    bib = {"a": SubSheet("a", (("p", "l"),), a), "b": SubSheet("b", (("p", "l"),), b)}
    with pytest.raises(EntradaInvalida, match="ciclo"):
        aplanar(a, bib)
    suelto = Circuit("s")
    suelto.add(instancia("X1", "nope", [("p", "l")], ["n"]))
    with pytest.raises(EntradaInvalida, match="no está en la biblioteca"):
        aplanar(suelto, {})
    # la instancia y la hoja deben compartir interfaz
    otro = Circuit("o")
    otro.add(instancia("X1", "div", [("in", "l")], ["n"]))
    with pytest.raises(EntradaInvalida, match="no casa"):
        aplanar(otro, {"div": hoja_div()})


# ---------------------------------------------------------------------------
# Formato circuits/1
# ---------------------------------------------------------------------------
def doc_con_bloque() -> SchematicDoc:
    doc = SchematicDoc(titulo="raiz", bloques=[hoja_div().entrada()])
    doc.componentes.append(EsquemaEntry(
        id="V1", tipo="V", nodos=["n1", "0"], valor="9", unidad="V"))
    doc.componentes.append(EsquemaEntry(
        id="X1", tipo="X", nodos=["n1", "0", "n2"], pines=[list(p) for p in IFACE],
        pos=[4, 4], params={"sheet": "div"}))
    return doc


def test_el_esquema_con_bloques_va_y_vuelve():
    doc = doc_con_bloque()
    assert doc.valida() == []
    texto = doc.to_json()
    assert '"bloques"' in texto and '"pines"' in texto
    vuelta = SchematicDoc.from_json(texto)
    assert vuelta.bloques == doc.bloques
    assert vuelta.componentes[1].pines == [["in", "l"], ["gnd", "l"], ["out", "r"]]
    assert vuelta.digest_funcional() == doc.digest_funcional()
    assert vuelta.digest_dibujo() == doc.digest_dibujo()
    plano = aplanar(vuelta.to_circuit(con_layout=True), vuelta.biblioteca())
    assert sorted(c.ref for c in plano.components) == ["R1", "R2", "R3", "V1"]


def test_un_esquema_plano_no_lleva_bloques_ni_pines():
    doc = SchematicDoc(componentes=[EsquemaEntry(
        id="R1", tipo="R", nodos=["a", "b"], valor="1", unidad="kohm")])
    texto = doc.to_json()
    assert '"bloques"' not in texto and '"pines"' not in texto
    vuelta = SchematicDoc.from_json(texto)
    assert vuelta.bloques == []
    assert vuelta.componentes[0].pines == []


def test_la_interfaz_y_las_hojas_cambian_el_digest_funcional():
    base = doc_con_bloque()
    otra_interfaz = doc_con_bloque()
    otra_interfaz.componentes[1].pines = [["in", "l"], ["mid", "r"], ["gnd", "l"]]
    assert base.digest_funcional() != otra_interfaz.digest_funcional()
    con_otra = doc_con_bloque()
    hoja = Circuit("div2")
    hoja.add(comp("R1", "R", "2 kohm", {"1": "in", "2": "mid"}))
    con_otra.bloques = [SubSheet("div2", (("in", "l"), ("mid", "r")), hoja).entrada()]
    assert base.digest_funcional() != con_otra.digest_funcional()


def test_el_digest_de_un_esquema_plano_sigue_siendo_el_de_siempre():
    # Regresión: A1 no debe tocar el digest de un esquema sin bloques.
    doc = SchematicDoc(titulo="t", componentes=[EsquemaEntry(
        id="R1", tipo="R", nodos=["a", "0"], valor="1", unidad="kohm")])
    assert doc.digest_funcional() == DIGEST_PLANO


def test_valida_y_to_circuit_rechazan_bloques_mal_formados():
    sin_interfaz = SchematicDoc(componentes=[EsquemaEntry(
        id="X1", tipo="X", nodos=["a"], params={"sheet": "div"})])
    assert any("interfaz" in f for f in sin_interfaz.valida())
    sin_hoja = SchematicDoc(componentes=[EsquemaEntry(
        id="X1", tipo="X", nodos=["a"], pines=[["p", "l"]])])
    assert any("sin hoja" in f for f in sin_hoja.valida())
    with pytest.raises(EntradaInvalida, match="sin hoja"):
        sin_hoja.to_circuit()
    descuadrado = SchematicDoc(componentes=[EsquemaEntry(
        id="X1", tipo="X", nodos=["a"], pines=[["p", "l"], ["q", "r"]],
        params={"sheet": "div"})])
    assert any("nudos" in f for f in descuadrado.valida())


def test_un_bloque_con_nombre_de_hoja_repetido_se_rechaza():
    doc = doc_con_bloque()
    doc.bloques = [doc.bloques[0], doc.bloques[0]]
    assert any("repetido" in f for f in doc.valida())


def test_from_circuit_conserva_la_interfaz_la_posicion_y_la_hoja():
    circuito = raiz_con_un_divisor()
    doc = SchematicDoc.from_circuit(circuito, titulo="raiz")
    e = next(c for c in doc.componentes if c.id == "X1")
    assert e.tipo == "X" and e.pines == [list(p) for p in IFACE]
    assert e.nodos == ["n1", "0", "n2"]
    assert e.params == {"sheet": "div"}
    x = next(c for c in circuito.components if c.ref == "X1")
    assert (x.metadata or {}).get("x") is None       # sin layout: auto-coloca
    con_pos = SchematicDoc.from_circuit(
        circuito, titulo="raiz",
        pos={"X1": [8, 4]}, rot={"X1": 90}, mirror={"X1": "h"})
    e2 = next(c for c in con_pos.componentes if c.id == "X1")
    assert e2.pos == [8, 4] and e2.rot == 90 and e2.mirror == "h"


# ---------------------------------------------------------------------------
# Aplicación: colocar un bloque y sus pines
# ---------------------------------------------------------------------------
def test_place_block_da_redes_frescas_y_coloca_los_pines():
    from academic_core.application import schematic as S
    c = Circuit("t")
    c.add(comp("R9", "R", "1 kohm", {"1": "n1", "2": "0"}))
    c = S.place_block(c, hoja_div(), 10, 20)
    x = next(x for x in c.components if x.ref == "X1")
    assert x.type.upper() == BLOCK
    assert set(x.pins) == {"in", "gnd", "out"}
    assert sorted(x.pins.values()) == ["n2", "n3", "n4"]      # n1 ocupada
    assert x.parameters["sheet"] == "div"
    assert x.metadata == {"x": 10, "y": 20, "rot": 0}
    pos = S.pin_positions(x, (10, 20, 0))
    assert pos == {"in": (7, 19), "gnd": (7, 21), "out": (13, 20)}


def test_los_pines_de_un_bloque_giran_y_se_reflejan():
    from academic_core.application import schematic as S
    x = instancia("X1", "div", IFACE, ["n1", "0", "n2"],
                  md={"x": 0, "y": 0, "rot": 90})
    pos = S.pin_positions(x, (0, 0, 90))
    assert pos["in"] == (1, -3) and pos["out"] == (0, 3)
    espejo = instancia("X2", "div", IFACE, ["a", "0", "b"],
                       md={"x": 0, "y": 0, "rot": 0, "mirror": "h"})
    pos2 = S.pin_positions(espejo, (0, 0, 0))
    assert pos2["in"] == (3, -1) and pos2["out"] == (-3, 0)


def test_copiar_pegar_un_bloque_conserva_la_interfaz():
    origen = Circuit("o")
    origen.add(instancia("X1", "div", IFACE, ["n1", "0", "n2"],
                         md={"x": 4, "y": 4, "rot": 0}))
    texto = E.copia(origen, E.Seleccion(frozenset({"X1"})))
    pegado = E.pega(Circuit("destino"), texto)
    x = pegado.components[0]
    assert x.ref == "X1" and x.type.upper() == BLOCK
    assert block_interface(x) == IFACE
    assert x.parameters["sheet"] == "div"
    assert x.metadata == {"x": 12, "y": 12, "rot": 0}    # (4,4) + el desplazamiento de pegar


#: Digest de un esquema plano mínimo; A1 no debe cambiarlo.
DIGEST_PLANO = "sha256:8d476b099e5925a3"

# SPDX-License-Identifier: MIT
"""CI-4 §7.2 «Parámetros»: `.param` globales, por hoja y por instancia en el editor.

Qué se prueba:

* el valor por expresión (`{Rf/Ri}`) se evalúa exacto y se recalcula al
  cambiar un parámetro; se guarda (almacenamiento y `circuits/1`) y vuelve;
* falla cerrado: nombre sin definir, ciclo, nombre reservado o repetido y
  borrar un parámetro en uso se rechazan con su motivo y el circuito no cambia;
* jerarquía: dos instancias de la misma hoja con parámetros distintos se
  aplanan a valores distintos, contrastados con la fórmula cerrada del
  divisor calculada aparte con `Fraction` (no con el código que se prueba);
* el editor: `set_value` con `{…}`, deshacer, copiar/pegar con sus `.param`;
* SPICE: `.param`, `{expr}` y `params:` se exportan y se vuelven a importar.

El contraste con ngspice está en `test_circuits_ci4_parametros_ngspice.py`.
Qué **no** se prueba: expresiones en los parámetros de modelo de los
semiconductores (no se admiten: solo el valor de R, C, L, fuentes, E/G/H/F y T).
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.application import schematic as S
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import bloques as B
from academic_core.domain.circuits.circuits import editor as E
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.schematic import SchematicDoc
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _v(r):
    """Tensiones de nudo del motor en voltios (`Decimal`), por nombre."""
    return {nv.node: nv.voltage.to_base() for nv in r.node_voltages}


def _div():
    c = Circuit("div")
    c.add(Component("V1", "V", q("12 V"), {"+": "in", "-": "0"}, {}, {"x": 0, "y": 0}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "out"}, {}, {"x": 10, "y": 0}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "out", "2": "0"}, {}, {"x": 20, "y": 0}))
    return c


def _ohm(c, ref):
    comp = next(x for x in c.components if x.ref == ref)
    return comp.value.to_base()


def _param():
    c = P.fija_parametro(_div(), "Ri", "4k7")
    c = P.fija_parametro(c, "Rf", "{10*Ri}")
    return P.fija_expresion(c, "R2", "{Rf/2 + Ri}")


# ------------------------------------------------------------- evaluación ----

def test_expresion_exacta_y_recalculo():
    c = _param()
    assert _ohm(c, "R2") == Decimal("28200")          # 47000/2 + 4700
    c2 = P.fija_parametro(c, "Ri", "1k")
    assert _ohm(c2, "R2") == Decimal("6000")           # 10000/2 + 1000
    assert _ohm(c, "R2") == Decimal("28200")           # puro: el original no cambia
    assert list(c2.parametros) == ["Ri", "Rf"]         # el orden se conserva


@pytest.mark.parametrize("tipo, unidad", [("R", "ohm"), ("C", "F"), ("L", "H"), ("V", "V"),
                                          ("I", "A"), ("G", "S"), ("E", "1")])
def test_unidad_del_valor_por_tipo(tipo, unidad):
    assert P.valor_de(tipo, "2*3", {}).unit.base == unidad


def test_tipo_sin_valor_se_rechaza():
    with pytest.raises(EntradaInvalida, match="no tiene un valor"):
        P.valor_de("D", "1", {})


@pytest.mark.parametrize("nombre, expr, motivo", [
    ("Rx", "{Ry*2}", "no definido"),
    ("1R", "1", "inválido"),
    ("sqrt", "1", "reservada"),
    ("pi", "1", "reservada"),
    ("Rx", "{sin(1)}", "lista blanca"),
    ("Rx", "{1/0}", "división por cero"),
])
def test_parametro_invalido_falla_cerrado(nombre, expr, motivo):
    c = _param()
    with pytest.raises(EntradaInvalida, match=motivo):
        P.fija_parametro(c, nombre, expr)


def test_ciclo_y_repetido_se_rechazan():
    c = _param()
    with pytest.raises(EntradaInvalida, match="circular"):
        P.fija_parametro(c, "Ri", "{Rf/10}")
    with pytest.raises(EntradaInvalida, match="repetido"):
        P.entorno({"a": "1", "A": "2"})


def test_borrar_en_uso_se_rechaza_y_dice_quien():
    c = _param()
    with pytest.raises(EntradaInvalida, match=r"R2.*\.param Rf"):
        P.quita_parametro(c, "Ri")
    sin = P.quita_expresion(c, "R2")
    sin = P.quita_parametro(P.quita_parametro(sin, "Rf"), "Ri")
    assert sin.parametros == {} and _ohm(sin, "R2") == Decimal("28200")


def test_reemplaza_en_bloque_falla_entero():
    c = _param()
    with pytest.raises(EntradaInvalida, match="R2"):
        P.reemplaza_parametros(c, {"Ri": "1k"})          # Rf desaparece y R2 lo usa
    assert _ohm(P.reemplaza_parametros(c, {"Ri": "1k", "Rf": "2k"}), "R2") == Decimal("2000")


@pytest.mark.parametrize("texto, esperado", [
    ("Ri=4k7 Rf={10*Ri}", {"Ri": "4k7", "Rf": "10*Ri"}),
    (".param a=1 b='a+1'", {"a": "1", "b": "a+1"}),
    ("", {}),
])
def test_linea_param(texto, esperado):
    assert P.desde_linea(texto) == esperado
    assert P.desde_linea(P.a_linea(esperado)) == esperado


@pytest.mark.parametrize("texto", ["Ri 4k7", "a=1 a=2", "a=1 basura"])
def test_linea_param_mal_formada(texto):
    with pytest.raises(EntradaInvalida):
        P.desde_linea(texto)


def test_usos_no_confunde_sufijo_con_nombre():
    c = P.fija_parametro(_div(), "k", "2")
    c = P.fija_expresion(c, "R1", "{4k7}")             # el «k» de 4k7 no es el parámetro k
    assert P.usos(c, "k") == []
    c = P.fija_expresion(c, "R2", "{k*1000}")
    assert P.usos(c, "k") == ["R2"]


# ------------------------------------------------------------- persistencia ----

def test_almacenamiento_ida_y_vuelta_y_compatibilidad():
    c = _param()
    texto = c.to_storage()
    assert "*@param" in texto
    # el netlist legible es el de siempre, con el valor ya evaluado
    assert c.to_netlist() == _div().to_netlist().replace("R2 out 0 1kohm", "R2 out 0 28200ohm")
    vuelta = Circuit.from_storage(texto, "div")
    assert vuelta.parametros == c.parametros
    assert next(x for x in vuelta.components if x.ref == "R2").metadata["expr"] == "Rf/2 + Ri"
    # un lector que no conoce `*@param` solo ve un comentario
    assert len(Circuit.from_netlist(texto).components) == 3
    # un circuito sin parámetros se guarda byte a byte como antes
    assert "*@param" not in _div().to_storage()


def test_circuits1_ida_y_vuelta_y_digest_sin_parametros_intacto():
    plano = SchematicDoc.from_circuit(_div())
    import json
    assert "params" not in json.loads(plano.to_json())        # sin `.param`, sin clave
    assert "expr" not in plano.to_json()
    doc = SchematicDoc.from_circuit(_param())
    j = doc.to_json()
    assert '"expr": "Rf/2 + Ri"' in j and '"Ri": "4k7"' in j
    c = SchematicDoc.from_json(j).to_circuit()
    assert c.parametros == {"Ri": "4k7", "Rf": "10*Ri"} and _ohm(c, "R2") == Decimal("28200")
    # cambiar un parámetro cambia lo que se simula: cambia el digest funcional
    otro = SchematicDoc.from_circuit(P.fija_parametro(_param(), "Ri", "1k"))
    assert otro.digest_funcional() != doc.digest_funcional()


def test_circuits1_manda_la_expresion_sobre_un_valor_manipulado():
    doc = SchematicDoc.from_circuit(_param())
    r2 = next(e for e in doc.componentes if e.id == "R2")
    r2.valor = "1"                                    # valor que ya no da la expresión
    assert _ohm(doc.to_circuit(), "R2") == Decimal("28200")


def test_circuits1_param_roto_falla_al_leer():
    doc = SchematicDoc.from_circuit(_param())
    doc.parametros = {"Rf": "10*Ri"}                  # Ri desaparece
    with pytest.raises(EntradaInvalida, match="R2|Ri"):
        SchematicDoc.from_json(doc.to_json()).to_circuit()


# ------------------------------------------------------------- jerarquía ----

def _hoja_divisor():
    h = Circuit("DIVP")
    h.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
    h.add(Component("R2", "R", q("1 kohm"), {"1": "b", "2": "0"}))
    h = P.fija_parametro(h, "ra", "1k")
    h = P.fija_parametro(h, "rb", "{ra}")
    h = P.fija_expresion(h, "R1", "{ra}")
    h = P.fija_expresion(h, "R2", "{rb}")
    return B.SubSheet("DIVP", (("a", "l"), ("b", "r")), h)


def _arriba(params1, params2):
    c = Circuit("top")
    c.add(Component("V1", "V", q("9 V"), {"+": "in", "-": "0"}))
    c.add(Component("X1", "X", None, {"a": "in", "b": "m1"},
                    {"sheet": "DIVP", "pins": [["a", "l"], ["b", "r"]]}))
    c.add(Component("X2", "X", None, {"a": "in", "b": "m2"},
                    {"sheet": "DIVP", "pins": [["a", "l"], ["b", "r"]]}))
    c = P.fija_parametro(c, "g", "3k")
    hoja = _hoja_divisor()
    c = P.fija_parametros_instancia(c, "X1", params1, hoja)
    return P.fija_parametros_instancia(c, "X2", params2, hoja), {"DIVP": hoja}


def test_instancias_con_parametros_distintos():
    c, lib = _arriba({"ra": "{g}"}, {"rb": "2k"})
    plano = _v(solve_nonlinear_dc(B.aplanar(c, lib)))
    # oráculo aparte: divisor con Fraction. X1: ra = g = 3k, rb = ra = 3k; X2: ra = 1k, rb = 2k
    esperado = {"m1": Fraction(9) * 3000 / (3000 + 3000), "m2": Fraction(9) * 2000 / (1000 + 2000)}
    for n, v in esperado.items():
        assert abs(Fraction(plano[n]) - v) < Fraction(1, 10**20), n


def test_instancia_sin_parametros_usa_los_defectos():
    c, lib = _arriba({}, {})
    plano = B.aplanar(c, lib)
    assert sorted(x.value.to_base() for x in plano.components if x.type == "R") == [1000] * 4


def test_parametro_de_instancia_no_declarado():
    c, _lib = _arriba({}, {})
    with pytest.raises(EntradaInvalida, match="no declara el parámetro"):
        P.fija_parametros_instancia(c, "X1", {"rz": "1"}, _hoja_divisor())


def test_agrupar_conserva_las_expresiones():
    c = _param()
    con, hoja = B.agrupa(c, ["R1", "R2"], "DIV")
    assert hoja.circuito.parametros == c.parametros
    plano = B.aplanar(con, {"DIV": hoja})
    assert sorted(x.value.to_base() for x in plano.components if x.type == "R") == [
        Decimal("1000"), Decimal("28200")]


# ------------------------------------------------------------- editor ----

def test_set_value_con_expresion_y_vuelta_a_numero():
    c = P.fija_parametro(_div(), "Rg", "2k2")
    c = S.set_value(c, "R1", "{2*Rg}")
    assert _ohm(c, "R1") == Decimal("4400")
    c = S.set_value(c, "R1", "3 kohm")
    r1 = next(x for x in c.components if x.ref == "R1")
    assert "expr" not in r1.metadata and r1.value.to_base() == 3000


def test_historial_deshace_un_cambio_de_parametro():
    h = E.Historial(_param())
    h.aplica(P.fija_parametro, "Ri", "1k")
    assert _ohm(h.actual, "R2") == Decimal("6000")
    assert h.deshacer() and _ohm(h.actual, "R2") == Decimal("28200")
    assert h.actual.parametros["Ri"] == "4k7"


def test_operaciones_del_editor_conservan_los_parametros():
    c = _param()
    assert E.mueve(c, E.Seleccion().mas(c, "R1"), 1, 1).parametros == c.parametros
    assert E.suprime(c, E.Seleccion().mas(c, "R1")).parametros == c.parametros
    assert S.move(c, "R1", 3, 3).parametros == c.parametros


def test_copiar_pegar_lleva_sus_parametros():
    origen = _param()
    texto = E.copia(origen, E.Seleccion().mas(origen, "R2"))
    destino = E.pega(_div(), texto)
    assert destino.parametros == origen.parametros
    nuevo = [x for x in destino.components if x.metadata.get("expr")]
    assert len(nuevo) == 1 and nuevo[0].value.to_base() == Decimal("28200")
    # si el destino ya tiene el nombre, manda el del destino (un nombre, un valor)
    destino2 = E.pega(P.fija_parametro(_div(), "Ri", "1k"), texto)
    nuevo2 = [x for x in destino2.components if x.metadata.get("expr")]
    assert destino2.parametros["Ri"] == "1k" and nuevo2[0].value.to_base() == Decimal("6000")


# ------------------------------------------------------------- SPICE ----

def test_spice_exporta_param_y_expresiones():
    texto = SP.genera_spice(_param())
    assert ".param Ri={4700}" in texto            # ngspice no lee `4k7` entre llaves
    assert ".param Rf={10*Ri}" in texto
    assert "R2 out 0 {Rf/2+Ri}" in texto


def test_spice_fuente_de_corriente_respeta_el_signo():
    c = P.fija_parametro(_div(), "i0", "2m")
    c.add(Component("I1", "I", q("1 A"), {"+": "out", "-": "0"}))
    c = P.fija_expresion(c, "I1", "{i0}")
    assert "I1 out 0 DC {-(i0)}" in SP.genera_spice(c)
    # importar y reexportar no acumula signos: -(-(x)) se escribe x
    vuelta, _ = SP.parse_spice("t\n" + SP.genera_spice(c))
    assert "I1 out 0 DC {-(i0)}" in SP.genera_spice(vuelta)
    i1 = next(x for x in vuelta.components if x.ref == "I1")
    assert i1.value.to_base() == next(x for x in c.components if x.ref == "I1").value.to_base()


def test_spice_importa_param_y_expresiones():
    c, inf = SP.parse_spice("t\n.param ri=4k7 rf={10*ri}\nV1 in 0 DC 1\n"
                            "R1 in out {ri}\nR2 out 0 {rf}\n.end\n")
    assert c.parametros == {"ri": "4k7", "rf": "10*ri"}
    r2 = next(x for x in c.components if x.ref == "R2")
    assert r2.metadata["expr"] == "rf" and r2.value.to_base() == 47000
    # el editor puede cambiar el parámetro y R2 lo sigue
    assert _ohm(P.fija_parametro(c, "ri", "1k"), "R2") == Decimal("10000")


def test_spice_param_sin_resolver_no_viaja():
    c, inf = SP.parse_spice("t\n.param a={b*2}\nV1 in 0 DC 1\nR1 in 0 1k\n.end\n")
    assert c.parametros == {} and any(".param a" in s for s, _ in inf.ignoradas)


def test_spice_jerarquico_con_params():
    c, lib = _arriba({"ra": "{g}"}, {"rb": "2k"})
    texto, _avisos = SP.genera_spice_jerarquico(c, lib)
    assert ".param g={3000}" in texto
    assert ".subckt DIVP a b params: ra={1000} rb={ra}" in texto
    assert "X1 in m1 DIVP params: ra={g}" in texto
    assert "X2 in m2 DIVP params: rb={2000}" in texto
    assert "R1 a b {ra}" in texto

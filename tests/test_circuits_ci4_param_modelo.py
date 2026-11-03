# SPDX-License-Identifier: MIT
"""CI-4 §7.2: `.param` en los parámetros de modelo (D, Q, M, J) y `params:` al importar SPICE.

Oráculos independientes del código que se prueba:

* Shockley en `float` (`I = Is·(e^{V/(n·Vt)} − 1)`) para el punto de trabajo
  de un diodo cuyo `Is` viene de una expresión;
* `spice_modelos.aplica` (la correspondencia SPICE → motor ya certificada)
  evaluada con el entorno **nuevo** para la reevaluación de una tarjeta
  `.MODEL` con `{expr}` al cambiar un `.param`;
* para `params:`, el valor que da la aritmética de la prueba (2k·g = 6 kΩ…),
  no el evaluador. El contraste con ngspice está en `…_param_modelo_ngspice.py`.

Qué **no** cubre: `.param` dentro de `.subckt` en la exportación jerárquica
de parámetros de modelo (se exporta solo plano), ni LTspice/PSpice.
"""

from __future__ import annotations

import math
from decimal import Decimal

import pytest

from academic_core.application import schematic as S
from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import parametros as P
from academic_core.domain.circuits.circuits import spice as SP
from academic_core.domain.circuits.circuits import spice_modelos as SM
from academic_core.domain.circuits.circuits.biblioteca_componentes import (
    SERIE_AULA,
    componente_de,
)
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.schematic import SchematicDoc
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _v(r):
    return {nv.node: nv.voltage.to_base() for nv in r.node_voltages}


def _diodo(param="1e-14"):
    c = Circuit("d")
    c.parametros = {"is0": param}
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    c.add(componente_de(SERIE_AULA.item("aula.D"), "D1", {"A": "a", "K": "0"}))
    return c


def _shockley_v(is_, n=1.0, vt=0.02585, vs=5.0, r=1000.0):
    """V del diodo por bisección en float (oráculo aparte del Newton exacto)."""
    lo, hi = 0.0, vs
    for _ in range(200):
        m = (lo + hi) / 2
        if is_ * (math.exp(m / (n * vt)) - 1) > (vs - m) / r:
            hi = m
        else:
            lo = m
    return lo


# ------------------------------------------------------------ editor (P.*) ----

def test_expresion_en_is_y_reevaluacion_contra_shockley():
    c = P.fija_expresion_modelo(_diodo(), "D1", "Is", "{is0*10}")
    d = next(x for x in c.components if x.ref == "D1")
    assert d.parameters["Is"].to_base() == Decimal("1E-13")
    assert d.metadata["expr_params"] == {"Is": "is0*10"}
    c2 = P.fija_parametro(c, "is0", "1e-12")
    d2 = next(x for x in c2.components if x.ref == "D1")
    assert d2.parameters["Is"].to_base() == Decimal("1E-11")
    vt = float(d2.parameters["Vt"].to_base())
    va = float(_v(solve_nonlinear_dc(c2))["a"])
    assert va == pytest.approx(_shockley_v(1e-11, vt=vt), abs=1e-9)
    # y el de antes, con su Is propio: el punto de trabajo cambia con el .param
    va1 = float(_v(solve_nonlinear_dc(c))["a"])
    assert va1 == pytest.approx(_shockley_v(1e-13, vt=vt), abs=1e-9) and va1 > va


@pytest.mark.parametrize("clave, expr, motivo", [
    ("Is", "{-is0}", "> 0"),
    ("Is", "{0*is0}", "> 0"),
    ("Is", "{nadie}", "nadie"),
    ("Is", "{is0*}", "."),
    ("Bf", "{100}", "no es un parámetro del motor"),
])
def test_expresion_de_modelo_mala_falla_cerrado(clave, expr, motivo):
    c = _diodo()
    with pytest.raises(EntradaInvalida, match=motivo):
        P.fija_expresion_modelo(c, "D1", clave, expr)
    assert "expr_params" not in next(x for x in c.components if x.ref == "D1").metadata


def test_cambio_de_param_que_rompe_el_modelo_se_rechaza_entero():
    c = P.fija_expresion_modelo(_diodo(), "D1", "Is", "{is0}")
    with pytest.raises(EntradaInvalida, match="D1: Is"):
        P.fija_parametro(c, "is0", "-1")
    with pytest.raises(EntradaInvalida, match="lo usa D1"):
        P.quita_parametro(c, "is0")
    assert P.usos(c, "is0") == ["D1"]


def test_quita_expresion_modelo_deja_el_numero():
    c = P.fija_expresion_modelo(_diodo(), "D1", "Is", "{is0*3}")
    c = P.quita_expresion_modelo(c, "D1", "Is")
    d = next(x for x in c.components if x.ref == "D1")
    assert "expr_params" not in d.metadata and d.parameters["Is"].to_base() == Decimal("3E-14")
    c = P.fija_parametro(c, "is0", "1")            # ya no depende: no cambia
    assert next(x for x in c.components if x.ref == "D1").parameters["Is"].to_base() == Decimal("3E-14")


def test_pieza_de_model_importado_no_se_edita_por_expresion():
    c, _ = SP.parse_spice("t\nV1 a 0 DC 1\nD1 a 0 DX\n.model DX D(IS=1n)\n.end\n")
    with pytest.raises(EntradaInvalida, match="importado"):
        P.fija_expresion_modelo(c, "D1", "Is", "{1e-12}")


def test_set_model_parameters_de_la_aplicacion():
    c = _diodo()
    d = next(x for x in c.components if x.ref == "D1")
    nuevos = dict(d.parameters)
    c2 = S.set_model_parameters(c, "D1", nuevos, {"Is": "is0*2", "n": "1+is0*0"})
    d2 = next(x for x in c2.components if x.ref == "D1")
    assert d2.parameters["Is"].to_base() == Decimal("2E-14") and d2.parameters["n"].to_base() == 1
    c3 = S.set_model_parameters(c2, "D1", dict(d2.parameters), {"n": "2"})
    d3 = next(x for x in c3.components if x.ref == "D1")
    assert d3.metadata["expr_params"] == {"n": "2"} and d3.parameters["Is"].to_base() == Decimal("2E-14")
    with pytest.raises(EntradaInvalida):
        S.set_model_parameters(c, "D1", nuevos, {"Is": "-1"})


def test_esquema_guarda_las_expresiones_de_modelo():
    c = P.fija_expresion_modelo(_diodo(), "D1", "Is", "{is0*10}")
    doc = SchematicDoc.from_circuit(c, "t")
    vuelta = SchematicDoc.from_json(doc.to_json())
    assert next(e for e in vuelta.componentes if e.id == "D1").expr_params == {"Is": "is0*10"}
    c2 = vuelta.to_circuit()
    assert next(x for x in c2.components if x.ref == "D1").parameters["Is"].to_base() == Decimal("1E-13")
    # la expresión sigue viva tras abrir el documento: un .param nuevo la recalcula
    assert next(x for x in c2.components if x.ref == "D1").metadata["expr_params"] == {"Is": "is0*10"}
    c3 = P.fija_parametro(c2, "is0", "2e-14")
    assert next(x for x in c3.components if x.ref == "D1").parameters["Is"].to_base() == Decimal("2E-13")
    # sin expresión el JSON no cambia (los digests de siempre siguen valiendo)
    plano = SchematicDoc.from_circuit(_diodo(), "t")
    assert "expr_params" not in plano.to_json()
    assert plano.digest_funcional() != doc.digest_funcional()


def test_almacenamiento_lleva_las_expresiones():
    c = P.fija_expresion_modelo(_diodo(), "D1", "Is", "{is0*10}")
    vuelta = P.reevalua(Circuit.from_storage(c.to_storage(), "d"))
    d = next(x for x in vuelta.components if x.ref == "D1")
    assert d.metadata["expr_params"] == {"Is": "is0*10"}
    assert d.parameters["Is"].to_base() == Decimal("1E-13")


def test_bjt_y_mos_del_editor_por_expresion():
    c = Circuit("q")
    c.parametros = {"beta": "150", "k": "2e-4"}
    c.add(componente_de(SERIE_AULA.item("aula.Q.npn"), "Q1", {"C": "c", "B": "b", "E": "0"}))
    c.add(componente_de(SERIE_AULA.item("aula.M.p"), "M1", {"D": "d", "G": "g", "S": "s", "B": "s"}))
    c = P.fija_expresion_modelo(c, "Q1", "Bf", "{beta}")
    c = P.fija_expresion_modelo(c, "M1", "Kp", "{k*2}")
    c = P.fija_expresion_modelo(c, "M1", "Vto", "{0.5+0.25}")
    m = next(x for x in c.components if x.ref == "M1")
    assert m.parameters["Kp"].to_base() == Decimal("4E-4") and m.parameters["Vto"].to_base() == Decimal("0.75")
    from academic_core.domain.circuits.mna.analysis import KP_DIM
    assert m.parameters["Kp"].unit.dimension == KP_DIM
    texto = SP.genera_spice(c)
    assert "BF={beta}" in texto and "KP={k*2}" in texto
    assert "VTO={-(0.5+0.25)}" in texto           # PMOS: el umbral de SPICE es negativo


def test_vt_por_expresion_avisa_al_exportar():
    c = P.fija_expresion_modelo(_diodo(), "D1", "Vt", "{0.03}")
    _t, avisos = SP.genera_spice_informe(c)
    assert any("Vt por expresión" in a for a in avisos)


def test_jfet_por_expresion_exporta_beta_y_vto():
    c = Circuit("j")
    c.parametros = {"id0": "0.012", "vp": "3"}
    c.add(componente_de(SERIE_AULA.item("aula.J.n"), "J1", {"D": "d", "G": "g", "S": "0"}))
    c = P.fija_expresion_modelo(c, "J1", "Idss", "{id0}")
    c = P.fija_expresion_modelo(c, "J1", "Vp", "{vp}")
    texto = SP.genera_spice(c)
    assert "BETA={(id0)/((vp)*(vp))}" in texto and "VTO={-(vp)}" in texto
    # ida y vuelta: el netlist reimportado da los mismos parámetros del motor
    c2, _ = SP.parse_spice(texto)
    j = next(x for x in c2.components if x.type == "J")
    assert j.parameters["Idss"].to_base() == Decimal("0.012")
    assert j.parameters["Vp"].to_base() == 3


# --------------------------------------------------------------- importación ----

_NET = """t
.param is0=1e-14 beta=150 k=2 ar=3 kp0=50u w=20u
V1 vcc 0 DC 5
R1 vcc c 1k
R2 vcc b 470k
Q1 c b 0 QX {ar}
D1 vcc d DX
R3 d 0 1k
M1 m g 0 0 MX W={w} L=10u
R4 vcc m 10k
V2 g 0 DC 2
.model QX NPN(IS={is0} BF={beta*k / 2} BR=1)
.model DX D(IS={ is0 * 10 }, N=1.5)
.model MX NMOS LEVEL=1 KP={kp0} VTO={0.5+0.3}
.end
"""


def _motor(c, ref):
    return next(x for x in c.components if x.ref == ref)


def test_model_con_expresiones_se_importa_y_se_sigue():
    c, inf = SP.parse_spice(_NET)
    assert not inf.ignoradas, inf.ignoradas
    assert _motor(c, "Q1").metadata["expr_params"] == {"Is": "(is0)*(ar)", "Bf": "beta*k / 2"}
    assert _motor(c, "D1").metadata["expr_params"] == {"Is": "(is0 * 10)"}
    assert set(_motor(c, "M1").metadata["expr_params"]) == {"Kp", "Vto"}
    c2 = P.reemplaza_parametros(c, {**c.parametros, "beta": "50", "ar": "1", "w": "40u",
                                    "is0": "2e-14"})
    # oráculo: la correspondencia SPICE→motor ya certificada, con el entorno nuevo
    env = P.entorno(c2.parametros)
    for ref, letra, nombre, inst in (("Q1", "Q", "QX", {"AREA": "{ar}"}), ("D1", "D", "DX", {}),
                                     ("M1", "M", "MX", {"W": "{w}", "L": "10u"})):
        modelo = {"tipo": {"Q": "NPN", "D": "D", "M": "NMOS"}[letra],
                  "params": dict(_motor(c, ref).metadata["spice_model"])}
        esperado, _s, _a = SM.aplica(letra, ref, modelo, inst, env)
        for k, v in esperado.items():
            if k in _motor(c2, ref).metadata["expr_params"]:
                assert _motor(c2, ref).parameters[k].to_base() == v.to_base(), (ref, k)
    assert _motor(c2, "Q1").parameters["Bf"].to_base() == 50
    assert _motor(c2, "M1").parameters["Kp"].to_base() == Decimal("2E-4")    # 50u·40u/10u


def test_model_con_parentesis_roto_se_ignora_con_motivo():
    _c, inf = SP.parse_spice("t\nV1 a 0 DC 1\nD1 a 0 DX\n.model DX D(IS=1n\n.end\n")
    assert any("paréntesis" in m for _l, m in inf.ignoradas)


def test_rs_por_expresion_se_avisa():
    _c, inf = SP.parse_spice("t\n.param r=2\nV1 a 0 DC 1\nD1 a 0 DX\n.model DX D(IS=1n RS={r})\n.end\n")
    assert any("RS por expresión" in a for a in inf.avisos)


def test_export_del_importado_conserva_la_tarjeta_con_llaves():
    c, _ = SP.parse_spice(_NET)
    texto = SP.genera_spice(c)
    assert ".MODEL QX NPN(IS={is0} BF={beta*k / 2} BR=1)" in texto
    # el AREA posicional con llaves sale como area={…} (ngspice 42 no lee el posicional)
    assert "Q1 c b 0 QX area={ar}" in texto and "M1 m g 0 0 MX W={w} L=10u" in texto
    assert ".param beta={150}" in texto


# ------------------------------------------------------------------ params: ----

def _valores(c):
    return sorted(x.value.to_base() for x in c.components if x.type == "R")


def test_params_defectos_y_de_instancia():
    net = ("t\n.param g=3\nV1 1 0 DC 1\nX1 1 0 RR PARAMS: RV={2k*g}\nX2 1 0 RR\n"
           "X3 1 0 RR rv = 500\n"
           ".subckt RR a b PARAMS: RV=1k\n.param doble={2*RV}\nR1 a b {doble}\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas, inf.ignoradas
    # oráculo: 2·(2000·3) = 12 000; 2·1000 = 2000; 2·500 = 1000
    assert _valores(c) == [1000, 2000, 12000]


def test_params_sin_llaves_se_evaluan_en_el_padre():
    # `RV=g` (sin llaves) no lo sustituye la pasada de `{…}`: lo evalúa el entorno del padre
    net = ("t\n.param g=3k\nV1 1 0 DC 1\nX1 1 0 RR params: RV=g\n"
           ".subckt RR a b params: RV=1k\nR1 a b {RV}\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas and _valores(c) == [3000]


def test_params_anidados_cada_instancia_su_entorno():
    net = ("t\nV1 1 0 DC 1\nX1 1 0 EXT params: a=2\n"
           ".subckt EXT p q params: a=1\nXI p q INT params: b={a*10}\n.ends\n"
           ".subckt INT p q params: b=5\nR1 p q {b*100}\n.ends\n.end\n")
    c, inf = SP.parse_spice(net)
    assert not inf.ignoradas and _valores(c) == [2000]


@pytest.mark.parametrize("instancia, motivo", [
    ("X1 1 0 RR params: otro=1", "no declara el parámetro 'otro'"),
    ("X1 1 0 RR params: RV={nadie}", "nadie"),
    ("X1 1 0 RR params: RV=1k basura", "no se entiende"),
])
def test_params_malos_fallan_cerrado(instancia, motivo):
    c, inf = SP.parse_spice(f"t\nV1 1 0 DC 1\n{instancia}\n.subckt RR a b params: RV=1k\n"
                            "R1 a b {RV}\n.ends\n.end\n")
    assert not any(x.type == "R" for x in c.components)
    assert any(motivo in m for _l, m in inf.ignoradas), inf.ignoradas


def test_params_defecto_imposible_se_rechaza():
    c, inf = SP.parse_spice("t\nV1 1 0 DC 1\nX1 1 0 RR\n.subckt RR a b params: RV={RV2} RV2={RV}\n"
                            "R1 a b {RV}\n.ends\n.end\n")
    assert not any(x.type == "R" for x in c.components) and inf.ignoradas


def test_ida_y_vuelta_jerarquica_con_params():
    from academic_core.domain.circuits.circuits import bloques as B
    hoja_c = Circuit("H")
    hoja_c.parametros = {"rv": "1k"}
    r = Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}, {}, {"expr": "rv*2"})
    hoja_c.add(r)
    hoja = B.SubSheet("H", (("a", "l"), ("b", "r")), P.reevalua(hoja_c))
    top = Circuit("top")
    top.parametros = {"g": "3"}
    top.add(Component("V1", "V", q("1 V"), {"+": "1", "-": "0"}))
    top.add(Component("X1", "X", None, {"a": "1", "b": "0"}, {"sheet": "H", "pins": [["a", "l"], ["b", "r"]],
                                                   "params": {"rv": "g*1k"}}))
    texto, _avisos = SP.genera_spice_jerarquico(top, {"H": hoja})
    c, inf = SP.parse_spice(texto)
    assert not inf.ignoradas, (texto, inf.ignoradas)
    assert _valores(c) == [6000]                   # 2·3·1000, igual que aplanar
    plano = B.aplanar(top, {"H": hoja})
    assert _valores(plano) == [6000]

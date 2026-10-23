# SPDX-License-Identifier: MIT
"""CI-3 ola 5: la **vista simbólica** del transformado (M6, §6.6.5 TR-S-1).

La ola 4 dibujaba el transformado en un `s` **real** con sus valores numéricos;
faltaba la etiqueta del **símbolo**: `s*L1`, `1/(s*C1)`, `V1/s`, con `s` como
variable. Esa vista pide el **grafo de valores simbólicos** de §6.4, que aquí se
construye (`grafo_simbolico`) **derivado del mismo** transformado que resuelve
el motor, con las mismas refs/topología, y **certificado** por un segundo camino
exacto: cada etiqueta, evaluada en un `s` real, da el valor del elemento
numérico. Lo que no entra (fuera de R/L/C/V/I) se **declara**; nunca se dibuja un
número que no es.
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import dibujo as B
from academic_core.domain.engineering.circuits import grafo_simbolico as G
from academic_core.domain.engineering.circuits import simbolico as S
from academic_core.domain.engineering.circuits.dibujo import _inicial_en_s
from academic_core.domain.engineering.circuits.laplace_circuito import (
    circuito_en_s,
)
from academic_core.domain.engineering.units import parse_quantity as q


def c_(ref, tipo, valor, pines, params=None, md=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def rc():
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def rl():
    c = Circuit("rl")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "100 ohm", {"1": "a", "2": "o"}))
    c.add(c_("L1", "L", "10 mH", {"1": "o", "2": "0"}))
    return c


def divisor():
    c = Circuit("div")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def con_diodo():
    c = Circuit("d")
    c.add(c_("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def _etiquetas(t):
    return {c.ref: c.parameters["simbolico"] for c in t.circuito.components}


# ---------------------------------------------------------------------------
# La etiqueta es el símbolo, no un número
# ---------------------------------------------------------------------------

def test_la_resistencia_se_dibuja_con_su_simbolo():
    t = B.a_laplace_simbolico(rc())
    assert t.aplicable, t.motivo_no
    assert _etiquetas(t)["R1"] == "R1"
    assert all(c.value is None for c in t.circuito.components)   # ni un número
    assert all("simbolico" in c.parameters for c in t.circuito.components)


def test_la_bobina_es_s_por_l():
    t = B.a_laplace_simbolico(rl())
    # la bobina pasa a una resistencia cuyo símbolo es s·L (la ref se renumera)
    assert "s*L1" in _etiquetas(t).values()
    assert any("s·L" in ln for ln in t.lineas())


def test_el_condensador_es_uno_entre_s_por_c():
    t = B.a_laplace_simbolico(rc())
    assert "1/(s*C1)" in _etiquetas(t).values()
    assert any("1/(s·C)" in ln for ln in t.lineas())


def test_la_fuente_dc_es_un_escalon():
    t = B.a_laplace_simbolico(rc())
    assert _etiquetas(t)["V1"] == "V1/s"
    # sin el convenio de escalón, la fuente conserva su símbolo
    t2 = B.a_laplace_simbolico(rc(), escalon=False)
    assert _etiquetas(t2)["V1"] == "V1"


# ---------------------------------------------------------------------------
# La condición inicial es una fuente SIMBÓLICA
# ---------------------------------------------------------------------------

def test_la_condicion_inicial_del_condensador_es_una_fuente_simbolica():
    t = B.a_laplace_simbolico(rc(), condiciones={"C1": "3 V"})
    etiquetas = _etiquetas(t)
    i = [c.ref for c in t.circuito.components if c.type.upper() == "I"]
    assert len(i) == 1 and etiquetas[i[0]] == "C1*v_C1(0⁻)"
    assert any("c.i. como fuente" in ln for ln in t.lineas())


def test_la_condicion_inicial_de_la_bobina_es_una_fuente_simbolica():
    t = B.a_laplace_simbolico(rl(), condiciones={"L1": "2 A"})
    etiquetas = _etiquetas(t)
    i = [c.ref for c in t.circuito.components if c.type.upper() == "I"]
    assert len(i) == 1 and etiquetas[i[0]] == "-i_L1(0⁻)/s"


def test_sin_condicion_inicial_no_hay_fuente_de_estado():
    t = B.a_laplace_simbolico(rc())
    assert not any(c.type.upper() == "I" for c in t.circuito.components)


def test_el_modo_ignora_la_condicion_de_un_elemento_que_no_existe():
    t = B.a_laplace_simbolico(rc(), condiciones={"C9": "3 V"})
    assert not any(c.type.upper() == "I" for c in t.circuito.components)


# ---------------------------------------------------------------------------
# No es una copia: es el MISMO transformado (mismas refs y topología)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("circuito, condiciones", [
    (rc(), {}),
    (rc(), {"C1": "3 V"}),
    (rl(), {"L1": "2 A"}),
    (divisor(), {}),
])
def test_el_grafo_es_la_misma_topologia_que_el_transformado_numerico(circuito,
                                                                     condiciones):
    t = B.a_laplace_simbolico(circuito, condiciones=condiciones)
    iniciales = _inicial_en_s(circuito, condiciones)
    chk = circuito_en_s(circuito, G.PUNTOS_S[2], iniciales)
    forma_num = [(c.ref, c.type.upper(), dict(c.pins)) for c in chk.components]
    forma_sim = [(c.ref, c.type.upper(), dict(c.pins))
                 for c in t.circuito.components]
    assert forma_sim == forma_num


@pytest.mark.parametrize("circuito, condiciones", [
    (rc(), {}),
    (rc(), {"C1": "3 V"}),
    (rl(), {"L1": "2 A"}),
    (divisor(), {}),
])
def test_cada_etiqueta_da_el_valor_exacto_en_un_s_real(circuito, condiciones):
    """Segundo camino: la etiqueta evalúa al valor del transformado numérico."""
    iniciales = _inicial_en_s(circuito, condiciones)
    grafo, motivo = G.construye_laplace(circuito, iniciales)
    assert grafo is not None, motivo
    for sigma in G.PUNTOS_S:
        chk = circuito_en_s(circuito, sigma, iniciales)
        por = {c.ref: c for c in chk.components}
        tabla = G._tabla_valores(circuito, iniciales, sigma)
        for e in grafo.elementos:
            dado = S.evalua(e.expr, tabla)
            esperado = Fraction(por[e.ref].value.to_base())
            assert dado == esperado, (sigma, e.ref, e.etiqueta, dado, esperado)


def test_la_comprobacion_se_declara_en_los_datos():
    t = B.a_laplace_simbolico(rc())
    assert t.datos["puntos"] == len(G.PUNTOS_S)
    assert "transformado exacto" in t.datos["comprobacion"]
    assert t.datos["grafo"]["version"] == "circuit-symbolic/1"
    assert t.datos["grafo"]["modo"] == "M6"


# ---------------------------------------------------------------------------
# El grafo: determinista, serializable, con procedencia
# ---------------------------------------------------------------------------

def test_el_grafo_es_determinista_y_serializable():
    g1, _ = G.construye_laplace(rc(), _inicial_en_s(rc(), {"C1": "3 V"}))
    g2, _ = G.construye_laplace(rc(), _inicial_en_s(rc(), {"C1": "3 V"}))
    assert g1.to_dict() == g2.to_dict()
    # cada elemento declara de qué ref viene y con qué regla
    assert [e.origen for e in g1.elementos] == ["V1", "R1", "C1", "C1"]
    assert {e.regla for e in g1.elementos} == {"TR-S-1"}


def test_el_grafo_agrupa_por_origen():
    g, _ = G.construye_laplace(rc(), _inicial_en_s(rc(), {"C1": "3 V"}))
    grupos = G.agrupa_por_origen(g)
    assert [ref for ref, _ in grupos] == ["V1", "R1", "C1"]
    assert len(dict(grupos)["C1"]) == 2          # la impedancia y la c.i.


def test_las_etiquetas_del_grafo_son_las_del_dibujo():
    t = B.a_laplace_simbolico(rc(), condiciones={"C1": "3 V"})
    assert t.datos["etiquetas"] == _etiquetas(t)


# ---------------------------------------------------------------------------
# Paso a paso y declaraciones
# ---------------------------------------------------------------------------

def test_los_pasos_terminan_en_el_certificado():
    p = B.pasos(rc(), "laplace_simbolico", condiciones={"C1": "3 V"})
    tr = B.transformacion(rc(), "laplace_simbolico", condiciones={"C1": "3 V"})
    assert [x.indice for x in p] == list(range(len(p)))
    assert p[0].sustitucion is None
    assert p[-1].circuito.to_storage() == tr.circuito.to_storage()


def test_la_sustitucion_lleva_la_regla_fina_de_la_tabla():
    p = B.pasos(rc(), "laplace_simbolico", condiciones={"C1": "3 V"})
    c1 = next(x for x in p
              if x.sustitucion is not None and x.sustitucion.ref == "C1")
    assert c1.sustitucion.regla == "TR-S-1" and c1.regla == "TR-S-1"
    assert c1.sustitucion.destinos                       # declara las refs nuevas
    assert "1/(s*C1)" in c1.sustitucion.despues


def test_el_modo_esta_en_la_tabla_con_leyenda_y_familia_m6():
    assert "laplace_simbolico" in B.MODOS and "laplace_simbolico" in B.LEYENDAS
    t = B.a_laplace_simbolico(rc())
    assert t.modo == "laplace_simbolico" and t.leyenda


def test_la_vista_simbolica_no_pide_un_s_numerico():
    # no hay `s` real: el modo se ofrece y se calcula sin él
    t = B.transformacion(rc(), "laplace_simbolico")
    assert t.aplicable
    assert B.pasos(rc(), "laplace_simbolico")[-1].indice >= 1


def test_declara_los_tipos_que_no_cubre():
    t = B.a_laplace_simbolico(con_diodo())
    assert not t.aplicable
    assert "D" in t.motivo_no and "R, L, C" in t.motivo_no


def test_declara_una_fuente_sin_valor_en_vez_de_aproximar():
    c = Circuit("sin_valor")
    c.add(Component("V1", "V", None, {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    t = B.a_laplace_simbolico(c)
    assert not t.aplicable and t.motivo_no


def test_rechaza_un_float_en_la_condicion():
    from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
    with pytest.raises(EntradaInvalida):
        B.a_laplace_simbolico(rc(), condiciones={"C1": 0.5})


# ---------------------------------------------------------------------------
# El circuito de dibujo se puede guardar y volver a leer (round-trip)
# ---------------------------------------------------------------------------

def test_el_dibujo_simbolico_va_y_vuelve_por_el_almacen():
    t = B.a_laplace_simbolico(rc(), condiciones={"C1": "3 V"})
    vuelta = Circuit.from_storage(t.circuito.to_storage())
    assert vuelta.to_storage() == t.circuito.to_storage()
    assert {c.parameters["simbolico"] for c in vuelta.components} == \
        {"V1/s", "R1", "1/(s*C1)", "C1*v_C1(0⁻)"}

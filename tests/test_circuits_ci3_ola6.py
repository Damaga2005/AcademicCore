# SPDX-License-Identifier: MIT
"""CI-3 ola 6: el **grafo transformado** completo de §6.4, para todos los modos.

La ola 5 (`grafo_simbolico`) construyó solo el grafo de **valores** que la vista
simbólica del modo M6 pedía. Aquí se construye el grafo **completo** y uniforme:
`nodos` (con los nudos **fusionados** al acortar), `elementos` (cada uno con su
**procedencia** `origin` y su `style`), `eliminados` (fantasmas), `equivalencias`
(las reglas `TR-xx` aplicadas), `pasos` (la animación §6.10) y `contexto` (banda,
`s`, `ω`, puerto, `t_switch`, punto Q, regiones, hipótesis, convenios).

Se comprueba que el grafo **se deriva** de la secuencia certificada (no recalcula
física), que **T6-10** se cumple (todo elemento tiene `origin`) y que el estado
final coincide con el del modo.
"""

from __future__ import annotations

import json
from decimal import Decimal as D

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits import dibujo as B
from academic_core.domain.engineering.circuits import grafo_transformado as G
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.units import parse_quantity as q


def c_(ref, tipo, valor, pines, params=None, md=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


# --- circuitos de prueba ---------------------------------------------------

def rc():
    c = Circuit("rc")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("C1", "C", "1 uF", {"1": "o", "2": "0"}))
    return c


def divisor():
    c = Circuit("div")
    c.add(c_("V1", "V", "12 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "o"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def acoplada():   # fuente AC → C → R: en media banda la ganancia es 1
    c = Circuit("ac")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "1 uF", {"1": "i", "2": "o"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "o", "2": "0"}))
    return c


def a_tierra():   # el condensador con su pin 1 en la tierra (funde «o» en «0»)
    c = Circuit("mb0")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 V"), "ac_phase": D(0)}))
    c.add(c_("C1", "C", "1 uF", {"1": "0", "2": "o"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "o", "2": "i"}))
    return c


def con_diodo():
    c = Circuit("d")
    c.add(c_("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(c_("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    c.add(Component("D1", "D", None, {"A": "b", "K": "0"},
                    {"Is": q("1e-14 A"), "n": q("1"), "Vt": q("25.85 mV")}))
    return c


def bjt_ac():
    c = Circuit("q")
    c.add(c_("V1", "V", "0 V", {"+": "i", "-": "0"},
             params={"ac_mag": q("1 mV"), "ac_phase": D(0)}))
    c.add(c_("V2", "V", "12 V", {"+": "vcc", "-": "0"}))
    c.add(c_("C1", "C", "10 uF", {"1": "i", "2": "b"}))
    c.add(c_("R1", "R", "220 kohm", {"1": "vcc", "2": "b"}))
    c.add(c_("R2", "R", "1 kohm", {"1": "vcc", "2": "c"}))
    c.add(Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"},
                    {"polarity": "NPN", "Is": q("1e-14 A"), "Bf": q("100"),
                     "Br": q("1"), "Nf": q("1"), "Nr": q("1"),
                     "Vt": q("25.85 mV")}))
    return c


#: los 11 modos, cada uno con un circuito y unos parámetros que valen
CASOS = (
    ("continua", rc, {}),
    ("media_banda", acoplada, {}),
    ("transitorio", rc, {"condiciones": {"C1": "5 V"}}),
    ("conmutacion", rc, {"condiciones": {"C1": "0 V"}, "tramo": "t1"}),
    ("pequena_senal", bjt_ac, {}),
    ("thevenin", divisor, {"polo_a": "o", "polo_b": "0"}),
    ("fasores", rc, {"f": "1 kHz"}),
    ("laplace", rc, {"s": "8"}),
    ("laplace_simbolico", rc, {}),
    ("dos_puertos", divisor, {"a1": "a", "b1": "0", "a2": "o", "b2": "0"}),
    ("diodo_tramos", con_diodo, {"estados": {"D1": "ON"}}),
)


def _grafo(fab, modo, kw):
    return G.construye(fab(), modo, **kw)


# ---------------------------------------------------------------------------
# Formato, familia y determinismo
# ---------------------------------------------------------------------------

def test_la_version_del_formato_es_la_de_la_spec():
    assert G.VERSION == "circuit-transform/1"
    assert G.construye(rc(), "continua").to_dict()["version"] == G.VERSION


def test_es_serializable_a_json():
    d = G.construye(rc(), "media_banda").to_dict()
    json.dumps(d, ensure_ascii=False)          # no revienta


def test_es_determinista():
    a = G.construye(divisor(), "thevenin", polo_a="o", polo_b="0").to_dict()
    b = G.construye(divisor(), "thevenin", polo_a="o", polo_b="0").to_dict()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_la_familia_viene_del_modo():
    assert G.construye(rc(), "continua").familia == "M1"
    assert G.construye(acoplada(), "media_banda").familia == "M2a"
    assert G.construye(rc(), "laplace", s="8").familia == "M6"
    assert B.familia("dos_puertos") == "M7"
    assert B.familia("inventado") == ""


@pytest.mark.parametrize("modo,fab,kw", CASOS)
def test_los_once_modos_producen_un_grafo(modo, fab, kw):
    g = _grafo(fab, modo, kw)
    assert g.modo == modo
    assert g.nodos, "todo estado final tiene nudos"
    assert g.elementos, "todo estado final tiene elementos"
    assert g.to_dict()["mode"] == modo


@pytest.mark.parametrize("modo,fab,kw", CASOS)
def test_t6_10_todo_elemento_tiene_origen(modo, fab, kw):
    g = _grafo(fab, modo, kw)
    for e in g.elementos:
        assert e.origin.source_refs, (modo, e.id)
        assert e.origin.rule_id
    for f in g.eliminados:
        assert f.source_ref
        assert f.rule_id


def test_un_modo_desconocido_se_rechaza():
    with pytest.raises(EntradaInvalida):
        G.construye(rc(), "inventado")


# ---------------------------------------------------------------------------
# Nodos y fusiones
# ---------------------------------------------------------------------------

def test_los_nudos_son_los_del_estado_final():
    g = G.construye(rc(), "laplace_simbolico")
    final = B.pasos(rc(), "laplace_simbolico")[-1].circuito
    nets = {n for c in final.components for n in c.pins.values()}
    assert {n.net for n in g.nodos} == nets


def test_los_ids_de_nodo_son_estables_y_sin_repeticion():
    g = G.construye(divisor(), "continua")
    ids = [n.id for n in g.nodos]
    assert len(ids) == len(set(ids))
    assert g.redes() == {n.net: n.id for n in g.nodos}


def test_un_cortocircuito_funde_los_dos_nudos():
    # en media banda el C es un hilo: «o» se va a «i»
    g = G.construye(acoplada(), "media_banda")
    assert g.nodo("i").merged_from == ("o",)
    assert g.nodo("o") is None                    # el nudo ya no existe


def test_la_fusion_es_transitiva_a_traves_de_los_pasos():
    # el pin 1 del C está en la tierra: «o» se funde en «0»
    g = G.construye(a_tierra(), "media_banda")
    assert g.nodo("0").merged_from == ("o",)


def test_la_tierra_que_absorbe_un_nudo_es_ground_ac():
    g = G.construye(a_tierra(), "media_banda")
    assert g.nodo("0").role == "ground_ac"


def test_el_thevenin_marca_sus_dos_puertos():
    g = G.construye(divisor(), "thevenin", polo_a="o", polo_b="0")
    assert g.nodo("o").role == "port+"
    assert g.nodo("0").role == "port-"


def test_los_pines_apuntan_a_ids_de_nodo():
    g = G.construye(acoplada(), "media_banda")
    validos = {n.id for n in g.nodos}
    for e in g.elementos:
        for pin in e.pins.values():
            assert pin in validos


# ---------------------------------------------------------------------------
# Elementos y procedencia
# ---------------------------------------------------------------------------

def test_el_elemento_intacto_conserva_su_ref_y_su_paso_cero():
    g = G.construye(rc(), "continua")
    r1 = g.elemento("R1")
    assert r1.style == "unchanged"
    assert r1.origin.source_refs == ("R1",)
    assert r1.origin.step_id == "s0"


def test_el_elemento_nuevo_apunta_a_lo_que_sustituye():
    g = G.construye(rc(), "laplace_simbolico")
    # el C1 se dibuja como una R con el símbolo 1/(s*C1)
    c1 = g.elemento("C1")
    assert c1 is None or c1.style != "new"
    nuevo = [e for e in g.elementos if e.style == "new"
             and e.origin.source_refs == ("C1",)]
    assert nuevo, "el transformado crea un elemento a partir de C1"
    assert nuevo[0].origin.rule_id == "TR-S-1"


def test_el_elemento_que_cambia_se_marca_y_lleva_su_regla():
    # en pequeña señal la fuente DC se queda como fuente de 0 V (tierra AC)
    g = G.construye(bjt_ac(), "pequena_senal")
    g2 = [e for e in g.elementos if e.id == "V2"]
    assert g2, "V2 sobrevive apagada"
    assert g2[0].style in ("shorted", "zeroed", "replaced")
    assert g2[0].origin.rule_id == "TR-SS-2"


def test_el_kind_y_los_params_son_los_del_componente():
    g = G.construye(rc(), "continua")
    r1 = g.elemento("R1")
    assert r1.kind == "R"
    assert r1.params["value"] == "1 kΩ"


def test_por_estilo_filtra():
    g = G.construye(rc(), "laplace_simbolico")
    assert g.elemento("R1") in g.por_estilo("unchanged")
    assert all(e.style == "new" for e in g.por_estilo("new"))


# ---------------------------------------------------------------------------
# Fantasmas (eliminados)
# ---------------------------------------------------------------------------

def test_el_condensador_abierto_es_un_fantasma_open():
    g = G.construye(rc(), "continua")
    f = {x.source_ref: x for x in g.eliminados}
    assert f["C1"].how == "open"
    assert f["C1"].rule_id == "TR-DC-1"


def test_el_cortocircuito_es_un_fantasma_short():
    g = G.construye(acoplada(), "media_banda")
    f = {x.source_ref: x for x in g.eliminados}
    assert f["C1"].how == "short"
    assert f["C1"].rule_id == "TR-SS-3"


def test_el_thevenin_absorbe_toda_la_red():
    g = G.construye(divisor(), "thevenin", polo_a="o", polo_b="0")
    refs = {x.source_ref for x in g.eliminados}
    assert refs == {"V1", "R1", "R2"}
    assert all(x.rule_id == "TR-TH-2" for x in g.eliminados)
    assert all(x.how == "replaced" for x in g.eliminados)


def test_el_bjt_se_sustituye_por_su_modelo_incremental():
    g = G.construye(bjt_ac(), "pequena_senal")
    assert any(x.source_ref == "Q1" for x in g.eliminados)


# ---------------------------------------------------------------------------
# Equivalencias y pasos
# ---------------------------------------------------------------------------

def test_las_equivalencias_son_las_sustituciones():
    tr = B.transformacion(rc(), "laplace_simbolico")
    g = G.construye(rc(), "laplace_simbolico")
    assert len(g.equivalencias) == len(tr.sustituciones)
    assert {e.rule_id for e in g.equivalencias} == {"TR-S-1"}


def test_no_hay_equivalencias_duplicadas():
    g = G.construye(acoplada(), "media_banda")
    reglas = [e.rule_id for e in g.equivalencias]
    assert len(reglas) == len(set(reglas))


def test_una_equivalencia_lleva_su_antes_y_su_despues():
    g = G.construye(rc(), "laplace_simbolico")
    c1 = [e for e in g.equivalencias if e.before == ("C1",)]
    assert c1 and c1[0].after            # declara lo que la sustituye


def test_los_pasos_reproducen_la_secuencia_certificada():
    pasos = B.pasos(rc(), "laplace_simbolico")
    g = G.construye(rc(), "laplace_simbolico")
    assert [p.id for p in g.pasos] == [f"s{p.indice}" for p in pasos]
    assert [p.index for p in g.pasos] == [p.indice for p in pasos]
    for i, p in enumerate(g.pasos):
        assert p.graph_after_id == f"g{p.index}"
        assert p.graph_before_id == (f"g{p.index - 1}" if i else "")


def test_el_paso_lleva_su_resaltado_y_su_duracion():
    g = G.construye(rc(), "laplace_simbolico")
    con_ref = [p for p in g.pasos if p.refs]
    assert con_ref
    assert all(p.duration_ms > 0 for p in g.pasos[1:])


def test_un_modo_sin_pasos_intermedios_cuelga_su_sustitucion():
    g = G.construye(divisor(), "thevenin", polo_a="o", polo_b="0")
    assert [p.index for p in g.pasos] == [0, 1]
    assert g.equivalencias[0].rule_id == "TR-TH-2"


# ---------------------------------------------------------------------------
# Contexto
# ---------------------------------------------------------------------------

def test_el_contexto_declara_la_familia():
    g = G.construye(rc(), "laplace_simbolico")
    assert g.contexto.familia == "M6"


def test_laplace_lleva_su_s_real():
    g = G.construye(rc(), "laplace", s="8")
    assert g.contexto.s == "8"


def test_laplace_simbolico_declara_la_s_variable():
    g = G.construye(rc(), "laplace_simbolico")
    assert g.contexto.s == "s"


def test_fasores_lleva_su_convenio_de_fasor():
    g = G.construye(rc(), "fasores", f="1 kHz")
    assert g.contexto.convenios["phasor_sign"] == "e^+jωt"
    assert g.contexto.freq_band == "mid"


def test_thevenin_lleva_su_puerto():
    g = G.construye(divisor(), "thevenin", polo_a="o", polo_b="0")
    assert g.contexto.puerto == ("o", "0")


def test_dos_puertos_lleva_sus_cuatro_nudos():
    g = G.construye(divisor(), "dos_puertos",
                    a1="a", b1="0", a2="o", b2="0")
    assert g.contexto.puerto == ("a", "0", "o", "0")


def test_conmutacion_lleva_su_tramo():
    g = G.construye(rc(), "conmutacion",
                    condiciones={"C1": "0 V"}, tramo="t2")
    assert g.contexto.t_switch == "t2"


def test_pequena_senal_lleva_el_punto_q():
    g = G.construye(bjt_ac(), "pequena_senal")
    q_ = g.contexto.punto_q
    assert "bjt" in q_ and "Q1" in q_["bjt"]
    assert "gm" in q_["bjt"]["Q1"] and "Ic0" in q_["bjt"]["Q1"]


def test_continua_no_tiene_punto_q_ni_se_lo_inventa():
    g = G.construye(rc(), "continua")
    assert g.contexto.punto_q == {}


def test_diodo_tramos_lleva_la_region_de_cada_diodo():
    g = G.construye(con_diodo(), "diodo_tramos", estados={"D1": "ON"})
    assert isinstance(g.contexto.region_activa, dict)


# ---------------------------------------------------------------------------
# El dominio del dibujo delega en este módulo
# ---------------------------------------------------------------------------

def test_dibujo_grafo_delega_en_el_modulo():
    a = B.grafo(divisor(), "continua").to_dict()
    b = G.construye(divisor(), "continua").to_dict()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)

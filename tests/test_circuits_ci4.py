# SPDX-License-Identifier: MIT
"""CI-4 ola 1 (dominio del editor): historial, selección, portapapeles,
DRC y biblioteca.

El editor no muta: cada operación devuelve un Circuit nuevo y el
historial guarda estados. La mitad son casos malos (extremos del
historial, refs que no existen, texto que no es esquema, cada regla del
DRC en bueno y en malo).
"""

from __future__ import annotations

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import editor as E
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.schematic import SchematicDoc
from academic_core.domain.circuits.units import parse_quantity as q


def comp(ref, tipo, valor, pines, md=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     {}, md or {})


def divisor():
    c = Circuit("divisor")
    c.add(comp("V1", "V", "12 V", {"+": "a", "-": "0"},
               {"x": 0, "y": 0, "rot": 0}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "o"},
               {"x": 8, "y": 0, "rot": 0}))
    c.add(comp("R2", "R", "1 kohm", {"1": "o", "2": "0"},
               {"x": 16, "y": 0, "rot": 90}))
    return c


def borra(circuito, ref):
    return E.suprime(circuito, E.Seleccion(frozenset([ref])))


# ---------------------------------------------------------------------------
# Historial
# ---------------------------------------------------------------------------

def test_aplica_deshacer_rehacer_vuelve_al_mismo():
    h = E.Historial(divisor())
    assert h.deshacer() is False and h.rehacer() is False
    h.aplica(borra, "R2")
    assert {c.ref for c in h.actual.components} == {"V1", "R1"}
    assert h.deshacer() is True
    assert h.actual.to_storage() == divisor().to_storage()
    assert h.rehacer() is True
    assert {c.ref for c in h.actual.components} == {"V1", "R1"}
    assert h.rehacer() is False


def test_aplicar_limpia_el_rehacer():
    h = E.Historial(divisor())
    h.aplica(borra, "R2")
    h.deshacer()
    h.aplica(borra, "R1")
    assert h.rehacer() is False
    assert {c.ref for c in h.actual.components} == {"V1", "R2"}


def test_historial_respeta_el_limite():
    h = E.Historial(divisor(), limite=3)
    for _ in range(5):
        h.aplica(borra, "R2")
    assert h.deshacer() is True
    assert h.deshacer() is True
    assert h.deshacer() is True
    assert h.deshacer() is False


def test_aplica_con_lo_que_no_es_circuito_se_rechaza():
    h = E.Historial(divisor())
    with pytest.raises(EntradaInvalida, match="Circuit"):
        h.aplica(lambda c: 42)


def test_registra_guarda_un_estado_ya_construido():
    h = E.Historial(divisor())
    nuevo = borra(divisor(), "R2")
    assert h.registra(nuevo) is nuevo
    assert {c.ref for c in h.actual.components} == {"V1", "R1"}
    assert h.puede_deshacer is True
    assert h.deshacer() is True and h.actual.to_storage() == divisor().to_storage()
    assert h.rehacer() is True
    assert {c.ref for c in h.actual.components} == {"V1", "R1"}


def test_registra_con_lo_que_no_es_circuito_se_rechaza():
    h = E.Historial(divisor())
    with pytest.raises(EntradaInvalida, match="Circuit"):
        h.registra("no soy un circuito")


def test_el_historial_no_muta_el_original():
    c = divisor()
    antes = c.to_storage()
    h = E.Historial(c)
    h.aplica(borra, "R2")
    assert c.to_storage() == antes


# ---------------------------------------------------------------------------
# Selección y operaciones
# ---------------------------------------------------------------------------

def test_seleccion_valida_existencias():
    c = divisor()
    sel = E.Seleccion().mas(c, "R1", "R2")
    assert sel.refs == frozenset({"R1", "R2"})
    with pytest.raises(EntradaInvalida, match="no existen"):
        sel.mas(c, "R9")


def test_alterna_y_limpia():
    c = divisor()
    sel = E.Seleccion().alterna(c, "R1").alterna(c, "R1")
    assert sel.refs == frozenset()
    assert sel.todo(c).refs == frozenset({"V1", "R1", "R2"})
    assert sel.todo(c).limpia().refs == frozenset()


def test_suprime_deja_lo_demas():
    c = E.suprime(divisor(), E.Seleccion(frozenset({"R1", "R2"})))
    assert [x.ref for x in c.components] == ["V1"]


def test_mueve_solo_las_elegidas():
    c = E.mueve(divisor(), E.Seleccion(frozenset({"R1"})), 4, -2)
    md = {x.ref: x.metadata for x in c.components}
    assert (md["R1"]["x"], md["R1"]["y"]) == (12, -2)
    assert (md["R2"]["x"], md["R2"]["y"]) == (16, 0)


def test_mueve_con_paso_no_entero_se_rechaza():
    with pytest.raises(EntradaInvalida, match="enteros"):
        E.mueve(divisor(), E.Seleccion(frozenset({"R1"})), 0.5, 0)


# ---------------------------------------------------------------------------
# Portapapeles
# ---------------------------------------------------------------------------

def test_copiar_sin_nada_se_rechaza():
    with pytest.raises(EntradaInvalida, match="nada elegido"):
        E.copia(divisor(), E.Seleccion())


def test_copiar_pegar_duplica_con_refs_frescas():
    c = divisor()
    txt = E.copia(c, E.Seleccion(frozenset({"R1", "R2"})))
    c2 = E.pega(c, txt)
    refs = sorted(x.ref for x in c2.components)
    assert refs == ["R1", "R2", "R3", "R4", "V1"]
    # las nombradas se fusionan, las auto serían frescas: aquí o/0/a
    assert c2.to_storage() != c.to_storage()
    c3 = E.pega(c2, txt)
    assert len(c3.components) == len(c2.components) + 2


def test_pegar_conserva_posicion_desplazada_y_rot():
    c = divisor()
    txt = E.copia(c, E.Seleccion(frozenset({"R2"})))
    c2 = E.pega(c, txt, dx=8, dz=8)
    nueva = next(x for x in c2.components if x.ref not in ("V1", "R1", "R2"))
    assert (nueva.metadata["x"], nueva.metadata["y"]) == (24, 8)
    assert nueva.metadata["rot"] == 90


def test_pegar_texto_que_no_es_esquema_se_rechaza_con_motivo():
    with pytest.raises(EntradaInvalida, match="portapapeles"):
        E.pega(divisor(), "{no es json")


def test_duplicar_es_copiar_y_pegar_en_un_paso():
    c = divisor()
    c2 = E.duplica(c, E.Seleccion(frozenset({"R2"})))
    nueva = next(x for x in c2.components if x.ref not in ("V1", "R1", "R2"))
    assert len(c2.components) == len(c.components) + 1
    assert (nueva.metadata["x"], nueva.metadata["y"]) == (24, 8)   # como pegar (16,0)+8
    assert nueva.metadata["rot"] == 90
    assert c.to_storage() != c2.to_storage()                       # el original no se toca


def test_duplicar_sin_seleccion_se_rechaza():
    with pytest.raises(EntradaInvalida, match="nada elegido"):
        E.duplica(divisor(), E.Seleccion())


def test_redes_auto_no_fantasean_al_pegar():
    c = Circuit("auto")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n2"}))
    txt = E.copia(c, E.Seleccion(frozenset({"R1"})))
    c2 = E.pega(c, txt)
    redes_r1 = [x.pins for x in c2.components if x.ref == "R1"][0]
    redes_nuevas = [x.pins for x in c2.components if x.ref != "R1"
                    and x.type == "R"][0]
    # la pegada no cuelga de n1/n2 originales
    assert set(redes_nuevas.values()).isdisjoint({"n1", "n2"})


# ---------------------------------------------------------------------------
# Esquema con layout (ida y vuelta del editor)
# ---------------------------------------------------------------------------

def test_doc_a_circuito_con_layout_y_vuelta():
    doc = SchematicDoc.from_circuit(divisor())
    c = doc.to_circuit(con_layout=True)
    md = {x.ref: x.metadata for x in c.components}
    assert (md["R1"]["x"], md["R1"]["y"], md["R1"]["rot"]) == (8, 0, 0)
    assert md["R2"]["rot"] == 90
    doc2 = SchematicDoc.from_circuit(c)
    pos = {e.id: e.pos for e in doc2.componentes}
    assert pos["R1"] == [8, 0]
    assert [e.rot for e in doc2.componentes if e.id == "R2"] == [90]


def test_sin_layout_no_viaja_posicion_como_siempre():
    doc = SchematicDoc.from_circuit(divisor())
    for e in doc.componentes:
        e.pos = None
    c = doc.to_circuit()
    assert all(x.metadata == {} for x in c.components)


def test_el_espejo_viaja_con_el_layout_y_vuelve():
    c = Circuit("esp")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"},
               {"x": 4, "y": 4, "rot": 0, "mirror": "h"}))
    doc = SchematicDoc.from_circuit(c)
    assert doc.componentes[0].mirror == "h"
    assert SchematicDoc.from_json(doc.to_json()).componentes[0].mirror == "h"
    vuelta = doc.to_circuit(con_layout=True)
    assert vuelta.components[0].metadata["mirror"] == "h"


def test_sin_layout_el_espejo_no_viaja():
    c = Circuit("esp")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"},
               {"x": 4, "y": 4, "mirror": "v"}))
    doc = SchematicDoc.from_circuit(c)
    assert doc.componentes[0].mirror == "v"
    # to_circuit sin layout no escribe metadata: el espejo no viaja
    assert SchematicDoc.from_circuit(doc.to_circuit()).componentes[0].mirror == ""


def test_un_espejo_que_no_es_h_ni_v_no_valida():
    doc = SchematicDoc.from_circuit(divisor())
    doc.componentes[0].mirror = "diagonal"
    assert any("espejo" in f for f in doc.valida())


def test_un_espejo_vacio_no_ensucia_el_json():
    doc = SchematicDoc.from_circuit(divisor())
    assert '"mirror"' not in doc.to_json()


# ---------------------------------------------------------------------------
# DRC
# ---------------------------------------------------------------------------

def test_drc_limpio_no_halla_nada():
    assert E.drc(divisor()) == ()


def test_drc_lienzo_vacio_es_valido():
    assert E.drc(Circuit("vacio")) == ()


def test_drc_sin_referencia_es_error():
    c = Circuit("suelto")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}))
    h = E.drc(c)
    assert any(x.codigo == "E-SIN-REF" and x.severidad == "error"
               for x in h)


def test_drc_fuente_cortocircuitada_es_error():
    c = Circuit("corto")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "a"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"}))
    h = E.drc(c)
    assert any(x.codigo == "E-V-CORTO" for x in h)


def test_drc_fuentes_en_paralelo_es_error():
    c = Circuit("par")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(comp("V2", "V", "5 V", {"+": "a", "-": "0"}))
    h = E.drc(c)
    assert any(x.codigo == "E-V-PARALELO" and x.ref == "V2" for x in h)


def test_drc_sin_valor_es_error():
    c = Circuit("novalue")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", None, {"1": "a", "2": "0"}))
    h = E.drc(c)
    assert any(x.codigo == "E-SIN-VALOR" for x in h)


def test_drc_pin_auto_sin_conectar_es_aviso():
    c = Circuit("suelto2")
    c.add(comp("V1", "V", "5 V", {"+": "n1", "-": "0"}))
    h = E.drc(c)
    assert any(x.codigo == "A-SIN-CONECTAR" and x.severidad == "aviso"
               for x in h)
    assert not any(x.severidad == "error" for x in h)


def test_drc_solape_es_aviso():
    c = Circuit("solape")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"},
               {"x": 0, "y": 0}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "0"},
               {"x": 0, "y": 0}))
    h = E.drc(c)
    assert any(x.codigo == "A-SOLAPE" for x in h)


def test_hallazgo_se_lee_en_una_linea():
    h = E.Hallazgo("E-SIN-REF", "error", "x", "motivo")
    assert "E-SIN-REF" in h.linea() and "motivo" in h.linea()


# ---------------------------------------------------------------------------
# Biblioteca
# ---------------------------------------------------------------------------

def test_biblioteca_trae_los_16_tipos():
    # 16 desde CI-6 §8.13 (la línea ideal Z); antes, 15
    assert len(E.BIBLIO) == 16
    for t in ("R", "C", "L", "V", "I", "D", "Q", "M", "J", "E", "G", "H",
              "F", "O", "T", "Z"):
        assert t in E.BIBLIO, t
        assert tuple(E.BIBLIO[t].pines) is not None
        assert E.BIBLIO[t].nombre


def test_biblioteca_coincide_con_la_app_en_pines():
    from academic_core.application.circuits import COMPONENT_SPECS
    assert len(COMPONENT_SPECS) == 15
    for tipo, spec in COMPONENT_SPECS.items():
        assert tipo in E.BIBLIO, tipo
        assert tuple(p[0] for p in spec.pins) == E.BIBLIO[tipo].pines, tipo
        assert spec.value_default == E.BIBLIO[tipo].valor_defecto, tipo


def test_estilos_iec_por_defecto_ansi_alternable():
    assert E.estilo_valido("iec") and E.estilo_valido("ANSI")
    assert not E.estilo_valido("zigzag")

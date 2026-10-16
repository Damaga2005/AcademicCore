# SPDX-License-Identifier: MIT
"""CI-4 A4 (cable explícito): cables, uniones y conectividad deducida.

El modelo canónico (P8) sigue siendo la red; lo que cambia es que el documento
geométrico lleva los **tramos** y las **uniones** explícitos, y que la
conectividad se **deduce de la geometría** para comprobar que coincide con el
netlist (§6.3b y §6.3c: `SCHEMATIC_NET_MISMATCH`). Todo es dominio/geometría
pura; el enrutado que necesita los anclajes vive en la capa de aplicación.
"""

from __future__ import annotations

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.cableado import (
    cables_de_redes, comprueba_conectividad, grupos_de,
)
from academic_core.domain.engineering.circuits.schematic import (
    EsquemaEntry, SchematicDoc,
)
from academic_core.domain.engineering.units import parse_quantity as q


def comp(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def divisor():
    """V1 → R1 → OUT → R2 → 0, con posiciones de dibujo."""
    c = Circuit("divisor")
    c.add(comp("V1", "V", "5 V", {"+": "in", "-": "0"}, {"x": 0, "y": 0}))
    c.add(comp("R1", "R", "1 kohm", {"1": "in", "2": "out"}, {"x": 10, "y": 0}))
    c.add(comp("R2", "R", "2 kohm", {"1": "out", "2": "0"}, {"x": 20, "y": 0}))
    return c


# ---------------------------------------------------------------------------
# Enrutado (dominio puro)
# ---------------------------------------------------------------------------
def test_red_alineada_es_un_solo_tramo():
    cables, uniones = cables_de_redes({"out": [(0, 0), (6, 0)]})
    assert cables == [{"de": [0, 0], "a": [6, 0]}]
    assert uniones == []


def test_red_en_ele_usa_dos_tramos_y_el_codo_es_entero():
    cables, _ = cables_de_redes({"in": [(0, -2), (8, 0)]})
    assert cables == [{"de": [0, -2], "a": [8, -2]}, {"de": [8, -2], "a": [8, 0]}]


def test_una_red_con_tres_pines_deja_los_interiores_como_uniones():
    cables, uniones = cables_de_redes({"n": [(0, 0), (4, 0), (8, 0)]})
    assert cables == [{"de": [0, 0], "a": [4, 0]}, {"de": [4, 0], "a": [8, 0]}]
    assert uniones == [[4, 0]]


def test_una_red_con_un_solo_pin_no_dibuja_cable():
    cables, uniones = cables_de_redes({"suelto": [(3, 3)]})
    assert cables == [] and uniones == []


# ---------------------------------------------------------------------------
# Conectividad deducida: la regla «punto = conecta»
# ---------------------------------------------------------------------------
def test_dos_cables_que_se_cruzan_sin_union_no_conectan():
    cab = [{"de": [0, 0], "a": [2, 0]}, {"de": [1, -1], "a": [1, 1]}]
    anclas = {"A1": (0, 0), "A2": (2, 0), "B1": (1, -1), "B2": (1, 1)}
    red = {"A1": "A", "A2": "A", "B1": "B", "B2": "B"}
    assert comprueba_conectividad(cab, [], anclas, red) == []


def test_una_union_en_el_cruce_si_conecta_y_lo_denuncia():
    cab = [{"de": [0, 0], "a": [2, 0]}, {"de": [1, -1], "a": [1, 1]}]
    anclas = {"A1": (0, 0), "A2": (2, 0), "B1": (1, -1), "B2": (1, 1)}
    red = {"A1": "A", "A2": "A", "B1": "B", "B2": "B"}
    fallos = comprueba_conectividad(cab, [[1, 0]], anclas, red)
    assert fallos and all("SCHEMATIC_NET_MISMATCH" in f for f in fallos)
    assert any("'A'" in f and "'B'" in f for f in fallos)


def test_pines_de_la_misma_red_sin_cable_se_denuncian():
    cab, uniones = cables_de_redes({"N1": [(0, 0)]})
    anclas = {"R1.1": (0, 0), "R2.1": (4, 0)}
    red = {"R1.1": "N1", "R2.1": "N1"}
    fallos = comprueba_conectividad(cab, uniones, anclas, red)
    assert len(fallos) == 1
    assert "comparten la red 'N1'" in fallos[0]


def test_grupos_de_une_extremos_y_respeta_el_cruce():
    cab = [{"de": [0, 0], "a": [2, 0]}, {"de": [1, -1], "a": [1, 1]}]
    raiz = grupos_de(cab, [])
    assert raiz[(0, 0)] == raiz[(2, 0)]
    assert raiz[(1, -1)] == raiz[(1, 1)]
    assert raiz[(0, 0)] != raiz[(1, -1)]


# ---------------------------------------------------------------------------
# El documento geométrico lleva el cableado (§3.8.1 / §6.3)
# ---------------------------------------------------------------------------
def test_el_documento_serializa_las_uniones_solo_cuando_existen():
    plano = SchematicDoc.from_circuit(divisor())
    assert '"junctions"' not in plano.to_json()      # sin cables, como siempre
    con = SchematicDoc.from_circuit(divisor())
    con.cables = [{"de": [0, 0], "a": [4, 0]}]
    con.junctions = [[4, 0]]
    vuelta = SchematicDoc.from_json(con.to_json())
    assert vuelta.cables == con.cables and vuelta.junctions == [[4, 0]]


def test_valida_denuncia_cables_y_uniones_mal_formados():
    doc = SchematicDoc(componentes=[EsquemaEntry("R1", "R", ["a", "b"])])
    doc.cables = [{"de": [0, 0]}, "no"]          # falta 'a'; y un cable que no es objeto
    doc.junctions = [[0, 0, 0]]                  # no es [x, y]
    fallos = doc.valida()
    assert any("cable 0" in f for f in fallos)
    assert any("cable 1" in f for f in fallos)
    assert any("unión 0" in f for f in fallos)


def test_el_digest_de_dibujo_solo_cambia_cuando_hay_cableado():
    doc = SchematicDoc.from_circuit(divisor())
    antes = doc.digest_dibujo()
    doc.cables = [{"de": [0, 0], "a": [4, 0]}]
    assert doc.digest_dibujo() != antes
    assert doc.digest_funcional() == SchematicDoc.from_circuit(divisor()).digest_funcional()


# ---------------------------------------------------------------------------
# La capa de aplicación: el cableado del circuito real
# ---------------------------------------------------------------------------
def test_cableado_de_excluye_la_tierra_y_enruta_por_red():
    from academic_core.application import schematic as S
    cab = S.cableado_de(divisor())
    # 'out' alineado: un tramo; 'in' en ele: dos; la tierra no dibuja cables
    assert {"de": [12, 0], "a": [18, 0]} in cab["cables"]
    extremos = {tuple(p) for c in cab["cables"] for p in (c["de"], c["a"])}
    assert (0, 2) not in extremos and (22, 0) not in extremos   # V1.- y R2.2 (tierra)
    assert cab["junctions"] == []


def test_la_geometria_del_circuito_cuadra_con_el_netlist():
    from academic_core.application import schematic as S
    assert S.comprueba_cableado(divisor()) == []


def test_esquema_con_cables_ida_y_vuelta_y_sin_mismatch():
    from academic_core.application import schematic as S
    doc = S.esquema_con_cables(divisor(), "divisor")
    assert doc.cables and doc.digest_dibujo()
    vuelta = SchematicDoc.from_json(doc.to_json())
    assert vuelta.cables == doc.cables and vuelta.junctions == doc.junctions
    # y la conectividad de lo dibujado coincide con el netlist (§6.3c)
    cab = S.cableado_de(divisor())
    assert comprueba_conectividad(cab["cables"], cab["junctions"],
                                  S.anclas(divisor()),
                                  S.red_de_pin(divisor())) == []

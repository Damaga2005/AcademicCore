# SPDX-License-Identifier: MIT
"""CI-4 §7.7 (catálogo de la biblioteca): listar, renombrar y borrar hojas.

Las olas 3-9 dejaron crear, entrar/salir y compartir hojas, pero la biblioteca no
se podía **editar como catálogo**: no había forma de renombrar una hoja (y que
los bloques que la usan dejasen de apuntar al nombre viejo) ni de borrar una que
ya no hiciera falta. Esto es dominio puro: nada de UI ni persistencia.

Lo que más pesa es que un renombrado no deje referencias colgando en ninguna
hoja —incluidas las anidadas—, así que la prueba de ida `aplanar` sigue
cerrando después de renombrar.
"""

from __future__ import annotations

import pytest

from academic_core.domain.engineering.circuit import (
    BLOCK, Circuit, Component,
)
from academic_core.domain.engineering.circuits.bloques import (
    SubSheet, aplanar, biblioteca_a_json, biblioteca_de_json, borra_hoja,
    catalogo, renombra_hoja, renombra_hoja_en_circuito, usan_hoja,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.units import parse_quantity as q


def comp(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def bloque(ref, hoja, pines, md=None):
    """Un bloque `X` que instancia la hoja `hoja` con esos pines (nombre -> red)."""
    return Component(ref, BLOCK, None, dict(pines), {"sheet": hoja}, md or {})


def _divisor():
    c = Circuit("divisor")
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "m"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "m", "2": "0"}))
    return c


def _etapa():
    """Una hoja que **usa** otra hoja: dentro hay un bloque del divisor."""
    c = Circuit("etapa")
    c.add(bloque("X1", "divisor", {"a": "in", "0": "0"}))
    return c


def _arriba():
    c = Circuit("arriba")
    c.add(comp("V1", "V", "5 V", {"+": "in", "-": "0"}))
    c.add(bloque("X1", "etapa", {"in": "in", "0": "0"}))
    return c


def biblioteca():
    """Dos hojas: `etapa` (usada por el circuito) y `divisor` (usada por `etapa`)."""
    return {"divisor": SubSheet("divisor", (("a", "l"), ("0", "r")), _divisor()),
            "etapa": SubSheet("etapa", (("in", "l"), ("0", "r")), _etapa())}


# ---------------------------------------------------------------------------
# Catálogo y usos
# ---------------------------------------------------------------------------
def test_el_catalogo_son_las_hojas_ordenadas_con_su_tamano():
    assert catalogo(biblioteca()) == [
        {"nombre": "divisor", "pines": 2},
        {"nombre": "etapa", "pines": 2},
    ]


def test_usan_hoja_distingue_el_circuito_de_las_hojas_anidadas():
    arriba = _arriba()
    bib = biblioteca()
    # `etapa` la usa el circuito de arriba; `divisor` la usa la hoja `etapa`.
    assert usan_hoja(bib, "etapa", arriba) == [("", "X1")]
    assert usan_hoja(bib, "divisor", arriba) == [("etapa", "X1")]
    # sin el circuito de arriba solo se ve el uso anidado
    assert usan_hoja(bib, "etapa") == []


# ---------------------------------------------------------------------------
# Renombrar
# ---------------------------------------------------------------------------
def test_renombrar_reescribe_los_usos_de_las_hojas():
    bib = renombra_hoja(biblioteca(), "divisor", "puente")
    assert set(bib) == {"puente", "etapa"}
    assert bib["puente"].name == "puente"
    assert bib["puente"].circuito.name == "puente"
    # el bloque de dentro de `etapa` ya apunta al nombre nuevo
    x1 = next(c for c in bib["etapa"].circuito.components if c.type == BLOCK)
    assert x1.parameters["sheet"] == "puente"
    # y el resto de la interfaz no se toca
    assert bib["puente"].interfaz == ("a", "0")


def test_renombrar_no_toca_la_biblioteca_de_entrada():
    bib = biblioteca()
    renombra_hoja(bib, "divisor", "puente")
    assert set(bib) == {"divisor", "etapa"}
    assert bib["etapa"].circuito.components[0].parameters["sheet"] == "divisor"


def test_renombrar_reescribe_las_instancias_del_circuito_de_arriba():
    nuevo = renombra_hoja_en_circuito(_arriba(), "etapa", "etapa2")
    x1 = next(c for c in nuevo.components if c.type == BLOCK)
    assert x1.parameters["sheet"] == "etapa2"
    # V1 y los pines del bloque quedan igual
    assert {c.ref for c in nuevo.components} == {"V1", "X1"}
    assert x1.pins == {"in": "in", "0": "0"}


def test_renombrar_mantiene_la_jerarquia_aplanable_y_serializable():
    bib = renombra_hoja(biblioteca(), "divisor", "puente")
    # la biblioteca renombrada va y vuelve por `circuits/1`
    vuelta = biblioteca_de_json(biblioteca_a_json(bib))
    assert set(vuelta) == {"puente", "etapa"}
    # y aplanar el circuito de arriba sigue cerrando: no quedan referencias colgando
    plano = aplanar(_arriba(), bib)
    assert {c.type for c in plano.components} == {"V", "R"}
    assert {c.ref for c in plano.components} == {"V1", "R1", "R2"}


def test_renombrar_rechaza_nombre_repetido_o_inexistente():
    with pytest.raises(EntradaInvalida):
        renombra_hoja(biblioteca(), "divisor", "etapa")       # ya existe
    with pytest.raises(EntradaInvalida):
        renombra_hoja(biblioteca(), "no-esta", "otra")
    with pytest.raises(EntradaInvalida):
        renombra_hoja(biblioteca(), "divisor", "2malo")       # nombre inválido


def test_renombrar_al_mismo_nombre_no_cambia_nada():
    bib = biblioteca()
    assert set(renombra_hoja(bib, "divisor", "divisor")) == {"divisor", "etapa"}


# ---------------------------------------------------------------------------
# Borrar
# ---------------------------------------------------------------------------
def test_borrar_se_niega_si_la_hoja_esta_en_uso():
    arriba = _arriba()
    with pytest.raises(EntradaInvalida) as exc:
        borra_hoja(biblioteca(), "divisor", arriba)           # la usa `etapa`
    assert "etapa" in str(exc.value)
    with pytest.raises(EntradaInvalida):
        borra_hoja(biblioteca(), "etapa", arriba)             # la usa el circuito


def test_borrar_una_hoja_suelta_la_quita_sin_tocar_la_de_entrada():
    bib = biblioteca()
    bib["suelta"] = SubSheet("suelta", (("p", "l"),), Circuit("suelta"))
    sin = borra_hoja(bib, "suelta", _arriba())
    assert set(sin) == {"divisor", "etapa"}
    assert set(bib) == {"divisor", "etapa", "suelta"}         # la de entrada sigue


def test_borrar_lo_inexistente_lo_dice():
    with pytest.raises(EntradaInvalida):
        borra_hoja(biblioteca(), "no-esta", _arriba())

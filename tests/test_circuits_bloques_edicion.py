# SPDX-License-Identifier: MIT
"""CI-4 §7.7 (edición de bloques): crear un bloque desde la selección y salir.

La ola 1 trajo el modelo y el aplanado; faltaba la operación inversa que crea
la jerarquía: **agrupar** una selección en una hoja (dejando una instancia `X`
en su sitio y sacando la frontera como interfaz) y **desagrupar** (devolver la
hoja al circuito de arriba). También `compara`, que lista las diferencias entre
dos versiones de una hoja. Todo es dominio puro: nada de UI ni persistencia.

La prueba que más pesa es el ida y vuelta: agrupar y volver a aplanar debe dar
el circuito de partida (mismo netlist cuando la selección no tiene redes
interiores); con redes interiores, la conectividad se conserva prefijada.
"""

from __future__ import annotations

import pytest

from academic_core.domain.engineering.circuit import (
    BLOCK, Circuit, Component, block_interface,
)
from academic_core.domain.engineering.circuits.bloques import (
    SubSheet, agrupa, aplanar, biblioteca_a_json, biblioteca_de_json, compara,
    compara_circuitos, desagrupa, redes_frontera,
)
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.units import parse_quantity as q
from academic_core.application.schematic import mirror, rotate


def comp(ref, tipo, valor, pines, md=None, params=None):
    return Component(ref, tipo, q(valor) if valor else None, pines,
                     params or {}, md or {})


def serie():
    """Divisor: V1 → R1 → n3 → R2 → 0 (R1 y R2 en serie)."""
    c = Circuit("serie")
    c.add(comp("V1", "V", "9 V", {"+": "n1", "-": "0"}))
    c.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n3"}))
    c.add(comp("R2", "R", "2 kohm", {"1": "n3", "2": "0"}))
    return c


def fila():
    """Cadena a la vista: V1 a —(R1)— b —(R2)— c —(R3)— 0, con posiciones."""
    c = Circuit("fila")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}, md={"x": 2, "y": 10}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"}, md={"x": 10, "y": 10}))
    c.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "c"}, md={"x": 14, "y": 10}))
    c.add(comp("R3", "R", "1 kohm", {"1": "c", "2": "0"}, md={"x": 22, "y": 10}))
    return c


# ---------------------------------------------------------------------------
# La frontera
# ---------------------------------------------------------------------------
def test_la_frontera_son_las_redes_compartidas_con_el_resto():
    c = serie()
    # R1 solo: n1 (con V1) y n3 (con R2) son frontera.
    assert redes_frontera(c, {"R1"}) == ["n1", "n3"]
    # R1 y R2 juntas: n3 queda dentro; n1 y 0 salen.
    assert redes_frontera(c, {"R1", "R2"}) == ["0", "n1"]
    # la pieza suelta por dentro no asoma: n3 es interior.
    assert "n3" not in redes_frontera(c, {"R1", "R2"})


# ---------------------------------------------------------------------------
# Agrupar: crear el bloque desde la selección
# ---------------------------------------------------------------------------
def test_agrupar_deja_una_instancia_y_saca_la_interfaz():
    c = serie()
    padre, hoja = agrupa(c, {"R1"}, "etapa")
    assert hoja.name == "etapa"
    assert hoja.interfaz == ("n1", "n3")
    assert [x.ref for x in hoja.circuito.components] == ["R1"]
    # arriba: V1 y R2 siguen; el resto es la instancia X1.
    refs = sorted(x.ref for x in padre.components)
    assert refs == ["R2", "V1", "X1"]
    x = next(x for x in padre.components if x.ref == "X1")
    assert x.type.upper() == BLOCK
    assert x.pins == {"n1": "n1", "n3": "n3"}       # el pin conserva la red
    assert x.parameters["sheet"] == "etapa"
    assert block_interface(x) == [("n1", "l"), ("n3", "r")]


def test_ida_y_vuelta_exacta_cuando_todo_es_frontera():
    # R1 suelto: sus dos redes son de frontera, así que no hay interior que
    # prefijar y aplanar reconstruye el netlist de partida tal cual.
    c = serie()
    padre, hoja = agrupa(c, {"R1"}, "etapa")
    plano = aplanar(padre, {"etapa": hoja})
    assert plano.to_storage() == c.to_storage()


def test_ida_y_vuelta_conserva_la_conectividad_con_red_interior():
    c = serie()
    padre, hoja = agrupa(c, {"R1", "R2"}, "divisor")
    plano = aplanar(padre, {"divisor": hoja})
    por_ref = {x.ref: x for x in plano.components}
    assert sorted(por_ref) == ["R1", "R2", "V1"]
    assert por_ref["R1"].pins == {"1": "n1", "2": "X1_n3"}    # n3 interior: prefijada
    assert por_ref["R2"].pins == {"1": "X1_n3", "2": "0"}
    assert por_ref["V1"].pins == {"+": "n1", "-": "0"}        # arriba, intacto
    assert plano.validate() == []


def test_agrupar_conserva_valores_modelos_y_posiciones():
    c = serie()
    padre, hoja = agrupa(c, {"R1"}, "etapa")
    r1 = next(x for x in hoja.circuito.components if x.ref == "R1")
    assert r1.value.compact() == "1kohm"
    # el anclaje de arriba es el centro de la selección (sin posiciones: 0, 0).
    x = next(x for x in padre.components if x.ref == "X1")
    assert x.metadata == {"x": 0, "y": 0, "rot": 0}


def test_agrupar_la_tierra_como_pin():
    c = serie()
    _, hoja = agrupa(c, {"R2"}, "carga")
    assert hoja.interfaz == ("0", "n3")            # 0 sale como pin
    assert SubSheet("carga", hoja.pins, hoja.circuito)   # la interfaz es válida


def test_los_pines_salen_por_el_lado_por_el_que_asoman():
    c = fila()
    padre, hoja = agrupa(c, {"R1", "R2"}, "tramo")
    # "a" asoma a la izquierda (V1 en x=2) y "c" a la derecha (R3 en x=22).
    assert dict(hoja.pins) == {"a": "l", "c": "r"}
    x = next(x for x in padre.components if x.type.upper() == BLOCK)
    assert x.metadata["x"] == 12                    # centro de R1 y R2


def test_sin_geometria_los_pines_se_reparten_por_la_mitad():
    c = serie()
    _, hoja = agrupa(c, {"V1", "R1"}, "fuente")     # vecino R2 sin posiciones
    # frontera = {0, n3}: el primero a la izquierda, el segundo a la derecha.
    assert dict(hoja.pins) == {"0": "l", "n3": "r"}


def test_la_interfaz_se_puede_fijar_a_mano():
    c = serie()
    _, hoja = agrupa(c, {"R1"}, "etapa", pines=[("n3", "l"), ("n1", "l")])
    assert hoja.pins == (("n3", "l"), ("n1", "l"))


def test_una_interfaz_a_mano_incompleta_o_de_mas_se_rechaza():
    c = serie()
    with pytest.raises(EntradaInvalida, match="faltan pines"):
        agrupa(c, {"R1"}, "etapa", pines=[("n1", "l")])
    with pytest.raises(EntradaInvalida, match="no son frontera"):
        agrupa(c, {"R1"}, "etapa", pines=[("n1", "l"), ("n3", "r"), ("datos", "l")])


# ---------------------------------------------------------------------------
# Agrupar: lo que no se puede
# ---------------------------------------------------------------------------
def test_agrupar_sin_seleccion_lo_dice():
    with pytest.raises(EntradaInvalida, match="nada elegido"):
        agrupa(serie(), set(), "etapa")


def test_agrupar_una_ref_que_no_existe_lo_dice():
    with pytest.raises(EntradaInvalida, match="no existen"):
        agrupa(serie(), {"R7"}, "etapa")


def test_agrupar_todo_el_circuito_no_tiene_interfaz():
    with pytest.raises(EntradaInvalida, match="no se conecta"):
        agrupa(serie(), {"V1", "R1", "R2"}, "todo")


def test_agrupar_una_isla_desconectada_no_tiene_interfaz():
    c = Circuit("isla")
    c.add(comp("R1", "R", "1 kohm", {"1": "x", "2": "y"}))
    c.add(comp("R2", "R", "1 kohm", {"1": "y", "2": "x"}))   # lazo cerrado, sin salida
    with pytest.raises(EntradaInvalida, match="no se conecta"):
        agrupa(c, {"R1", "R2"}, "lazo")


# ---------------------------------------------------------------------------
# Desagrupar: salir del bloque
# ---------------------------------------------------------------------------
def test_desagrupar_devuelve_el_contenido_y_funde_los_pines():
    c = serie()
    padre, hoja = agrupa(c, {"R1"}, "etapa")
    vuelta = desagrupa(padre, "X1", hoja)
    assert vuelta.to_storage() == c.to_storage()


def test_desagrupar_con_red_interior_la_prefija():
    c = serie()
    padre, hoja = agrupa(c, {"R1", "R2"}, "divisor")
    vuelta = desagrupa(padre, "X1", hoja)
    por_ref = {x.ref: x for x in vuelta.components}
    assert sorted(por_ref) == ["R1", "R2", "V1"]
    assert por_ref["R1"].pins == {"1": "n1", "2": "X1_n3"}
    assert por_ref["R2"].pins == {"1": "X1_n3", "2": "0"}


def test_desagrupar_rechaza_lo_que_no_es_un_bloque():
    c = serie()
    with pytest.raises(EntradaInvalida, match="no es un bloque"):
        desagrupa(c, "R1", SubSheet("x", (("n1", "l"),), c))
    with pytest.raises(EntradaInvalida, match="no existe"):
        desagrupa(c, "X9", SubSheet("x", (("n1", "l"),), c))


def test_desagrupar_avisa_si_la_interfaz_no_casa():
    c = serie()
    padre, _hoja = agrupa(c, {"R1"}, "etapa")
    otra = Circuit("otra")
    otra.add(comp("R5", "R", "1 kohm", {"1": "n1", "2": "n9"}))
    with pytest.raises(EntradaInvalida, match="no casa"):
        desagrupa(padre, "X1", SubSheet("otra", (("n1", "l"), ("n9", "r")), otra))


# ---------------------------------------------------------------------------
# Comparar dos versiones de la hoja
# ---------------------------------------------------------------------------
def _hoja(nombre, pins, componentes, notas=""):
    c = Circuit(nombre)
    for comp_ in componentes:
        c.add(comp_)
    return SubSheet(nombre, tuple(pins), c, notas)


def test_compara_una_hoja_consigo_misma_no_dice_nada():
    h = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"})])
    assert compara(h, h) == ()


def test_compara_lista_los_cambios_de_interfaz():
    a = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"})])
    b = _hoja("div", [("in", "l"), ("ref", "l")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "ref"})])
    lineas = compara(a, b)
    assert "pin quitado: out (r)" in lineas
    assert "pin añadido: ref (l)" in lineas


def test_compara_marca_componentes_y_notas():
    a = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"})])
    b = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "2 kohm", {"1": "in", "2": "out"}),
               comp("C1", "C", "1 uF", {"1": "in", "2": "out"})], notas="v2")
    lineas = compara(a, b)
    assert "componente cambiado: R1" in lineas
    assert "componente añadido: C1" in lineas
    assert "notas cambiadas" in lineas


def test_compara_mueve_un_pin_de_lado():
    a = _hoja("div", [("in", "l"), ("out", "l")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"})])
    b = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"})])
    assert "pin movido: out (l → r)" in compara(a, b)


def test_compara_circuitos_es_la_parte_de_dentro_de_compara():
    """La misma comparación, sin interfaz: para dos versiones de un circuito."""
    a = serie()
    b = Circuit("serie")
    b.add(comp("V1", "V", "9 V", {"+": "n1", "-": "0"}))
    b.add(comp("R1", "R", "1 kohm", {"1": "n1", "2": "n3"}))
    b.add(comp("R9", "R", "2 kohm", {"1": "n3", "2": "0"}))
    assert compara_circuitos(a, b) == ("componente renombrado: R2 → R9",)
    assert compara_circuitos(a, a) == ()


def test_compara_circuitos_ve_las_notas():
    a = serie()
    b = serie()
    b.notes = "otra versión"
    assert "notas cambiadas" in compara_circuitos(a, b)


# ---------------------------------------------------------------------------
# La hoja guarda su marco y desagrupar rehace el giro y el reflejo
# ---------------------------------------------------------------------------
def test_la_hoja_guarda_sus_piezas_en_su_propio_marco():
    _, hoja = agrupa(fila(), {"R1", "R2"}, "tramo")   # anclaje (12, 10)
    r1 = next(x for x in hoja.circuito.components if x.ref == "R1")
    assert (r1.metadata["x"], r1.metadata["y"]) == (-2, 0)
    r2 = next(x for x in hoja.circuito.components if x.ref == "R2")
    assert (r2.metadata["x"], r2.metadata["y"]) == (2, 0)


def test_ida_y_vuelta_conserva_las_posiciones():
    c = fila()
    padre, hoja = agrupa(c, {"R1", "R2"}, "tramo")
    vuelta = desagrupa(padre, "X1", hoja)
    pos = {x.ref: (x.metadata["x"], x.metadata["y"]) for x in vuelta.components}
    assert pos["R1"] == (10, 10)
    assert pos["R2"] == (14, 10)


def test_desagrupar_rehace_la_rotacion_del_bloque():
    padre, hoja = agrupa(fila(), {"R1", "R2"}, "tramo")
    padre = rotate(padre, "X1")                      # el bloque gira un cuarto
    vuelta = desagrupa(padre, "X1", hoja)
    pos = {x.ref: (x.metadata["x"], x.metadata["y"], x.metadata.get("rot", 0))
           for x in vuelta.components}
    assert pos["R1"] == (12, 8, 90)
    assert pos["R2"] == (12, 12, 90)


def test_desagrupar_rehace_el_reflejo_del_bloque():
    padre, hoja = agrupa(fila(), {"R1", "R2"}, "tramo")
    padre = mirror(padre, {"X1"}, "h")               # el bloque se refleja
    vuelta = desagrupa(padre, "X1", hoja)
    por_ref = {x.ref: x for x in vuelta.components}
    assert (por_ref["R1"].metadata["x"], por_ref["R1"].metadata["mirror"]) == (14, "h")
    assert (por_ref["R2"].metadata["x"], por_ref["R2"].metadata["mirror"]) == (10, "h")


def test_desagrupar_compone_el_giro_de_la_pieza_con_el_del_bloque():
    # R1 nace girado 90; con el bloque girado otro cuarto queda a 180.
    c = Circuit("girada")
    c.add(comp("V1", "V", "5 V", {"+": "a", "-": "0"}, md={"x": 0, "y": 0}))
    c.add(comp("R1", "R", "1 kohm", {"1": "a", "2": "b"},
               md={"x": 4, "y": 0, "rot": 90}))
    c.add(comp("R2", "R", "1 kohm", {"1": "b", "2": "0"}, md={"x": 8, "y": 0}))
    padre, hoja = agrupa(c, {"R1"}, "etapa")         # frontera {a, b}, sin interior
    padre = rotate(padre, "X1")
    vuelta = desagrupa(padre, "X1", hoja)
    r1 = next(x for x in vuelta.components if x.type == "R")
    assert r1.metadata["rot"] == 180


# ---------------------------------------------------------------------------
# Comparar: casar renombrados inequívocos
# ---------------------------------------------------------------------------
def test_compara_reconoce_un_renombrado_inequivoco():
    a = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"})])
    b = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R5", "R", "1 kohm", {"1": "in", "2": "out"})])
    assert compara(a, b) == ("componente renombrado: R1 → R5",)


def test_compara_no_casa_renombrados_ambiguos():
    a = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R1", "R", "1 kohm", {"1": "in", "2": "out"}),
               comp("R2", "R", "1 kohm", {"1": "in", "2": "out"})])
    b = _hoja("div", [("in", "l"), ("out", "r")],
              [comp("R3", "R", "1 kohm", {"1": "in", "2": "out"})])
    lineas = compara(a, b)
    assert not any(ln.startswith("componente renombrado") for ln in lineas)
    assert "componente quitado: R1" in lineas
    assert "componente quitado: R2" in lineas
    assert "componente añadido: R3" in lineas


# ---------------------------------------------------------------------------
# La biblioteca de hojas va y vuelve por JSON (para persistirla)
# ---------------------------------------------------------------------------
def test_la_biblioteca_va_y_vuelve_por_json():
    _, hoja = agrupa(serie(), {"R1"}, "etapa")
    vuelta = biblioteca_de_json(biblioteca_a_json({"etapa": hoja}))
    assert set(vuelta) == {"etapa"}
    assert vuelta["etapa"].pins == hoja.pins
    assert vuelta["etapa"].circuito.to_storage() == hoja.circuito.to_storage()
    assert vuelta["etapa"].notas == hoja.notas


def test_la_biblioteca_se_ordena_por_nombre_y_vacia_es_vacia():
    _, r = agrupa(serie(), {"R1"}, "zeta")
    _, s = agrupa(serie(), {"R2"}, "alfa")
    texto = biblioteca_a_json({"zeta": r, "alfa": s})
    assert texto.index('"alfa"') < texto.index('"zeta"')
    assert biblioteca_de_json("") == {}
    assert biblioteca_de_json("[]") == {}

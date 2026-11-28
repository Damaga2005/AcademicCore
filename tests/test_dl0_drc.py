"""DL-0: DRC básico de diseños digital-design/1 (DIGITAL_DESIGN_LAB.md §6.4).

Cada regla implementada tiene un caso que la dispara y otro que no. DRC-08 no
es aplicable a los datos planos (los buses de DL-3 se aplanan antes y su anchura
se comprueba en ``esquema.py``) y se comprueba que sigue declarada como tal.
DRC-02 pasó a ser aplicable en DL-3, con las salidas explícitas.
"""

from __future__ import annotations

import json
import random

import pytest

from academic_core.application.digital_design import MAX_ARITY, DigitalDesign
from academic_core.domain.digital.drc import (
    DESIGN_MAX_ARITY,
    NOT_APPLICABLE,
    RULES,
    Hallazgo,
    check_design,
)
from academic_core.errors import ValidationError

IN = {"type": "INPUT", "mode": "const", "initial": "LOW"}


def g(kind: str, n: int = 2) -> dict:
    return {"type": kind, "n": n}


def rules(found) -> list[str]:
    return [h.regla for h in found]


def test_diseno_correcto_sin_hallazgos():
    els = {"a": IN, "b": IN, "x": g("AND")}
    assert check_design(els, [("a", "x", 0), ("b", "x", 1)]) == ()


def test_drc01_pin_sin_conectar():
    found = check_design({"a": IN, "x": g("AND")}, [("a", "x", 0)])
    assert rules(found) == ["DRC-01"]
    assert found[0].gravedad == "error" and "pin 1" in found[0].mensaje


def test_drc02b_entrada_sin_uso():
    found = check_design({"a": IN, "b": IN, "x": g("NOT", 1)}, [("a", "x", 0)])
    assert rules(found) == ["DRC-02b"] and found[0].elemento == "b"


def test_drc03_dos_fuentes_en_un_pin():
    els = {"a": IN, "b": IN, "x": g("AND")}
    found = check_design(els, [("a", "x", 0), ("b", "x", 0), ("b", "x", 1)])
    assert rules(found) == ["DRC-03"] and "cortocircuito" in found[0].mensaje


@pytest.mark.parametrize("wires,members", [
    ([("x", "y", 0), ("y", "x", 0)], "x, y"),
    ([("x", "y", 0), ("y", "z", 0), ("z", "x", 0)], "x, y, z"),
])
def test_drc04_bucle_combinacional(wires, members):
    els = {k: g("NOT", 1) for k in members.split(", ")}
    found = [h for h in check_design(els, wires) if h.regla == "DRC-04"]
    assert len(found) == 1 and members in found[0].mensaje


def test_drc04_autobucle_desde_json_y_dag_sin_falsos_positivos():
    found = check_design({"x": g("NOT", 1)}, [("x", "x", 0)])
    assert "DRC-04" in rules(found)
    # Diamante (DAG con caminos que se juntan): no es un bucle.
    els = {"a": IN, "p": g("NOT", 1), "q": g("NOT", 1), "r": g("AND")}
    w = [("a", "p", 0), ("a", "q", 0), ("p", "r", 0), ("q", "r", 1)]
    assert "DRC-04" not in rules(check_design(els, w))


def test_drc04_cadena_larga_sin_recursion():
    n = 5000
    els = {f"n{i}": g("NOT", 1) for i in range(n)}
    wires = [(f"n{i}", f"n{i + 1}", 0) for i in range(n - 1)] + [(f"n{n - 1}", "n0", 0)]
    found = [h for h in check_design(els, wires) if h.regla == "DRC-04"]
    assert len(found) == 1


def test_drc05_entrada_sin_estimulo():
    found = check_design({"a": {"type": "INPUT"}, "x": g("NOT", 1)}, [("a", "x", 0)])
    assert rules(found) == ["DRC-05"]


def test_drc06_fanout():
    els = {"a": IN, **{f"n{i}": g("NOT", 1) for i in range(9)}}
    wires = [("a", f"n{i}", 0) for i in range(9)]
    assert rules(check_design(els, wires)) == ["DRC-06"]
    assert check_design(els, wires, max_fanout=9) == ()
    with pytest.raises(ValidationError):
        check_design(els, wires, max_fanout=0)


def test_drc07_nombres_y_referencias():
    found = check_design({"1a": IN, "x": g("NOT", 1)}, [("1a", "x", 0)])
    assert rules(found) == ["DRC-07"]
    found = check_design({"x": g("NOT", 1)}, [("fantasma", "x", 0)])
    assert "DRC-07" in rules(found) and "DRC-01" in rules(found)
    found = check_design({"a": IN}, [("a", "nadie", 0)])
    assert "DRC-07" in rules(found)
    found = check_design({"a": IN}, [("a",)])
    assert "DRC-07" in rules(found)


def test_drc09_entradas_repetidas():
    found = check_design({"a": IN, "x": g("AND")}, [("a", "x", 0), ("a", "x", 1)])
    assert rules(found) == ["DRC-09"] and found[0].gravedad == "info"


@pytest.mark.parametrize("kind,val", [("AND", "0"), ("NAND", "1"), ("OR", "1"), ("NOR", "0")])
def test_drc10_x_y_su_negacion(kind, val):
    els = {"a": IN, "n": g("NOT", 1), "x": g(kind)}
    found = check_design(els, [("a", "n", 0), ("a", "x", 0), ("n", "x", 1)])
    assert rules(found) == ["DRC-10"] and f"vale siempre {val}" in found[0].mensaje


def test_drc10_xor_de_x_y_su_negacion_por_tabla_y_sin_patron():
    # XOR(a, a') no entra en el patrón estructural (solo AND/NAND/OR/NOR), pero la
    # comprobación por tabla ve que vale siempre 1.
    els = {"a": IN, "b": IN, "n": g("NOT", 1), "x": g("XOR")}
    found = [h for h in check_design(els, [("a", "n", 0), ("a", "x", 0), ("n", "x", 1)])
             if h.regla == "DRC-10"]
    assert len(found) == 1 and "vale siempre 1" in found[0].mensaje
    els["x"] = g("AND")
    w = [("b", "n", 0), ("a", "x", 0), ("n", "x", 1)]
    assert "DRC-10" not in rules(check_design(els, w))


def test_drc11_pines_y_tipos():
    assert rules(check_design({"a": IN, "x": g("NOT", 1)}, [("a", "x", 0), ("a", "x", 3)])) \
        == ["DRC-11"]
    assert "DRC-11" in rules(check_design({"x": {"type": "FLIPFLOP"}}, []))
    assert rules(check_design({"x": g("AND", 99)}, [])) == ["DRC-11"]
    assert rules(check_design({"x": g("AND", 9)}, [])) == ["DRC-11"]
    assert DESIGN_MAX_ARITY == MAX_ARITY
    assert "DRC-11" in rules(check_design({"a": IN, "b": IN}, [("a", "b", 0)]))


def test_orden_determinista_errores_primero():
    els = {"a": IN, "b": IN, "x": g("AND"), "y": g("AND")}
    w = [("a", "x", 0), ("a", "x", 1), ("a", "y", 0)]
    found = check_design(els, w)
    assert [h.gravedad for h in found] == sorted((h.gravedad for h in found),
                                                key=["error", "aviso", "info"].index)
    assert found == check_design(dict(reversed(list(els.items()))), list(reversed(w)))


def test_reglas_declaradas_y_no_aplicables():
    assert set(NOT_APPLICABLE) == {"DRC-08"}
    assert "DRC-02" in RULES
    assert not set(NOT_APPLICABLE) & set(RULES)
    with pytest.raises(ValidationError):
        Hallazgo("grave", "DRC-01", "x", "m", "a")


def test_json_hostil_no_rompe_el_drc():
    rng = random.Random(5)
    kinds = ["INPUT", "AND", "OR", "NOT", "XOR", "RARO", None, 3]
    for _ in range(300):
        els = {}
        for i in range(rng.randint(0, 8)):
            e = {"type": rng.choice(kinds)}
            if rng.random() < 0.8:
                e["n"] = rng.choice([1, 2, 3, 0, "2", True])
            if rng.random() < 0.5:
                e["mode"] = rng.choice(["const", "x"])
            els[rng.choice([f"e{i}", f"{i}bad", f"e{i}"])] = e
        ids = list(els) + ["zz"]
        wires = [(rng.choice(ids), rng.choice(ids), rng.choice([0, 1, 5, -1, "0"]))
                 for _ in range(rng.randint(0, 10))]
        for h in check_design(els, wires):
            assert h.gravedad in ("error", "aviso", "info") and h.mensaje


def test_integracion_con_digital_design():
    d = DigitalDesign()
    a, b = d.add_input(), d.add_input()
    x = d.add_gate("AND")
    d.connect(a, x, 0)
    found = d.drc()
    assert rules(found) == ["DRC-01", "DRC-02b"]
    d.connect(b, x, 1)
    assert d.drc() == ()
    # Ida y vuelta por digital-design/1 conserva el resultado del DRC.
    assert DigitalDesign.from_json(d.to_json()).drc() == ()
    doc = json.loads(d.to_json())
    doc["wires"].append([a, x, 1])  # dos fuentes en el pin 1, editado a mano
    assert "DRC-03" in rules(check_design(doc["elements"], [tuple(w) for w in doc["wires"]]))

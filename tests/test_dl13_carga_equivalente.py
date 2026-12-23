"""DL-13 (R6): ``from_json`` dejó de recorrer la lista de cables entera por cada elemento.

Comprobación diferencial: el resultado (elementos, cables y su orden, o el error) debe ser
el mismo que con el algoritmo anterior, reproducido aquí con la API pública del editor
(``_revalidar`` sobre todos los cables y luego ``connect`` uno a uno). Casos: diseños de
ejemplo de los tests, cables a pines que una aridad menor elimina, uniones/separadores que
recortan cables al fijar la anchura, cables duplicados a un mismo pin y diseños aleatorios.
No prueba la equivalencia para todo diseño posible: solo para los generados aquí.
"""
from __future__ import annotations

import json
import random

import pytest

from academic_core.application.digital_design import DigitalDesign, _bad
from academic_core.errors import ValidationError


def _antiguo(texto: str):
    """El algoritmo anterior: ``_revalidar`` con todos los cables, después ``connect``."""
    doc = json.loads(texto)
    d = DigitalDesign(str(doc["name"])[:64])
    for eid, e in doc["elements"].items():
        d.elements[eid] = dict(e)
    d.wires = [(str(s), str(t), int(p)) for s, t, p in doc["wires"]]
    d._revalidar(list(d.elements))
    todos, d.wires = d.wires, []
    vistos = set()
    for s, t, p in todos:
        if (t, p) in vistos:
            raise _bad(f"dos cables llegan al pin {p} de {t}")
        vistos.add((t, p))
        d.connect(s, t, p)
    return d


def _resultado(f, texto):
    try:
        d = f(texto)
    except ValidationError as exc:
        return ("error", str(exc))
    return (d.elements, d.wires)


def _doc(elements, wires, nombre="eq"):
    return json.dumps({"schema": "digital-design/2", "name": nombre,
                       "elements": elements, "wires": wires})


def _aleatorio(rnd: random.Random) -> str:
    el, fuentes, wires = {}, [], []
    for k in range(rnd.randint(2, 6)):
        el[f"in{k}"] = {"type": "INPUT", "x": 0, "y": k, "mode": "const", "start": "0",
                        "period": "1", "step": "1", "count": 1, "states": "H", "value": 0}
        fuentes.append(f"in{k}")
    puertas = []
    for k in range(rnd.randint(1, 12)):
        tipo = rnd.choice(["AND", "OR", "NAND", "NOR", "XOR"])
        el[f"g{k}"] = {"type": tipo, "x": 3, "y": k, "n": rnd.randint(2, 4)}
        puertas.append(f"g{k}")
    for g in puertas:
        for _ in range(rnd.randint(0, 6)):
            src = rnd.choice(fuentes + puertas)
            wires.append([src, g, rnd.randint(0, 5)])   # a veces fuera de la aridad
    return _doc(el, wires)


@pytest.mark.parametrize("semilla", range(150))
def test_aleatorios_igual_que_el_algoritmo_anterior(semilla):
    texto = _aleatorio(random.Random(semilla))
    try:
        _antiguo(texto)
    except ValidationError:
        pass
    assert _resultado(DigitalDesign.from_json, texto) == _resultado(_antiguo, texto)


def test_aridad_menor_quita_los_cables_sobrantes_igual_que_antes():
    el = {"a": {"type": "INPUT", "x": 0, "y": 0, "mode": "const", "start": "0", "period": "1",
                "step": "1", "count": 1, "states": "H", "value": 0},
          "g": {"type": "AND", "x": 1, "y": 0, "n": 2}}
    texto = _doc(el, [["a", "g", 0], ["a", "g", 1], ["a", "g", 3]])
    nuevo = _resultado(DigitalDesign.from_json, texto)
    assert nuevo == _resultado(_antiguo, texto)
    assert nuevo[1] == [("a", "g", 0), ("a", "g", 1)]


def test_dos_cables_al_mismo_pin_falla_igual_que_antes():
    el = {"a": {"type": "INPUT", "x": 0, "y": 0, "mode": "const", "start": "0", "period": "1",
                "step": "1", "count": 1, "states": "H", "value": 0},
          "g": {"type": "AND", "x": 1, "y": 0, "n": 2}}
    texto = _doc(el, [["a", "g", 0], ["a", "g", 0]])
    nuevo = _resultado(DigitalDesign.from_json, texto)
    assert nuevo[0] == "error" and nuevo == _resultado(_antiguo, texto)


def test_ejemplos_de_la_galeria_igual_que_antes():
    """Los ejemplos de la galería (buses, separadores/uniones, biestables, MSI...)."""
    from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
    assert len(EJEMPLOS) >= 5
    tipos = set()
    for e in EJEMPLOS:
        texto = ejemplo(e.id).to_json()
        tipos |= {x["type"] for x in json.loads(texto)["elements"].values()}
        nuevo = _resultado(DigitalDesign.from_json, texto)
        assert nuevo[0] != "error", e.id
        assert nuevo == _resultado(_antiguo, texto), e.id
    print(f"\n{len(EJEMPLOS)} ejemplos; tipos: {sorted(tipos)}")


def test_diseno_de_5000_igual_que_antes():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from test_dl13_rendimiento import _diseno_5000
    texto = _diseno_5000().to_json()
    assert _resultado(DigitalDesign.from_json, texto) == _resultado(_antiguo, texto)

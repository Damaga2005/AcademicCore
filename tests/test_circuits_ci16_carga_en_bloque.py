# SPDX-License-Identifier: MIT
"""CI-16 F12 (2026-11-24): cargar un circuito ya no es cuadrático.

`Circuit.add` rehace el conjunto de referencias en cada pieza (O(n)); los cargadores
(`from_netlist`, `from_storage`, `SchematicDoc.to_circuit`) lo llamaban por cada pieza y abrir
un diseño guardado de 5 000 elementos tardaba 2,6 s (objetivo de §19.3: < 1 s). Ahora usan
`Circuit._add_en_bloque`, que lleva el conjunto. El tiempo está en
`test_circuits_ci16_rendimiento.py` (marca `perf`); aquí se fija que **no cambia nada más**:

* el duplicado (sin distinguir mayúsculas) se sigue rechazando, con el mismo mensaje que `add`;
* el circuito cargado es el mismo que el construido con `add` pieza a pieza (oráculo: el
  camino viejo, que no se ha tocado), comparado por su netlist de almacenamiento.
"""

from __future__ import annotations

import random

import pytest

from academic_core.domain.circuits.circuit import Circuit, CircuitError, Component
from academic_core.domain.circuits.circuits.schematic import SchematicDoc
from academic_core.domain.circuits.units import parse_quantity as q


def _aleatorio(semilla: int, n: int = 60) -> Circuit:
    rnd = random.Random(semilla)
    c = Circuit(f"azar{semilla}")
    c.add(Component("V1", "V", q("5 V"), {"+": "n0", "-": "0"}))
    for i in range(n):
        t = rnd.choice("RCL")
        unidad = {"R": "ohm", "C": "nF", "L": "uH"}[t]
        a, b = rnd.randrange(8), rnd.randrange(8)
        c.add(Component(f"{t}{i + 1}", t, q(f"{rnd.randint(1, 999)} {unidad}"),
                        {"1": f"n{a}", "2": f"n{b}" if b else "0"}, {},
                        {"x": rnd.randint(0, 50) * 2, "y": rnd.randint(0, 50) * 2, "rot": 0}))
    return c


@pytest.mark.parametrize("semilla", range(5))
def test_cargar_da_lo_mismo_que_anadir_pieza_a_pieza(semilla):
    c = _aleatorio(semilla)
    texto = c.to_storage()
    cargado = Circuit.from_storage(texto, c.name)
    a_mano = Circuit(c.name)
    for comp in cargado.components:            # el camino viejo: `add` uno a uno
        a_mano.add(comp)
    a_mano.parametros, a_mano.notes = cargado.parametros, cargado.notes
    assert cargado.to_storage() == a_mano.to_storage() == texto
    assert cargado.nets == a_mano.nets
    doc = SchematicDoc.from_circuit(c, c.name)
    assert SchematicDoc.from_json(doc.to_json()).to_circuit(con_layout=True).to_storage() == texto


def _mensaje_de_add(ref_dup: str) -> str:
    c = Circuit("x")
    c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    with pytest.raises(CircuitError) as e:
        c.add(Component(ref_dup, "R", q("1 kohm"), {"1": "a", "2": "0"}))
    return str(e.value)


def test_duplicado_en_netlist_se_rechaza_como_en_add():
    texto = "* x [engcircuit/7.0]\nR1 a 0 1kohm\nr1 a 0 2kohm\n.end\n"
    with pytest.raises(CircuitError) as e:
        Circuit.from_netlist(texto)
    assert str(e.value) == _mensaje_de_add("R1")    # la ref llega ya en mayúsculas


def test_duplicado_en_almacenamiento_con_sobres_se_rechaza():
    c = _aleatorio(0, 3)
    texto = c.to_storage()
    linea = next(ln for ln in texto.splitlines() if ln.startswith("R") or ln.startswith("C")
                 or ln.startswith("L"))
    roto = texto.replace(linea, linea + "\n" + linea.lower(), 1)
    with pytest.raises(CircuitError, match="duplicate reference"):
        Circuit.from_storage(roto, c.name)


def test_duplicado_en_circuits1_se_rechaza():
    doc = SchematicDoc.from_circuit(_aleatorio(1, 3), "d")
    doc.componentes.append(doc.componentes[-1])
    with pytest.raises(CircuitError, match="duplicate reference"):
        doc.to_circuit()


def test_add_sigue_comprobando_lo_que_se_anade_despues_de_cargar():
    c = Circuit.from_storage(_aleatorio(2, 5).to_storage(), "z")
    with pytest.raises(CircuitError, match="duplicate reference"):
        c.add(Component("v1", "V", q("1 V"), {"+": "a", "-": "0"}))

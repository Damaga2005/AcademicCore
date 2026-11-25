# SPDX-License-Identifier: MIT
"""CI-16 E10: la comprobación «red de resistencias reducible por serie/paralelo» ya no congela.

Al elegir un circuito, la página «Circuitos» llama a `analyze_circuit`, que comprueba si la red
de resistencias se reduce por serie y paralelo (`CircuitGraph.is_resistor_network_reducible`).
Antes, cada vuelta reconstruía el grafo entero para quitar **un** nodo: con 5 000 resistencias
en escalera (el tope del editor, E1) tardaba 21 s en el hilo de la interfaz, en cada clic. Ahora
lo hace con una lista de pendientes sobre el grafo simple (124 ms medidos en este contenedor).

Qué comprueba:
- **prueba diferencial** contra el algoritmo anterior (copiado aquí tal cual estaba, como
  oráculo): 4 000 multigrafos aleatorios con bucles, ramas en paralelo, nodos colgantes, nodos
  frontera (fuentes) y componentes no resistivos dan la misma respuesta;
- **casos con respuesta conocida, independientes de los dos algoritmos**: escalera, divisor y
  paralelo (reducibles), el puente de Wheatstone con su fuente y su carga (no reducible), un
  puente sin carga (dos ramas serie en paralelo: reducible), sin resistencias (`False`) y hasta dos
  resistencias (`True`);
- con 5 000 resistencias en escalera, la comprobación tarda menos de 2 s (antes, ~21 s);
- `analyze_circuit` de un circuito de 5 000 componentes, menos de 5 s.

Qué **no** demuestra: que la reducción serie/paralelo sea el criterio correcto de «reducible»
(se conserva el del motor, no se audita); los tiempos son de esta máquina, no del equipo de
referencia; la prueba diferencial cubre grafos de hasta 8 nodos y 14 ramas.
"""

from __future__ import annotations

import random
import time
from collections import defaultdict

import pytest

from academic_core.domain.circuits.structural.elements import (
    CircuitGraph,
    StructuralBranch,
)


def _anterior(branches) -> bool:
    """El algoritmo de antes del cambio (git e26eeeb4), copiado sin tocar: el oráculo."""
    res_branches = []
    for b in branches:
        if b.type == "R":
            res_branches.append((min(b.node1, b.node2), max(b.node1, b.node2), b.ref))
    if not res_branches:
        return False
    if len(res_branches) <= 2:
        return True
    boundary_nodes = set()
    for b in branches:
        if b.type != "R":
            boundary_nodes.add(b.node1)
            boundary_nodes.add(b.node2)
    edges = list(res_branches)
    changed = True
    while changed:
        changed = False
        pair_count = defaultdict(list)
        for u, v, ref in edges:
            if u != v:
                pair_count[(min(u, v), max(u, v))].append(ref)
        new_edges = []
        for (u, v), refs in pair_count.items():
            if len(refs) > 1:
                changed = True
                new_edges.append((u, v, f"({'+'.join(sorted(refs))})"))
            else:
                new_edges.append((u, v, refs[0]))
        edges = new_edges
        node_deg = defaultdict(list)
        for u, v, ref in edges:
            node_deg[u].append((u, v, ref))
            node_deg[v].append((u, v, ref))
        elim_node = None
        for n, inc_edges in sorted(node_deg.items()):
            if n in boundary_nodes:
                continue
            if len(inc_edges) == 2:
                e1, e2 = inc_edges[0], inc_edges[1]
                u1 = e1[0] if e1[1] == n else e1[1]
                u2 = e2[0] if e2[1] == n else e2[1]
                if u1 != u2:
                    elim_node = (n, e1, e2, u1, u2)
                    break
        if elim_node is not None:
            n, e1, e2, u1, u2 = elim_node
            edges.remove(e1)
            edges.remove(e2)
            edges.append((min(u1, u2), max(u1, u2), f"({e1[2]}+{e2[2]})"))
            changed = True
    return len(edges) <= 1


def _grafo(ramas) -> CircuitGraph:
    g = CircuitGraph.__new__(CircuitGraph)
    g.branches = [StructuralBranch(f"{ref}({a}-{b})", ref, tipo, a, b) for ref, tipo, a, b in ramas]
    return g


def _aleatorio(rng):
    nodos = [str(i) for i in range(rng.randint(1, 8))]
    ramas = []
    for k in range(rng.randint(0, 14)):
        tipo = rng.choices(["R", "V", "I", "C", "Q"], weights=[8, 1, 1, 1, 1])[0]
        ramas.append((f"{tipo}{k}", tipo, rng.choice(nodos), rng.choice(nodos)))
    return ramas


def test_misma_respuesta_que_el_algoritmo_anterior():
    rng = random.Random(20261125)
    vistos = {True: 0, False: 0}
    for _ in range(4000):
        ramas = _aleatorio(rng)
        g = _grafo(ramas)
        esperado = _anterior(g.branches)
        assert g.is_resistor_network_reducible() is esperado, ramas
        vistos[esperado] += 1
    assert min(vistos.values()) > 400, vistos          # las dos respuestas, con frecuencia


def _escalera(n):
    return [("V1", "V", "n0", "0")] + [(f"R{i}", "R", f"n{i}", f"n{i + 1}") for i in range(n - 1)] \
        + [(f"R{n}", "R", f"n{n - 1}", "0")]


@pytest.mark.parametrize("ramas,esperado", [
    (_escalera(10), True),
    ([("V1", "V", "a", "0"), ("R1", "R", "a", "b"), ("R2", "R", "b", "0")], True),
    ([("V1", "V", "a", "0")] + [(f"R{i}", "R", "a", "0") for i in range(5)], True),
    # Wheatstone: fuente a-0, puente a-b, a-c, b-0, c-0 y la carga b-c: no hay serie ni paralelo
    ([("V1", "V", "a", "0"), ("R1", "R", "a", "b"), ("R2", "R", "a", "c"),
      ("R3", "R", "b", "0"), ("R4", "R", "c", "0"), ("R5", "R", "b", "c")], False),
    # el mismo puente sin carga sí se reduce: dos ramas serie en paralelo
    ([("V1", "V", "a", "0"), ("R1", "R", "a", "b"), ("R2", "R", "a", "c"),
      ("R3", "R", "b", "0"), ("R4", "R", "c", "0")], True),
    ([("V1", "V", "a", "0"), ("C1", "C", "a", "0")], False),
    ([("R1", "R", "a", "b"), ("R2", "R", "c", "d")], True),
], ids=["escalera", "divisor", "paralelo", "wheatstone", "puente_sin_carga", "sin_R", "dos_R"])
def test_casos_con_respuesta_conocida(ramas, esperado):
    assert _grafo(ramas).is_resistor_network_reducible() is esperado


def test_5000_resistencias_en_menos_de_2_s():
    g = _grafo(_escalera(5000))
    t = time.perf_counter()
    assert g.is_resistor_network_reducible() is True
    assert time.perf_counter() - t < 2.0                # antes, ~21 s


def test_analyze_circuit_de_5000_componentes(tmp_path, monkeypatch):
    monkeypatch.setenv("ACORE_DATA_DIR", str(tmp_path))
    from academic_core.application import AcademicApp
    from academic_core.config import Settings
    core = AcademicApp(Settings.load())
    core.settings.ensure_dirs()
    eng = core.engineering
    eng.create_project("P")
    lineas = ["escalera", "V1 n0 0 10"] + [f"R{i} n{i} n{i + 1} 1k" for i in range(4998)] \
        + ["R5000 n4998 0 1k", ".end"]
    nombre, _ = eng.importar_spice("P", "\n".join(lineas) + "\n")
    c = eng.repo.load_circuit("P", nombre)
    assert len(c.components) == 5000
    t = time.perf_counter()
    eng.analyze_circuit(c)
    assert time.perf_counter() - t < 5.0

# SPDX-License-Identifier: MIT
"""CI-6 §8.15: los cambios de rendimiento no cambian ningún resultado exacto.

Para que el OP de 100 nudos baje de 394 ms se cambiaron algoritmos, no la
aritmética (todo sigue en `Fraction`). Cada cambio se contrasta aquí con una
referencia que **no** comparte el algoritmo:

- `solve_exact` (eliminación dispersa, pivote por número de no nulos) frente
  a `solve_exact_denso` (el Gauss-Jordan denso original) en sistemas
  aleatorios, singulares, inconsistentes y con ceros en la diagonal: misma
  solución exacta, mismo estado y mismo rango.
- `canonicos.gauss` (ahora disperso, pivote de mayor módulo) frente a
  `solve_exact_denso`, y su error de sistema singular.
- el plan de reducción serie/paralelo (ahora incremental) frente a la
  implementación original, copiada aquí como oráculo: **la misma secuencia
  de fusiones** (nombres, orden y valores), porque de ella salen los pasos.
- la memoria del último plan no reutiliza un plan viejo si cambia el circuito.

Límites: las pruebas aleatorias son muestras (semillas fijas), no una
demostración; el oráculo del plan es el código anterior, así que prueba que
el comportamiento no cambió, no que el anterior fuera correcto.
"""

from __future__ import annotations

import random
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.canonicos import gauss
from academic_core.domain.circuits.circuits import metodo_reduccion as MR
from academic_core.domain.circuits.mna.linear import (
    LinearSolveStatus, solve_exact, solve_exact_denso,
)
from academic_core.domain.circuits.units import parse_quantity as q


def _aleatoria(rng: random.Random, n: int, densidad: float, rango: int = 5):
    a = [[Fraction(rng.randint(-rango, rango), rng.randint(1, 4))
          if rng.random() < densidad else Fraction(0) for _ in range(n)]
         for _ in range(n)]
    b = [Fraction(rng.randint(-9, 9), rng.randint(1, 3)) for _ in range(n)]
    return a, b


@pytest.mark.parametrize("semilla", range(40))
def test_disperso_igual_que_denso_en_sistemas_aleatorios(semilla):
    rng = random.Random(semilla)
    n = rng.randint(1, 12)
    a, b = _aleatoria(rng, n, rng.choice([0.2, 0.4, 0.8]))
    d, s = solve_exact_denso(a, b), solve_exact(a, b)
    assert (s.status, s.rank, s.solution) == (d.status, d.rank, d.solution)


@pytest.mark.parametrize("semilla", range(25))
def test_disperso_igual_que_denso_en_singulares_e_inconsistentes(semilla):
    """Filas combinación lineal de otras: rango deficiente; con el término
    independiente coherente es SINGULAR, con uno roto es INCONSISTENT."""
    rng = random.Random(1000 + semilla)
    n = rng.randint(2, 9)
    a, b = _aleatoria(rng, n, 0.6)
    i, j, k = rng.randrange(n), rng.randrange(n), rng.randrange(n)
    ca, cb = Fraction(rng.randint(-3, 3)), Fraction(rng.randint(-3, 3))
    a[k] = [ca * x + cb * y for x, y in zip(a[i], a[j])] if k not in (i, j) else a[k]
    if k not in (i, j):
        b[k] = ca * b[i] + cb * b[j] + (Fraction(rng.choice([0, 1])))
    d, s = solve_exact_denso(a, b), solve_exact(a, b)
    assert (s.status, s.rank, s.solution) == (d.status, d.rank, d.solution)


def test_casos_degenerados_conocidos():
    cero = [[Fraction(0)] * 3 for _ in range(3)]
    assert solve_exact(cero, [Fraction(0)] * 3).status is LinearSolveStatus.SINGULAR
    assert solve_exact(cero, [Fraction(0), Fraction(1), Fraction(0)]).status \
        is LinearSolveStatus.INCONSISTENT
    # diagonal nula: obliga a pivotar fuera de la diagonal
    a = [[Fraction(0), Fraction(1)], [Fraction(1), Fraction(0)]]
    assert solve_exact(a, [Fraction(2), Fraction(3)]).solution == (3, 2)
    assert solve_exact([], []).status is LinearSolveStatus.UNIQUE
    with pytest.raises(ValueError):
        solve_exact([[Fraction(1), Fraction(2)]], [Fraction(1)])
    # admite enteros y Decimal como el denso
    assert solve_exact([[2]], [1]).solution == (Fraction(1, 2),)


def test_no_modifica_las_entradas():
    a = [[Fraction(2), Fraction(1)], [Fraction(1), Fraction(3)]]
    b = [Fraction(1), Fraction(2)]
    copia = ([fila[:] for fila in a], b[:])
    solve_exact(a, b)
    assert (a, b) == copia


@pytest.mark.parametrize("semilla", range(30))
def test_gauss_de_ci1_igual_que_el_denso(semilla):
    rng = random.Random(2000 + semilla)
    n = rng.randint(1, 10)
    a, b = _aleatoria(rng, n, 0.5)
    d = solve_exact_denso(a, b)
    if d.status is LinearSolveStatus.UNIQUE:
        assert tuple(gauss(a, b)) == d.solution
    else:
        with pytest.raises(ZeroDivisionError):
            gauss(a, b)


# ---------------------------------------------------------------------------
# el plan de reducción: oráculo = la implementación anterior (2026-11-12)
# ---------------------------------------------------------------------------


def _plan_original(circuito):
    fuentes_v = [c for c in circuito.components if c.type.upper() == "V"]
    fuentes_i = [c for c in circuito.components if c.type.upper() == "I"]
    otros = [c for c in circuito.components if c.type.upper() not in ("R", "V", "I")]
    if otros or len(fuentes_v) + len(fuentes_i) != 1:
        return None
    fuente = (fuentes_v + fuentes_i)[0]
    vivas = {}
    for c in circuito.components:
        if c.type.upper() == "R":
            redes = [c.pins["1"], c.pins["2"]]
            if redes[0] == redes[1]:
                return None
            vivas[c.ref.upper()] = (redes[0], redes[1], Fraction(c.value.to_base()))
    if not vivas:
        return None
    fusiones = []
    contador = [0]

    def nueva():
        contador[0] += 1
        return f"REQ{contador[0]}"

    terminales = set(fuente.pins.values())
    while len(vivas) > 1:
        adj = {}
        for ref, (a, b, _v) in vivas.items():
            adj.setdefault(a, []).append((b, ref))
            adj.setdefault(b, []).append((a, ref))
        hecho = False
        for nudo in sorted(adj):
            if nudo in terminales or len(adj[nudo]) != 2:
                continue
            (a, r1), (b, r2) = adj[nudo]
            if a == b:
                continue
            e1, e2 = vivas.pop(r1), vivas.pop(r2)
            total = e1[2] + e2[2]
            nombre = nueva()
            xa = e1[1] if e1[0] == nudo else e1[0]
            xb = e2[1] if e2[0] == nudo else e2[0]
            vivas[nombre] = (xa, xb, total)
            fusiones.append(("serie", nombre, r1, r2, nudo, xa, xb, total))
            hecho = True
            break
        if hecho:
            continue
        pares = {}
        for ref, (a, b, _v) in vivas.items():
            pares.setdefault(tuple(sorted((a, b))), []).append(ref)
        for (a, b), refs in sorted(pares.items()):
            if len(refs) >= 2:
                r1, r2 = refs[0], refs[1]
                v1, v2 = vivas.pop(r1), vivas.pop(r2)
                total = v1[2] * v2[2] / (v1[2] + v2[2])
                nombre = nueva()
                vivas[nombre] = (a, b, total)
                fusiones.append(("paralelo", nombre, r1, r2, "", a, b, total))
                hecho = True
                break
        if not hecho:
            return None
    return fuente.ref, fusiones


def _como_tuplas(plan):
    if plan is None:
        return None
    fuente, fus = plan
    return fuente.ref, [(f.kind, f.nuevo, f.r1, f.r2, f.medio, f.x, f.y, f.valor)
                        for f in fus]


def _red_aleatoria(rng: random.Random) -> Circuit:
    n = rng.randint(2, 9)
    c = Circuit(f"red{rng.random()}")
    c.add(Component("V1", "V", q("1 V"), {"+": "n1", "-": "0"}))
    nudos = ["0"] + [f"n{i}" for i in range(1, n)]
    for k in range(rng.randint(1, 14)):
        a, b = rng.sample(nudos, 2)
        c.add(Component(f"R{k + 1}", "R", q(f"{rng.randint(1, 9)} kohm"),
                        {"1": a, "2": b}))
    return c


@pytest.mark.parametrize("semilla", range(120))
def test_plan_incremental_igual_que_el_original(semilla):
    c = _red_aleatoria(random.Random(3000 + semilla))
    MR._ULTIMO_PLAN = (None, None)
    assert _como_tuplas(MR._plan_reduccion(c)) == _plan_original(c)


def test_plan_de_la_escalera_de_100_igual_que_el_original():
    c = Circuit("escalera")
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}))
    for i in range(100):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        c.add(Component(f"R{1000 + i}", "R", q("10 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    MR._ULTIMO_PLAN = (None, None)
    assert _como_tuplas(MR._plan_reduccion(c)) == _plan_original(c)


def test_la_memoria_del_plan_no_reutiliza_un_circuito_cambiado():
    def red(r2: str) -> Circuit:
        c = Circuit("div")
        c.add(Component("V1", "V", q("10 V"), {"+": "a", "-": "0"}))
        c.add(Component("R1", "R", q("1 kohm"), {"1": "a", "2": "b"}))
        c.add(Component("R2", "R", q(r2), {"1": "b", "2": "0"}))
        return c
    p1 = MR._plan_reduccion(red("1 kohm"))
    p2 = MR._plan_reduccion(red("3 kohm"))
    assert p1[1][-1].valor == 2000 and p2[1][-1].valor == 4000
    # misma estructura en otro objeto: se reutiliza, y da lo mismo
    assert MR._plan_reduccion(red("3 kohm")) is p2

# SPDX-License-Identifier: MIT
"""CI-16 F1–F5: mide los cinco objetivos de motor de §19.3 con los motores reales.

Uso: ``PYTHONPATH=src python tools/ci16_mide_motor.py [F1 F2 …]``. Imprime, por fila, el mejor
de las repeticiones, el tamaño real del circuito y si cumple. Mide **esta** máquina, no el
equipo de referencia del spec. No relaja ningún objetivo.

| Fila | §19.3 | Qué se resuelve aquí |
|---|---|---|
| F1 | MNA DC de 200 nodos con lineales, < 100 ms | `corre(OP)` en una escalera R de 200 nodos y en una rejilla 10×20 |
| F2 | MNA DC no lineal de 50 transistores, < 1 s | `corre(OP)` con 50 etapas BJT en emisor común (polarización por divisor) |
| F3 | Barrido AC de 1 000 puntos, 100 nodos, < 1 s | `corre(AC)` de una escalera RC de 100 nodos en 1 000 frecuencias |
| F4 | Transitorio de 100 000 pasos, 30 nodos, < 3 s | `corre(TRAN)` de una escalera RC de 30 nodos, h = 10 ns hasta 1 ms |
| F5 | Monte Carlo de 1 000 muestras, < 5 s con progreso | `corre(MC)` en continua de una escalera de 50 nodos con 5 resistencias variables |
"""

from __future__ import annotations

import sys
import time
from decimal import Decimal as D

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.units import parse_quantity as q

OBJETIVO = {"F1": 0.100, "F2": 1.0, "F3": 1.0, "F4": 3.0, "F5": 5.0}


def mejor(fun, repeticiones=3):
    t = float("inf")
    r = None
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        r = fun()
        t = min(t, time.perf_counter() - t0)
    return t, r


def nodos(c: Circuit) -> int:
    return len({n for comp in c.components for n in comp.pins.values()} - {"0"})


def escalera_r(n: int) -> Circuit:
    c = Circuit(f"escalera{n}")
    c.add(Component("V1", "V", q("10 V"), {"+": "n0", "-": "0"}))
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        c.add(Component(f"R{1000 + i}", "R", q("10 kohm"), {"1": f"n{i + 1}", "2": "0"}))
    return c


def rejilla_r(f: int, k: int) -> Circuit:
    c = Circuit(f"rejilla{f}x{k}")
    c.add(Component("V1", "V", q("5 V"), {"+": "g0_0", "-": "0"}))
    c.add(Component("I1", "I", q("1 mA"), {"+": "0", "-": f"g{f - 1}_{k - 1}"}))
    n = 0
    for a in range(f):
        for b in range(k):
            if b + 1 < k:
                n += 1
                c.add(Component(f"R{n}", "R", q("1 kohm"), {"1": f"g{a}_{b}", "2": f"g{a}_{b + 1}"}))
            if a + 1 < f:
                n += 1
                c.add(Component(f"R{n}", "R", q("2.2 kohm"), {"1": f"g{a}_{b}", "2": f"g{a + 1}_{b}"}))
            if (a + b) % 3 == 0:
                n += 1
                c.add(Component(f"R{n}", "R", q("47 kohm"), {"1": f"g{a}_{b}", "2": "0"}))
    return c


def _corre(c, tipo, params=None):
    from academic_core.domain.circuits.circuits.simulacion import Analisis, corre
    return corre(c, Analisis(tipo, params or {}))


def f1():
    """`corre(OP)`, lo que ejecuta la simulación (sellado de CI-1 con pasos, exacto)."""
    filas = []
    for c in (escalera_r(200), rejilla_r(10, 20)):
        t, r = mejor(lambda c=c: _corre(c, "OP"))
        filas.append((f"{c.name} (corre OP)", nodos(c), t, str(r.medidas.get("motor", "exacto"))))
    return filas


def etapas_bjt(n: int) -> Circuit:
    c = Circuit(f"bjt{n}")
    c.add(Component("V1", "V", q("12 V"), {"+": "vcc", "-": "0"}))
    for i in range(n):
        c.add(Component(f"R{4 * i + 1}", "R", q("47 kohm"), {"1": "vcc", "2": f"b{i}"}))
        c.add(Component(f"R{4 * i + 2}", "R", q("10 kohm"), {"1": f"b{i}", "2": "0"}))
        c.add(Component(f"R{4 * i + 3}", "R", q("4.7 kohm"), {"1": "vcc", "2": f"c{i}"}))
        c.add(Component(f"R{4 * i + 4}", "R", q("1 kohm"), {"1": f"e{i}", "2": "0"}))
        c.add(Component(f"Q{i + 1}", "Q", None, {"C": f"c{i}", "B": f"b{i}", "E": f"e{i}"},
                        {"Is": q("1e-16 A"), "Bf": q("100"), "Br": q("1"), "Nf": q("1"),
                         "Nr": q("1"), "Vt": q("25.85 mV"), "polarity": "NPN"}))
    return c


def f2():
    c = etapas_bjt(50)
    t, r = mejor(lambda: _corre(c, "OP"), 1)
    return [(f"{c.name} (corre OP, Newton)", nodos(c), t, str(r.medidas.get("motor", "exacto")))]


def escalera_rc(n: int, escalon: bool = False) -> Circuit:
    c = Circuit(f"rc{n}")
    onda = ({"wave": {"type": "step", "v1": q("0 V"), "v2": q("1 V"), "t0": D(0)}}
            if escalon else {})
    c.add(Component("V1", "V", q("1 V"), {"+": "n0", "-": "0"}, onda, {}))
    for i in range(n):
        c.add(Component(f"R{i + 1}", "R", q("1 kohm"), {"1": f"n{i}", "2": f"n{i + 1}"}))
        c.add(Component(f"C{i + 1}", "C", q("1 nF"), {"1": f"n{i + 1}", "2": "0"}))
    return c


def f3():
    c = escalera_rc(100)
    a = {"f1": "10", "f2": "1e7", "n": 1000, "fuente": "V1", "entrada": "n0", "salida": "n100"}
    t, r = mejor(lambda: _corre(c, "AC", a))
    return [(f"{c.name} (corre AC, {len(r.puntos)} puntos)", nodos(c), t,
             str(r.medidas.get("motor")))]


def f4():
    c = escalera_rc(30, escalon=True)
    a = {"mira": "n30", "tstop": "1e-3", "h": "1e-8"}
    t, r = mejor(lambda: _corre(c, "TRAN", a), 1)
    return [(f"{c.name} (corre TRAN, {len(r.puntos) - 1} pasos)", nodos(c), t,
             str(r.medidas.get("motor")))]


def f5():
    filas = []
    c = escalera_r(50)
    vars_ = {f"R{i + 1}": {"tipo": "uniforme", "min": 990, "max": 1010} for i in range(5)}
    a = {"vars": vars_, "n": 1000, "semilla": 1, "mira": ["n50"]}
    t, r = mejor(lambda: _corre(c, "MC", a), 1)
    filas.append((f"{c.name} (corre MC DC, {r.medidas.get('n')} muestras)", nodos(c), t,
                  str(r.medidas.get("motor"))))
    return filas


MIDE = {"F1": f1, "F2": f2, "F3": f3, "F4": f4, "F5": f5}


def main(argv):
    filas = argv or sorted(MIDE)
    malas = 0
    for fila in filas:
        try:
            medidas = MIDE[fila]()
        except Exception as exc:  # noqa: BLE001 — se informa, no se esconde
            print(f"{fila}: ERROR {type(exc).__name__}: {exc}")
            malas += 1
            continue
        for nombre, n, t, estado in medidas:
            ok = t < OBJETIVO[fila]
            malas += not ok
            print(f"{fila} {nombre}: {n} nodos, {t * 1000:.0f} ms (objetivo < "
                  f"{OBJETIVO[fila] * 1000:.0f} ms) estado={estado} -> "
                  f"{'cumple' if ok else 'NO cumple'}", flush=True)
    return 1 if malas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

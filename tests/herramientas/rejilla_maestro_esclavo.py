# SPDX-License-Identifier: MIT
"""Recorrido exhaustivo de la rejilla de retardos {1, 2, 3}^9 del JK maestro-esclavo de
puertas (DL-8b), con el motor de eventos de DL-5, contra el modelo de retardo nulo.

Uso: ``PYTHONPATH=src python tests/herramientas/rejilla_maestro_esclavo.py [secuencias]``.
Para cada asignación de retardos (inversor de CLK y las ocho NAND) cuenta cuántas de las
secuencias aleatorias (semilla fija) dan un Q distinto, y separa las asignaciones según la
condición C: el pulso que llega a las puertas de entrada del esclavo cuando sube CLK
(inv − camino del maestro) es más corto que el retardo inercial de esa puerta, por los dos
lados. No es una prueba de pytest (tarda minutos); el resultado está en DIGITAL_DL8_MATRIX.
"""

from __future__ import annotations

import itertools
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_dl8b_secuencial import _jk_ms_con_retardos

from academic_core.domain.digital.seq import biestables as B

PUERTAS = ("inv", "ga", "gb", "gm", "gmn", "gc", "gd", "gq", "gqn")


def condicion_c(r: dict) -> bool:
    return r["inv"] - (r["ga"] + r["gm"]) < r["gc"] and r["inv"] - (r["gb"] + r["gmn"]) < r["gd"]


def main(n_sec: int = 100) -> None:
    rng = random.Random(11)
    secs = []
    for _ in range(n_sec):
        ms = [(0, 0, 0)]
        for _ in range(10):
            ms.append((rng.randint(0, 1), rng.randint(0, 1), 1 - ms[-1][2]))
        secs.append((ms, [str(x["Q"]) for x in B.maestro_esclavo_jk(ms)]))
    cuenta = {True: [0, 0], False: [0, 0]}          # C → [asignaciones, con carrera]
    carreras = []
    for k in itertools.product((1, 2, 3), repeat=len(PUERTAS)):
        r = dict(zip(PUERTAS, k, strict=True))
        c = condicion_c(r)
        m = sum(nulo != _jk_ms_con_retardos(ms, 60, r) for ms, nulo in secs)
        cuenta[c][0] += 1
        if m:
            cuenta[c][1] += 1
            carreras.append((k, m))
    print(f"secuencias por asignación: {n_sec}")
    print(f"cumplen C: {cuenta[True][0]}, con carrera: {cuenta[True][1]}")
    print(f"no cumplen C: {cuenta[False][0]}, con carrera: {cuenta[False][1]}")
    for k, m in carreras:
        print("carrera", dict(zip(PUERTAS, k, strict=True)), m)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 100)

# SPDX-License-Identifier: MIT
"""Recorrido exhaustivo de la rejilla de retardos {1, 2, 3}^10 del D maestro-esclavo de puertas
(DL-8b: inversor de CLK, inversor de D y dos latches D de cuatro NAND) en el motor de eventos
de DL-5.

Uso: ``PYTHONPATH=src python tests/herramientas/rejilla_maestro_esclavo_d.py [secuencias]``.

Para cada asignación comprueba, con las mismas secuencias aleatorias (semilla fija):

1. D estable medio periodo antes y después de cada flanco: Q igual que el modelo de retardo
   nulo (``biestables.maestro_esclavo_d``).
2. Cota de hold: si D cambia ``h`` después del flanco con h >= inv (el maestro ya está
   cerrado: NAND con un 0), se captura el valor viejo. Se prueba en h = inv, inv + 1/2,
   inv + 2 y 10.
3. Cota de setup: si D cambia ``s`` antes del flanco con s >= max(g1 + g3 + g4,
   invd + g2 + g4 + g3) − inv (el maestro se asienta, realimentación incluida, antes de que
   llegue CLK' = 0), se captura el valor nuevo. Se prueba en s = cota, cota + 1/2, cota + 2
   y 10 (con s >= 1/4).

Con ``--minimos`` (``... rejilla_maestro_esclavo_d.py 3 --minimos``) mide además, en pasos de
1/2 desde 0 hasta cada cota, el **mínimo empírico**: el menor valor desde el que todos los
puntos de la rejilla hasta la cota capturan bien. Es una cota inferior del requisito real
(solo se miran esas secuencias y esos puntos), así que ``cota − mínimo`` mide cuánto margen
de más puede dar la cota, no cuánto da con certeza.

Con ``--exactos [fichero.csv]`` calcula la **ventana exacta** de cada asignación
(``seq.maestro_esclavo.ventana_d_maestro_esclavo``, barriendo hasta la mayor cota + 1) y
reparte cota − mínimo exacto; con fichero, guarda una fila por asignación.

No es una prueba de pytest (tarda minutos). El resultado está en DIGITAL_DL8_MATRIX.
"""

from __future__ import annotations

import itertools
import random
import sys
from decimal import Decimal as D
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from test_dl8b_secuencial import _d_ms_con_retardos

from academic_core.domain.digital.seq import biestables as B

PUERTAS = ("inv", "invd", "g1", "g2", "g3", "g4", "g5", "g6", "g7", "g8")
T = 60


def cota_hold(r: dict) -> D:
    return D(r["inv"])


def cota_setup(r: dict) -> D:
    asentado = max(r["g1"] + r["g3"] + r["g4"], r["invd"] + r["g2"] + r["g4"] + r["g3"])
    return max(D(asentado - r["inv"]), D(1) / 4)


def referencia(ms, despues: bool) -> list[str]:
    """Biestable D ideal de flanco de subida: captura el D anterior si el cambio llega
    después del flanco."""
    q, out = 0, []
    for i, (d, c) in enumerate(ms):
        if i and c == 1 and ms[i - 1][1] == 0:
            q = ms[i - 1][0] if despues else d
        out.append(str(q))
    return out


def secuencias(n: int) -> list:
    rng = random.Random(17)
    out = []
    for _ in range(n):
        ms = [(0, 0)]
        for _ in range(12):
            ms.append((rng.randint(0, 1), 1 - ms[-1][1]))
        out.append(ms)
    return out


SECS: list = []


def _inicia(n: int) -> None:
    SECS[:] = secuencias(n)


def comprobar(k: tuple) -> tuple:
    r = dict(zip(PUERTAS, k, strict=True))
    estable = all(_d_ms_con_retardos(ms, T, r) == [str(x["Q"]) for x in B.maestro_esclavo_d(ms)]
                  for ms in SECS)
    ch, cs = cota_hold(r), cota_setup(r)
    hold = all(_d_ms_con_retardos(ms, T, r, desfase_d=D(T) / 2 + h) == referencia(ms, True)
               for h in (ch, ch + D("0.5"), ch + 2, D(10)) for ms in SECS)
    setup = all(_d_ms_con_retardos(ms, T, r, desfase_d=D(T) / 2 - s) == referencia(ms, False)
                for s in (cs, cs + D("0.5"), cs + 2, D(10)) for ms in SECS)
    return k, estable, hold, setup


def _minimo(r: dict, cota: D, despues: bool) -> D:
    pasos = [D(i) / 2 for i in range(int(cota * 2) + 1)]
    if pasos[-1] != cota:
        pasos.append(cota)
    minimo = cota
    for x in reversed(pasos):
        off = D(T) / 2 + x if despues else D(T) / 2 - x
        if despues is False and x == 0:
            break                              # cambio en el mismo flanco: no es setup
        if all(_d_ms_con_retardos(ms, T, r, desfase_d=off) == referencia(ms, despues)
               for ms in SECS):
            minimo = x
        else:
            break
    return minimo


def minimos(k: tuple) -> tuple:
    r = dict(zip(PUERTAS, k, strict=True))
    ch, cs = cota_hold(r), cota_setup(r)
    return k, ch, _minimo(r, ch, True), cs, _minimo(r, cs, False)


def main_minimos(n_sec: int) -> None:
    from collections import Counter
    combos = list(itertools.product((1, 2, 3), repeat=len(PUERTAS)))
    gh, gs = Counter(), Counter()
    with Pool(4, initializer=_inicia, initargs=(n_sec,)) as pool:
        for _k, ch, mh, cs, ms in pool.imap_unordered(minimos, combos, chunksize=64):
            gh[ch - mh] += 1
            gs[cs - ms] += 1
    print(f"asignaciones: {len(combos)}; secuencias: {n_sec}; paso 1/2")
    print("hold: cota − mínimo empírico →", dict(sorted(gh.items())))
    print("setup: cota − mínimo empírico →", dict(sorted(gs.items())))


def exacta(k: tuple) -> tuple:
    from academic_core.domain.digital.seq import maestro_esclavo as ME
    r = dict(zip(PUERTAS, k, strict=True))
    tope = max(cota_hold(r), cota_setup(r)) + 1
    v = ME.ventana_d_maestro_esclavo(r, tope)
    return k, v


def main_exactos(fichero: str | None) -> None:
    from collections import Counter
    combos = list(itertools.product((1, 2, 3), repeat=len(PUERTAS)))
    gh, gs, filas = Counter(), Counter(), []
    with Pool(4) as pool:
        for k, v in pool.imap_unordered(exacta, combos, chunksize=64):
            assert v.setup <= v.cota_setup and v.hold <= v.cota_hold, (k, v)
            gh[(v.cota_hold - v.hold, v.hold_incluido)] += 1
            gs[(v.cota_setup - v.setup, v.setup_incluido)] += 1
            filas.append((*k, v.setup, int(v.setup_incluido), v.hold, int(v.hold_incluido)))
    print(f"asignaciones: {len(combos)}; ventana exacta (4 contextos, paso G/2)")
    print("hold: (cota − mínimo, incluido) →", dict(sorted(gh.items())))
    print("setup: (cota − mínimo, incluido) →", dict(sorted(gs.items())))
    if fichero:
        with open(fichero, "w") as f:
            f.write(",".join(PUERTAS) + ",setup,setup_incluido,hold,hold_incluido\n")
            f.writelines(",".join(str(x) for x in fila) + "\n" for fila in sorted(filas))


def main(n_sec: int = 6) -> None:
    combos = list(itertools.product((1, 2, 3), repeat=len(PUERTAS)))
    malos = {"estable": [], "hold": [], "setup": []}
    with Pool(4, initializer=_inicia, initargs=(n_sec,)) as pool:
        for k, e, h, s in pool.imap_unordered(comprobar, combos, chunksize=64):
            for nombre, v in (("estable", e), ("hold", h), ("setup", s)):
                if not v:
                    malos[nombre].append(k)
    print(f"asignaciones: {len(combos)}; secuencias por asignación: {n_sec}")
    for nombre, lista in malos.items():
        print(f"{nombre}: {len(combos) - len(lista)} bien, {len(lista)} mal")
        for k in lista[:20]:
            print("  ", dict(zip(PUERTAS, k, strict=True)))


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 6
    if "--exactos" in sys.argv:
        i = sys.argv.index("--exactos")
        main_exactos(sys.argv[i + 1] if len(sys.argv) > i + 1 else None)
    else:
        (main_minimos if "--minimos" in sys.argv else main)(n)

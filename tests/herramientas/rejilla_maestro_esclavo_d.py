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
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 6)

# SPDX-License-Identifier: MIT
"""DL-12: ¿hay funciones con dos sumas de productos de literales mínimos y distinto número
de términos? (fuera de pytest; un corrector que comparase solo literales las aceptaría).

Búsqueda exhaustiva independiente del motor: implicantes primos por enumeración de los
3^n cubos (no Quine-McCluskey) y todas las coberturas por ramificación (la de menos
literales siempre es de primos: un cubo no primo se agranda a uno primo con menos
literales). Para cada par (función, indiferentes) se recogen los números de términos de
las coberturas con el mínimo de literales; hay empate si son más de uno.

Uso: ``python tests/herramientas/empates_minima_4v.py [--sin-indiferentes] [procesos]``.
Resultado (2026-12-06): sin indiferentes, 0 de 65 534 funciones (1,8 s); con
indiferentes, 1920 de los 3^16 pares (unos 20 min con 4 procesos). Primer ejemplo:
Σm(2, 6, 7) + d(0, 3, 4, 5, 8, 9, 10, 12, 13, 14, 15): «A'C» y «D' + B».
"""

from __future__ import annotations

import itertools
import multiprocessing as mp
import sys

N = 4
TODO = (1 << (1 << N)) - 1
CUBOS = []
for _c in itertools.product((0, 1, 2), repeat=N):          # 2 = variable ausente
    _ms = 0
    for _m in range(1 << N):
        if all(_c[i] == 2 or ((_m >> (N - 1 - i)) & 1) == _c[i] for i in range(N)):
            _ms |= 1 << _m
    CUBOS.append((_ms, sum(x != 2 for x in _c), _c))


def analiza(f: int, dc: int = 0):
    """(mínimo de literales, números de términos de las coberturas con ese mínimo)."""
    on = f | dc
    imp = [x for x in CUBOS if x[0] & ~on == 0 and x[0] & f]
    primos = [x for x in imp if not any(y[0] != x[0] and y[0] & x[0] == x[0] for y in imp)]
    best, terms = [10 ** 9], set()

    def rec(unc, lits, t):
        if lits > best[0]:
            return
        if unc == 0:
            if lits < best[0]:
                best[0] = lits
                terms.clear()
            terms.add(t)
            return
        m = unc & -unc
        for ms, lit, _c in primos:
            if ms & m:
                rec(unc & ~ms, lits + lit, t + 1)
    rec(f, 0, 0)
    return best[0], terms


def trozo(f: int):
    out, resto = [], TODO & ~f
    dc = resto
    while True:
        if f and (f | dc) != TODO:
            b, t = analiza(f, dc)
            if len(t) > 1:
                out.append((f, dc, b, sorted(t)))
        if dc == 0:
            break
        dc = (dc - 1) & resto
    return f, out


def main() -> int:
    args = sys.argv[1:]
    if "--sin-indiferentes" in args:
        n = sum(len(analiza(f)[1]) > 1 for f in range(1, TODO))
        print("empates sin indiferentes:", n)
        return 0
    procesos = int(args[0]) if args else 4
    tot, ej = 0, []
    with mp.Pool(procesos) as p:
        for _f, o in p.imap_unordered(trozo, range(1 << (1 << N)), chunksize=64):
            tot += len(o)
            ej += o[:1]
    print("empates con indiferentes:", tot, sorted(ej)[:3])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

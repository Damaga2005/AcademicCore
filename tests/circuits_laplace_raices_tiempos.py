# SPDX-License-Identifier: MIT
"""Mide lo que tarda la suma sobre raíces (L8) según el grado del factor.

No es una prueba (no lo recoge pytest): `python tests/circuits_laplace_raices_tiempos.py`
imprime una tabla Markdown. Los tiempos son de la máquina donde se ejecute y
de una sola pasada (sin repetir ni promediar): sirven de orden de magnitud, no
de cota de rendimiento.

Familia: D_n(s) = sⁿ + 3s + 1, N = s + 2 (un solo factor libre de cuadrados de
grado n; no hace falta que sea irreducible). Columnas:

* `formula`: `fracciones_parciales` (Yun + coeficientes de Laurent exactos +
  identidad de la traza);
* `modos`: raíces certificadas (Smith) y momentos `x^{(k)}(0⁺)`;
* `evalua`: un punto (t = 1.7) a 50 cifras;
* `cota`: `cota_error` en ese punto (discos exactos + bolas);
* `err/cota`: el error frente a la suma de residuos de mpmath a 120 cifras,
  dividido por la cota (≤ 1 si la cota cubre el error).
"""

from __future__ import annotations

import decimal
import sys
import time
from decimal import Decimal
from fractions import Fraction as F

import mpmath as mp

from academic_core.domain.circuits.circuits import laplace as L


def _residuos(num, den, t):
    with mp.workdps(120):
        d = [mp.mpf(c.numerator) / c.denominator for c in den]
        n = [mp.mpf(c.numerator) / c.denominator for c in num]
        dd = [c * (len(d) - 1 - i) for i, c in enumerate(d[:-1])]
        tot = mp.mpf(0)
        for r in mp.polyroots(d, maxsteps=2000, extraprec=1500):
            tot += mp.polyval(n, r) / mp.polyval(dd, r) * mp.exp(r * mp.mpf(t))
        return mp.re(tot)


def mide(n: int, t: str = "1.7") -> dict:
    den = (F(1),) + (F(0),) * (n - 2) + (F(3), F(1))
    num = (F(1), F(2))
    t0 = time.perf_counter()
    terms, _ = L.fracciones_parciales(num, den)
    t1 = time.perf_counter()
    bloque = [x.params[0] for x in terms if x.kind == "raices"][0]
    bloque.modos()
    t2 = time.perf_counter()
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        v = bloque.evalua(Decimal(t))
        t3 = time.perf_counter()
        cota = bloque.cota_error(Decimal(t), v)
        t4 = time.perf_counter()
    ref = _residuos(num, den, t)
    with mp.workdps(120):
        err = abs(mp.mpf(str(v)) - ref)
        rel = err / mp.mpf(str(cota)) if cota else mp.inf
    return {"n": n, "formula": t1 - t0, "modos": t2 - t1, "evalua": t3 - t2,
            "cota": t4 - t3, "cota_val": cota, "err_cota": float(rel),
            "prec": bloque.cifras}


def main(grados) -> None:
    print("| grado | formula (s) | modos (s) | evalua (s) | cota (s) | cota | err/cota | prec |")
    print("|---|---|---|---|---|---|---|---|")
    for n in grados:
        r = mide(n)
        print(f"| {r['n']} | {r['formula']:.3f} | {r['modos']:.3f} | {r['evalua']:.4f} | "
              f"{r['cota']:.3f} | {r['cota_val']:.2E} | {r['err_cota']:.6f} | {r['prec']} |",
              flush=True)


if __name__ == "__main__":
    grados = [int(a) for a in sys.argv[1:]] or [3, 4, 6, 8, 12, 16, 20, 24, 32, 40]
    main(grados)

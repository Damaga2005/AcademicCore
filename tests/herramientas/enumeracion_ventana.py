# SPDX-License-Identifier: MIT
"""DL-10: enumeración exhaustiva del modelo de **ventana** tcd/tpd con retardos nulos
mezclados, en un alcance finito declarado (fuera de pytest: tarda decenas de minutos).

``test_dl10_carreras_retardos.py::test_retardos_nulos_mezclados_y_ventana`` lo prueba con
muestras al azar. Aquí se recorre **todo** este alcance:

- los 1296 circuitos de dos biestables de ``test_dos_biestables_exhaustivo``
  (DFF/TFF/JKFF/DLATCH, asc/desc, datos de ``a``, NOT(``a``) o el otro biestable) y sus
  4 estados iniciales;
- la NOT con modelo de ventana, tpd ∈ {0, 1, 2} y tcd ∈ {0, …, tpd} (6 combinaciones). El
  modelo de ventana solo usa tpd = max(tplh, tphl), así que un par asimétrico con el mismo
  máximo da lo mismo;
- cada biestable con retardo simétrico ∈ {0, 1, 2} (9 combinaciones; el 0 mezcla niveles
  delta dentro de un instante);
- todas las historias de (``a``, reloj): su valor inicial y su valor en los instantes
  ``INICIO`` e ``INICIO + 1`` (64). Con retardos ≤ 2, lo que llega de un cambio cae en el
  instante siguiente o en el otro, así que hay coincidencias con el segundo estímulo.

En total 1296 × 4 × 54 × 64 = 17 915 904 simulaciones. Cada una compara la forma de onda
entera (todas las redes, instantes 0..H) del motor (``desde_plano`` + ``Simulador``) con el
modelo de referencia por niveles delta (``_referencia``), o exige que los dos oscilen.

Lo que **no** cubre: retardos > 2, más de dos estímulos, la NOT inercial o de transporte (esos
modelos van en las pruebas por muestras), y la semántica física (ver el docstring de
``test_dl10_carreras_retardos.py``).

Uso: ``PYTHONPATH=src python tests/herramientas/enumeracion_ventana.py [procesos]``.
Imprime los recuentos y sale con 1 al primer contraejemplo (que imprime).
"""

from __future__ import annotations

import itertools
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

RETARDOS = (0, 1, 2)
VENTANAS = tuple((tpd, tcd) for tpd in RETARDOS for tcd in range(tpd + 1))


def _historias(inicio):
    for a0, c0, a1, c1, a2, c2 in itertools.product((0, 1), repeat=6):
        ca = [(t, v) for t, v, w in ((inicio, a1, a0), (inicio + 1, a2, a1)) if v != w]
        cc = [(t, v) for t, v, w in ((inicio, c1, c0), (inicio + 1, c2, c1)) if v != w]
        yield a0, c0, ca, cc


def comprobar(spec):
    import test_dl10_carreras_retardos as R
    c = dict.fromkeys(("simulaciones", "iguales", "oscilan", "x", "coinciden", "nulos"), 0)
    for ini in itertools.product((0, 1), repeat=2):
        for (tpd, tcd), dff in itertools.product(VENTANAS,
                                                 itertools.product(RETARDOS, repeat=2)):
            for a0, c0, ca, cc in _historias(R.INICIO):
                c["simulaciones"] += 1
                try:
                    ref = R._referencia(spec, ini, tpd, dff, ca, cc, a0, c0, "ventana", tcd)
                except R._OscilaRef:
                    ref = "oscila"
                mot = R._motor(spec, ini, tpd, dff, ca, cc, a0, c0, "ventana", 1, tcd)
                caso = [spec, ini, tpd, tcd, dff, a0, c0, ca, cc]
                if ref == "oscila" or mot == "oscila":
                    if ref != mot:
                        return {"contraejemplo": caso + [
                            "modelo oscila" if ref == "oscila" else "motor oscila"]}
                    c["oscilan"] += 1
                    continue
                if mot != ref:
                    return {"contraejemplo": caso + [
                        {k: ("".join(mot[k]), "".join(ref[k])) for k in ref
                         if mot[k] != ref[k]}]}
                c["iguales"] += 1
                c["x"] += any(v in "XU" for k in (0, 1) for v in ref[k][R.INICIO:])
                c["coinciden"] += R._coincidencias(spec, tpd, dff, ca, cc, ref)
                c["nulos"] += 0 in (tpd, *dff)
    return c


def main() -> int:
    from test_dl10_intercambio import _dos_biestables
    procesos = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    t0 = time.time()
    lista = list(_dos_biestables())
    print("circuitos:", len(lista), "| configuraciones de retardo:",
          len(VENTANAS) * len(RETARDOS) ** 2, flush=True)
    total = dict.fromkeys(("circuitos", "simulaciones", "iguales", "oscilan", "x",
                           "coinciden", "nulos"), 0)
    with Pool(procesos) as pool:
        for i, r in enumerate(pool.imap_unordered(comprobar, lista, chunksize=4), 1):
            if "contraejemplo" in r:
                print("CONTRAEJEMPLO:", json.dumps(r["contraejemplo"], default=str),
                      flush=True)
                pool.terminate()
                return 1
            total["circuitos"] += 1
            for k, v in r.items():
                total[k] += v
            if i % 100 == 0:
                print(f"{i}/{len(lista)} ({time.time() - t0:.0f} s)", flush=True)
    print(json.dumps(total), f"{time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

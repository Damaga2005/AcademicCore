# SPDX-License-Identifier: MIT
"""DL-10: enumeración exhaustiva de los circuitos de **tres** biestables (fuera de pytest:
tarda decenas de minutos).

Alcance finito, declarado:

- tres elementos, cada uno DFF, TFF, JKFF o DLATCH, con flanco o nivel asc/desc, y reloj
  común;
- cada pin de dato cableado a la entrada ``a``, a NOT(``a``) o a uno de los otros dos
  elementos (nunca a sí mismo);
- un circuito por clase de equivalencia bajo las 6 permutaciones de los elementos:
  29 848 de 175 616;
- sus 8 estados iniciales;
- **todas** las historias de ``PASOS`` pasos tras el arranque de (``a``, reloj): 16 con un
  paso, 64 con dos.

Como el estado inicial recorre los 8 estados, esto cubre todas las transiciones de un paso
desde todos los estados. La excepción son los latches transparentes al arrancar, cuyo valor
lo fija el lazo y no el valor inicial.

Se compara el simulador del editor con el modelo de referencia de
``tests/test_dl10_intercambio.py`` (``_paso_modelo``), con las mismas afirmaciones que
``test_dos_biestables_exhaustivo``:

1. sin carrera, valor exacto;
2. tras una carrera, un 0/1 del editor es siempre posible;
3. con el estado conocido, un lazo que no tiene ningún punto fijo da ``INVALID_CYCLE``;
4. un error del editor solo se admite tras una carrera.

Además cuenta lo pesimista de la X (``x_un_valor``): las X del editor tras una carrera en
las que el modelo de conjuntos admite **un solo** valor. El modelo de conjuntos es una
sobreaproximación (todos los órdenes, cada biestable por separado), así que en esas el
valor está determinado y la X sobra. Que admita los dos no prueba que los dos se alcancen.

Uso: ``PYTHONPATH=src python tests/herramientas/enumeracion_tres_biestables.py [procesos]
[pasos] [registro]`` (pasos: 1 por defecto). Con ``registro`` (un fichero JSONL), cada
circuito terminado se apunta allí y, si se relanza, los ya apuntados se suman sin repetirlos
(para ejecuciones largas que se interrumpen).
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

TIPOS = ("DFF", "TFF", "JKFF", "DLATCH")
NP = {"DFF": 1, "TFF": 1, "JKFF": 2, "DLATCH": 1}


def _elementos():
    for t in TIPOS:
        for f in ("asc", "desc"):
            for src in itertools.product(("a", "na", 1, 2), repeat=NP[t]):
                yield (t, f, src)


def _absoluto(spec):
    return tuple((t, f, tuple(s if isinstance(s, str) else (i + s) % 3 for s in src))
                 for i, (t, f, src) in enumerate(spec))


def _canonico(spec):
    a = _absoluto(spec)
    mejor = None
    for p in itertools.permutations(range(3)):
        inv = {p[i]: i for i in range(3)}
        n = tuple((a[p[j]][0], a[p[j]][1],
                   tuple(s if isinstance(s, str) else inv[s] for s in a[p[j]][2]))
                  for j in range(3))
        if mejor is None or repr(n) < repr(mejor):
            mejor = n
    return mejor


def circuitos():
    return sorted({_canonico(s) for s in itertools.product(list(_elementos()), repeat=3)},
                  key=repr)


def _construir(spec, ini):
    from academic_core.application.digital_design import DigitalDesign
    d = DigitalDesign("tres")
    a, clk = d.add_input(), d.add_input()
    na = d.add_gate("NOT")
    d.connect(a, na, 0)
    ids = []
    for (t, f, _s), q in zip(spec, ini):
        e = d.add_gate(t)
        d.set_flipflop(e, flanco=f, inicial=q)
        ids.append(e)
    for k, (t, _f, src) in enumerate(spec):
        for p, s in enumerate(src):
            d.connect({"a": a, "na": na}.get(s, ids[s] if isinstance(s, int) else None),
                      ids[k], p)
        d.connect(clk, ids[k], NP[t])
    for e in ids:
        d.connect(e, d.add_output(), 0)
    return d, a, clk


PASOS = 1


def comprobar(spec, pasos=None):
    import test_dl10_intercambio as T

    from academic_core.domain.entities import DomainError
    c = dict.fromkeys(("historias", "exactos", "sanos", "x", "x_un_valor", "lazo_error",
                       "error_tras_carrera", "oscila_tras_carrera"), 0)
    for ini in itertools.product((0, 1), repeat=3):
        d, a, clk = _construir(spec, ini)
        red = T.B.leer_blif(T.diseno_a_blif(d))
        n = PASOS if pasos is None else pasos
        for bits in itertools.product((0, 1), repeat=2 * (n + 1)):
            xs = [{a: bits[2 * k], clk: bits[2 * k + 1]} for k in range(n + 1)]
            c["historias"] += 1
            estado = {k: {el["inicial"]} for k, el in d.elements.items() if el["type"] in NP}
            hubo = False
            try:
                estado, h = T._paso_modelo(d, red, clk, xs[0], xs[0], estado, arranque=True)
                hubo |= h
                for x_antes, x in itertools.pairwise(xs):
                    estado, h = T._paso_modelo(d, red, clk, x_antes, x, estado)
                    hubo |= h
            except T._Oscila:
                if hubo:
                    c["oscila_tras_carrera"] += 1
                    continue
                c["lazo_error"] += 1
                try:
                    d.evaluar_secuencial(xs)
                except DomainError as e:
                    if "INVALID_CYCLE" in str(e):
                        continue
                return {"contraejemplo": ["lazo sin error", spec, ini, xs]}
            try:
                sim = d.evaluar_secuencial(xs)
            except DomainError as e:
                if not hubo:
                    return {"contraejemplo": ["error sin carrera", spec, ini, xs, str(e)]}
                c["error_tras_carrera"] += 1
                continue
            pos = T._posibles(red, xs[-1], estado)
            for o in red.salidas:
                if not hubo:
                    if not (sim[o] in ("0", "1") and {int(sim[o])} == pos[o]):
                        return {"contraejemplo": ["exacto", spec, ini, xs, o, sim[o],
                                                  sorted(pos[o])]}
                    c["exactos"] += 1
                elif sim[o] in ("0", "1"):
                    if int(sim[o]) not in pos[o]:
                        return {"contraejemplo": ["imposible", spec, ini, xs, o, sim[o],
                                                  sorted(pos[o])]}
                    c["sanos"] += 1
                else:
                    c["x"] += 1
                    c["x_un_valor"] += len(pos[o]) == 1   # X pesimista: el modelo da un valor
    return c


def _fijar_pasos(n):
    global PASOS
    PASOS = n


def _con_spec(spec):
    return spec, comprobar(spec)


def main() -> int:
    global PASOS
    procesos = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    PASOS = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    registro = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    t0 = time.time()
    lista = circuitos()
    print("circuitos (salvo permutación):", len(lista), "| pasos:", PASOS, flush=True)
    total = dict.fromkeys(("circuitos", "historias", "exactos", "sanos", "x", "x_un_valor",
                           "lazo_error", "error_tras_carrera", "oscila_tras_carrera"), 0)
    hechos: dict[str, dict] = {}
    if registro is not None and registro.exists():
        for linea in registro.read_text().splitlines():
            try:
                e = json.loads(linea)
            except json.JSONDecodeError:        # última línea cortada por la interrupción
                continue
            if e["pasos"] == PASOS:
                hechos[e["spec"]] = e["cuenta"]
    validos = {repr(s_) for s_ in lista}
    for clave, r in hechos.items():
        if clave in validos:
            total["circuitos"] += 1
            for k, v in r.items():
                total[k] += v
    pendientes = [s_ for s_ in lista if repr(s_) not in hechos]
    print("ya hechos:", len(lista) - len(pendientes), "| pendientes:", len(pendientes),
          flush=True)
    f = registro.open("a") if registro is not None else None
    with Pool(procesos, initializer=_fijar_pasos, initargs=(PASOS,)) as pool:
        for i, (spec, r) in enumerate(pool.imap_unordered(_con_spec, pendientes,
                                                          chunksize=5), 1):
            if "contraejemplo" in r:
                print("CONTRAEJEMPLO:", json.dumps(r["contraejemplo"], default=str), flush=True)
                pool.terminate()
                return 1
            if f is not None:
                f.write(json.dumps({"pasos": PASOS, "spec": repr(spec), "cuenta": r}) + "\n")
                f.flush()
            total["circuitos"] += 1
            for k, v in r.items():
                total[k] += v
            if i % 2000 == 0:
                print(f"{i}/{len(pendientes)} ({time.time() - t0:.0f} s)", flush=True)
    print(json.dumps(total), f"{time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

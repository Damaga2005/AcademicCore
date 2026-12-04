# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04: demostración mecanizada (Coq) de ``distinguir`` —comprobador y
búsqueda— y contraste del modelo Coq con el código Python.

``formal/coq/Distinguir.v`` escribe en Coq el comprobador (``verificar_distincion``) y la
búsqueda (``_distinguir_bfs``) siguiendo el código Python línea a línea, y demuestra para
máquinas de **cualquier** número de estados, entradas y salidas (sin cota):

- comprobador: ``check_none_sound``, ``check_none_complete``, ``check_seq_correct``;
- búsqueda: ``bfs_correct`` (su secuencia la acepta el comprobador: distingue y es de las
  más cortas; si no encuentra ninguna, devuelve exactamente los pares alcanzables y el
  comprobador los acepta) y ``bfs_termina``;
- especificación: ``spec_equivalentes`` y ``spec_mas_corta`` la igualan a la definición de
  libro (las dos máquinas dan la misma sucesión de salidas con toda sucesión de entradas;
  cada máquina por separado), y ``check_none_libro``/``check_seq_libro`` dan los resultados
  en esos términos.

Pruebas (``external``: se saltan sin ``coqc``/``ocamlfind``):

1. La demostración compila y ``Print Assumptions`` dice que ningún teorema depende de un
   axioma (ni ``Admitted``).
2. El código que usa ``fsm`` (``_distinguir_extraido.py``) es **la extracción de la
   demostración**: se regenera (``coqc`` + extracción JSON de Coq + ``tools/coq_a_python.py``)
   y tiene que salir idéntico; ``verificar_distincion`` y ``_distinguir_bfs`` solo pasan las
   máquinas a tablas y llaman a ese código.
3. Diferencial entre las dos extracciones (OCaml, el traductor estándar de Coq, y Python,
   el nuestro): búsqueda y comprobador dan lo mismo en **todas** las parejas de máquinas de
   1 y 2 estados con 0 o 1 bit de entrada y 1 de salida (107 572 parejas; todos los conjuntos
   de pares y todas las secuencias hasta longitud 3 como certificados) y en 3000 parejas
   aleatorias de 1–6 estados y 0–2 bits.
4. El resultado es el mismo que el del código escrito a mano antes (comprobador y búsqueda
   con cola, copiados aquí como referencia) en todas esas parejas.

5. ``coqchk`` (el verificador independiente de Coq) vuelve a comprobar la demostración.
6. **El núcleo de Coq confirma cada respuesta**: 678 432 respuestas de la API pública
   (``distinguir`` y ``verificar_distincion``: todas las parejas de 1–2 estados y 0–1 bits con
   5 certificados y las 3000 aleatorias con 10) se escriben como teoremas ``eq_refl`` sobre las
   definiciones demostradas, y los comprueban el núcleo (calculando) y ``coqchk``, sin pasar
   por la extracción, el traductor ni el puente. Control: una respuesta falseada se rechaza.

Lo que queda sin verificar (y no se puede eliminar del todo: ``formal/README.md``): fuera de
esas respuestas, la extracción, el traductor y el puente (contrastados por 3 y 4); un fallo
común del núcleo de Coq y de ``coqchk``; CPython y el hardware; y que la definición de libro
sea la que se quiere.
"""

from __future__ import annotations

import inspect
import random
import re
import shutil
import subprocess
import tempfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from itertools import chain, combinations, product
from pathlib import Path

import pytest

from academic_core.domain.digital.seq import fsm as F

_COQC = shutil.which("coqc")
_OCAMLFIND = shutil.which("ocamlfind")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_COQC is None or _OCAMLFIND is None,
                                 reason="Coq (coqc) u OCaml (ocamlfind) no está instalado")]

_V = Path(__file__).resolve().parent.parent / "formal" / "coq" / "Distinguir.v"
_TEOREMAS = ("check_none_sound", "check_none_complete", "check_seq_correct", "bfs_correct",
             "bfs_termina", "spec_equivalentes", "spec_mas_corta", "check_none_libro",
             "check_seq_libro")


_EXTRAER = """From AC Require Import Distinguir.
From Coq Require Import Extraction ExtrOcamlBasic ExtrOcamlNatInt.
Extraction Language OCaml.
Extraction "ext.ml" tabla_check_none tabla_check_seq tabla_bfs.
"""

# Entrada del programa (enteros separados por blancos), por pareja: n moore nA nB, las seis
# tablas, el par de partida, el número de certificados y cada uno (0 k pares | 1 L símbolos).
# Salida, una línea por pareja: la búsqueda (S L sec | E k pares | T) y una cifra por
# certificado.
_DRIVER = r"""
let leer () = Scanf.scanf " %d" (fun x -> x)
let lista k = List.init k (fun _ -> leer ())
let () =
  let parejas = leer () in
  for _ = 1 to parejas do
    let n = leer () in let moore = leer () = 1 in let na = leer () in let nb = leer () in
    let da = lista (na * n) in let db = lista (nb * n) in
    let ma = lista na in let mb = lista nb in
    let sa = lista (na * n) in let sb = lista (nb * n) in
    let x = leer () in let y = leer () in
    (match Ext.tabla_bfs n moore da db ma mb sa sb na nb (x, y) with
     | Ext.BSeq s ->
         print_string ("S " ^ string_of_int (List.length s));
         List.iter (fun c -> print_string (" " ^ string_of_int c)) s
     | Ext.BEq v ->
         print_string ("E " ^ string_of_int (List.length v));
         List.iter (fun ((a, b), _) -> Printf.printf " %d %d" a b) v
     | Ext.BTimeout -> print_string "T");
    print_string " |";
    let k = leer () in
    for _ = 1 to k do
      let t = leer () in
      let r =
        if t = 0 then
          let m = leer () in
          let ps = List.init m (fun _ -> let a = leer () in let b = leer () in (a, b)) in
          Ext.tabla_check_none n moore da db ma mb sa sb na nb (x, y) ps
        else
          let l = leer () in
          Ext.tabla_check_seq n moore da db ma mb sa sb (x, y) (lista l) in
      print_string (if r then " 1" else " 0")
    done;
    print_newline ()
  done
"""


@pytest.fixture(scope="module")
def compilado():
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(_V, Path(d) / "Distinguir.v")
        r = subprocess.run([_COQC, "-Q", ".", "AC", "Distinguir.v"], capture_output=True,
                           text=True, cwd=d, timeout=900, check=False)
        yield d, r


@pytest.fixture(scope="module")
def programa(compilado):
    d, r = compilado
    assert r.returncode == 0, r.stdout + r.stderr
    (Path(d) / "Extraer.v").write_text(_EXTRAER, encoding="utf-8")
    e = subprocess.run([_COQC, "-Q", ".", "AC", "Extraer.v"], capture_output=True, text=True,
                       cwd=d, timeout=900, check=False)
    assert e.returncode == 0, e.stdout + e.stderr
    (Path(d) / "driver.ml").write_text(_DRIVER, encoding="utf-8")
    c = subprocess.run([_OCAMLFIND, "ocamlopt", "ext.mli",
                        "ext.ml", "driver.ml", "-o", "drv"], capture_output=True, text=True,
                       cwd=d, timeout=900, check=False)
    assert c.returncode == 0, c.stdout + c.stderr
    return str(Path(d) / "drv")


def test_la_demostracion_compila_sin_axiomas(compilado):
    _d, r = compilado
    assert r.returncode == 0, r.stdout + r.stderr
    # una línea «Closed under the global context» por teorema, y ningún axioma
    assert r.stdout.count("Closed under the global context") == len(_TEOREMAS), r.stdout
    assert "Axioms" not in r.stdout
    fuente = _V.read_text(encoding="utf-8")
    sin_comentarios = re.sub(r"\(\*.*?\*\)", "", fuente, flags=re.DOTALL)
    for prohibido in ("Admitted", "admit", "Axiom", "Parameter", "Conjecture"):
        assert prohibido not in sin_comentarios, prohibido
    for t in _TEOREMAS:
        assert re.search(rf"(Theorem|Corollary) {t}\b", sin_comentarios), t
        assert f"Print Assumptions {t}." in sin_comentarios


def _resumen_limpio(chk: subprocess.CompletedProcess) -> None:
    """``coqchk -o``: sin axiomas, sin type-in-type, sin puntos fijos inseguros y sin
    positividad supuesta (el resumen sale por stderr)."""
    salida = chk.stdout + chk.stderr
    assert chk.returncode == 0, salida[-3000:]
    for clave in ("Axioms", "relying on type-in-type", "relying on unsafe (co)fixpoints",
                  "positivity is assumed"):
        assert re.search(re.escape(clave) + r":\s*<none>", salida), (clave, salida[-3000:])


def test_coqchk_reverifica_la_demostracion(compilado):
    """``coqchk``, el verificador independiente de Coq (otro programa, sin el elaborador ni
    las tácticas), vuelve a comprobar el ``.vo`` compilado."""
    d, r = compilado
    assert r.returncode == 0, r.stdout + r.stderr
    chk = subprocess.run(["coqchk", "-silent", "-o", "-Q", ".", "AC", "AC.Distinguir"], cwd=d,
                         capture_output=True, text=True, timeout=1800, check=False)
    _resumen_limpio(chk)


def test_el_codigo_es_la_extraccion_de_la_demostracion():
    """``_distinguir_extraido.py`` (el código que usa ``fsm``) es exactamente lo que sale de
    compilar la demostración actual, extraerla y traducirla: no hay código de decisión
    escrito a mano entre la demostración y el programa."""
    import sys
    sys.path.insert(0, str(_V.parent.parent.parent / "tools"))
    try:
        import coq_a_python as T
    finally:
        sys.path.pop(0)
    with tempfile.TemporaryDirectory() as d:
        texto = T.genera(d)
    assert T.DESTINO.read_text(encoding="utf-8") == texto, \
        "regenerar con: python tools/coq_a_python.py"
    # y fsm usa ese módulo, no otro código
    fuente = inspect.getsource(F)
    assert "from . import _distinguir_extraido as _X" in fuente
    for f in (F.verificar_distincion, F._distinguir_bfs):
        cuerpo = inspect.getsource(f)
        assert "_X.tabla_" in cuerpo, f.__name__


def test_el_traductor_falla_cerrado():
    import sys
    sys.path.insert(0, str(_V.parent.parent.parent / "tools"))
    try:
        import coq_a_python as T
    finally:
        sys.path.pop(0)
    with pytest.raises(ValueError):
        T.Traductor().expr({"what": "expr:fix", "funs": []})
    with pytest.raises(ValueError):
        T.Traductor().expr({"what": "expr:case", "expr": {"what": "expr:rel", "name": "x"},
                            "cases": [{"what": "case", "pat": {"what": "pat:wild"},
                                       "body": {"what": "expr:rel", "name": "x"}}]})


# --- diferencial ----------------------------------------------------------------------

def _maquinas_todas(tipo: str, bits: int):
    """Todas las máquinas de 1 y 2 estados, 1 bit de salida (como el exhaustivo)."""
    entradas = ("I",) if bits else ()
    nc = 1 << bits
    for n in (1, 2):
        estados = tuple(f"S{i}" for i in range(n))
        claves = [(e, c) for e in estados for c in range(nc)]
        for destinos in product(estados, repeat=len(claves)):
            sig = dict(zip(claves, destinos, strict=True))
            if tipo == "moore":
                salidas = (dict(zip(estados, o, strict=True)) for o in product("01", repeat=n))
            else:
                salidas = (dict(zip(claves, o, strict=True))
                           for o in product("01", repeat=len(claves)))
            for sal in salidas:
                yield F.FSM(tipo, entradas, ("Z",), estados, estados[0], sig, sal)


def _maquina(rng: random.Random, tipo: str, n_est: int, bits: int) -> F.FSM:
    estados = tuple(f"S{i}" for i in range(n_est))
    nc = 1 << bits
    sig = {(e, c): rng.choice(estados) for e in estados for c in range(nc)}
    if tipo == "moore":
        sal = {e: rng.choice("012") for e in estados}
    else:
        sal = {(e, c): rng.choice("012") for e in estados for c in range(nc)}
    return F.FSM(tipo, tuple(f"I{i}" for i in range(bits)), ("Z",), estados, estados[0],
                 sig, sal)


def _copia(rng: random.Random, a: F.FSM, ea: str, cambia: bool):
    nombres = [f"T{i}" for i in range(len(a.estados))]
    rng.shuffle(nombres)
    ren = dict(zip(a.estados, nombres, strict=True))
    sig = {(ren[e], c): ren[d] for (e, c), d in a.siguiente.items()}
    if a.tipo == "moore":
        sal = {ren[e]: o for e, o in a.salida.items()}
    else:
        sal = {(ren[e], c): o for (e, c), o in a.salida.items()}
    if cambia:
        clave = rng.choice(sorted(sal))
        sal[clave] = "012"[("012".index(sal[clave]) + 1) % 3]
    estados = tuple(sorted(nombres))
    return F.FSM(a.tipo, a.entradas, a.salidas, estados, estados[0], sig, sal), ren[ea]


def _tablas(a: F.FSM, b: F.FSM):
    n = a.n_comb
    ids: dict = {}

    def i(v):
        return ids.setdefault(v, len(ids))

    def tab(m):
        pos = {e: k for k, e in enumerate(m.estados)}
        d = [pos[m.siguiente[(e, c)]] for e in m.estados for c in range(n)]
        mo = [i(m.salida[e]) if m.tipo == "moore" else 0 for e in m.estados]
        st = [i(m.sal(e, c)) for e in m.estados for c in range(n)]
        return d, mo, st, pos
    return n, tab(a), tab(b)


def _bfs_con_cola(a, b, ea, eb):
    """La búsqueda de antes del 2026-12-04 (cola y punteros al anterior), para comprobar
    que la versión por capas, la que se demuestra, da lo mismo."""
    moore = a.tipo == b.tipo == "moore"
    if moore and a.salida[ea] != b.salida[eb]:
        return [], None
    previo = {(ea, eb): None}
    cola = deque([(ea, eb)])

    def camino(nodo):
        out = []
        while previo[nodo] is not None:
            nodo, c = previo[nodo]
            out.append(c)
        return out[::-1]
    while cola:
        x, y = cola.popleft()
        for c in range(a.n_comb):
            if not moore and a.sal(x, c) != b.sal(y, c):
                return camino((x, y)) + [c], None
            nx, ny = a.siguiente[(x, c)], b.siguiente[(y, c)]
            if (nx, ny) in previo:
                continue
            previo[(nx, ny)] = ((x, y), c)
            if moore and a.salida[nx] != b.salida[ny]:
                return camino((nx, ny)), None
            cola.append((nx, ny))
    return None, frozenset(previo)


def _verificar_a_mano(a, b, ea, eb, cx, pares) -> bool:
    """El comprobador escrito a mano antes del 2026-12-04 (referencia)."""
    moore = a.tipo == b.tipo == "moore"

    def iguales(x, y, c=None):
        if moore:
            return a.salida[x] == b.salida[y]
        return a.sal(x, c) == b.sal(y, c)

    if cx is None:
        if pares is None or (ea, eb) not in pares:
            return False
        for x, y in pares:
            if moore and not iguales(x, y):
                return False
            for c in range(a.n_comb):
                if not moore and not iguales(x, y, c):
                    return False
                if (a.siguiente[(x, c)], b.siguiente[(y, c)]) not in pares:
                    return False
        return True
    if any(not (isinstance(c, int) and 0 <= c < a.n_comb) for c in cx):
        return False
    # minimalidad: ninguna secuencia de longitud < len(cx) distingue
    capa = {(ea, eb)}
    for k in range(len(cx)):
        for x, y in capa:
            if moore and not iguales(x, y):
                return False
            if not moore and k < len(cx) - 1 and any(not iguales(x, y, c)
                                                    for c in range(a.n_comb)):
                return False
        capa = {(a.siguiente[(x, c)], b.siguiente[(y, c)]) for x, y in capa
                for c in range(a.n_comb)}
    # cx distingue: la última salida difiere
    x, y = ea, eb
    for c in cx[:-1]:
        x, y = a.siguiente[(x, c)], b.siguiente[(y, c)]
    if moore:
        if cx:
            x, y = a.siguiente[(x, cx[-1])], b.siguiente[(y, cx[-1])]
        return not iguales(x, y)
    return bool(cx) and not iguales(x, y, cx[-1])


def _contrasta(drv: str, parejas) -> dict:
    """``parejas``: (a, b, ea, eb, certificados). Compara búsqueda y comprobador de Python
    con el modelo extraído; devuelve las cuentas."""
    entrada, esperado = [str(len(parejas))], []
    for a, b, ea, eb, certs in parejas:
        n, (dA, mA, sA, pa), (dB, mB, sB, pb) = _tablas(a, b)
        moore = int(a.tipo == b.tipo == "moore")
        cab = [n, moore, len(a.estados), len(b.estados), *dA, *dB, *mA, *mB, *sA, *sB,
               pa[ea], pb[eb], len(certs)]
        for cx, pares in certs:
            if cx is None:
                cab += [0, len(pares)] + [v for x, y in sorted(pares) for v in (pa[x], pb[y])]
            else:
                cab += [1, len(cx), *cx]
        entrada.append(" ".join(map(str, cab)))
        cx, pares = F._distinguir_bfs(a, b, ea, eb)
        assert (cx, pares) == _bfs_con_cola(a, b, ea, eb), (a, b, ea, eb)
        bfs = ("S", tuple(cx)) if cx is not None else \
            ("E", frozenset((pa[x], pb[y]) for x, y in pares))
        checks = [F.verificar_distincion(a, b, ea, eb, c, p) for c, p in certs]
        assert checks == [_verificar_a_mano(a, b, ea, eb, c, p) for c, p in certs], (a, b)
        esperado.append((bfs, checks))
    r = subprocess.run([drv], input="\n".join(entrada), capture_output=True, text=True,
                       timeout=1800, check=False)
    assert r.returncode == 0, r.stderr[-2000:]
    lineas = r.stdout.splitlines()
    assert len(lineas) == len(parejas)
    cuenta = {"parejas": len(parejas), "S": 0, "E": 0, "certificados": 0, "aceptados": 0}
    for k, (linea, (bfs, checks)) in enumerate(zip(lineas, esperado, strict=True)):
        izq, der = linea.split("|")
        t = izq.split()
        if t[0] == "S":
            obt = ("S", tuple(int(x) for x in t[2:]))
        elif t[0] == "E":
            v = [int(x) for x in t[2:]]
            obt = ("E", frozenset(zip(v[0::2], v[1::2], strict=True)))
        else:
            obt = ("T", None)
        assert obt == bfs, (k, parejas[k][:4], obt, bfs)
        bits = [x == "1" for x in der.split()]
        assert bits == checks, (k, parejas[k], bits, checks)
        cuenta[bfs[0]] += 1
        cuenta["certificados"] += len(checks)
        cuenta["aceptados"] += sum(checks)
    return cuenta


_TIPOS = [(ta, tb) for ta in ("moore", "mealy") for tb in ("moore", "mealy")]


@pytest.mark.parametrize("bits", [0, 1])
@pytest.mark.parametrize(("ta", "tb"), _TIPOS)
def test_exhaustivo_1_2_estados_contra_el_modelo(programa, ta, tb, bits):
    nc = 1 << bits
    secs = [list(s) for L in range(4) for s in product(range(nc), repeat=L)]
    parejas = []
    for a in _maquinas_todas(ta, bits):
        for b in _maquinas_todas(tb, bits):
            todos = [(x, y) for x in a.estados for y in b.estados]
            subconj = chain.from_iterable(combinations(todos, r) for r in range(len(todos) + 1))
            certs = [(None, frozenset(p)) for p in subconj] + [(s, None) for s in secs]
            certs.append(([nc], None))                    # símbolo fuera de rango
            parejas.append((a, b, a.inicial, b.inicial, certs))
    c = _contrasta(programa, parejas)
    por_tipo = {("moore", 0): 2 + 4 * 4, ("mealy", 0): 2 + 4 * 4,
                ("moore", 1): 2 + 16 * 4, ("mealy", 1): 4 + 16 * 16}
    assert c["parejas"] == por_tipo[(ta, bits)] * por_tipo[(tb, bits)]
    assert c["S"] > 0 and c["E"] > 0 and 0 < c["aceptados"] < c["certificados"], c


def _parejas_aleatorias():
    rng = random.Random(20261204)
    parejas = []
    for k in range(3000):
        ta, tb = _TIPOS[k % 4]
        bits = rng.choice((0, 1, 1, 2))
        a = _maquina(rng, ta, rng.randint(1, 6), bits)
        b = _maquina(rng, tb, rng.randint(1, 6), bits)
        ea, eb = rng.choice(a.estados), rng.choice(b.estados)
        if k % 3 == 0:
            # B: copia de A con los estados renombrados (equivalentes) y, la mitad de las
            # veces, una salida cambiada (casi equivalentes: secuencias más largas)
            b, eb = _copia(rng, a, ea, cambia=rng.random() < 0.5)
        todos = [(x, y) for x in a.estados for y in b.estados]
        cx, alc = F._distinguir_bfs(a, b, ea, eb)
        certs = []
        if cx is None:
            certs += [(None, alc), (None, frozenset(list(alc)[1:]))]
        else:
            certs += [(cx, None), (cx[:-1], None), (cx + [rng.randrange(a.n_comb)], None),
                      (None, frozenset(todos))]
        certs += [(None, frozenset(p for p in todos if rng.random() < 0.6)) for _ in range(3)]
        while len(certs) < 10:
            certs.append(([rng.randrange(a.n_comb + (rng.random() < 0.05))
                           for _ in range(rng.randint(0, 8))], None))
        parejas.append((a, b, ea, eb, certs))
    return parejas


def test_aleatorio_hasta_6_estados_contra_el_modelo(programa):
    c = _contrasta(programa, _parejas_aleatorias())
    assert c["S"] > 1500 and c["E"] > 500 and 0 < c["aceptados"] < c["certificados"], c


# --- el núcleo de Coq confirma cada respuesta concreta ----------------------------------
#
# Independiente de la extracción, del traductor y del puente de ``fsm``: cada respuesta de
# ``distinguir``/``verificar_distincion`` (la API pública, con nombres de estados) se pasa a
# tablas con ``_tablas`` (de esta prueba, no de ``fsm``) y se escribe como un teorema
# ``… = true := eq_refl`` sobre las definiciones demostradas. Lo comprueba el núcleo de Coq
# por cómputo, y luego otra vez ``coqchk`` (el verificador independiente de Coq).

_CASOS_CAB = """From AC Require Import Distinguir.
From Coq Require Import List Arith Bool.
Import ListNotations.
Definition eqp (p q : nat * nat) : bool := Nat.eqb (fst p) (fst q) && Nat.eqb (snd p) (snd q).
Definition mismo (l1 l2 : list (nat * nat)) : bool :=
  forallb (fun p => existsb (eqp p) l2) l1 && forallb (fun p => existsb (eqp p) l1) l2.
Definition da_seq (r : bres nat nat) (s : list nat) : bool :=
  match r with BSeq _ _ t => if list_eq_dec Nat.eq_dec t s then true else false | _ => false end.
Definition da_eq (r : bres nat nat) (l : list (nat * nat)) : bool :=
  match r with BEq _ _ V => mismo (map fst V) l | _ => false end.
"""


def _coq_lst(xs) -> str:
    return "[" + "; ".join(map(str, xs)) + "]"


def _coq_pares(ps) -> str:
    return "[" + "; ".join(f"({x}, {y})" for x, y in ps) + "]"


def _casos_coq(parejas, falsea: int | None = None) -> tuple[list[str], int]:
    """Una afirmación booleana por respuesta de la API pública, en bloques de 500 (un teorema
    ``forallb id [...] = true := eq_refl`` por bloque). ``falsea``: índice de una afirmación
    que se escribe al revés (control: el núcleo debe rechazar el bloque)."""
    afirm: list[str] = []
    for a, b, ea, eb, certs in parejas:
        n, (dA, mA, sA, pa), (dB, mB, sB, pb) = _tablas(a, b)
        mo = "true" if a.tipo == b.tipo == "moore" else "false"
        com = (f"{n} {mo} {_coq_lst(dA)} {_coq_lst(dB)} {_coq_lst(mA)} {_coq_lst(mB)} "
               f"{_coq_lst(sA)} {_coq_lst(sB)}")
        p0 = f"({pa[ea]}, {pb[eb]})"
        bfs = f"(tabla_bfs {com} {len(a.estados)} {len(b.estados)} {p0})"
        cx = F.distinguir(a, b, ea, eb)
        if cx is None:
            _cx, alc = F._distinguir_bfs(a, b, ea, eb)
            t = f"da_eq {bfs} {_coq_pares(sorted((pa[x], pb[y]) for x, y in alc))}"
        else:
            t = f"da_seq {bfs} {_coq_lst(cx)}"
        afirm.append(f"({t})")
        for c, pares in certs:
            ok = F.verificar_distincion(a, b, ea, eb, c, pares)
            if c is None:
                t = (f"tabla_check_none {com} {len(a.estados)} {len(b.estados)} {p0} "
                     f"{_coq_pares(sorted((pa[x], pb[y]) for x, y in pares))}")
            else:
                t = f"tabla_check_seq {com} {p0} {_coq_lst(c)}"
            afirm.append(f"({t})" if ok else f"negb ({t})")
    if falsea is not None:
        afirm[falsea] = f"negb {afirm[falsea]}"
    lineas = [f"Definition b{i} : forallb (fun x => x) [{'; '.join(afirm[i:i + 500])}] = true"
              " := eq_refl." for i in range(0, len(afirm), 500)]
    return lineas, len(afirm)


def _comprueba_en_coq(d: str, nombre: str, lineas) -> subprocess.CompletedProcess:
    (Path(d) / f"{nombre}.v").write_text(_CASOS_CAB + "\n".join(lineas) + "\n",
                                          encoding="utf-8")
    return subprocess.run([_COQC, "-Q", ".", "AC", f"{nombre}.v"], cwd=d, capture_output=True,
                          text=True, timeout=3600, check=False)


def _parejas_exhaustivas_bfs():
    """Todas las parejas de 1–2 estados, 0–1 bits; certificados: el de la propia respuesta
    y una secuencia de cada longitud 0–3 (los 3,4 millones completos ya los contrasta la
    extracción a OCaml)."""
    for ta, tb in _TIPOS:
        for bits in (0, 1):
            nc = 1 << bits
            for a in _maquinas_todas(ta, bits):
                for b in _maquinas_todas(tb, bits):
                    todos = frozenset((x, y) for x in a.estados for y in b.estados)
                    certs = [(None, todos), ([], None), ([0], None), ([0, nc - 1], None),
                             ([nc - 1, 0, 0], None)]
                    yield a, b, a.inicial, b.inicial, certs


def test_el_nucleo_de_coq_confirma_las_respuestas(compilado):
    d, r = compilado
    assert r.returncode == 0, r.stdout + r.stderr
    # control: una respuesta falseada de búsqueda y otra de comprobador se rechazan
    muestra = _parejas_aleatorias()[:1]
    for nombre, pos in (("ControlBusqueda", 0), ("ControlComprobador", 1)):
        bien, k = _casos_coq(muestra)
        assert k > 2 and _comprueba_en_coq(d, nombre, bien).returncode == 0
        mal, _ = _casos_coq(muestra, falsea=pos)       # 0: búsqueda; 1: comprobador
        assert _comprueba_en_coq(d, nombre, mal).returncode != 0, nombre
    # en trozos de 5000 parejas (un solo archivo enorme agota la memoria), 4 a la vez
    todas = _parejas_aleatorias() + list(_parejas_exhaustivas_bfs())
    trozos = [(f"Casos{i // 5000}", _casos_coq(todas[i:i + 5000]))
              for i in range(0, len(todas), 5000)]
    total = sum(k for _n, (_l, k) in trozos)
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(lambda t: (t[0], _comprueba_en_coq(d, t[0], t[1][0])), trozos))
    for nombre, r_ in res:
        assert r_.returncode == 0, (nombre, r_.stdout[-1000:], r_.stderr[-3000:])
    chk = subprocess.run(["coqchk", "-silent", "-o", "-Q", ".", "AC",
                          *(f"AC.{n}" for n, _ in trozos)], cwd=d, capture_output=True,
                         text=True, timeout=3600, check=False)
    _resumen_limpio(chk)
    assert total > 100_000, total

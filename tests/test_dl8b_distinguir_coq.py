# SPDX-License-Identifier: MIT
"""DL-8b, 2026-12-04: demostración mecanizada (Coq) del comprobador de ``distinguir``
(``fsm.verificar_distincion``) y contraste del modelo Coq con el código Python.

``formal/coq/Distinguir.v`` define el comprobador como funciones de Coq que siguen el código
Python línea a línea y demuestra, para máquinas de **cualquier** número de estados, entradas
y salidas (sin cota):

- ``check_none_sound``: si se acepta un conjunto de pares, ninguna secuencia distingue;
- ``check_none_complete``: si ninguna distingue, el conjunto de pares alcanzables se acepta;
- ``check_seq_correct``: se acepta una secuencia ⇔ es válida, distingue y ninguna más corta
  distingue.

Pruebas (``external``: se saltan sin ``coqc``):

1. La demostración compila y ``Print Assumptions`` dice que los tres teoremas no dependen de
   ningún axioma (ni ``Admitted``).
2. Diferencial: el modelo Coq (evaluado por Coq con ``vm_compute``) y
   ``verificar_distincion`` (Python) dan la misma respuesta en 1600 certificados sobre 200
   pares de máquinas aleatorias (semilla fija; 1–4 estados, 0–2 bits de entrada, salidas de
   3 valores, Moore, Mealy y mezcla). Es lo que une la demostración con el código que se
   ejecuta; **no** demuestra que sean iguales fuera de esos casos.
"""

from __future__ import annotations

import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from academic_core.domain.digital.seq import fsm as F

_COQC = shutil.which("coqc")
pytestmark = [pytest.mark.external,
              pytest.mark.skipif(_COQC is None, reason="Coq (coqc) no está instalado")]

_V = Path(__file__).resolve().parent.parent / "formal" / "coq" / "Distinguir.v"
_TEOREMAS = ("check_none_sound", "check_none_complete", "check_seq_correct")


def _coqc(directorio: str, archivo: str) -> subprocess.CompletedProcess:
    return subprocess.run([_COQC, "-Q", ".", "AC", archivo], capture_output=True, text=True,
                          cwd=directorio, timeout=900, check=False)


@pytest.fixture(scope="module")
def compilado():
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(_V, Path(d) / "Distinguir.v")
        r = _coqc(d, "Distinguir.v")
        yield d, r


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
        assert f"Theorem {t}" in sin_comentarios
        assert f"Print Assumptions {t}." in sin_comentarios


# --- diferencial ----------------------------------------------------------------------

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


def _tablas(a: F.FSM, b: F.FSM):
    """Las tablas de ``tabla_check_*`` (Distinguir.v): transición y salidas por índice."""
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


def _lista(xs) -> str:
    return "[" + "; ".join(str(x) for x in xs) + "]"


def _par(p) -> str:
    return f"({p[0]}, {p[1]})"


def _casos():
    rng = random.Random(20261204)
    casos = []
    for k in range(200):
        ta, tb = (("moore", "moore"), ("mealy", "mealy"), ("moore", "mealy"),
                  ("mealy", "moore"))[k % 4]
        bits = rng.choice((0, 1, 1, 2))
        a = _maquina(rng, ta, rng.randint(1, 4), bits)
        b = _maquina(rng, tb, rng.randint(1, 4), bits)
        ea, eb = rng.choice(a.estados), rng.choice(b.estados)
        todos = [(x, y) for x in a.estados for y in b.estados]
        cx = F.distinguir(a, b, ea, eb)
        alcanzables = F._distinguir_bfs(a, b, ea, eb)[1]
        certs = []
        if cx is None:
            certs.append((None, alcanzables))
            # quitar un par alcanzable (deja de ser cerrado o pierde el inicial)
            certs.append((None, frozenset(list(alcanzables)[1:])))
        else:
            certs.append((cx, None))
            certs.append((cx[:-1], None))
            certs.append((cx + [rng.randrange(a.n_comb)], None))
            certs.append((None, frozenset(todos)))
        for _ in range(3):
            certs.append((None, frozenset(p for p in todos if rng.random() < 0.6)))
        while len(certs) < 8:
            L = rng.randint(0, 6)
            s = [rng.randrange(a.n_comb + (1 if rng.random() < 0.05 else 0))
                 for _ in range(L)]
            certs.append((s, None))
        casos.append((a, b, ea, eb, certs[:8]))
    return casos


def test_modelo_coq_coincide_con_verificar_distincion(compilado):
    d, r = compilado
    assert r.returncode == 0, r.stdout + r.stderr
    esperado, terminos = [], []
    for a, b, ea, eb, certs in _casos():
        n, (dA, mA, sA, pa), (dB, mB, sB, pb) = _tablas(a, b)
        moore = "true" if a.tipo == b.tipo == "moore" else "false"
        comun = (f"{n} {moore} {_lista(dA)} {_lista(dB)} {_lista(mA)} {_lista(mB)} "
                 f"{_lista(sA)} {_lista(sB)}")
        p0 = _par((pa[ea], pb[eb]))
        for cx, pares in certs:
            esperado.append(F.verificar_distincion(a, b, ea, eb, cx, pares))
            if cx is None:
                pl = _lista(_par((pa[x], pb[y])) for x, y in sorted(pares))
                terminos.append(f"tabla_check_none {comun} {len(a.estados)} "
                                f"{len(b.estados)} {p0} {pl}")
            else:
                terminos.append(f"tabla_check_seq {comun} {p0} {_lista(cx)}")
    texto = ("From AC Require Import Distinguir.\nFrom Coq Require Import List.\n"
             "Import ListNotations.\n"
             + "".join(f"Eval vm_compute in ({t}).\n" for t in terminos))
    (Path(d) / "Casos.v").write_text(texto, encoding="utf-8")
    rc = _coqc(d, "Casos.v")
    assert rc.returncode == 0, rc.stdout[-3000:] + rc.stderr[-3000:]
    obtenido = [x == "true" for x in re.findall(r"=\s*(true|false)\s*:\s*bool", rc.stdout)]
    assert len(obtenido) == len(esperado) == 1600
    distintos = [i for i, (x, y) in enumerate(zip(obtenido, esperado, strict=True)) if x != y]
    assert not distintos, distintos[:10]
    # los dos resultados aparecen muchas veces (el contraste no es trivial): con esta semilla,
    # 260 aceptados y 1340 rechazados, de las dos ramas
    assert sum(esperado) == 260, sum(esperado)
    for rama in ("tabla_check_none", "tabla_check_seq"):
        res = {e for t, e in zip(terminos, esperado, strict=True) if t.startswith(rama)}
        assert res == {True, False}, rama

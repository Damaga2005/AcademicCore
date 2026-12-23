# SPDX-License-Identifier: MIT
"""«Hacerla a mano»: se corrige la tabla, los mintérminos, los grupos del mapa y la expresión que escribe el alumno (UI-11)."""

from __future__ import annotations

import random
import re
from collections.abc import Sequence
from dataclasses import dataclass

from academic_core.application.logic_table import LETTERS, Table, read
from academic_core.domain.digital.boolean import Const, Var, and_, or_, parse_function, to_text
from academic_core.domain.digital.boolean.expr import Not, evaluate, variables, walk
from academic_core.domain.digital.boolean.hazards import cubierta
from academic_core.domain.digital.boolean.kmap import mapa, revisar_grupos
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.errors import AcademicCoreError

LEVELS = (("3", "3 entradas"), ("4", "4 entradas"), ("4x", "4 con indiferentes"))


@dataclass(frozen=True)
class Mark:
    level: str                                              # ok, warn, bad
    text: str


def exercise(level: str, seed: int) -> str:
    """Una función nueva que se puede simplificar y no es trivial. No sale de ningún examen."""
    rng = random.Random(seed)
    n = int(level[0])
    names = LETTERS[:n]
    while True:
        if level.endswith("x"):
            free = set(rng.sample(range(1 << n), rng.randint(2, 4)))
            ones = {m for m in range(1 << n) if m not in free and rng.random() < 0.45}
            text = f"F({','.join(names)}) = Σm({', '.join(map(str, sorted(ones)))}) + d({', '.join(map(str, sorted(free)))})"
        else:
            terms = [and_(*(Var(v) if rng.random() < 0.5 else Not(Var(v)) for v in sorted(rng.sample(names, rng.randint(2, n))))) for _ in range(rng.randint(3, 4))]
            expr = or_(*terms)
            if len(set(terms)) < len(terms) or set(variables(expr)) != set(names):
                continue
            text = to_text(expr)
            ones, free = set(parse_function(text).unos), set()
        if not 3 <= len(ones) <= (1 << n) - 3:
            continue
        best = quine_mccluskey(n, sorted(ones), sorted(free), nombres=tuple(names)).minima.coste
        typed = 0 if level.endswith("x") else sum(isinstance(x, Var) for x in walk(expr))
        if best.terminos >= 2 and best.literales >= 4 and (level.endswith("x") or typed >= best.literales + 2):
            return text


def rows(t: Table, mine: Sequence[str], out: int = 0) -> list[str]:
    """«ok», «bad» o «» (sin contestar) por fila. Una X de la tabla admite cualquier respuesta."""
    return ["" if not m else "ok" if v in ("X", m) else "bad" for v, m in zip(t.outs[out][1], mine, strict=True)]


def table_mark(t: Table, mine: Sequence[str], out: int = 0) -> Mark:
    got = rows(t, mine, out)
    good, bad, empty = got.count("ok"), got.count("bad"), got.count("")
    if not bad and not empty:
        return Mark("ok", "La tabla está bien.")
    return Mark("bad" if bad else "warn", f"{good} de {len(got)} filas bien" + (f", {bad} mal" if bad else "") + (f" y {empty} sin rellenar." if empty else "."))


def sum_mark(t: Table, text: str, out: int = 0) -> Mark:
    want, free = set(t.ones(out)), set(t.ones(out, "X"))
    main = re.split(r"[+]|\bd\b", text)[0]                  # lo que va detrás son los indiferentes
    if re.search(r"[^\d\s,;()Σ∑mFf=.]", main):
        return Mark("bad", "Escribe solo los números de las filas que valen 1, separados por comas.")
    mine = {int(x) for x in re.findall(r"\d+", main)}
    extra, missing = sorted(mine - want - free), sorted(want - mine)
    if not extra and not missing:
        return Mark("ok", "Mintérminos correctos.")
    parts = []
    if missing:
        parts.append(f"falta{'' if len(missing) == 1 else 'n'} {', '.join(map(str, missing))}")
    if extra:
        parts.append(f"sobra{'' if len(extra) == 1 else 'n'} {', '.join(map(str, extra))}")
    return Mark("bad", f"Mintérminos: {' y '.join(parts)}.")


def _shape(e, names) -> str:
    for kind in ("sop", "pos"):
        try:
            cubierta(e, names, kind)
            return kind
        except AcademicCoreError:
            continue
    return ""


def expression_mark(t: Table, text: str, out: int = 0) -> Mark:
    """¿Da la misma tabla? Y si la da, ¿se puede con menos?"""
    body = re.sub(r"^\s*[^\W\d]\w*\s*(\([^()=]*\))?\s*=(?!=)", "", text)
    try:
        spec = parse_function(body)
    except AcademicCoreError as exc:
        return Mark("bad", f"No se entiende tu expresión: {str(exc.message).split(': ', 1)[-1]}.")
    if spec.expr is None:
        return Mark("bad", "Aquí va una expresión con letras, no una lista de filas.")
    e = spec.expr
    if strange := [v for v in variables(e) if v not in t.names]:
        return Mark("bad", f"«{strange[0]}» no es una entrada. Son {', '.join(t.names)}.")
    n, values = len(t.names), t.outs[out][1]
    for m, v in enumerate(values):
        env = {x: m >> (n - 1 - k) & 1 for k, x in enumerate(t.names)}
        got = evaluate(e, env)
        if v != "X" and got != int(v):
            return Mark("bad", f"No es la misma función: con {', '.join(f'{x} = {b}' for x, b in env.items())} (fila {m}) la tuya da {got} y tiene que dar {v}.")
    if isinstance(e, Const):
        return Mark("ok", "Correcta y mínima.")
    kind = _shape(e, t.names)
    typed = sum(isinstance(x, Var) for x in walk(e))
    best = {k: quine_mccluskey(n, t.ones(out), t.ones(out, "X"), nombres=t.names, forma=k) for k in ("sop", "pos")}
    if not kind:
        return Mark("warn", f"Da la misma tabla, con {typed} letras. No es una suma de productos ni un producto de sumas, así que no se compara con la mínima.")
    least, what = best[kind].minima.coste.literales, "suma de productos" if kind == "sop" else "producto de sumas"
    if typed > least:
        return Mark("warn", f"Da la misma tabla, pero no es mínima: tiene {typed} letras y se puede con {least} como {what}.")
    return Mark("ok", f"Correcta y mínima como {what}: {typed} {'letra' if typed == 1 else 'letras'}.") if best[kind].certificado else Mark("warn", "Da la misma tabla. No se ha podido demostrar cuál es la mínima.")


def group_marks(t: Table, groups: Sequence[Sequence[int]], kind: str = "sop", out: int = 0) -> list[Mark]:
    """Los grupos dibujados en el mapa, uno a uno, y lo que falta."""
    m = mapa(t.names, t.ones(out), t.ones(out, "X"))
    r = revisar_grupos(m, groups, kind)
    marks = []
    for d in r.grupos:
        said = "; ".join(str(x) for x in d.mensajes)
        term = to_text(d.implicante.expr(t.names, kind)) if d.implicante is not None else ""
        marks.append(Mark("bad" if not d.valido else "warn" if said else "ok", f"Grupo {d.numero}: {said}." if said else f"Grupo {d.numero}: {term}."))
    marks += [Mark("ok" if r.minima else "warn", str(x)) for x in r.mensajes]
    return marks


__all__ = ["LEVELS", "Mark", "exercise", "expression_mark", "group_marks", "read", "rows", "sum_mark", "table_mark"]

# SPDX-License-Identifier: MIT
"""Ejercicios de segmentación, con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation

from academic_core.application import logic_pipeline as P
from academic_core.errors import ValidationError

TASKS = (("stalls", "Contar esperas"), ("cycles", "Ciclos en total"), ("order", "Reordenar"), ("cpi", "CPI medio"))
HINTS = {"stalls": "3", "cycles": "12", "cpi": "1,31", "order": ""}


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    code: str
    answer: str
    slips: tuple[tuple[str, str], ...]
    steps: tuple[str, ...]


def _comma(v: Decimal) -> str:
    return format(v.normalize(), "f").replace(".", ",")


def _line(r, regs: list[str], fresh: str) -> str:
    kind = r.choice(("add", "sub", "lw", "lw", "sw"))
    a, b = r.choice(regs), r.choice(regs)
    return f"lw {fresh}, {4 * r.randrange(4)}({a})" if kind == "lw" else f"sw {a}, {4 * r.randrange(4)}($s0)" if kind == "sw" else f"{kind} {fresh}, {a}, {b}"


def _straight(r) -> P.Program:
    regs, lines = ["$s0", "$s1"], []
    for k in range(5):
        lines.append(_line(r, regs[-2:], f"$t{k}"))
        if not lines[-1].startswith("sw"):
            regs.append(f"$t{k}")
    return P.read("\n".join(lines))


_KIND = {True: P.Machine(), False: P.Machine(forward=False)}


def _why(p: P.Program, got: P.Run) -> tuple[str, ...]:
    out = []
    for k, x in enumerate(got.rows):
        w = next((w for w in x.waits if w.reg), None)
        out.append(f"{p.code[x.at].text}: " + (f"espera {w.cycles} a ${w.reg}, de la {w.of + 1}.ª" if w else "no espera") + f". Acaba en el ciclo {x.last}.")
    return tuple(out)


def _pair(r):
    while True:
        p, forward = _straight(r), r.random() < 0.5
        got, other = P.run(p, _KIND[forward]), P.run(p, _KIND[not forward])
        if got.data and got.data != other.data:
            return p, forward, got, other


def _model(forward: bool) -> str:
    return "con adelantamiento" if forward else "sin adelantamiento, y con un banco de registros que escribe y lee en el mismo ciclo"


def _stalls(r) -> Task:
    p, forward, got, other = _pair(r)
    right = str(got.data)
    whole = P.run(p, replace(_KIND[forward], forward=False, same=False)).data
    slips = {str(other.data): f"Eso es {'sin' if forward else 'con'} adelantamiento.", str(whole): "Has contado como si un registro no se pudiera escribir y leer en el mismo ciclo.", "0": "Hay al menos un dato que no llega a tiempo."}
    return Task("stalls", f"Cinco etapas, {_model(forward)}. ¿Cuántos ciclos de espera hay en total?", "\n".join(c.text for c in p.code), right, tuple((k, v) for k, v in slips.items() if k != right), _why(p, got))


def _cycles(r) -> Task:
    p, forward, got, other = _pair(r)
    n, right = len(p.code), str(got.cycles)
    slips = {str(other.cycles): f"Eso es {'sin' if forward else 'con'} adelantamiento.", str(n + 4): "Eso sería sin ninguna espera.", str(5 * n): "Eso es sin segmentar: aquí empiezan antes de que acabe la anterior.", str(got.cycles - 4): "Falta que la última recorra las cuatro etapas que le quedan."}
    return Task("cycles", f"Cinco etapas, {_model(forward)}. ¿En qué ciclo acaba la última instrucción, si la primera se busca en el 1?", "\n".join(c.text for c in p.code), right, tuple((k, v) for k, v in slips.items() if k != right), (*_why(p, got), f"{n} + 4 + {got.data} = {got.cycles}."))


def _cpi(r) -> Task:
    x = P.Mix(Decimal(r.choice((0, 10, 20, 25))) / 100, Decimal(r.choice((10, 15, 20, 25))), Decimal(r.choice((5, 10, 40, 60))), Decimal(r.choice((2, 3, 5))))
    right = _comma(P.mean(x))
    every, lone = _comma(1 + x.data + x.branch / 100 * x.cost), _comma(P.mean(x) - 1)
    data = f" Además, por datos se pierden {_comma(x.data)} ciclos por instrucción." if x.data else ""
    slips = {every: "Solo cuestan los saltos que se fallan, no todos.", lone: "Eso es lo que se pierde. Falta el ciclo de cada instrucción.", _comma(1 + x.data + x.wrong / 100 * x.cost): "Solo falla parte de los saltos, y solo parte de las instrucciones son saltos."}
    return Task("cpi", f"El {_comma(x.branch)} % de las instrucciones son saltos y el {_comma(x.wrong)} % de ellos se predice mal, con {_comma(x.cost)} ciclos perdidos cada vez.{data} ¿Cuál es el CPI medio?", "", right, tuple((k, v) for k, v in slips.items() if k != right),
                (f"1 + {_comma(x.data)} + {_comma(x.branch / 100)}·{_comma(x.wrong / 100)}·{_comma(x.cost)} = {right}",))


def orders(p: P.Program) -> list[P.Program]:
    """Todos los órdenes que respetan las dependencias, también las de memoria con la misma base."""
    n = len(p.code)
    before = {i: {x.first for x in P.depends(p) if x.then == i} for i in range(n)}
    for i, a in enumerate(p.code):
        for k, b in enumerate(p.code[:i]):
            if "sw" in (a.name, b.name) and {a.name, b.name} <= {"lw", "sw"} and (a.reads[-1] != b.reads[-1] or a.imm == b.imm):
                before[i].add(k)
    out: list[P.Program] = []

    def grow(done: tuple[int, ...]) -> None:
        if len(done) == n:
            out.append(replace(p, code=tuple(p.code[i] for i in done)))
        for i in range(n):
            if i not in done and before[i] <= set(done):
                grow((*done, i))
    grow(())
    return out


def _order(r) -> Task:
    t = [f"$t{k}" for k in r.sample(range(8), 5)]
    a, b, c, d, e = (4 * k for k in r.sample(range(8), 5))
    base, one, two = r.choice(("$s0", "$s1", "$a0")), r.choice(("add", "sub", "and")), r.choice(("add", "or", "sub"))
    first, last = r.choice(((t[0], t[1]), (t[1], t[0]))), r.choice((t[0], t[1]))
    lines = [f"lw {t[0]}, {a}({base})", f"lw {t[1]}, {b}({base})", f"{one} {t[2]}, {first[0]}, {first[1]}", f"sw {t[2]}, {c}({base})", f"lw {t[3]}, {d}({base})", f"{two} {t[4]}, {last}, {t[3]}", f"sw {t[4]}, {e}({base})"]
    p = P.read("\n".join(lines))
    best = min(orders(p), key=lambda x: P.run(x, P.Machine()).data)
    return Task("order", "Cinco etapas, con adelantamiento. Cambia el orden de las instrucciones para que haga lo mismo sin ninguna espera.", "\n".join(lines), "\n".join(c.text for c in best.code), (),
                (f"Tal como está espera {P.run(p, P.Machine()).data} ciclos: detrás de un lw va quien usa lo que carga.", "Un orden sin esperas:", *(c.text for c in best.code)))


def task(kind: str, seed: int) -> Task:
    return {"stalls": _stalls, "cycles": _cycles, "order": _order, "cpi": _cpi}[kind](random.Random(f"pipe-{kind}-{seed}"))


def _alike(a: P.Program, b: P.Program) -> str:
    """Un caso en que no dejan lo mismo, o "" si coinciden en 40 al azar."""
    names = sorted({r for c in a.code for r in (*c.reads, c.to) if r and r != "0"})
    bases = {c.reads[-1] for c in a.code if c.name in ("lw", "sw")}
    r = random.Random(1)
    for _ in range(40):
        regs = {n: 1000 if n in bases else r.randrange(1, 10**6) for n in names}
        cells = {1000 + 4 * k: r.randrange(1, 10**6) for k in range(-8, 16)}
        x, y = (P.follow(replace(q, regs=regs, cells=cells)) for q in (a, b))
        bad = next((f"${n}" for n in names if x[1].get(n) != y[1].get(n)), "") or next((f"la posición {k - 1000}" for k in x[2] if x[2].get(k) != y[2].get(k)), "")
        if bad:
            return bad
    return ""


def judge(text: str, t: Task) -> tuple[bool, str]:
    if t.kind == "order":
        mine, given = P.read(text), P.read(t.code)
        tidy = lambda p: Counter((c.name, c.to, c.reads, c.imm) for c in p.code)  # noqa: E731
        extra, gone = tidy(mine) - tidy(given), tidy(given) - tidy(mine)
        if extra or gone:
            name = lambda p, k: next(c.text for c in p.code if (c.name, c.to, c.reads, c.imm) == k)  # noqa: E731
            return False, f"Falta «{name(given, next(iter(gone)))}»." if gone else f"Sobra «{name(mine, next(iter(extra)))}»."
        if mine.regs or mine.cells:
            return False, "Solo hay que cambiar el orden: no pongas valores."
        if bad := _alike(given, mine):
            return False, f"Ya no hace lo mismo: cambia lo que queda en {bad}."
        got = P.run(mine, P.Machine())
        if got.data:
            x = next(x for x in got.rows if any(w.reg for w in x.waits))
            return False, f"Hace lo mismo, pero {mine.code[x.at].text} todavía espera."
        return True, "Correcto. Hace lo mismo y no espera nunca."
    try:
        v = Decimal(text.strip().replace(",", "."))
    except InvalidOperation:
        raise ValidationError("Escribe un número.") from None
    if not v.is_finite():
        raise ValidationError("Escribe un número.")
    if v == Decimal(t.answer.replace(",", ".")):
        return True, "Correcto."
    return False, dict(t.slips).get(_comma(v), "No es eso.")


__all__ = ["HINTS", "TASKS", "Task", "judge", "orders", "task"]

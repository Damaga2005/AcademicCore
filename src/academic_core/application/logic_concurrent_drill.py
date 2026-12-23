# SPDX-License-Identifier: MIT
"""Ejercicios de «Varias a la vez» (UI-11): seguir dos máquinas que se miran, contar sus situaciones y ver si se paran."""

from __future__ import annotations

import random
from dataclasses import dataclass

from academic_core.application import logic_concurrent as C
from academic_core.errors import ValidationError

TASKS = (("follow", "Seguir dos máquinas"), ("count", "Contar situaciones"), ("stop", "¿Se paran?"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    steps: tuple[str, ...]
    traps: tuple[tuple[str, str], ...]


def _machine(r: random.Random, name: str, states: str, mine: str, other: str) -> str:
    lines = [f"máquina {name}"]
    on = r.sample(states, r.randint(1, len(states) - 1))
    for s in states:
        lines.append(s + (f" / {mine}" if s in on else ""))
        a, b = r.choice(states), r.choice(states)
        lines += [f"  → {a}"] if a == b else [f"  {other} = 0 → {a}", f"  {other} = 1 → {b}"]
    return "\n".join(lines)


def _wrongly(s: C.System, n: int) -> list[tuple[str, ...]]:
    """Como si la segunda viera ya el estado nuevo de la primera."""
    at, out = s.start, [s.start]
    for _ in range(n):
        first = C.step(s, at, {})[1][0]
        at = first, C.step(s, (first, at[1]), {})[1][1]
        out.append(at)
    return out


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"concurrent-{kind}-{seed}")
    while True:
        text = _machine(r, "Uno", "ABC"[:r.randint(2, 3)], "x", "y") + "\n" + _machine(r, "Dos", "PQR"[:r.randint(2, 3)], "y", "x")
        s = C.read(text)
        run = C.run(s)
        if s.outside or run.back is None or not all(m.entradas for _n, m in s.machines) or len(run.cycles) < 4:
            continue
        at = [c.at for c in run.cycles]
        pair = " ".join
        steps = tuple(f"Ciclo {k}: {pair(c.at)}" + "".join(f", {x} = {v}" for x, v in c.signals.items()) for k, c in enumerate(run.cycles, 1))
        wrong = _wrongly(s, len(at))
        n = len(at)
        loop = n - run.back
        if kind == "follow":
            k = r.randint(2, n - 1)
            answer, traps = pair(at[k]), [(pair(wrong[k]), "Has dejado que la segunda vea ya el estado nuevo de la primera. Cambian a la vez, con las señales de antes del flanco."), (pair(at[k - 1]), f"Eso es el ciclo {k}. Se empieza a contar en 1."), (pair(run.cycles[k].to), "Has hecho un ciclo de más.")]
            ask, steps = f"El ciclo 1 es el del principio, en {pair(at[0])}. ¿En qué estados están en el ciclo {k + 1}? Primero Uno y luego Dos, por ejemplo {pair(at[0])}.", steps[:k + 1]
        elif kind == "count":
            whole = len(s.machines[0][1].estados) * len(s.machines[1][1].estados)
            answer, traps = str(n), [(str(whole), "Esas son todas las parejas que se pueden escribir. Aquí no se pasa por todas."), (str(loop), "Esas son solo las que se repiten. Las del principio también cuentan."), (str(n + 1), "Has contado dos veces la que se repite.")]
            ask, steps = "¿Por cuántas parejas de estados distintas pasan, empezando por el principio?", (*steps, f"Después vuelve a {pair(at[run.back])}, que ya había salido.")
        else:
            answer = str(n) if loop == 1 else "no"
            if (loop == 1) != (r.random() < 0.6):
                continue
            traps = [("no", "Sí se paran: mira qué pasa cuando las dos siguen en el mismo estado."), (str(n + 1), "Ese es el primer ciclo repetido. Ya estaban ahí en el anterior."), (str(n - 1), "Ahí todavía cambia una de las dos.")] if loop == 1 else [(str(n), f"Vuelven a {pair(at[run.back])}, donde ya habían estado, pero siguen moviéndose.")]
            ask = "¿Llega un momento en que las dos se quedan quietas para siempre? Escribe en qué ciclo están ya ahí por primera vez, o «no». El ciclo 1 es el del principio."
            steps = (*steps, "Ahí las dos se quedan donde están." if loop == 1 else f"Después vuelven a {pair(at[run.back])} y se repite: no se paran.")
        good, seen = [], {answer}
        for v, why in traps:
            if v not in seen:
                seen.add(v)
                good.append((v, why))
        if good:
            return Task(kind, ask, tuple(text.splitlines()), answer, steps, tuple(good))


def judge(text: str, t: Task) -> tuple[bool, str]:
    said = " ".join(text.replace(",", " ").replace(".", " ").split())
    if not said:
        raise ValidationError("Escribe tu respuesta.")
    said = said.upper() if t.kind == "follow" else said.lower().replace("nunca", "no")
    if t.kind == "follow" and len(said.split()) != 2:
        raise ValidationError("Van dos estados, como A P.")
    return (True, "Correcto.") if said == t.answer else (False, next((why for x, why in t.traps if x == said), "No es eso."))


__all__ = ["TASKS", "Task", "judge", "task"]

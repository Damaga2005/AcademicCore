# SPDX-License-Identifier: MIT
"""Ejercicios de «Control y datos» (UI-11): qué deja un flanco, seguir un algoritmo y contar ciclos.

Las respuestas salen de ``logic_asmd``; los errores habituales se calculan aparte para poder decir en qué te has equivocado."""

from __future__ import annotations

import random
from dataclasses import dataclass

from academic_core.application import logic_asmd as D
from academic_core.errors import ValidationError

TASKS = (("edge", "Qué deja un flanco"), ("trace", "Seguir un algoritmo"), ("cycles", "Contar ciclos"), ("rom", "Memoria de control"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: int
    steps: tuple[str, ...]
    traps: tuple[tuple[int, str], ...]
    chart: str                                              # lo que se abre arriba


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"asmd-{kind}-{seed}")
    while True:
        t = {"edge": _edge, "trace": _trace, "cycles": _cycles, "rom": _rom}[kind](r)
        if t is not None:
            traps, seen = [], {t.answer}
            for v, why in t.traps:
                if v not in seen:
                    seen.add(v)
                    traps.append((v, why))
            if traps:
                return Task(t.kind, t.text, t.given, t.answer, t.steps, tuple(traps), t.chart)


def _edge(r: random.Random) -> Task | None:
    names = ("A", "B", "C")
    v = dict(zip(names, r.sample(range(1, 16), 3), strict=True))
    x, y, z = r.sample(names, 3)
    ops = r.choice(([f"{x} ← {y}", f"{y} ← {x}"], [f"{x} ← {x} + {z}", f"{y} ← {x}"], [f"{x} ← {y} + {z}", f"{z} ← {x} - {y}"], [f"{x} ← {x} >> 1", f"{y} ← {y} + {x}"], [f"{x} ← {y}", f"{y} ← {z}", f"{z} ← {x}"]))
    ask = ops[-1][0]
    chart = f"registros: {', '.join(f'{n} 4 = {v[n]}' for n in names)}\nentradas: s = 1 0\nHaz\n  s = 1 → Fin / {', '.join(ops)}\n  s = 0 → Haz\nFin\n  → Fin"
    p = D.read(chart)
    cycle = D.run(p).cycles[0]
    after = {n: x for _p, got in cycle.puts for n, x in got.items()}
    line = dict(v)                                          # como si fueran líneas de un programa
    for put, _got in cycle.puts:
        line |= put.load(line)
    whole = D.value(cycle.puts[-1][0].expr, v)
    return Task("edge", f"Tres registros de 4 bits. En un mismo ciclo se hace todo esto a la vez. ¿Cuánto vale {ask} después del flanco? En decimal.", (", ".join(f"{n} = {v[n]}" for n in names), *ops), after[ask],
                ("Todas leen los valores de antes del flanco.", f"{ops[-1]}: con {', '.join(f'{n} = {v[n]}' for n in dict.fromkeys(cycle.puts[-1][0].expr.names()))} sale {whole}.", *((f"En 4 bits queda {after[ask]}: se guarda el resto de dividir entre 16.",) if whole != after[ask] else ())),
                ((line[ask], "Eso sale si se hacen una detrás de otra, como en un programa. Aquí todas leen lo de antes del flanco."), (whole, "No cabe en 4 bits: se guarda solo el resto de dividir entre 16."), (v[ask], f"Ese es el valor de antes. {ask} se carga en este flanco.")), chart)


def _chart(r: random.Random, i: int) -> str:
    text = D.EXAMPLES[i][1]
    a, b = {0: (r.randint(3, 15), r.randint(3, 15)), 1: (r.randint(6, 15), r.randint(2, 5)), 2: (lambda k: (k * r.randint(2, 5), k * r.randint(2, 5)))(r.randint(2, 9)), 3: (r.randint(9, 200), 0)}[i]
    return text.replace("a 4 = 13", f"a 4 = {a}").replace("b 4 = 11", f"b 4 = {b}").replace("b 4 = 3", f"b 4 = {b}").replace("a 8 = 48", f"a 8 = {a}").replace("b 8 = 36", f"b 8 = {b}").replace("a 8 = 0b10110110", f"a 8 = {a}")


def _told(run: D.Run, p: D.Plan, last: int) -> tuple[str, ...]:
    return tuple(f"Ciclo {k}, {c.state}: " + (", ".join(f"{n} = {v}" for _p, got in c.puts for n, v in got.items()) or "no cambia nada") for k, c in enumerate(run.cycles[:last], 1))


def _trace(r: random.Random) -> Task | None:
    chart = _chart(r, r.randrange(4))
    p = D.read(chart)
    run = D.run(p)
    busy = [k for k, c in enumerate(run.cycles) if c.puts and k]
    if len(busy) < 2:
        return None
    k = r.choice(busy[1:6])
    reg = r.choice([n for _put, got in run.cycles[k].puts for n in got])
    at = lambda i: run.cycles[i].values[reg] if i < len(run.cycles) else run.regs[reg]  # noqa: E731
    if at(k) == at(k + 1):
        return None
    return Task("trace", f"Sigue este algoritmo. El ciclo 1 es el primero, en Reposo con s = 1. ¿Cuánto vale {reg} justo después del flanco que cierra el ciclo {k + 1}? En decimal.", tuple(chart.splitlines()), at(k + 1), _told(run, p, k + 1),
                ((at(k), f"Ese es el valor durante el ciclo {k + 1}. Se pide el de después de su flanco."), (at(k + 2), "Has hecho un ciclo de más."), (at(k - 1), "Ese es un valor de antes: te faltan ciclos.")), chart)


def _cycles(r: random.Random) -> Task | None:
    chart = _chart(r, r.randrange(4))
    p = D.read(chart)
    run = D.run(p)
    n = sum(c.state != p.start for c in run.cycles)
    if not 2 <= n <= 14:
        return None
    seen = [c.state for c in run.cycles]
    return Task("cycles", "¿Cuántos ciclos pasa este algoritmo fuera de Reposo, desde que ve s = 1 hasta que vuelve?", tuple(chart.splitlines()), n, (" → ".join([*seen[:n + 1], p.start]), f"Son {n} ciclos fuera de Reposo."),
                ((n + 1, "Has contado también el ciclo de Reposo en el que se ve s = 1."), (n - 1, "Te falta uno: el último ciclo, en el que se decide volver, también cuenta."), (n + 2, "Has contado los dos ciclos de Reposo, el de antes y el de después.")), chart)


def _rom(r: random.Random) -> Task:
    """El tamaño, contado a mano: órdenes + elegir condición + dos direcciones, por cada palabra direccionable."""
    words, tests, orders = r.randint(5, 60), r.randint(2, 7), r.randint(4, 14)
    whole = r.random() < 0.5
    a, c, c0 = (words - 1).bit_length(), tests.bit_length(), (tests - 1).bit_length()
    one = orders + c + 2 * a
    k = 2**a if whole else 1
    given = (f"{words} palabras", f"{orders} órdenes, un bit cada una", f"{tests} condiciones para elegir; hay palabras que no miran ninguna", "dos direcciones en cada palabra: la de «sí» y la de «no»")
    ask = "¿Cuántos bits tiene la memoria en total, con todas las direcciones que se pueden escribir?" if whole else "¿Cuántos bits tiene cada palabra?"
    return Task("rom", f"Un control microprogramado. {ask}", given, one * k,
                (f"Dirección: {words} palabras piden {a} bits.", f"Elegir qué se mira: {tests} condiciones y «ninguna», {tests + 1} opciones, {c} bits.", f"Palabra: {orders} + {c} + {a} + {a} = {one} bits.", *((f"Memoria: 2^{a} · {one} = {one * k} bits.",) if whole else ())),
                (((orders + c0 + 2 * a) * k, "«No mirar nada» también es una opción que hay que poder elegir."), ((one - a) * k, "Cada palabra lleva dos direcciones, no una."), ((orders + tests + 2 * a) * k, "La condición se elige con un número, no con un bit para cada una."), *((((one * words, f"Con {a} bits de dirección la memoria tiene {k} palabras, aunque se usen {words}."), (one, "Eso es una palabra. Se pide la memoria entera.")) if whole else ((one * 2**a, "Eso es la memoria entera. Se pide una palabra."),)))), "")


def judge(text: str, t: Task) -> tuple[bool, str]:
    words = text.strip().lower().split("=")[-1].strip()
    try:
        v = int(words, 0) if words[:2] in ("0x", "0b") else int(words)
    except ValueError as exc:
        raise ValidationError("Escribe un número." if words else "Escribe tu respuesta.") from exc
    return (True, "Correcto.") if v == t.answer else (False, next((why for x, why in t.traps if x == v), "No es eso."))


__all__ = ["TASKS", "Task", "judge", "task"]

# SPDX-License-Identifier: MIT
"""Ejercicios de avisos entre dos relojes, con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from academic_core.application import logic_crossing as X
from academic_core.errors import ValidationError

TASKS = (("count", "Cuántos llegan"), ("when", "Cuándo llega"), ("hold", "Cuánto aguantar"), ("gray", "Código Gray"))
HINTS = {"count": "2", "when": "79", "hold": "3", "gray": "0110"}


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    slips: tuple[tuple[str, str], ...]
    steps: tuple[str, ...]
    link: X.Link | None


def _slips(answer: str, pairs: list[tuple[object, str]]) -> tuple[tuple[str, str], ...]:
    out: dict[str, str] = {}
    for v, t in pairs:
        if str(v) != answer:
            out.setdefault(str(v), t)
    return tuple(out.items())


def _count(r) -> Task:
    while True:
        ta, tb, off = r.randint(5, 12), r.randint(15, 30), r.randint(1, 14)
        at = sorted(r.sample(range(1, 13), 4))
        if any(b - a < 2 for a, b in zip(at, at[1:], strict=False)):
            continue
        hits = {k: [off + m * tb for m in range(40) if k * ta <= off + m * tb <= (k + 1) * ta] for k in at}
        good = sum(bool(v) for v in hits.values())
        if any(t in (k * ta, (k + 1) * ta) for k, v in hits.items() for t in v) or good == 4:
            continue
        x = X.Link("pulse", str(ta), str(tb), str(off), "0", "0", 2, ", ".join(map(str, at)))
        return Task("count", "Cada aviso es un pulso que dura un ciclo del reloj A. ¿Cuántos ve el reloj B?", (f"Periodo de A: {ta} ns", f"Periodo de B: {tb} ns; primer flanco en {off} ns", "Ciclos con aviso, contando desde el 0: " + ", ".join(map(str, at))), str(good),
                    _slips(str(good), [(4, "Entre dos flancos de B puede caber un pulso entero, y ese se pierde."), (4 - good, "Esos son los que se pierden.")]),
                    tuple(f"Ciclo {k}: de {k * ta} a {(k + 1) * ta} ns. " + (f"B mira en {v[0]}: lo ve." if v else "B no mira: se pierde.") for k, v in hits.items()), x)


def _when(r) -> Task:
    while True:
        ta, tb, off, stages, k = r.randint(5, 30), r.randint(5, 30), r.randint(1, 4), r.choice((2, 2, 3)), r.randint(1, 6)
        t = k * ta
        first = off + max(0, (t - off + tb - 1) // tb) * tb
        if first != t:
            break
    right = first + (stages - 1) * tb
    x = X.Link("toggle", str(ta), str(tb), str(off), "0", "0", stages, str(k))
    return Task("when", "La señal cambia de nivel en un flanco de A y entra en B por un sincronizador. ¿En qué instante, en ns, cambia el último biestable?", (f"Periodo de A: {ta} ns", f"Periodo de B: {tb} ns; primer flanco en {off} ns", f"Biestables seguidos: {stages}", f"Cambia en el flanco {k} de A, contando desde el 0"), str(right),
                _slips(str(right), [(first, "Ahí cambia el primer biestable. Faltan los demás."), (first + stages * tb, "Sobra un ciclo: el primer flanco ya cuenta."), (t + stages * tb, "Hay que contar desde el flanco de B, no desde que cambia la señal."), (t + (stages - 1) * tb, "Hay que contar desde el flanco de B, no desde que cambia la señal.")]),
                (f"Cambia en {k} · {ta} = {t} ns", f"El siguiente flanco de B es en {first} ns", f"{first} + {stages - 1} · {tb} = {right} ns"), x)


def _hold(r) -> Task:
    while True:
        ta, tb, su, ho = r.randint(4, 12), r.randint(15, 60), r.randint(1, 2), r.randint(1, 2)
        need = tb + su + ho
        n = -(-need // ta)
        if need % ta:
            break
    x = X.Link("pulse", str(ta), str(tb), "0", str(su), str(ho), 2, ", ".join(str(k) for k in range(1, 1 + n)) if n <= X.MAX_AT else "1")
    return Task("hold", "¿Cuántos ciclos de A tiene que aguantar la señal para que B la vea seguro, caiga como caiga?", (f"Periodo de A: {ta} ns", f"Periodo de B: {tb} ns", f"Setup: {su} ns", f"Hold: {ho} ns"), str(n),
                _slips(str(n), [(need // ta, "Hay que redondear hacia arriba: así se queda corta."), (-(-tb // ta), "Faltan el setup y el hold: la señal tiene que estar quieta alrededor del flanco."), (need, "Eso son los ns. Falta pasarlos a ciclos de A.")]),
                (f"Tiene que durar {tb} + {su} + {ho} = {need} ns", f"{need} / {ta} = {need / ta:.2f}".replace(".", ",") + f" → {n} ciclos"), x)


def _gray(r) -> Task:
    bits = r.choice((3, 4, 4, 5))
    n = r.randrange(3, 1 << bits)
    f = lambda v: format(v, f"0{bits}b")  # noqa: E731
    back, k = 0, n                                          # al revés: de Gray a binario
    while k:
        back ^= k
        k >>= 1
    b = f(n)
    return Task("gray", "Escribe el número en código Gray.", (f"El {n}, con {bits} bits",), f(X.gray(n)), _slips(f(X.gray(n)), [(b, "Ese es el número en binario."), (f(back), "Eso es leerlo como Gray y pasarlo a binario: al revés."), (f(X.gray(n))[::-1], "Están los bits al revés.")]),
                (f"{n} = {b}", f"El primer bit se queda: {b[0]}", *(f"{b[i - 1]} ⊕ {b[i]} = {int(b[i - 1] != b[i])}" for i in range(1, bits))), None)


def task(kind: str, seed: int) -> Task:
    return {"count": _count, "when": _when, "hold": _hold, "gray": _gray}[kind](random.Random(f"cdc-{kind}-{seed}"))


def judge(text: str, t: Task) -> tuple[bool, str]:
    v = re.sub(r"\s|ns$", "", text)
    if not re.fullmatch(r"\d{1,9}", v):
        raise ValidationError("Escribe un número entero." if t.kind != "gray" else "Escribe los bits, como 0110.")
    if t.kind == "gray":
        if set(v) - {"0", "1"}:
            raise ValidationError("Escribe los bits, como 0110.")
        if len(v) != len(t.answer):
            return False, f"Son {len(t.answer)} bits."
    else:
        v = str(int(v))
    return (True, "Correcto.") if v == t.answer else (False, dict(t.slips).get(v, "No es eso."))


__all__ = ["HINTS", "TASKS", "Task", "judge", "task"]

# SPDX-License-Identifier: MIT
"""Ejercicios de tiempos de memoria, con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import ceil

from academic_core.application import logic_memory_timing as M
from academic_core.errors import ValidationError

TASKS = (("room", "Cuánto puede tardar"), ("waits", "Cuántas esperas"), ("strobe", "Desde RD"), ("clock", "El reloj más rápido"))
HINTS = {"room": "460", "waits": "1", "strobe": "205", "clock": "20"}
_UNIT = {"room": "ns", "waits": "", "strobe": "ns", "clock": "MHz"}


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    unit: str
    slips: tuple[tuple[str, str], ...]
    steps: tuple[str, ...]
    link: M.Link


def _make(kind: str, text: str, given, right: Fraction, slips, steps, link: M.Link) -> Task:
    seen: list[tuple[Fraction, str]] = []
    for v, why in slips:                                    # las que se confundirían con otra no se cuentan
        if v >= 0 and abs(v - right) > abs(right) / 40 and all(abs(v - o) > max(v, o) / 80 for o, _w in seen):
            seen.append((v, why))
    return Task(kind, text, tuple(given), M.say(right), _UNIT[kind], tuple((M.say(v), w) for v, w in seen), tuple(steps), link)


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"memtime-{kind}-{seed}")
    f = r.choice((5, 8, 10, 20, 25, 40, 50))
    t = Fraction(1000, f)
    n = r.choice((3, 4))
    small = lambda a, b: max(1, round(float(t) * r.randint(a, b) / 100))  # noqa: E731
    ad, su, dec, rd = small(10, 35), small(5, 18), small(5, 15), small(8, 30)
    sig = {"addr": ("1", str(ad)), "rd": ("2", str(rd)), "rdEnd": (str(n), "0"), "look": (str(n), "")}
    base = [f"Reloj: {f} MHz ({M.say(t)} ns)", f"La dirección sale {ad} ns después de empezar el ciclo 1", f"El dato se lee al empezar el ciclo {n}, y tiene que estar {su} ns antes"]
    span = (n - 1) * t
    link = lambda memory, glue=None: M.Link(f"{f} MHz", str(n), sig, {"setup": str(su)}, memory, glue or {})  # noqa: E731
    if kind == "strobe":
        right = (n - 2) * t - rd - su
        return _make(kind, "¿Cuánto puede tardar la memoria en dar el dato desde que baja RD?", (base[0], f"RD baja {rd} ns después de empezar el ciclo 2", base[2]), right,
                     ((span - rd - su, "RD baja en el ciclo 2, no en el 1."), ((n - 2) * t - su, "Falta lo que tarda RD en bajar."), ((n - 2) * t - rd, "El dato tiene que estar un poco antes de leerse.")),
                     (f"Del ciclo 2 al {n}: {n - 2} · {M.say(t)} = {M.say((n - 2) * t)} ns", f"{M.say((n - 2) * t)} − {rd} − {su} = {M.say(right)} ns"), link({"oe": M.say(right)}))
    if kind == "room":
        right = span - ad - dec - su
        return _make(kind, "¿Cuánto puede tardar la memoria en dar el dato desde que se activa su CS?", (*base, f"Decodificador: {dec} ns"), right,
                     ((span - ad - su, "Falta el decodificador, que retrasa el CS."), (span - dec - su, "Falta lo que tarda en salir la dirección."), (span - ad - dec, "El dato tiene que estar un poco antes de leerse."), (n * t - ad - dec - su, f"Al empezar el ciclo {n} han pasado {n - 1}, no {n}.")),
                     (f"Hasta que se lee: {n - 1} · {M.say(t)} = {M.say(span)} ns", f"{M.say(span)} − {ad} − {dec} − {su} = {M.say(right)} ns"), link({"ce": M.say(right)}, {"dec": str(dec)}))
    if kind == "waits":
        want = r.randint(0, 4)
        have = span - ad - dec - su
        slow = max(1, int(have + (want - 1) * t + t * r.randint(15, 90) / 100)) if want else max(1, int(have * r.randint(60, 95) / 100))
        right = max(0, ceil((slow - have) / t))
        without = max(0, ceil((slow - have - dec) / t))
        slips = [(Fraction(right - 1), "Las esperas son ciclos enteros: se redondea hacia arriba.")] if right else [(Fraction(1), "Ya llega a tiempo sin esperar.")]
        if without != right:
            slips.insert(0, (Fraction(without), "Falta el decodificador."))
        slips.append((Fraction(right + 1), "Con una menos ya llega."))
        return _make(kind, "¿Cuántos ciclos de espera hacen falta para leer?", (*base, f"Decodificador: {dec} ns", f"Memoria: {slow} ns desde su CS"), Fraction(right), slips,
                     (f"Hay {n - 1} · {M.say(t)} − {ad} − {dec} − {su} = {M.say(have)} ns", *((f"Faltan {M.say(slow - have)} ns: {M.say(slow - have)} / {M.say(t)} = {M.say((slow - have) / t)}, y se redondea a {right}",) if right else ("Es bastante: no hace falta esperar",))), link({"ce": str(slow)}, {"dec": str(dec)}))
    aa = r.randrange(20, 200, 5)
    total = ad + aa + su
    right = Fraction((n - 1) * 1000, total)
    return _make("clock", "¿Cuál es el reloj más rápido con el que se lee bien sin esperas?", (*base[1:], f"Memoria: {aa} ns desde la dirección"), right,
                 ((Fraction(1000, total), f"Hay {n - 1} ciclos para llegar, no uno."), (Fraction(n * 1000, total), f"Al empezar el ciclo {n} han pasado {n - 1}, no {n}."), (Fraction((n - 1) * 1000, ad + aa), "El dato tiene que estar un poco antes de leerse."), (Fraction((n - 1) * 1000, aa), "También cuentan la salida de la dirección y lo que el dato tiene que adelantarse.")),
                 (f"{ad} + {aa} + {su} = {total} ns", f"Caben en {n - 1} ciclos: T = {total} / {n - 1} = {M.say(Fraction(total, n - 1))} ns", f"f = 1 / T = {M.say(right)} MHz"),
                 M.Link(f"{f} MHz", str(n), sig, {"setup": str(su)}, {"aa": str(aa)}, {}))


def judge(text: str, t: Task) -> tuple[bool, str]:
    """Las esperas, exactas; lo demás, con un error de hasta el 1 %."""
    clean = text.strip().removesuffix(t.unit).strip().replace(",", ".")
    try:
        v = Decimal(clean)
        ok = v.is_finite() and abs(v) < 10**9
    except InvalidOperation:
        ok = False
    if not ok:
        raise ValidationError(f"Escribe un número, en {t.unit}." if t.unit else "Escribe un número.")
    near = lambda s, k: abs(float(v) - float(s.replace(",", "."))) <= (0 if t.kind == "waits" else k * abs(float(s.replace(",", ".")))) + 1e-9  # noqa: E731
    if near(t.answer, 0.01):
        return True, "Correcto."
    return False, next((why for s, why in t.slips if near(s, 0.005)), "No es eso.")


__all__ = ["HINTS", "TASKS", "Task", "judge", "task"]

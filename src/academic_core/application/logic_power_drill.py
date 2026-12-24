# SPDX-License-Identifier: MIT
"""Ejercicios de consumo, con las equivocaciones de siempre (UI-11)."""

from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction

from academic_core.application import logic_power as P
from academic_core.errors import ValidationError

TASKS = (("switch", "Por conmutar"), ("gate", "Con el reloj parado"), ("scale", "Menos tensión"), ("energy", "Energía de una tarea"))
UNITS = {"switch": "mW", "gate": "%", "scale": "%", "energy": "µJ"}
HINTS = {"switch": "12,5", "gate": "40", "scale": "36", "energy": "80"}


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    given: tuple[str, ...]
    answer: str
    unit: str
    slips: tuple[tuple[str, str], ...]
    steps: tuple[str, ...]
    chip: P.Chip | None


def said(v) -> str:
    """Hasta tres cifras tras la coma."""
    return f"{float(v):.3f}".rstrip("0").rstrip(".").replace(".", ",")


def _slips(right: Fraction, pairs) -> tuple[tuple[str, str], ...]:
    out: dict[str, str] = {}
    for v, t in pairs:
        if abs(float(v) - float(right)) > 0.02 * abs(float(right)) and said(v) != "0":
            out.setdefault(said(v), t)
    return tuple(out.items())


def _dec(v: Fraction) -> str:
    return said(v)


def _switch(r) -> Task:
    act, cap, v, f = Fraction(r.choice((5, 10, 15, 20, 25)), 100), r.randrange(50, 1000, 50), Fraction(r.choice((8, 9, 11, 12, 15, 18)), 10), r.randrange(100, 1000, 100)
    right = act * cap * v * v * f / 1000                    # pF · MHz = µW
    chip = P.Chip((P.Block("circuito", f"{cap} pF", _dec(act)),), _dec(v), f"{f} MHz")
    return Task("switch", "¿Qué potencia gasta por conmutar?", (f"Capacidad: {cap} pF", f"Actividad: {_dec(act)}", f"Tensión: {_dec(v)} V", f"Reloj: {f} MHz"), said(right), "mW",
                _slips(right, [(right / 2, "La fuente da C·V² en cada subida: la mitad se pierde al cargar y la otra al descargar. No se divide entre 2."), (act * cap * v * f / 1000, "La tensión va al cuadrado."), (cap * v * v * f / 1000, "Falta la actividad: no conmuta todo en cada ciclo.")]),
                (f"α·C·V²·f = {_dec(act)} · {cap} pF · ({_dec(v)} V)² · {f} MHz = {said(right)} mW",), chip)


def _gate(r) -> Task:
    ck, logic, busy = r.randrange(20, 100, 10), r.randrange(50, 300, 10), r.randrange(10, 90, 10)
    whole, idle = ck + logic, 100 - busy
    # la lógica también deja de conmutar; una parte aparte, siempre en marcha
    rest = r.randrange(20, 200, 20)
    right = Fraction(whole * idle, whole + rest)
    return Task("gate", "Se para el reloj de un bloque cuando no trabaja, y entonces tampoco conmuta su lógica. ¿Cuánto baja, en %, el consumo de todo el circuito?", (f"Reloj del bloque: {ck} mW", f"Lógica del bloque: {logic} mW", f"El resto del circuito: {rest} mW, siempre en marcha", f"El bloque trabaja el {busy} % del tiempo"), said(right), "%",
                _slips(right, [(idle, "Eso es lo que baja el bloque, no todo el circuito."), (Fraction(whole * busy, whole + rest), "Se ahorra mientras no trabaja, no mientras trabaja."), (Fraction(ck * idle, whole + rest), "Con el reloj parado tampoco conmuta la lógica del bloque.")]),
                (f"Antes: {ck} + {logic} + {rest} = {whole + rest} mW", f"El bloque ahorra {whole} · {idle} % = {said(Fraction(whole * idle, 100))} mW", f"{said(Fraction(whole * idle, 100))} / {whole + rest} = {said(right)} %"), None)


def _scale(r) -> Task:
    v0, dv, df = Fraction(r.choice((10, 12, 15)), 10), r.choice((10, 20, 30, 40)), r.choice((0, 0, 10, 20, 30, 50))
    a, b = Fraction(100 - dv, 100), Fraction(100 - df, 100)
    right = (1 - a * a * b) * 100
    v1 = v0 * a
    return Task("scale", "Se baja la tensión" + (" y también el reloj" if df else " sin tocar el reloj") + ". ¿Cuánto baja, en %, la potencia por conmutar?", (f"Tensión: de {_dec(v0)} V a {_dec(v1)} V", *((f"Reloj: de 500 MHz a {_dec(500 * b)} MHz",) if df else ())), said(right), "%",
                _slips(right, [((1 - a * b) * 100, "La tensión va al cuadrado."), (a * a * b * 100, "Eso es lo que queda, no lo que baja."), ((1 - a * a) * 100, "Falta contar que el reloj también va más despacio."), (dv + df, "Los porcentajes no se suman: se multiplica lo que queda de cada cosa.")]),
                (f"Queda ({_dec(v1)} / {_dec(v0)})²" + (f" · {_dec(500 * b)} / 500" if df else "") + f" = {said(a * a * b)}", f"Baja el {said(right)} %"), None)


def _energy(r) -> Task:
    cap, v, n, f, leak = r.randrange(20, 200, 20), Fraction(r.choice((8, 9, 10, 12)), 10), r.randint(1, 9), r.choice((100, 200, 250, 500, 1000)), r.randrange(10, 70, 10)
    t = Fraction(n * 1000, f)                               # ms
    switch, lost = cap * v * v * n, leak * v * t            # pF·V²·10⁶ = µJ; mA·V·ms = µJ
    right = switch + lost
    return Task("energy", "¿Qué energía gasta la tarea, si al acabar se apaga?", (f"Capacidad que conmuta en cada ciclo: {cap} pF", f"Tensión: {_dec(v)} V", f"Fugas: {leak} mA", f"La tarea: {n} millones de ciclos a {f} MHz"), said(right), "µJ",
                _slips(right, [(switch, "Faltan las fugas mientras dura la tarea."), (lost, "Falta lo que gasta por conmutar."), (switch / 2 + lost, "En cada subida la fuente da C·V², no la mitad.")]),
                (f"Conmutar: {cap} pF · ({_dec(v)} V)² · {n}·10⁶ = {said(switch)} µJ", f"Dura {n}·10⁶ / {f} MHz = {said(t)} ms", f"Fugas: {leak} mA · {_dec(v)} V · {said(t)} ms = {said(lost)} µJ", f"Total: {said(right)} µJ"),
                P.Chip((P.Block("circuito", f"{cap} pF", "1", "0", f"{leak} mA"),), _dec(v), f"{f} MHz", cycles=f"{n}M", limit=f"{said(2 * t)} ms"))


def task(kind: str, seed: int) -> Task:
    return {"switch": _switch, "gate": _gate, "scale": _scale, "energy": _energy}[kind](random.Random(f"power-{kind}-{seed}"))


def judge(text: str, t: Task) -> tuple[bool, str]:
    """Vale con un error de hasta el 1 %."""
    clean = text.strip().removesuffix(t.unit).strip().replace(",", ".")
    try:
        v = Decimal(clean)
    except InvalidOperation:
        raise ValidationError(f"Escribe un número, en {t.unit}.") from None
    if not v.is_finite() or abs(v) > 10**9:
        raise ValidationError(f"Escribe un número, en {t.unit}.")
    near = lambda s, k: abs(float(v) - float(s.replace(",", "."))) <= k * abs(float(s.replace(",", "."))) + 1e-9  # noqa: E731
    if near(t.answer, 0.01):
        return True, "Correcto."
    return False, next((why for s, why in t.slips if near(s, 0.005)), "No es eso.")


__all__ = ["HINTS", "TASKS", "Task", "UNITS", "judge", "said", "task"]

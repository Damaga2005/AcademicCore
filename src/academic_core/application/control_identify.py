# SPDX-License-Identifier: MIT
"""Control, «De una medida»: la tabla de un ensayo de escalón y el modelo que mejor la sigue. Los ajustes son de ``control_models.step_fit``."""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from decimal import Decimal
from statistics import median

from academic_core.application.physics_data import line, said
from academic_core.application.physics_desk import shown, with_unit
from academic_core.application.point_table import Table, number, parse
from academic_core.domain.circuits.control import identification as I
from academic_core.domain.circuits.control_models import step_fit as F
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.errors import ValidationError

SHAPES = (("auto", "La que mejor encaje"), ("first", "Primer orden"), ("first_late", "Primer orden con retardo"), ("two_poles", "Dos polos reales"), ("two_poles_late", "Dos polos reales con retardo"),
          ("second", "Segundo orden que oscila"), ("second_late", "Segundo orden que oscila, con retardo"))
_NAMES = dict(SHAPES)
_TIME = {"": 1.0, "s": 1.0, "ms": 1e-3, "us": 1e-6, "µs": 1e-6, "μs": 1e-6, "ns": 1e-9, "min": 60.0, "h": 3600.0}
_INPUT = re.compile(r"(?:u|entrada|escal[oó]n|mando|input|step|consigna|referencia)(?:[_ ].*|\d*)", re.I)
#: más muestras que estas no afinan nada y tardan: se toma una de cada tantas
MOST = 600
FIELDS = {"amp": "", "at": "", "shape": "auto"}


@dataclass
class Found:
    """``fits``: cada forma con lo que encaja; ``fit``: la elegida; ``dots``/``curve``/``rest`` en segundos y en la unidad de la salida."""

    kpi: list[dict] = field(default_factory=list)
    formula: str = ""
    name: str = ""
    shape: str = ""
    fits: list[dict] = field(default_factory=list)
    classic: list[list[str]] = field(default_factory=list)
    tuning: list[list[str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    read: str = ""
    given: dict = field(default_factory=dict)                  # el escalón que se ha usado: amp y at
    dots: list[tuple[float, float]] = field(default_factory=list)
    curve: list[tuple[float, float]] = field(default_factory=list)
    rest: list[tuple[float, float]] = field(default_factory=list)
    unit: str = ""
    loop: str = ""                                             # la planta, como se escribe en «El lazo»
    padded: bool = False                                       # el retardo va allí aproximado
    pi: dict[str, str] = field(default_factory=dict)           # el PI de la tabla, como se escribe allí
    named: bool = False                                        # la entrada viene en la tabla
    error: str = ""


def _key(fit: F.StepFit) -> str:
    return fit.shape + ("_late" if fit.delayed else "")


def _write(v: float) -> str:
    """Un número como se escribe en «G(s)», sin exponente."""
    return format(Decimal(f"{v:.6g}"), "f")


def _written(text: str, what: str, usual: float) -> float:
    if not str(text).strip():
        return usual
    v = number(str(text))
    if v is None:
        raise ValidationError(f"{what} tiene que ser un número")
    return v


def _step_of(t: list[float], u: list[float]) -> tuple[float, float]:
    """Cuánto salta la entrada y cuándo."""
    k = max(range(1, len(u)), key=lambda i: abs(u[i] - u[i - 1]))
    before, after = median(u[:k]), median(u[k:])
    if u[k] == u[k - 1] or abs(after - before) < 1e-12 * max(map(abs, u)):
        if max(u) != min(u):
            raise ValidationError("La entrada no es un escalón: cambia más de una vez")
        if u[0] == 0:
            raise ValidationError("La entrada no cambia: no hay ningún escalón")
        return u[0], t[0]                                      # ya estaba puesto cuando empieza la medida
    jump = after - before
    if any(abs(v - before) > 0.2 * abs(jump) for v in u[:k]) or any(abs(v - after) > 0.2 * abs(jump) for v in u[k + 1:]):
        raise ValidationError("La entrada no es un escalón: cambia más de una vez")
    return jump, t[k]


def _columns(table: Table) -> tuple[int, int | None]:
    """La columna de la salida y, si viene, la de la entrada."""
    rest = list(range(1, len(table.columns)))
    named = [i for i in rest if _INPUT.fullmatch(table.columns[i].name.strip())]
    if len(rest) > 1 and not named:                            # sin nombre que lo diga: la que solo toma dos valores
        named = [i for i in rest if len({r[i] for r in table.rows}) == 2][:1]
    if len(rest) - len(named) < 1:
        raise ValidationError("Falta la columna de la salida")
    return next(i for i in rest if i not in named[:1]), named[0] if named else None


def _samples(table: Table) -> tuple[list[float], list[float], list[float] | None, str, str, list[str]]:
    if len(table.columns) < 2 or not table.rows:
        raise ValidationError("Hacen falta dos columnas: el tiempo y la salida")
    y, u = _columns(table)
    heads = table.columns
    if heads[0].unit not in _TIME:
        raise ValidationError(f"La primera columna es el tiempo, y «{heads[0].unit}» no es una unidad de tiempo")
    rows = [(r[0] * _TIME[heads[0].unit], r[y], r[u] if u is not None else 0.0) for r in table.rows if r[0] is not None and r[y] is not None and (u is None or r[u] is not None)]
    notes = []
    if any(b[0] < a[0] for a, b in zip(rows, rows[1:])):
        rows.sort(key=lambda r: r[0])
        notes.append("Las filas no venían ordenadas por el tiempo: se han ordenado.")
    if any(b[0] == a[0] for a, b in zip(rows, rows[1:])):
        raise ValidationError("Hay dos medidas del mismo instante")
    return [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows] if u is not None else None, heads[y].name, heads[y].unit, notes


def _told(fit: F.StepFit) -> str:
    p = {k: shown(v, 4) for k, v in fit.params.items()}
    late = f"·e^(−{p['delay']}·s)" if fit.delayed and fit.params["delay"] > 0 else ""
    if fit.shape == "first":
        return f"{p['gain']}{late} / ({p['tau']}·s + 1)"
    if fit.shape == "two_poles":
        return f"{p['gain']}{late} / (({p['tau1']}·s + 1)·({p['tau2']}·s + 1))"
    w, z = fit.params["wn"], fit.params["zeta"]
    return f"{shown(fit.params['gain'] * w * w, 4)}{late} / (s² + {shown(2 * z * w, 4)}·s + {shown(w * w, 4)})"


def _plant(fit: F.StepFit) -> str:
    """La planta para «El lazo»; el retardo, como el cociente (1 − Ls/2)/(1 + Ls/2)."""
    p = fit.params
    low = {"first": lambda: f"({_write(p['tau'])}s+1)", "two_poles": lambda: f"(({_write(p['tau1'])}s+1)({_write(p['tau2'])}s+1))",
           "second": lambda: f"({_write(1 / p['wn'] ** 2)}s^2+{_write(2 * p['zeta'] / p['wn'])}s+1)"}[fit.shape]()
    half = _write(p["delay"] / 2)
    return f"{_write(p['gain'])}(1-{half}s)/((1+{half}s){low})" if p["delay"] > 0 else f"{_write(p['gain'])}/{low}"


def _sure(name: str, v: float, u: float, unit: str) -> str:
    """El valor con su error; con datos sin ruido el error no dice nada y no se pone."""
    return said(line(name, v, u, unit)) if u > 2e-5 * abs(v) else said(line(name, v, 0.0, unit))


def _tiles(fit: F.StepFit, unit: str, amp: float) -> list[dict]:
    p, e = fit.params, fit.errors
    names = {"tau": ("Constante de tiempo τ", "s"), "tau1": ("Constante de tiempo mayor τ₁", "s"), "tau2": ("Constante de tiempo menor τ₂", "s"), "zeta": ("Amortiguamiento ζ", ""), "wn": ("Frecuencia natural ω_n", "rad/s")}
    out = [("Ganancia K", "gain", unit, "por cada unidad de entrada"), *((names[k][0], k, names[k][1], "") for k in names if k in p), *([("Retardo L", "delay", "s", "")] if fit.delayed else []), ("Valor de partida", "y0", unit, "antes del escalón")]
    rows = [{"name": n, "value": _sure(n, p[k], e.get(k, 0.0), u), "note": note} for n, k, u, note in out]
    end = p["y0"] + p["gain"] * amp
    return [*rows, {"name": "Valor al que tiende", "value": with_unit(shown(end, 4), unit), "note": ""}, {"name": "Lo que se separa, de media", "value": with_unit(shown(fit.rms, 3), unit), "note": f"R² = {shown(fit.r2, 5)}"}]


def _classic(fit: F.StepFit, t: list[float], y: list[float], amp: float, at: float) -> list[list[str]]:
    """Lo mismo con las fórmulas de clase, que usan otra cuenta: la recta del logaritmo, o el pico."""
    if fit.shape == "two_poles" or at < t[0]:
        return []
    try:
        args = ([Decimal(repr(v)) for v in t], [Decimal(repr(v)) for v in y], Decimal(repr(amp)), Decimal(repr(at)))
        if fit.shape == "first":
            c = I.first_order_fit(*args)
            rows = [("K", c.gain, "gain", ""), ("τ", c.tau, "tau", "s"), ("L", c.delay, "delay", "s")]
        else:
            c = I.second_order_fit(*args)
            rows = [("K", c.gain, "gain", ""), ("ζ", c.zeta, "zeta", ""), ("ω_n", c.omega_n, "wn", "rad/s")]
    except (ControlError, ArithmeticError):
        return []
    return [[name, with_unit(shown(float(v), 4), u), with_unit(shown(fit.params[k], 4), u)] for name, v, k, u in rows]


def _tuning(fit: F.StepFit) -> list[list[str]]:
    p, e = fit.params, fit.errors
    if fit.shape != "first" or not fit.delayed or p["delay"] <= 2 * e.get("delay", math.inf):
        return []
    return [[kind, shown(v["kp"], 4), with_unit(shown(v["ti"], 4), "s") if "ti" in v else "—", with_unit(shown(v["td"], 4), "s") if "td" in v else "—"] for kind, v in F.reaction_curve(p["gain"], p["tau"], p["delay"]).items()]


def _doubts(out: Found, fit: F.StepFit, t: list[float], digit: float) -> None:
    rest = [v for _t, v in out.rest]
    n = len(rest)
    power = math.fsum(v * v for v in rest)
    if power and fit.rms > digit and n >= 12:
        near = math.fsum(a * b for a, b in zip(rest, rest[1:])) / power
        if near > max(0.35, 3 / math.sqrt(n)):
            out.notes.append("Lo que sobra no parece ruido: se va varias muestras seguidas hacia el mismo lado. Esta forma no lo explica todo.")
    if "short" in fit.warnings:
        out.notes.append("La medida acaba antes de que la salida se estabilice (menos de 3 constantes de tiempo): la ganancia y la constante de tiempo quedan poco seguras.")
    loose = [k for k in fit.errors if k != "y0" and not fit.errors[k] < 0.3 * abs(fit.params[k]) and k != "delay"]
    if loose:
        out.notes.append("Con estos datos no se puede fijar bien algún valor: su error es de más del 30 %. Prueba una forma más sencilla.")
    if fit.delayed and fit.params["delay"] < 2 * fit.errors.get("delay", 0.0):
        out.notes.append("El retardo es más pequeño que su propio error: puede que no haya.")


def study(asked: dict[str, str]) -> Found:
    """``asked``: text (la tabla), amp y at (el escalón; vacíos: 1 y el instante 0, o lo que diga la tabla) y shape."""
    asked = FIELDS | asked
    try:
        table = parse(asked["text"])
        t, y, u, name, unit, notes = _samples(table)
        out = Found(name=name, unit=unit, notes=notes, named=u is not None)
        jump, when = _step_of(t, u) if u else (1.0, 0.0)
        every = math.ceil(len(t) / MOST)
        t, y = t[::every], y[::every]
        if every > 1:
            out.notes.append(f"Son muchas muestras: se ha usado una de cada {every}.")
        amp, at = _written(asked["amp"], "El tamaño del escalón", jump), _written(asked["at"], "El instante del escalón", when)
        if amp == 0:
            raise ValidationError("El tamaño del escalón no puede ser cero")
        if sum(v > at for v in t) < 7:
            raise ValidationError("Hacen falta al menos 7 medidas después del escalón")
        if max(y) == min(y):
            raise ValidationError("La salida no cambia")
    except ValidationError as exc:
        return Found(error=re.sub(r"^[A-Z_]+: ", "", str(exc)))
    try:
        fits = F.compare(t, y, amp, at)
    except (ControlError, ArithmeticError):
        return Found(error="No se ha encontrado un modelo que siga estos datos")
    keys = {_key(f): f for f in fits}
    fit = keys.get(asked["shape"], fits[0])
    out.shape, out.formula, out.loop, out.unit = _key(fit), "G(s) = " + _told(fit), _plant(fit), unit
    out.given = {"amp": shown(amp, 6), "at": shown(at, 6)}
    out.read = f"{len(table.rows)} medidas; el escalón es de {shown(amp, 4)} y entra en t = {shown(at, 4)} s" + (", leído de la tabla" if u else "")
    out.kpi = _tiles(fit, unit, amp)
    out.fits = [{"id": _key(f), "name": _NAMES[_key(f)], "cells": [_NAMES[_key(f)], with_unit(shown(f.rms, 3), unit), shown(f.r2, 5), f"+{shown(f.score - min(x.score for x in fits), 3)}" if f.score > min(x.score for x in fits) else "0"]} for f in fits]
    out.classic, out.tuning = _classic(fit, t, y, amp, at), _tuning(fit)
    out.padded = fit.params["delay"] > 0
    if out.tuning:
        pi = F.reaction_curve(*(fit.params[k] for k in ("gain", "tau", "delay")))["PI"]
        out.pi = {k: _write(v) for k, v in pi.items()}
    out.dots = list(zip(t, y))
    out.curve = [(x, fit.value(x)) for x in sorted({*(t[0] + (t[-1] - t[0]) * k / 300 for k in range(301)), at + fit.params["delay"]}) if t[0] <= x <= t[-1]]
    out.rest = [(x, v - w) for x, v, w in zip(t, y, fit.predicted)]
    _doubts(out, fit, t, table.steps[1])
    return out


def _made(head: str, times: list[float], value, noise: float, seed: int, places: int = 2, entry=None) -> str:
    r = random.Random(seed)
    return "\n".join([head, *(", ".join([f"{t:g}", *([f"{entry(t):g}"] if entry else []), f"{value(t) + r.gauss(0, noise):.{places}f}"]) for t in times)])


def _rise(t: float, late: float, tau: float) -> float:
    return 0.0 if t <= late else 1 - math.exp(-(t - late) / tau)


def _swing(t: float, z: float, w: float) -> float:
    r = math.sqrt(1 - z * z)
    return 0.0 if t <= 0 else 1 - math.exp(-z * w * t) * (math.cos(w * r * t) + z / r * math.sin(w * r * t))


#: Ensayos simulados: (id, nombre, tabla, escalón, con qué se han hecho)
EXAMPLES = (
    ("oven", "Un horno", _made("t (min), T (°C)", [i for i in range(61)], lambda t: 22 + 180 * _rise(t, 4, 11), 0.8, 11, 1), {"amp": "60"}, "K = 3 °C por cada % de potencia, τ = 11 min y retardo de 4 min, con ruido de 0,8 °C"),
    ("motor", "Un motor, con la entrada en la tabla", _made("t (s), u (V), n (rad/s)", [round(i * 0.02, 2) for i in range(76)], lambda t: 90 * _rise(t, 0.3, 0.18), 0.9, 5, 1, lambda t: 6.0 if t >= 0.3 else 0.0), {}, "K = 15 rad/s por voltio y τ = 0,18 s, con ruido de 0,9 rad/s"),
    ("mass", "Una masa con un muelle", _made("t (s), x (mm)", [round(i * 0.05, 2) for i in range(81)], lambda t: 8 * _swing(t, 0.25, 5), 0.08, 3), {"amp": "2"}, "K = 4 mm/N, ζ = 0,25 y ω_n = 5 rad/s, con ruido de 0,08 mm"),
)


__all__ = ["EXAMPLES", "FIELDS", "Found", "MOST", "SHAPES", "study"]

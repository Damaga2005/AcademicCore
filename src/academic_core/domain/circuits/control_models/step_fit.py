# SPDX-License-Identifier: MIT
"""El modelo de un sistema a partir de su respuesta medida a un escalón.

Mínimos cuadrados sobre la curva entera, con ruido y con muestras a cualquier paso, para tres formas con retardo ``L``::

    first      K/(τs + 1)
    two_poles  K/((τ₁s + 1)(τ₂s + 1)),  τ₁ ≥ τ₂
    second     K ω_n²/(s² + 2ζω_n s + ω_n²),  0 < ζ < 1

El valor inicial y la ganancia entran de forma lineal y se despejan; lo demás se busca desde una rejilla con Nelder-Mead. Es un
método numérico en coma flotante: da un mínimo, no la prueba de que no haya otro mejor. Las incertidumbres salen de la
linealización alrededor del mínimo, con el ruido estimado de los propios restos; suponen que la forma elegida es la buena.

:mod:`identification` tiene las fórmulas de siempre (logaritmos y sobreimpulso), en aritmética exacta.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus

SHAPES = ("first", "two_poles", "second")
#: muestras como mucho al tantear la rejilla
_ROUGH = 80
MAX_SAMPLES = 5000
#: ΔAICc desde el que una forma es claramente peor: e^(6/2) ≈ 20
CLEAR = 6.0


@dataclass(frozen=True)
class StepFit:
    """``params``/``errors``: gain, y0, delay y, según la forma, tau; tau1 y tau2; zeta y wn."""

    shape: str
    params: dict[str, float]
    errors: dict[str, float]                      # desviación típica; inf si los datos no lo fijan
    predicted: tuple[float, ...]
    rms: float
    r2: float
    score: float                                  # AICc: menor es mejor
    delayed: bool = True
    amplitude: float = 1.0
    step_time: float = 0.0
    warnings: tuple[str, ...] = field(default=())

    def value(self, t: float) -> float:
        p = self.params
        return p["y0"] + p["gain"] * self.amplitude * _unit(self.shape, _own(self.shape, p), t - self.step_time - p["delay"])


def _own(shape: str, p: dict[str, float]) -> tuple[float, ...]:
    return {"first": lambda: (p["tau"],), "two_poles": lambda: (p["tau1"], p["tau2"]), "second": lambda: (p["zeta"], p["wn"])}[shape]()


def _unit(shape: str, own: tuple[float, ...], t: float) -> float:
    """La respuesta de ganancia 1, ``t`` segundos después de que llegue el escalón."""
    if t <= 0:
        return 0.0
    if shape == "first":
        return -math.expm1(-t / own[0])
    if shape == "two_poles":
        a, b = own
        if abs(a - b) < 1e-6 * a:
            return 1 - math.exp(-t / a) * (1 + t / a)
        return 1 - (a * math.exp(-t / a) - b * math.exp(-t / b)) / (a - b)
    z, w = own
    root = math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * t) * (math.cos(w * root * t) + z / root * math.sin(w * root * t))


def _from_free(shape: str, q: Sequence[float]) -> tuple[float, ...]:
    """De lo que se busca, sin límites, a los parámetros."""
    if shape == "first":
        return (math.exp(q[0]),)
    if shape == "two_poles":
        return math.exp(q[0]), math.exp(q[0]) / (1 + math.exp(-q[1]))
    return 1 / (1 + math.exp(-q[0])), math.exp(q[1])


def _line(phi: list[float], y: Sequence[float]) -> tuple[float, float, float]:
    """``y = a + b·φ``: a, b y la suma de cuadrados que queda."""
    n = len(y)
    mp, my = math.fsum(phi) / n, math.fsum(y) / n
    spp = math.fsum((p - mp) ** 2 for p in phi)
    if spp <= 1e-18:
        return my, 0.0, math.fsum((v - my) ** 2 for v in y)
    b = math.fsum((p - mp) * (v - my) for p, v in zip(phi, y)) / spp
    a = my - b * mp
    return a, b, math.fsum((v - a - b * p) ** 2 for p, v in zip(phi, y))


def _descend(cost: Callable[[Sequence[float]], float], start: Sequence[float], size: Sequence[float], rounds: int = 400) -> tuple[list[float], float]:
    """Nelder-Mead."""
    n = len(start)
    points = [list(start)] + [[v + (size[i] if i == k else 0) for i, v in enumerate(start)] for k in range(n)]
    ranked = sorted(((cost(p), p) for p in points), key=lambda c: c[0])
    for _ in range(rounds):
        best, worst = ranked[0], ranked[-1]
        if worst[0] - best[0] <= 1e-14 * abs(best[0]) + 1e-300 and max(abs(a - b) for a, b in zip(worst[1], best[1])) < 1e-9:
            break
        mid = [math.fsum(p[1][i] for p in ranked[:-1]) / n for i in range(n)]

        def at(k: float, mid=mid, worst=worst) -> tuple[float, list[float]]:
            p = [m + k * (m - w) for m, w in zip(mid, worst[1])]
            return cost(p), p
        new = at(1.0)
        if new[0] < best[0]:
            new = min(new, at(2.0), key=lambda c: c[0])
        elif new[0] >= ranked[-2][0]:
            new = min(at(0.5), at(-0.5), key=lambda c: c[0])
            if new[0] >= worst[0]:
                ranked = [best] + [(cost(p), p) for p in ([(a + b) / 2 for a, b in zip(best[1], c[1])] for c in ranked[1:])]
                ranked.sort(key=lambda c: c[0])
                continue
        ranked[-1] = new
        ranked.sort(key=lambda c: c[0])
    return ranked[0][1], ranked[0][0]


def _inverse(m: list[list[float]]) -> list[list[float]] | None:
    n = len(m)
    rows = [[*r, *(1.0 if i == j else 0.0 for j in range(n))] for i, r in enumerate(m)]
    for c in range(n):
        k = max(range(c, n), key=lambda r: abs(rows[r][c]))
        if abs(rows[k][c]) < 1e-12:                         # las columnas vienen a escala 1
            return None
        rows[c], rows[k] = rows[k], rows[c]
        rows[c] = [v / rows[c][c] for v in rows[c]]
        for r in range(n):
            if r != c:
                rows[r] = [a - rows[r][c] * b for a, b in zip(rows[r], rows[c])]
    return [r[n:] for r in rows]


def _check(times: Sequence[float], values: Sequence[float], amplitude: float, step_time: float, fewest: int) -> None:
    def bad(why: str) -> ControlError:
        return ControlError(ControlStatus.INVALID, why)
    if len(times) != len(values):
        raise bad("times and values must have equal length")
    if not all(math.isfinite(v) for v in (*times, *values, amplitude, step_time)):
        raise bad("samples must be finite")
    if any(b <= a for a, b in zip(times, times[1:])):
        raise bad("times must be strictly increasing")
    if amplitude == 0:
        raise bad("amplitude must be non-zero")
    if len(times) > MAX_SAMPLES:
        raise bad(f"too many samples (max {MAX_SAMPLES})")
    if sum(t > step_time for t in times) < fewest:
        raise ControlError(ControlStatus.UNSUPPORTED, f"at least {fewest} samples after the step are needed")
    if max(values) == min(values):
        raise ControlError(ControlStatus.UNSUPPORTED, "response has no rise")


def fit_step(times: Sequence[float], values: Sequence[float], amplitude: float = 1.0, step_time: float = 0.0, shape: str = "first", delayed: bool = True) -> StepFit:
    """El modelo de forma ``shape`` que mejor sigue las muestras. ``delayed=False`` fija el retardo en cero."""
    if shape not in SHAPES:
        raise ControlError(ControlStatus.INVALID, f"unknown shape {shape!r}")
    t, y = [float(v) for v in times], [float(v) for v in values]
    own = 1 if shape == "first" else 2
    count = own + 2 + delayed                               # y0, ganancia, las propias y el retardo
    _check(t, y, amplitude, step_time, count + 1)
    since = [v - step_time for v in t]
    span = since[-1]
    every = max(1, len(t) // _ROUGH)
    rough_t, rough_y = since[::every], y[::every]
    scale = math.fsum((v - math.fsum(y) / len(y)) ** 2 for v in y)

    def cost_on(ts: list[float], ys: list[float]) -> Callable[[Sequence[float]], float]:
        def cost(q: Sequence[float]) -> float:
            late = q[own] * span if delayed else 0.0
            if not 0 <= late < span or any(abs(v) > 40 for v in q[:own]) or shape == "second" and abs(q[0]) > 12:
                return math.inf
            p = _from_free(shape, q)
            return _line([_unit(shape, p, v - late) for v in ts], ys)[2] / scale
        return cost

    taus = [math.log(span * k) for k in (0.01, 0.02, 0.05, 0.1, 0.2, 0.4, 1.0)]
    lates = (0.0, 0.03, 0.08, 0.15, 0.3, 0.5) if delayed else ()
    if shape == "first":
        ways = [(a,) for a in taus]
    elif shape == "two_poles":
        ways = [(a, r) for a in taus for r in (-3.0, 0.0, 3.0)]
    else:
        ways = [(z, math.log(w / span)) for z in (-2.5, -1.0, 0.0, 1.5) for w in (2, 4, 7, 12, 20, 35, 60)]
    starts = [(*w, d) for w in ways for d in lates] if delayed else ways
    tried = cost_on(rough_t, rough_y)
    first = sorted(starts, key=tried)[:4]
    cost = cost_on(since, y)
    size = [0.3] * own + [0.02] * delayed
    found = [_descend(tried, s, size, 120)[0] for s in first]
    q, left = min((_descend(cost, s, [v / 5 for v in size]) for s in found), key=lambda c: c[1])
    q, left = _descend(cost, q, [v / 20 for v in size])     # otra vuelta: Nelder-Mead a veces se queda corto
    if not math.isfinite(left):
        raise ControlError(ControlStatus.UNSUPPORTED, "no model of this shape follows the samples")

    p, late = _from_free(shape, q), (q[own] * span if delayed else 0.0)
    a, b, _sse = _line([_unit(shape, p, v - late) for v in since], y)
    names = {"first": ("tau",), "two_poles": ("tau1", "tau2"), "second": ("zeta", "wn")}[shape]
    params = {"gain": b / amplitude, "y0": a, "delay": late, **dict(zip(names, p))}
    fitted = [a + b * _unit(shape, p, v - late) for v in since]
    sse = math.fsum((u - v) ** 2 for u, v in zip(y, fitted))
    n = len(y)
    free = n - count
    errors = _errors(shape, params, names, since, amplitude, sse / free if free > 0 else 0.0, delayed)
    floor = (1e-12 * (max(y) - min(y))) ** 2 * n
    score = n * math.log(max(sse, floor) / n) + 2 * (count + 1) + (2 * (count + 1) * (count + 2) / (n - count - 2) if n > count + 2 else math.inf)
    warnings = []
    slow = p[0] if shape != "second" else 1 / (p[0] * p[1])
    if span - late < 3 * slow:
        warnings.append("short")                            # la medida acaba antes de que se estabilice: ganancia y τ van de la mano
    return StepFit(shape, params, errors, tuple(fitted), math.sqrt(sse / n), 1 - sse / scale, score, delayed, amplitude, step_time, tuple(warnings))


def _errors(shape: str, params: dict[str, float], names: tuple[str, ...], since: list[float], amplitude: float, noise: float, delayed: bool) -> dict[str, float]:
    keys = ["gain", "y0", *names, *(["delay"] if delayed else [])]
    span = since[-1]
    steps = {k: 1e-5 * (abs(params[k]) or 1.0) for k in keys} | {"delay": 1e-5 * span}
    if shape == "second":
        steps["zeta"] = 1e-4 * params["zeta"] * (1 - params["zeta"])

    def model(q: dict[str, float]) -> list[float]:
        return [q["y0"] + q["gain"] * amplitude * _unit(shape, _own(shape, q), v - q["delay"]) for v in since]
    columns = []
    for k in keys:
        up, down = model(params | {k: params[k] + steps[k]}), model(params | {k: params[k] - steps[k]})
        columns.append([(u - d) / (2 * steps[k]) for u, d in zip(up, down)])
    sizes = [math.sqrt(math.fsum(v * v for v in c)) for c in columns]
    if min(sizes) <= 0:
        return dict.fromkeys(keys, math.inf)
    unit = [[v / s for v in c] for c, s in zip(columns, sizes)]
    inverse = _inverse([[math.fsum(u * v for u, v in zip(a, b)) for b in unit] for a in unit])
    if inverse is None:
        return dict.fromkeys(keys, math.inf)
    return {k: math.sqrt(max(inverse[i][i], 0.0) * noise) / sizes[i] for i, k in enumerate(keys)}


def compare(times: Sequence[float], values: Sequence[float], amplitude: float = 1.0, step_time: float = 0.0) -> list[StepFit]:
    """Todas las formas, con retardo y sin él, de la que mejor encaja a la peor. Una letra más solo se admite si la forma sale unas 20 veces más verosímil (ΔAICc ≥ 6)."""
    found = []
    for shape, delayed in itertools.product(SHAPES, (False, True)):
        try:
            found.append(fit_step(times, values, amplitude, step_time, shape, delayed))
        except ControlError as exc:
            if exc.status == ControlStatus.INVALID:
                raise
            last = exc
    if not found:
        raise last
    top = min(f.score for f in found)
    letters = {id(f): (f.shape != "first") + f.delayed for f in found}
    return sorted(found, key=lambda f: (f.score - top >= CLEAR, letters[id(f)] if f.score - top < CLEAR else 0, f.score))


def reaction_curve(gain: float, tau: float, delay: float) -> dict[str, dict[str, float]]:
    """Las tablas de Ziegler-Nichols en lazo abierto, con la curva de reacción ``K, τ, L``."""
    if not (gain != 0 and tau > 0 and delay > 0):
        raise ControlError(ControlStatus.UNSUPPORTED, "the reaction curve needs a delay and a positive time constant")
    base = tau / (gain * delay)
    return {"P": {"kp": base}, "PI": {"kp": 0.9 * base, "ti": delay / 0.3}, "PID": {"kp": 1.2 * base, "ti": 2 * delay, "td": delay / 2}}


__all__ = ["CLEAR", "MAX_SAMPLES", "SHAPES", "StepFit", "compare", "fit_step", "reaction_curve"]

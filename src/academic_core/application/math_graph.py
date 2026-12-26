# SPDX-License-Identifier: MIT
"""De unos puntos a una función con la que trabajar: qué familia es, qué se lee de ella y qué se le puede pedir al motor."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from math import floor, isfinite, log10, sqrt

from academic_core.application.math_entry import tex
from academic_core.domain.circuits.mathlab import ajuste_familias as A
from academic_core.errors import ValidationError

Point = tuple[float, float]
_SHOWN = 6
_SUP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")
#: Con esto o menos, los datos no dejan elegir: se dice.
FEW = 5


def fmt(v: float, digits: int = 4) -> str:
    """Un número para leer: coma decimal y potencia de diez si hace falta."""
    if v == 0:
        return "0"
    if not isfinite(v):
        return "no existe"
    text = f"{v:.{max(digits, min(7, len(str(int(abs(v))))))}g}"
    head, e, power = text.partition("e")
    if e and 0 < int(power) < 7:
        return f"{float(text):.0f}"
    return head.replace(".", ",").replace("-", "−") + (f"·10{str(int(power)).translate(_SUP)}" if e else "")


def formula_tex(expr: str) -> str:
    """La función en LaTeX con sus decimales, no con fracciones."""
    seen: list[str] = []

    def hide(m) -> str:
        seen.append(m[0])
        return str(900_000 + len(seen))
    out = tex(re.sub(r"\d+\.\d+", hide, expr))
    for i, s in enumerate(seen, 1):
        out = out.replace(str(900_000 + i), s.replace(".", ","))
    return out if "\\sqrt[" not in out else ""


@dataclass(frozen=True)
class Reading:
    """Los puntos y lo que se sabe de ellos."""

    points: tuple[Point, ...]
    floor: float = 0.0                                      # lo que puede fallar cada y
    x: str = "x"
    y: str = "y"
    x_unit: str = ""
    y_unit: str = ""


@dataclass(frozen=True)
class Found:
    reading: Reading
    fits: list[A.Ajuste]
    chosen: int
    features: list[tuple[str, str]] = field(default_factory=list)
    work: list[tuple[str, str, object]] = field(default_factory=list)      # (qué, operación, entrada)
    curve: list[list[Point]] = field(default_factory=list)
    note: str = ""
    warn: str = ""

    @property
    def fit(self) -> A.Ajuste | None:
        return self.fits[self.chosen] if self.fits else None


def table_floor(y_step: float) -> float:
    """Lo que puede fallar cada y porque los datos vienen redondeados. Los enteros se toman por exactos."""
    return y_step / sqrt(12) if y_step < 1 else 0.0


def _unit(kind: str, r: Reading) -> str:
    x, y = r.x_unit, r.y_unit
    if kind == "1/x":
        return {"s": "Hz", "ms": "kHz", "µs": "MHz", "us": "MHz", "ns": "GHz"}.get(x, f"1/{x}" if x else "")
    if kind == "y/x":
        return f"{y or '1'}/{x}" if x else y
    return {"x": x, "y": y, "°": "°"}.get(kind, "")


def _with(v: float, unit: str) -> str:
    return fmt(v) + ("" if not unit else unit if unit == "°" else " " + unit)


def _places(ps) -> str:
    return " · ".join(ps[:6]) + (f" y {len(ps) - 6} más" if len(ps) > 6 else "")


def _features(a: A.Ajuste, r: Reading, lo: float, hi: float) -> list[tuple[str, str]]:
    k = A.rasgos(a, lo, hi)
    out = [(name, _with(v, _unit(kind, r))) for name, v, kind in A.parametros(a) if isfinite(v)]
    out.append(("Ceros", _places([_with(x, r.x_unit) for x in k.ceros]) or "Ninguno en este tramo"))
    if a.familia != "Constante":
        if k.extremos:
            out.append(("Máximos y mínimos", _places([f"{'máximo' if top else 'mínimo'} en ({fmt(x)}; {fmt(y)})" for x, y, top in k.extremos])))
        elif k.crece is not None:
            out.append(("Crecimiento", "Siempre crece en este tramo" if k.crece else "Siempre decrece en este tramo"))
    out += [("Asíntota " + kind, f"{'x' if kind == 'vertical' else 'y'} = {fmt(v)}") for kind, v in k.asintotas]
    if not any(name in ("Valor en 0", "Constante") for name, _v in out):
        out.append(("Corte con el eje Y", f"(0; {fmt(k.corte)})" if k.corte is not None else "No lo corta"))
    return out


def _entry(v: float) -> str:
    return format(float(f"{v:.6g}"), "f").rstrip("0").rstrip(".") if abs(v) >= 1e-4 or v == 0 else f"{float(f'{v:.6g}'):.12f}".rstrip("0").rstrip(".")


def _work(a: A.Ajuste, r: Reading, lo: float, hi: float) -> list[tuple[str, str, object]]:
    out: list[tuple[str, str, object]] = [
        ("Estudio completo", "estudio", {"expr": a.expr, "var": "x"}), ("Derivada", "derivar", {"expr": a.expr, "var": "x"}),
        ("Primitiva", "primitiva", {"expr": a.expr}), (f"Integral de {fmt(lo)} a {fmt(hi)}", "integrar", {"integrando": a.expr, "var": "x", "desde": _entry(lo), "hasta": _entry(hi)}),
        ("Límite en +∞", "limite", {"expr": a.expr, "var": "x", "punto": "oo"}), ("Dónde vale cero", "resolver", f"{a.expr} = 0")]
    if len(r.points) <= 60 and len({x for x, _y in r.points}) > 1:
        out.append(("Recta de regresión, con pasos", "regresion", {"desde": "datos", "x": [_exact(x) for x, _y in r.points], "y": [_exact(y) for _x, y in r.points]}))
    return out


def _exact(v: float) -> object:
    return int(v) if v == int(v) and abs(v) < 1e15 else v


def curve(a: A.Ajuste, lo: float, hi: float, count: int = 400) -> list[list[Point]]:
    """La función en tramos, partida donde no existe o salta por una asíntota vertical."""
    walls = [v for kind, v in A.rasgos(a, lo, hi).asintotas if kind == "vertical"]
    out: list[list[Point]] = []
    run: list[Point] = []
    before = None
    for i in range(count + 1):
        x = lo + (hi - lo) * i / count
        y = a.f(x)
        if run and (y != y or any(before < w <= x for w in walls)):
            out.append(run)
            run = []
        if y == y:
            run.append((x, y))
        before = x
    return [q for q in [*out, run] if len(q) > 1]


def _note(r: Reading, fits: list[A.Ajuste], chosen: int) -> str:
    n, k = len({x for x, _y in r.points}), fits[chosen].k
    if k >= n:
        return f"Pasa por los {n} puntos porque tiene {n} coeficientes: con tan pocos datos no se puede saber si es la buena."
    if n <= FEW:
        return f"Con {n} puntos hay poco donde elegir. Añade más para estar seguro."
    rest = [a for i, a in enumerate(fits) if i != chosen and a.k < n and a.k <= k]
    if chosen == 0 and rest and rest[0].bic - fits[0].bic < 6:
        return f"{rest[0].familia} explica los datos casi igual de bien. Decide por lo que sepas del problema."
    return ""


def describe(r: Reading, family: str = "") -> Found:
    fits = A.ajusta(list(r.points), r.floor)[:_SHOWN]
    if not fits:
        return Found(r, [], 0)
    if fits[0].r2 >= 0.9:                                   # las que no describen nada no ayudan a elegir
        fits = [a for a in fits if a.r2 >= 0.5 or a.familia == family]
    chosen = next((i for i, a in enumerate(fits) if a.familia == family), 0)
    a, xs = fits[chosen], [p[0] for p in r.points]
    lo, hi = min(xs), max(xs)
    room = 0.08 * (hi - lo)
    left = lo - room if lo - room > 0 or lo <= 0 or a.familia not in ("Potencia", "Logarítmica", "Inversa") else lo / 2
    warn = "" if a.r2 >= 0.9 or a.familia == "Constante" else "Ninguna de estas familias describe bien los puntos. Puede ser una función a trozos u otra que no se prueba aquí."
    if warn and chosen and fits[0].r2 >= 0.9:
        warn = "Esta familia no describe bien los puntos."
    return Found(r, fits, chosen, _features(a, r, lo, hi), _work(a, r, lo, hi), curve(a, left, hi + room), _note(r, fits, chosen), warn)


def at(found: Found, x: float) -> str:
    """Cuánto vale en x, y si eso cae fuera de los datos."""
    a, r = found.fit, found.reading
    y = a.f(x)
    if y != y:
        return "Ahí no está definida."
    xs = [p[0] for p in r.points]
    return f"{r.y} ≈ {_with(y, r.y_unit)}" + ("" if min(xs) <= x <= max(xs) else ". Queda fuera de los datos: es una suposición")


def when(found: Found, y: float) -> str:
    a, r = found.fit, found.reading
    xs = [p[0] for p in r.points]
    lo, hi = min(xs), max(xs)
    inside = A.donde_vale(a, y, lo, hi)
    if inside:
        return f"{r.x} ≈ " + _places([_with(x, r.x_unit) for x in inside])
    wide = [x for x in A.donde_vale(a, y, lo - 2 * (hi - lo), hi + 2 * (hi - lo))]
    if wide:
        near = min(wide, key=lambda x: min(abs(x - lo), abs(x - hi)))
        return f"{r.x} ≈ {_with(near, r.x_unit)}. Queda fuera de los datos: es una suposición"
    return "No toma ese valor cerca de los datos."


# --- dibujar

def stroke(points: list[Point], new: list[Point]) -> list[Point]:
    """Un trazo nuevo sustituye a lo que había en su tramo: una función tiene un solo valor en cada x."""
    if not new:
        return points
    lo, hi = min(p[0] for p in new), max(p[0] for p in new)
    way = 1 if new[-1][0] >= new[0][0] else -1
    kept, edge = [], None
    for p in new:                                           # si la mano vuelve atrás, no cuenta
        if edge is None or (p[0] - edge) * way > 0:
            kept.append(p)
            edge = p[0]
    return sorted([p for p in points if not lo <= p[0] <= hi] + kept)


def ticks(lo: float, hi: float, about: int = 8) -> list[tuple[float, str]]:
    """Marcas redondas (1, 2 o 5) entre dos límites."""
    raw = (hi - lo) / about
    base = 10.0 ** floor(log10(raw))
    step = next(base * m for m in (1, 2, 5, 10) if base * m >= raw)
    first, last = -floor(-lo / step), floor(hi / step + 1e-9)
    return [(k * step, fmt(k * step)) for k in range(first, last + 1)]


def axes(values: list[float]) -> None:
    if not all(isfinite(v) for v in values) or values[0] >= values[1] or values[2] >= values[3]:
        raise ValidationError("El mínimo de cada eje tiene que ser menor que el máximo.")


def as_table(points: list[Point], x_step: float = 0.0, y_step: float = 0.0, names: tuple[str, str] = ("x", "y")) -> str:
    """Los puntos como texto, sin más cifras de las que se han podido leer."""
    def cell(v: float, step: float) -> str:
        n = max(0, min(12, 1 - floor(log10(step)))) if step > 0 else 6
        t = f"{v:.{n}f}"
        t = t.rstrip("0").rstrip(".") if "." in t else t
        return "0" if t == "-0" else t
    return "\n".join([", ".join(names), *(f"{cell(x, x_step)}, {cell(y, y_step)}" for x, y in points)])


__all__ = ["Found", "Reading", "as_table", "at", "axes", "curve", "describe", "fmt", "formula_tex", "stroke", "table_floor", "ticks", "when"]

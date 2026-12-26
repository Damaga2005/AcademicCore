# SPDX-License-Identifier: MIT
"""Lo que comparten los estudios de «Comunicaciones» y «Procesar muestras»: qué se enseña, cómo se leen los campos y cómo se escriben los números."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import wraps

from academic_core.application.discrete_system import Line, num
from academic_core.application.multiplex_study import bad, number
from academic_core.domain.signals.errors import SignalsError


@dataclass
class Figure:
    title: str
    lines: list[Line]
    x: str
    y: str = ""
    note: str = ""
    unit: str = ""                                                          # la del eje x, si lleva prefijo
    limits: tuple[float, float] | None = None                               # del eje y
    span: tuple[float, float] | None = None                                 # del eje x
    log: bool = False
    square: bool = False


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    table_title: str = ""
    heads: list[str] = field(default_factory=list)
    table: list[list[str]] = field(default_factory=list)
    now: int = -1                                                           # la fila elegida
    picks: list[str] = field(default_factory=list)                          # lo que elige cada fila al pulsarla
    steps: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    figures: list[Figure] = field(default_factory=list)
    error: str = ""


def row(title: str, text: str) -> dict:
    return {"title": title, "text": text}


def tile(name: str, value: str, note: str = "") -> dict:
    return {"name": name, "value": value, "note": note}


def check(ok, text: str, detail: str) -> dict:
    return {"ok": bool(ok), "text": text, "detail": detail}


_PREFIX = ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f"))


def si(v: float, unit: str) -> str:
    """Con prefijo y cuatro cifras."""
    if v == 0 or not math.isfinite(v):
        return f"{num(v)} {unit}"
    v = float(f"{v:.4g}")
    scale, prefix = next(((s, p) for s, p in _PREFIX if abs(v) >= s * 0.99999), _PREFIX[-1])
    return f"{num(v / scale)} {prefix}{unit}"


def db(v: float, unit: str = "dB") -> str:
    v = round(v, 2)
    return f"{num(v)} {unit}" if v else f"0 {unit}"


def need(text: str, what: str, lo: float = 0.0, hi: float = 1e12) -> float:
    """Un número entre ``lo`` y ``hi``. El cero solo vale si ``lo`` es cero."""
    if lo == 0 and re.fullmatch(r"0+([.,]0*)?", text.strip()):
        return 0.0
    v = number(text, what)
    if v is None:
        raise bad(f"Falta {what[0].lower()}{what[1:]}" if " " in what else f"Falta {what}")
    if not lo <= v <= hi:
        raise bad(f"{what} va de {num(lo)} a {num(hi)}")
    return float(v)


def signed(text: str, what: str, lo: float = -400.0, hi: float = 400.0) -> float | None:
    """Un número que puede ser negativo, como los dB. ``None`` si no hay nada escrito."""
    clean = text.strip().replace(",", ".").replace("−", "-").replace(" ", "")
    if not clean:
        return None
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", clean):
        raise bad(f"{what} tiene que ser un número, no «{text.strip()[:20]}»")
    v = float(clean)
    if not lo <= v <= hi:
        raise bad(f"{what} va de {num(lo)} a {num(hi)}")
    return v


def whole(text: str, what: str, lo: int, hi: int) -> int:
    v = need(text, what, lo, hi)
    if v != int(v):
        raise bad(f"{what} tiene que ser un número entero")
    return int(v)


def two(text: str, what: str) -> tuple[float, float]:
    """Dos números con signo, de menor a mayor. Con uno solo, v, son −v y v."""
    parts = [signed(p, what, -1e9, 1e9) for p in text.split(";") if p.strip()]
    if len(parts) == 1 and parts[0]:
        return -abs(parts[0]), abs(parts[0])
    if len(parts) != 2 or parts[0] >= parts[1]:
        raise bad(f"{what} se escribe con sus dos extremos, de menor a mayor: 0; 5")
    return parts[0], parts[1]


def guarded(fn: Callable[..., Study]) -> Callable[..., Study]:
    @wraps(fn)
    def run(*args, **kwargs) -> Study:
        try:
            out = fn(*args, **kwargs)
        except SignalsError as e:
            return Study(error=e.message)
        if not all(c["ok"] for c in out.checks):
            out.notes.insert(0, "Una comprobación no coincide: no des el resultado por bueno.")
        return out
    return run


__all__ = ["Figure", "Line", "Study", "bad", "check", "db", "guarded", "need", "num", "row", "si", "signed", "tile", "two", "whole"]

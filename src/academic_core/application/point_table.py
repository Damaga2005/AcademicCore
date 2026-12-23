# SPDX-License-Identifier: MIT
"""Una tabla de puntos pegada o importada: columnas, nombres, unidades, y con cuántas cifras vienen los datos."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from academic_core.errors import ValidationError

MAX_ROWS = 20_000
_NUMBER = re.compile(r"[+\-−]?(\d+([.,]\d*)?|[.,]\d+)(e[+\-−]?\d+)?", re.I)


@dataclass(frozen=True)
class Column:
    name: str
    unit: str = ""

    @property
    def title(self) -> str:
        return f"{self.name} ({self.unit})" if self.unit else self.name


@dataclass(frozen=True)
class Table:
    columns: list[Column]
    rows: list[tuple[float | None, ...]]
    steps: list[float]                                      # el escalón de la última cifra de cada columna
    skipped: list[int] = field(default_factory=list)        # líneas que no se han entendido

    def points(self, x: int, y: int) -> list[tuple[float, float]]:
        return [(r[x], r[y]) for r in self.rows if r[x] is not None and r[y] is not None]


def number(text: str) -> float | None:
    t = text.strip()
    return float(t.replace("−", "-").replace(",", ".")) if _NUMBER.fullmatch(t) else None


def _cells(line: str) -> list[str]:
    for pattern in (r"\t", r";", r",\s+", r"\s+"):
        if re.search(pattern, line):
            return [c.strip().strip('"') for c in re.split(pattern, line)]
    return [c.strip().strip('"') for c in line.split(",")]


def _step(cell: str) -> float:
    t = cell.strip().lower().replace(",", ".")
    head, _e, power = t.partition("e")
    return 10.0 ** (int(power.replace("−", "-") or 0) - len(head.partition(".")[2]))


def _heading(cell: str, i: int) -> Column:
    m = re.fullmatch(r"(.*?)\s*[(\[]([^()\[\]]*)[)\]]", cell.strip())
    name, unit = (m[1], m[2]) if m else (cell.strip(), "")
    return Column(name or ("x" if i == 0 else f"y{i}"), unit.strip())


def _head_cells(line: str) -> list[str]:
    """La cabecera puede llevar espacios dentro de un nombre: se parte por coma, punto y coma o tabulador, y si no por espacios fuera de paréntesis."""
    for pattern in (r"\t", r";", r","):
        if re.search(pattern, line):
            return [c.strip().strip('"') for c in re.split(pattern, line)]
    return re.split(r"\s+(?![^(\[]*[)\]])(?![(\[])", line)


def parse(text: str) -> Table:
    lines = text.replace("\ufeff", "").splitlines()
    rows: list[list[float | None]] = []
    steps: list[float] = []
    head: list[str] = []
    skipped: list[int] = []
    for k, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith(("#", "%", "//")):
            continue
        cells = _cells(line)
        while cells and cells[-1] == "":
            cells.pop()
        values = [number(c) for c in cells]
        if sum(v is not None for v in values) < 2:
            if not rows and not any(v is not None for v in values):
                head = _head_cells(line)
            else:
                skipped.append(k)
            continue
        if len(rows) >= MAX_ROWS:
            raise ValidationError(f"Son demasiadas filas. El máximo es {MAX_ROWS}.")
        rows.append(values)
        for i, (c, v) in enumerate(zip(cells, values)):
            while len(steps) <= i:
                steps.append(float("inf"))
            if v is not None:
                steps[i] = min(steps[i], _step(c))
    wide = max(map(len, rows), default=0)
    columns = [_heading(head[i], i) if i < len(head) else Column("x" if i == 0 else "y" if wide == 2 else f"y{i}") for i in range(wide)]
    return Table(columns, [tuple(r + [None] * (wide - len(r))) for r in rows], steps, skipped)


__all__ = ["Column", "Table", "number", "parse", "MAX_ROWS"]

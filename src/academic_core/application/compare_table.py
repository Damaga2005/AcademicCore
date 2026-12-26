# SPDX-License-Identifier: MIT
"""La tabla «teoría – simulación – medida» del informe, desde el Laboratorio virtual o «Simular y medir».

La teoría es el valor de papel que acompaña a cada lectura del laboratorio; la simulación, lo que marca el instrumento
virtual o lo que da la simulación; la medida, lo que el alumno apuntó de su laboratorio de verdad: nunca se inventa."""

from __future__ import annotations

import re
from dataclasses import dataclass

from academic_core.application.circuit_instruments import percent
from academic_core.application.circuit_notebook import Entry, rows
from academic_core.application.circuit_rig import RigError, number
from academic_core.domain.reports import Part

#: `Part.read` de estas tablas
MARK = "compare"
THEORY, SIMULATED, MEASURED, OFF = 1, 2, 3, 4
_HEADS = {"es": ("Magnitud", "Teoría", "Simulación", "Medida", "Diferencia"), "ca": ("Magnitud", "Teoria", "Simulació", "Mesura", "Diferència")}
_CAPTION = {"es": "Teoría, simulación y medida. La diferencia es la de la medida respecto a la teoría (o a la simulación, si no hay teoría)",
            "ca": "Teoria, simulació i mesura. La diferència és la de la mesura respecte a la teoria (o a la simulació, si no hi ha teoria)"}
_UNIT = re.compile(r"(V|A|F|Hz|H|s|Ω|ohmios|ohm|W|%|°C|°|dB)$")
_ALIKE = {"ohm": "Ω", "ohmios": "Ω"}


@dataclass(frozen=True)
class Row:
    name: str
    theory: str = ""
    simulated: str = ""
    measured: str = ""


def of_session(entries: list[Entry]) -> list[Row]:
    """Una fila por medida; si se repitió, vale la última."""
    out = {}
    for r in rows(entries):
        out.pop(r["title"], None)
        out[r["title"]] = Row(r["title"], r["expected"], r["shown"], r["mine"])
    return list(out.values())


def of_run(kind: str, data: dict) -> list[Row]:
    """Lo que tiene un valor en la última simulación. Los barridos y las familias son curvas: no dan filas."""
    if kind == "op":
        volts = [Row(f"V({n})", simulated=v) for n, v in data.get("volts", {}).items() if n != "0"]
        return volts + [Row(f"I({r['ref']})", simulated=r["i"]) for r in data.get("rows", []) if r["i"]]
    if kind == "tr":
        return [Row(f"{m['name']} · {c['label']}", simulated=c["value"]) for m in data.get("measures", []) for c in m["cells"] if c["value"] not in ("", "—")]
    if kind == "ac":
        return [Row(f"{k['name']} · máximo", simulated=k["value"].removesuffix(" máx")) for k in data.get("kpi", [])]
    return []


def _split(text: str) -> tuple[str, str]:
    """``(número con su prefijo, unidad)``."""
    text = text.strip()
    m = _UNIT.search(text)
    return (text, "") if m is None else (text[:m.start()].strip(), _ALIKE.get(m[1], m[1]))


def _amount(text: str, like: str) -> tuple[float, float] | None:
    """Los dos valores, si se pueden comparar. Un número solo está en la unidad (y el prefijo) del otro."""
    (a, ua), (b, ub) = _split(text), _split(like)
    if ua and ua != ub:
        return None
    try:
        want, got = float(number(b)), float(number(a))
    except RigError:
        return None
    if not ua and re.fullmatch(r"[−+-]?[\d.,]+", a):
        prefix = re.sub(r"[−+\-\d.,eE\s]", "", b)
        got *= float(number("1" + prefix))
    return got, want


def difference(measured: str, theory: str, simulated: str = "") -> str:
    """En tanto por ciento; vacía si falta algo, las unidades no casan, se compara con cero o son decibelios."""
    like = theory.strip() or simulated.strip()
    if not measured.strip() or not like or _split(like)[1] in ("dB", "°", "°C"):
        return ""
    pair = _amount(measured, like)
    return percent(*pair) if pair else ""


def again(part: Part) -> None:
    """Rehace la columna de diferencias."""
    for r in range(len(part.rows)):
        off = difference(*(part.cells.get(f"{r},{c}", "") for c in (MEASURED, THEORY, SIMULATED)))
        if off:
            part.cells[f"{r},{OFF}"] = off
        else:
            part.cells.pop(f"{r},{OFF}", None)


def intact(part: Part) -> bool:
    """¿Sigue teniendo las cinco columnas en su sitio?"""
    return part.read == MARK and len(part.head) >= 5


def fill(part: Part, found: list[Row], lang: str) -> tuple[int, int]:
    """Pone las filas en la tabla: ``(nuevas, puestas al día)``. Lo que venga vacío no borra lo escrito."""
    if part.read != MARK:
        part.read, part.head = MARK, [[h, ""] for h in _HEADS.get(lang, _HEADS["es"])]
        part.rows, part.cells, part.caption = [], {}, _CAPTION.get(lang, _CAPTION["es"])
    new = 0
    for row in found:
        if row.name not in part.rows:
            part.rows.append(row.name)
            new += 1
        at = part.rows.index(row.name)
        for c, text in ((THEORY, row.theory), (SIMULATED, row.simulated), (MEASURED, row.measured)):
            if text:
                part.cells[f"{at},{c}"] = text
    again(part)
    return new, len(found) - new

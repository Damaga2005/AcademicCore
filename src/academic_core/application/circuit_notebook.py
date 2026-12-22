# SPDX-License-Identifier: MIT
"""El registro del Laboratorio virtual: lo que se ha ido midiendo, con lo del papel al lado, y sus ficheros.

Una sesión guarda el circuito, el montaje y las medidas. Al abrirla se vuelve a medir: si algo no sale igual que cuando
se guardó (otra versión del motor, un fichero tocado), se dice qué."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_instruments as I
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_rig import number
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud

FORMAT = "academiccore-lab/1"
MOST = 200


@dataclass
class Entry:
    """Una medida anotada, con todo lo que hace falta para repetirla."""

    n: int
    when: str                                                # ISO, hora local
    title: str
    unit: str
    shown: str
    value: float | None
    want: float | None
    expected: str
    off: str = ""
    bound: str = ""
    note: str = ""                                           # lo que apunta quien mide
    mine: str = ""                                           # lo que le salió en el laboratorio de verdad
    text: str = ""                                           # la netlist de ese momento
    setup: dict = field(default_factory=dict)
    how: dict = field(default_factory=dict)                  # {"tool": "meter", mode, red, black, part} o {"tool": "scope", one, two, probe, k}


def write_down(entries: list[Entry], got: list[I.Reading], text: str, setup: B.Setup, how: dict, now: datetime) -> list[Entry]:
    """Añade las lecturas al registro (las que no son un error)."""
    out = list(entries)
    for k, r in enumerate(got):
        if r.error:
            continue
        if len(out) >= MOST:
            raise ValueError(f"el registro llega a {MOST} medidas: guarda la sesión y empieza otra")
        out.append(Entry(max((e.n for e in out), default=0) + 1, now.isoformat(timespec="seconds"), r.title, r.unit, r.shown, r.value, r.want, r.expected,
                         r.off, r.bound, text=text, setup=asdict(setup), how={**how, **({"k": k} if how["tool"] == "scope" else {})}))
    return out


def again(e: Entry, text: str = "", setup: B.Setup | None = None) -> I.Reading:
    """La misma medida otra vez: en el circuito de entonces o, si se da, en el de ahora."""
    text, setup = text or e.text, setup or B.Setup.of(e.setup)
    h = e.how
    if h.get("tool") == "scope":
        got = I.note_scope(text, setup, h["one"], h.get("two", ""), h.get("probe", "x10"))
        return got[min(h.get("k", 0), len(got) - 1)]
    return I.measure(text, setup, h["mode"], h.get("red", ""), h.get("black", "0"), h.get("part", ""))


def same(e: Entry, r: I.Reading) -> bool:
    if r.error or (e.value is None) != (r.value is None):
        return False
    return e.value is None or abs(e.value - r.value) <= 1e-6 * max(abs(e.value), abs(r.value), 1e-15)


def check(entries: list[Entry]) -> list[str]:
    """Vuelve a medir cada una en su circuito. Devuelve lo que no coincide."""
    bad = []
    for e in entries:
        r = again(e)
        if not same(e, r):
            bad.append(f"la n.º {e.n} ({e.title}) era {e.shown} y ahora sale {r.shown or r.error}")
    return bad


def set_mine(e: Entry, text: str) -> None:
    """Lo medido en el laboratorio de verdad: se entiende «4,3» o «4,3 V» o «430m»."""
    text = text.strip()
    if text:
        number(text, "tu medida")
    e.mine = text


def rows(entries: list[Entry]) -> list[dict]:
    out = []
    for e in entries:
        mine = float(number(e.mine)) if e.mine else None
        out.append({"n": e.n, "time": e.when[11:16], "title": e.title, "shown": e.shown, "bound": e.bound, "expected": e.expected, "off": e.off, "note": e.note,
                    "mine": magnitud(mine, e.unit) if mine is not None else "",
                    "mineOff": I.percent(mine, e.want) if mine is not None and e.want is not None else ""})
    return out


def to_csv(entries: list[Entry]) -> str:
    """Con coma decimal y punto y coma, como lo abre una hoja de cálculo en español."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\n")
    w.writerow(["n", "fecha", "medida", "lectura", "unidad", "precisión", "teórico", "diferencia", "en mi laboratorio", "nota"])

    def cell(v: float | None) -> str:
        return "" if v is None else f"{v:.6g}".replace(".", ",")
    for e in entries:
        mine = float(number(e.mine)) if e.mine else None
        words = [e.title, e.note]
        # una nota que empieza por = + - @ se ejecutaría como fórmula al abrir la tabla
        title, note = ("'" + w_ if w_[:1] in ("=", "+", "-", "@", "\t", "\r") else w_ for w_ in words)
        w.writerow([e.n, e.when.replace("T", " "), title, cell(e.value) or e.shown, e.unit, e.bound, cell(e.want) or e.expected, e.off, cell(mine), note])
    return "\ufeff" + buf.getvalue()


def dumps(name: str, text: str, setup: B.Setup, entries: list[Entry]) -> str:
    return json.dumps({"format": FORMAT, "name": name, "circuit": text, "setup": asdict(setup), "entries": [asdict(e) for e in entries]},
                      ensure_ascii=False, indent=1) + "\n"


_TYPES = {"n": int, "when": str, "title": str, "unit": str, "shown": str, "expected": str, "off": str, "bound": str, "note": str, "mine": str, "text": str,
          "setup": dict, "how": dict}


def entry_of(d: dict) -> Entry:
    """``ValueError`` si le falta algo o no es del tipo que toca."""
    if not isinstance(d, dict) or not {f.name for f in fields(Entry)} >= set(d) or any(not isinstance(d.get(k), t) or isinstance(d.get(k), bool) for k, t in _TYPES.items()):
        raise ValueError("hay una medida que no se entiende")
    if any(d.get(k) is not None and (isinstance(d[k], bool) or not isinstance(d[k], int | float)) for k in ("value", "want")):
        raise ValueError("hay una medida sin un número")
    h = d["how"]
    if h.get("tool") == "meter" and h.get("mode") in [m for m, _s, _t in I.METER] or h.get("tool") == "scope" and h.get("one"):
        e = Entry(**d)
        datetime.fromisoformat(e.when)
        set_mine(e, e.mine)
        return e
    raise ValueError("hay una medida hecha con un aparato que no conozco")


def loads(raw: str) -> tuple[str, str, B.Setup, list[Entry], str]:
    """``(nombre, circuito, montaje, medidas, aviso)``. También abre las sesiones del laboratorio anterior."""
    try:
        d = json.loads(raw)
    except ValueError as exc:
        raise ValueError("no es una sesión del laboratorio") from exc
    if not isinstance(d, dict):
        raise ValueError("no es una sesión del laboratorio")
    if d.get("format") != FORMAT:
        return _old(raw)
    if not isinstance(d.get("circuit"), str) or not isinstance(d.get("setup"), dict) or not isinstance(d.get("entries"), list) or len(d["entries"]) > MOST:
        raise ValueError("a la sesión le falta el circuito, el montaje o las medidas")
    problems = K.read(d["circuit"])[2]
    if problems:
        raise ValueError("; ".join(problems[:3]))
    return str(d.get("name", "")), d["circuit"], B.Setup.of(d["setup"]), [entry_of(e) for e in d["entries"]], ""


def _old(raw: str) -> tuple[str, str, B.Setup, list[Entry], str]:
    """Una sesión ``f8n-lab/1``: se trae su circuito. Sus ejecuciones son otra cosa (experimentos, no lecturas) y no pasan."""
    from academic_core.application.circuit_files import text_of
    from academic_core.application.lab_service import LabService
    got = LabService().load_text(raw)
    if got.session is None:
        raise ValueError("no es una sesión del laboratorio")
    text, _notes = text_of(got.session.circuit)
    n = sum(len(r.runs) for r in got.session.records)
    return got.session.session_id, text, B.Setup(), [], f"Es una sesión del laboratorio anterior: se ha traído su circuito. Sus {n} ejecuciones siguen en el fichero."


__all__ = ["FORMAT", "MOST", "Entry", "again", "check", "dumps", "entry_of", "loads", "rows", "same", "set_mine", "to_csv", "write_down"]

# SPDX-License-Identifier: MIT
"""Guardar, abrir, traer y sacar los circuitos de Resolver.

En el proyecto queda el circuito de siempre (el que leen Simular, los informes y las versiones) y, como
adjunto, el dibujo y el texto tal como se escribieron. Si luego otra pantalla cambia el circuito, manda el
circuito: el dibujo guardado se descarta y se vuelve a dibujar.
"""

from __future__ import annotations

import json
import re
from pathlib import PurePath

from academic_core.application.circuit_autolayout import draw
from academic_core.application.circuit_desk import prepare
from academic_core.application.circuit_sketch import Line, Sketch, logical_lines, read, same_wiring, write

FORMATS = {".asc": "ltspice", ".kicad_sch": "kicad", ".sch": "kicad"}
_RUN = (".end", ".tran", ".ac", ".op", ".dc", ".print", ".probe", ".plot", ".options", ".control", ".endc", ".backanno")


def read_drawing(content: str) -> tuple[str, Sketch, list[str]]:
    """``(texto, dibujo, pedidos)`` de un adjunto; ``ValueError`` si no es uno."""
    d = json.loads(content)
    if not isinstance(d, dict) or d.get("version") != 1 or not isinstance(d["text"], str):
        raise ValueError("no es un dibujo de circuito")
    return d["text"], Sketch.from_dict(d["sketch"]), [str(a) for a in d.get("asks", [])]


def _names(text: str) -> dict[str, str]:
    """``{"R9200": "RB1"}``: el formato guardado pide letra y número; así se pueden devolver los de quien lo dibujó."""
    from academic_core.domain.circuits.circuits.resolutor import _circuito
    return {new: old for old, new in _circuito(prepare(text)[0])[2].items()}


def _named_back(text: str, names: dict[str, str]) -> str:
    """Los nombres de antes en una netlist que se ha cambiado desde otra pantalla, salvo los que ya estén cogidos."""
    taken = {w.split()[0].upper() for w in text.splitlines() if w.split()}
    names = {new.upper(): old for new, old in names.items() if old.upper() not in taken}
    return re.sub(r"(?<![\w.])(" + "|".join(map(re.escape, names)) + r")(?![\w.])", lambda m: names[m[1].upper()], text, flags=re.I) if names else text


def circuit_of(text: str, name: str = "circuito"):
    """El ``Circuit`` canónico de lo escrito. Los interruptores quedan como están después de t = 0."""
    from academic_core.domain.circuits.circuits.resolutor import _circuito
    circuit = _circuito(prepare(text)[0])[0]
    circuit.name = name
    return circuit


def text_of(circuit) -> tuple[str, list[str]]:
    """La netlist de un ``Circuit`` y lo que no se puede escribir en ella."""
    from academic_core.domain.circuits.circuits.spice import genera_spice_informe
    raw, notes = genera_spice_informe(circuit)
    rows = [x for x in logical_lines("\n".join(raw.splitlines()[1:])) if not x.startswith("*") and x.split()[0].lower() not in _RUN]
    ideal = [c for c in circuit.components if c.type.upper() == "O" and not any(r.split()[0].upper() == c.ref.upper() for r in rows)]
    rows += [f"{c.ref} {c.pins['+']} {c.pins['-']} {c.pins['o']}" for c in ideal]
    return "\n".join(rows), [n for n in notes if not any(c.ref in n for c in ideal)]


def groups(engineering) -> list[tuple[str, list[str]]]:
    """Los proyectos de Circuitos con lo que hay guardado en cada uno."""
    repo = engineering.repo
    return [(p, sorted(repo.circuits_of(p))) for p in repo.projects_of_lab("circuits")]


def save(engineering, project: str, name: str, text: str, sketch: Sketch | None, asks: list[str]) -> list[str]:
    """Guarda (o reemplaza) el circuito y su dibujo. Devuelve los avisos."""
    project, name = project.strip(), name.strip()
    if not project or not name:
        raise ValueError("di en qué proyecto y con qué nombre se guarda")
    circuit = circuit_of(text, name)
    if engineering.repo.get_project(project) is None:
        engineering.create_project(project)
    warnings = engineering.save_circuit(project, circuit)
    if sketch is None:
        engineering.quita_adjunto(project, "dibujo", name)
    else:
        content = json.dumps({"version": 1, "text": text, "sketch": sketch.to_dict(), "asks": asks, "names": _names(text),
                              "circuit": circuit.to_storage()}, ensure_ascii=False)
        engineering.adjunta(project, "dibujo", name, f"Dibujo de {name}", content)
    return list(warnings or [])


def open_saved(engineering, project: str, name: str) -> tuple[str, Sketch | None, list[str], list[str]]:
    """``(texto, dibujo, pedidos, avisos)``; el dibujo guardado vale solo si el circuito sigue siendo el mismo."""
    circuit = engineering.repo.load_circuit(project, name)
    if circuit is None:
        raise ValueError(f"no hay ningún circuito «{name}» en {project}")
    names: dict[str, str] = {}
    for item in engineering.adjuntos(project, "dibujo"):
        if item["ref"] != name:
            continue
        kept = json.loads(item["contenido"])
        if kept.get("circuit") == circuit.to_storage():
            return (*read_drawing(item["contenido"]), [])
        names = kept.get("names") or {}
    text, notes = text_of(circuit)
    text = _named_back(text, names)
    return text, sketch_of(text), [], notes


def sketch_of(text: str) -> Sketch | None:
    """El dibujo automático de esa netlist, o ``None`` si tiene líneas que no se entienden."""
    lines, extra, problems = read(text)
    return None if problems else draw(lines, extra)


def bring(engineering, filename: str, data: bytes) -> tuple[str, list[str]]:
    """El texto y los avisos de un fichero de SPICE, LTspice, KiCad o Falstad."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "latin-1")
    kind = FORMATS.get(PurePath(filename).suffix.lower())
    head = text.lstrip()
    if kind is None:
        kind = ("ltspice" if head.startswith("Version 4") else "kicad" if head.startswith("(kicad_sch")
                else "falstad" if head.startswith("$ ") else "spice")
    if kind != "spice":
        circuit, notes = engineering.analiza_importacion(kind, text, PurePath(filename).stem)
        rows, more = text_of(circuit)
        return rows, [*map(str, notes), *more]
    rows = logical_lines(text)
    # en un fichero SPICE la primera línea es siempre el título, salvo que sea ya un elemento que se lee
    if rows and (read(rows[0])[2] or not read(rows[0])[0]) and not rows[0].startswith("."):
        rows = rows[1:]
    rows = [r for r in rows if r.split()[0].lower() not in _RUN]
    lines, extra, problems = read("\n".join(rows))
    if problems:
        raise ValueError("; ".join(problems[:4]))
    if not lines:
        raise ValueError(f"«{filename}» no tiene ningún elemento de circuito")
    return write(lines, extra), []


def spice(text: str, name: str = "circuito") -> str:
    """Un fichero ``.cir`` que abre cualquier simulador: título, el op-amp ideal como E de ganancia 10⁶ y ``.end``."""
    after, _before, _names, _lines, _extra = prepare(text)
    lines, extra, _problems = read(after)
    lines = [Line("E" + x.ref, "O", x.nodes, x.tail or "1e6") if x.kind == "O" and x.ref[0].upper() == "O" else x for x in lines]
    return "\n".join([f"* {name}", write(lines, extra), ".op", ".end", ""])


def latex(text: str, name: str = "circuito") -> str:
    from academic_core.application.circuitikz import circuitikz
    return circuitikz(circuit_of(text, name))


def materials(text: str, name: str = "circuito") -> str:
    from academic_core.domain.circuits.circuits.salidas import bom, bom_csv
    return bom_csv(bom(circuit_of(text, name), {}))


def table_csv(table) -> str:
    """La tabla de operación: nodos y elementos, con punto decimal y unidades base."""
    rows = ["nodo,V (V)"] + [f"{n},{float(v)!r}" for n, v in table.tensiones.items()]
    rows += ["", "elemento,entre,V (V),I (A),P (W),estado"]
    rows += [f"{e.ref},{' '.join(e.nodos)},{float(e.v)!r},{float(e.i)!r},{float(e.p)!r},{e.region}" for e in table.elementos]
    return "\n".join(rows) + "\n"


__all__ = ["bring", "circuit_of", "groups", "latex", "materials", "open_saved", "read_drawing", "same_wiring", "save",
           "sketch_of", "spice", "table_csv", "text_of"]

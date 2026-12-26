# SPDX-License-Identifier: MIT
"""Los datos de cada pieza del dibujo como campos: lo que va detrás de los nodos en su línea de netlist."""

from __future__ import annotations

import re

from academic_core.application import circuit_sketch as K

_CONTROL = {"E": ("Nodo +", "Nodo −", "Ganancia"), "G": ("Nodo +", "Nodo −", "Transconductancia"), "F": ("Fuente que mide", "Ganancia"),
            "H": ("Fuente que mide", "Transresistencia")}
_CONTROL_UNIT = {"E": "", "G": "S", "F": "", "H": "Ω"}


def kind_name(part: K.Part, sketch: K.Sketch) -> str:
    if part.kind in "QM" and part.tail:
        name = part.tail.split()[0]
        model = next((x for x in sketch.extra if re.match(rf"\.model\s+{re.escape(name)}\b", x, re.I)), "").upper()
        if part.kind == "Q" and re.search(r"\b(NPN|PNP)\b", model):
            return "Transistor " + ("PNP" if re.search(r"\bPNP\b", model) else "NPN")
        if part.kind == "M" and "MOS" in model:
            return "MOSFET de canal " + ("P" if "PMOS" in model else "N")
    return K.NAMES[part.kind]


def source(tail: str) -> tuple[str, str, str]:
    """``(continua, amplitud de alterna, fase)`` de una fuente sin forma de onda."""
    words, dc, ac, phase = tail.split(), "", "", ""
    k = 0
    while k < len(words):
        low = words[k].lower()
        if low == "ac":
            numbers = [w for w in words[k + 1:k + 3] if re.match(r"[+-]?[\d.]", w)]
            ac, phase = (*numbers, "", "")[:2]
            k += 1 + len(numbers)
        else:
            dc = dc if low == "dc" else words[k]
            k += 1
    return dc, ac, phase


def fields(part: K.Part, sketch: K.Sketch) -> list[dict]:
    def field(key: str, label: str, value: str, unit: str = "", hint: str = "", options: list | None = None) -> dict:
        return {"key": key, "label": label, "value": value, "unit": unit, "hint": hint, "options": options or []}
    words = part.tail.split()
    if part.kind in "RCL":
        out = [field("value", "Valor", words[0] if words else "", K.UNITS[part.kind])]
        if part.kind in "CL":
            start = next((w[3:] for w in words[1:] if w.upper().startswith("IC=")), "")
            out.append(field("ic", "Valor en t = 0", start, "V" if part.kind == "C" else "A", "el del circuito"))
        return out
    if part.kind in "VI":
        if "(" in part.tail:
            return [field("tail", "Forma de onda", part.tail)]
        dc, ac, phase = source(part.tail)
        return [field("dc", "Continua", dc, K.UNITS[part.kind], "0"), field("ac", "Amplitud de alterna", ac, K.UNITS[part.kind], "0"),
                field("phase", "Fase", phase, "°", "0")]
    if part.kind in _CONTROL:
        names = _CONTROL[part.kind]
        return [field(str(n), name, words[n] if n < len(words) else "", _CONTROL_UNIT[part.kind] if n == len(names) - 1 else "")
                for n, name in enumerate(names)]
    if part.kind == "S":
        return [field(str(n), name, (words[min(n, len(words) - 1)] if words else "abierto"), options=["abierto", "cerrado"])
                for n, name in enumerate(("Antes de t = 0", "Después"))]
    if part.kind == "O":
        return [field("gain", "Ganancia A", part.tail, "", "ideal")]
    if part.kind == "X":
        return [field("tail", "Subcircuito", part.tail)]
    name = words[0] if words else ""
    model = next((x for x in sketch.extra if re.match(rf"\.model\s+{re.escape(name)}\b", x, re.I)), "") if name else ""
    return [field("tail", "Modelo" if part.kind != "M" else "Modelo y medidas", part.tail),
            field("model", f"Parámetros de {name}", " ".join(model.split()[2:]), "", "NPN(Bf=100)" if part.kind == "Q" else "")]


def new_tail(part: K.Part, key: str, value: str) -> str:
    words = part.tail.split()
    if key == "tail":
        return value
    if part.kind in "RCL":
        start = next((w for w in words[1:] if w.upper().startswith("IC=")), "")
        others = [w for w in words[1:] if not w.upper().startswith("IC=")]
        value = value.replace(" ", "").replace(",", ".").replace("−", "-")
        if key == "ic":
            return " ".join([words[0], *others, *([f"IC={value}"] if value else [])])
        if not value:
            raise ValueError(f"{part.ref}: escribe un valor, por ejemplo 4k7, 100n o 10m")
        return " ".join([value, *others, *([start] if start else [])])
    if part.kind in "VI":
        now = dict(zip(("dc", "ac", "phase"), source(part.tail), strict=True)) | {key: value.replace(" ", "").replace(",", ".")}
        alt = f"AC {now['ac']} {now['phase']}".strip() if now["ac"] and now["ac"] != "0" else ""
        return " ".join(x for x in (now["dc"], alt) if x) or "0"
    n, size = int(key), 2 if part.kind == "S" else len(_CONTROL[part.kind])
    words = (words * 2 if part.kind == "S" and len(words) == 1 else words) + ["0"] * (size - len(words))
    words[n] = value.replace(" ", "") or "0"
    return " ".join(words[:size])


def set_model(s: K.Sketch, part: K.Part, value: str) -> None:
    name = part.tail.split()[0] if part.tail else ""
    if not name or not re.match(r"[A-Za-z]+\s*(\(.*\))?$", value):
        raise ValueError("un modelo se escribe como NPN(Bf=100)")
    rest = [x for x in s.extra if not re.match(rf"\.model\s+{re.escape(name)}\b", x, re.I)]
    s.extra = [*rest, f".model {name} {value}"]


__all__ = ["fields", "kind_name", "new_tail", "set_model", "source"]

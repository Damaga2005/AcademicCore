# SPDX-License-Identifier: MIT
"""CI-4 §7.2 «Salida»: el esquema como LaTeX `circuitikz`.

Se dibuja con la **misma colocación** que el lienzo (`schematic.layout` y
`pin_positions`), así que el documento y la pantalla coinciden pieza a
pieza. Cada red se une con tramos ortogonales entre sus pines y la tierra
lleva su símbolo en cada pin que la toca.

Qué se dibuja con símbolo propio de circuitikz: R, C, L, V, I, D, E/H
(`cV`), G/F (`cI`), BJT (`npn`/`pnp`), MOSFET (`nmos`/`pmos`), JFET
(`njfet`/`pjfet`), op-amp (`op amp`) y transformador (`transformer`). Un
bloque `X` sale como rectángulo con el nombre de su hoja.

Límites: el trazado de los cables es ortogonal y directo (no el enrutado
del lienzo, que evita piezas); en los símbolos de tres o más pines se une
cada anclaje de circuitikz con la posición del pin en la rejilla, así que
puede haber un tramo corto adicional. La compilación se comprueba en las
pruebas cuando hay `pdflatex`.
"""

from __future__ import annotations

from itertools import pairwise

from academic_core.application import schematic as S
from academic_core.domain.circuits.circuit import Circuit

#: lado de una casilla de la rejilla, en cm
ESCALA = 0.5

_DOS = {"R": "R", "C": "C", "L": "L", "D": "D", "V": "V", "I": "I",
        "E": "cV", "H": "cV", "G": "cI", "F": "cI"}
_PIN2 = {"R": ("1", "2"), "C": ("1", "2"), "L": ("1", "2"), "D": ("A", "K"),
         "V": ("-", "+"), "I": ("+", "-"), "E": ("-", "+"), "H": ("-", "+"),
         "G": ("+", "-"), "F": ("+", "-")}

_ESCAPES = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#",
            "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
            "^": r"\textasciicircum{}"}


def _tex(s: str) -> str:
    out = "".join(_ESCAPES.get(ch, ch) for ch in str(s))
    return (out.replace("Ω", r"$\Omega$").replace("µ", r"$\mu$").replace("μ", r"$\mu$")
            .replace("·", r"$\cdot$").replace("−", "-"))


_PREFIJOS = {12: "T", 9: "G", 6: "M", 3: "k", 0: "", -3: "m", -6: "µ", -9: "n",
             -12: "p", -15: "f"}
_SIMBOLO = {"ohm": "Ω", "1": ""}


def _ingenieria(q) -> str:
    """`47000 ohm` → `47 kΩ`, `1e-5 F` → `10 µF` (exacto: solo se mueve la coma)."""
    from decimal import Decimal
    v = q.to_base()
    base = _SIMBOLO.get(q.unit.base, q.unit.base)
    if v == 0 or not v.is_finite():
        return f"{v} {base}".strip()
    exp = (v.copy_abs().adjusted() // 3) * 3
    exp = max(-15, min(12, exp))
    mant = (v / (Decimal(10) ** exp)).normalize()
    texto = format(mant, "f")
    return f"{texto} {_PREFIJOS[exp]}{base}".strip()


def _xy(p) -> str:
    x, y = p
    return f"({x * ESCALA:g},{-y * ESCALA:g})"


def _es_tierra(n: str) -> bool:
    return str(n).strip().upper() in ("0", "GND")


def circuitikz(circuito: Circuit, estilo: str = "iec", documento: bool = True) -> str:
    """El circuito como figura `circuitikz` (documento completo si `documento`)."""
    lay = S.layout(circuito)
    lineas = [r"\begin{circuitikz}[" + ("european" if estilo == "iec" else "american")
              + ", transform shape]"]
    pines_de_red: dict[str, list] = {}
    tierras: set = set()
    for c in sorted(circuito.components, key=lambda x: x.ref.upper()):
        ref = c.ref.upper()
        t = c.type.upper()
        pos = lay[ref]
        pp = S.pin_positions(c, pos)
        for pin, red in c.pins.items():
            pines_de_red.setdefault(red, []).append(pp[pin])
            if _es_tierra(red):
                tierras.add(pp[pin])
        valor = _tex(_ingenieria(c.value)) if c.value is not None else ""
        if t in _DOS:
            a, b = _PIN2[t]
            opciones = [f"{_DOS[t]}", f"l={{{_tex(ref)}}}"]
            if valor:
                opciones.append(f"a={{{valor}}}")
            lineas.append(f"  \\draw {_xy(pp[a])} to[{', '.join(opciones)}] {_xy(pp[b])};")
            continue
        centro = _xy((pos[0], pos[1]))
        pol = str((c.parameters or {}).get("polarity", "")).upper()
        if t == "Q":
            nodo, anclas = ("pnp" if pol == "PNP" else "npn"), {"C": "C", "B": "B", "E": "E"}
        elif t == "M":
            nodo, anclas = ("pmos" if pol == "PMOS" else "nmos"), {"D": "D", "G": "G", "S": "S"}
        elif t == "J":
            nodo, anclas = ("pjfet" if pol == "PCHAN" else "njfet"), {"D": "D", "G": "G", "S": "S"}
        elif t == "O":
            nodo, anclas = "op amp", {"+": "+", "-": "-", "o": "out"}
        elif t == "T":
            nodo, anclas = "transformer", {"1": "A1", "2": "A2", "3": "B1", "4": "B2"}
        else:   # X y cualquier otro: rectángulo con su nombre
            hoja = _tex((c.parameters or {}).get("sheet", t))
            lineas.append(f"  \\node[draw, minimum width=1.2cm, minimum height=1cm] "
                          f"({ref}) at {centro} {{{hoja}}};")
            for pin in c.pins:
                lineas.append(f"  \\draw ({ref}) -- {_xy(pp[pin])};")
            continue
        lineas.append(f"  \\node[{nodo}] ({ref}) at {centro} {{}};")
        lineas.append(f"  \\node[anchor=south west, font=\\small] at ({ref}.north east) "
                      f"{{{_tex(ref)}{(' ' + valor) if valor else ''}}};")
        for pin, ancla in anclas.items():
            if pin in pp:
                lineas.append(f"  \\draw ({ref}.{ancla}) -- {_xy(pp[pin])};")
    for red, puntos in sorted(pines_de_red.items()):
        unicos = sorted(set(puntos))
        for p, q in pairwise(unicos):
            lineas.append(f"  \\draw {_xy(p)} -| {_xy(q)};")
        if len(unicos) > 2 and not _es_tierra(red):
            for p in unicos:               # unión de tres o más pines: punto visible
                lineas.append(f"  \\fill {_xy(p)} circle (1.5pt);")
    for p in sorted(tierras):
        lineas.append(f"  \\draw {_xy(p)} node[ground] {{}};")
    lineas.append(r"\end{circuitikz}")
    figura = "\n".join(lineas) + "\n"
    if not documento:
        return figura
    # `article` y no `standalone`: viene en cualquier instalación mínima de LaTeX
    return ("\\documentclass{article}\n\\usepackage[utf8]{inputenc}\n"
            "\\usepackage{graphicx}\n\\usepackage{circuitikz}\n\\pagestyle{empty}\n"
            "\\begin{document}\n\\noindent\\resizebox{\\linewidth}{!}{%\n"
            + figura + "}\n\\end{document}\n")


__all__ = ["ESCALA", "circuitikz"]

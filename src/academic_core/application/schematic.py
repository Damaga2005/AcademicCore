# SPDX-License-Identifier: MIT
"""Schematic editing as pure operations on a ``Circuit`` (no Qt, no persistence).

There is no separate wire model. Two pins are connected exactly when they carry the same net name,
so the drawing and the netlist cannot disagree. A component's placement lives in its
``metadata`` (``x``, ``y`` in grid units, ``rot`` in degrees); storage already keeps metadata.

Every operation returns a new ``Circuit``; the caller saves it. Nothing here touches the engines.
"""

from __future__ import annotations

import re
from dataclasses import replace

from academic_core.domain.circuits.circuit import COMPONENT_PINS, Circuit, Component
from academic_core.domain.circuits.circuit import BLOCK, block_interface
from academic_core.domain.circuits.units import parse_quantity

GROUND = "0"
_AUTO_NET = re.compile(r"^n\d+$")

# Pin positions in grid units, before rotation: x to the right, y down. Two-terminal parts are
# 4 units long so symbols stay readable; sources stand upright as on paper.
PIN_OFFSETS: dict[str, dict[str, tuple[int, int]]] = {
    "R": {"1": (-2, 0), "2": (2, 0)}, "C": {"1": (-2, 0), "2": (2, 0)}, "L": {"1": (-2, 0), "2": (2, 0)},
    "V": {"+": (0, -2), "-": (0, 2)}, "I": {"+": (0, -2), "-": (0, 2)},
    "D": {"A": (-2, 0), "K": (2, 0)},
    "Q": {"C": (1, -2), "B": (-2, 0), "E": (1, 2)},
    "M": {"D": (1, -2), "G": (-2, 0), "S": (1, 2), "B": (2, 0)},
    "J": {"D": (1, -2), "G": (-2, 0), "S": (1, 2)},
    "E": {"+": (0, -2), "-": (0, 2)}, "G": {"+": (0, -2), "-": (0, 2)},
    "H": {"+": (0, -2), "-": (0, 2)}, "F": {"+": (0, -2), "-": (0, 2)},
    "O": {"+": (-2, -1), "-": (-2, 1), "o": (2, 0)},
    "T": {"1": (-2, -1), "2": (-2, 1), "3": (2, -1), "4": (2, 1)},
    "U": {"1": (-2, -1), "2": (-2, 1), "3": (2, -1), "4": (2, 1)},
    BLOCK: {},          # los pines de un bloque los declara la instancia
}
assert all(set(PIN_OFFSETS[t]) == set(COMPONENT_PINS[t]) for t in COMPONENT_PINS), "pin map out of sync"


def rotate_offset(offset: tuple[int, int], rot: int) -> tuple[int, int]:
    """Rotate a grid offset clockwise by a multiple of 90 degrees."""
    x, y = offset
    for _ in range((rot // 90) % 4):
        x, y = -y, x
    return x, y


def mirror_offset(offset: tuple[int, int], mirror: str) -> tuple[int, int]:
    """Reflect a grid offset in the component's own frame ('h': left-right, 'v': up-down)."""
    x, y = offset
    if mirror == "h":
        x = -x
    elif mirror == "v":
        y = -y
    return x, y


def placement(comp: Component) -> tuple[int, int, int] | None:
    m = comp.metadata or {}
    if "x" in m and "y" in m:
        return int(m["x"]), int(m["y"]), int(m.get("rot", 0))
    return None


def mirror_of(comp: Component) -> str:
    """The reflection stored for a component ('' when it is not mirrored)."""
    m = str((comp.metadata or {}).get("mirror", ""))
    return m if m in ("h", "v") else ""


def _block_offsets(comp: Component) -> dict[str, tuple[int, int]]:
    """A block's pins: left and right columns, two units apart, centred.

    The interface says which side each pin sits on and its order; the vertical
    spread is symmetric (``2i - (k-1)``) so it stays on the grid and the
    drawing is stable whatever the interface is.
    """
    out: dict[str, tuple[int, int]] = {}
    for lado, x in (("l", -3), ("r", 3)):
        pines = [p for p, l in block_interface(comp) if l == lado]
        k = len(pines)
        for i, pin in enumerate(pines):
            out[pin] = (x, 2 * i - (k - 1))
    return out


def _pin_offsets(comp: Component) -> dict[str, tuple[int, int]]:
    """Pin offsets before rotation: the type's table, or the block's interface."""
    if comp.type.upper() == BLOCK:
        return _block_offsets(comp)
    return PIN_OFFSETS[comp.type.upper()]


def pin_positions(comp: Component, pos: tuple[int, int, int]) -> dict[str, tuple[int, int]]:
    """Absolute grid position of every pin of ``comp`` placed at ``pos`` (mirror applied first)."""
    x, y, rot = pos
    mir = mirror_of(comp)
    return {pin: (x + dx, y + dy)
            for pin, off in _pin_offsets(comp).items()
            for dx, dy in [rotate_offset(mirror_offset(off, mir), rot)]}


def layout(circuit: Circuit) -> dict[str, tuple[int, int, int]]:
    """Placement of every component: the stored one, else a tidy default on a grid of free cells."""
    out, taken = {}, set()
    for c in circuit.components:
        p = placement(c)
        if p:
            out[c.ref.upper()] = p
            taken.add((p[0], p[1]))
    col = row = 0
    for c in sorted(circuit.components, key=lambda c: c.ref.upper()):
        if c.ref.upper() in out:
            continue
        while (col * 8 + 4, row * 8 + 4) in taken:
            col += 1
        out[c.ref.upper()] = (col * 8 + 4, row * 8 + 4, 0)
        taken.add((col * 8 + 4, row * 8 + 4))
        col += 1
        if col >= 5:
            col, row = 0, row + 1
    return out


def _rebuild(circuit: Circuit, components: list[Component]) -> Circuit:
    out = Circuit(circuit.name)
    out.notes = circuit.notes
    out.parametros = dict(circuit.parametros)
    for c in components:
        out.add(c)
    return out


def _swap(circuit: Circuit, ref: str, new: Component | None) -> Circuit:
    ref = ref.upper()
    if not any(c.ref.upper() == ref for c in circuit.components):
        raise ValueError(f"no existe el componente {ref}")
    return _rebuild(circuit, [new if c.ref.upper() == ref and new is not None else c
                              for c in circuit.components if not (new is None and c.ref.upper() == ref)])


def _get(circuit: Circuit, ref: str) -> Component:
    for c in circuit.components:
        if c.ref.upper() == ref.upper():
            return c
    raise ValueError(f"no existe el componente {ref}")


def fresh_net(circuit: Circuit) -> str:
    n = 1
    while f"n{n}" in circuit.nets:
        n += 1
    return f"n{n}"


def next_ref(circuit: Circuit, ctype: str) -> str:
    used = {c.ref.upper() for c in circuit.components}
    n = 1
    while f"{ctype.upper()}{n}" in used:
        n += 1
    return f"{ctype.upper()}{n}"


# -- operations -------------------------------------------------------------------------------------
def place(circuit: Circuit, spec, x: int, y: int, parameters: dict, ref: str = "") -> Circuit:
    """Add a component of ``spec`` at grid (x, y); every pin starts on its own fresh net."""
    used = set(circuit.nets)
    pins = {}
    for pin in COMPONENT_PINS[spec.type]:
        n = 1
        while f"n{n}" in used:
            n += 1
        used.add(f"n{n}")
        pins[pin] = f"n{n}"
    value = parse_quantity(spec.value_default) if spec.value_label and spec.value_default else None
    comp = Component((ref or next_ref(circuit, spec.type)).upper(), spec.type, value, pins, dict(parameters),
                     {"x": int(x), "y": int(y), "rot": 0})
    return _rebuild(circuit, [*circuit.components, comp])


def place_item(circuit: Circuit, item, x: int, y: int, ref: str = "") -> Circuit:
    """Add a piece of the component library (§7.3) at (x, y), with its defaults and limits."""
    from academic_core.domain.circuits.circuits.biblioteca_componentes import componente_de
    used = set(circuit.nets)
    pins = {}
    for pin in COMPONENT_PINS[item.kind.upper()]:
        n = 1
        while f"n{n}" in used:
            n += 1
        used.add(f"n{n}")
        pins[pin] = f"n{n}"
    comp = componente_de(item, (ref or next_ref(circuit, item.kind.upper())).upper(), pins)
    comp.metadata.update({"x": int(x), "y": int(y), "rot": 0})
    return _rebuild(circuit, [*circuit.components, comp])


def place_block(circuit: Circuit, hoja, x: int, y: int, ref: str = "") -> Circuit:
    """Add a block instance of ``hoja`` at (x, y); every pin starts on its own fresh net.

    The instance carries the sheet name and the interface (names and sides),
    so the drawing, the netlist and the format know the block without
    consulting the library.
    """
    used = set(circuit.nets)
    pins = {}
    for pin, _lado in hoja.pins:
        n = 1
        while f"n{n}" in used:
            n += 1
        used.add(f"n{n}")
        pins[pin] = f"n{n}"
    comp = Component((ref or next_ref(circuit, BLOCK)).upper(), BLOCK, None, pins,
                     {"sheet": hoja.name,
                      "pins": [[p, lado] for p, lado in hoja.pins]},
                     {"x": int(x), "y": int(y), "rot": 0})
    return _rebuild(circuit, [*circuit.components, comp])


def move(circuit: Circuit, ref: str, x: int, y: int) -> Circuit:
    c = _get(circuit, ref)
    return _swap(circuit, ref, replace(c, metadata={**c.metadata, "x": int(x), "y": int(y),
                                                     "rot": int((c.metadata or {}).get("rot", 0))}))


def rotate(circuit: Circuit, ref: str) -> Circuit:
    c = _get(circuit, ref)
    p = placement(c) or layout(circuit)[c.ref.upper()]
    return _swap(circuit, ref, replace(c, metadata={**c.metadata, "x": p[0], "y": p[1], "rot": (p[2] + 90) % 360}))


# -- arreglo y reflejo (A3): alinear, repartir, espejo -----------------------------------------------
def _body(circuit: Circuit, ref: str) -> tuple[int, int, int, int]:
    """``(left, top, right, bottom)`` of a part: its anchor plus every pin."""
    c = _get(circuit, ref)
    pos = placement(c) or layout(circuit)[c.ref.upper()]
    pts = [pos[:2], *pin_positions(c, pos).values()]
    xs = [pt[0] for pt in pts]
    ys = [pt[1] for pt in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _snap(value: int, step: int) -> int:
    """Nearest multiple of ``step`` (ties round away from zero, no banker's surprise)."""
    q, r = divmod(value, step)
    return (q + 1) * step if 2 * r >= step else q * step


ALIGN_EDGES = ("left", "right", "top", "bottom", "cx", "cy")
DISTRIBUTE_AXES = ("h", "v")


def align(circuit: Circuit, refs, edge: str) -> Circuit:
    """Line up the selection on a common edge or centre, by body not by anchor.

    ``edge`` is ``left``, ``right``, ``cx`` (horizontal centre), ``top``,
    ``bottom`` or ``cy`` (vertical centre). Two parts is the minimum: one
    has nothing to line up with (returned unchanged).
    """
    if edge not in ALIGN_EDGES:
        raise ValueError(f"alineación desconocida: {edge!r}")
    refs = [r.upper() for r in refs]
    if len(refs) < 2:
        return circuit
    box = {r: _body(circuit, r) for r in refs}
    lefts = min(b[0] for b in box.values())
    rights = max(b[2] for b in box.values())
    tops = min(b[1] for b in box.values())
    bottoms = max(b[3] for b in box.values())
    out = circuit
    for r in refs:
        left, top, right, bottom = box[r]
        x, y, _rot = placement(_get(out, r)) or layout(out)[r]
        dx = dy = 0
        if edge == "left":
            dx = lefts - left
        elif edge == "right":
            dx = rights - right
        elif edge == "cx":
            dx = round((lefts + rights) / 2 - (left + right) / 2)
        elif edge == "top":
            dy = tops - top
        elif edge == "bottom":
            dy = bottoms - bottom
        elif edge == "cy":
            dy = round((tops + bottoms) / 2 - (top + bottom) / 2)
        if dx or dy:
            out = move(out, r, x + dx, y + dy)
    return out


def distribute(circuit: Circuit, refs, axis: str) -> Circuit:
    """Space the selection evenly by centres, keeping the two extremes.

    ``axis`` is ``h`` (horizontal) or ``v`` (vertical). Three parts is the
    minimum: with two there is nothing in between (returned unchanged).
    """
    if axis not in DISTRIBUTE_AXES:
        raise ValueError(f"reparto desconocido: {axis!r}")
    refs = [r.upper() for r in refs]
    if len(refs) < 3:
        return circuit
    box = {r: _body(circuit, r) for r in refs}
    centre = {r: ((box[r][0] + box[r][2]) / 2 if axis == "h"
                  else (box[r][1] + box[r][3]) / 2) for r in refs}
    order = sorted(refs, key=lambda r: (centre[r], r))
    lo, hi = centre[order[0]], centre[order[-1]]
    step = (hi - lo) / (len(order) - 1)
    out = circuit
    for i, r in enumerate(order[1:-1], start=1):
        x, y, _rot = placement(_get(out, r)) or layout(out)[r]
        delta = round(lo + step * i) - round(centre[r])
        out = move(out, r, x + delta, y) if axis == "h" else move(out, r, x, y + delta)
    return out


def space(circuit: Circuit, refs, axis: str, gap: int) -> Circuit:
    """Separate the selection by a fixed gap between bodies, first one still.

    ``axis`` is ``h`` or ``v``; ``gap`` is the empty space between adjacent
    bodies in grid units (0 makes them touch). Parts are ordered by their
    leading edge; the first stays put and each following one is placed a
    ``gap`` after the previous one's trailing edge.
    """
    if axis not in DISTRIBUTE_AXES:
        raise ValueError(f"reparto desconocido: {axis!r}")
    if not isinstance(gap, int) or gap < 0:
        raise ValueError("el hueco es un entero de rejilla ≥ 0")
    refs = [r.upper() for r in refs]
    if len(refs) < 2:
        return circuit
    box = {r: _body(circuit, r) for r in refs}
    order = sorted(refs, key=lambda r: (box[r][0] if axis == "h" else box[r][1], r))
    out = circuit
    cursor: int | None = None
    for r in order:
        left, top, right, bottom = box[r]
        x, y, _rot = placement(_get(out, r)) or layout(out)[r]
        if cursor is None:                       # the first stays and sets the cursor
            cursor = right if axis == "h" else bottom
            continue
        if axis == "h":
            out = move(out, r, x + (cursor + gap - left), y)
            cursor = cursor + gap + (right - left)
        else:
            out = move(out, r, x, y + (cursor + gap - top))
            cursor = cursor + gap + (bottom - top)
    return out


def snap(circuit: Circuit, refs, step: int = 1) -> Circuit:
    """Pull the selection's anchors onto multiples of ``step`` (align to the grid).

    Positions already are whole grid units, so ``step=1`` is a no-op; a
    coarser ``step`` (4, 8...) tidies a messy drawing onto a visible grid.
    """
    if not isinstance(step, int) or step < 1:
        raise ValueError("el paso de rejilla es un entero ≥ 1")
    refs = [r.upper() for r in refs]
    if not refs:
        return circuit
    out = circuit
    for r in refs:
        x, y, _rot = placement(_get(out, r)) or layout(out)[r]
        nx, ny = _snap(x, step), _snap(y, step)
        if (nx, ny) != (x, y):
            out = move(out, r, nx, ny)
    return out


def mirror(circuit: Circuit, refs, axis: str = "h") -> Circuit:
    """Reflect the selection in its own frame; pressing again clears that axis.

    ``axis`` is ``h`` (left-right) or ``v`` (up-down). The decision is made
    for the whole selection: if every part is already mirrored on that
    axis it clears it, otherwise all end on it — one press, one step.
    """
    if axis not in ("h", "v"):
        raise ValueError(f"espejo desconocido: {axis!r}")
    refs = [r.upper() for r in refs]
    if not refs:
        return circuit
    comps = [_get(circuit, r) for r in refs]
    value = "" if all(mirror_of(c) == axis for c in comps) else axis
    out = circuit
    for c in comps:
        md = dict(c.metadata or {})
        if value:
            md["mirror"] = value
        else:
            md.pop("mirror", None)
        out = _swap(out, c.ref, replace(c, metadata=md))
    return out


def delete(circuit: Circuit, ref: str) -> Circuit:
    return _swap(circuit, ref, None)


def set_value(circuit: Circuit, ref: str, text: str) -> Circuit:
    """New value: a magnitude (``4.7 kohm``) or an expression over the ``.param`` (``{Rf/Ri}``)."""
    from academic_core.domain.circuits.circuits import parametros as P
    c = _get(circuit, ref)
    if c.type.upper() not in ("R", "C", "L", "V", "I", "E", "G", "H", "F", "T"):
        raise ValueError(f"{c.ref} no tiene un valor que editar (su modelo está en sus parámetros)")
    if P.es_expresion(text):
        return P.fija_expresion(circuit, ref, text)
    md = {k: v for k, v in (c.metadata or {}).items() if k != P.EXPR}
    return _swap(circuit, ref, replace(c, value=parse_quantity(text), metadata=md))


def _net_of(circuit: Circuit, ref: str, pin: str) -> str:
    return _get(circuit, ref).pins[pin]


def _merge(circuit: Circuit, keep: str, drop: str) -> Circuit:
    if keep == drop:
        return circuit
    return _rebuild(circuit, [replace(c, pins={p: (keep if n == drop else n) for p, n in c.pins.items()})
                              for c in circuit.components])


def connect(circuit: Circuit, a: tuple[str, str], b: tuple[str, str]) -> Circuit:
    """Join two pins: they end up on one net. Ground wins, then a name the student chose over n1, n2..."""
    na, nb = _net_of(circuit, *a), _net_of(circuit, *b)
    if na == nb:
        return circuit
    if GROUND in (na, nb):
        keep = GROUND
    elif _AUTO_NET.match(na) and not _AUTO_NET.match(nb):
        keep = nb
    else:
        keep = na
    return _merge(circuit, keep, nb if keep == na else na)


def ground(circuit: Circuit, ref: str, pin: str) -> Circuit:
    """Tie a pin (and everything already wired to it) to the reference node 0."""
    return _merge(circuit, GROUND, _net_of(circuit, ref, pin))


def detach(circuit: Circuit, ref: str, pin: str) -> Circuit:
    """Move one pin onto a fresh net, leaving the rest of its old net connected."""
    c = _get(circuit, ref)
    return _swap(circuit, ref, replace(c, pins={**c.pins, pin: fresh_net(circuit)}))


def reconecta(circuit: Circuit, desde: tuple[str, str],
              hasta: tuple[str, str]) -> Circuit:
    """Reconecta arrastrando un cable: **mueve** el extremo ``desde`` a la red de ``hasta``.

    Es distinto de :func:`connect`, que **funde** las dos redes enteras. Aquí solo
    cambia ``desde``: deja su red (el resto de esa red se queda junto) y pasa a la
    de ``hasta`` (cuyo resto tampoco se toca). Es ``detach`` + ``connect``; si ya
    comparten red (o es el mismo pin) no hay nada que mover y se devuelve igual.
    """
    if desde == hasta:
        return circuit
    if _net_of(circuit, *desde) == _net_of(circuit, *hasta):
        return circuit
    return connect(detach(circuit, *desde), desde, hasta)


def rename_net(circuit: Circuit, old: str, new: str) -> Circuit:
    new = new.strip()
    # un nombre de red normal o una **línea de bus** (`A[3]`); el bus se deduce del nombre (ola 11)
    from academic_core.domain.circuits.circuits.buses import es_nombre_de_bus
    if not new or not (re.fullmatch(r"[A-Za-z0-9_]+", new) or es_nombre_de_bus(new)):
        raise ValueError("el nombre del nodo solo puede usar letras, números, _ y un bus como A[3]")
    return _merge(circuit, new, old)  # naming a net after an existing one joins the two


def freeze_layout(circuit: Circuit) -> Circuit:
    """Write the placement of every component into its metadata, so later edits never shuffle the drawing."""
    lay = layout(circuit)
    return _rebuild(circuit, [c if placement(c) else replace(c, metadata={
        **c.metadata, "x": lay[c.ref.upper()][0], "y": lay[c.ref.upper()][1], "rot": lay[c.ref.upper()][2]})
        for c in circuit.components])


def set_parameters(circuit: Circuit, ref: str, parameters: dict) -> Circuit:
    c = _get(circuit, ref)
    return _swap(circuit, ref, replace(c, parameters=dict(parameters)))


def set_model_parameters(circuit: Circuit, ref: str, parameters: dict, exprs: dict) -> Circuit:
    """Model parameters of a D/Q/M/J, some of them as expressions over the ``.param`` (§7.2).

    ``parameters`` are the typed values (for an expression key, any placeholder:
    it is replaced by the evaluated expression); ``exprs`` maps engine keys to
    their expression. A key that had an expression and is now a plain number
    loses it. Fails closed: an expression that cannot be evaluated rejects the
    whole edit and the circuit is unchanged.
    """
    from academic_core.domain.circuits.circuits import parametros as P
    out = set_parameters(circuit, ref, parameters)
    antes = (_get(out, ref).metadata or {}).get(P.EXPR_MODELO) or {}
    for k in list(antes):
        if k not in exprs:
            out = P.quita_expresion_modelo(out, ref, k)
    for k, e in (exprs or {}).items():
        out = P.fija_expresion_modelo(out, ref, k, e)
    return out


def nets_of(circuit: Circuit) -> dict[str, list[tuple[str, str]]]:
    """``{net: [(ref, pin), ...]}``: what is wired together, from the netlist itself."""
    out: dict[str, list[tuple[str, str]]] = {}
    for c in circuit.components:
        for pin, net in c.pins.items():
            out.setdefault(net, []).append((c.ref.upper(), pin))
    return out


def is_auto_net(name: str) -> bool:
    return bool(_AUTO_NET.match(name))


# -- buses (ola 11, §7.2) --------------------------------------------------------------
def buses_de(circuit: Circuit) -> dict:
    """Los buses del circuito, deducidos de sus redes (``{base: Bus}``).

    El bus no se declara aparte: la red ``A[3]`` ya dice que es la línea 3 del
    bus ``A``. Ver `domain.circuits.circuits.buses`.
    """
    from academic_core.domain.circuits.circuits.buses import buses_de as _buses
    return _buses(circuit.nets)


def base_de_bus(net: str) -> str | None:
    """La base del bus del que ``net`` es línea (``A[3]`` -> ``"A"``), o ``None``."""
    from academic_core.domain.circuits.circuits.buses import descompone
    d = descompone(net)
    return None if d is None else d[0]



# -- cableado explícito (A4, §6.3 y §7.2) ----------------------------------------------
def anclas(circuit: Circuit) -> dict[str, tuple[int, int]]:
    """``{"R1.1": (x, y)}``: la posición de rejilla del anclaje de cada pin."""
    out: dict[str, tuple[int, int]] = {}
    lay = layout(circuit)
    for c in circuit.components:
        ref = c.ref.upper()
        for pin, pt in pin_positions(c, lay[ref]).items():
            out[f"{ref}.{pin}"] = pt
    return out


def red_de_pin(circuit: Circuit) -> dict[str, str]:
    """``{"R1.1": "N1"}``: la red declarada de cada pin (sin la tierra, §6.3)."""
    out: dict[str, str] = {}
    for c in circuit.components:
        ref = c.ref.upper()
        for pin, net in c.pins.items():
            if net != GROUND:
                out[f"{ref}.{pin}"] = net
    return out


def cableado_de(circuit: Circuit) -> dict:
    """Los cables y las uniones explícitos del circuito (§6.3, §7.2).

    Agrupa los anclajes de los pines por red (la tierra se dibuja con símbolos,
    no con cables), los enruta en ortogonal con el motor de dominio y devuelve
    ``{"cables": [...], "junctions": [...]}`` listo para `SchematicDoc`.
    """
    from academic_core.domain.circuits.circuits.cableado import cables_de_redes
    pts = anclas(circuit)
    redes: dict[str, list] = {}
    for c in circuit.components:
        ref = c.ref.upper()
        for pin, net in c.pins.items():
            if net != GROUND:
                redes.setdefault(net, []).append(pts[f"{ref}.{pin}"])
    cables, uniones = cables_de_redes(redes)
    return {"cables": cables, "junctions": uniones}


def comprueba_cableado(circuit: Circuit) -> list[str]:
    """§6.3(c): la conectividad deducida de la geometría coincide con el netlist.

    Vacío = todo cuadra. Con un documento retocado a mano, los errores son
    ``SCHEMATIC_NET_MISMATCH`` nombrando las dos redes en conflicto.
    """
    from academic_core.domain.circuits.circuits.cableado import (
        comprueba_conectividad,
    )
    cab = cableado_de(circuit)
    return comprueba_conectividad(cab["cables"], cab["junctions"],
                                  anclas(circuit), red_de_pin(circuit))


def esquema_con_cables(circuit: Circuit, titulo: str = "", **kw):
    """El esquema `circuits/1` con sus cables y uniones explícitos (§3.8.1).

    Es ``SchematicDoc.from_circuit`` más el cableado de :func:`cableado_de`:
    el documento geométrico lleva la conexión, no solo los símbolos.
    """
    from academic_core.domain.circuits.circuits.schematic import SchematicDoc
    doc = SchematicDoc.from_circuit(circuit, titulo, **kw)
    cab = cableado_de(circuit)
    doc.cables = cab["cables"]
    doc.junctions = cab["junctions"]
    return doc

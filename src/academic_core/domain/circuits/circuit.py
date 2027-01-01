"""Circuit model (Phase 6): explicit pins/nets, topology validation, netlist.

Component types: R, C, L, V (voltage source), I (current source), D (diode,
diode-kind variants Zener/LED/Schottky/photodiode via the ``kind`` parameter),
Q (BJT transistor), M (F8-K MOSFET: pins "D", "G", "S", "B"; no value,
parameters carry the Shichman-Hodges model), J (F8-K JFET: pins "D", "G",
"S"; no value, parameters carry the square-law model), E/G/H/F (F8-E linear
dependent sources), O (F8-F ideal
op-amp: pins "+", "-", "o"; no value, no parameters), T (F8-G ideal
transformer: pins "1", "2" primary +/-, "3", "4" secondary +/-, dimensionless
turns-ratio value, no parameters), Z (CI-6 lossless transmission line, the
SPICE ``T`` element: pins "1", "2" port 1 +/-, "3", "4" port 2 +/-; no value,
parameters ``Z0`` and ``TD``). X is a **block** (CI-4 A1): one sub-sheet
seen as a single symbol, so its pins are the sub-sheet interface and the
instance declares them (``parameters["pins"]``); ``bloques.py`` defines the
sub-sheet, flattens a hierarchy and exports it as ``.subckt``. Each declares
its pins; nets are explicit
objects. Netlist is deterministic (sorted by reference) and parseable back
(roundtrip). No simulation here — netlist is representation only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from academic_core.domain.circuits.units import (
    Quantity, UnitError, parse_quantity,
)

CIRCUIT_VERSION = "engcircuit/6.0"
#: §B.1/§7 de la especificación: un documento que usa un **tipo nuevo** se
#: escribe como `engcircuit/7.0`; los demás conservan `6.0` y su huella. El
#: lector acepta las dos (la versión va en un comentario de la cabecera).
CIRCUIT_VERSION_7 = "engcircuit/7.0"
#: Opt-in netlist mode (``to_netlist(include_parameters=True)``): the same
#: readable deck plus the ``*@`` envelopes that ``to_storage`` already emits,
#: so the control data of E/G/H/F (and any other model parameter) survives a
#: plain-netlist roundtrip. *Opt-in only*: the default netlist and its digest
#: stay byte-identical (H3 in CIRCUITS_LAB.md) and ``version_de`` is untouched.
CIRCUIT_VERSION_8 = "engcircuit/8.0"
#: tipos que solo existen desde `engcircuit/7.0` (CI-6: la línea ideal `Z`)
TIPOS_7 = frozenset({"Z"})


def version_de(componentes) -> str:
    """`engcircuit/7.0` si algún componente es de un tipo de `TIPOS_7`; si no, `6.0`."""
    return CIRCUIT_VERSION_7 if any(c.type.upper() in TIPOS_7 for c in componentes) \
        else CIRCUIT_VERSION

#: Letra del tipo «bloque»: una hoja entera (jerarquía §7.7) vista como un
#: símbolo. Sus pines los declara la instancia, no el tipo.
BLOCK = "X"

COMPONENT_PINS = {
    "R": ("1", "2"), "C": ("1", "2"), "L": ("1", "2"),
    "V": ("+", "-"), "I": ("+", "-"),
    "D": ("A", "K"), "Q": ("C", "B", "E"),
    # F8-K MOSFET (Shichman-Hodges Level 1): "D" drain, "G" gate,
    # "S" source, "B" bulk (explicit; tie B to S for 3-terminal use).
    # No value; model lives in `parameters`.
    "M": ("D", "G", "S", "B"),
    # F8-K JFET (square-law): "D" drain, "G" gate, "S" source.
    # No value; model lives in `parameters`.
    "J": ("D", "G", "S"),
    # F8-E linear dependent sources (SPICE letters): output pins "+"/"-";
    # control data lives in `parameters` (E/G: cp/cn nets, H/F: control_ref).
    "E": ("+", "-"), "G": ("+", "-"), "H": ("+", "-"), "F": ("+", "-"),
    # F8-F ideal op-amp (nullor): "+" non-inverting input, "-" inverting
    # input, "o" output. No value, no parameters — topology in pins only.
    "O": ("+", "-", "o"),
    # F8-G ideal transformer: "1"/"2" primary +/-, "3"/"4" secondary +/-.
    # Turns ratio n lives in `value` (dimensionless); no parameters.
    "T": ("1", "2", "3", "4"),
    # CI-6 §8.13 línea de transmisión ideal sin pérdidas (el elemento T de
    # SPICE; aquí la T ya es el transformador): "1"/"2" puerto 1 +/−,
    # "3"/"4" puerto 2 +/−. Sin valor; `parameters` = {"Z0": Ω, "TD": s}.
    "Z": ("1", "2", "3", "4"),
    # Bloque (CI-4 A1): una sola hoja vista como un símbolo. Sus pines son la
    # interfaz de la hoja y los declara la instancia
    # (`parameters["pins"]`), no el tipo; por eso la tabla no lista ninguno.
    BLOCK: (),
}

_REF_RE = re.compile(r"^([RCLVIDQEGHFOTMJZX])(\d+)$", re.IGNORECASE)
#: Un nombre de pin es libre (``0``, ``+``, ``in``): solo se le prohíbe el
#: espacio y el ``=``, que son sintaxis del netlist de bloques.
_PIN_NAME_RE = re.compile(r"^[^\s=]+$")



class CircuitError(ValueError):
    pass


@dataclass(frozen=True)
class Component:
    # NOTE (pre-F8-F audit: KNOWN ARCHITECTURAL DEBT): frozen=True blocks
    # attribute reassignment, NOT mutation of the contained pins /
    # parameters / metadata dicts. Audited 2026-09: no engine in
    # src/ mutates them (every derived circuit copies via dict(...),
    # builders create new objects); Circuit.components/nets are mutated
    # only by Circuit.add during construction. Do not treat frozen=True
    # as deep immutability, and do not refactor without a demonstrated
    # functional defect.
    ref: str  # R1, C3, Q2, M1, J3, E1, G2, O1, T1, X1… (type letter + number)
    type: str  # R|C|L|V|I|D|Q|M|J|E|G|H|F|O|T|Z|X (T: ideal transformer, n in value; Z: line; X: block)
    value: Quantity | None  # None for ideal/semiconductor placeholders
    pins: dict  # pin name -> net name
    parameters: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        m = _REF_RE.match(self.ref or "")
        if not m or m.group(1).upper() != self.type.upper():
            raise CircuitError(f"ref {self.ref!r} mismatches type {self.type!r}")
        if self.type.upper() not in COMPONENT_PINS:
            raise CircuitError(f"unknown component type: {self.type}")
        if self.type.upper() == BLOCK:
            _valida_bloque(self)
            return
        want = set(COMPONENT_PINS[self.type.upper()])
        if set(self.pins) != want:
            raise CircuitError(
                f"{self.ref} pins {sorted(self.pins)} != {sorted(want)}")
        for pin, net in self.pins.items():
            if not net or not str(net).strip():
                raise CircuitError(f"{self.ref}.{pin}: empty net")
            if _tiene_control(str(net)):
                raise CircuitError(f"{self.ref}.{pin}: el nombre de red tiene caracteres de "
                                   "control (saltos de línea…), no se admite (§19.1)")
        orden = COMPONENT_PINS[self.type.upper()]
        if list(self.pins) != list(orden):
            # 2026-11-14 (defecto demostrado, tests/test_circuits_orden_pines.py): varias
            # partes del motor leen los pines en el orden del dict; un V con {"-", "+"}
            # daba el balance de potencias con el signo cambiado. Se guarda el canónico.
            object.__setattr__(self, "pins", {p: self.pins[p] for p in orden})
        if self.value is not None and not isinstance(self.value, Quantity):
            raise CircuitError("value must be a Quantity")


def _tiene_control(texto: str) -> bool:
    """CI-16 D4 (§19.1): un salto de línea en un nombre que se escribe en el netlist es una
    tarjeta nueva (`.control … shell …`, demostrado el 2026-11-23). Se rechaza en el modelo."""
    return any(ord(ch) < 32 or 0x7F <= ord(ch) <= 0x9F or ch in "\u2028\u2029"
               for ch in texto)


def _valida_bloque(comp: "Component") -> None:
    """A block instance: a pinned interface and the sheet it stands for, no value."""
    if not comp.pins:
        raise CircuitError(f"{comp.ref}: un bloque necesita al menos un pin")
    if comp.value is not None:
        raise CircuitError(f"{comp.ref}: un bloque no lleva valor")
    for pin, net in comp.pins.items():
        if not _PIN_NAME_RE.match(pin or ""):
            raise CircuitError(f"{comp.ref}.{pin}: nombre de pin de bloque inválido")
        if not net or not str(net).strip():
            raise CircuitError(f"{comp.ref}.{pin}: empty net")
        if _tiene_control(str(net)):
            raise CircuitError(f"{comp.ref}.{pin}: el nombre de red tiene caracteres de "
                               "control (saltos de línea…), no se admite (§19.1)")
    if not str((comp.parameters or {}).get("sheet", "")).strip():
        raise CircuitError(f"{comp.ref}: bloque sin hoja (parameters['sheet'])")
    if _tiene_control(str(comp.parameters["sheet"])):
        raise CircuitError(f"{comp.ref}: el nombre de la hoja tiene caracteres de control (§19.1)")
    if {name for name, _ in block_interface(comp)} != set(comp.pins):
        raise CircuitError(f"{comp.ref}: la interfaz no casa con sus pines")


def block_interface(comp: "Component") -> list[tuple[str, str]]:
    """Pin interface of a block instance: ``[(name, side), ...]`` in order.

    ``side`` is ``"l"`` (left) or ``"r"`` (right), which is where the drawing
    puts the pin. The instance carries it in ``parameters["pins"]``; a block
    rebuilt from a bare netlist has only the names left, so the halves are
    defaulted (first half left, the rest right) — a deterministic layout.
    """
    raw = (comp.parameters or {}).get("pins")
    if isinstance(raw, (list, tuple)) and raw:
        out = []
        for item in raw:
            if not (isinstance(item, (list, tuple)) and len(item) == 2):
                raise CircuitError(f"{comp.ref}: interfaz de bloque mal formada")
            name, side = str(item[0]).strip(), str(item[1]).strip().lower()
            if not name or side not in ("l", "r"):
                raise CircuitError(f"{comp.ref}: pin de bloque inválido {item!r}")
            out.append((name, side))
        return out
    names = sorted(comp.pins)
    half = (len(names) + 1) // 2
    return [(n, "l" if i < half else "r") for i, n in enumerate(names)]


def pin_order(comp: "Component") -> tuple[str, ...]:
    """Pins in the order the netlist, the drawing and the interface use."""
    if comp.type.upper() == BLOCK:
        return tuple(name for name, _side in block_interface(comp))
    return COMPONENT_PINS[comp.type.upper()]


@dataclass
class Circuit:
    name: str
    components: list[Component] = field(default_factory=list)
    nets: set[str] = field(default_factory=set)
    notes: str = ""
    #: `.param` globales del circuito (CI-4, §7.2 «Parámetros»): nombre →
    #: expresión en texto (sin llaves), en el orden en que se definieron. El
    #: valor de una pieza puede ser una expresión sobre ellos
    #: (``metadata["expr"]``); ``circuits/parametros.py`` la evalúa.
    parametros: dict = field(default_factory=dict)
    _refs_upper: set[str] = field(default_factory=set, init=False, repr=False, compare=False)

    def __post_init__(self):
        if _tiene_control(str(self.name)):
            raise CircuitError("el nombre del circuito tiene caracteres de control "
                               "(saltos de línea…), no se admite (§19.1)")
        if self.components:
            self._refs_upper = {c.ref.upper() for c in self.components}

    def add(self, comp: Component) -> None:
        if len(self._refs_upper) != len(self.components):
            self._refs_upper = {c.ref.upper() for c in self.components}
        ref_u = comp.ref.upper()
        if ref_u in self._refs_upper:
            raise CircuitError(f"duplicate reference: {comp.ref}")
        self.components.append(comp)
        self._refs_upper.add(ref_u)
        self.nets.update(comp.pins.values())

    def _add_en_bloque(self, comp: Component, refs: set) -> None:
        """``add`` para quien carga muchas piezas seguidas en un circuito **nuevo**.

        ``refs`` es el conjunto de referencias en mayúsculas que ya están, y lo lleva quien
        llama (empieza vacío con el circuito). La comprobación y el error son los de ``add``,
        pero sin rehacer el conjunto en cada pieza: ``add`` es O(n) por pieza y cargar un
        diseño de 5 000 elementos era cuadrático (CI-16 F12, 2026-11-24: 2,6 s abrirlo).
        """
        ref_u = comp.ref.upper()
        if ref_u in refs:
            raise CircuitError(f"duplicate reference: {comp.ref}")
        self.components.append(comp)
        refs.add(ref_u)
        self._refs_upper.add(ref_u)
        self.nets.update(comp.pins.values())

    def validate(self) -> list[str]:
        """Topology warnings (empty = clean). Errors raise at add-time;
        this reports detectable electrical issues."""
        issues: list[str] = []
        if not self.components:
            issues.append("empty circuit")
        use: dict[str, list[str]] = {}
        for c in self.components:
            for pin, net in c.pins.items():
                use.setdefault(net, []).append(f"{c.ref}.{pin}")
        for net in sorted(self.nets):
            pins = use.get(net, [])
            if not pins:
                issues.append(f"empty net: {net}")
            elif len(pins) == 1:
                issues.append(f"floating pin: {pins[0]} (net {net})")
        return issues

    def to_netlist(self, include_parameters: bool = False) -> str:
        """Readable SPICE-like deck, deterministically sorted by reference.

        By default (``include_parameters=False``) the bytes are exactly the
        historical format consumed by ``circuit_digest`` and the golden
        tests: no ``*@`` lines and a header from :func:`version_de` (6.0/7.0).
        With ``include_parameters=True`` the header becomes
        ``engcircuit/8.0`` and the same ``*@`` envelopes produced by
        :meth:`to_storage` are appended, so a plain-netlist roundtrip keeps
        every component's ``parameters`` / ``metadata`` (and the global
        ``parametros``). Envelope generation is shared with storage so the
        two writers cannot drift.
        """
        header_version = CIRCUIT_VERSION_8 if include_parameters \
            else version_de(self.components)
        lines = [f"* {self.name} [{header_version}]"]
        for c in sorted(self.components, key=lambda c: c.ref.upper()):
            if c.type.upper() == BLOCK:
                # A block's pins are instance-declared, so they are written as
                # ``name=net`` pairs (the interface travels with the call) and
                # the sheet being instantiated closes the line.
                pins = " ".join(f"{p}={c.pins[p]}" for p in pin_order(c))
                lines.append(f"{c.ref.upper()} {pins} {c.parameters['sheet']}")
                continue
            pins = " ".join(c.pins[p] for p in COMPONENT_PINS[c.type.upper()])
            value = c.value.compact() if c.value else c.type.upper()
            lines.append(f"{c.ref.upper()} {pins} {value}")
        lines.append(".end")
        text = "\n".join(lines) + "\n"
        if include_parameters:
            extra = self._storage_extras()
            if extra:
                text = text.removesuffix(".end\n") + "\n".join(extra) + "\n.end\n"
        return text

    # -- storage: the netlist plus each component's model data ----------------------------------
    # ``to_netlist`` (default) is the readable SPICE-like text and stays exactly as it is (digests and golden
    # tests read it). It has no room for ``parameters`` / ``metadata`` (diode and transistor models,
    # controlled-source data, source waveforms), so storage appends them as ``*@`` comment lines:
    # any reader of the old format simply skips them. The opt-in 8.0 netlist mode reuses the very
    # same envelope lines (see ``_storage_extras``); only the header version differs.
    def _storage_extras(self) -> list[str]:
        """The ``*@`` / ``*@param`` comment lines that carry model data.

        Single source of truth for :meth:`to_storage` and for
        ``to_netlist(include_parameters=True)``; both call it, so their
        envelope bytes cannot drift.
        """
        import json
        extra = []
        for c in sorted(self.components, key=lambda c: c.ref.upper()):
            if c.parameters or c.metadata:
                blob = {"p": _enc(c.parameters), "m": _enc(c.metadata)}
                extra.append(f"*@ {c.ref.upper()} {json.dumps(blob, sort_keys=True, separators=(',', ':'))}")
        if self.parametros:
            # Una línea de comentario aparte: un lector antiguo la salta y el
            # netlist legible no cambia (los dorados lo leen).
            extra.insert(0, "*@param " + json.dumps(
                {str(k): str(v) for k, v in self.parametros.items()},
                ensure_ascii=False, separators=(',', ':')))
        return extra

    def to_storage(self) -> str:
        text = self.to_netlist()  # default: no envelopes, version_de() header
        extra = self._storage_extras()
        if not extra:
            return text
        return text.removesuffix(".end\n") + "\n".join(extra) + "\n.end\n"

    @classmethod
    def from_storage(cls, text: str, name: str = "imported") -> "Circuit":
        import json
        from dataclasses import replace
        base = cls.from_netlist(text, name)
        blobs = {}
        parametros: dict = {}
        for line in text.splitlines():
            if line.startswith("*@ "):
                _, ref, payload = line.split(" ", 2)
                blobs[ref.upper()] = json.loads(payload)
            elif line.startswith("*@param "):
                crudo = json.loads(line[len("*@param "):])
                if not isinstance(crudo, dict):
                    raise CircuitError("*@param no es un objeto nombre→expresión")
                parametros = {str(k): str(v) for k, v in crudo.items()}
        if not blobs:
            base.parametros = parametros
            return base
        out = cls(base.name)
        out.notes = base.notes
        out.parametros = parametros
        refs: set = set()
        for c in base.components:
            b = blobs.get(c.ref.upper())
            out._add_en_bloque(
                replace(c, parameters=_dec(b["p"]), metadata=_dec(b["m"])) if b else c, refs)
        return out

    @classmethod
    def from_netlist(cls, text: str, name: str = "imported") -> "Circuit":
        import json
        # Capture the trailing version token that used to be discarded (the
        # last bracket of ``* name [engcircuit/X.0]``). It must be the LAST
        # bracket: a circuit name may itself contain brackets (e.g. ``a[1]]b``)
        # and taking the first one would read ``1`` as a version. Missing tag
        # = legacy 6.0.
        version = None
        for header in text.splitlines():
            if header.startswith("* "):
                rest = header[2:].strip()
                name = rest.split(" [", 1)[0].strip() or name
                mver = re.search(r"\[([^\]]*)\]\s*$", rest)
                if mver:
                    version = mver.group(1).strip()
                break
        if version not in (None, CIRCUIT_VERSION, CIRCUIT_VERSION_7,
                           CIRCUIT_VERSION_8):
            raise CircuitError(f"unknown circuit version: {version!r}")
        # Only the opt-in 8.0 deck carries envelopes we must honour. For a
        # legacy 6.0/7.0 deck (including an old ``to_storage`` text handed
        # straight to from_netlist) every ``*`` line is skipped exactly as
        # before: from_storage remains the decoder for that format, and
        # test_f8e_netlist_limitation.py keeps describing it truthfully.
        strict = version == CIRCUIT_VERSION_8
        blobs: dict[str, dict] = {}
        parametros: dict = {}
        if strict:
            for line in text.splitlines():
                if line.startswith("*@ "):
                    _, ref, payload = line.split(" ", 2)
                    ref_u = ref.upper()
                    if ref_u in blobs:
                        raise CircuitError(f"duplicate `*@` envelope for {ref}")
                    try:
                        blob = json.loads(payload)
                    except (TypeError, ValueError) as exc:
                        raise CircuitError(
                            f"malformed `*@` envelope for {ref}: {exc}") from None
                    if not isinstance(blob, dict) or "p" not in blob or "m" not in blob:
                        raise CircuitError(f"malformed `*@` envelope for {ref}")
                    blobs[ref_u] = blob
                elif line.startswith("*@param "):
                    try:
                        crudo = json.loads(line[len("*@param "):])
                    except (TypeError, ValueError) as exc:
                        raise CircuitError(f"malformed `*@param`: {exc}") from None
                    if not isinstance(crudo, dict):
                        raise CircuitError("*@param no es un objeto nombre→expresión")
                    parametros = {str(k): str(v) for k, v in crudo.items()}

        circuit = cls(name)
        refs: set = set()
        for lineno, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line or line.startswith("*") or line == ".end":
                continue
            parts = line.split()
            if len(parts) < 3:
                raise CircuitError(f"line {lineno}: malformed {line!r}")
            ref, nets, value_s = parts[0], parts[1:-1], parts[-1]
            m = _REF_RE.match(ref)
            if not m:
                raise CircuitError(f"line {lineno}: bad ref {ref!r}")
            ctype = m.group(1).upper()
            ref_u = ref.upper()
            blob = blobs.get(ref_u)
            parameters = _dec(blob["p"]) if blob else {}
            metadata = _dec(blob["m"]) if blob else {}
            if ctype == BLOCK:
                pins = {}
                for tok in nets:
                    pin_name, sep, net = tok.partition("=")
                    if not sep or not pin_name or not net:
                        raise CircuitError(
                            f"line {lineno}: pin de bloque sin name=net: {tok!r}")
                    pins[pin_name] = net
                # The line is authoritative for the sheet; an envelope may
                # still carry the declared interface (`pins` with its sides).
                bparams = dict(parameters)
                bparams["sheet"] = value_s
                circuit._add_en_bloque(
                    Component(ref_u, BLOCK, None, pins, bparams, metadata), refs)
                continue
            want = COMPONENT_PINS.get(ctype)
            if want is None or len(nets) != len(want):
                raise CircuitError(f"line {lineno}: pin count mismatch for {ref}")
            try:
                value = parse_quantity(value_s)
            except UnitError:
                value = None
                if value_s != ctype:
                    raise CircuitError(f"line {lineno}: bad value {value_s!r}")
            circuit._add_en_bloque(Component(ref_u, ctype, value, dict(zip(want, nets)),
                                             parameters, metadata), refs)

        if strict:
            known = {c.ref.upper() for c in circuit.components}
            unknown = sorted(set(blobs) - known)
            if unknown:
                raise CircuitError(
                    f"`*@` envelope names unknown ref(s): {', '.join(unknown)}")
            for c in circuit.components:
                if c.ref.upper() in blobs and not (
                        isinstance(c.parameters, dict)
                        and isinstance(c.metadata, dict)):
                    raise CircuitError(
                        f"{c.ref}: malformed `*@` envelope (p/m must be objects)")
                t = c.type.upper()
                p = c.parameters
                if t in ("E", "G"):
                    for key in ("cp", "cn"):
                        if not isinstance(p.get(key), str) or not p[key].strip():
                            raise CircuitError(
                                f"{c.ref}: {t} netlist needs string {key!r} control net")
                elif t in ("H", "F"):
                    if not isinstance(p.get("control_ref"), str) \
                            or not p["control_ref"].strip():
                        raise CircuitError(
                            f"{c.ref}: {t} netlist needs string 'control_ref'")
            circuit.parametros = parametros
        return circuit


def _enc(value):
    """JSON-safe form of a parameter tree (str, int, Decimal, Quantity, dict, list)."""
    from decimal import Decimal
    if isinstance(value, Quantity):
        u = value.unit
        return {"$q": [str(value.value), u.symbol, u.base, u.prefix, list(u.dimension), str(u.factor)]}
    if isinstance(value, Decimal):
        return {"$d": str(value)}
    if isinstance(value, dict):
        return {str(k): _enc(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_enc(v) for v in value]
    return value


def _dec(value):
    from decimal import Decimal
    from academic_core.domain.circuits.units import Unit
    if isinstance(value, dict):
        if set(value) == {"$q"}:
            v, symbol, base, prefix, dim, factor = value["$q"]
            return Quantity(Decimal(v), Unit(symbol, base, prefix, tuple(dim), Decimal(factor)))
        if set(value) == {"$d"}:
            return Decimal(value["$d"])
        return {k: _dec(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_dec(v) for v in value]
    return value


@dataclass
class EngineeringProject:
    name: str
    subject_id: str = ""
    topic_id: str = ""
    description: str = ""
    circuits: list[str] = field(default_factory=list)  # circuit names/ids
    calculations: list[str] = field(default_factory=list)  # result digests
    doc_links: list[str] = field(default_factory=list)  # authoring resource ids

    def __post_init__(self):
        if not self.name.strip():
            raise CircuitError("project name required")
        from academic_core.domain.identity import validate
        for label, value, kind in (("subject_id", self.subject_id, "subject"),
                                   ("topic_id", self.topic_id, "topic")):
            if value:
                try:
                    got = validate(value)
                except ValueError:
                    raise CircuitError(f"bad {label}: {value}") from None
                if got != kind:
                    raise CircuitError(f"bad {label}: {value}")

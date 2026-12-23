# SPDX-License-Identifier: MIT
"""Máquinas de estados: de un enunciado (tabla, secuencia, contador o ecuaciones) a su diagrama, su circuito y su simulación.

El motor es ``domain.digital.seq`` (``fsm``, ``sintesis``, ``circuito``, ``plantillas``). Aquí se leen los enunciados, se ordenan los
resultados y se explican los pasos."""

from __future__ import annotations

import math
import random
import re
from collections import deque
from collections.abc import Sequence
from dataclasses import dataclass, field

from academic_core.application import logic_asm as ASM
from academic_core.application.digital_seq import _cubos, circuito_dibujado, fsm_de_esquema
from academic_core.application.logic_waves import failure as _failure
from academic_core.domain.digital.boolean import to_text
from academic_core.domain.digital.boolean.expr import VAR_RE, And, Not, Or, Var, Xor, evaluate, variables
from academic_core.domain.digital.boolean.parse import parse_expr
from academic_core.domain.digital.boolean.qm import quine_mccluskey
from academic_core.domain.digital.drc import pines_biestable
from academic_core.domain.digital.seq import biestables as B
from academic_core.domain.digital.seq import circuito as C
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import plantillas as PL
from academic_core.domain.digital.seq import sintesis as S
from academic_core.domain.digital.seq import texto as FT
from academic_core.errors import AcademicCoreError, ValidationError

MAX_INPUTS, MAX_STATES, MAX_STEPS = 4, 32, 64
CODES = (("binario", "Binario"), ("gray", "Gray"), ("one-hot", "Uno por estado"), ("own", "Los nombres"))
FLIPS = ("D", "T", "JK", "SR")
RIVAL_VARS = 7                                              # con más variables no se prueban todas las combinaciones
_PIN = re.compile(r"([DTJKSR])_?([A-Za-z0-9]+)\Z")

EXAMPLES = (
    ("Detector de 1011", lambda: PL.detector_secuencia("1011", True, "moore")),
    ("Detector de flanco", lambda: PL.detector_flanco("mealy")),
    ("Antirrebote", lambda: PL.antirrebote(3)),
    ("Semáforo", PL.semaforo),
    ("Ascensor", PL.ascensor),
    ("Expendedora", PL.expendedora),
    ("Petición y respuesta", PL.protocolo),
    ("Con estados de sobra", lambda: FT.desde_texto("tipo: mealy\nentradas: X\nsalidas: Z\ninicial: A\nA | B C | 0 0\nB | D E | 0 0\nC | F G | 0 0\nD | A A | 0 0\nE | A A | 0 1\nF | A A | 0 1\nG | A A | 0 0")),
)


def failure(exc: Exception) -> str:
    said = _failure(exc)
    return re.sub(r"^INVALID_[A-Z_]+: ", "", said)


# -- la tabla que se escribe ------------------------------------------------------------------
@dataclass
class Sheet:
    """La tabla tal como se está escribiendo: puede tener huecos."""

    kind: str = "moore"
    inputs: list[str] = field(default_factory=lambda: ["X"])
    outputs: list[str] = field(default_factory=lambda: ["Y"])
    start: str = "S0"
    rows: list[list] = field(default_factory=list)          # [estado, [siguientes], [salidas]]

    @property
    def across(self) -> int:
        return 1 << len(self.inputs)

    def fit(self) -> None:
        """Cada fila, con las casillas que tocan: al añadir una entrada se repite lo que había."""
        n, z = self.across, self.across if self.kind == "mealy" else 1
        for r in self.rows:
            for k, want in ((1, n), (2, z)):
                r[k] = [r[k][i * len(r[k]) // want] for i in range(want)] if r[k] else [""] * want

    def text(self) -> str:
        lines = [f"tipo: {self.kind}", f"entradas: {' '.join(self.inputs) or '-'}", f"salidas: {' '.join(self.outputs) or '-'}", f"inicial: {self.start}"]
        return "\n".join([*lines, *(f"{e} | {' '.join(n)} | {' '.join(o) if self.outputs else '-'}" for e, n, o in self.rows)])

    def machine(self) -> F.FSM:
        if not self.rows:
            raise ValidationError("Añade un estado para empezar.")
        names = [r[0] for r in self.rows]
        for e, nexts, outs in self.rows:
            for c, x in enumerate(nexts):
                where = f" con {self.inputs_at(c)}" if self.inputs else ""
                if not x:
                    raise ValidationError(f"Falta a dónde va {e}{where}.")
                if x not in names:
                    raise ValidationError(f"{e} va a «{x}»{where}, y ese estado no está en la tabla.")
            if self.outputs:
                for c, z in enumerate(outs):
                    if len(z) != len(self.outputs) or set(z) - {"0", "1"}:
                        raise ValidationError(f"La salida de {e}{f' con {self.inputs_at(c)}' if self.kind == 'mealy' and self.inputs else ''} tiene que ser {'un 0 o un 1' if len(self.outputs) == 1 else f'{len(self.outputs)} ceros y unos seguidos'}.")
        if self.start not in names:
            raise ValidationError(f"El estado inicial «{self.start}» no está en la tabla.")
        return read(self.text())

    def inputs_at(self, c: int) -> str:
        return ", ".join(f"{x} = {b}" for x, b in zip(self.inputs, format(c, f"0{len(self.inputs)}b"), strict=True)) if self.inputs else ""


def sheet(m: F.FSM) -> Sheet:
    return Sheet(m.tipo, list(m.entradas), list(m.salidas), m.inicial, [[e, [m.siguiente[(e, c)] for c in range(m.n_comb)], [m.salida[e]] if m.tipo == "moore" else [m.salida[(e, c)] for c in range(m.n_comb)]] for e in m.estados])


def read(text: str) -> F.FSM:
    m = FT.desde_texto(text)
    if len(m.entradas) > MAX_INPUTS:
        raise ValidationError(f"Aquí caben {MAX_INPUTS} entradas.")
    if len(m.estados) > MAX_STATES:
        raise ValidationError(f"Aquí caben {MAX_STATES} estados.")
    return m


# -- otros enunciados -------------------------------------------------------------------------
def detector(pattern: str, overlap: bool, kind: str) -> F.FSM:
    return PL.detector_secuencia(re.sub(r"[\s,]", "", pattern), overlap, kind)


def sequence(text: str) -> list[str]:
    """«0 1 3 2», «0..9» o códigos «00 01 11 10» → códigos del mismo largo."""
    words = [w for w in re.split(r"[\s,;→>-]+", text.strip()) if w]
    if not words:
        raise ValidationError("Escribe por dónde pasa el contador: 0 1 2 3, o 0..9.")
    if len(words) > 1 and all(re.fullmatch(r"[01]{2,}", w) for w in words) and len({len(w) for w in words}) == 1:
        codes = words
    else:
        nums: list[int] = []
        for w in words:
            span = re.fullmatch(r"(\d{1,3})(?:\.\.+(\d{1,3}))?", w)
            if span is None:
                raise ValidationError(f"«{w[:12]}» no es un número. Escribe 0 1 2 3, o 0..9.")
            a, b = int(span[1]), int(span[2] if span[2] is not None else span[1])
            nums += range(a, b + 1) if a <= b else range(a, b - 1, -1)
        if len(nums) > MAX_STATES or max(nums) >= MAX_STATES:
            raise ValidationError(f"Aquí se cuenta como mucho hasta {MAX_STATES - 1}.")
        wide = max(1, max(nums).bit_length())
        codes = [format(n, f"0{wide}b") for n in nums]
    if len(set(codes)) != len(codes):
        twice = next(c for c in codes if codes.count(c) > 1)
        raise ValidationError(f"El {int(twice, 2)} sale dos veces: con esos biestables no se distinguiría una de otra.")
    if len(codes) < 2:
        raise ValidationError("Hacen falta al menos dos valores.")
    return codes


def counter(text: str, direction: str = "", enable: str = "") -> F.FSM:
    """Contador que pasa por esos valores. ``direction``: entrada que con 1 cuenta hacia delante; ``enable``: con 0 se para."""
    codes = sequence(text)
    names = [x for x in (direction, enable) if x]
    n, nexts = len(codes), {}
    for i, c in enumerate(codes):
        row = []
        for comb in range(1 << len(names)):
            v = dict(zip(names, map(int, format(comb, f"0{len(names)}b")), strict=True)) if names else {}
            row.append(c if enable and not v[enable] else codes[(i + (1 if not direction or v[direction] else -1)) % n])
        nexts[c] = row
    wide = len(codes[0])
    return F.desde_tabla("moore", names, [f"Q{wide - 1 - k}" for k in range(wide)], codes, codes[0], nexts, {c: c for c in codes})


@dataclass(frozen=True)
class Given:
    """Un circuito dado por sus ecuaciones."""

    circuit: C.CircuitoSecuencial
    machine: F.FSM
    bits: tuple[str, ...]
    next: tuple[tuple[str, str], ...]                       # (Q⁺, ecuación de estado siguiente)
    note: str = ""


def equations(text: str, inputs: Sequence[str] | None = None, outputs: Sequence[str] = ()) -> Given:
    """«D1 = X·Q0», «J0 = 1»…, y las salidas. Las letras que no son biestables son entradas."""
    wrote: dict[str, object] = {}
    start = ""
    for k, line in enumerate(text.splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        if found := re.fullmatch(r"inicial\s*[:=]\s*([01 ]+)", line, re.I):
            start = found[1].replace(" ", "")
            continue
        name, eq, body = line.partition("=")
        name = name.strip()
        if not eq or not body.strip():
            raise ValidationError(f"Línea {k}: escribe una ecuación, como D0 = X·Q0'.")
        if found := re.fullmatch(r"(\w+?)\s*(?:\+|⁺|\(t\s*\+\s*1\))", name):
            q = found[1]
            name = "D" + (q[1:] if re.fullmatch(r"Q\w+", q) else "_" + q)
        if not re.fullmatch(r"[A-Za-z]\w*", name):
            raise ValidationError(f"Línea {k}: «{name[:12]}» no vale como nombre.")
        if name in wrote:
            raise ValidationError(f"Línea {k}: {name} ya tiene ecuación.")
        try:
            wrote[name] = parse_expr(body.strip())
        except (AcademicCoreError, ValueError) as exc:
            raise ValidationError(f"Línea {k}: {failure(exc)}") from None
    pins: dict[str, dict[str, object]] = {}
    for name, e in wrote.items():
        if found := _PIN.fullmatch(name):
            pins.setdefault(found[2], {})[found[1]] = (name, e)
    flips: list[tuple[str, str, dict]] = []
    for end, has in pins.items():
        kind = next((t for t in FLIPS if set(B.PINES[t]) <= set(has)), None)
        if kind is None:
            lone = next(iter(has))
            pair = {"J": "K", "K": "J"}.get(lone)
            if pair:
                raise ValidationError(f"Está {lone}{end}, pero falta {pair}{end}.")
            continue
        flips.append((f"Q{end}" if end.isdigit() else end, kind, {p: has[p][1] for p in B.PINES[kind]}))
        for p in B.PINES[kind]:
            wrote.pop(has[p][0])
    if not flips:
        raise ValidationError("No hay ningún biestable. Escribe la ecuación de su entrada: D0 = …, T0 = …, o J0 = … y K0 = ….")
    if all(q.startswith("Q") and q[1:].isdigit() for q, *_x in flips):
        flips.sort(key=lambda x: -int(x[0][1:]))
    bits = [q for q, *_x in flips]
    for z in outputs:
        if z not in wrote and z in bits:
            wrote[z] = Var(z)
    used = {v for _q, _t, p in flips for e in p.values() for v in variables(e)} | {v for e in wrote.values() for v in variables(e)}
    for v in sorted(used - set(bits)):
        if re.fullmatch(r"Q\d+", v):
            raise ValidationError(f"Se usa {v}, pero falta la ecuación de su biestable.")
        if v in wrote:
            raise ValidationError(f"{v} es una salida y no puede entrar en otra ecuación: escribe lo que vale.")
    ins = tuple(inputs) if inputs is not None else tuple(sorted(used - set(bits)))
    if inputs is not None and (odd := sorted(used - set(bits) - set(ins))):
        raise ValidationError(f"{', '.join(odd)} no {'es una entrada' if len(odd) == 1 else 'son entradas'} de este problema.")
    if len(ins) > MAX_INPUTS or len(bits) > 5:
        raise ValidationError(f"Aquí caben {MAX_INPUTS} entradas y 5 biestables.")
    start = start or "0" * len(bits)
    if len(start) != len(bits):
        raise ValidationError(f"El estado inicial lleva {len(bits)} cifras, una por biestable: {' '.join(bits)}.")
    c = C.crear(ins, [(q, t, p, int(start[i])) for i, (q, t, p) in enumerate(flips)], wrote)
    note = ""
    try:
        m = C.analizar(c)
    except AcademicCoreError:
        m = C.analizar(c, solo_alcanzables=True)            # con S = R = 1 en un estado al que se llega, el error sigue
        note = "Hay estados en los que un SR recibe S = R = 1. No se llega a ellos y no salen en la tabla."
    return Given(c, m, tuple(bits), tuple((f"{q}⁺", _next(q, t, p)) for q, t, p in flips), note)


def _next(q: str, kind: str, p: dict) -> str:
    """La ecuación característica con lo que llega a cada entrada, ya simplificada."""
    e = {"D": lambda: p["D"], "T": lambda: Xor(p["T"], Var(q)), "JK": lambda: Or(And(p["J"], Not(Var(q))), And(Not(p["K"]), Var(q))), "SR": lambda: Or(p["S"], And(Not(p["R"]), Var(q)))}[kind]()
    names = sorted(variables(e), key=lambda v: (not v.startswith("Q"), v))
    if not names:
        return str(evaluate(e, {}))
    ones = [k for k in range(1 << len(names)) if evaluate(e, {v: k >> (len(names) - 1 - i) & 1 for i, v in enumerate(names)})]
    return to_text(quine_mccluskey(len(names), ones, [], nombres=names).minima.expr)


# -- lo que sale ------------------------------------------------------------------------------
@dataclass(frozen=True)
class Study:
    machine: F.FSM                                          # la del enunciado
    small: F.Minimizacion
    used: F.FSM                                             # la que se monta: reducida o no
    synth: S.SintesisFSM | None
    refused: str                                            # por qué no hay circuito
    checked: bool
    lost: tuple                                             # códigos sin estado y a dónde van
    unreachable: tuple[str, ...]
    rivals: tuple[tuple[str, str, int, int, int], ...]      # (código, biestable, biestables, letras, términos)


def own_codes(m: F.FSM) -> bool:
    return len({len(e) for e in m.estados}) == 1 and all(set(e) <= {"0", "1"} for e in m.estados)


def study(m: F.FSM, reduce: bool, code: str, flip: str, unused: str, bits: tuple[str, ...] = ()) -> Study:
    small = F.minimizar(m)
    used = small.reducida if reduce else m
    reach = F.alcanzables(m)
    synth, refused, checked, lost = None, "", False, ()
    try:
        synth = _synth(used, code, flip, unused, bits)
        checked = S.verificar(synth)
        checked = checked.ok and checked.equivalente
        lost = tuple(S.recuperacion(synth))
    except AcademicCoreError as exc:
        refused = failure(exc)
    return Study(m, small, used, synth, refused, checked, lost, tuple(e for e in m.estados if e not in reach), _rivals(used, unused) if synth else ())


def _synth(m: F.FSM, code: str, flip: str, unused: str, bits: tuple[str, ...] = ()) -> S.SintesisFSM:
    how = {e: e for e in m.estados} if code == "own" and own_codes(m) else "binario" if code == "own" else code
    wide = len(next(iter(S.codificar(m.estados, how).values())))
    return S.sintetizar(m, how, flip, unused, bits if len(bits) == wide else None)


def cost(s: S.SintesisFSM) -> tuple[int, int]:
    """Letras y términos de todas las ecuaciones; una salida que es un biestable no cuesta."""
    many = [r.minima.coste for f, r in s.minimos.items() if f not in s.bits]
    return sum(c.literales for c in many), sum(c.terminos for c in many)


def _rivals(m: F.FSM, unused: str) -> tuple:
    out = []
    for code, _t in CODES:
        if code == "own" and not own_codes(m) or code == "one-hot" and len(m.estados) + len(m.entradas) > RIVAL_VARS or len(m.entradas) + _bits(m) > RIVAL_VARS:
            continue
        for flip in FLIPS:
            try:
                s = _synth(m, code, flip, unused)
            except AcademicCoreError:
                continue
            out.append((code, flip, len(s.bits), *cost(s)))
    return tuple(sorted(out, key=lambda r: (r[3], r[4], r[2])))


def _bits(m: F.FSM) -> int:
    return max(1, (len(m.estados) - 1).bit_length())


def splits(m: F.FSM, small: F.Minimizacion) -> list[dict]:
    """Cada vuelta de la partición, y por qué se separa cada estado que se separa."""
    out = [{"name": "P0", "groups": groups(small.particiones[0]), "why": ["Se juntan los que dan la misma salida."]}]
    for k in range(1, len(small.particiones)):
        before, now = small.particiones[k - 1], small.particiones[k]
        home = {e: i for i, b in enumerate(before) for e in b}
        why = []
        for block in before:
            parts = [b for b in now if b[0] in block]
            for part in parts[1:]:
                a, b = parts[0][0], part[0]
                c = next(c for c in range(m.n_comb) if home[m.siguiente[(a, c)]] != home[m.siguiente[(b, c)]])
                where = f"con {' '.join(m.entradas)} = {m.texto_comb(c)} " if m.entradas else ""
                why.append(f"{' y '.join(part)} se {'separan' if len(part) > 1 else 'separa'} de {a}: {where}van a {m.siguiente[(b, c)]} y a {m.siguiente[(a, c)]}, que ya estaban en grupos distintos.")
        out.append({"name": f"P{k}", "groups": groups(now), "why": why})
    return out


def groups(blocks) -> str:
    return "  ".join("{" + ", ".join(b) + "}" for b in blocks)


def explain(s: S.SintesisFSM, row: int) -> list[str]:
    """Una fila de la tabla de transiciones: qué hace falta en cada biestable."""
    if not 0 <= row < len(s.filas):
        return []
    r = s.filas[row]
    out = []
    for i, q in enumerate(s.bits):
        a, b = r.codigo[i], r.siguiente[i]
        need = B.excitacion(s.biestable, int(a), int(b))
        end = q[1:] if q.startswith("Q") else "_" + q
        text = " y ".join(f"{p}{end} = {'da igual' if v is None else v}".replace("= da igual", "da igual") for p, v in need.items())
        out.append(f"{q} {'se queda en ' + a if a == b else f'pasa de {a} a {b}'}: {text}.")
    return out


def as_table(s: S.SintesisFSM, name: str) -> str:
    """Una de las ecuaciones, como la escribe «Tabla de verdad → circuito»."""
    ones, free = sorted(s.unos[name]), sorted(s.indiferentes[name])
    return f"{name}({','.join(s.variables[name])}) = Σm({','.join(map(str, ones))})" + (f" + d({','.join(map(str, free))})" if free else "")


def said(e) -> str:
    return S.ecuacion_texto(e)


def from_design(design) -> tuple[F.FSM, tuple[str, ...]]:
    """Lo que hace un circuito dibujado, y los nombres de sus biestables."""
    if len(design.elements) > 200:
        raise ValidationError("Ese dibujo es demasiado grande para sacarle los estados.")
    flips = sorted(k for k, e in design.elements.items() if e["type"] in ("DFF", "TFF", "JKFF", "SRFF"))
    clocks = {design.source_of(f, pines_biestable(design.elements[f]).index("CLK")) for f in flips}
    if not flips:
        raise ValidationError("El logigrama no tiene biestables. Dibuja uno, o ábrelo desde aquí con «Abrir en el logigrama».")
    if len(clocks) != 1 or None in clocks:
        raise ValidationError("Todos los biestables del logigrama tienen que ir con el mismo reloj.")
    m = fsm_de_esquema(design, clocks.pop())
    if len(m.entradas) > MAX_INPUTS or len(m.estados) > MAX_STATES:
        raise ValidationError(f"Aquí caben {MAX_INPUTS} entradas y {MAX_STATES} estados.")
    names = [z.removeprefix("out_") for z in m.salidas]
    if len(set(names)) == len(names):
        m.salidas = tuple(names)
    return m, tuple(flips) if all(VAR_RE.match(f) for f in flips) else ()


def draw(s: S.SintesisFSM):
    return circuito_dibujado(s)


# -- el diagrama ------------------------------------------------------------------------------
def picture(m: F.FSM, moved: dict[str, tuple[float, float]] | None = None) -> dict:
    """Estados en círculo (o donde se hayan dejado) y flechas con sus etiquetas. Las posiciones van de 0 a 1."""
    n, moved = len(m.estados), moved or {}
    nodes = []
    for i, e in enumerate(m.estados):
        a = math.pi + 2 * math.pi * i / n
        x, y = moved.get(e, (0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
        nodes.append({"name": e, "x": x, "y": y, "out": m.salida[e] if m.tipo == "moore" else "", "start": e == m.inicial})
    arrows = []
    for e in m.estados:
        goes: dict[tuple, set[int]] = {}
        for c in range(m.n_comb):
            goes.setdefault((m.siguiente[(e, c)], m.salida[(e, c)] if m.tipo == "mealy" else ""), set()).add(c)
        merged: dict[str, list[str]] = {}
        for (to, z), combs in goes.items():
            for cube in _cubos(combs, len(m.entradas)):
                merged.setdefault(to, []).append(f"{cube or '—'}/{z}" if m.tipo == "mealy" and m.salidas else cube)
        arrows += [{"from": e, "to": to, "labels": [x for x in labels if x]} for to, labels in merged.items()]
    return {"nodes": nodes, "arrows": arrows}


# -- simular ----------------------------------------------------------------------------------
def steps(m: F.FSM, text: str) -> list[int]:
    words = [w for w in re.split(r"[\s,]+", text.strip()) if w]
    if not m.entradas:
        k = int(words[0]) if words and words[0].isdigit() else 0
        if not 1 <= k <= MAX_STEPS:
            raise ValidationError(f"Escribe cuántos ciclos, de 1 a {MAX_STEPS}.")
        return [0] * k
    n = len(m.entradas)
    packed = "".join(words)
    if n == 1:
        words = list(packed)
    elif any(len(w) != n for w in words):
        raise ValidationError(f"Cada ciclo lleva {n} cifras, una por entrada ({' '.join(m.entradas)}): {'0' * n} {'0' * (n - 1)}1…")
    if not words or set(packed) - {"0", "1"}:
        raise ValidationError("La secuencia va con ceros y unos.")
    if len(words) > MAX_STEPS:
        raise ValidationError(f"Aquí caben {MAX_STEPS} ciclos.")
    return [int(w, 2) for w in words]


def tour(m: F.FSM) -> list[int]:
    """Entradas que pasan por todas las flechas a las que se llega, yendo cada vez a la más cercana."""
    left = {(e, c) for e in F.alcanzables(m) for c in range(m.n_comb)}
    at, out = m.inicial, []
    while left and len(out) < MAX_STEPS:
        queue, came = deque([(at, [])]), {at}
        best = None
        while queue and best is None:
            e, path = queue.popleft()
            for c in range(m.n_comb):
                if (e, c) in left:
                    best = [*path, c]
                    break
                to = m.siguiente[(e, c)]
                if to not in came:
                    came.add(to)
                    queue.append((to, [*path, c]))
        if best is None:                                    # lo que falta ya no se alcanza desde aquí
            break
        for c in best:
            left.discard((at, c))
            at = m.siguiente[(at, c)]
            out.append(c)
    return out[:MAX_STEPS]


def written(m: F.FSM, seq: list[int]) -> str:
    if not m.entradas:
        return str(len(seq))
    return ("" if len(m.entradas) == 1 else " ").join(m.texto_comb(c) for c in seq)


def waves(m: F.FSM, seq: list[int], codes: dict[str, str] | None = None, bits: Sequence[str] = ()) -> dict:
    """Un ciclo por entrada; el estado cambia con el flanco de subida del final de cada ciclo."""
    path, end = F.simular(m, seq)
    n = len(path)

    def runs(values: list[str]) -> list[list]:
        out: list[list] = []
        for k, v in enumerate(values):
            if out and out[-1][2] == v:
                out[-1][1] = k + 1
            else:
                out.append([k, k + 1, v])
        return out

    rows = [{"name": "CLK", "tone": "dim", "bus": False, "runs": [x for k in range(n) for x in ([k, k + 0.5, "1"], [k + 0.5, k + 1, "0"])]}]
    rows += [{"name": x, "tone": "input", "bus": False, "runs": runs([m.texto_comb(p.entrada)[i] for p in path])} for i, x in enumerate(m.entradas)]
    rows.append({"name": "Estado", "tone": "output", "bus": True, "runs": runs([p.estado for p in path])})
    if codes:
        rows += [{"name": q, "tone": "output", "bus": False, "runs": runs([codes[p.estado][i] for p in path])} for i, q in enumerate(bits) if q not in m.salidas]
    rows += [{"name": z, "tone": "output", "bus": False, "runs": runs([p.salida[i] for p in path])} for i, z in enumerate(m.salidas)]
    every = max(1, n // 16)
    return {"rows": rows, "start": 0, "end": n, "step": 1, "total": n, "lines": list(range(n + 1)), "ticks": [[k + 0.5, str(k + 1)] for k in range(0, n, every)], "marks": [], "last": end,
            "path": [{"at": p.estado, "in": m.texto_comb(p.entrada), "out": p.salida, "to": p.siguiente} for p in path]}


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("detector", "Detector de secuencia"), ("counter", "Contador"), ("reduce", "Quitar estados"), ("analyse", "Analizar un circuito"), ("asm", "Leer una carta ASM"), ("chart", "Escribir una carta ASM"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    machine: F.FSM
    given: str = ""                                         # lo que se da escrito


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"{kind}/{seed}")
    if kind == "detector":
        n = r.choice((3, 3, 4))
        p = "".join(r.choice("01") for _ in range(n))
        over, form = r.random() < 0.6, r.choice(("moore", "mealy"))
        return Task(kind, f"Diseña un detector de la secuencia {p}, de tipo {form.capitalize()} y {'con' if over else 'sin'} solapamiento. La entrada es X. La salida Y vale 1 {'en el estado al que se llega con' if form == 'moore' else 'mientras llega'} el último bit.", PL.detector_secuencia(p, over, form))
    if kind == "counter":
        n = r.randint(4, 6)
        seq = [0, *r.sample(range(1, 8), n - 1)]
        if max(seq) < 4:
            seq[-1] = 4 + seq[-1]
        m = counter(" ".join(map(str, seq)))
        return Task(kind, f"Diseña un contador síncrono que haga {' → '.join(map(str, seq))} y vuelva a empezar. Las salidas son Q2 Q1 Q0 y arranca en 000.", m)
    if kind in ("asm", "chart"):
        m = ASM.drill(r)
        if kind == "asm":
            return Task(kind, "Escribe la tabla de estados de esta carta ASM. Empieza en S0.", m)
        return Task(kind, "Escribe la carta ASM de esta máquina de estados.", m, _rows(m))
    if kind == "reduce":
        while True:
            m = _padded(r)
            if len(F.minimizar(m).reducida.estados) < len(m.estados) == len(F.alcanzables(m)):
                return Task(kind, "Encuentra los estados que sobran y escribe la tabla con los que quedan.", m, _rows(m))
    while True:
        text = _circuit(r)
        m = equations(text).machine
        if 3 <= len(F.alcanzables(m)) and len(F.minimizar(m).reducida.estados) > 2:
            return Task(kind, "Escribe la tabla de estados de este circuito. Los estados se llaman por lo que valen Q1 Q0 y arranca en 00.", m, text)


def _rows(m: F.FSM) -> str:
    return FT.a_texto(m).strip()


def _padded(r: random.Random) -> F.FSM:
    """Una máquina pequeña con algún estado repetido y los nombres barajados."""
    n, extra = r.choice((3, 4)), r.choice((1, 2))
    base = [[r.randrange(n), r.randrange(n)] for _ in range(n)]
    outs = [r.choice("01") for _ in range(n)]
    twin = [*range(n), *(r.randrange(n) for _ in range(extra))]
    same = {k: [i for i, t in enumerate(twin) if t == k] for k in range(n)}
    order = list(range(1, n + extra))
    r.shuffle(order)
    name = {old: "ABCDEF"[new] for new, old in enumerate([0, *order])}
    nexts = {name[i]: [name[r.choice(same[x])] for x in base[twin[i]]] for i in range(n + extra)}
    names = sorted(nexts)
    return F.desde_tabla("moore", ["X"], ["Z"], names, "A", nexts, {name[i]: outs[twin[i]] for i in range(n + extra)})


def _circuit(r: random.Random) -> str:
    kind = r.choice(("D", "T", "JK"))
    word = lambda: r.choice(("X", "X'", "Q1", "Q1'", "Q0", "Q0'", "X·Q0", "X·Q1'", "X'·Q0", "X ⊕ Q0", "X + Q1", "X'·Q1"))  # noqa: E731
    pins = ("J", "K") if kind == "JK" else (kind,)
    lines = [f"{p}{k} = {word()}" for k in (1, 0) for p in pins]
    return "\n".join([*lines, "Z = " + r.choice(("Q1·Q0", "Q1", "Q1 ⊕ Q0", "X·Q1", "X'·Q0"))])


def _aligned(a: F.FSM, m: F.FSM) -> F.FSM:
    """``a`` con las entradas y salidas en el orden de ``m``."""
    for mine, want, what in ((a.entradas, m.entradas, "Las entradas"), (a.salidas, m.salidas, "Las salidas")):
        if sorted(mine) != sorted(want):
            raise ValidationError(f"{what} tienen que ser {' '.join(want) or 'ninguna'}, y las tuyas son {' '.join(mine) or 'ninguna'}.")
    n = len(m.entradas)

    def comb(c: int) -> int:
        v = dict(zip(m.entradas, format(c, f"0{n}b"), strict=True)) if n else {}
        return int("".join(v[x] for x in a.entradas) or "0", 2)

    order = [a.salidas.index(z) for z in m.salidas]
    z_of = lambda z: "".join(z[k] for k in order)  # noqa: E731
    nexts = {e: [a.siguiente[(e, comb(c))] for c in range(a.n_comb)] for e in a.estados}
    outs = {e: z_of(a.salida[e]) for e in a.estados} if a.tipo == "moore" else {e: [z_of(a.salida[(e, comb(c))]) for c in range(a.n_comb)] for e in a.estados}
    return F.desde_tabla(a.tipo, m.entradas, m.salidas, a.estados, a.inicial, nexts, outs)


def judge(text: str, m: F.FSM, smallest: bool = False) -> dict:
    """Lo hecho a mano (tabla o ecuaciones) contra la máquina: hace lo mismo, o la secuencia más corta en que no."""
    if not text.strip():
        raise ValidationError("Escribe tu tabla o tus ecuaciones.")
    chart = ASM.looks(text)
    drawn = "|" not in text and not chart
    mine = _aligned(ASM.read(_with_names(text, m)) if chart else equations(text, m.entradas, m.salidas).machine if drawn else read(_headed(text, m)), m)
    if mine.tipo != m.tipo and not drawn and not chart:
        raise ValidationError(f"La tuya es de tipo {mine.tipo.capitalize()} y se pide {m.tipo.capitalize()}.")
    a, b = (_mealy(mine), _mealy(m)) if mine.tipo != m.tipo else (mine, m)
    seq = F.distinguir(a, b)
    if seq is None:
        need = len(F.minimizar(m).reducida.estados)
        if smallest and len(mine.estados) > need:
            return {"good": False, "said": f"Hace lo mismo, pero aún sobran estados: tienes {len(mine.estados)} y bastan {need}.", "path": []}
        more = "" if drawn or len(mine.estados) <= need else f" Tienes {len(mine.estados)} estados y bastan {need}."
        return {"good": True, "said": "Hace lo mismo con cualquier entrada." + more, "path": []}
    if drawn:
        for e in a.estados:
            if e != a.inicial and F.distinguir(a, b, e, None) is None:
                return {"good": False, "said": f"Funciona si arranca en {e}, no en {a.inicial}. Añade una línea «inicial: {e}».", "path": []}
    pa, ea = F.simular(a, seq)
    pb, eb = F.simular(b, seq)
    path = [[str(k + 1), b.texto_comb(x.entrada), x.estado, x.salida, y.estado, y.salida] for k, (x, y) in enumerate(zip(pa, pb, strict=True))]
    if a.tipo == "moore":
        path.append(["fin", "", ea, a.salida[ea], eb, b.salida[eb]])
    after = f"con {' '.join(m.entradas)} = {', '.join(b.texto_comb(c) for c in seq)}" if m.entradas and seq else f"tras {len(seq)} {'ciclo' if len(seq) == 1 else 'ciclos'}" if seq else "nada más arrancar"
    return {"good": False, "said": f"No hace lo mismo: {after}, la tuya da {path[-1][3]} y tiene que dar {path[-1][5]}.", "path": path}


def _with_names(text: str, m: F.FSM) -> str:
    """Una carta escrita a mano puede no nombrar una entrada que da igual: se toman las del enunciado."""
    have = {x.split(":")[0].strip().lower() for x in text.splitlines() if ":" in x}
    return "\n".join([*(f"{k}: {' '.join(v) or '-'}" for k, v in (("entradas", m.entradas), ("salidas", m.salidas)) if k not in have), text])


def _headed(text: str, m: F.FSM) -> str:
    """Las cabeceras que falten se toman del enunciado; el estado inicial, de la primera fila."""
    lines = [x for x in text.splitlines() if x.strip()]
    have = {x.split(":")[0].strip().lower() for x in lines if "|" not in x and ":" in x}
    row = next(x for x in lines if "|" in x).split("|")
    first, outs = row[0].strip(), len(row[-1].split())
    kind = m.tipo if m.n_comb == 1 else "mealy" if outs == m.n_comb else "moore"        # una salida por entrada, o una por estado
    heads = {"tipo": kind, "entradas": " ".join(m.entradas) or "-", "salidas": " ".join(m.salidas) or "-", "inicial": first}
    return "\n".join([*(f"{k}: {v}" for k, v in heads.items() if k not in have), *lines])


def _mealy(m: F.FSM) -> F.FSM:
    if m.tipo == "mealy":
        return m
    return F.desde_tabla("mealy", m.entradas, m.salidas, m.estados, m.inicial, {e: [m.siguiente[(e, c)] for c in range(m.n_comb)] for e in m.estados}, {e: [m.salida[e]] * m.n_comb for e in m.estados})


def solution(t: Task) -> str:
    small = F.minimizar(t.machine).reducida
    if t.kind == "counter":
        s = _synth(t.machine, "own", "D", "indiferente")
        return "\n".join(f"{f} = {S.ecuacion_texto(e)}" for f, e in s.ecuaciones.items() if f not in s.bits)
    if t.kind == "chart":
        return ASM.written(t.machine)
    return _rows(small if t.kind == "reduce" else t.machine)


__all__ = ["CODES", "EXAMPLES", "FLIPS", "Given", "MAX_INPUTS", "MAX_STATES", "MAX_STEPS", "Sheet", "Study", "TASKS", "Task", "as_table", "cost", "counter", "detector", "draw", "equations", "explain", "failure", "from_design", "judge", "own_codes", "picture", "read", "said", "sequence", "sheet", "solution", "splits", "steps", "study", "task", "tour", "waves", "written"]

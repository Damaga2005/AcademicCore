# SPDX-License-Identifier: MIT
"""De una tabla de verdad o una expresión a su función: qué es, Karnaugh, formas mínimas, pulsos falsos y otras realizaciones (UI-11).

Aquí solo se junta y se ordena: minimiza el motor (``domain.digital.boolean``). Lo que hace el alumno se corrige en ``logic_hand`` y
el circuito se dibuja en ``logic_rails``."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from itertools import combinations

from academic_core.application import digital_lab as lab
from academic_core.domain.digital.boolean import parse_function, to_text, truth_table
from academic_core.domain.digital.boolean.expr import variables
from academic_core.domain.digital.boolean.hazards import riesgos_estaticos
from academic_core.domain.digital.boolean.kmap import MAX_VARIABLES_K, MIN_VARIABLES_K, mapa
from academic_core.domain.digital.boolean.qm import MAX_SALIDAS, qm_multisalida, quine_mccluskey
from academic_core.errors import AcademicCoreError, ValidationError

MAX_VARS = 8                                                # con 8 son 256 filas; el motor admite más, la tabla ya no se lee
MAX_OUTS = 8
LETTERS = "ABCDEFGH"
FORMS = {"sop": "Suma de productos", "pos": "Producto de sumas"}
SHOWN = 12                                                  # soluciones empatadas que se ofrecen
_BARE = re.compile(r"\s*([^\W\d]\w*)\s*=(?!=)(.*)", re.S)
_HEAD = re.compile(r"\s*([^\W\d]\w*)\s*\(([^()=]*)\)\s*=(?!=)(.*)", re.S)
_LIST = re.compile(r"\s*(?:Σ|∑|Π|∏|sum|prod|pi|sigma|m\s*\(|M\s*\()", re.I)


@dataclass(frozen=True)
class Table:
    """``outs`` son las salidas: su nombre y un carácter («0», «1» o «X») por fila, la variable de más peso a la izquierda."""

    names: tuple[str, ...]
    outs: tuple[tuple[str, str], ...]
    texts: tuple[str, ...] = ()                             # la expresión de cada salida, si vino de una
    notes: tuple[str, ...] = ()

    def ones(self, i: int = 0, what: str = "1") -> list[int]:
        return [m for m, v in enumerate(self.outs[i][1]) if v == what]


def blank(n: int) -> Table:
    if not 1 <= n <= MAX_VARS:
        raise ValidationError(f"La tabla va de 1 a {MAX_VARS} entradas.")
    names = tuple(LETTERS[:n])
    return Table(names, (("F" if n < 6 else "Y", "0" * (1 << n)),))


def flip(t: Table, row: int, out: int = 0) -> Table:
    """0 → 1 → X → 0 en una fila de una salida."""
    name, values = t.outs[out]
    values = values[:row] + {"0": "1", "1": "X", "X": "0"}[values[row]] + values[row + 1:]
    texts = tuple("" if i == out else s for i, s in enumerate(t.texts or ("",) * len(t.outs)))
    return Table(t.names, tuple((name, values) if i == out else o for i, o in enumerate(t.outs)), texts)


def fill(t: Table, value: str, out: int = 0) -> Table:
    return Table(t.names, tuple((n, value * len(v)) if i == out else (n, v) for i, (n, v) in enumerate(t.outs)), tuple("" if i == out else s for i, s in enumerate(t.texts or ("",) * len(t.outs))))


def written(t: Table) -> str:
    """La tabla como texto que se puede volver a leer."""
    head = ",".join(t.names)
    return "\n".join(f"{name}({head}) = {canonical(t, i)[0]}" for i, (name, _v) in enumerate(t.outs))


def canonical(t: Table, i: int = 0) -> tuple[str, str]:
    """Σm y ΠM, con sus indiferentes."""
    ones, zeros, free = (", ".join(map(str, t.ones(i, c))) for c in "10X")
    return f"Σm({ones})" + (f" + d({free})" if free else ""), f"ΠM({zeros})" + (f" · D({free})" if free else "")


def read(text: str) -> Table:
    """Expresiones, ``F(A,B) = …``, ``Σm(…) + d(…)`` o una columna de ceros y unos. Varias salidas, en líneas o separadas por «;»."""
    lines = [s.strip() for s in re.split(r"[;\n]", text) if s.strip()]
    if not lines:
        raise ValidationError("Escribe una expresión, por ejemplo A·B + C'.")
    column = re.sub(r"[\s,]", "", text).upper().replace("-", "X")
    if len(column) >= 4 and re.fullmatch("[01X]+", column):
        n = len(column).bit_length() - 1
        if len(column) != 1 << n:
            raise ValidationError(f"Hay {len(column)} valores y una tabla necesita 4, 8, 16, 32… uno por fila.")
        t = blank(n) if n <= MAX_VARS else None
        if t is None:
            raise ValidationError(f"Son {n} entradas y la tabla llega a {MAX_VARS}.")
        return Table(t.names, ((t.outs[0][0], column),), ("",))
    if len(lines) > MAX_OUTS:
        raise ValidationError(f"Son {len(lines)} salidas y caben {MAX_OUTS}.")
    parts, names = [], None
    for line in lines:
        if m := _HEAD.fullmatch(line):
            mine = tuple(v.strip() for v in m[2].split(","))
            if names is not None and set(mine) != set(names):
                raise ValidationError("Todas las salidas tienen que usar las mismas entradas.")
            names = names or mine
            parts.append((m[1], m[3].strip(), line))
        elif m := _BARE.fullmatch(line):
            parts.append((m[1], m[2].strip(), None))
        else:
            parts.append(("", line, None))
    specs = [parse_function(whole or body) for _n, body, whole in parts]
    if names is None:
        used = {v for s in specs if s.expr is not None for v in variables(s.expr)}
        listed = max((len(s.variables) for s in specs if s.expr is None), default=0)
        if used and listed > len(used):
            raise ValidationError(f"La lista de filas necesita {listed} entradas y las expresiones usan {len(used)}. Escribe F(A,B,…) = delante.")
        names = tuple(sorted(used, key=lambda v: [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.findall(r"\d+|\D+", v)])) if used else tuple(LETTERS[:max(listed, 1)])
    if len(names) > MAX_VARS:
        raise ValidationError(f"Son {len(names)} entradas y la tabla llega a {MAX_VARS}.")
    outs, texts, taken = [], [], set(names)
    for (name, body, _whole), spec in zip(parts, specs, strict=True):
        if not name:
            name = next(c for c in ("F", "Y", "G", "Z", *(f"F{i}" for i in range(99))) if c not in taken)
        if name in taken:
            raise ValidationError(f"«{name}» ya es el nombre de otra señal. Ponle otro a la salida.")
        taken.add(name)
        if spec.expr is not None:
            tt = truth_table(spec.expr, names)
            ones, free = set(tt.minterms()), set()
        else:
            again = parse_function(f"F_({','.join(names)}) = {body}")
            ones, free = set(again.unos), set(again.indiferentes)
        outs.append((name, "".join("1" if m in ones else "X" if m in free else "0" for m in range(1 << len(names)))))
        texts.append(body if spec.expr is not None else "")
    return Table(names, tuple(outs), tuple(texts))


# -- qué función es
def _weight(m: int) -> int:
    return m.bit_count()


def known(names: tuple[str, ...], values: str) -> str:
    """El nombre de la función si es una de las que se estudian; los indiferentes valen para cualquiera."""
    n, top = len(names), (1 << len(names)) - 1

    def is_(f) -> bool:
        return all(v == "X" or int(v) == int(bool(f(m))) for m, v in enumerate(values))

    def bit(k: int, m: int) -> int:
        return m >> (n - 1 - k) & 1

    if is_(lambda m: 0):
        return "siempre 0"
    if is_(lambda m: 1):
        return "siempre 1"
    for k, x in enumerate(names):
        if is_(lambda m, k=k: bit(k, m)):
            return f"la entrada {x} tal cual"
        if is_(lambda m, k=k: not bit(k, m)):
            return f"la entrada {x} negada"
    if n < 2:
        return ""
    who = " y ".join([", ".join(names[:-1]), names[-1]])
    for f, text in ((lambda m: m == top, f"la AND de {who}"), (lambda m: m, f"la OR de {who}"), (lambda m: m != top, f"la NAND de {who}"), (lambda m: m == 0, f"la NOR de {who}"),
                    (lambda m: _weight(m) % 2, f"la XOR de {who}: vale 1 si hay un número impar de unos (paridad" + (", y también la suma de un sumador completo)" if n == 3 else ")")),
                    (lambda m: _weight(m) % 2 == 0, f"la XNOR de {who}: vale 1 si hay un número par de unos"),
                    (lambda m: m in (0, top), "la igualdad: vale 1 si todas las entradas son iguales"), (lambda m: m not in (0, top), "la desigualdad: vale 1 si no son todas iguales")):
        if is_(f):
            return text
    for k in range(2, n):
        if is_(lambda m, k=k: _weight(m) >= k):
            return "la mayoría" + (": vale 1 si hay más unos que ceros (el acarreo de un sumador completo)" if n == 3 else f": al menos {k} de {n} entradas a 1") if 2 * k == n + 1 else f"«al menos {k} de {n}»: hacen falta {k} unos o más"
        if is_(lambda m, k=k: _weight(m) == k):
            return f"«exactamente {k} de {n}»"
    if is_(lambda m: _weight(m) == 1):
        return "«una y solo una» entrada a 1"
    if n == 3:
        for s in range(3):
            a, b = (k for k in range(3) if k != s)
            for zero, one in ((a, b), (b, a)):
                if is_(lambda m, s=s, zero=zero, one=one: bit(one, m) if bit(s, m) else bit(zero, m)):
                    return f"un multiplexor 2 a 1: si {names[s]} = 0 sale {names[zero]}, si {names[s]} = 1 sale {names[one]}"
    if n == 6:
        for sel in combinations(range(6), 2):
            data = [k for k in range(6) if k not in sel]
            if is_(lambda m, sel=sel, data=data: bit(data[2 * bit(sel[0], m) + bit(sel[1], m)], m)):
                return f"un multiplexor 4 a 1 con selección {names[sel[0]]}, {names[sel[1]]}"
    if n in (4, 6, 8):
        h = n // 2
        a, b = "".join(names[:h]), "".join(names[h:])
        for f, text in ((lambda x, y: x > y, "mayor que"), (lambda x, y: x < y, "menor que"), (lambda x, y: x == y, "igual a"), (lambda x, y: x >= y, "mayor o igual que"), (lambda x, y: x <= y, "menor o igual que"), (lambda x, y: x != y, "distinto de")):
            if is_(lambda m, f=f: f(m >> h, m & (1 << h) - 1)):
                return f"un comparador de {h} bits: vale 1 si {a} es {text} {b}"
    return ""


def needed(names: tuple[str, ...], values: str) -> tuple[tuple[str, ...], str]:
    """La misma tabla sin las entradas que no hacen falta. Los indiferentes se van fijando a la vez que se quitan."""
    k = 0
    while k < len(names) and len(names) > 1:
        b = 1 << (len(names) - 1 - k)
        pairs = [(values[m], values[m | b]) for m in range(len(values)) if not m & b]
        if all(x == y or "X" in (x, y) for x, y in pairs):
            names, values = names[:k] + names[k + 1:], "".join(y if x == "X" else x for x, y in pairs)
        else:
            k += 1
    return names, values


# -- lo que se saca de una salida
@dataclass(frozen=True)
class Group:
    cells: tuple[int, ...]
    term: str
    literals: tuple[tuple[str, bool], ...]                  # (variable, negada)
    essential: bool
    why: str


@dataclass(frozen=True)
class Answer:
    text: str
    groups: tuple[Group, ...]
    literals: int


@dataclass(frozen=True)
class Glitch:
    """Un pulso falso: al cambiar ``name`` con las demás así, la salida puede parpadear."""

    name: str
    others: str
    rows: tuple[int, int]


@dataclass(frozen=True)
class Form:
    kind: str
    answers: tuple[Answer, ...]
    seal: str
    sure: bool
    many: bool                                              # hay más soluciones de las que se listan
    steps: str
    glitches: tuple[tuple[Glitch, ...], ...]                # por solución
    cures: tuple[tuple[Group, ...], ...]


@dataclass(frozen=True)
class Study:
    table: Table
    out: int
    known: str
    idle: tuple[str, ...]
    sigma: str
    pi: str
    constant: str                                           # «0», «1» o nada
    forms: dict = field(default_factory=dict)
    maps: dict = field(default_factory=dict)
    blocks: tuple[tuple[str, str, str], ...] = ()           # (id, nombre, texto)
    algebra: tuple[tuple[str, str, str], ...] = ()          # (ley, qué cambia, cómo queda)
    algebra_note: str = ""
    shared: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.table.outs[self.out][0]


def _group(names, cube, kind: str, essential: bool, free: set[int]) -> Group:
    cells = cube.minterminos()
    gone = cube.eliminadas(names)
    why = (f"{gone[0]} cambia dentro y desaparece" if len(gone) == 1 else f"{', '.join(gone[:-1])} y {gone[-1]} cambian dentro y desaparecen") if gone else "una celda sola: no se quita nada"
    if used := [c for c in cells if c in free]:
        why += f"; aprovecha {'el indiferente' if len(used) == 1 else 'los indiferentes'} {', '.join(map(str, used))}"
    return Group(cells, to_text(cube.expr(names, kind)), cube.literales_de(names, kind), essential, why)


def _form(names, ones, free, kind: str) -> Form:
    r = quine_mccluskey(len(names), ones, free, nombres=names, forma=kind)
    answers, glitches, cures = [], [], []
    dont = set(free)
    for s in r.soluciones[:SHOWN]:
        answers.append(Answer(s.texto(), tuple(_group(names, c, kind, c in r.esenciales, dont) for c in s.implicantes), s.coste.literales))
        if not s.implicantes or s.coste.literales == 0:
            glitches.append(())
            cures.append(())
            continue
        report = riesgos_estaticos(s.expr, names, kind)
        glitches.append(tuple(Glitch(g.variable, ", ".join(f"{v} = {b}" for v, b in g.contexto), tuple(g.celdas)) for g in report.riesgos))
        cures.append(tuple(_group(names, c, kind, False, dont) for c in report.anadidos) if report.verificado else ())
    return Form(kind, tuple(answers), str(r.sello), r.certificado, len(r.soluciones) > SHOWN or not r.todas_las_soluciones, str(r.explicacion()), tuple(glitches), tuple(cures))


def pieces(m, cells) -> list[dict]:
    """Los rectángulos con que se dibuja un grupo: uno por mapa, partido si da la vuelta. ``open`` son los lados por los que sigue."""
    out = []
    for s in range(m.submapas):
        spots = [m.posicion(c)[1:] for c in cells if m.posicion(c)[0] == s]
        if not spots:
            continue
        runs = []
        for size, used in ((m.filas, {r for r, _c in spots}), (m.columnas, {c for _r, c in spots})):
            if len(used) == size or 0 not in used or size - 1 not in used:
                runs.append([(min(used), len(used), False, False)])
            else:                                           # toca los dos bordes sin llenarlos: da la vuelta
                low = next(k for k in range(size) if k not in used)
                runs.append([(0, low, True, False), (low + size - len(used), len(used) - low, False, True)])
        out += [{"map": s, "row": r, "rows": h, "col": c, "cols": w, "up": up, "down": down, "left": left, "right": right} for r, h, up, down in runs[0] for c, w, left, right in runs[1]]
    return out


def chart(names, values: str) -> dict:
    """La rejilla del mapa de Karnaugh, o nada si no le toca (de 2 a 6 entradas)."""
    if not MIN_VARIABLES_K <= len(names) <= MAX_VARIABLES_K:
        return {}
    m = mapa(names, [i for i, v in enumerate(values) if v == "1"], [i for i, v in enumerate(values) if v == "X"])
    return {"rowVars": "".join(m.vars_fil), "colVars": "".join(m.vars_col), "rows": list(m.etiquetas_fil()), "cols": list(m.etiquetas_col()), "note": str(m.aviso) if m.aviso else "",
            "maps": [{"title": m.etiqueta_sub(s), "cells": [[m.indice(s, r, c) for c in range(m.columnas)] for r in range(m.filas)]} for s in range(m.submapas)]}


def outline(names, groups) -> list[list[dict]]:
    if not MIN_VARIABLES_K <= len(names) <= MAX_VARIABLES_K:
        return []
    m = mapa(names, ())
    out, depths = [], []
    for i, g in enumerate(groups):                          # los que se pisan se dibujan uno dentro de otro
        taken = {depths[k] for k in range(i) if set(groups[k].cells) & set(g.cells)}
        depths.append(next(d for d in range(len(groups) + 1) if d not in taken))
        out.append([p | {"depth": depths[-1]} for p in pieces(m, g.cells)])
    return out


BLOCKS = (("mux", "Multiplexor"), ("decodificador", "Decodificador"), ("rom", "Memoria"), ("multinivel", "Más niveles"))


def _shared(t: Table) -> dict:
    if not 2 <= len(t.outs) <= MAX_SALIDAS or len(t.names) > 6:
        return {}
    r = qm_multisalida(len(t.names), [(n, t.ones(i), t.ones(i, "X")) for i, (n, _v) in enumerate(t.outs)], nombres=t.names)
    return {"lines": [f"{n} = {to_text(e)}" for n, e in r.exprs], "shared": [to_text(c.expr(t.names)) for c in r.compartidos], "together": list(r.coste_compartido), "apart": list(r.coste_separado), "sure": r.certificado}


def study(t: Table, out: int = 0) -> Study:
    name, values = t.outs[out]
    names, ones, free = t.names, t.ones(out), t.ones(out, "X")
    sigma, pi = canonical(t, out)
    level = "0" if not ones else "1" if len(ones) + len(free) == len(values) else ""
    text = f"{name}({','.join(names)}) = {canonical(t, out)[0]}"
    blocks = []
    for kind, label in BLOCKS:
        if level or len(names) < 2 or kind == "rom" and len(names) > 5:
            continue
        try:
            blocks.append((kind, label, str(lab.realizacion(text, kind))))
        except AcademicCoreError:                           # con esta función no se puede así: no se ofrece
            continue
    steps, note = (), ""
    body = t.texts[out] if t.texts else ""
    if body and len(names) <= 5 and len(body) <= 200:
        try:
            found = lab.reducir(body)
            steps = tuple((p.ley, p.subtermino or "", p.despues) for p in found.pasos)
            note = str(found.avisos[0]) if found.avisos else ""
        except AcademicCoreError:
            pass
    left, short = needed(names, values)
    return Study(t, out, known(names, values) or known(left, short), tuple(v for v in names if v not in left) if not level else (), sigma, pi, level, {k: _form(names, ones, free, k) for k in FORMS}, chart(names, values), tuple(blocks), steps, note, _shared(t))


EXAMPLES = (("A ⊕ B ⊕ C", ""), ("A·B + A·C + B·C", ""), ("(A + B)·C'", ""), ("A·S' + B·S", ""), ("Σm(0,2,5,7,8,10,13,15)", ""), ("S = A ⊕ B ⊕ C; Cs = A·B + A·C + B·C", "sumador completo"),
            ("a(D,C,B,A) = Σm(0,2,3,5,6,7,8,9) + d(10,11,12,13,14,15)", "segmento «a» de un 7 segmentos"))

__all__ = ["BLOCKS", "EXAMPLES", "FORMS", "MAX_OUTS", "MAX_VARS", "Answer", "Form", "Glitch", "Group", "Study", "Table", "blank", "canonical", "chart", "fill", "flip", "known", "needed", "outline", "pieces", "read", "study", "written"]

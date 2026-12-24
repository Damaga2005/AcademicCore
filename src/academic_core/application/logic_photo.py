# SPDX-License-Identifier: MIT
"""Lógica digital desde una foto: qué se ha leído, qué queda tras corregirlo y a dónde se puede llevar.

La lectura es de ``digital_lectura_imagen`` (OpenCV y Tesseract, en este equipo). Lo leído es un borrador: ``understand`` parte siempre de lo
que ha dejado escrito quien lo revisa, no de lo que leyó el programa."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from academic_core.application import asked_function as A
from academic_core.application import digital_lectura_imagen as LI
from academic_core.application import digital_marca_imagen as M
from academic_core.application.digital_design import DigitalDesign
from academic_core.application.digital_intercambio import tabla_a_diseno
from academic_core.application.digital_lab import _funcion
from academic_core.application.logic_drawing import from_text
from academic_core.domain.digital.boolean import to_text
from academic_core.domain.digital.boolean.expr import And, Nand, Nor, Not, Or, Xnor, Xor, evaluate
from academic_core.domain.digital.boolean.truth import truth_table_from_indices
from academic_core.domain.digital.seq import fsm as F
from academic_core.domain.digital.seq import sintesis as S
from academic_core.errors import ValidationError

KINDS = (("esquema", "Circuito con puertas"), ("expresion", "Expresión"), ("tabla", "Tabla de verdad"), ("karnaugh", "Mapa de Karnaugh"), ("cronograma", "Cronograma"), ("diagrama_estados", "Diagrama de estados"))
HELP = {
    "esquema": "Un circuito impreso, con sus nombres. Puertas rectangulares o de las de siempre. A mano alzada falla a menudo.",
    "expresion": "Una sola línea, como F = AB + C. Las barras de negación se buscan en la imagen.",
    "tabla": "Con los nombres en la primera fila y ceros y unos debajo.",
    "karnaugh": "El mapa con sus códigos alrededor y sin los grupos dibujados encima.",
    "cronograma": "Una señal por fila, con su nombre a la izquierda.",
    "diagrama_estados": "Círculos con flechas y sus rótulos, de tipo Moore o Mealy.",
}
HOW = {
    "esquema": "Una puerta por línea: nombre = TIPO(entradas).",
    "expresion": "A' es A negada. · es Y; + es O.",
    "tabla": "Arriba, los nombres. X es una fila que da igual.",
    "karnaugh": "En la esquina, las letras de las columnas y luego las de las filas.",
    "cronograma": "Los nombres y una línea por instante.",
    "diagrama_estados": "Una fila por estado: estado | siguientes | salida.",
}
MAX_BYTES = LI.MAX_IMAGEN
_LONG = 6                                                   # entradas de una tabla que se enseña entera


@dataclass(frozen=True)
class Read:
    kind: str
    text: str = ""
    grid: tuple[tuple[str, ...], ...] = ()
    boxes: tuple = ()                                       # ``lectura.Elemento``, en píxeles de la imagen leída
    done: bool = True
    notes: tuple[tuple[str, str], ...] = ()                 # (tono, texto): bad, warn, info
    design: DigitalDesign | None = None                     # el circuito exacto, si la imagen la guardó este programa


@dataclass(frozen=True)
class Meaning:
    """Lo que queda escrito, entendido."""

    outs: tuple[tuple[str, str], ...] = ()                  # (salida, expresión)
    table: str = ""                                         # para «Tabla de verdad → circuito»
    heads: tuple[str, ...] = ()
    rows: tuple[tuple[str, ...], ...] = ()
    facts: tuple[tuple[str, str], ...] = ()
    states: str = ""                                        # ecuaciones, si tiene memoria
    draw: Callable[[], DigitalDesign] | None = None
    waves: str = ""                                         # CSV con tiempo
    sides: dict = field(default_factory=dict)               # lo que se compara con el enunciado


def missing() -> list[str]:
    return LI.falta()


def look(image: bytes, original: bytes, kind: str, cancel: LI.Cancelacion | None = None) -> Read:
    """Lo que hay en ``image``. ``original`` es el fichero tal como se abrió: si lo guardó este programa, lleva el circuito dentro."""
    if original and (kept := M.leer(original)) is not None:
        return Read("esquema", design=kept.diseno, notes=(("info", "Es un dibujo guardado con este programa: el circuito va dentro y sale exacto."),))
    r = LI.leer_imagen(image, kind, cancelacion=cancel)
    notes: list[tuple[str, str]] = []
    if kind == "esquema" and r.lectura.error is not None:   # quizá es una página entera
        page, zone = LI.leer_esquema_en_pagina(image, cancelacion=cancel)
        if zone is not None and page.lectura.error is None:
            r = page
            notes.append(("info", "Hay más cosas en la imagen: se ha leído solo el circuito."))
    lec = r.lectura
    doubts = getattr(lec, "dudosos", None) or getattr(lec, "dudosas", None) or ()
    if lec.error:
        notes.append(("bad", _said(lec.error)))
    notes += [("warn", _said(x)) for x in (*getattr(lec, "avisos", ()), *doubts)]
    notes += [("info", _said(x)) for x in getattr(lec, "cambios", ())]
    grid: tuple = ()
    if kind in ("tabla", "karnaugh"):
        cells = r.celdas if lec.tabla is None else LI.rejilla_karnaugh(lec) if kind == "karnaugh" else _rows_of(lec)
        wide = max((len(f) for f in cells), default=0)
        grid = tuple(tuple(list(f) + [""] * (wide - len(f))) for f in cells)
    text = "" if grid else lec.texto if kind == "expresion" else r.texto
    if kind == "diagrama_estados" and (fixed := _digits(str(text))) != str(text):
        text = fixed
        notes.append(("info", "En los nombres de los estados, la O y la l se han tomado por 0 y 1."))
    return Read(kind, str(text), grid, r.elementos, not lec.error, tuple(dict.fromkeys(notes)))


def _digits(text: str) -> str:
    """«SO» y «Sl» son S0 y S1, salvo que dos estados acaben llamándose igual."""
    names = {n for n in re.findall(r"^(\S+) \|", text, re.M)}
    new = {n: n[0] + n[1:].translate(str.maketrans("OolI", "0011")) for n in names if re.fullmatch(r"[A-Za-z][0-9OolI]+", n)}
    if len(new) != len(names) or len(set(new.values())) != len(new):
        return text
    return re.sub(r"[^\s|]+", lambda m: new.get(m[0], m[0]), text)


def _rows_of(lec) -> list[list[str]]:
    """La tabla en el orden en que estaba en la imagen."""
    t = lec.tabla
    n = len(t.variables)
    return [[*t.variables, *t.outputs], *([*format(i, f"0{n}b"), *("X" if i in t.dont_cares(s) else str(t.value(i, s)) for s in t.outputs)] for i in lec.orden or range(1 << n))]


def _plain(e) -> str:
    """Con los signos de siempre: (A·B)' y no NAND(A, B)."""
    def turn(x):
        if isinstance(x, Not):
            return Not(turn(x.arg))
        if not hasattr(x, "args"):
            return x
        args = [turn(a) for a in x.args]
        for kind, inner in ((Nand, And), (Nor, Or), (Xnor, Xor)):
            if type(x) is kind:
                return Not(inner(*args))
        return type(x)(*args)

    return to_text(turn(e))


def _said(text) -> str:
    said = str(text).strip()
    return said[:1].upper() + said[1:] + ("" if said.endswith((".", "»", "!", "?")) else ".") if said else ""


def failure(exc: Exception) -> str:
    said = str(getattr(exc, "message", None) or exc)
    code, colon, rest = said.partition(": ")
    return _said(rest if colon and code.replace("_", "").isalnum() and code.isupper() else said)


def understand(kind: str, text: str, grid=(), design: DigitalDesign | None = None) -> Meaning:
    """Lo escrito tras revisarlo. Si no se entiende, un error que lo explica."""
    if design is not None:
        return _of_design(design)
    try:
        return {"esquema": _circuit, "expresion": _expression, "cronograma": _waves, "diagrama_estados": _states}[kind](text) if kind not in ("tabla", "karnaugh") else _table(kind, grid)
    except ValueError as exc:                               # los avisos del lector de imágenes
        raise ValidationError(failure(exc)) from None
    except ValidationError as exc:
        raise ValidationError(failure(exc)) from None


def _of_design(d: DigitalDesign) -> Meaning:
    outs: tuple = ()
    text = ""
    try:
        t = d.tabla_de_verdad()
        outs, text = _outs_of(t), _lines(t)
    except (ValidationError, ValueError):
        pass
    return Meaning(outs, text, facts=(("Piezas", str(len(d.elements))), ("Cables", str(len(d.wires)))), draw=lambda: d)


def _outs_of(t) -> tuple[tuple[str, str], ...]:
    return tuple((s, LI.texto_karnaugh(t, s).split(" = ", 1)[1]) for s in t.outputs)


def _lines(t) -> str:
    return "\n".join(LI.texto_karnaugh(t, s) for s in t.outputs)


def _table(kind: str, grid) -> Meaning:
    cells = [[c.strip() for c in row] for row in grid]
    cells = [row for row in cells if any(row)]
    if kind == "tabla":
        keep = [k for k in range(max((len(r) for r in cells), default=0)) if any(r[k] not in ("", "|") for r in cells)]
        cells = [[r[k] for k in keep] for r in cells]
    t = LI.confirmar_karnaugh(cells) if kind == "karnaugh" else LI.confirmar_tabla(cells)
    return Meaning(_outs_of(t), _lines(t), draw=lambda: tabla_a_diseno(t).diseno, sides={s: (t, s) for s in t.outputs})


def _truth(outs: list, names: tuple[str, ...], letter: dict | None = None) -> tuple[tuple[str, ...], tuple[tuple[str, ...], ...]]:
    if not 1 <= len(names) <= _LONG:
        return (), ()
    letter = letter or {}
    rows = []
    for m in range(1 << len(names)):
        v = {x: m >> (len(names) - 1 - i) & 1 for i, x in enumerate(names)}
        rows.append((*(str(b) for b in v.values()), *(str(int(evaluate(e, {letter.get(x, x): b for x, b in v.items()}))) for _n, e in outs)))
    return (*names, *(n for n, _e in outs)), tuple(rows)


def _expression(text: str) -> Meaning:
    e = LI.confirmar_expresion(text)
    name = e.nombre or "F"
    names = tuple(sorted(LI.variables(e.expr)))
    if name in names:
        name = next(c for c in "FYGZ" if c not in names)
    whole = e.texto if "Σ" in e.texto or "Π" in e.texto or "∑" in e.texto or "∏" in e.texto else f"{name} = {e.texto}"
    heads, rows = _truth([(name, e.expr)], names) if whole.startswith(f"{name} = ") else ((), ())
    return Meaning(((name, _plain(e.expr)),), whole, heads, rows, draw=lambda: from_text(f"{name} = {_plain(e.expr)}"), sides={name: (e.expr, None)})


def _circuit(text: str) -> Meaning:
    lec = LI.confirmar_esquema(text)
    letter = {a.campos["t"]: a.campos["v"] for a in lec.avisos if getattr(a, "clave", "") == "dd.esquema.variable_renombrada"}     # «CLK» no cabe en una fórmula
    facts = (("Puertas", str(len(lec.puertas))), ("Entradas", ", ".join(lec.entradas)), *([("En las fórmulas", ", ".join(f"{v} es {t}" for t, v in letter.items()))] if letter else []))
    draw = lambda: LI.esquema_a_diseno(lec)  # noqa: E731
    if lec.secuencial:
        return Meaning(facts=facts, states=LI.estados_esquema(lec), draw=draw)
    outs = list(lec.expresiones)
    heads, rows = _truth(outs, tuple(lec.entradas), letter)
    return Meaning(tuple((n, _plain(e)) for n, e in outs), "\n".join(f"{n} = {_plain(e)}" for n, e in outs), heads, rows, facts, draw=draw, sides={n: (e, None) for n, e in outs})


def _waves(text: str) -> Meaning:
    lec = LI.confirmar_cronograma(text)
    head, *rows = lec.a_csv().splitlines()
    timed = "\n".join([f"t_ns,{head}", *(f"{10 * k},{r}" for k, r in enumerate(rows)), f"{10 * len(rows)},{rows[-1]}"]) + "\n"
    return Meaning(facts=(("Señales", ", ".join(lec.senales)), ("Instantes", str(lec.n_pasos))), waves=timed)


def _states(text: str) -> Meaning:
    m = LI.confirmar_diagrama_estados(text)
    small = F.minimizar(m)
    s = S.sintetizar(m)

    def draw() -> DigitalDesign:
        from academic_core.application.digital_seq import circuito_dibujado
        return circuito_dibujado(s)

    kept = len(small.reducida.estados)
    facts = (("Tipo", m.tipo.capitalize()), ("Estados", f"{len(m.estados)}" + (f"; bastan {kept}" if kept < len(m.estados) else "")), ("Biestables D", str(len(s.bits))))
    return Meaning(facts=facts, states=equations(s), draw=draw)


def equations(s: S.SintesisFSM) -> str:
    """Las ecuaciones de los biestables y de las salidas, una por línea."""
    return "\n".join(f"{n} = {_plain(e)}" for n, e in s.ecuaciones.items())


def compare(meaning: Meaning, out: str, statement: str) -> tuple[bool, str]:
    """Lo leído frente a la función del enunciado."""
    if out not in meaning.sides:
        raise ValidationError("Aquí no hay una función que comparar.")
    if not statement.strip():
        raise ValidationError("Escribe la función del enunciado, por ejemplo A·B + C'.")
    asked = A.split(statement)
    if len(meaning.sides) > 1 and asked.name and asked.name != out:
        raise ValidationError(f"Elige arriba la salida {asked.name} para compararla." if asked.name in meaning.sides else f"No hay ninguna salida que se llame {asked.name}. Las que hay: {', '.join(meaning.sides)}.")
    side, which = meaning.sides[out]
    free: tuple[int, ...] = ()
    try:
        if asked.listed:
            names = getattr(side, "variables", None) or meaning.heads[:-len(meaning.outs)] or LI.variables(side)
            names, ones, free = A.rows(asked, tuple(names))
            mine = LI.sop_canonica(side, which) if which else side
            if stray := sorted(set(LI.variables(mine)) - set(names)):
                raise ValidationError(f"En la función del enunciado no está {stray[0]}.")
            if which and set(side.variables) <= set(names):     # lo que la tabla leída deja libre
                free = tuple(sorted({*free, *A.moved(side.dont_cares(which), tuple(side.variables), names)}))
            r = LI.equivalencia(mine, LI.sop_canonica(truth_table_from_indices(names, ones, output="F"), "F"), nombres=names, indiferentes=free)
        else:
            spec = _funcion(f"{asked.name}({','.join(asked.names)}) = {asked.body}" if asked.names else asked.body)
            r = LI.comparar(side, spec.expr if spec.expr is not None else spec.table(), which)
    except (ValueError, ValidationError) as exc:
        raise ValidationError(failure(exc)) from None
    if r.equivalentes:
        return True, "Es la misma función que la del enunciado."
    if r.equivalentes is None:
        return False, "No se ha podido decidir si son la misma función."
    case = ", ".join(f"{k} = {v}" for k, v in sorted((r.contraejemplo or {}).items()))
    return False, "No es la misma función" + (f": con {case} dan distinto." if case else ".")


__all__ = ["HELP", "HOW", "KINDS", "MAX_BYTES", "Meaning", "Read", "compare", "equations", "failure", "look", "missing", "understand"]

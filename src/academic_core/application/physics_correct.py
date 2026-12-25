# SPDX-License-Identifier: MIT
"""«Corrige tu desarrollo»: lo que alguien ha escrito a mano de un problema de Física, línea a línea, y la pista del paso siguiente.

Corrige el motor (``correccion_escrita`` y ``correccion_guiada``). Aquí se le dice cómo llama la app a cada magnitud, para que
valga escribirlas como se ven en la pantalla."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from academic_core.application import physics_desk as P
from academic_core.application.physics_terms import BY_TOPIC
from academic_core.domain.circuits.physics import correccion_escrita as C
from academic_core.domain.circuits.physics import correccion_guiada as G
from academic_core.domain.circuits.physics import simbolos_nombres as N

LONGEST = 6000
#: marca del motor → (clase, cómo se dice)
_MARKS = {C.BIEN: ("ok", "Bien"), C.MAL: ("bad", "Mal"), C.ARRASTRE: ("carried", "Arrastra un error de antes"), C.CUENTA: ("own", "Cuenta tuya, bien hecha"), C.SIN_EVALUAR: ("unread", "Sin evaluar")}
_STEPS = {G.BIEN: "ok", G.MAL: "bad", G.ARRASTRE: "carried", G.PENDIENTE: "todo"}
_VERDICTS = {"correcto": ("ok", "Todo bien"), "parcial": ("warn", "Bien en parte"), "incorrecto": ("bad", "Mal"), "sin evaluar": ("warn", "No he podido corregir nada")}


@dataclass(frozen=True)
class Checked:
    lines: tuple[dict, ...] = ()
    verdict: tuple[str, str] = ("", "")
    summary: str = ""
    steps: tuple[dict, ...] = ()
    done: int = 0
    hint: str = ""
    tex: str = ""                                           # la fórmula de esa pista
    level: int = 0


def _engine_key(path: str) -> list[str]:
    """«campo.0» es para el corrector «campo_x» o «campo_1»."""
    if "." not in path:
        return [path]
    parts = [str(int(p) + 1) if p.isdigit() else p for p in path.split(".")]
    out = ["_".join(parts)]
    if parts[-1] in "123":
        out.append("_".join([*parts[:-1], "xyz"[int(parts[-1]) - 1]]))
    return out


def names_of(s: P.Solved) -> dict[str, tuple[str, ...]]:
    """Magnitud del motor → cómo la enseña la app: primero lo que se dirá al hablar de ella, y después las otras formas."""
    given = {f["path"]: (f["symbol"], f["label"]) for f in P.fields(s.op, s.entry, s.case) if f["kind"] == "num" and "." not in f["path"]}
    found = {k: (r.symbol, r.name) for r in s.rows if r.value is not None and r.key not in given for k in _engine_key(r.key)}
    shown = {r.key: r.symbol for r in s.rows}
    both = {k: (symbol or shown.get(k, ""), name) for k, (symbol, name) in given.items()} | found
    count = Counter(symbol for r in s.rows for symbol in [r.symbol])
    out = {}
    for key, (symbol, name) in both.items():
        symbol = symbol if symbol[:1].isalpha() else ""      # «1» o «2» en una lista no es un nombre
        ways = [w for w in ((symbol, name) if symbol and count[symbol] == 1 else (name, symbol)) if w]
        if ways:
            out[key] = tuple(dict.fromkeys([*ways, f"{name} {symbol}".strip()]))
    return out


def _units_of(s: P.Solved) -> dict[str, str]:
    return {k: r.unit for r in s.rows if r.value is not None for k in _engine_key(r.key)}


def _count(count: Counter, first: int | None) -> str:
    said = [f"{count[k]} {one if count[k] == 1 else many}" for k, one, many in (("ok", "bien", "bien"), ("bad", "mal", "mal"), ("carried", "que arrastra un error de antes", "que arrastran un error de antes"), ("own", "cuenta tuya bien hecha", "cuentas tuyas bien hechas"), ("unread", "sin evaluar", "sin evaluar")) if count[k]]
    return ", ".join(said) + "." + (f" El primer error está en la línea {first}." if first and count["bad"] else "")


def check(s: P.Solved, text: str, level: int = 0) -> Checked:
    """La corrección de lo escrito y cómo va cada paso; con ``level`` de 1 a 3, una pista cada vez más clara de lo que toca."""
    with N.con_nombres(names_of(s), _units_of(s)):
        guide = G.guiar(s.op, s.entry, text[:LONGEST])
        lines, verdict, summary = [], ("", ""), ""
        if guide.correccion:
            for i, line in enumerate(guide.correccion.lineas, 1):
                kind, said = _MARKS[line.marca]
                a, b = line.tramo if line.tramo and kind == "bad" else (0, 0)
                lines.append({"n": i, "kind": kind, "said": said, "before": line.original[:a], "marked": line.original[a:b], "after": line.original[b:], "why": line.comentario})
            count = Counter(x["kind"] for x in lines)
            verdict = _VERDICTS[guide.correccion.veredicto]
            if count["ok"] and not count["bad"] + count["carried"] + count["unread"]:
                verdict = _VERDICTS["correcto"]                 # no haber calculado algo no es tenerlo mal
            summary = _count(count, guide.correccion.primer_error)
            main = [r for r in s.kpis if not r.given]
            asked = {w for r in main for w in (r.symbol, r.name) if w}
            left = [n for n in guide.correccion.faltan if n in asked]
            if left:
                summary += f" No has calculado: {', '.join(left)}."
        path, formulas = _path(s, guide)
        step = next((p for p in path if p.estado == G.MAL), None) or (next((p for p in path if p.estado == G.PENDIENTE), None) if formulas else guide.siguiente)
        level = min(level, G.NIVELES_DE_PISTA)
        hint, tex = "", ""
        if level and step:
            tex = formulas[step.nombre] if level >= 2 and step.nombre in formulas else ""
            hint = step.pista(level) if not tex else step.pista(1) + (f" Da {P.with_unit(P.shown(step.valor, 6), step.unidad)}." if level >= 3 else "")
        elif level:
            hint = "No queda ningún paso pendiente."
        steps = tuple({"n": n, "name": p.nombre, "kind": _STEPS[p.estado], "line": p.linea or 0, "next": p is step} for n, p in enumerate(path, 1))
        return Checked(tuple(lines), verdict, summary, steps, sum(p.estado == G.BIEN for p in path), hint, tex, level)


def _path(s: P.Solved, guide: G.Guia) -> tuple[list, dict[str, str]]:
    """Los pasos en orden y, si los hay, la fórmula de cada uno. En las fórmulas por tema mandan los del desarrollo que se enseña."""
    if s.op != BY_TOPIC:
        return list(guide.pasos), {}
    order = {step["title"]: i for i, step in enumerate(s.steps)}
    title = {w: r.name for r in s.rows if r.name in order for w in (r.symbol, r.name) if w}
    path = sorted((p for p in guide.pasos if p.nombre in title), key=lambda p: order[title[p.nombre]])
    if not path:
        return list(guide.pasos), {}
    return path, {p.nombre: s.steps[order[title[p.nombre]]]["lines"][0] for p in path if s.steps[order[title[p.nombre]]]["lines"]}


def template(s: P.Solved) -> str:
    """Lo que hay que hallar, una línea por cosa, para rellenarla."""
    with N.con_nombres(names_of(s), _units_of(s)):
        return C.plantilla_texto(s.op, s.entry)

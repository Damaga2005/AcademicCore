# SPDX-License-Identifier: MIT
"""«Guardar ▾» en las pantallas que van paso a paso con tablas (``films``): qué se pinta en cada una.

Se le pregunta a cada puente lo que enseña en cada paso, así que fuera se lee lo mismo que en la pantalla."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QRectF, Signal, Slot
from PySide6.QtGui import QColor, QPainter

from . import step_film, theme
from . import step_pages as P
from . import step_tables as T
from .item_picture import made
from .qml_path_items import ShiftItem
from .qml_wave_item import WaveItem

MOST = 120                                                  # pasos que se guardan como mucho
Made = tuple[step_film.Film, int]                           # la película y los pasos que hay de verdad


def _each(holder, name, many: int, read: Callable[[], dict]) -> list[dict]:
    """Lo que enseña el puente en cada paso. Al acabar queda en el que estaba."""
    get, put = (holder.__getitem__, holder.__setitem__) if isinstance(holder, dict) else (lambda n: getattr(holder, n), lambda n, v: setattr(holder, n, v))
    was, out = get(name), []
    try:
        for k in range(min(many, MOST)):
            put(name, k)
            out.append(read())
    finally:
        put(name, was)
    return out


def _film(blocks: list, heads: list[tuple[str, str]], title: str, ms: int = 1500) -> step_film.Film:
    return step_film.stacked([b for b in blocks if b[1] > 0], heads.__getitem__, (ms,) * len(heads), title)


def _cpu(b) -> Made | None:
    if b._run is None or not b._run.steps or b._wrong:
        return None
    many = len(b._run.steps)
    seen, n = _each(b, "_at", many, lambda: b.view), min(many, MOST)
    regs = [r["name"] for r in seen[0]["regs"]]
    blocks = [T.boxes(lambda k: seen[k]["regs"] + seen[k]["state"], n, 86), T.boxes(lambda k: [{**c, "new": c["new"] or c["seen"]} for c in seen[k]["cells"][:20]], n, 86),
              T.grid(["Paso", "Instrucción", *regs, "Z", "C"], b.past(n))]
    return _film(blocks, [(f"{v['title']}: {v['code']}", v["said"]) for v in seen], "Procesador"), many


def _asmd(b) -> Made | None:
    if b._run is None or not b._run.cycles or b._wrong:
        return None
    many = len(b._run.cycles)
    seen, n = _each(b, "_row", many, lambda: b.view), min(many, MOST)
    blocks = [T.lines(lambda k: [*seen[k]["puts"], *([seen[k]["marks"]] if seen[k]["marks"] else [])], n), T.boxes(lambda k: [{**r, "name": f"{r['name']} al acabar"} for r in seen[k]["after"]], n), T.grid(seen[0]["heads"], seen[0]["rows"][:n])]
    return _film(blocks, [(v["title"], v["said"]) for v in seen], "Control y datos"), many


def _group(b) -> Made | None:
    if b._run is None or b._wrong:
        return None
    many = len(b._run.cycles)
    seen, n = _each(b, "_row", many, lambda: b.view), min(many, MOST)
    return _film([T.lines(lambda k: [seen[k]["on"]], n), T.grid(seen[0]["heads"], seen[0]["rows"][:n])], [(v["title"], v["said"]) for v in seen], "Varias máquinas a la vez"), many


_DOES = {"·": "espera", "…": "sobra", "×": "se anula"}


def _pipe(b) -> Made | None:
    v = b.view
    if not v["ready"] or b._wrong:
        return None
    many, heads = v["cycles"], []
    for c in range(1, min(many, MOST) + 1):
        now = [(r["text"], r["cells"][c - r["from"]]) for r in v["rows"] if 0 <= c - r["from"] < len(r["cells"])]
        heads.append((f"Ciclo {c} de {many}", now and "Dentro: " + "; ".join(f"{t}, {_DOES.get(s, s)}" for t, s in now) or "No hay nada dentro."))
    return _film([T.stages(v["rows"], many)], heads, "Segmentación", 1000), many


def _cache(b) -> Made | None:
    part = b._part
    if part not in ("cache", "space", "swap") or b._wrong[part] or not getattr(b, part)["ready"]:
        return None
    many = len({"cache": b._run.turns if b._run else (), "space": b._looks, "swap": b._steps}[part])
    seen, n = _each(b._rows, part, many, lambda: getattr(b, part)), min(many, MOST)
    v, title = seen[0], {"cache": "Caché", "space": "Memoria virtual", "swap": "Qué página se quita"}[part]
    heads = [(f"{'Petición' if part == 'swap' else 'Acceso'} {k + 1} de {many}", x["said"]) for k, x in enumerate(seen)]
    if part == "swap":
        return _film([T.shelves(v["columns"][:n])], heads, title), many
    if part == "space":
        return _film([T.boxes(lambda k: [{"name": f"TLB {i + 1}", "value": h["text"], "new": h["here"]} for i, h in enumerate(seen[k]["held"])], n), T.grid(["Virtual", "Página", "En la TLB", "Marco", "Real"], v["rows"][:n])], heads, title), many

    def room(k: int) -> list[dict]:
        return [{"name": f"{v['setName']} {r['set']}" + (f", vía {w + 1}" if v["ways"] > 1 else ""), "value": (c["tag"] or "vacía") + (" *" if c["dirty"] else ""), "new": c["here"]} for r in seen[k]["room"] for w, c in enumerate(r["ways"])] + \
            [{"name": f"Víctima {i + 1}", "value": (c["tag"] or "vacía") + (" *" if c["dirty"] else ""), "new": c["new"]} for i, c in enumerate(seen[k]["victim"])]
    blocks = [T.boxes(room, n)] if len(room(0)) <= 32 else []   # más no se leen: queda la tabla
    return _film([*blocks, T.grid(["", "Dirección", "Etiqueta", v["setName"], "Resultado", "Echa"], v["rows"][:n])], heads, title), many


def _strips(lanes: list[dict], at: Callable[[int], float]) -> step_film.Block:
    """Quién tiene el procesador hasta el momento del paso, y quién espera."""
    t, name, high, long = theme.LIGHT, 130.0, 30.0, T.WIDE - 140

    def draw(painter: QPainter, k: int) -> None:
        for i, lane in enumerate(lanes):
            y = i * high
            step_film.words(painter, QRectF(0, y, name - 8, high), lane["name"], 13, t.ink)
            painter.fillRect(QRectF(name, y + high / 2 - 0.5, long, 1), QColor(t.hairline))
            for kind, tone, thin in (("waits", t.warning_bg, 6), ("runs", t.accent, 16)):
                for a, z in lane[kind]:
                    if a < at(k):
                        painter.fillRect(QRectF(name + a * long, y + (high - thin) / 2, max(1.0, (min(z, at(k)) - a) * long), thin), QColor(tone))
            for kind, tone in (("asks", t.ink), ("lost", t.error_ink)):
                for a in lane[kind]:
                    if a <= at(k):
                        painter.fillRect(QRectF(name + a * long - 1, y + 3, 2, high - 6), QColor(tone))
        painter.fillRect(QRectF(name + at(k) * long, 0, 1.5, high * len(lanes)), QColor(t.accent_text))
    return T.WIDE, high * len(lanes) + 4, 1.0, draw


def _irq(b) -> Made | None:
    v = b.view
    if not v["ready"] or not v["count"] or b._wrong:
        return None
    many = len(b._show.events)
    seen = _each(b, "_row", v["count"], lambda: b.view)
    return _film([_strips(v["lanes"], lambda k: seen[k]["at"])], [(f"Momento {k} de {many}", x["said"]) for k, x in enumerate(seen, 1)], "Interrupciones"), many


def _wave(plot: dict) -> step_film.Block:
    """Un cronograma con el ciclo del paso marcado."""
    base = {n: v for n, v in plot.items() if n != "marks"}
    item = made(WaveItem, base, T.WIDE)

    def draw(painter: QPainter, k: int) -> None:
        item.plot = base | {"marks": [[str(k + 1), k + 0.5]]}
        item.paint(painter)
    return T.WIDE, item.height(), 1.0, draw


def _registers(b) -> Made | None:
    if b._found is None or not b._found.turns or b._wrong:
        return None
    many, a = len(b._found.turns), b.ask
    seen = _each(b, "_row", many, lambda: b.view | {"picture": b.picture})
    shifts = [made(ShiftItem, v["picture"], T.WIDE) for v in seen]
    heads = ["Ciclo", *([a["heads"]] if a["controls"] else []), "Hace", "Queda"]
    rows = [[str(i), *([s["comb"]] if a["controls"] else []), s["op"], after] for i, (s, after) in enumerate(zip(a["steps"], seen[0]["after"], strict=True), 1)]
    return _film([(T.WIDE, max(x.height() for x in shifts), 1.0, lambda painter, k: shifts[k].paint(painter)), T.grid(heads, rows), _wave(b.waves)],
                 [(v["title"], " ".join(t for t in (v["number"] + ".", v["meaning"], v["gone"]) if t)) for v in seen], "Registro"), many


def _memory(b) -> Made | None:
    part, a = b._part, b.ask
    if part not in ("ram", "queue") or a["wrong"] or not getattr(b, part)["outs"]:
        return None
    many = len(getattr(b, part)["outs"])
    seen, v = _each(b._rows, part, many, lambda: getattr(b, part)), getattr(b, part)
    if part == "ram":
        table = T.grid(["Ciclo", "Hace", "Dirección", "Dato", "Sale"], [[str(i), "escribe" if s["write"] else "lee", s["where"], s["data"] if s["write"] else "", out] for i, (s, out) in enumerate(zip(a["ram"]["steps"], v["outs"], strict=True), 1)])
        cells = [[{"name": c["at"], "value": c["value"], "new": c["here"]} for c in x["cells"]] for x in seen]
    else:
        table = T.grid(["Ciclo", "Entra", "Se pide", "Sale", ""], [[str(i), s["data"] if s["push"] else "", "sí" if s["pop"] else "", out, flag] for i, (s, out, flag) in enumerate(zip(a["queue"]["steps"], v["outs"], v["flags"], strict=True), 1)])
        cells = [[{"name": c["at"] + (" · lee" if c["read"] else "") + (" · escribe" if c["write"] else ""), "value": c["value"], "new": c["read"] or c["write"]} for c in x["cells"]] for x in seen]
    return _film([T.boxes(cells.__getitem__, many), table, _wave(b.waves)], [(f"Ciclo {k} de {many}", x["said"]) for k, x in enumerate(seen, 1)], "Memoria RAM" if part == "ram" else "Cola FIFO"), many


def _walk(b) -> Made | None:
    v = b.view
    if not v["ready"] or b._wrong:
        return None
    many = len(v["rows"])
    seen, n = _each(b, "_row", many, lambda: b.view), min(many, MOST)
    fields = [[{"name": f"{x['name']} ({x['bits']} bits)", "value": x["text"]} for x in s["fields"]] for s in seen]
    return _film([T.boxes(fields.__getitem__, n, 145), T.lines(lambda k: seen[k]["steps"], n), T.grid(["Acceso", "Dirección real", "Resultado"], v["rows"][:n])], [(f"Acceso {k} de {many}: {x['title']}", x["result"]) for k, x in enumerate(seen, 1)], "Tabla de páginas", 3000), many


def _ripple(b) -> Made | None:
    v = b.view
    if not v["ready"] or not v["steps"] or b.ask["wrong"]:
        return None
    many, rows = len(v["steps"]) + v["more"], v["steps"]
    seen = _each(b, "_step", len(rows), lambda: {"near": b.view["near"], "waves": b.waves})
    plots = [made(WaveItem, x["waves"], T.WIDE) for x in seen]
    n = len(seen)
    return _film([(T.WIDE, max(p.height() for p in plots), 1.0, lambda painter, k: plots[k].paint(painter)), T.grid(["De", "Un instante en", "A", "Tarda"], rows[:n])],
                 [(f"Cuenta {k} de {many}: de {r[0]} a {r[2]}", x["near"]) for k, (r, x) in enumerate(zip(rows, seen, strict=False), 1)], "Contador de rizado"), many


def _async(b) -> Made | None:
    """El recorrido que se ha hecho, estado a estado."""
    if not b.waves or b.ask["wrong"]:
        return None
    from academic_core.application.logic_async import bits, together
    w = b._walk
    ex, path = w.ex, w.path
    k, n, many = len(ex.variables), len(ex.entradas), len(path)

    def cells(i: int) -> list[dict]:
        (y, c), was = path[i], path[max(0, i - 1)]
        now = [*zip(ex.entradas, bits(c, n), strict=True), *zip(ex.variables, bits(y, k), strict=True), *((z, x) for (z, _e), x in zip(ex.salidas, ex.salida(y, c), strict=True) if z not in ex.variables)]
        old = bits(was[1], n) + bits(was[0], k)
        return [{"name": name, "value": x, "new": j < n + k and x != old[j]} for j, (name, x) in enumerate(now)]

    def said(i: int) -> tuple[str, str]:
        y, c = path[i]
        then = ex.siguiente(y, c)
        changed = [f"{x['name']} pasa a {x['value']}" for x in cells(i) if x["new"]]
        many_move = (then ^ y).bit_count() > 1
        rest = "Se queda quieto." if then == y else f"{together(ex.variables)} va hacia {bits(then, k)}" + (": cambian varias a la vez, hay carrera." if many_move else ".")
        return f"Momento {i + 1} de {many}: " + (" y ".join(changed) or ("sigue igual" if i else "empieza")), rest
    seen = min(many, MOST)
    return _film([T.boxes(cells, seen), _wave(b.waves)], [said(i) for i in range(seen)], "Circuito asíncrono"), many


def _maths(b) -> Made | None:
    """Los pasos del nivel elegido; si se van descubriendo, solo los que ya se han visto."""
    v = b.steps
    if not v["rows"]:
        return None
    dim, many = theme.LIGHT.secondary, v["total"]

    def page(s: dict) -> list[P.Piece]:
        rows = [P.Words(f"{b.title} · paso {s['n']} de {many}", 13, dim), P.Words(s["titleShow"], 19, bold=True)]
        rows += [P.Words("Antes: " + s["beforeShow"], 14, dim)] if s["beforeShow"] else []
        rows += [P.Math(s["tex"], s["afterShow"])] if s["tex"] or s["afterShow"] else []
        rows += [P.Words(s["verdict"])] if s["verdict"] else []
        return rows + [P.Words(t, 14, dim) for t in (s["whyShow"], "Vale si " + s["conditions"] if s["conditions"] else "") if t]
    return P.pages([page(s) for s in v["rows"][:MOST]], b.title, 2600), many


SOURCES: dict[str, tuple[str, Callable]] = {"logiccpu": ("procesador", _cpu), "logicasmd": ("control-y-datos", _asmd), "logicgroup": ("maquinas", _group), "logicpipe": ("segmentacion", _pipe), "logiccache": ("memoria", _cache),
                                            "logicirq": ("interrupciones", _irq), "logicregisters": ("registro", _registers), "logicmemory": ("memoria", _memory), "logicwalk": ("tabla-de-paginas", _walk),
                                            "logicripple": ("contador-de-rizado", _ripple), "logicasync": ("circuito-asincrono", _async), "maths": ("pasos", _maths)}


class FilmsBridge(QObject):
    said = Signal(str)

    def __init__(self, nav, sources: dict, parent=None) -> None:
        super().__init__(parent)
        self._sources = sources
        self.said.connect(nav.message)

    def film(self, source: str) -> Made | None:
        b = self._sources[source]
        if getattr(b, "busy", False):                        # lo escrito y lo calculado aún no son lo mismo
            return None
        return SOURCES[source][1](b)

    @Slot(str, str)
    def export(self, source: str, kind: str) -> None:
        if self.film(source) is None:
            self.said.emit("Aún no hay ningún paso que guardar")
        elif path := step_film.ask(SOURCES[source][0], kind):
            self.saveTo(source, path, kind)

    @Slot(str, str, str)
    def saveTo(self, source: str, path: str, kind: str) -> None:  # noqa: N802
        found = self.film(source)
        if found is None:
            return
        film, many = found
        good, bad = step_film.save_as(lambda: film, path, kind)
        self.said.emit(bad or good + (f", con los {len(film.ms)} primeros pasos de {many}" if many > len(film.ms) else ""))


__all__ = ["MOST", "SOURCES", "FilmsBridge"]

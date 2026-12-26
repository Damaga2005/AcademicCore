# SPDX-License-Identifier: MIT
"""El puente de «Transistores (CMOS)» (``cmos``): el circuito escrito, lo que conduce y sus retardos, consumo, medidas y ejercicios."""

from __future__ import annotations

import re
from dataclasses import replace
from fractions import Fraction

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import cmos_circuit as C
from academic_core.application.logic_waves import failure
from academic_core.domain.digital import redes_cmos as R
from academic_core.errors import ValidationError

from .qml_devices import _Saved

SECTIONS = (("see", "Conmutar"), ("delay", "Retardos"), ("power", "Consumo"), ("size", "Medidas"), ("waves", "Cronograma"), ("hand", "Completar una red"))
SLOTS = 16
_WHY = {"paso": "pasa por un transistor de paso: su retardo no está en este modelo y se toma 0", "valor": "parte de un valor que no es 0 ni 1, o acaba en él: no tiene retardo definido", "lazo": "está en un lazo: este método no lo ordena"}
_STATE = {"corto": "conducen las dos redes: hay un cortocircuito entre V_DD y masa", "flotante": "no conduce ninguna de las dos redes: guarda la carga que tenía", "indeterminado": "depende de una señal que no se sabe",
          "debil1": "el 1 llega débil: un NMOS deja caer V_T y no alcanza V_DD", "debil0": "el 0 llega débil: un PMOS no baja de |V_T|"}


def _work(text: str, texts: dict, f: str) -> dict:
    """Lo que cuesta: todas las combinaciones y todas las parejas."""
    w = C.read(text)
    d = C.values(texts, w.loads)
    c = w.circuit
    rows = R.tabla(c)
    worst, burnt = {}, None
    if len(c.entradas) <= C.WORST_INPUTS and all(r.estable for r in rows) and not any(R.oscila(c, d, c.vector(m)) for m in range(len(rows))):
        worst = {o: R.peor_retardo(c, d, o) for o in w.outs}
        burnt = R.peor_consumo(c, d, C.number(f, "La frecuencia"))
    return {"w": w, "d": d, "rows": rows, "worst": worst, "burnt": burnt, "sizes": {e.salida: R.dimensionar(c, d, e.salida) for e in c.elementos if isinstance(e, R.Etapa)}, "says": {o: _function(w, d, rows, o) for o in w.outs}}


def _function(w: C.Written, d: R.Datos, rows, node: str) -> str:
    values = [r.valores[node] for r in rows]
    names = w.circuit.entradas
    rings = [int(v == "X" and R.oscila(w.circuit, d, w.circuit.vector(m)) is not None) for m, v in enumerate(values)]
    if any(rings):
        rest = [v for v, ring in zip(values, rings) if not ring]
        return "oscila" if not rest else f"oscila si {C.minimal(names, rings)} = 1" + (f"; si no, {C.minimal(names, values)}" if all(v in (0, 1) for v in rest) else "")
    text = C.minimal(names, values)
    if any(v in ("Z", "X") for v in values):
        if any(not r.estable or r.estados[node] == "indeterminado" and "flotante" not in r.estados.values() for r in rows):
            return "depende de lo que valía antes"
        when = C.minimal(names, [int(v in (0, 1)) for v in values])
        rest = "nadie la mueve (Z)" if "Z" in values else "guarda lo que tenía"
        return f"{text} si {when} = 1; si no, {rest}" if when != "0" else "nunca se decide"
    return text


class CmosBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/cmos"

    def __init__(self, nav, place, table, parent=None) -> None:
        self.place, self.table = place, table
        self._text, self._example = C.EXAMPLES[3][1], 3
        self._texts = {k: v for k, _l, _u, v in C.DATA}
        self._f = "100M"
        self._section = "see"
        self._wish, self._ways, self._refused = "A·B + C'", [], ""
        self._found: dict | None = None
        self._inputs: dict[str, int] = {}
        self._state: R.Estado | None = None
        self._pair: list[dict[str, int]] = [{}, {}]
        self._bits: dict[str, str] = {}
        self._hand: dict = {}                               # {"node", "net", "tree", "text", "said", "good", "row"}
        self._spot: dict = {}
        super().__init__(nav, parent)

    # -- guardar y calcular
    def _load(self, d: dict) -> None:
        texts = {k: str(d["data"][k]) for k in self._texts}
        self._text, self._f, self._wish = str(d["text"]), str(d["f"]), str(d["wish"])
        self._texts, self._example = texts, int(d["example"])
        self._section = d["section"] if d["section"] in dict(SECTIONS) else "see"

    def _save(self) -> None:
        self._keep({"text": self._text, "data": self._texts, "f": self._f, "wish": self._wish, "example": self._example, "section": self._section})

    def _job(self) -> tuple:
        return (self._text, repr(self._texts), self._f), _work, self._text, dict(self._texts), self._f

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and self._message:
            self._message = failure(exc)
            self.changed.emit()

    def _put(self, found: dict) -> None:
        before = self._found
        self._found = found
        c = found["w"].circuit
        if before is None or before["w"].circuit.entradas != c.entradas:
            self._inputs = dict.fromkeys(c.entradas, 0)
            n = len(c.entradas)
            self._pair = [dict.fromkeys(c.entradas, 0), dict.fromkeys(c.entradas, 1)]
            self._bits = {x: "".join(str(k >> (n - 1 - i) & 1) for k in range(SLOTS)) for i, x in enumerate(c.entradas)}
            if (worst := next(iter(found["worst"].values()), None)) and (one := worst.get(0) or worst.get(1)):
                self._pair = [c.vector(one[1]), c.vector(one[2])]
        if before is None or before["w"].circuit != c:
            self._state = R.evaluar(c, self._inputs)
            self._hand = {}
            if self._section == "hand":
                self._begin()

    @Slot()
    def start(self) -> None:
        self._open = True
        if not self._ways:
            self._figure_ways()
        self._again()

    # -- lo escrito
    @Slot(int)
    def example(self, i: int) -> None:
        self._example, self._text = i, C.EXAMPLES[i][1]
        self._save()
        self._again()

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._example, self._text = -1, text
            self._save()
            self._again()

    @Slot(str, str)
    def put(self, key: str, text: str) -> None:
        if key == "f":
            self._f = text.strip()
        elif key in self._texts:
            self._texts[key] = text.strip()
        self._save()
        self._again()

    @Slot(str)
    def want(self, text: str) -> None:
        self._wish = text.strip()
        self._figure_ways()
        self._save()
        self.changed.emit()

    def _figure_ways(self) -> None:
        self._refused = ""
        try:
            self._ways = C.synthesize(self._wish)[2]
        except ValidationError as exc:
            self._ways, self._refused = [], str(getattr(exc, "message", exc)).replace("Línea 1: ", "")

    @Slot(int)
    def build(self, i: int) -> None:
        if 0 <= i < len(self._ways):
            self.write(self._ways[i].text)

    @Slot(str)
    def section(self, which: str) -> None:
        if which in dict(SECTIONS):
            self._section, self._spot = which, {}
            if which == "hand" and self._found and not self._hand:
                self._begin()
            self._save()
            self.changed.emit()

    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        return {"text": self._text, "example": self._example, "examples": [e[0] for e in C.EXAMPLES], "about": C.EXAMPLES[self._example][2] if self._example >= 0 else "", "wish": self._wish, "refused": self._refused, "error": self._message,
                "ways": [[w.title, str(w.transistors), str(w.stages)] for w in self._ways], "way": next((i for i, w in enumerate(self._ways) if w.text == self._text), -1),
                "data": [{"id": k, "label": label, "unit": unit, "value": self._texts[k]} for k, label, unit, _v in C.DATA], "f": self._f,
                "sections": [t for _i, t in SECTIONS], "section": [i for i, _t in SECTIONS].index(self._section), "now": self._section}

    # -- el dibujo
    @Property("QVariant", notify=changed)
    def plot(self) -> dict:
        if self._found is None:
            return {"stages": []}
        c = self._found["w"].circuit
        state, hot = self._state, None
        if self._section in ("delay", "power"):
            t = self._change()
            state, hot = t.ahora, t
        v = {} if self._section == "size" or self._section == "hand" and not self._hand.get("shown") or state is None else state.valores
        turning = bool(v) and self._turns_with(state) is not None
        if turning:                                         # no hay un valor que enseñar: solo lo que hacen las entradas
            v, hot = {x: state.valores[x] for x in c.entradas}, None
        stages = []
        for e in c.elementos:
            x = v.get(e.salida)
            s = {"name": e.salida, "value": "" if x is None else str(x), "tone": "bad" if v and not turning and state.estados[e.salida] == "corto" else "ink", "hotN": [], "hotP": [], "hide": ""}
            if isinstance(e, R.Paso):
                on = None if not v else v.get(e.puerta) == (0 if e.tipo == "p" else 1)
                s |= {"pass": [e.entrada, e.puerta, e.tipo, on], "other": e.negada}
            else:
                n, p = e.nmos, e.pmos
                if self._section == "hand" and self._hand.get("node") == e.salida:
                    which = self._hand["net"]
                    s["hide"] = which if self._hand["tree"] is None else ""
                    n, p = (self._hand["tree"] or n, p) if which == "n" else (n, self._hand["tree"] or p)
                s |= {"n": _tree(n), "p": _tree(p)}
                if v and not turning and (hot is None or hot.salto(e.salida)):
                    for key, r, kind in (("hotN", n, "n"), ("hotP", p, "p")):
                        s[key] = [".".join(map(str, k)) for k, _g in R.camino(r, v, kind)]
            stages.append(s)
        return {"stages": stages, "values": dict(v), "picked": self._spot}

    @Slot(str, str, str, str)
    def tap(self, node: str, net: str, path: str, gate: str) -> None:
        """Sobre un transistor: cambia su entrada o, al completar, lo elige."""
        if self._section == "hand":
            if node == self._hand.get("node") and net == self._hand.get("net"):
                self._spot = {"node": node, "net": net, "path": path}
                self.changed.emit()
        elif self._section == "see":
            self.flip(gate)

    @Slot()
    def following(self) -> None:
        """Elige el transistor que sigue; tras el último, ninguno."""
        tree = self._hand.get("tree") if self._hand else None
        if self._section != "hand" or tree is None:
            return
        paths = _leaves(tree)
        at = paths.index(self._spot["path"]) + 1 if self._spot.get("path") in paths else 0
        self._spot = {"node": self._hand["node"], "net": self._hand["net"], "path": paths[at]} if at < len(paths) else {}
        self.changed.emit()

    # -- conmutar
    @Slot(str)
    def flip(self, name: str) -> None:
        if self._found and name in self._inputs:
            self._inputs = {**self._inputs, name: 1 - self._inputs[name]}
            self._state = R.evaluar(self._found["w"].circuit, self._inputs, self._state.valores if self._state else None)
            self.changed.emit()

    @Slot(int)
    def row(self, m: int) -> None:
        if self._found:
            c = self._found["w"].circuit
            self._inputs = c.vector(m)
            self._state = R.evaluar(c, self._inputs, self._state.valores if self._state else None)
            self.changed.emit()

    # -- de un vector a otro
    def _change(self) -> R.Transicion:
        return R.retardo(self._found["w"].circuit, self._found["d"], *self._pair)

    @Slot(int, str)
    def side(self, which: int, name: str) -> None:
        """Una entrada, antes (0) o después (1)."""
        if name in self._pair[which]:
            self._pair[which] = {**self._pair[which], name: 1 - self._pair[which][name]}
            self.changed.emit()

    @Slot(str, int)
    def worst(self, node: str, up: int) -> None:
        got = self._found["worst"].get(node, {}).get(up) if self._found else None
        if got:
            self._pair = [self._found["w"].circuit.vector(m) for m in got[1:]]
            self.changed.emit()

    @Slot()
    def swap(self) -> None:
        self._pair.reverse()
        self.changed.emit()

    @Slot()
    def worstPower(self) -> None:  # noqa: N802
        if self._found and self._found["burnt"]:
            self._pair = [self._found["w"].circuit.vector(m) for m in self._found["burnt"][1:]]
            self.changed.emit()

    @Slot(str)
    def equal(self, node: str) -> None:
        """Escribe en su línea el W_P que iguala subida y bajada."""
        found = self._found
        got = found and found["sizes"].get(node)
        if got and node in found["w"].lines:
            self.write(_resize(self._text, node, float(got.wp)))

    # -- cronograma
    @Slot(int, int)
    def draw(self, row: int, slot: int) -> None:
        names = list(self._bits)
        if 0 <= row < len(names) and 0 <= slot < SLOTS:
            b = self._bits[names[row]]
            self._bits = {**self._bits, names[row]: b[:slot] + ("1" if b[slot] == "0" else "0") + b[slot + 1:]}
            self.changed.emit()

    @Property("QVariant", notify=changed)
    def waves(self) -> dict:
        if self._found is None or self._section not in ("waves", "delay"):
            return {"rows": []}
        c = self._found["w"].circuit
        if self._section == "delay" or not c.entradas:
            return self._ring_waves()
        seen: dict[str, str] = dict.fromkeys(c.nodos, "")
        v: dict | None = None
        for k in range(SLOTS):
            got = R.evaluar(c, {x: int(b[k]) for x, b in self._bits.items()}, v)
            v = got.valores
            for x in c.nodos:
                seen[x] += str(v[x])
        rows = [{"name": x, "tone": "input", "runs": _runs(b)} for x, b in self._bits.items()] + [{"name": x, "tone": "made", "runs": _runs(b)} for x, b in seen.items()]
        return {"rows": rows, "start": 0.0, "end": float(SLOTS), "total": float(SLOTS), "step": 1.0, "lines": [float(k) for k in range(SLOTS + 1)], "ticks": [[float(k), str(k)] for k in range(0, SLOTS + 1, 2)], "marks": [], "lates": []}

    def _ring(self) -> R.Oscilacion | None:
        return R.oscila(self._found["w"].circuit, self._found["d"], self._pair[1])

    def _turns_with(self, s: R.Estado) -> R.Oscilacion | None:
        if s.estable and "X" not in s.valores.values():
            return None
        c = self._found["w"].circuit
        return R.oscila(c, self._found["d"], {x: s.valores[x] for x in c.entradas})

    def _ring_waves(self) -> dict:
        """Dos vueltas de la oscilación."""
        o = self._ring()
        if o is None:
            return {"rows": []}
        T = float(o.periodo)
        rows = []
        for x, v in o.valores.items():
            cuts, value = [0.0], v
            runs = []
            for t, y in [(float(t) + k * T, y) for k in (0, 1) for t, n, y, _r in o.cambios if n == x]:
                if y != value:
                    if t > cuts[-1]:
                        runs.append([cuts[-1] / T, t / T, str(value)])
                    cuts.append(t)
                    value = y
            if cuts[-1] < 2 * T:
                runs.append([cuts[-1] / T, 2.0, str(value)])
            rows.append({"name": x, "tone": "made", "runs": runs})
        quarter = [k / 2 for k in range(5)]
        return {"rows": rows, "start": 0.0, "end": 2.0, "total": 2.0, "step": 0.5, "lines": quarter, "ticks": [[q, C.show(o.periodo * Fraction(q), "s")] for q in quarter], "marks": [], "lates": []}

    # -- completar una red
    def _begin(self, node: str = "", net: str = "p") -> None:
        stages = [e for e in self._found["w"].circuit.elementos if isinstance(e, R.Etapa)]
        if stages:
            e = next((e for e in stages if e.salida == node), max(stages, key=lambda e: sum(1 for _ in R.hojas(e.nmos))))
            self._hand = {"node": e.salida, "net": net, "tree": None, "text": "", "said": "", "good": False, "row": -1}
            self._spot = {}

    @Slot(str, str)
    def hide(self, node: str, net: str) -> None:
        if self._found:
            self._begin(node, net)
            self.changed.emit()

    def _mine(self, tree) -> None:
        self._hand |= {"tree": tree, "text": C.said(tree) if tree else "", "said": "", "good": False, "row": -1, "shown": False}
        self.changed.emit()

    @Slot(str)
    def net(self, text: str) -> None:
        if not self._found or not self._hand:
            return
        self._spot = {}
        if not text.strip():
            self._mine(None)
            return
        try:
            self._mine(C.network(text, self._found["w"].circuit))
        except ValidationError as exc:
            self._hand |= {"text": text, "said": str(getattr(exc, "message", exc)).replace("Línea 1: ", ""), "good": False, "row": -1}
            self.changed.emit()

    @Slot(str, str)
    def add(self, how: str, gate: str) -> None:
        """Un transistor en serie (``s``) o en paralelo (``p``) con el elegido o, si no hay, con toda la red; ``x`` lo quita y ``g`` cambia su puerta."""
        h = self._hand
        if not h or not self._found or gate and gate not in {*self._found["w"].circuit.entradas, *self._found["w"].circuit.nodos}:
            return
        path = tuple(int(k) for k in self._spot["path"].split(".")) if self._spot.get("path") else ()
        if h["tree"] is None:
            tree = ("g", gate) if how != "x" else None
        else:
            tree = _change(h["tree"], path, how, gate)
        self._spot = {}
        self._mine(R.plana(tree) if tree else None)

    @Slot()
    def judge(self) -> None:
        h = self._hand
        if h and h["tree"]:
            good, text, row = C.judge(self._found["w"].circuit, h["node"], h["net"], h["tree"])
            h |= {"said": text, "good": good, "row": row}
            self.changed.emit()

    @Slot()
    def solve(self) -> None:
        h = self._hand
        if h:
            e = next(e for e in self._found["w"].circuit.elementos if e.salida == h["node"])
            self._spot = {}
            self._mine(e.nmos if h["net"] == "n" else e.pmos)
            h["said"] = "Esta es la del circuito. " + ("Es la dual de la otra: lo que allí está en serie, aquí va en paralelo." if e.pmos == R.dual(e.nmos) else "")
            self.changed.emit()

    @Slot()
    def judged(self) -> None:
        """La combinación en la que falla, en «Conmutar» con la red de quien la ha hecho."""
        h = self._hand
        if h.get("row", -1) >= 0:
            c = self._found["w"].circuit
            mine = R.Circuito(c.entradas, tuple(replace(e, **{"nmos" if h["net"] == "n" else "pmos": h["tree"]}) if e.salida == h["node"] else e for e in c.elementos))
            self._inputs = c.vector(h["row"])
            self._state = R.evaluar(mine, self._inputs)
            h["shown"] = True
            self.changed.emit()

    # -- lo que se lee
    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f = self._found
        if f is None:
            return {"ready": False}
        w, d, c = f["w"], f["d"], f["w"].circuit
        names = list(c.entradas)
        out = {"ready": True, "notes": list(w.notes), "inputs": [{"id": x, "value": self._inputs[x]} for x in names], "says": [], "states": [], "table": {}, "now": -1, "count": c.transistores,
               "facts": [{"name": o, "value": f["says"][o], "note": ""} for o in w.outs] + [{"name": "Transistores", "value": str(c.transistores), "note": f"en {len(c.elementos)} etapa{'s' if len(c.elementos) != 1 else ''}"}]}
        if self._section == "see":
            s = self._state
            ring = self._turns_with(s)
            out["states"] = [f"Con estas entradas el circuito oscila: un cambio da vueltas y cada {C.show(ring.periodo, 's')} se repite todo ({C.show(1 / ring.periodo, 'Hz')})."] if ring else [f"{x}: {_STATE[e]}." for x, e in s.estados.items() if e in _STATE] + ([] if s.estable else ["El circuito no se queda quieto: es un lazo que oscila."])
            if len(names) <= 6:
                out["table"] = {"heads": [*names, *c.nodos], "rows": [[*(str(x) for x in c.vector(m).values()), *(str(r.valores[x]) for x in c.nodos)] for m, r in enumerate(f["rows"])]}
                out["now"] = sum(self._inputs[x] << (len(names) - 1 - i) for i, x in enumerate(names))
        elif self._section == "delay":
            out |= self._delays(f)
        elif self._section == "power":
            out |= self._powers(f)
        elif self._section == "size":
            out |= self._sizes(f)
        elif self._section == "hand" and self._hand:
            h = self._hand
            out |= {"hand": {"node": h["node"], "net": h["net"], "text": h["text"], "said": h["said"], "good": h["good"], "row": h["row"], "drawn": h["tree"] is not None, "picked": bool(self._spot), "halves": [[e.salida, k, f"{t} de {e.salida}"] for e in c.elementos if isinstance(e, R.Etapa) for k, t in (("p", "PMOS"), ("n", "NMOS"))],
                             "gates": [*names, *(x for x in c.nodos if x != h["node"])]}}
        if self._section in ("delay", "power"):
            out["pair"] = [[{"id": x, "value": v[x]} for x in names] for v in self._pair]
        out["area"] = f"{C.plain(R.area(c, d))} µm²"
        return out

    def _delays(self, f: dict) -> dict:
        w, c = f["w"], f["w"].circuit
        ring = self._ring()
        if ring:
            return self._turns(f, ring)
        if R.oscila(c, f["d"], self._pair[0]):
            return {"warn": ["Con las entradas de «Antes» el circuito oscila: no hay un punto de partida desde el que medir."]}
        t = self._change()
        rows, lead = [], []
        for s in t.saltos:
            if s.por_que:
                rows.append([s.nodo, f"{s.antes} → {s.ahora}", "—", "—", "—", "—"])
                lead.append(f"{s.nodo} {_WHY[s.por_que]}.")
                continue
            k = "" if s.cuadros == 1 else f"{C.plain(s.cuadros)}·"
            rows.append([s.nodo, "sube" if s.ahora else "baja", f"{k}R = {C.show(s.r, 'Ω')}", C.show(s.c, "F"), (f"{s.causa}, " if s.causa in c.nodos else "") + C.show(s.desde, "s"), C.show(s.hasta, "s")])
        tiles = []
        for o in w.outs:
            s = t.salto(o)
            tiles.append({"name": f"Retardo de {o}", "value": C.show(s.hasta, "s") if s and not s.por_que else "no cambia" if s is None else "—", "note": C.formula(c, t, o) if s and not s.por_que else ""})
        worst = []
        for o, got in f["worst"].items():
            for up, (time, _i, _j) in sorted(got.items()):
                worst.append({"node": o, "up": up, "text": f"{o}: peor {'subida' if up else 'bajada'}, {C.show(time, 's')}"})
        out = {"tiles": tiles, "steps": rows, "warn": lead, "worst": worst, "caps": self._caps(f, [s.nodo for s in t.saltos])}
        if t.salto(w.outs[0]) is None and not rows:
            out["warn"] = ["No cambia ningún nodo entre los dos valores."]
        return out

    def _turns(self, f: dict, ring: R.Oscilacion) -> dict:
        """Una vuelta de la oscilación."""
        c, d = f["w"].circuit, f["d"]
        T, rows, power = ring.periodo, [], Fraction(0)
        for t, x, y, late in ring.cambios:
            q = R.capacidad(c, d, x).total
            rows.append([x, "sube" if y else "baja", C.show(late / q, "Ω"), C.show(q, "F"), C.show(t - late, "s"), C.show(t, "s")])
            power += y * q * d.vdd**2 / T
        one = sum(r[3] for r in ring.cambios) == T
        return {"tiles": [{"name": "Periodo", "value": C.show(T, "s"), "note": "la suma de los retardos de una vuelta" if one else ""}, {"name": "Frecuencia", "value": C.show(1 / T, "Hz"), "note": "1/T"},
                          {"name": "Potencia dinámica", "value": C.show(power, "W"), "note": "Σ C·V_DD²·f"}],
                "steps": rows, "warn": ["Con las entradas de «Después» el circuito no se queda quieto: oscila. Cada etapa cambia una vez arriba y otra abajo en cada vuelta." if one else "Con las entradas de «Después» el circuito no se queda quieto: oscila."], "worst": [], "caps": self._caps(f, list(ring.valores))}

    @staticmethod
    def _caps(f: dict, nodes: list[str]) -> list[str]:
        """De dónde sale la capacidad de cada nodo."""
        out = []
        for x in nodes:
            q = R.capacidad(f["w"].circuit, f["d"], x)
            parts = [f"{k} {'NMOS' if t == 'n' else 'PMOS'} de {e} ({C.show(v, 'F')})" for e, t, k, v in q.puertas] + ([f"la carga ({C.show(q.carga, 'F')})"] if q.carga else [])
            out.append(f"C_{x} = {C.show(q.total, 'F')}: " + (" + ".join(parts) if parts else "nadie cuelga de él. Ponle una carga con [C=…]") + ".")
        return out

    def _powers(self, f: dict) -> dict:
        c, d = f["w"].circuit, f["d"]
        if any(R.oscila(c, d, v) for v in self._pair):
            return {"warn": ["Con esas entradas el circuito oscila y gasta sin que cambie nada más. Lo que gasta está en Retardos."]}
        hz = C.number(self._f, "La frecuencia")
        spent = R.consumo(c, d, self._pair, hz)
        total = sum((g.potencia for g in spent), Fraction(0))
        out = {"tiles": [{"name": "Potencia dinámica", "value": C.show(total, "W"), "note": "Σ C·V_DD²·f"}, {"name": "Energía por vuelta", "value": C.show(total / hz, "J"), "note": "la que da la fuente"}],
               "spent": [[g.nodo, str(g.subidas), C.show(g.c, "F"), C.show(g.potencia, "W")] for g in spent], "warn": [] if spent else ["Ningún nodo sube al ir y volver entre los dos valores: no hay consumo dinámico."],
               "caps": self._caps(f, [g.nodo for g in spent]), "burnt": ""}
        if f["burnt"]:
            out["burnt"] = f"El peor caso, {C.show(f['burnt'][0], 'W')}"
        return out

    def _sizes(self, f: dict) -> dict:
        c, d = f["w"].circuit, f["d"]
        rows, can = [], []
        for e in c.elementos:
            s = f["sizes"].get(e.salida)
            if s is None:
                continue
            wn, wp = (R.medida(e, d, k) for k in ("wn", "wp"))
            rows.append([e.salida, C.plain(wn), C.plain(wp), C.plain(s.serie_n), C.plain(s.serie_p), C.plain(s.wp), " / ".join(C.plain(x) for x in s.como_inversor)])
            if e.salida in f["w"].lines and s.wp != wp:
                can.append(e.salida)
        return {"sizes": rows, "can": can}

    @Slot(str)
    def toTable(self, node: str) -> None:  # noqa: N802
        f = self._found
        if f and all(re.fullmatch(r"[A-Za-z]\d*", x) for x in f["w"].circuit.entradas):
            values = [r.valores[node] for r in f["rows"]]
            self.table.go("study")
            self.table.write(f"{node if re.fullmatch('[A-Za-z]', node) else 'F'} = {C.minimal(f['w'].circuit.entradas, values)}")
            self.place.go("table")

    @Slot()
    def toInverter(self) -> None:  # noqa: N802
        self.nav.go("calculator:CI-CALC-inversor-mos")


def _tree(r: R.Red) -> list:
    return [r[0], r[1]] if r[0] == "g" else [r[0], [_tree(x) for x in r[1]]]


def _runs(bits: str) -> list:
    out = []
    for k, b in enumerate(bits):
        if out and out[-1][2] == b:
            out[-1][1] = float(k + 1)
        else:
            out.append([float(k), float(k + 1), b])
    return out


def _leaves(r: R.Red, path: str = "") -> list[str]:
    return [path] if r[0] == "g" else [x for i, p in enumerate(r[1]) for x in _leaves(p, f"{path}.{i}" if path else str(i))]


def _change(r: R.Red, path: tuple[int, ...], how: str, gate: str) -> R.Red | None:
    if path and r[0] != "g":
        k, *rest = path
        parts = [_change(x, tuple(rest), how, gate) if i == k else x for i, x in enumerate(r[1])]
        parts = [x for x in parts if x is not None]
        return (r[0], tuple(parts)) if parts else None
    return None if how == "x" else ("g", gate) if how == "g" else (how, (r, ("g", gate)))


def _resize(text: str, node: str, wp: float) -> str:
    """La línea de esa señal con otro W_P; lo demás se queda como estaba."""
    out = []
    for line in re.split(r"(?<=[\n;])", text):
        m = re.match(rf"\s*{re.escape(node)}\s*=", line)
        if m:
            body = line.rstrip("\n; ")
            end = line[len(body):]
            value = f"WP={wp:.6g}"
            if "[" in body:
                body = re.sub(r"W_?P\s*=\s*[^\s,\]]+", value, body, flags=re.I) if re.search(r"W_?P\s*=", body.split("[", 1)[1], re.I) else body.rstrip("] ") + f" {value}]"
            else:
                body += f" [{value}]"
            line = body + end
        out.append(line)
    return "".join(out)


__all__ = ["CmosBridge"]

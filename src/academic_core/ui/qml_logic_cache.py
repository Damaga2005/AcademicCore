# SPDX-License-Identifier: MIT
"""El puente de «Caché y páginas» (``logiccache``), dentro de «Estados»: la caché, la traducción de direcciones, qué página se quita y la práctica.

Las cuentas son de ``application.logic_cache`` y ``logic_paging``. Son cortas: se hacen al momento."""

from __future__ import annotations

import json
from dataclasses import asdict, replace
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import QObject, Property, Signal, Slot

from academic_core.application import logic_cache as C
from academic_core.application import logic_cache_drill as T
from academic_core.application import logic_paging as V
from academic_core.application.logic_memory import size_of, size_text
from academic_core.application.logic_states import failure
from academic_core.errors import AcademicCoreError, ValidationError

from . import state_store

KEY = "digital/cache"
PARTS = (("cache", "Caché"), ("space", "Direcciones virtuales"), ("swap", "Qué página se quita"), ("walk", "Recorrer la tabla"))
_SETS = 16                                                  # los conjuntos que se dibujan si hay más


def _num(v, digits: int = 3) -> str:
    return format(Decimal(f"{v:.{digits}f}").normalize(), "f").replace(".", ",")


def _time(text: str, what: str) -> Decimal:
    try:
        v = Decimal(text.strip().replace(",", "."))
    except InvalidOperation:
        v = Decimal(-1)
    if not v.is_finite() or not 0 <= v <= 10**9:
        raise ValidationError(f"{what}: escribe un número, como 2 o 0,5.")
    return v


class LogicCacheBridge(QObject):
    changed = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._part = "cache"
        self._cache, self._asked = C.EXAMPLES[0][1], C.EXAMPLES[0][2]
        self._space, self._wanted = V.SPACES[0][1], V.SPACES[0][2]
        self._refs, self._frames, self._rule = V.STRINGS[0][1], V.STRINGS[0][2], "fifo"
        self._times = {"hit": "1", "miss": "20", "swap": "1", "tlb": "1", "memory": "100", "entry": "4"}
        self._size = {"size": "", "line": "", "page": ""}   # lo escrito, si no se ha podido usar
        self._rows = {"cache": 0, "space": 0, "swap": 0, "walk": 0}
        self._kind, self._seed = "", 0
        self._task: T.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        try:
            self._load(json.loads(str(state_store.shell_settings().value(KEY, ""))))
        except (KeyError, TypeError, ValueError):
            pass
        self._work()

    # -- guardar
    def _load(self, d: dict) -> None:
        c, s = C.Cache(**d["cache"]), V.Space(**d["space"])
        C.check(c)
        V.check(s)
        if d["part"] in dict(PARTS) and c.policy in dict(C.POLICIES) and c.write in dict(C.WRITES) and d["rule"] in dict(V.RULES) and 1 <= int(d["frames"]) <= V.MAX_FRAMES:
            self._part, self._cache, self._space, self._rule, self._frames = d["part"], c, s, d["rule"], int(d["frames"])
            self._asked, self._wanted, self._refs = str(d["asked"]), str(d["wanted"]), str(d["refs"])
            self._times |= {k: str(v) for k, v in d["times"].items() if k in self._times}

    def _save(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"part": self._part, "cache": asdict(self._cache), "asked": self._asked, "space": asdict(self._space), "wanted": self._wanted, "refs": self._refs, "frames": self._frames, "rule": self._rule, "times": self._times}, ensure_ascii=False))

    # -- calcular
    def _work(self) -> None:
        self._wrong = {"cache": "", "space": "", "swap": "", "walk": "", "times": ""}

        def ask(part: str, fn):
            try:
                return fn()
            except (AcademicCoreError, ValueError) as exc:
                self._wrong[part] = failure(exc)
                return None
        self._run = ask("cache", lambda: C.run(self._cache, C.read(self._asked)))
        self._others = C.others(self._cache, C.read(self._asked)) if self._run else []
        self._rescued = C.rescued(self._cache, C.read(self._asked)) if self._run and self._cache.victim else []
        self._looks = ask("space", lambda: V.translate(self._space, V.pages(self._wanted))) or ()
        self._steps = ask("swap", lambda: V.replace_pages(V.pages(self._refs), self._frames, self._rule)) or ()
        self._table = V.compare(V.pages(self._refs)) if self._steps else []
        names = {"hit": "Acierto", "miss": "Fallo", "swap": "Cambio con la víctima", "tlb": "TLB", "memory": "Memoria", "entry": "Entrada"}
        self._given = ask("times", lambda: {k: _time(v, names[k]) for k, v in self._times.items()}) or {}
        for part, turns in (("cache", self._run.turns if self._run else ()), ("space", self._looks), ("swap", self._steps)):
            self._rows[part] = max(0, min(self._rows[part], len(turns) - 1))

    def _renew(self) -> None:
        self._save()
        self._work()
        self.changed.emit()

    # -- lo que se toca
    @Slot(str)
    def go(self, part: str) -> None:
        if part in dict(PARTS):
            self._part = part
            self._save()
            self.changed.emit()

    @Slot(int)
    def example(self, i: int) -> None:
        if self._part == "walk":
            return
        self._size = dict.fromkeys(self._size, "")
        if self._part == "cache":
            _n, self._cache, self._asked = C.EXAMPLES[i]
        elif self._part == "space":
            _n, self._space, self._wanted = V.SPACES[i]
        else:
            _n, self._refs, self._frames = V.STRINGS[i]
        self._rows[self._part] = 0
        self._renew()

    def _try(self, what: str, text: str, fn) -> None:
        """Lo que no vale se dice y se queda escrito, con la caché o el espacio de antes."""
        try:
            fn()
        except (AcademicCoreError, ValueError) as exc:
            if what in self._size:
                self._size[what] = text
            self._work()
            self._wrong[self._part] = failure(exc)
            self.changed.emit()
            return
        if what in self._size:
            self._size[what] = ""
        self._renew()

    @Slot(str, str)
    def put(self, what: str, text: str) -> None:
        """Un campo de la caché, del espacio o un tiempo."""
        def cache(**kw) -> None:
            new = replace(self._cache, **kw)
            most = new.size // new.line if new.size >= new.line else 1
            self._cache = C.check(replace(new, ways=min(new.ways, most)))

        def space(**kw) -> None:
            self._space = V.check(replace(self._space, **kw))
        acts = {
            "size": lambda: cache(size=size_of(text, "Tamaño")), "line": lambda: cache(line=size_of(text, "Línea")), "ways": lambda: cache(ways=int(text)), "policy": lambda: cache(policy=text), "write": lambda: cache(write=text),
            "allocate": lambda: cache(allocate=text == "1"), "bits": lambda: cache(bits=int(text)), "unit": lambda: cache(unit=int(text)), "victim": lambda: cache(victim=int(text)), "page": lambda: space(page=size_of(text, "Página")), "virtual": lambda: space(virtual=int(text)),
            "physical": lambda: space(physical=int(text)), "tlb": lambda: space(tlb=int(text)), "tlbPolicy": lambda: space(policy=text), "table": lambda: space(table=text)}
        if what in acts:
            self._try(what, text, acts[what])

    @Slot(str, str)
    def write(self, what: str, text: str) -> None:
        if what == "asked":
            self._asked = text
        elif what == "wanted":
            self._wanted = text
        elif what == "refs":
            self._refs = text
        self._renew()

    @Slot(str, str)
    def time(self, what: str, text: str) -> None:
        if what in self._times:
            self._times[what] = text.strip()
            self._renew()

    @Slot(int)
    def frames(self, n: int) -> None:
        if 1 <= n <= V.MAX_FRAMES:
            self._frames = n
            self._renew()

    @Slot(str)
    def rule(self, rule: str) -> None:
        if rule in dict(V.RULES):
            self._rule = rule
            self._renew()

    @Slot(int)
    def look(self, i: int) -> None:
        n = len({"cache": self._run.turns if self._run else (), "space": self._looks, "swap": self._steps}.get(self._part, ()))
        if n:
            self._rows[self._part] = i % n
            self.changed.emit()

    @Slot()
    def swapPages(self) -> None:  # noqa: N802
        """Las páginas de esas direcciones, a «Qué página se quita»."""
        if self._looks:
            self._refs, self._part, self._rows["swap"] = ", ".join(str(k.page) for k in self._looks), "swap", 0
            self._renew()

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(T.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = T.task(self._kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        if self._task is not None:
            self._mine = text
            try:
                self._verdict = T.judge(text, self._task)
            except AcademicCoreError as exc:
                self._verdict = (False, failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        pick = lambda pairs: [{"id": k, "text": t} for k, t in pairs]  # noqa: E731
        given = {"cache": C.EXAMPLES, "space": V.SPACES, "swap": V.STRINGS}.get(self._part, ())
        now = {"cache": lambda e: e[1:] == (self._cache, self._asked), "space": lambda e: e[1:] == (self._space, self._wanted), "swap": lambda e: e[1:] == (self._refs, self._frames)}.get(self._part)
        c, s = self._cache, self._space
        most = c.size // c.line
        return {"part": self._part, "parts": pick(PARTS), "examples": [e[0] for e in given], "example": next((i for i, e in enumerate(given) if now(e)), -1), "wrong": self._wrong[self._part], "timesWrong": self._wrong["times"], "times": dict(self._times),
                "cache": {"size": self._size["size"] or size_text(c.size), "line": self._size["line"] or size_text(c.line), "ways": str(c.ways), "allWays": [{"id": str(1 << k), "text": "1 (directa)" if not k else f"{1 << k} (cualquiera)" if 1 << k == most else str(1 << k)} for k in range(most.bit_length())],
                          "policy": c.policy, "policies": pick(C.POLICIES), "write": c.write, "writes": pick(C.WRITES), "allocate": c.allocate, "bits": str(c.bits), "allBits": pick([(str(k), str(k)) for k in range(max(1, c.bits - c.fields[0]), C.MAX_BITS + 1)]),
                          "unit": str(c.unit), "units": pick([("1", "1 byte"), ("2", "2 bytes"), ("4", "4 bytes"), ("8", "8 bytes")]), "asked": self._asked,
                          "victim": str(c.victim), "victims": pick([(str(k), "no hay" if not k else "1 línea" if k == 1 else f"{k} líneas") for k in C.VICTIMS])},
                "space": {"page": self._size["page"] or size_text(s.page), "virtual": str(s.virtual), "physical": str(s.physical), "allBits": pick([(str(k), str(k)) for k in range(s.low + 1, 65)]), "tlb": str(s.tlb), "tlbs": pick([(str(k), str(k)) for k in range(1, 17)]),
                          "policy": s.policy, "table": s.table, "wanted": self._wanted},
                "swap": {"refs": self._refs, "frames": str(self._frames), "allFrames": pick([(str(k), str(k)) for k in range(1, V.MAX_FRAMES + 1)]), "rule": self._rule, "rules": pick(V.RULES)}}

    @Property("QVariant", notify=changed)
    def cache(self) -> dict:
        r, c = self._run, self._cache
        if r is None:
            return {"ready": False}
        k = self._rows["cache"]
        t = r.turns[k]
        held: dict[int, tuple] = {}
        for x in r.turns[:k + 1]:
            held[x.index] = x.after
        shown = list(range(c.sets)) if c.sets <= _SETS else sorted({x.index for x in r.turns})[:_SETS]
        if t.index not in shown:
            shown = sorted([*shown[:-1], t.index])
        room = [{"set": str(i), "here": i == t.index, "ways": [{"tag": f"{s.tag:X}" if s else "", "dirty": bool(s and s.dirty), "next": bool(s and c.ways > 1 and s.age == 0 and None not in held[i]), "here": i == t.index and w == t.way, "hit": t.hit} for w, s in enumerate(held.get(i, (None,) * c.ways))]} for i in shown]
        n, why = len(r.turns), {w: sum(x.why == w for x in r.turns) for w in C.WHY}
        data, total = C.storage(c)
        fields = [{"name": x, "bits": b, "text": v} for x, b, v in zip(("Etiqueta", "Línea" if c.ways == 1 else "Conjunto", "Posición"), c.fields, C.split(c, t.where), strict=True) if b]
        writes = any(x.write for x in r.turns)
        out = {"ready": True, "row": k, "said": f"{'Escribir' if t.write else 'Leer'} 0x{t.where:X}. {C.told(c, t)}", "hit": t.hit, "fields": fields, "room": room, "ways": c.ways, "few": f"Se ven {len(shown)} de {c.sets}: los que se usan." if len(shown) < c.sets else "",
               "rows": [[str(i), ("E " if x.write else "") + f"0x{x.where:X}", f"{x.tag:X}", str(x.index), "acierto" if x.hit else "víctima" if x.saved else C.WHY[x.why], "–" if x.out is None else f"{x.out:X}" + (" y copia" + (f" la {x.gone:X}" if c.victim else "") if x.back else "")] for i, x in enumerate(r.turns, 1)],
               "setName": "Línea" if c.ways == 1 else "Conjunto",
               "facts": [{"name": "Aciertos", "value": f"{r.hits} de {n}", "note": f"{_num(Decimal(100) * r.hits / n, 1)} %"}, {"name": "Fallos", "value": str(r.misses), "note": ", ".join(f"{v} {C.WHY[w]}" for w, v in why.items() if v)}, *([{"name": "Los salva la víctima", "value": str(r.saved), "note": f"{r.far} {'va' if r.far == 1 else 'van'} a la memoria"}] if c.victim else [])],
               "victim": [{"tag": f"{x.block:X}", "dirty": x.dirty, "new": i == len(t.held) - 1 and t.out is not None} for i, x in enumerate(t.held)] + [{"tag": "", "dirty": False, "new": False}] * (c.victim - len(t.held)),
               "traffic": f"De la memoria se {'trae 1 línea' if r.fetched == 1 else f'traen {r.fetched} líneas'}" + (f", se devuelven {r.returned} y van {r.through} escrituras directas." if writes else "."),
               "storage": f"Para guardar {size_text(c.size)} bytes{f' y los {size_text(c.victim * c.line)} de la víctima' if c.victim else ''} hacen falta {total} bits, {total - data} más que los datos: en cada línea, la etiqueta ({c.fields[0]}), si vale (1)" + (" y si ha cambiado (1)." if c.write == "back" else ".") + (f" En la víctima la etiqueta es de {c.fields[0] + c.fields[1]}: la línea entera." if c.victim else ""),
               "others": [], "rescued": [], "average": ""}
        if self._given:
            hit, miss, swap = (self._given[x] for x in ("hit", "miss", "swap"))
            out["average"] = f"{_num(hit)} + {r.far}/{n} · {_num(miss)}" + (f" + {r.saved}/{n} · {_num(swap)}" if c.victim else "") + f" = {_num(C.average(r, hit, miss, swap), 2)} de media"
            out["rescued"] = [["no hay" if not d.victim else str(d.victim), str(x.far), _num(C.average(x, hit, miss, swap), 2)] for d, x in self._rescued]
            out["kept"] = C.VICTIMS.index(c.victim)
            out["others"] = [["1, directa" if d.ways == 1 else f"{d.ways}, cualquiera" if d.sets == 1 else str(d.ways), str(x.far), _num(C.average(x, hit, miss, swap), 2)] for d, x in self._others]
            out["other"] = next((i for i, (d, _x) in enumerate(self._others) if d.ways == c.ways), -1)
        return out

    @Property("QVariant", notify=changed)
    def space(self) -> dict:
        s = self._space
        if not self._looks:
            return {"ready": False}
        k = self._looks[self._rows["space"]]
        fault = k.frame is None
        fine = [x for x in self._looks if x.frame is not None]
        out = {"ready": True, "row": self._rows["space"], "said": V.told(s, k), "fault": fault,
               "from": [{"name": "Página", "bits": s.virtual - s.low, "text": f"{k.page:0{s.virtual - s.low}b}"}, {"name": "Posición", "bits": s.low, "text": f"{k.low:0{s.low}b}"}],
               "to": [] if fault else [{"name": "Marco", "bits": s.physical - s.low, "text": f"{k.frame:0{s.physical - s.low}b}"}, {"name": "Posición", "bits": s.low, "text": f"{k.low:0{s.low}b}"}],
               "held": [{"text": f"{p} → {f}", "here": p == k.page} for p, f in k.held], "free": s.tlb - len(k.held),
               "rows": [[f"0x{x.where:X}", str(x.page), "sí" if x.tlb else "no", "fallo" if x.frame is None else str(x.frame), "–" if x.real is None else f"0x{x.real:X}"] for x in self._looks],
               "facts": [{"name": "Aciertos en la TLB", "value": f"{sum(x.tlb for x in self._looks)} de {len(self._looks)}", "note": ""}, {"name": "Fallos de página", "value": str(len(self._looks) - len(fine)), "note": ""}], "average": "", "size": "", "levels": ""}
        if self._given:
            tlb, memory, entry = self._given["tlb"], self._given["memory"], int(self._given["entry"])
            mean = V.average(self._looks, tlb, memory)
            miss = sum(not x.tlb for x in fine)
            if mean is not None:
                out["average"] = f"{_num(tlb)} + {_num(memory)} + {miss}/{len(fine)} · {_num(memory)} = {_num(mean, 2)} de media, sin contar los fallos de página"
            if entry:
                n, size = V.table_size(s, entry)
                out["size"] = f"Hay {size_text(n)} páginas. Con {entry} bytes por entrada, la tabla de un nivel ocupa {size_text(size)} bytes por programa."
                try:
                    split = V.levels(s, entry)
                    if len(split) > 1:
                        out["levels"] = f"Partida en trozos de una página salen {len(split)} niveles, con {' + '.join(map(str, split))} bits, y {s.low} de posición."
                except ValidationError:
                    pass
        return out

    @Property("QVariant", notify=changed)
    def swap(self) -> dict:
        if not self._steps:
            return {"ready": False}
        k = self._rows["swap"]
        s = self._steps[k]
        said = f"Se pide la {s.page}: " + ("ya está." if not s.fault else "no está. " + ("Hay un marco libre." if s.out is None else f"Se quita la {s.out}, {self._reason(k)}."))
        table = self._table
        short = {"fifo": "FIFO", "lru": "LRU", "opt": "Óptimo", "clock": "Reloj"}
        odd = [(r, n) for r, n in V.odd(table)]
        return {"ready": True, "row": k, "said": said, "faults": sum(x.fault for x in self._steps), "total": len(self._steps),
                "columns": [{"page": str(x.page), "fault": x.fault, "frames": [{"text": "" if p is None else str(p), "new": x.fault and p == x.page, "used": bool(x.used and x.used[i]), "hand": x.hand == i} for i, p in enumerate(x.frames)]} for x in self._steps],
                "heads": ["Marcos", *short.values()], "table": [[str(n), *(str(got[r]) for r in short)] for n, got in table], "now": next((i for i, (n, _g) in enumerate(table) if n == self._frames), -1),
                "odd": f"Con {short[odd[0][0]]}, {odd[0][1]} marcos dan más fallos que {odd[0][1] - 1}: es la anomalía de Bélády. A LRU y al óptimo no les pasa." if odd else "", "clock": self._rule == "clock"}

    def _reason(self, k: int) -> str:
        gone, before = self._steps[k].out, [x.page for x in self._steps[:k]]
        later = [x.page for x in self._steps[k + 1:]]
        if self._rule == "fifo":
            return "que es la que lleva más tiempo dentro"
        if self._rule == "lru":
            return f"que no se pide desde el paso {len(before) - before[::-1].index(gone)}"
        if self._rule == "opt":
            return f"que no se vuelve a pedir hasta el paso {k + 2 + later.index(gone)}" if gone in later else "que ya no se vuelve a pedir"
        return "la primera que encuentra el reloj sin usar desde la última vuelta"

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in T.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": list(t.given) if t else [], "hint": T.HINTS.get(self._kind, ""), "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]), "steps": list(t.steps) if t and self._shown else [], "shown": self._shown}


__all__ = ["LogicCacheBridge", "PARTS"]

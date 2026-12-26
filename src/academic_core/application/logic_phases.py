# SPDX-License-Identifier: MIT
"""Tiempos con latches y con varios relojes: quién toma prestado, qué ventana captura cada dato, periodos que valen y margen de cada bloque (UI-11).

El análisis es de ``domain.digital.seq.sta``. Aquí se escribe el circuito, se busca por qué piezas pasa cada camino, se sigue
un dato ventana a ventana y se prepara lo que se dibuja."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from types import SimpleNamespace

from academic_core.application.digital_seq import red_sta_de_esquema, red_sta_de_texto
from academic_core.application.logic_states import failure
from academic_core.application.logic_timing import _NAME, feeds, number, picture, rate, say, trail
from academic_core.domain.digital.seq import sta as S
from academic_core.errors import ValidationError

MAX_PARTS, MAX_STEPS = 40, 24
KINDS = (("up", "Biestable ↑"), ("down", "Biestable ↓"), ("high", "Latch con 1"), ("low", "Latch con 0"), ("rise", "Latch, pulso ↑"), ("fall", "Latch, pulso ↓"))
TIMES = {"ff": (("tcd", "t_cq mín."), ("tpd", "t_cq máx."), ("ts", "Setup"), ("th", "Hold")),
         "latch": (("tcd", "t_cq mín."), ("tpd", "t_cq máx."), ("tcdq", "t_dq mín."), ("tpdq", "t_dq máx."), ("ts", "Setup"), ("th", "Hold"))}
TIMES["pulse"] = (*TIMES["latch"], ("pulso", "Pulso"))
_FAMILY = {"high": "latch", "low": "latch", "rise": "pulse", "fall": "pulse"}
_EXTRA = {"down": " flanco=desc", "low": " nivel=bajo", "fall": " nivel=bajo"}
_BACK = {"asc": "up", "desc": "down", "alto": "high", "bajo": "low"}
_BACK_PULSE = {"alto": "rise", "bajo": "fall"}


def family(kind: str) -> str:
    return _FAMILY.get(kind, "ff")


def _dot(v: str) -> str:
    return v.strip().replace(",", ".").replace("−", "-")


def _plain(v: Fraction) -> str:
    return S.texto(v).replace(".", ",")


# -- el circuito que se escribe ---------------------------------------------------------------
@dataclass
class Net:
    clocks: list[list[str]] = field(default_factory=list)   # nombre, periodo, cuándo sube, cuándo baja
    parts: list[list[str]] = field(default_factory=list)    # nombre, de dónde le llega, qué es, reloj
    logic: list[list[str]] = field(default_factory=list)    # nombre, de dónde le llega, mínimo, máximo
    ins: list[list[str]] = field(default_factory=list)      # nombre, reloj, flanco, mínimo, máximo
    outs: list[list[str]] = field(default_factory=list)     # nombre, de dónde sale, reloj, flanco, mínimo, máximo
    times: dict[str, list[str]] = field(default_factory=lambda: {"ff": ["35", "50", "65", "30"], "latch": ["35", "50", "35", "40", "25", "30"], "pulse": ["35", "50", "35", "40", "25", "30", "80"]})
    own: dict[str, list[str]] = field(default_factory=dict)  # los que no usan los tiempos comunes
    skew: str = "0"

    def copy(self) -> Net:
        rows = ([list(r) for r in part] for part in (self.clocks, self.parts, self.logic, self.ins, self.outs))
        return Net(*rows, {k: list(v) for k, v in self.times.items()}, {k: list(v) for k, v in self.own.items()}, self.skew)

    @property
    def fed(self) -> list[list[str]]:
        """Las filas a las que les llega algo."""
        return [*self.parts, *self.logic, *self.outs]

    @property
    def names(self) -> list[str]:
        return [r[0] for r in (*self.clocks, *self.fed, *self.ins)]

    def free(self) -> list[str]:
        """Las entradas de las que no se sabe cuándo cambian."""
        have = set(self.names)
        return list(dict.fromkeys(x for r in self.fed for x in feeds(r[1]) if x not in have))

    def text(self) -> str:
        lines = [f"reloj {n} periodo={_dot(p)} subida={_dot(a)} bajada={_dot(b)}" for n, p, a, b in self.clocks]
        if _dot(self.skew or "0") not in ("", "0"):
            lines.append(f"incertidumbre {_dot(self.skew)}")
        for n, _x, kind, clock in self.parts:
            fam = family(kind)
            vals = " ".join(f"{k}={_dot(v)}" for (k, _t), v in zip(TIMES[fam], self.own.get(n) or self.times[fam], strict=True))
            lines.append(f"{'ff' if fam == 'ff' else 'latch'} {n} {vals} reloj={clock}{_EXTRA.get(kind, '')}")
        lines += [f"comb {n} tcd={_dot(a)} tpd={_dot(b)}" for n, _x, a, b in self.logic]
        lines += [f"entrada {n} reloj={c} min={_dot(a)} max={_dot(b)}{' flanco=desc' if e == 'down' else ''}" for n, c, e, a, b in self.ins]
        lines += [f"salida {n} reloj={c} max={_dot(b)} min={_dot(a)}{' flanco=desc' if e == 'down' else ''}" for n, _x, c, e, a, b in self.outs]
        if self.free():
            lines.append(f"entradas: {' '.join(self.free())}")
        return "\n".join([*lines, *(f"{x} -> {r[0]}" for r in self.fed for x in feeds(r[1]))])

    def network(self) -> S.RedSTA:
        if not self.clocks:
            raise ValidationError("Hace falta al menos un reloj.")
        if not self.parts:
            raise ValidationError("Añade un biestable o un latch: los tiempos se miden entre ellos.")
        if len(self.fed) + len(self.ins) > MAX_PARTS:
            raise ValidationError(f"Aquí caben {MAX_PARTS} piezas.")
        for n in self.names:
            if self.names.count(n) > 1:
                raise ValidationError(f"Hay dos cosas que se llaman {n}.")
        clocks = [r[0] for r in self.clocks]
        for n, c in [*((r[0], r[3]) for r in self.parts), *((r[0], r[1]) for r in self.ins), *((r[0], r[2]) for r in self.outs)]:
            if c not in clocks:
                raise ValidationError(f"{n}: no hay ningún reloj que se llame {c or '«»'}.")
        for r in self.fed:
            if not feeds(r[1]):
                raise ValidationError(f"Falta de dónde le llega la señal a {r[0]}.")
            for x in feeds(r[1]):
                if x in clocks:
                    raise ValidationError(f"{r[0]}: {x} es un reloj, y aquí van datos.")
                if x in {o[0] for o in self.outs}:
                    raise ValidationError(f"{x} es una salida: no puede alimentar a {r[0]}.")
        try:
            return red_sta_de_texto(self.text())
        except ValidationError as exc:
            raise ValidationError(_unlined(failure(exc))) from exc


def _unlined(text: str) -> str:
    """Las casillas no tienen líneas: se quita «línea 3: »."""
    head, dot, rest = text.partition(": ")
    text = rest if dot and head.lower().startswith("línea ") else text
    return text[:1].upper() + text[1:]


def read(text: str) -> Net:
    return _net(red_sta_de_texto(text))


def _net(red: S.RedSTA) -> Net:
    net = Net([[r.nombre, *(_plain(v) for v in (r.periodo, r.subida, r.bajada))] for r in red.relojes.values()], skew=_plain(red.incertidumbre))
    seen: dict[str, list[str]] = {}
    for n, e in red.elementos.items():
        start = " ".join(red.preds[n])
        if e.tipo == "comb":
            net.logic.append([n, start, _plain(e.tcd), _plain(e.tpd)])
        elif e.tipo == "ent":
            net.ins.append([n, e.reloj, _BACK[e.modo], _plain(e.tcd), _plain(e.tpd)])
        elif e.tipo == "sal":
            net.outs.append([n, start, e.reloj, _BACK[e.modo], _plain(-e.th), _plain(e.ts)])
        else:
            kind = (_BACK if e.pulso is None else _BACK_PULSE)[e.modo]
            net.parts.append([n, start, kind, e.reloj])
            mine = [_plain(getattr(e, k)) for k, _t in TIMES[family(kind)]]
            if seen.setdefault(family(kind), mine) != mine:
                net.own[n] = mine
    net.times |= seen
    return net


def from_design(design, period: str = "10", gate: str = "1", setup: str = "0.5", hold: str = "0.2") -> Net:
    """El logigrama, con sus latches y todos sus relojes. Los relojes suben en 0 y bajan a medio periodo."""
    red = red_sta_de_esquema(design, str(number(period, "Periodo")), *(str(number(x, w)) for x, w in ((setup, "Setup"), (hold, "Hold"))), retardo=str(number(gate, "Retardo de puerta")))
    net = _net(red)
    clean = {n: "_".join(_NAME.findall(n)) or "P" for n in [*net.names, *net.free()]}
    for rows in (net.clocks, net.parts, net.logic):
        for r in rows:
            r[0] = clean[r[0]]
    for r in net.fed:
        r[1] = " ".join(clean[x] for x in feeds(r[1]))
    for r in net.parts:
        r[3] = clean[r[3]]
    return net


# -- estudiarlo -------------------------------------------------------------------------------
Term = tuple[str, Fraction]


@dataclass(frozen=True)
class Window:
    """Un dato que sale en una ventana y se captura en otra."""

    launch: Fraction
    close: Fraction                                         # el cierre contra el que se mira
    slack: Fraction


@dataclass(frozen=True)
class Pair:
    start: str
    end: str
    slow: tuple[str, ...]
    fast: tuple[str, ...]
    setup: Fraction
    hold: Fraction
    setup_terms: tuple[Term, ...]                           # suman cuándo tendría que estar quieto lo que llega, menos lo que sobra
    hold_terms: tuple[Term, ...]
    late: Fraction                                          # cuándo llega como tarde, en la peor ventana
    close: Fraction
    early: Fraction                                         # cuándo cambia como pronto
    held: Fraction                                          # el cierre anterior
    launch: Fraction
    early_launch: Fraction
    setups: tuple[Window, ...]
    holds: tuple[Window, ...]
    needs: Fraction                                         # lo menos que tiene que tardar la lógica de por medio para el hold


@dataclass(frozen=True)
class Loan:
    """Lo que toma prestado un latch: cuánto llega el dato después de abrirse."""

    name: str
    opens: Fraction
    arrives: Fraction | None
    borrowed: Fraction
    most: Fraction


@dataclass(frozen=True)
class Study:
    net: Net
    red: S.RedSTA
    scale: Fraction
    period: Fraction                                        # el del primer reloj, con el que se ha mirado
    settles: bool                                           # hay solución: ningún lazo de latches es demasiado lento
    races: bool                                             # no la hay a ningún periodo: el dato da la vuelta con el latch aún abierto
    pairs: tuple[Pair, ...]
    loans: tuple[Loan, ...]
    least: Fraction | None                                  # periodos que valen
    most: Fraction | None
    margins: tuple[tuple[str, Fraction | None], ...]        # bloque → cuánto puede tardar de más
    risky: tuple[S.PuntoMetaestable, ...]

    @property
    def good(self) -> bool:
        return self.in_time and all(p.hold >= 0 for p in self.pairs)

    @property
    def in_time(self) -> bool:
        """Todos los datos llegan antes del setup, se mantengan luego o no."""
        return self.settles and all(p.setup >= 0 for p in self.pairs)


def study(net: Net, period: str = "") -> Study:
    red = net.network()
    want = _exact(number(period, "Periodo")) if period.strip() else red.periodo
    if want <= 0:
        raise ValidationError("El periodo tiene que ser mayor que 0.")
    scale = want / red.periodo
    rep = S.analizar(red, scale)
    if rep.pulsos_largos:
        n = rep.pulsos_largos[0]
        raise ValidationError(f"Con ese periodo, el pulso de {n} ({show(red.elementos[n].pulso)}) dura más que el de su reloj ({show(S.periodo_de(red, n, scale))}).")
    ways = _parts(red)
    pairs, loans = [], []
    if rep.converge:
        routes = S.caminos(red)
        for a, b in zip(rep.setup, rep.hold, strict=True):
            pairs.append(_pair(red, ways, routes, rep, a, b, scale))
        for n, e in red.elementos.items():
            if e.tipo == "latch":
                o, c = S.ventana(red, n, scale)
                loans.append(Loan(n, o, rep.llegada[n], rep.prestamo[n], c - o - e.ts))
    pairs.sort(key=lambda p: min(p.setup, p.hold))
    fit = S.periodo_exacto(red)
    in_time = rep.converge and all(p.setup >= 0 for p in pairs)
    return Study(net, red, scale, want, rep.converge, not rep.converge and not S.analizar(red, scale * 10**9).converge, tuple(pairs), tuple(loans), fit.minimo, fit.maximo, _margins(red, scale) if in_time else (), tuple(S.puntos_de_metaestabilidad(red)))


def _exact(v: Decimal) -> Fraction:
    return Fraction(v)


def _parts(red: S.RedSTA) -> SimpleNamespace:
    """La red, como la entiende el buscador de caminos de «Tiempos»."""
    return SimpleNamespace(componentes=red.elementos, preds=red.preds, orden=red.orden)


def _terms(red, names, slow: bool) -> list[Term]:
    return [(c, red.elementos[c].tpd if slow else red.elementos[c].tcd) for c in names]


def _pair(red, ways, routes, rep, s: S.Par, h: S.Par, scale) -> Pair:
    i, j = s.origen, s.destino
    a, b = red.elementos[i], red.elementos[j]
    slow, fast = trail(ways, i, j, True), trail(ways, i, j, False)
    short, long = routes[j][i]
    u = red.incertidumbre if i != j else Fraction(0)
    q = rep.salidas[(i, s.ventana_origen)]
    word = {"ent": f"{i}, máx."}.get(a.tipo, f"t_cq de {i}")
    st: list[Term] = [(f"abre {i}" if a.tipo == "latch" else f"flanco de {i}", s.lanzamiento)]
    if a.tipo == "latch" and q > s.lanzamiento + a.tpd:
        st += [("llega tarde", q - a.tpdq - s.lanzamiento), (f"t_dq de {i}", a.tpdq)]
    else:
        st.append((word, a.tpd))
    st += [*_terms(red, slow, True), (f"setup de {j}" if b.tipo != "sal" else f"{j}, máx.", b.ts), ("desfase", u)]
    quick = min(a.tcd, a.tcdq) if a.tipo == "latch" else a.tcd
    ht = [(f"abre {i}" if a.tipo == "latch" else f"flanco de {i}", h.lanzamiento), ({"ent": f"{i}, mín."}.get(a.tipo, f"t_dq de {i}" if quick < a.tcd else f"t_cq de {i}"), quick), *_terms(red, fast, False), (f"hold de {j}" if b.tipo != "sal" else f"{j}, mín.", -b.th), ("desfase", -u)]
    keep = lambda ts: tuple(t for k, t in enumerate(ts) if t[1] or not k)  # noqa: E731
    mine = lambda rows: tuple(Window(p.lanzamiento, p.cierre, p.holgura) for p in rows if (p.origen, p.destino) == (i, j))  # noqa: E731
    return Pair(i, j, slow, fast, s.holgura, h.holgura, keep(st), keep(ht), q + long, s.cierre, h.lanzamiento + quick + short, h.cierre, s.lanzamiento, h.lanzamiento, mine(rep.setup_ventanas), mine(rep.hold_ventanas), max(Fraction(0), short - h.holgura))


def total(p: Pair, what: str, unit: str) -> str:
    """«0 (abre L1) + 50 (t_cq de L1) + 100 (C1) + 25 (setup de L2) = 175 ps, y se cierra en 500»."""
    terms = p.setup_terms if what == "setup" else p.hold_terms
    text = "".join(f"{(' − ' if v < 0 else ' + ') if i else '−' if v < 0 else ''}{show(abs(v))} ({n})" for i, (n, v) in enumerate(terms))
    end = p.close if what == "setup" else p.held
    return f"{text} = {show(sum(v for _n, v in terms))} {unit}, y {p.end} {'se cierra' if what == 'setup' else 'se cerró'} en {show(end)}"


def show(v: Fraction) -> str:
    return say(Decimal(v.numerator) / v.denominator)


def _fits(red: S.RedSTA, scale: Fraction, block: str, more: Fraction) -> bool:
    e = red.elementos[block]
    new = S.RedSTA(red.relojes, {**red.elementos, block: S.comb(block, e.tcd, e.tpd + more)}, red.entradas, red.preds, red.orden, red.periodo, red.hiper, red.incertidumbre)
    rep = S.analizar(new, scale)
    return rep.converge and all(p.holgura >= 0 for p in rep.setup)


def _margins(red: S.RedSTA, scale: Fraction) -> tuple[tuple[str, Fraction | None], ...]:
    """Cuánto puede tardar de más cada bloque, él solo. Es exacto: las condiciones son sumas, y se comprueba a los dos lados."""
    out = []
    for n, e in red.elementos.items():
        if e.tipo != "comb":
            continue
        lo, hi = Fraction(0), red.hiper * scale + sum((x.tpd for x in red.elementos.values()), Fraction(0))
        if _fits(red, scale, n, hi):
            out.append((n, None))                           # no está en ningún camino que se mida
            continue
        while hi - lo > red.hiper * scale / (1 << 24):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _fits(red, scale, n, mid) else (lo, mid)
        best = Fraction(0) if lo == 0 and not _fits(red, scale, n, hi / 1024) else S.mas_simple(max(Fraction(0), lo - (hi - lo) / 8), hi)
        out.append((n, best if _fits(red, scale, n, best) and not _fits(red, scale, n, best + (hi - lo) / 1024) else lo))
    return tuple(sorted(out, key=lambda x: (x[1] is None, x[1] or 0)))


# -- seguir un dato ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Stop:
    name: str
    opens: Fraction
    close: Fraction
    arrives: Fraction
    borrowed: Fraction
    late: Fraction                                          # cuánto se pasa del setup; 0 si llega
    came: str


def starts(red: S.RedSTA) -> list[str]:
    """De dónde puede salir un dato: antes los biestables que los latches."""
    return [n for kind in ("ff", "ent", "latch") for n, e in red.elementos.items() if e.tipo == kind]


def follow(s: Study, start: str) -> tuple[Stop, ...]:
    """El dato que sale de ``start`` en su primera ventana, hacia donde llega más justo, hasta que no llega, lo captura un biestable o se repite."""
    red, scale = s.red, s.scale
    if start not in starts(red):
        raise ValidationError(f"No hay ningún biestable ni latch que se llame {start}.")
    routes = S.caminos(red)
    after: dict[str, list[tuple[str, Fraction]]] = {}
    for j, froms in routes.items():
        for i, (_s, long) in froms.items():
            after.setdefault(i, []).append((j, long))
    name, turn = start, 0
    q = S.ventana(red, start, scale)[0] + red.elementos[start].tpd
    out: list[Stop] = []
    while len(out) < MAX_STEPS:
        found = []
        for j, long in after.get(name, []):
            wide = S.periodo_de(red, j, scale)
            opens, _w, _k, close, _c0 = S.captura(red, name, turn, j, scale)
            o, c = S.ventana(red, j, scale)
            shift = close - c
            e = red.elementos[j]
            arrives = q + long
            u = red.incertidumbre if j != name else 0
            found.append((arrives + e.ts + u - close, j, int(shift / wide), o + shift, close, arrives))
        if not found:
            break
        over, j, k, o, close, arrives = max(found, key=lambda x: (x[0], x[1]))
        e = red.elementos[j]
        loan = max(Fraction(0), arrives - o) if e.tipo == "latch" else Fraction(0)
        out.append(Stop(j, o, close, arrives, loan, max(Fraction(0), over), name))
        if over > 0 or e.tipo != "latch":
            break
        if any(x.name == j and x.borrowed == loan for x in out[:-1]):
            break                                           # a partir de aquí se repite
        q = max(o + e.tpd, arrives + e.tpdq)
        name, turn = j, k
    return tuple(out)


# -- lo que se dibuja -------------------------------------------------------------------------
_WHEN = {"high": "= 1", "low": "= 0", "rise": "⊓ ↑", "fall": "⊓ ↓"}


def drawing(s: Study, hot: tuple[str, ...] = ()) -> dict:
    """El circuito desplegado, como en «Tiempos»."""
    red = s.red
    parts = {n: SimpleNamespace(tcd=_dec(e.tcd), tpd=_dec(e.tpd), ts=_dec(e.ts or Fraction(0)), th=_dec(e.th or Fraction(0))) for n, e in red.elementos.items()}
    seq = [[n] for n, e in red.elementos.items() if e.tipo in ("ff", "latch")]
    outs = [[n] for n, e in red.elementos.items() if e.tipo == "sal"]
    shape = SimpleNamespace(regs=seq, outs=outs, inputs=lambda: [*red.entradas, *(n for n, e in red.elementos.items() if e.tipo == "ent")])
    plot = picture(shape, SimpleNamespace(componentes=parts, preds=red.preds, orden=red.orden), hot)
    kind = {r[0]: f"{r[3]} {'↑' if r[2] == 'up' else '↓' if r[2] == 'down' else _WHEN[r[2]]}" for r in s.net.parts}
    for n in plot["nodes"]:
        if n["kind"] == "reg":
            n["sub"] = kind[n["name"]]
    return plot


def _dec(v: Fraction) -> Decimal:
    return Decimal(v.numerator) / v.denominator


def _clock(r: S.Reloj, scale: Fraction, start: Fraction, end: Fraction) -> list[list]:
    T, up, down = r.periodo * scale, r.subida * scale, r.bajada * scale
    marks = []
    k = int((start - max(up, down)) // T) - 1
    while k * T <= end + T:
        marks += [(k * T + up, "1"), (k * T + down, "0")]
        k += 1
    marks.sort()
    runs = []
    for (a, v), (b, _w) in zip(marks, marks[1:], strict=False):
        if b > start and a < end:
            runs.append([float(max(a, start)), float(min(b, end)), v])
    return runs


def _split(start, end, marks: list[tuple[Fraction, str]], first: str) -> list[list]:
    out, at, name = [], start, first
    for t, word in marks:
        if start < t < end:
            out.append([float(at), float(t), name])
            at, name = t, word
    return [*out, [float(at), float(end), name]]


def _open(red, n: str, scale: Fraction, start: Fraction, end: Fraction) -> list[list]:
    """Cuándo está abierto un latch."""
    o, c = S.ventana(red, n, scale)
    T = S.periodo_de(red, n, scale)
    marks = []
    k = int((start - c) // T) - 1
    while o + k * T <= end:
        marks += [(o + k * T, "abierto"), (c + k * T, "cerrado")]
        k += 1
    before = [w for t, w in marks if t <= start]
    return _split(start, end, marks, before[-1] if before else "cerrado")


def _frame(s: Study, start: Fraction, end: Fraction, rows: list[dict], lines: list[Fraction]) -> dict:
    span = end - start
    clocks = [{"name": r.nombre, "tone": "dim", "bus": False, "runs": _clock(r, s.scale, start, end)} for r in s.red.relojes.values()]
    ticks = [[float(t), show(t)] for t in dict.fromkeys(lines) if start < t < end]
    return {"rows": [*clocks, *rows], "start": float(start), "end": float(end), "step": float(span) / 40, "total": float(span), "lines": [float(t) for t in lines], "ticks": ticks, "marks": []}


def pair_waves(s: Study, p: Pair, what: str) -> dict:
    """Los relojes y un camino: cuándo sale el dato, cuándo llega y contra qué cierre se mira."""
    setup = what == "setup"
    b = s.red.elementos[p.end]
    launch, close = (p.launch, p.close) if setup else (p.early_launch, p.held)
    comes = p.late if setup else p.early
    left = sum(v for _n, v in (p.setup_terms if setup else p.hold_terms)[:1])
    first = next((k for k, (n, _v) in enumerate(p.setup_terms) if n in (*p.slow, f"setup de {p.end}", f"{p.end}, máx.", "desfase")), len(p.setup_terms))
    leaves = sum((v for _n, v in p.setup_terms[:first]), Fraction(0)) if setup else left + p.hold_terms[1][1]
    lo, hi = min(launch, close, comes), max(launch, close, comes, close + (0 if setup else b.th))
    room = max(hi - lo, S.periodo_de(s.red, p.end, s.scale) / 4)
    start, end = lo - room / 6, hi + room / 4
    rows = []
    for n in dict.fromkeys((p.start, p.end)):
        if s.red.elementos[n].tipo == "latch":
            rows.append({"name": n, "tone": "dim", "bus": True, "runs": _open(s.red, n, s.scale, start, end)})
    rows += [{"name": f"Sale de {p.start}", "tone": "output", "bus": True, "runs": _split(start, end, [(leaves, "nuevo")], "viejo")}, {"name": f"Llega a {p.end}", "tone": "input", "bus": True, "runs": _split(start, end, [(comes, "nuevo")], "viejo")}]
    need = close - b.ts if setup else close + b.th
    return _frame(s, start, end, rows, [launch, need, close] if need != close else [launch, close])


def trip_waves(s: Study, start: str, stops: tuple[Stop, ...]) -> dict:
    """Los relojes y por dónde va el dato que se sigue."""
    if not stops:
        return {}
    shown = stops[:8]
    first = S.ventana(s.red, start, s.scale)[0]
    end = max(max(x.close, x.arrives) for x in shown)
    a, b = first - (end - first) / 20, end + (end - first) / 20
    rows = []
    for n in dict.fromkeys(x.name for x in shown):
        if s.red.elementos[n].tipo == "latch":
            rows.append({"name": n, "tone": "dim", "bus": True, "runs": _open(s.red, n, s.scale, a, b)})
        marks = [(x.arrives, str(shown.index(x) + 1)) for x in shown if x.name == n]
        rows.append({"name": f"Llega a {n}", "tone": "input", "bus": True, "runs": _split(a, b, marks, "")})
    return _frame(s, a, b, rows, [x.arrives for x in shown])


# -- ejemplos ---------------------------------------------------------------------------------
_L = "tcd=35 tpd=50 tcdq=35 tpdq=40 ts=25 th=30 reloj=clk"
_P = _L + " pulso=80"
_F = "tcd=35 tpd=50 ts=65 th=30 reloj=clk"
EXAMPLES = (
    ("Dos latches por ciclo", f"reloj clk periodo=1000 subida=0 bajada=500\nff F {_F}\nlatch L1 {_L} nivel=bajo\nlatch L2 {_L}\nff G {_F}\ncomb C1 tcd=100 tpd=600\ncomb C2 tcd=100 tpd=300\ncomb C3 tcd=100 tpd=600\nentradas: D\nD -> F\nF -> C1\nC1 -> L1\nL1 -> C2\nC2 -> L2\nL2 -> C3\nC3 -> G"),
    ("Un lazo de latches", f"reloj clk periodo=1000 subida=0 bajada=500\nlatch L1 {_L}\nlatch L2 {_L} nivel=bajo\ncomb C1 tcd=80 tpd=520\ncomb C2 tcd=80 tpd=300\nL1 -> C1\nC1 -> L2\nL2 -> C2\nC2 -> L1"),
    ("Dos fases separadas", f"reloj f1 periodo=1000 subida=0 bajada=440\nreloj f2 periodo=1000 subida=500 bajada=940\nlatch L1 {_L.replace('clk', 'f1')}\nlatch L2 {_L.replace('clk', 'f2')}\ncomb C1 tcd=0 tpd=350\ncomb C2 tcd=0 tpd=400\nL1 -> C1\nC1 -> L2\nL2 -> C2\nC2 -> L1"),
    ("Flanco de subida y de bajada", f"reloj clk periodo=1000 subida=0 bajada=500\nff A {_F}\nff B {_F} flanco=desc\ncomb C1 tcd=60 tpd=300\ncomb C2 tcd=60 tpd=250\nA -> C1\nC1 -> B\nB -> C2\nC2 -> A"),
    ("Un reloj el doble de rápido", f"reloj lento periodo=1000 subida=0 bajada=500\nreloj rapido periodo=500 subida=0 bajada=250\nff A {_F.replace('clk', 'lento')}\nff B {_F.replace('clk', 'rapido')}\ncomb C1 tcd=60 tpd=300\ncomb C2 tcd=60 tpd=280\nA -> C1\nC1 -> B\nB -> C2\nC2 -> A"),
    ("Latches de pulso", f"reloj clk periodo=500 subida=0 bajada=250\nlatch A {_P}\nlatch B {_P}\ncomb C1 tcd=90 tpd=480\ncomb C2 tcd=80 tpd=400\nA -> C1\nC1 -> B\nB -> C2\nC2 -> A"),
)


# -- a mano -----------------------------------------------------------------------------------
TASKS = (("loan", "Tiempo prestado"), ("loop", "Periodo de un lazo de latches"), ("gap", "Hold entre dos fases"), ("edges", "Subida y bajada"), ("clocks", "Dos relojes distintos"), ("pulse", "Latch de pulso"))


@dataclass(frozen=True)
class Task:
    kind: str
    text: str
    net: Net
    period: str
    answer: Fraction
    steps: tuple[str, ...]
    traps: tuple[tuple[Fraction, str], ...]


def task(kind: str, seed: int) -> Task:
    r = random.Random(f"phases-{kind}-{seed}")
    for _ in range(400):
        found = _deal(kind, r)
        if found is not None:
            answer, seen, traps = found.answer, {found.answer}, []
            for v, why in found.traps:                      # solo las que se distinguen de la buena y entre sí
                if v not in seen and v != answer:
                    seen.add(v)
                    traps.append((v, why))
            return Task(found.kind, found.text, found.net, found.period, answer, found.steps, tuple(traps))
    raise ValidationError("No ha salido ningún ejercicio. Prueba con otro.")


def _pulse(r: random.Random) -> Task | None:
    ten = lambda a, b: 10 * r.randint(a // 10, b // 10)  # noqa: E731
    cq, dq, ts, th, w, T = ten(40, 80), ten(30, 80), ten(20, 50), ten(20, 50), ten(40, 160), 100 * r.randint(5, 10)
    cc = ten(10, cq)
    net = read(f"reloj clk periodo={T} subida=0 bajada={T // 2}\nlatch A tcd={cc} tpd={cq} tcdq={cc} tpdq={max(cc, dq)} ts={ts} th={th} reloj=clk pulso={w}\ncomb C tcd=0 tpd=0\nA -> C\nC -> A")
    dq = max(cc, dq)
    s = study(net)
    p = s.pairs[0]
    if r.random() < 0.5:
        if p.needs <= 0:
            return None
        return Task("pulse", f"La salida de A vuelve a su entrada pasando por C. A es un latch que se abre cuando sube el reloj y se cierra {w} ps después. ¿Cuánto tiene que tardar C como poco, en ps, para que se cumpla el hold?", net, "", p.needs,
                    (f"El dato nuevo sale de A, como pronto, {cc} ps después de abrirse.", f"El pulso dura {w} ps y el viejo tiene que aguantar {th} más: hasta {w} + {th} = {w + th}.", f"{w + th} − {cc} = {show(p.needs)} ps."),
                    ((Fraction(th - cc), "Eso sería con un biestable. El latch sigue abierto lo que dura el pulso."), (Fraction(w + th), "Una parte ya la pone el t_cq mínimo de A."), (Fraction(w - cc), "Falta el hold: el dato tiene que aguantar después de cerrarse.")))
    v = dict(s.margins).get("C")
    if not v:
        return None
    through, setup = Fraction(T - dq), Fraction(T + w - ts - cq)
    if v != min(through, setup):
        return None
    return Task("pulse", f"La salida de A vuelve a su entrada pasando por C. A es un latch que se abre cuando sube el reloj y se cierra {w} ps después. El reloj va a {T} ps. ¿Cuánto puede tardar C como mucho, en ps?", net, "", v,
                (f"Puede llegar hasta {ts} ps antes de que se cierre el pulso siguiente: {T} + {w} − {ts} − {cq} = {show(setup)}.", f"Pero si llega con el latch abierto también tarda en atravesarlo, y la vuelta entera tiene que caber en un periodo: {T} − {dq} = {show(through)}.", f"Manda el menor: {show(v)} ps."),
                ((max(through, setup), "Hay dos límites: el setup del pulso y que la vuelta quepa en un periodo. Manda el menor."), (Fraction(T - cq - ts), "Eso sería con un biestable. Aquí puede llegar con el pulso ya empezado."), (Fraction(T), "Falta lo que tarda el latch.")))


def _deal(kind: str, r: random.Random) -> Task | None:
    if kind == "pulse":
        return _pulse(r)
    ten = lambda a, b: 10 * r.randint(a // 10, b // 10)  # noqa: E731
    cq, dq, ts, th = ten(40, 80), ten(30, 60), ten(20, 50), ten(20, 50)
    cc = ten(10, cq)
    latch = f"tcd={cc} tpd={cq} tcdq={min(cc, dq)} tpdq={dq} ts={ts} th={th}"
    flip = f"tcd={cc} tpd={cq} ts={ts} th={th}"
    if kind == "loan":
        T = 200 * r.randint(3, 6)
        a, b = ten(T // 4, T // 2 + 150), ten(T // 4, T // 2 + 150)
        net = read(f"reloj clk periodo={T} subida=0 bajada={T // 2}\nff F {flip} reloj=clk\nlatch L1 {latch} reloj=clk nivel=bajo\nlatch L2 {latch} reloj=clk\ncomb C1 tcd=60 tpd={a}\ncomb C2 tcd=60 tpd={b}\nentradas: D\nD -> F\nF -> C1\nC1 -> L1\nL1 -> C2\nC2 -> L2")
        s = study(net)
        one, two = s.loans if s.settles else (None, None)
        if not s.good or not two.borrowed or not one.borrowed and r.random() < 0.7:
            return None
        q1 = max(Fraction(T, 2) + cq, one.arrives + dq)
        steps = (f"A L1 llega en {cq} + {a} = {show(one.arrives)} ps y se abre en {T // 2}: {'toma prestados ' + show(one.borrowed) + ' ps' if one.borrowed else 'no toma nada'}.",
                 f"Sale de L1 en {show(q1)} ps: el mayor de {T // 2} + {cq} y {show(one.arrives)} + {dq}.", f"A L2 llega en {show(q1)} + {b} = {show(q1 + b)} ps y se abre en {T}: {show(two.borrowed)} ps.")
        return Task(kind, f"El reloj va a {T} ps, mitad a 1 y mitad a 0. L1 se abre con 0 y L2 con 1. ¿Cuánto tiempo toma prestado L2, en ps?", net, "", two.borrowed, steps,
                    ((one.borrowed, "Eso es lo que toma L1."), (max(Fraction(0), Fraction(T, 2) + cq + b - T), "A L1 el dato le llega tarde: no sale al abrirse, sino después de atravesarlo."), (Fraction(cq + a + b - T), "Falta lo que se tarda en atravesar L1 (t_dq)."), (two.borrowed + ts, "El setup no cuenta en lo prestado: solo limita cuánto se puede pedir.")))
    if kind == "loop":
        a, b = ten(200, 600), ten(200, 600)
        net = read(f"reloj clk periodo=2000 subida=0 bajada=1000\nlatch L1 {latch} reloj=clk\nlatch L2 {latch} reloj=clk nivel=bajo\ncomb C1 tcd=100 tpd={a}\ncomb C2 tcd=100 tpd={b}\nL1 -> C1\nC1 -> L2\nL2 -> C2\nC2 -> L1")
        s = study(net)
        round_ = Fraction(a + b + 2 * dq)
        if s.least != round_:                               # que mande la vuelta entera, y no un tramo
            return None
        return Task(kind, "L1 se abre con el reloj a 1 y L2 con el reloj a 0, medio periodo cada uno. ¿Cuál es el periodo mínimo, en ps?", net, "", round_, ("Con latches, un tramo lento le pide tiempo al otro: solo hace falta que la vuelta entera quepa en un periodo.", f"{a} + {dq} + {b} + {dq} = {show(round_)} ps."),
                    ((Fraction(2 * (max(a, b) + cq + ts)), "Eso sería con biestables: el tramo lento manda. Un latch deja pasar el dato aunque llegue después de abrirse."), (Fraction(a + b), "Falta lo que se tarda en atravesar los latches."), (Fraction(a + b + 2 * cq), "El dato llega con el latch ya abierto: cuenta t_dq, no t_cq."), (round_ + 2 * ts, "El setup no cuenta: el dato no llega al cierre.")))
    if kind == "gap":
        gap = ten(0, 60)
        th = ten(60, 160)
        latch = f"tcd={cc} tpd={cq} tcdq={cc} tpdq={max(cc, dq)} ts={ts} th={th}"
        net = read(f"reloj f1 periodo=1000 subida=0 bajada={500 - gap}\nreloj f2 periodo=1000 subida=500 bajada={(1000 - gap) % 1000}\nlatch L1 {latch} reloj=f1\nlatch L2 {latch} reloj=f2\ncomb C1 tcd=0 tpd=200\ncomb C2 tcd=200 tpd=200\nL1 -> C1\nC1 -> L2\nL2 -> C2\nC2 -> L1")
        s = study(net)
        p = next(p for p in s.pairs if p.start == "L1")
        if p.hold >= 0:
            return None
        v = -p.hold
        return Task(kind, f"L1 se abre con f1 y L2 con f2. Entre que se cierra una fase y se abre la otra pasan {gap} ps. ¿Cuánto tiene que tardar C1 como poco, en ps, para que se cumpla el hold de L2?", net, "", v, (f"L2 se cierra {gap} ps antes de que se abra L1, y necesita el dato viejo {th} ps más.", f"L1 lo mantiene {cc} ps (t_cq mín.): faltan {th} − {gap} − {cc} = {show(v)} ps."),
                    ((v + gap, "El hueco entre fases también ayuda: réstalo."), (Fraction(th - gap), "L1 no cambia al instante: resta su t_cq mínimo."), (Fraction(th), "Una parte ya la ponen el hueco entre fases y el t_cq de L1.")))
    if kind == "edges":
        T = 100 * r.randint(8, 16)
        duty = r.choice((30, 40, 60, 70))
        high = T * duty // 100
        up = r.random() < 0.5
        room = high if up else T - high
        v = Fraction(room - cq - ts)
        if v <= 0:
            return None
        net = read(f"reloj clk periodo={T} subida=0 bajada={high}\nff A {flip} reloj=clk{'' if up else ' flanco=desc'}\nff B {flip} reloj=clk{' flanco=desc' if up else ''}\ncomb C tcd=60 tpd={max(10, int(v) - 10)}\nentradas: D\nD -> A\nA -> C\nC -> B")
        s = study(net)
        if dict(s.margins).get("C") != v - max(10, int(v) - 10):
            return None
        return Task(kind, f"El reloj va a {T} ps y está a 1 el {duty} % del tiempo. A cambia al {'subir' if up else 'bajar'} y B al {'bajar' if up else 'subir'}. No hagas caso del retardo de C. ¿Cuánto puede tardar como mucho, en ps?", net, "", v, (f"De un flanco al otro hay {room} ps.", f"{room} − {cq} − {ts} = {show(v)} ps."),
                    ((Fraction(T - cq - ts), "Eso es de una subida a la siguiente. B captura antes, en el otro flanco."), (Fraction(T - room - cq - ts), "Ese es el otro trozo del periodo."), (Fraction(room), "Falta restar el t_cq de A y el setup de B."), (Fraction(room - cq), "Falta restar el setup de B.")))
    a, b = r.choice(((400, 600), (600, 400), (400, 1000), (600, 900), (1000, 400), (800, 1200), (900, 600)))
    net = read(f"reloj ca periodo={a} subida=0 bajada={a // 2}\nreloj cb periodo={b} subida=0 bajada={b // 2}\nff A {flip} reloj=ca\nff B {flip} reloj=cb\ncomb C tcd=60 tpd=10\nentradas: D\nD -> A\nA -> C\nC -> B".replace("tcd=60 tpd=10", "tcd=10 tpd=10"))
    s = study(net)
    p = next(p for p in s.pairs if p.start == "A")
    room = min(w.close - w.launch for w in p.setups)
    v = room - cq - ts
    if v <= 0 or p.setup != v - 10:
        return None
    worst = next(w for w in p.setups if w.close - w.launch == room)
    return Task("clocks", f"A va con un reloj de {a} ps y B con otro de {b} ps. Los dos suben a la vez en 0. No hagas caso del retardo de C. ¿Cuánto puede tardar como mucho, en ps?", net, "", v, (f"Se repite cada {show(s.red.hiper)} ps. El caso más justo: A lanza en {show(worst.launch)} y B captura en {show(worst.close)}. Hay {show(room)} ps.", f"{show(room)} − {cq} − {ts} = {show(v)} ps."),
                ((Fraction(b - cq - ts), "No siempre hay un periodo entero de B: mira todos los flancos hasta que se repiten."), (Fraction(a - cq - ts), "No siempre hay un periodo entero de A: mira todos los flancos hasta que se repiten."), (room, "Falta restar el t_cq de A y el setup de B.")))


def judge(text: str, t: Task) -> tuple[bool, str]:
    v = Fraction(number(text, "Tu respuesta"))
    if v == t.answer:
        return True, "Correcto."
    return False, next((why for x, why in t.traps if x == v), "No es eso.")


__all__ = ["EXAMPLES", "KINDS", "MAX_PARTS", "TASKS", "TIMES", "Loan", "Net", "Pair", "Stop", "Study", "Task", "drawing", "failure", "family", "feeds", "follow", "from_design", "judge", "number", "pair_waves", "rate", "read", "show", "starts", "study", "task", "total", "trip_waves"]

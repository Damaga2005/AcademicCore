# SPDX-License-Identifier: MIT
"""La pantalla «Control»: un lazo escrito con sus polos o con su G(s), el controlador y lo que hace el conjunto.

Los números son de ``control.loop_study`` y ``control.digital_loop``; aquí se leen los campos y se escriben los resultados."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.application.circuit_tools import quantity
from academic_core.application.ratio_input import parse_ratio
from academic_core.domain.circuits.control.errors import ControlError

MODES = (("zpk", "Polos y ceros"), ("tf", "G(s) escrita"))
KINDS = (("none", "Ninguno: C = 1"), ("P", "P"), ("PI", "PI"), ("PID", "PID con filtro"), ("lead", "Adelanto de fase"), ("lag", "Retraso de fase"), ("free", "C(s) escrita"))
TUNES = (("hand", "A mano"), ("margin", "Por margen de fase"), ("zn", "Ziegler-Nichols"))
ABOUT = {
    "none": "El lazo tal como está, para analizarlo.",
    "P": "Solo ganancia: más rápido y menos error, con menos margen.",
    "PI": "Quita el error en régimen permanente a cambio de algo de fase.",
    "PID": "K_p·(1 + 1/(T_i·s) + T_d·s/(1 + T_d·s/N)). La derivada adelanta la fase; el filtro N evita que amplifique el ruido sin límite.",
    "lead": "K·(1 + s·T)/(1 + s·α·T), con α < 1: adelanta la fase alrededor del cruce.",
    "lag": "K·(1 + s·T)/(1 + s·β·T), con β > 1: deja la ganancia en continua y la baja en el cruce.",
    "free": "Cualquier C(s) que se pueda escribir como cociente de polinomios.",
}
_PLANT = {
    "zpk": (("k", "K", "", "en continua", "20"), ("p", "Polos", "Hz", "separados por ;", "10; 100; 1k"), ("z", "Ceros", "Hz", "", "")),
    "tf": (("g", "G(s)", "", "la planta", "1/(s(0.1s+1)(0.01s+1))"),),
}
_SENSOR = ("h", "H(s)", "", "el sensor; vacío: 1", "")
_SHAPE = {
    "none": (), "free": (("c", "C(s)", "", "", "10(s+1)/(0.1s+1)"),),
    "P": (("kp", "K_p", "", "", "1"),),
    "PI": (("kp", "K_p", "", "", "1"), ("ti", "T_i", "s", "integral", "1")),
    "PID": (("kp", "K_p", "", "", "1"), ("ti", "T_i", "s", "integral", "1"), ("td", "T_d", "s", "derivada", "0.1")),
    "lead": (("kp", "K", "", "en continua", "1"), ("t", "T", "s", "el cero, en 1/T", "0.1"), ("alpha", "α", "", "de 0 a 1", "0.1")),
    "lag": (("kp", "K", "", "en continua", "1"), ("t", "T", "s", "el cero, en 1/T", "1"), ("beta", "β", "", "mayor que 1", "10")),
}
_N = ("n", "N", "", "filtro de la derivada", "10")
_AIM = (("pm", "Margen de fase", "°", "", "50"),)
_CROSS = ("wc", "ω_c", "rad/s", "vacío: lo elige", "")
_TS = ("ts", "T_s", "s", "si va en un micro", "")
WAYS = {"P": ("hand", "margin", "zn"), "PI": ("hand", "margin", "zn"), "PID": ("hand", "margin", "zn"), "lead": ("hand", "margin"), "lag": ("hand", "margin")}
_PARTS = {"k": "kp", "ti": "ti", "td": "td", "t": "t", "alpha": "alpha", "beta": "beta"}
_ALL = {f[0]: f for fs in (*_PLANT.values(), *_SHAPE.values(), (_SENSOR, _N, *_AIM, _CROSS, _TS)) for f in fs}

#: Lazos de partida: (id, nombre, cómo se escribe, datos).
EXAMPLES = (
    ("three", "Tres polos reales", "zpk", {}),
    ("motor", "Posición de un motor, con PID", "tf", {"g": "1/(s(0.1s+1)(0.01s+1))", "kind": "PID", "tune": "margin", "pm": "50"}),
    ("oven", "Horno lento, con PI", "tf", {"g": "2/((100s+1)(10s+1))", "kind": "PI", "tune": "margin", "pm": "60"}),
    ("pendulum", "Péndulo invertido, con adelanto", "tf", {"g": "1/(s^2-1)", "kind": "lead", "tune": "margin", "pm": "50", "wc": "3"}),
    ("boost", "Convertidor con cero en el semiplano derecho", "tf", {"g": "24(1-s/20k)/(1+s/5k+(s/2k)^2)", "kind": "PI", "tune": "margin", "pm": "60"}),
    ("resonant", "Dos masas con un muelle", "tf", {"g": "100/(s(s^2+0.4s+100))", "kind": "P", "tune": "zn"}),
)


@dataclass
class Line:
    """Una curva. ``role``: loop, phase, closed, load, drive, digital, final, open, zeros, poles, branch, mirror."""

    name: str
    role: str
    x: list[Decimal]
    y: list[Decimal]


@dataclass
class Study:
    plots: dict[str, list[Line]] = field(default_factory=dict)             # gain, phase, nyquist, nichols, locus, step, load, drive
    marks: dict[str, list[tuple[Decimal, Decimal, str]]] = field(default_factory=dict)
    window: dict[str, tuple[Decimal, Decimal, Decimal, Decimal]] = field(default_factory=dict)   # lo que conviene ver: x, x, y, y
    verdict: str = ""                                                      # stable, marginal, unstable
    formulas: list[tuple[str, str]] = field(default_factory=list)
    kpi: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    tuned: list[dict] = field(default_factory=list)                        # los datos de C que ha puesto el ajuste
    keep: dict[str, str] = field(default_factory=dict)                     # los mismos, como se escriben en los campos
    steps: list[dict] = field(default_factory=list)                        # {title, text}
    poles: list[list[str]] = field(default_factory=list)
    routh: list[list[str]] = field(default_factory=list)
    errors: list[list[str]] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)                       # {text, ok, detail}
    digital: dict = field(default_factory=dict)                            # {kpi, recursion, note, error}
    error: str = ""


def fields(mode: str, texts: dict[str, str]) -> tuple[tuple[str, str, str, str, str], ...]:
    """Los campos que hacen falta con el controlador y el ajuste elegidos."""
    kind, tune = _choice(texts)
    plant = _PLANT[mode]
    if tune == "hand":
        own = _SHAPE[kind] + ((_N,) if kind == "PID" else ())
    elif tune == "zn":
        own = (_N,) if kind == "PID" else ()
    else:
        own = _AIM + ((_CROSS,) if kind in ("PI", "PID", "lead") else ()) + ((_N,) if kind == "PID" else ()) + ((_SHAPE["lag"][0],) if kind == "lag" else ())
    return (*plant, _SENSOR, *own, _TS)


def _choice(texts: dict[str, str]) -> tuple[str, str]:
    kind = texts.get("kind", "none")
    kind = kind if kind in dict(KINDS) else "none"
    tune = texts.get("tune", "hand")
    return kind, tune if tune in WAYS.get(kind, ("hand",)) else "hand"


def known(name: str) -> bool:
    return name in _ALL or name in ("kind", "tune")


def usual(name: str) -> str:
    return _ALL[name][4] if name in _ALL else {"kind": "none", "tune": "hand"}[name]


def choice(texts: dict[str, str]) -> dict:
    """Lo elegido y lo que se puede elegir, para pintar los selectores."""
    kind, tune = _choice(texts)
    return {"kind": kind, "tune": tune, "about": ABOUT[kind], "ways": [{"id": k, "text": t} for k, t in TUNES if k in WAYS.get(kind, ())]}


def _read(mode: str, texts: dict[str, str]) -> dict[str, str]:
    out = {}
    for name, symbol, _unit, _note, start in fields(mode, texts):
        out[name] = str(texts.get(name, start)).strip()
        if start and not out[name]:
            raise RigError(f"Falta {symbol}")
    return out


def _ratio(text: str, symbol: str):
    try:
        return parse_ratio(text)
    except (RigError, ControlError) as exc:
        raise RigError(f"{symbol}: {exc}") from exc


def _plant(mode: str, d: dict[str, str]):
    from academic_core.domain.circuits.control.loop_study import from_corners
    if mode == "tf":
        return _ratio(d["g"], "G(s)")
    k = number(d["k"], "K")
    if k == 0:
        raise RigError("K no puede ser cero")
    return from_corners(k, *([number(x, what) for x in d[name].split(";") if x.strip()] for name, what in (("p", "Los polos"), ("z", "Los ceros"))))


def _control(kind: str, tune: str, d: dict[str, str], bare):
    """C(s), y lo que haya hallado el ajuste. ``bare``: el lazo con C = 1."""
    from academic_core.domain.circuits.control import loop_study as S
    if kind == "none":
        return S.UNIT, None
    if kind == "free":
        return _ratio(d["c"], "C(s)"), None
    v = {"n": positive(d["n"], "N")} if kind == "PID" else {}
    if tune == "hand":
        v["k"] = number(d["kp"], _SHAPE[kind][0][1])
        if v["k"] == 0:
            raise RigError("La ganancia no puede ser cero")
        for name, symbol, *_r in _SHAPE[kind][1:]:
            v[name] = positive(d[name], symbol)
        if kind == "lead" and v["alpha"] >= 1:
            raise RigError("α tiene que estar entre 0 y 1: con más de 1 la red retrasa")
        if kind == "lag" and v["beta"] <= 1:
            raise RigError("β tiene que ser mayor que 1: con menos la red adelanta")
        return S.controller(kind, v), None
    try:
        if tune == "zn":
            found = S.by_ziegler_nichols(kind, bare)
        else:
            extra = {"w": positive(d["wc"], "ω_c")} if d.get("wc") else {}
            if kind == "PID":
                extra["n"] = v["n"]
            if kind == "lag":
                extra["gain"] = positive(d["kp"], "K")
            found = S.by_margin(kind, bare, number(d["pm"], "El margen de fase"), **extra)
    except ControlError as exc:
        text = str(exc)
        raise RigError(f"No se puede ajustar: {text}") from exc
    return S.controller(kind, v | found.values), found


def study(mode: str, texts: dict[str, str]) -> Study:
    from academic_core.domain.circuits.control import loop_study as S
    out = Study()
    try:
        d = _read(mode, texts)
        kind, tune = _choice(texts)
        g, h = _plant(mode, d), _ratio(d["h"], "H(s)") if d["h"] else S.UNIT
        bare = S.Loop(S.UNIT, g, h)
        bare.loop                                                          # si G·H no vale, se dice antes de hablar de C
        c, found = _control(kind, tune, d, bare)
        loop = S.Loop(c, g, h)
        loop.loop
        _fill(out, loop, kind, found)
        if d["ts"]:
            _digital(out, loop, positive(d["ts"], "T_s"))
    except RigError as exc:
        return Study(error=str(exc))
    except ControlError as exc:
        return Study(error=f"El lazo no se puede estudiar: {exc}")
    return out


def _kpi(name: str, value, unit: str = "", note: str = "") -> dict:
    return {"name": name, "value": value if isinstance(value, str) else quantity(value, unit), "note": note}


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _factor(v: Decimal) -> str:
    return "×" + quantity(v, "")


def _fill(out: Study, l, kind: str, found) -> None:
    from academic_core.domain.circuits.control import loop_study as S
    from academic_core.domain.circuits.control.ratio import ratio_text
    out.verdict = {"STABLE": "stable", "MARGINAL": "marginal"}.get(l.verdict, "unstable")
    out.formulas = [(n, ratio_text(r)) for n, r in (("C(s)", l.c), ("G(s)", l.g), ("H(s)", l.h)) if n == "G(s)" or r != S.UNIT]
    routh = l.inventory.routh
    bad = routh.rhp_count
    out.kpi = [_kpi("Lazo cerrado", {"stable": "estable", "marginal": "en el límite", "unstable": "inestable"}[out.verdict], note=_count(bad, "polo a la derecha", "polos a la derecha") if bad else "Routh: sin cambios de signo" if l.stable else "polos sobre el eje imaginario")]
    pm = l.phase_margin
    out.kpi.append(_kpi("Margen de fase", pm.margin if pm else "—", "°", f"en ω_c = {quantity(pm.w, 'rad/s')}" if pm else "|L| no pasa por 1"))
    out.kpi += _gain_kpi(l)
    if l.stable:
        if pm and pm.margin > 0:
            out.kpi.append(_kpi("Margen de retardo", pm.margin / 180 * S.pi() / pm.w, "s", "lo que aguanta de retraso puro"))
        peak, where = l.sensitivity
        out.kpi.append(_kpi("Pico de sensibilidad", peak, "", f"M_s, en {quantity(where, 'rad/s')}; conviene menos de 2"))
        m = l.measures
        if m.overshoot is not None:
            out.kpi += [_kpi("Sobreimpulso", m.overshoot, "%", f"pico a los {quantity(m.peak_time, 's')}" if m.peak_time else "no se pasa"),
                        _kpi("Subida", m.rise, "s", "del 10 al 90 %"), _kpi("Asentamiento", m.settling, "s", "al 2 %")]
        elif l.rings:
            out.notes.append("Está tan poco amortiguado que no se ha seguido hasta que se asienta: se ven las primeras oscilaciones y no se miden sobreimpulso ni asentamiento.")
        out.kpi.append(_kpi("Error ante un escalón", l.errors["step"], "", "referencia − salida, para 1"))
        if l.bandwidth:
            out.kpi.append(_kpi("Ancho de banda", l.bandwidth, "rad/s", "la salida cae 3 dB"))
    else:
        out.notes.append("El lazo cerrado no es estable: no hay régimen permanente ni medidas del escalón. Las gráficas enseñan cómo se va." if out.verdict == "unstable" else "El lazo cerrado está en el límite: hay polos sobre el eje imaginario y no se asienta.")
    if found:
        out.tuned = [_kpi(_ALL[_PARTS[k]][1] if k != "k" else _SHAPE[kind][0][1], v, _ALL[_PARTS[k]][2]) for k, v in found.values.items()]
        out.keep = {_PARTS[k]: f"{v:.5g}" for k, v in found.values.items()}
        out.steps = [{"title": t, "text": x} for t, x in found.steps]
        if not l.stable:
            out.notes.append("El ajuste da estos valores, pero con esta planta el lazo no queda estable. La tabla de Ziegler-Nichols es una receta de partida, no una garantía." if any(s["title"] == "Tabla" for s in out.steps) else "El cruce tiene el margen pedido, pero el lazo no es estable: hay más cruces o polos a la derecha en la planta.")
    if len(l.gain_crossings) > 1:
        out.notes.append(f"|L| pasa por 1 en {len(l.gain_crossings)} frecuencias. El margen de fase que se da es el menor: {'; '.join(quantity(c.margin, '°') + ' en ' + quantity(c.w, 'rad/s') for c in l.gain_crossings[:4])}.")
    hidden = _hidden(l)
    if hidden:
        out.notes.append(hidden)
    _tables(out, l)
    _curves(out, l)
    _verify(out, l)


def _gain_kpi(l) -> list[dict]:
    """Margen de ganancia, hacia arriba y hacia abajo: por cuánto se puede multiplicar L."""
    from academic_core.domain.circuits.control.loop_study import db
    here = next(((lo, hi) for lo, hi in l.gain_range if lo < 1 and (hi is None or hi > 1)), None) if l.stable else None
    if here:
        lo, hi = here
        rows = [_kpi("Margen de ganancia", db(hi) if hi else "∞", "dB", f"L admite hasta {_factor(hi)}" if hi else "ninguna ganancia mayor lo desestabiliza")]
        if lo > 0:
            rows.append(_kpi("Si baja la ganancia", db(lo), "dB", f"por debajo de {_factor(lo)} se pierde"))
        return rows
    if not l.gain_range:
        return [_kpi("Ganancia que lo haría estable", "ninguna", note="multiplicar L no basta")]
    return [_kpi("Ganancia que lo haría estable", " o ".join(f"entre {_factor(lo)} y {_factor(hi)}" if hi and lo > 0 else f"menos de {_factor(hi)}" if hi else f"más de {_factor(lo)}" for lo, hi in l.gain_range), note="lo que multiplica a L")]


def _hidden(l) -> str:
    """Un polo y un cero que se tapan dentro del lazo no desaparecen."""
    for p in l.open_poles:
        size = max(abs(p[0]), abs(p[1]))
        for z in l.open_zeros:
            if max(abs(p[0] - z[0]), abs(p[1] - z[1])) <= Decimal("1e-9") * (size or 1):
                where = f"s = {_root(p)} rad/s"
                return f"Un cero tapa al polo de {where}, que está en el semiplano derecho o en el eje: el lazo no lo ve y no lo estabiliza." if p[0] >= 0 else f"Un cero tapa al polo de {where}. Sigue ahí: se nota ante una perturbación."
    return ""


def _root(p: tuple[Decimal, Decimal]) -> str:
    re, im = p
    if not im:
        return quantity(re, "")
    head = quantity(re, "") + (" + " if im > 0 else " − ") if re else "" if im > 0 else "−"
    return f"{head}j·{quantity(abs(im), '')}"


def _tables(out: Study, l) -> None:
    from academic_core.domain.circuits.control.ratio import raised
    for p in l.closed_poles:
        re, im = p
        size = (re * re + im * im).sqrt()
        out.poles.append([_root(p), quantity(size, "rad/s"), quantity(-re / size, "") if im and size else "—", quantity(-1 / re, "s") if re < 0 else "no se extingue"])
    table = l.routh_table
    power = len(l.characteristic)
    for i, row in enumerate(table):                                        # tras una fila de ceros va la que la sustituye, con la misma potencia
        again = i > 0 and not any(table[i - 1]) and power > 0
        power -= not again
        out.routh.append([f"s{raised(power)}" + ("′" if again else ""), *(quantity(v, "") for v in row)])
    if l.stable:
        kp, kv, ka = l.constants
        e = l.errors
        for name, symbol, value, err in (("Escalón", "K_p", kp, e["step"]), ("Rampa", "K_v", kv, e["ramp"]), ("Parábola", "K_a", ka, e["parabola"])):
            out.errors.append([name, f"{symbol} = {'∞' if value is None else quantity(value, '')}", "crece sin parar" if err is None else quantity(err, "")])
        push = l.dc("d")
        out.errors.append(["Perturbación a la entrada de G", "—", "crece sin parar" if push is None else quantity(push, "")])


def _curves(out: Study, l) -> None:
    c = l.curve
    out.plots["gain"] = [Line("|L|", "loop", list(c.w), list(c.gain))]
    out.plots["phase"] = [Line("∠L", "phase", list(c.w), list(c.phase))]
    out.marks["gain"] = [(x.w, Decimal(0), f"ω_c = {quantity(x.w, 'rad/s')}") for x in l.gain_crossings[:3]]
    from academic_core.domain.circuits.control.loop_study import db, phase_at
    out.marks["phase"] = [(x.w, phase_at(l, x.w), f"margen {quantity(x.margin, '°')}") for x in l.gain_crossings[:3]]
    out.marks["gain"] += [(x.w, -db(x.margin), f"{quantity(-db(x.margin), 'dB')} a −180°") for x in l.phase_crossings[:2]]
    # Nyquist: alrededor de −1; con integradores la curva se va al infinito
    re, im = [v.re for v in c.value], [v.im for v in c.value]
    reach = max(max(map(abs, re)), max(map(abs, im)))
    span = min(reach * Decimal("1.1"), Decimal(4))
    left, right = min(Decimal("-1.6"), max(min(re) * Decimal("1.1"), -span)), max(Decimal("0.6"), min(max(re) * Decimal("1.1"), span))
    top = max(Decimal("0.6"), min(max(map(abs, im)) * Decimal("1.1"), span))
    out.window["nyquist"] = (left, right, -top, top)
    out.plots["nyquist"] = [*pieces("L(jω)", "loop", re, im, out.window["nyquist"]), *pieces("ω < 0", "mirror", re, [-v for v in im], out.window["nyquist"])]
    out.marks["nyquist"] = [(Decimal(-1), Decimal(0), "−1")]
    # Nichols
    out.plots["nichols"] = [Line("L(jω)", "loop", list(c.phase), list(c.gain))]
    out.marks["nichols"] = [(Decimal(-180), Decimal(0), "crítico")]
    out.window["nichols"] = (min(min(c.phase), Decimal(-200)), max(c.phase), Decimal(-40), Decimal(40))
    # lugar de las raíces
    here = [p for ps in (l.open_poles, l.open_zeros, l.closed_poles) for p in ps]
    big = max(max(abs(a), abs(b)) for a, b in here) or Decimal(1)
    lo, hi = min(min(p[0] for p in here) * Decimal("1.25"), -big / 5), max(max(p[0] for p in here) * Decimal("1.25"), big / 3)
    side = max(max(p[1] for p in here) * Decimal("1.4"), (hi - lo) / 3)
    out.window["locus"] = (lo, hi, -side, side)
    try:
        for i, b in enumerate(l.branches):
            out.plots.setdefault("locus", []).extend(pieces("al cambiar la ganancia" if not i else "", "branch", [p[0] for p in b], [p[1] for p in b], out.window["locus"]))
    except ControlError as exc:
        out.notes.append(f"El lugar de las raíces no se ha podido seguir: {exc}")
        out.plots["locus"] = []
    for name, role, points in (("polos de L", "open", l.open_poles), ("ceros de L", "zeros", l.open_zeros), ("lazo cerrado", "poles", l.closed_poles)):
        if points:
            out.plots["locus"].append(Line(name, role, [p[0] for p in points], [p[1] for p in points]))
    # tiempo
    for plot, which, name, role in (("step", "y", "salida", "closed"), ("load", "d", "salida", "load"), ("drive", "u", "mando", "drive")):
        try:
            s = l.response if which == "y" else l.step(which)
        except ControlError:
            continue
        out.plots[plot] = [Line(name, role, list(s.t), list(s.y))]
        if s.final is not None:
            out.plots[plot].append(Line("valor final", "final", [s.t[0], s.t[-1]], [s.final, s.final]))


def pieces(name: str, role: str, xs: list[Decimal], ys: list[Decimal], box: tuple[Decimal, Decimal, Decimal, Decimal]) -> list[Line]:
    """La curva partida por donde se sale del recuadro; el nombre, solo en el primer trozo. Se corta en el borde."""
    x0, x1, y0, y1 = box
    out, now = [], None
    points = list(zip(xs, ys, strict=True))

    def inside(p) -> bool:
        return x0 <= p[0] <= x1 and y0 <= p[1] <= y1

    def edge(a, b):
        """El punto del borde entre ``a``, dentro, y ``b``, fuera."""
        t = Decimal(1)
        for u, v, lo, hi in ((a[0], b[0], x0, x1), (a[1], b[1], y0, y1)):
            if v > hi:
                t = min(t, (hi - u) / (v - u))
            elif v < lo:
                t = min(t, (lo - u) / (v - u))
        return min(x1, max(x0, a[0] + (b[0] - a[0]) * t)), min(y1, max(y0, a[1] + (b[1] - a[1]) * t))
    for i, p in enumerate(points):
        if inside(p):
            if now is None:
                now = Line("" if out else name, role, [], [])
                out.append(now)
                if i:
                    x, y = edge(p, points[i - 1])
                    now.x.append(x)
                    now.y.append(y)
            now.x.append(p[0])
            now.y.append(p[1])
        elif now is not None:
            x, y = edge(points[i - 1], p)
            now.x.append(x)
            now.y.append(y)
            now = None
    return out


def _verify(out: Study, l) -> None:
    from academic_core.domain.circuits.control.margins import nyquist
    inv = l.inventory
    out.checks.append({"text": "Routh y las raíces de 1 + L cuentan lo mismo", "ok": bool(inv.agreement), "detail": f"Routh: {inv.routh.rhp_count} a la derecha; raíces: {inv.rhp_dk}"})
    try:
        n = nyquist(l.loop)
        if out.verdict != "marginal":
            out.checks.append({"text": "Nyquist llega al mismo veredicto", "ok": n.stable == l.stable, "detail": f"P = {n.p} polos de L a la derecha y N = {n.n} vueltas a −1: Z = {n.z}"})
    except ControlError as exc:
        out.checks.append({"text": "Nyquist llega al mismo veredicto", "ok": False, "detail": f"sin comprobar: {exc}"})
    edges = sorted({v for r in l.gain_range for v in r if v})
    cuts = [x.margin for x in l.phase_crossings]
    if edges and cuts:
        ok = all(any(abs(e / x - 1) < Decimal("1e-6") for x in cuts) for e in edges)
        if ok or not _static_edge(l, edges, cuts):
            out.checks.append({"text": "La ganancia límite por Routh es la del cruce de −180°", "ok": ok, "detail": "Routh: " + ", ".join(_factor(e) for e in edges[:4]) + "; Bode: " + ", ".join(_factor(x) for x in cuts[:4])})
    if l.stable and not l.rings and l.dc("y") is not None:
        last, final = l.response.y[-1], l.dc("y")
        out.checks.append({"text": "El escalón acaba donde dice el valor final", "ok": abs(last - final) <= Decimal("0.005") * max(abs(final), Decimal("0.01"), max(map(abs, l.response.y))), "detail": f"curva: {quantity(last, '')}; límite: {quantity(final, '')}"})


def _static_edge(l, edges, cuts) -> bool:
    """Un límite que está en ω = 0 (un polo que cruza por el origen) no aparece como cruce de −180°."""
    kp = l.constants[0]
    return kp is not None and kp < 0 and all(any(abs(e / x - 1) < Decimal("1e-6") for x in (*cuts, -1 / kp)) for e in edges)


def _digital(out: Study, l, ts: Decimal) -> None:
    from academic_core.domain.circuits.control.digital_loop import digital
    from academic_core.domain.circuits.control.loop_study import pi
    try:
        d = digital(l, ts)
    except ControlError as exc:
        out.digital = {"kpi": [], "recursion": "", "note": "", "error": f"No se puede llevar a un micro: {exc}"}
        return
    pm = l.phase_margin
    lost = pm.w * ts / 2 * 180 / pi() if pm else None
    kpi = [_kpi("Lazo muestreado", "estable" if d.stable else "inestable", note=f"el polo más alejado, a {quantity(d.radius, '')} del centro"),
           _kpi("Frecuencia de muestreo", 1 / ts, "Hz", f"{quantity(2 * pi() / (pm.w * ts), '')} muestras por ciclo del cruce" if pm else "")]
    if lost is not None and lost < 180:
        kpi.append(_kpi("Fase que quita", lost, "°", "medio periodo de retraso en ω_c, aproximado"))
    out.digital = {"kpi": kpi, "recursion": _recursion(d.b, d.a), "error": "",
                   "note": "C(s) pasada por Tustin y la planta con retenedor de orden cero. No cuenta el tiempo de cálculo, los bits del conversor ni la saturación del mando."}
    if "step" in out.plots:
        out.plots["step"].append(Line("muestreado", "digital", list(d.t), list(d.y)))
    if "drive" in out.plots:
        out.plots["drive"].append(Line("muestreado", "digital", list(d.t), list(d.u)))
    if l.stable and not d.stable:
        out.notes.append("Con ese periodo de muestreo el lazo se vuelve inestable, aunque en continuo lo sea. Hace falta muestrear más deprisa o bajar el cruce.")


def _recursion(b, a) -> str:
    """La cuenta que se programa, con las cifras que hacen falta para que no cambie el comportamiento."""
    def terms(cs, name: str, sign: int, first: int) -> list[tuple[bool, str]]:
        return [(c * sign < 0, f"{_digits(abs(c))}·{name}[n{'' if not k else f'−{k}'}]") for k, c in enumerate(cs, first) if c]
    every = terms(b, "e", 1, 0) + terms(a[1:], "u", -1, 1)
    text = "".join((" − " if neg else " + ") + t for neg, t in every)
    return "u[n] = " + (text[3:] if text.startswith(" + ") else "−" + text[3:])


def _digits(v: Decimal) -> str:
    text = f"{v:.9g}"
    if "e" in text:
        digits, exp = text.split("e")
        text = f"{digits}·10^{int(exp)}"
    if "." in text and "·" not in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


__all__ = ["ABOUT", "EXAMPLES", "KINDS", "Line", "MODES", "Study", "TUNES", "WAYS", "choice", "fields", "known", "pieces", "study", "usual"]

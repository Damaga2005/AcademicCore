# SPDX-License-Identifier: MIT
"""La pantalla «Alta frecuencia»: una carga, la línea que llega a ella y las redes que la adaptan.

Los números son de ``rf.matching_network``, ``rf.smith`` y ``rf.margins``; aquí se leen los campos y se escriben los
resultados."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction

from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero
from academic_core.domain.circuits.circuits.sintesis import SERIES_E, valor_e
from academic_core.domain.circuits.math import DecimalComplex, decimal_cos, decimal_pi, decimal_sin, make_context
from academic_core.domain.circuits.math.logarithm import decimal_ln10, decimal_log10
from academic_core.domain.circuits.math.trig import decimal_atan2
from academic_core.domain.circuits.rf import matching_network as M
from academic_core.domain.circuits.rf.primitives import wavelength
from academic_core.domain.circuits.rf.smith import gamma_to_z, reactance_circle, resistance_circle, rotate_along_line

LIGHT = Decimal(299792458)
#: Lo que se da por adaptado al comprobar una red: |Γ| a la frecuencia de diseño.
EXACT = Decimal("1e-15")
WAYS = (("z", "Z_L, en Ω"), ("norm", "z_L = Z_L/Z_0"), ("y", "Y_L, en mS"), ("gamma", "Γ_L"))
FAMILIES = (("lc", "Bobina y condensador"), ("stub_shunt", "Stub en paralelo"), ("stub_series", "Stub en serie"), ("quarter", "Cuarto de onda"))
PLOTS = (("smith", "Carta de Smith"), ("swr", "ROE y frecuencia"), ("loss", "Pérdidas de retorno"), ("wave", "Tensión en la línea"))
SERIES = (("", "Exactos"), *((s, s) for s in SERIES_E))
FIELDS = (
    ("load", "Carga", "", "100+50j, 50∠30, abierto, corto", "100+50j"), ("z0", "Z_0", "Ω", "", "50"), ("f", "f", "Hz", "de diseño", "1 GHz"),
    ("length", "Longitud", "λ", "también en ° o mm", "0.125"), ("er", "ε_r efectiva", "", "para pasar a mm", "1"), ("loss", "Pérdidas", "dB", "de toda la línea", "0"), ("swr", "ROE admitida", "", "para medir la banda", "2"),
)
USUAL = {f[0]: f[4] for f in FIELDS} | {"way": "z", "family": "lc", "series": "", "reactive": "1"}
EXAMPLES = (
    ("load", "Carga de 100 + 50j Ω", {}),
    ("antenna", "Antena corta a 433 MHz", {"load": "12-85j", "f": "433 MHz", "length": "0"}),
    ("amplifier", "Entrada de un transistor, desde su S11", {"way": "gamma", "load": "0.72∠-116", "f": "2.4 GHz", "length": "0"}),
    ("cable", "Medida al final de 3 m de cable", {"way": "gamma", "load": "0.35∠40", "f": "100 MHz", "length": "-3000 mm", "er": "2.25", "loss": "0.4"}),
    ("tv", "De 75 Ω a 50 Ω", {"load": "75", "f": "500 MHz", "length": "0", "family": "quarter", "swr": "1.2"}),
    ("stub", "Línea abierta de λ/8", {"load": "abierto", "length": "0.125"}),
)


@dataclass
class Trace:
    """Una curva. ``role``: grid, axis, swr, limit, line, match, other, voltage, current. ``x``, ``y`` listos para dibujar."""

    name: str
    role: str
    x: list[Decimal]
    y: list[Decimal]


@dataclass
class Bench:
    kpi: list[dict] = field(default_factory=list)
    plots: dict[str, list[Trace]] = field(default_factory=dict)
    marks: dict[str, list[tuple[Decimal, Decimal, str]]] = field(default_factory=dict)
    solutions: list[dict] = field(default_factory=list)                    # {id, name, band, share, dc, series, on}
    pieces: list[dict] = field(default_factory=list)                       # la elegida, desde la carga: {text, note}
    chosen: int = 0
    steps: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    why: str = ""                                                          # por qué no hay redes
    netlist: str = ""
    checked: str = ""
    error: str = ""


# --------------------------------------------------------------------------- lo escrito

_NUM = r"(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:e[+-]?\d+)?"
_POLAR = re.compile(rf"^([+-]?{_NUM})([kmM]?)(?:∠|<|/_)([+-]?{_NUM})°?$", re.I)
_PART = re.compile(rf"([+-]?)(?:([ji])\*?({_NUM})?([kmM]?)|({_NUM})([kmM]?)\*?([ji]?))")
_PREFIX = {"k": Decimal(1000), "m": Decimal("0.001"), "M": Decimal(10) ** 6, "": Decimal(1)}


def _plain(text: str) -> Decimal:
    exponent = re.search(r"e([+-]?\d+)$", text, re.I)
    if exponent and abs(int(exponent[1])) > 15:
        raise RigError(f"El número {text} se sale de lo que se puede estudiar")
    return Decimal(text.replace(",", "."))


def complex_of(text: str, what: str) -> DecimalComplex:
    """``100+50j``, ``100 - j50``, ``j50``, ``50∠30°`` o ``1.2k``."""
    raw = re.sub(r"[\sΩ·]|ohm", "", text.replace("−", "-"))
    if m := _POLAR.match(raw):
        ctx = make_context()
        size, angle = _plain(m[1]) * _PREFIX[m[2]], _plain(m[3]) * decimal_pi(ctx) / 180
        return DecimalComplex(size * decimal_cos(angle, ctx), size * decimal_sin(angle, ctx))
    parts, at = {"re": [], "im": []}, 0
    while at < len(raw) and (m := _PART.match(raw, at)) and m.end() > at and (m[1] or not at):
        value = _plain(m[3] or m[5] or "1") * _PREFIX[m[4] or m[6] or ""] * (-1 if m[1] == "-" else 1)
        parts["im" if m[2] or m[7] else "re"].append(value)
        at = m.end()
    if at < len(raw) or not raw or max(map(len, parts.values())) > 1:
        raise RigError(f"{what} no se entiende: se escribe como 100+50j, 50∠30, abierto o corto")
    return DecimalComplex(sum(parts["re"], Decimal(0)), sum(parts["im"], Decimal(0)))


def _load(text: str, way: str, z0: Decimal, reactive: bool) -> tuple[M.RfLoad, DecimalComplex]:
    """La carga y su Γ. Sirve cualquier Γ, también 1 (abierto)."""
    word = text.strip().lower()
    one = DecimalComplex(Decimal(1), Decimal(0))
    if word in ("abierto", "circuito abierto", "inf", "∞"):
        return M.RfLoad(kind="open"), one
    if word in ("corto", "cortocircuito"):
        return M.RfLoad(kind="short"), -one
    v = complex_of(text, "La carga")
    if way == "gamma":
        if v == one:
            return M.RfLoad(kind="open"), one
        z = gamma_to_z(v)
    elif way == "y":
        if v.is_zero_exact():
            return M.RfLoad(kind="open"), one
        z = one / v / DecimalComplex(z0 / 1000, Decimal(0))
    else:
        z = v if way == "norm" else v / DecimalComplex(z0, Decimal(0))
    if z.squared_modulus() == 0:
        return M.RfLoad(kind="short"), -one
    if z == -one:
        raise RigError("Con Z_L = −Z_0 el coeficiente de reflexión es infinito")
    return M.RfLoad(DecimalComplex(z.re * z0, z.im * z0), "value", reactive), (z - one) / (z + one)


def _length(text: str, wave: Decimal) -> Decimal:
    """La longitud en λ. Negativa: lo escrito está medido a la entrada y se retrocede hacia la carga."""
    raw = text.strip().lower().replace("−", "-").replace(" ", "")
    if m := re.fullmatch(rf"([+-]?{_NUM})(λ|lambda|°|º|deg|mm|cm|m)?", raw):
        per = {"°": Decimal(1) / 360, "º": Decimal(1) / 360, "deg": Decimal(1) / 360, "mm": Decimal("0.001") / wave, "cm": Decimal("0.01") / wave, "m": 1 / wave}.get(m[2] or "", Decimal(1))
        turns = _plain(m[1]) * per
        if abs(turns) > 1000:
            raise RigError("Una línea de más de 1000 λ no se puede estudiar aquí")
        return turns
    raise RigError("La longitud se escribe en λ (0.125), en grados (45°) o en mm, cm o m")


# --------------------------------------------------------------------------- lo que se enseña

def _polar(z: DecimalComplex, ctx, digits: int = 3) -> str:
    size = z.modulus()
    return f"{numero(size, digits)} ∠ {numero(decimal_atan2(z.im, z.re, ctx) * 180 / decimal_pi(ctx), 4)}°" if size > Decimal("1e-15") else "0"


def _rect(z: DecimalComplex, unit: str = "", digits: int = 4) -> str:
    small = z.modulus() * Decimal("1e-15")
    re_, im = (Decimal(0) if abs(x) < small else x for x in (z.re, z.im))
    body = numero(re_, digits) if not im else f"{numero(re_, digits) + ' ' if re_ else ''}{'−' if im < 0 else '+' if re_ else ''}{' ' if re_ else ''}j{numero(abs(im), digits) if abs(im) != 1 else ''}"
    return f"{body} {unit}".strip()


def _swr(size: Decimal) -> Decimal | None:
    return (1 + size) / (1 - size) if size < 1 - Decimal("1e-15") else None


def _db(size: Decimal, ctx) -> Decimal | None:
    return -20 * decimal_log10(size, ctx) if size > EXACT else None


def _mm(turns: Decimal, wave: Decimal) -> str:
    return f"{numero(turns, 4)} λ ({magnitud(turns * wave, 'm')})"


def _points(gammas) -> tuple[list[Decimal], list[Decimal]]:
    return [g.re for g in gammas], [g.im for g in gammas]


_CARDS = ("0.2", "0.5", "1", "2", "5")


def chart_grid(ctx=None) -> list[Trace]:
    """Los círculos de r y los arcos de x de la carta, recortados al círculo unidad. La geometría es de ``rf.smith``."""
    c = ctx or make_context()
    tau = 2 * decimal_pi(c)

    def ring(cx, cy, radius, count=90):
        for k in range(count + 1):
            a = tau * k / count
            yield cx + radius * decimal_cos(a, c), cy + radius * decimal_sin(a, c)
    out = [Trace("", "axis", *map(list, zip(*ring(Decimal(0), Decimal(0), Decimal(1)), strict=True))), Trace("", "grid", [Decimal(-1), Decimal(1)], [Decimal(0), Decimal(0)])]
    for r in _CARDS:
        circle = resistance_circle(Decimal(r), c)
        out.append(Trace("", "grid", *map(list, zip(*ring(circle.center.re, circle.center.im, circle.radius), strict=True))))
    for x in _CARDS:
        for sign in (1, -1):
            circle = reactance_circle(Decimal(x) * sign, c)
            # de Γ = 1 al borde: el arco de dentro abarca 2·atan(x) vistos desde su centro
            half = 2 * decimal_atan2(Decimal(1), circle.radius, c)
            start = -sign * tau / 4
            pts = [(circle.center.re + circle.radius * decimal_cos(start - sign * half * k / 30, c), circle.center.im + circle.radius * decimal_sin(start - sign * half * k / 30, c)) for k in range(31)]
            out.append(Trace("", "grid", *map(list, zip(*pts, strict=True))))
    return out


_GRID: list[Trace] = []


def chart_labels() -> list[tuple[Decimal, Decimal, str]]:
    """Dónde va cada valor de r (en el eje) y de x (en el borde)."""
    out = [((r - 1) / (r + 1), Decimal(0), numero(r)) for r in map(Decimal, _CARDS)]
    for x in map(Decimal, _CARDS):
        for sign in (1, -1):
            g = (DecimalComplex(Decimal(-1), x * sign)) / DecimalComplex(Decimal(1), x * sign)
            out.append((g.re * Decimal("0.93"), g.im * Decimal("0.93"), f"{'−' if sign < 0 else ''}{numero(x)}"))
    return out


def _circle(radius: Decimal, name: str, role: str, ctx) -> Trace:
    tau = 2 * decimal_pi(ctx)
    turns = [tau * k / 90 for k in range(91)]
    return Trace(name, role, [radius * decimal_cos(a, ctx) for a in turns], [radius * decimal_sin(a, ctx) for a in turns])


def _piece(p: M.Piece, z0: Decimal, wave: Decimal) -> dict:
    how = {"series": "en serie", "shunt": "en paralelo"}.get(p.where, "")
    if p.part in ("L", "C"):
        return {"text": f"{magnitud(p.value, 'H' if p.part == 'L' else 'F')} {how}", "note": "bobina" if p.part == "L" else "condensador"}
    if p.where == "line":
        return {"text": f"Línea de {_mm(p.value, wave)}", "note": f"de {magnitud(p.z0, 'Ω')}"}
    return {"text": f"Stub {'en corto' if p.part == 'short' else 'abierto'} de {_mm(p.value, wave)}", "note": how}


def _short(net: M.MatchingNetwork) -> str:
    said = []
    for p in net.pieces:
        if p.part in ("L", "C"):
            said.append(f"{magnitud(p.value, 'H' if p.part == 'L' else 'F', 3)} {'serie' if p.where == 'series' else 'paralelo'}")
        elif p.where == "line":
            said.append(f"{numero(p.value, 3)} λ" + (f" de {magnitud(p.z0, 'Ω', 3)}" if net.family == "quarter" and p is net.pieces[-1] else ""))
        else:
            said.append(f"stub {'corto' if p.part == 'short' else 'abierto'} {numero(p.value, 3)} λ")
    return " + ".join(said)


def _blocks_dc(net: M.MatchingNetwork) -> str:
    """Si la continua llega a la carga: importa para alimentar un transistor o proteger de estática."""
    if any(p.where == "series" and p.part in ("C", "open") for p in net.pieces):
        return "cortada"
    return "a masa" if any(p.where == "shunt" and p.part in ("L", "short") and p.value for p in net.pieces) else "pasa"


def _rounded(net: M.MatchingNetwork, series: str) -> M.MatchingNetwork:
    return replace(net, pieces=tuple(replace(p, value=_near(p.value, series)) if p.part in ("L", "C") else p for p in net.pieces))


def _near(value: Decimal, series: str) -> Decimal:
    x = valor_e(Fraction(value), series)
    return Decimal(x.numerator) / Decimal(x.denominator)


def _netlist(net: M.MatchingNetwork, load: M.RfLoad, z0: Decimal, f: Decimal, ctx) -> str:
    """El circuito para Resolver: generador de Z₀, la red y la carga en serie."""
    if any(p.part not in ("L", "C") for p in net.pieces) or load.kind != "value":
        return ""

    def say(x: Decimal) -> str:
        return f"{x:.6g}".replace("E", "e").replace("+", "")
    lines, node, counts, w = ["V1 g 0 AC 1", f"R1 g a {say(z0)}"], "a", {"L": 0, "C": 0}, 2 * decimal_pi(ctx) * f
    names = iter("bcdef")

    def part(kind: str, value: Decimal, x: str, y: str) -> None:
        counts[kind] += 1
        lines.append(f"{kind}{counts[kind]} {x} {y} {say(value)}")
    for p in reversed(net.pieces):
        if p.where == "shunt":
            part(p.part, p.value, node, "0")
        else:
            after = next(names)
            part(p.part, p.value, node, after)
            node = after
    x = load.z.im
    if x:
        after = next(names)
        part("L" if x > 0 else "C", x / w if x > 0 else -1 / (w * x), node, after)
        node = after
    return "\n".join([*lines, f"R2 {node} 0 {say(load.z.re)}"])


def study(texts: dict[str, str]) -> Bench:
    """Todo lo de la pantalla. ``texts``: los campos, ``way``, ``family``, ``series``, ``reactive`` y ``pick`` (la red elegida)."""
    out = Bench()
    try:
        _fill(out, USUAL | {k: v for k, v in texts.items() if v or k in ("series", "reactive")})
    except RigError as exc:
        text = str(exc)
        return Bench(error=text[:1].upper() + text[1:])
    return out


def _fill(out: Bench, t: dict[str, str]) -> None:
    if not _GRID:
        _GRID.extend(chart_grid())
    c = make_context()
    z0, f, er = positive(t["z0"], "Z_0"), positive(t["f"], "La frecuencia"), positive(t["er"], "ε_r efectiva")
    limit, loss = number(t["swr"], "ROE admitida"), number(t["loss"].lower().replace("db", ""), "Pérdidas")
    if limit <= 1:
        raise RigError("La ROE admitida tiene que ser mayor que 1")
    if not 0 <= loss <= 100:
        raise RigError("Las pérdidas van de 0 a 100 dB")
    wave = wavelength(LIGHT / er.sqrt(), f).value
    turns = _length(t["length"], wave)
    load, gamma = _load(t["load"], t["way"], z0, t["reactive"] == "1")
    nepers = loss * decimal_ln10(c) / 20
    if turns < 0:                                                          # medido al otro lado: se deshace la línea y se sigue desde la carga de verdad
        turns = -turns
        gamma = rotate_along_line(gamma, DecimalComplex(-nepers, -2 * decimal_pi(c) * turns), Decimal(1), c)
        load, gamma = _load(f"{gamma.re:f}{gamma.im:+f}j", "gamma", z0, t["reactive"] == "1")
        out.notes.append(f"Longitud negativa: lo escrito está medido al principio de la línea. Quitados la línea y sus pérdidas, la carga es {_rect(load.z, 'Ω') if load.kind == 'value' else 'un abierto o un corto'}.")
    line = M.FeedLine(z0, turns, nepers)
    v, i = M.input_wave(line, load, ctx=c)
    zi = DecimalComplex(z0 * i.re, z0 * i.im)
    inside = (v - zi) / (v + zi)
    # el camino de la línea, por el otro lado: Γ girado como lo hace rf.smith
    turned = rotate_along_line(gamma, DecimalComplex(nepers, 2 * decimal_pi(c) * turns), Decimal(1), c)
    if (turned - inside).modulus() > EXACT * max(Decimal(1), inside.modulus()):
        raise RigError("Los dos cálculos de la línea no coinciden: no se da resultado")
    size, end = gamma.modulus(), inside.modulus()
    _kpis(out, load, gamma, inside, v, i, z0, turns, wave, c)
    span = [Decimal(k) / 48 for k in range(49)]
    walk = [rotate_along_line(gamma, DecimalComplex(nepers, 2 * decimal_pi(c) * turns), p, c) for p in span]
    reach = (limit - 1) / (limit + 1)
    smith = [*_GRID, _circle(reach, f"ROE = {numero(limit)}", "limit", c)]
    if size <= 1 + EXACT:
        smith.append(_circle(size, "ROE de la carga", "swr", c))
    if turns:
        smith.append(Trace("a lo largo de la línea", "line", *_points(walk)))
    marks = [(gamma.re, gamma.im, "carga")] + ([(inside.re, inside.im, "entrada")] if turns else [])
    out.plots["wave"] = _standing(gamma, nepers, turns, wave, c)
    if size > 1 + EXACT or end > 1 + Decimal("1e-9"):
        out.notes.append("|Γ| es mayor que 1: refleja más potencia de la que recibe. Solo lo hace un circuito activo; si es una medida, revisa la calibración, la longitud o las pérdidas.")
    if load.kind == "value" and t["way"] == "y":
        out.notes.append(f"Y_L = {t['load'].strip()} mS equivale a Z_L = {_rect(load.z, 'Ω')}.")
    _match(out, t, load, z0, f, wave, limit, reach, smith, marks, size, c)
    out.plots["smith"], out.marks["smith"] = smith, marks
    _steps(out, load, gamma, z0, turns, inside, c)


def _kpis(out: Bench, load: M.RfLoad, gamma, inside, v, i, z0, turns, wave, c) -> None:
    size, end = gamma.modulus(), inside.modulus()
    swr, loss = _swr(size), _db(size, c)
    power = 1 - size * size
    out.kpi = [
        {"name": "Γ de la carga", "value": _polar(gamma, c), "note": _rect(gamma)},
        {"name": "ROE", "value": "—" if size > 1 + EXACT else "∞" if swr is None else numero(swr), "note": "de la carga"},
        {"name": "Pérdidas de retorno", "value": "∞" if loss is None else f"{numero(loss)} dB", "note": "más es mejor"},
        {"name": "Potencia que entra", "value": f"{numero(power * 100)} %", "note": f"se pierden {numero(-10 * decimal_log10(power, c))} dB" if power > EXACT else "toda vuelve"},
    ]
    if load.kind == "value":
        y = DecimalComplex(Decimal(1000), Decimal(0)) / load.z
        out.kpi.append({"name": "Z_L", "value": _rect(load.z, "Ω"), "note": f"Y_L = {_rect(y, 'mS')}"})
    if turns:
        tiny = v.modulus() * Decimal("1e-15")
        z = "∞ (abierto)" if i.modulus() * z0 <= tiny else _rect(v / i, "Ω")
        out.kpi.append({"name": "Z a la entrada", "value": z, "note": f"a {_mm(turns, wave)} de la carga"})
        out.kpi.append({"name": "Γ a la entrada", "value": _polar(inside, c), "note": f"ROE {numero(_swr(end)) if _swr(end) else '∞'}"})
    if EXACT < size <= 1 + EXACT:
        top = decimal_atan2(gamma.im, gamma.re, c) / (2 * decimal_pi(c)) % 1
        top = (top + 1) % 1 / 2
        low = (top + Decimal("0.25")) % Decimal("0.5")
        out.kpi.append({"name": "Primer máximo de tensión", "value": _mm(top, wave), "note": "desde la carga; ahí Z = Z_0·ROE"})
        out.kpi.append({"name": "Primer mínimo", "value": _mm(low, wave), "note": "ahí Z = Z_0/ROE"})


def _standing(gamma, nepers, turns, wave, c) -> list[Trace]:
    """|V| y Z₀·|I| por la línea, con la onda incidente en la carga de 1 V."""
    far = max(abs(turns), Decimal("0.5"))
    per = nepers / turns if turns else Decimal(0)
    xs, volts, amps = [], [], []
    for k in range(121):
        d = far * k / 120
        g = rotate_along_line(gamma, DecimalComplex(per, 2 * decimal_pi(c)), d, c)
        grow = (per * d).exp()
        xs.append(d * wave)
        volts.append(grow * DecimalComplex(1 + g.re, g.im).modulus())
        amps.append(grow * DecimalComplex(1 - g.re, -g.im).modulus())
    return [Trace("|V|", "voltage", xs, volts), Trace("Z₀·|I|", "current", xs, amps)]


def _match(out: Bench, t, load, z0, f, wave, limit, reach, smith, marks, size, c) -> None:
    family = t["family"]
    if load.kind != "value" or load.z.re <= 0:
        out.why = "Una carga sin parte resistiva no absorbe potencia: no hay red sin pérdidas que la adapte." if load.kind != "value" or load.z.re == 0 else "Con una resistencia negativa no se busca adaptar: mira la estabilidad en «Amplificador de RF»."
        return
    if size <= Decimal("1e-4"):
        out.why = "La carga ya es Z_0, o casi: no hace falta adaptar."
        return
    nets = M.networks(family, load.z, z0, f, c)
    if not nets:
        out.why = "No hay ninguna red de este tipo para esta carga. Prueba otra."
        return
    nets = sorted(nets, key=lambda n: -_width(M.band(n, load, z0, f, reach, c)))
    series = t["series"] if family == "lc" and t["series"] in SERIES_E else ""
    out.chosen = min(int(t.get("pick", "0")) if t.get("pick", "0").isdigit() else 0, len(nets) - 1)
    worst = Decimal(0)
    for k, net in enumerate(nets):
        worst = max(worst, M.reflection(net, load, z0, f, ctx=c).modulus())
        real = _rounded(net, series) if series else net
        lo, hi = M.band(real, load, z0, f, reach, c) if not series or M.reflection(real, load, z0, f, ctx=c).modulus() <= reach else (Decimal(1), Decimal(1))
        got = _swr(M.reflection(real, load, z0, f, ctx=c).modulus())
        out.solutions.append({"id": k, "name": _short(real), "band": "ninguna" if lo == hi else f"{magnitud(lo * f, 'Hz') if lo else 'muy abajo'} a {magnitud(hi * f, 'Hz') if hi else 'muy arriba'}",
                              "share": "—" if lo is None or hi is None else f"{numero((hi - lo) * 100, 3)} %", "swr": numero(got) if got else "∞", "dc": _blocks_dc(net), "on": k == out.chosen})
    if worst > EXACT:
        out.solutions = []
        raise RigError("La comprobación de las redes no cierra: no se da resultado")
    net = _rounded(nets[out.chosen], series) if series else nets[out.chosen]
    out.checked = f"Cada red, resuelta pieza a pieza a {magnitud(f, 'Hz')}, deja |Γ| por debajo de 10⁻¹⁵."
    out.pieces = [_piece(p, z0, wave) for p in net.pieces]
    path = M.chart_path(net, load, z0, f, ctx=c)
    smith.append(Trace("red de adaptación", "match", *_points([g for leg in path for g in leg])))
    marks.append((path[-1][-1].re, path[-1][-1].im, "adaptada"))
    out.netlist = _netlist(net, load, z0, f, c)
    if series:
        out.notes.append(f"Con valores {series}: la ROE a {magnitud(f, 'Hz')} deja de ser 1. La tabla la da para cada red.")
    if family == "lc" and f >= 3 * 10 ** 9:
        out.notes.append("Por encima de unos 3 GHz las bobinas y condensadores sueltos dejan de parecerse a los ideales: mira su autorresonancia o usa líneas.")
    if family == "quarter":
        out.notes.append("La banda cuenta las dos líneas; un cuarto de onda de Z₀ muy alta o muy baja puede no poder fabricarse (en microstrip, de unos 20 a 120 Ω).")
    _sweeps(out, nets, series, load, z0, f, limit, reach, c)


def _width(ends) -> Decimal:
    lo, hi = ends
    return (hi if hi is not None else Decimal(30)) - (lo if lo is not None else Decimal(0))


def _sweeps(out: Bench, nets, series, load, z0, f, limit, reach, c) -> None:
    ends = [M.band(n, load, z0, f, reach, c) for n in nets]
    lo = min(e[0] or Decimal("0.3") for e in ends)
    hi = max(e[1] or Decimal(3) for e in ends)
    lo, hi = max(Decimal("0.05"), 1 - 2 * max(1 - lo, Decimal("0.05"))), min(Decimal(4), 1 + 2 * max(hi - 1, Decimal("0.05")))
    ratios = sorted({lo + (hi - lo) * k / 160 for k in range(161)} | {Decimal(1)})
    xs = [r * f for r in ratios]
    top, deep = 5 * limit, Decimal(50)
    swr, loss = [], []
    bare = M.MatchingNetwork("", ())
    for k, net in [(-1, bare), *((k, n) for k, n in enumerate(nets) if k != out.chosen), (out.chosen, nets[out.chosen])]:
        real = _rounded(net, series) if series else net
        sizes = [M.reflection(real, load, z0, f, r, c).modulus() for r in ratios]
        name, role = ("sin adaptar", "bare") if k < 0 else (f"red {k + 1}", "match" if k == out.chosen else "other")
        swr.append(Trace(name, role, xs, [min(top, _swr(s) or top) for s in sizes]))
        loss.append(Trace(name, role, xs, [min(deep, _db(s, c) or deep) for s in sizes]))
    swr.append(Trace(f"ROE = {numero(limit)}", "limit", [xs[0], xs[-1]], [limit, limit]))
    least = _db(reach, c)
    loss.append(Trace(f"{numero(least)} dB", "limit", [xs[0], xs[-1]], [least, least]))
    out.plots["swr"], out.plots["loss"] = swr, loss


def _steps(out: Bench, load, gamma, z0, turns, inside, c) -> None:
    if load.kind == "value":
        z = DecimalComplex(load.z.re / z0, load.z.im / z0)
        out.steps.append({"title": "Impedancia normalizada", "text": f"z_L = Z_L/Z_0 = {_rect(load.z) if not load.z.im else f'({_rect(load.z)})'}/{numero(z0)} = {_rect(z)}"})
        out.steps.append({"title": "Coeficiente de reflexión", "text": f"Γ_L = (z_L − 1)/(z_L + 1) = {_polar(gamma, c)}"})
    else:
        out.steps.append({"title": "Coeficiente de reflexión", "text": f"Γ_L = {'1: en abierto la onda vuelve igual' if load.kind == 'open' else '−1: en corto la onda vuelve cambiada de signo'}"})
    if _swr(gamma.modulus()):
        out.steps.append({"title": "ROE", "text": f"(1 + |Γ|)/(1 − |Γ|) = {numero(_swr(gamma.modulus()))}"})
    if turns:
        out.steps.append({"title": "Por la línea", "text": f"Γ gira −2βl = −720°·{numero(turns)} = {numero(-720 * turns)}° (hacia el generador, en el sentido de las agujas): Γ_ent = {_polar(inside, c)}"})
    if out.pieces:
        out.steps.append({"title": "La red, desde la carga", "text": " → ".join(f"{p['text']}{' ' + p['note'] if p['note'] in ('en serie', 'en paralelo') else ''}" for p in out.pieces)})
        family = {"lc": "La primera pieza lleva el punto al círculo de r = 1 o de g = 1; la segunda, al centro.", "stub_shunt": "La línea gira el punto hasta el círculo de conductancia 1; el stub quita la susceptancia que sobra.",
                  "stub_series": "La línea gira el punto hasta el círculo de resistencia 1; el stub quita la reactancia que sobra.", "quarter": "La línea gira el punto hasta el eje real; el cuarto de onda de Z = √(Z_0·R) lo lleva al centro."}
        out.steps.append({"title": "En la carta", "text": family[_family_of(out)]})


def _family_of(out: Bench) -> str:
    texts = " ".join(p["text"] for p in out.pieces)
    if "Stub" in texts:
        return "stub_shunt" if out.pieces[-1]["note"] == "en paralelo" else "stub_series"
    return "quarter" if "Línea" in texts else "lc"


__all__ = ["Bench", "EXAMPLES", "FAMILIES", "FIELDS", "PLOTS", "SERIES", "Trace", "USUAL", "WAYS", "chart_grid", "chart_labels", "complex_of", "study"]

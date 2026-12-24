# SPDX-License-Identifier: MIT
"""La pantalla «Sistemas discretos»: un sistema escrito como en clase y todo lo que se suele preguntar de él.

Las cuentas son de ``domain.signals.system_text`` y ``system_analysis``; aquí se redactan los pasos y se preparan las
gráficas. Cada resultado se comprueba por otro camino, y si no coincide no se da por bueno."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.signals import rational_z as R
from academic_core.domain.signals import system_analysis as A
from academic_core.domain.signals import system_text as W
from academic_core.domain.signals.errors import SignalsError

#: Sistemas de partida: (id, nombre, sistema, entrada).
EXAMPLES = (
    ("reverb", "Reverberador", "y[n] = x[n] + 0.8·y[n−50]", "3 + 2cos(2πn/4)"),
    ("echo", "Eco", "y[n] = x[n] − 0.5·x[n−10]", "p5[n+2]"),
    ("average", "Media móvil", "h[n] = p5[n]/5", "u[n]"),
    ("resonator", "Resonador", "y[n] = x[n] + 1.6·y[n−1] − 0.81·y[n−2]", "cos(2π·0.07·n)"),
    ("transfer", "Por H(z)", "H(z) = (1 + z^-1)/(1 − 0.9z^-1)", "0.5^n u[n]"),
    ("double", "Polo doble", "h[n] = (n+1)·0.5^n·u[n]", "u[n]"),
    ("centred", "Media centrada", "y[n] = (x[n−1] + x[n] + x[n+1])/3", "3cos(2πn/3) + 1"),
    ("unstable", "Inestable", "y[n] = x[n] + 1.2·y[n−1]", "δ[n]"),
)
VIEWS = (("size", "|H(F)|"), ("db", "En dB"), ("phase", "Fase"), ("delay", "Retardo de grupo"))
FORMS = {"equation": "Ecuación en diferencias, en reposo inicial", "impulse": "Respuesta impulsional", "transfer": "Función de transferencia, causal"}
_UP = str.maketrans("0123456789-+n", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿ")
#: muestras que se dibujan como mucho
_DRAWN = 260


@dataclass
class Line:
    """Una curva. ``role``: h, step, x, y, steady, size, level, phase, delay, pole, zero, circle."""

    name: str
    role: str
    x: list[float]
    y: list[float]


@dataclass
class Study:
    kpi: list[dict] = field(default_factory=list)
    form: str = ""
    formulas: list[tuple[str, str]] = field(default_factory=list)
    properties: list[dict] = field(default_factory=list)                    # {name, answer, good, why}
    roots: list[list[str]] = field(default_factory=list)
    region: list[str] = field(default_factory=list)
    impulse: list[str] = field(default_factory=list)
    frequency: list[dict] = field(default_factory=list)                     # {title, text}
    output: list[dict] = field(default_factory=list)
    output_error: str = ""
    inverse: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)                        # {text, ok, detail}
    plots: dict[str, list[Line]] = field(default_factory=dict)              # roots, h, step, size, db, phase, delay, out
    marks: dict[str, list[tuple[float, float, str]]] = field(default_factory=dict)
    band: float = 0.5                                                       # hasta dónde llega el eje de frecuencias
    code: str = ""
    error: str = ""


# --------------------------------------------------------------------------- #
# Escritura
# --------------------------------------------------------------------------- #

def num(v) -> str:
    """Un número como se escribe a mano: exacto si es corto, con cuatro cifras si no."""
    if isinstance(v, Fraction):
        short = Decimal(v.numerator) / Decimal(v.denominator)
        if Fraction(short) == v and len(short.normalize().as_tuple().digits) <= 6 and abs(short.adjusted()) < 7:
            return f"{short.normalize():f}".replace("-", "−").replace(".", ",")
        if v.denominator <= 99 and abs(v.numerator) <= 9999:
            return f"{v.numerator}/{v.denominator}".replace("-", "−")
    v = float(v)
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    if v == 0 or abs(v) < 1e-13:
        return "0"
    v = float(f"{v:.4g}")
    if 1e-3 <= abs(v) < 1e5:
        text = f"{Decimal(repr(float(f'{v:.4g}'))):f}"
        text = text.rstrip("0").rstrip(".") if "." in text else text
    else:
        head, tail = f"{v:.3e}".split("e")
        text = f"{head.rstrip('0').rstrip('.')}·10{sup(int(tail))}"
    return text.replace("-", "−").replace(".", ",")


def sup(n) -> str:
    return str(n).translate(_UP)


def angle(v: float) -> str:
    """Un ángulo en múltiplos de π si lo es, y si no en radianes."""
    turns = Fraction(v / math.pi).limit_denominator(60)
    if abs(float(turns) * math.pi - v) < 1e-9:
        top = {1: "π", -1: "−π"}.get(turns.numerator, f"{turns.numerator}π".replace("-", "−")) if turns else "0"
        return top if turns.denominator == 1 else f"{top}/{turns.denominator}"
    return f"{num(v)} rad"


def _spin(v: float) -> str:
    """e^(jv)."""
    return f"e^({'−' if v < 0 else ''}j{angle(abs(v)).replace(' rad', '')})"


def _count(n: int, what: str = "muestra") -> str:
    return f"{n} {what}{'' if n == 1 else 's'}"


def _shift(k: int, letter: str = "n") -> str:
    """``n − k`` como índice."""
    return letter if not k else f"{letter}{'−' if k > 0 else '+'}{abs(k)}"


def _sum(terms: list[tuple[object, str]], most: int = 14) -> str:
    """Suma con signos de pares (coeficiente, a qué multiplica)."""
    out = ""
    for i, (c, what) in enumerate(terms):
        if i == most:
            return f"{out} + … ({len(terms)} términos)"
        size = num(abs(c))
        body = what if size == "1" and what else f"{size}·{what}" if what else size
        out += (" − " if c < 0 else " + ") + body if out else ("−" if c < 0 else "") + body
    return out or "0"


def _poly(p: R.Poly, advance: int = 0, letter: str = "z") -> str:
    return _sum([(v, "" if k == advance else f"{letter}{sup(advance - k)}" if advance - k != 1 else letter) for k, v in enumerate(p) if v])


def transfer_text(h: W.Rational) -> str:
    top = _poly(h.num, h.advance)
    if h.den == R.ONE:
        return top
    if sum(1 for v in h.num if v) > 1:
        top = f"({top})"
    return f"{top} / ({_poly(h.den)})"


def equation_text(h: W.Rational) -> str:
    right = [(v, f"x[{_shift(k - h.advance)}]") for k, v in enumerate(h.num) if v] + [(-v, f"y[{_shift(k)}]") for k, v in enumerate(h.den) if v and k]
    return f"y[n] = {_sum(right, 20)}"


def _growth(m: A.Mode, i: str) -> str:
    if m.order == 1:
        return ""
    if m.order == 2:
        return f"({i}+1)·"
    if m.order == 3:
        return f"({i}+1)({i}+2)/2·"
    return f"C({i}+{m.order - 1}, {m.order - 1})·"


def _mode_text(m: A.Mode, paired: bool) -> tuple[float, str]:
    """(signo y tamaño, lo que multiplica) de una exponencial; con su conjugada si va emparejada."""
    size = abs(m.q)
    count = "i" if m.gap > 1 else _shift(m.offset)
    short = Fraction(m.q.real).limit_denominator(99)
    base = num(size) if m.q.imag else num(short if abs(float(short) - m.q.real) < 1e-14 else m.q.real)
    base = f"({base})" if "/" in base or "−" in base else base
    index = "ⁱ" if m.gap > 1 else sup(count.replace("−", "-")) if m.offset else "ⁿ"
    where = f"δ[n{'' if not m.offset else ('−' if m.offset > 0 else '+') + str(abs(m.offset))}−{m.gap if m.gap > 1 else ''}i]" if m.gap > 1 else f"u[{count}]"
    grow = _growth(m, count if m.gap == 1 and not m.offset else "i" if m.gap > 1 else f"({count})")
    power = "" if size == 1 and (m.q.real > 0 or m.q.imag) else f"{base}{index}·"
    if not paired:
        return m.coef.real, f"{grow}{power}{where}"
    turn, phase = cmath.phase(m.q), cmath.phase(m.coef)
    if turn < 0:
        turn, phase = -turn, -phase
    inside = f"{count}" if count in ("n", "i") else f"({count})"
    wave = angle(turn).replace(" rad", "")
    tail = "" if abs(phase) < 1e-9 else f" {'−' if phase < 0 else '+'} {angle(abs(phase)).replace(' rad', '')}"
    return 2 * abs(m.coef), f"{grow}{power}cos({wave}·{inside}{tail})·{where}"


def form_text(f: A.ClosedForm, name: str = "h") -> str:
    terms: list[tuple[object, str]] = [(v, f"δ[{_shift(k)}]") for k, v in f.spikes]
    left = list(f.modes)
    while left:
        m = left.pop(0)
        twin = next((o for o in left if (o.offset, o.order) == (m.offset, m.order) and abs(o.q - m.q.conjugate()) < 1e-9 * abs(m.q)), None) if m.q.imag else None
        if twin:
            left.remove(twin)
        terms.append(_mode_text(m, twin is not None))
    text = _sum([(Fraction(c).limit_denominator(10 ** 6) if not isinstance(c, Fraction) and abs(Fraction(c).limit_denominator(1000) - Fraction(c)) < 1e-12 else c, t) for c, t in terms], 12)
    return f"{name}[n] = " + (f"Σ (i ≥ 0) {text}" if any(m.gap > 1 for m in f.modes) and not f.spikes and len(terms) == 1 else text + (", sumando en i ≥ 0" if any(m.gap > 1 for m in f.modes) else ""))


def _where(e: A.Extreme) -> str:
    """Las frecuencias de un extremo: la primera y su repetición."""
    gap = round(1 / e.every)
    F = Fraction(e.F).limit_denominator(100000)
    first = num(F) if abs(float(F) - e.F) < 1e-12 else num(e.F)
    if gap == 1:
        return f"F = {first}" if e.F in (0.0, 0.5) else f"F = ±{first}"
    if e.F == 0:
        return f"F = l/{gap}"
    return f"F = {'' if abs(e.F * 2 * gap - 1) < 1e-9 else '±'}{first} + l/{gap}"


def _size(e: A.Extreme) -> str:
    return num(e.exact) if e.exact is not None else num(e.value)


def _root(z: complex) -> str:
    if not z.imag:
        return num(z.real)
    return f"{num(z.real)} {'+' if z.imag > 0 else '−'} j{num(abs(z.imag))}"


# --------------------------------------------------------------------------- #
# El estudio
# --------------------------------------------------------------------------- #

def study(system: str, entry: str, rate: str = "") -> Study:
    """``rate``: frecuencia de muestreo en Hz, si se quieren las frecuencias en Hz."""
    out = Study()
    try:
        written = W.read_system(system)
        fm = _rate(rate)
        _fill(out, written, entry, fm)
    except SignalsError as exc:
        return Study(error=exc.message)
    return out


def _rate(text: str) -> float | None:
    if not text.strip():
        return None
    from academic_core.application.circuit_rig import RigError, positive
    try:
        return float(positive(text, "La frecuencia de muestreo"))
    except RigError as exc:
        from academic_core.domain.signals.errors import SignalsStatus
        raise SignalsError(SignalsStatus.INVALID, str(exc)) from exc


def _hz(F: float, fm: float | None) -> str:
    from academic_core.application.circuit_tools import quantity
    return "" if fm is None else f" ({quantity(Decimal(repr(F * fm)), 'Hz')})"


def _fill(out: Study, written: W.WrittenSystem, entry: str, fm: float | None) -> None:
    given = written.h
    top, below, gone = R.reduce(given.num, given.den)
    h = W.rational(top, below, given.advance)
    zeros, poles = A.root_groups(h.num), A.root_groups(h.den)
    worst = max((p.side for p in poles), default=-1)
    form = A.closed_form(h)
    freq = A.Frequency(h)
    low, high = freq.extremes()
    out.form = FORMS[written.form]
    out.formulas = [("Ecuación", equation_text(given)), ("H(z)", "H(z) = " + transfer_text(given)), ("h[n]", form_text(form))]
    if R.degree(gone):
        lost = A.root_groups(gone)
        out.formulas.insert(2, ("Simplificada", "H(z) = " + transfer_text(h)))
        out.notes.append(f"Se cancelan ceros con polos en z = {', '.join(_root(p) for g in lost for p in g.points(4))}. " + (
            "Uno de ellos no está dentro de la circunferencia unidad: la salida no lo ve, pero al programar la ecuación tal cual el redondeo sí lo despierta y crece." if any(g.side >= 0 for g in lost)
            else "h[n] y H(F) son las de la función simplificada."))
    total = A.absolute_sum(h, form)
    _properties(out, h, poles, zeros, worst, total)
    _roots(out, h, zeros, poles, worst)
    _impulse(out, h, form, total)
    _response(out, h, freq, low, high, fm)
    _output(out, h, freq, entry, worst, fm)
    _inverse(out, h, zeros)
    _verify(out, h, form, freq, low, high, worst)
    line = A.linear_phase(h)
    out.kpi = [_kpi("Estabilidad", {-1: "estable", 0: "en el límite", 1: "inestable"}[worst], "BIBO: entrada acotada, salida acotada"),
               _kpi("Tipo", "FIR" if h.den == R.ONE else "IIR", f"dura {_count(_span(h))}" if h.den == R.ONE else "h[n] no se acaba"),
               _kpi("Máximo de |H(F)|", _size(high), _where(high)), _kpi("Mínimo de |H(F)|", _size(low), _where(low))]
    if worst < 0:
        out.kpi.append(_kpi("Ganancia en continua", num(_gain(h, 1)), "H(z) en z = 1"))
        if total:
            out.kpi.append(_kpi("Σ|h[n]|", _total(total), "la mayor |salida| con |x| ≤ 1"))
    if line:
        out.kpi.append(_kpi("Fase lineal", f"tipo {line[0]}", f"retrasa todas las frecuencias {num(line[1])} muestras" if line[1] else "no retrasa ninguna frecuencia"))
    out.code = "\n".join(("from scipy.signal import lfilter, freqz", "", f"b = [{', '.join(_literal(v) for v in h.num)}]", f"a = [{', '.join(_literal(v) for v in h.den)}]",
                          "y = lfilter(b, a, x)            # en MATLAB: y = filter(b, a, x)", *((f"# y[0] es la salida en n = {-h.advance}: el sistema se adelanta {h.advance}",) if h.advance else ())))


def _kpi(name: str, value: str, note: str = "") -> dict:
    return {"name": name, "value": value, "note": note}


def _span(h: W.Rational) -> int:
    ks = [k for k, v in enumerate(h.num) if v]
    return ks[-1] - ks[0] + 1


def _literal(v: Fraction) -> str:
    return repr(float(v)) if v.denominator != 1 else str(v.numerator)


def _gain(h: W.Rational, z: int) -> Fraction:
    return sum((v * z ** k for k, v in enumerate(h.num)), Fraction(0)) / sum((v * z ** k for k, v in enumerate(h.den)), Fraction(0))


def _total(t: A.AbsSum) -> str:
    if t.exact is not None:
        return num(t.exact)
    return num(t.high) if t.high - t.low < 1e-6 * t.high else f"entre {num(t.low)} y {num(t.high)}"


def _properties(out: Study, h: W.Rational, poles, zeros, worst: int, total) -> None:
    def add(name: str, good: bool, yes: str, no: str, why: str) -> None:
        out.properties.append({"name": name, "good": good, "answer": yes if good else no, "why": why})
    add("Linealidad", True, "lineal", "", "La salida es una suma de muestras de x (y de y) por constantes, partiendo del reposo: si x = a·x₁ + b·x₂, sale a·y₁ + b·y₂.")
    add("Invariancia", True, "invariante", "", "Los coeficientes no dependen de n: retrasar la entrada n₀ muestras retrasa la salida las mismas n₀.")
    add("Causalidad", h.advance == 0, "causal", "no causal", "Solo usa la muestra actual y las anteriores: h[n] = 0 para n < 0." if not h.advance
        else f"Usa x[n+{h.advance}], que aún no ha llegado: h[−{h.advance}] = {num(h.num[0])} ≠ 0. Con todo guardado se puede calcular; en tiempo real hay que retrasar la salida {_count(h.advance)}.")
    if h.den == R.ONE:
        why = f"h[n] tiene un número finito de muestras: Σ|h[n]| = {_total(total)} < ∞."
    else:
        r = max(p.radius for p in poles)
        why = f"El polo más alejado del origen tiene |p| = {num(r)}, {'menor que 1' if worst < 0 else 'justo 1' if worst == 0 else 'mayor que 1'}. "
        why += f"Σ|h[n]| = {_total(total)} < ∞." if worst < 0 and total else "h[n] no se apaga y Σ|h[n]| no converge: alguna entrada acotada da una salida que crece sin límite." if worst == 0 else "h[n] crece sin límite." if worst > 0 else ""
    add("Estabilidad", worst < 0, "estable", "no estable", why.strip())
    static = len([v for v in h.num if v]) == 1 and h.den == R.ONE and h.advance == 0 and bool(h.num[0])
    add("Memoria", static, "sin memoria", "con memoria", "Cada salida depende solo de la entrada en ese mismo n." if static else "La salida depende de muestras de otros instantes.")
    side = max((z.side for z in zeros), default=-1)
    first = next(k for k, v in enumerate(h.num) if v)
    good = side < 0 and worst < 0 and not first and not h.advance
    add("Fase mínima", good, "sí", "no", "Polos y ceros dentro de |z| = 1: tiene inverso causal y estable." if good else "Hace falta que ceros y polos estén dentro de |z| = 1 y que no haya un retardo puro: " + (
        "el sistema no es estable." if worst >= 0 else "hay ceros sobre |z| = 1 o fuera." if side >= 0 else f"aquí hay un retardo de {_count(first)}." if first else "aquí hay un adelanto."))


def _roots(out: Study, h: W.Rational, zeros, poles, worst: int) -> None:
    def rows(what: str, groups) -> None:
        for g in groups:
            if g.gap == 1:
                place = _root(g.power)
                polar = f"{num(g.radius)}·{_spin(g.angle)}" if g.power.imag or g.power.real < 0 else num(g.radius)
            else:
                turn = f"2πk/{g.gap}" if not g.angle else f"(2πk + {angle(cmath.phase(g.power)).replace(' rad', '')})/{g.gap}"
                place, polar = f"z{sup(g.gap)} = {_root(g.power)}", f"{num(g.radius)}·e^(j{turn}), k = 0…{g.gap - 1}"
            out.roots.append([what, place, polar, str(g.gap * g.times) if g.gap > 1 else str(g.times), {-1: "dentro", 0: "encima", 1: "fuera"}[g.side]])
    rows("Cero", zeros)
    rows("Polo", poles)
    origin = h.advance - R.degree(h.num) + R.degree(h.den)
    if origin:
        out.roots.append(["Cero" if origin > 0 else "Polo", "0", "0", str(abs(origin)), "dentro"])
    r = max((p.radius for p in poles), default=0.0)
    out.region = [f"Región de convergencia: |z| > {num(r)}" if poles else "Región de convergencia: todo el plano" + (" salvo z = 0" if R.degree(h.num) > h.advance else ""),
                  "Incluye |z| = 1: H(F) existe y el sistema es estable." if worst < 0 else "No incluye |z| = 1: el sistema no es estable, y H(F) no es una respuesta en régimen permanente."]
    if h.advance:
        out.region[0] += ", sin el infinito" if poles or R.degree(h.num) <= h.advance else " y z = ∞"
    turn = [2 * math.pi * k / 180 for k in range(181)]
    out.plots["roots"] = [Line("|z| = 1", "circle", [math.cos(t) for t in turn], [math.sin(t) for t in turn])]
    for name, role, groups, near in (("Ceros", "zero", zeros, origin > 0), ("Polos", "pole", poles, origin < 0)):
        pts = [z for g in groups for z in g.points()] + ([0j] if near else [])
        if pts:
            out.plots["roots"].append(Line(name, role, [z.real for z in pts], [z.imag for z in pts]))
    out.marks["roots"] = [(z.real, z.imag, f"×{t}") for z, t in [(g.points(1)[0], g.times) for g in (*zeros, *poles) if g.times > 1 and g.gap == 1] + ([(0j, abs(origin))] if abs(origin) > 1 else [])]


def _length(h: W.Rational) -> int:
    """Muestras que hay que calcular para ver cómo acaba."""
    if h.den == R.ONE:
        return len(h.num) + 2
    g, r = R.step(h.den), max(abs(p.power) for p in A.root_groups(h.den))
    turns = 12 if abs(r - 1) < 1e-9 else max(6, min(60, math.ceil(abs(math.log(0.02 if r < 1 else 50) / math.log(r)))))
    return min(60000, len(h.num) + g * turns)


def _draw(name: str, role: str, start: int, ys: list[float]) -> Line:
    pts = [(start + i, y) for i, y in enumerate(ys)]
    if len(pts) > _DRAWN:
        pts = [p for p in pts if abs(p[1]) > 1e-12] or pts
    pts = pts[:_DRAWN]
    return Line(name, role, [float(a) for a, _b in pts], [b for _a, b in pts])


def _impulse(out: Study, h: W.Rational, form: A.ClosedForm, total) -> None:
    n, lead = _length(h), min(3, max(1, _length(h) // 12))
    ys = A.respond(h, [1.0], n)
    out.plots["h"] = [_draw("h[n]", "h", -h.advance - lead, [0.0] * lead + ys)]
    steps = A.respond(h, [1.0] * n, n)
    out.plots["step"] = [_draw("s[n]", "step", -h.advance - lead, [0.0] * lead + steps)]
    if form.modes:
        out.impulse.append("Fracciones simples de H(z), y cada 1/(1 − p·z⁻¹) es pⁿ·u[n]. Los polos conjugados van juntos en un coseno." if any(m.q.imag for m in form.modes) else
                           "Fracciones simples de H(z), y cada 1/(1 − p·z⁻¹) es pⁿ·u[n]." if form.modes[0].gap == 1 else f"1/(1 − v) = 1 + v + v² + …, con v en potencias de z{sup(-form.modes[0].gap)}.")
    else:
        out.impulse.append("Se lee de H(z): cada c·z⁻ᵏ es c·δ[n−k].")
    if total:
        out.impulse.append(f"Ante un escalón, s[n] acaba en H(1) = {num(_gain(h, 1))}.")


def _trig(p: R.Poly) -> str | None:
    """|P(e^(j2πF))|² como suma de cosenos, si es corta."""
    ks = [(k, v) for k, v in enumerate(p) if v]
    if len(ks) > 4:
        return None
    rows: dict[int, Fraction] = {}
    for i, a in ks:
        for j, b in ks:
            rows[abs(i - j)] = rows.get(abs(i - j), Fraction(0)) + a * b
    return _sum([(v, "" if not k else f"cos(2π{'·' + str(k) if k > 1 else ''}F)") for k, v in sorted(rows.items()) if v])


def _response(out: Study, h: W.Rational, freq: A.Frequency, low, high, fm) -> None:
    out.frequency.append({"title": "H(F) es H(z) en z = e^(j2πF)", "text": "Existe porque los polos están dentro de |z| = 1." if out.region[1].startswith("Incluye") else "Los polos no están dentro de |z| = 1: la curva es H(z) sobre la circunferencia, no lo que haría el sistema con un coseno."})
    a, b = _trig(h.num), _trig(h.den)
    if a and b:
        out.frequency.append({"title": "Módulo al cuadrado", "text": f"|H(F)|² = {a}" if b == "1" else f"|H(F)|² = {a if len([v for v in h.num if v]) == 1 else '(' + a + ')'} / ({b})"})
    if math.isfinite(high.value) and high.value - low.value <= 1e-9 * high.value:
        out.frequency.append({"title": "Pasa todo", "text": f"|H(F)| = {_size(high)} en todas las frecuencias: solo cambia la fase."})
    else:
        out.frequency.append({"title": "Extremos", "text": f"Máximo {_size(high)} en {_where(high)}{_hz(high.F, fm)}. Mínimo {_size(low)} en {_where(low)}{_hz(low.F, fm)}. Con l entero." if freq.gap > 1
                              else f"Máximo {_size(high)} en {_where(high)}{_hz(high.F, fm)}. Mínimo {_size(low)} en {_where(low)}{_hz(low.F, fm)}. Se repite cada 1 en F."})
        if math.isfinite(high.value):
            cuts = freq.crossings(high.value / math.sqrt(2))
            if cuts:
                out.frequency.append({"title": "A −3 dB del máximo", "text": "F = " + "; ".join(num(c) + _hz(c, fm) for c in cuts[:6]) + (" …" if len(cuts) > 6 else "") + (f", y se repite cada 1/{freq.gap}." if freq.gap > 1 else ".")})
    count = min(4000, max(800, 24 * freq.gap))
    Fs = [i / (2 * count) for i in range(count + 1)]
    values = [freq.at(F) for F in Fs]
    seen = [(F, abs(v)) for F, v in zip(Fs, values, strict=True) if not math.isinf(abs(v))]
    scale = fm or 1.0
    out.band = scale / 2
    out.plots["size"] = [Line("|H(F)|", "size", [F * scale for F, _v in seen], [v for _F, v in seen])]
    floor = max(v for _F, v in seen) * 1e-5
    out.plots["db"] = [Line("|H(F)| (dB)", "size", [F * scale for F, _v in seen], [20 * math.log10(max(v, floor)) for _F, v in seen])]
    turns = [(F, math.degrees(cmath.phase(v))) for F, v in zip(Fs, values, strict=True) if 1e-9 < abs(v) < math.inf]
    out.plots["phase"] = [Line("Fase de H(F)", "phase", [F * scale for F, _v in turns], [v for _F, v in turns])]
    lags = [(F, d) for F in Fs[1:-1] if (d := freq.delay(F)) is not None]
    out.plots["delay"] = [Line("Retardo de grupo", "delay", [F * scale for F, _v in lags], [v for _F, v in lags])]
    out.marks["size"] = [(e.F * scale, e.value, f"{w} {_size(e)}") for w, e in (("máx.", high), ("mín.", low)) if math.isfinite(e.value)]


def _output(out: Study, h: W.Rational, freq: A.Frequency, entry: str, worst: int, fm) -> None:
    if not entry.strip():
        return
    first = None
    try:
        level, tones = W.read_tones(entry)
    except SignalsError as exc:
        first = exc
    if first is None:
        _steady(out, h, freq, level, tones, worst, fm)
        return
    try:
        x = W.read_sequence(entry)
    except SignalsError as exc:
        begins = any(w in W.normalize(entry) for w in ("u[", "delta[", "p_", "u(", "delta(")) or "cos" not in W.normalize(entry)
        out.output_error = (exc if begins else first).message
        return
    y = A.cascade(h, x)
    form = A.closed_form(y)
    out.output = [{"title": "Y(z) = H(z)·X(z)", "text": f"X(z) = {transfer_text(x)} ⇒ Y(z) = {transfer_text(y)}"}, {"title": "Vuelta a n", "text": form_text(form, "y")}]
    start = -y.advance + next(k for k, v in enumerate(y.num) if v)
    if y.den == R.ONE:
        size = _span(y)
        text = f"y[n] va de n = {num(Fraction(start))} a {num(Fraction(start + size - 1))}: {_count(size)}"
        out.output.append({"title": "Dónde vive", "text": text + (f" = {_span(x)} + {_span(h)} − 1." if x.den == h.den == R.ONE and size == _span(x) + _span(h) - 1 else ".")})
    else:
        out.output.append({"title": "Dónde vive", "text": f"Empieza en n = {num(Fraction(start))} y no se acaba."})
        out.output.append({"title": "Al final", "text": _ending(y)})
    count = _length(y)
    lead = min(3, max(1, count // 12))
    begin = -max(x.advance, y.advance)
    xs, ys = A.respond(x, [1.0], count), A.respond(y, [1.0], count)
    pad = lambda v, a: [0.0] * (lead + (-a - begin)) + v                                          # noqa: E731
    out.plots["out"] = [_draw("x[n]", "x", begin - lead, pad(xs, x.advance)), _draw("y[n]", "y", begin - lead, pad(ys, y.advance))]
    # la misma salida por la recursión de la ecuación, muestra a muestra
    direct = A.respond(W.Rational(h.num, h.den), xs, count)
    offset = (h.advance + x.advance) - y.advance
    miss = max((abs(direct[i + offset] - ys[i]) for i in range(count - offset)), default=0.0)
    worth = max(map(abs, ys)) or 1.0
    out.checks.append({"text": "y[n]: Y(z) antitransformada y la ecuación muestra a muestra dan lo mismo", "ok": miss <= 1e-8 * worth, "detail": f"{count} muestras; la mayor diferencia es {num(miss / worth)} del máximo."})


def _ending(y: W.Rational) -> str:
    """Teorema del valor final: lím (1 − z⁻¹)·Y(z) en z = 1, si lo demás está dentro de |z| = 1."""
    poles = A.root_groups(y.den)
    side = max((p.side for p in poles), default=-1)
    if side < 0:
        return "y[n] → 0."
    if side > 0:
        return "Crece sin límite."
    rest, left = R.divide(y.den, (Fraction(1), Fraction(-1)))
    if left == R.ZERO and all(p.side < 0 for p in A.root_groups(rest)):
        return f"y[n] → {num(_gain(W.Rational(y.num, rest), 1))}, que es lím (1 − z⁻¹)·Y(z) en z = 1."
    return "Crece sin límite: tiene polos repetidos sobre |z| = 1." if any(p.side == 0 and p.times > 1 for p in poles) else "No se apaga ni crece: se queda oscilando."


def _wave(size: float, F, phase: float) -> str:
    F = F if isinstance(F, Fraction) else float(F)
    tail = "" if abs(phase) < 1e-9 else f" {'−' if phase < 0 else '+'} {angle(abs(phase)).replace(' rad', '')}"
    return f"cos(2π·{num(F)}·n{tail})"


def _steady(out: Study, h: W.Rational, freq: A.Frequency, level: float, tones, worst: int, fm) -> None:
    if worst >= 0:
        out.output_error = "Con una entrada que dura siempre no hay régimen permanente: el sistema no es estable."
        return
    rows, parts, wave = [], [], []
    if level:
        gain = _gain(h, 1)
        rows.append(f"Continua: H(0) = {num(gain)} ⇒ {num(level)}·{'(' + num(gain) + ')' if gain < 0 else num(gain)} = {num(level * float(gain))}.")
        parts.append((level * float(gain), ""))
    for t in tones:
        H = freq.at(float(t.F))
        if t.F == Fraction(1, 2):
            H = complex(H.real)
        size, phase = t.size * abs(H), t.phase + cmath.phase(H)
        phase -= 2 * math.pi * math.floor((phase + math.pi - 1e-12) / (2 * math.pi))
        here = _root(H if abs(H.imag) > 1e-12 * abs(H) else complex(H.real)) + f" = {num(abs(H))}∠{angle(cmath.phase(H))}" if abs(H) > 1e-12 else "0"
        rows.append(f"F = {num(t.F)}{_hz(float(t.F), fm)}: H = {here} ⇒ amplitud {num(t.size)}·{num(abs(H))} = {num(size)}" + (": no pasa." if size < 1e-9 * t.size else "."))
        if size >= 1e-9 * t.size:
            parts.append((size, _wave(size, t.F, phase)))
        wave.append((size, float(t.F), phase))
    out.output = [{"title": "Cada componente se multiplica por H en su frecuencia", "text": " ".join(rows) or "La entrada es 0."}, {"title": "Régimen permanente", "text": "y[n] = " + _sum([(c if not t else round(c, 14), t) for c, t in parts])}]
    settled = [level * float(_gain(h, 1)) + sum(s * math.cos(2 * math.pi * math.fmod(F * n, 1.0) + p) for s, F, p in wave) for n in range(48)]
    warm = 0 if h.den == R.ONE else math.ceil(math.log(1e-9) / math.log(max(p.radius for p in A.root_groups(h.den))))
    warm += len(h.num)
    out.plots["out"] = [_draw("y[n] en régimen permanente", "steady", 0, settled)]
    if warm > 60000:
        out.notes.append(f"Tarda unas {warm} muestras en llegar al régimen permanente: no se ha simulado para comprobarlo.")
        return
    # simulada con la entrada puesta desde mucho antes, para que el transitorio haya pasado en n = 0
    xs = [level + sum(t.size * math.cos(2 * math.pi * math.fmod(float(t.F) * (n - warm + h.advance), 1.0) + t.phase) for t in tones) for n in range(warm + 48)]
    ran = A.respond(W.Rational(h.num, h.den), xs, warm + 48)[warm:]
    miss, worth = max(abs(a - b) for a, b in zip(settled, ran, strict=True)), max(abs(level) + sum(t.size for t in tones), 1e-300) * max(1.0, max(map(abs, settled)))
    out.checks.append({"text": "Régimen permanente: la fórmula y la ecuación simulada dan lo mismo", "ok": miss <= 1e-6 * worth, "detail": f"Tras {warm} muestras de transitorio, la mayor diferencia es {num(miss)}."})
    out.plots["out"].append(_draw("x[n]", "x", 0, [level + sum(t.size * math.cos(2 * math.pi * math.fmod(float(t.F) * n, 1.0) + t.phase) for t in tones) for n in range(48)]))


def _inverse(out: Study, h: W.Rational, zeros) -> None:
    g = A.inverse(h)
    first = next(k for k, v in enumerate(h.num) if v)
    out.inverse.append({"title": "H_inv(z) = 1/H(z)", "text": f"H_inv(z) = {transfer_text(g)}"})
    side = max((z.side for z in zeros), default=-1)
    if side < 0 and not g.advance:
        out.inverse.append({"title": "Causal y estable", "text": "Los ceros de H(z), que son los polos del inverso, están dentro de |z| = 1."})
    elif side < 0:
        out.inverse.append({"title": "Estable, pero no causal", "text": f"H(z) retrasa {_count(first)} y el inverso tendría que adelantarlas. Aceptando ese retardo, z{sup(-g.advance)}·H_inv(z) es causal y deja la señal retrasada {g.advance}."})
    elif side == 0:
        out.inverse.append({"title": "No es estable", "text": "Hay ceros sobre |z| = 1: esas frecuencias se pierden en H(z) y no se pueden recuperar."})
    else:
        out.inverse.append({"title": "No es causal y estable a la vez", "text": "Hay ceros fuera de |z| = 1. El inverso causal crece sin límite" + ("; el estable existe, pero responde antes de tiempo." if all(z.side for z in zeros) else ".")})
    out.inverse.append({"title": "Ecuación", "text": equation_text(g).replace("x[", "w[").replace("y[", "x[").replace("w[", "y[")})


def _verify(out: Study, h: W.Rational, form: A.ClosedForm, freq: A.Frequency, low, high, worst: int) -> None:
    count = min(_length(h), 3000)
    ys = A.respond(h, [1.0], count)
    values: dict[int, float] = {}
    for k, v in form.spikes:
        values[k] = values.get(k, 0.0) + float(v)
    for m in form.modes:
        i, value = 0, 1.0 + 0j
        while m.offset + m.gap * i < count - h.advance:
            n = m.offset + m.gap * i
            values[n] = values.get(n, 0.0) + (m.coef * math.comb(i + m.order - 1, m.order - 1) * value).real
            i, value = i + 1, value * m.q
    miss, worth = max(abs(values.get(i - h.advance, 0.0) - y) for i, y in enumerate(ys)), max(map(abs, ys)) or 1.0
    ok = miss <= 1e-8 * worth
    out.checks.append({"text": "h[n]: la fórmula y la ecuación muestra a muestra dan lo mismo", "ok": ok, "detail": f"{count} muestras; la mayor diferencia es {num(miss / worth)} del máximo."})
    if not ok:
        out.notes.append("La fórmula de h[n] no coincide con la recursión: fíate de la gráfica, no de la fórmula.")
    if worst < 0 and count < 3000:
        # Parseval: la energía sumada en n y la integral de |H(F)|² en un periodo
        long = A.respond(h, [1.0], min(60000, count * 6))
        energy = math.fsum(v * v for v in long)
        points = max(4096, 16 * max(len(h.num), len(h.den)))
        area = math.fsum(abs(freq.at(i / points)) ** 2 for i in range(points)) / points
        out.checks.append({"text": "Energía: Σ h[n]² y la integral de |H(F)|² coinciden (Parseval)", "ok": abs(energy - area) <= 1e-6 * area, "detail": f"{num(energy)} y {num(area)}."})
    if math.isfinite(high.value) and max(len(freq._num), len(freq._den)) <= 12:
        from academic_core.domain.signals.transfer_function import TransferFunctionZ
        e = TransferFunctionZ([float(v) for v in freq._num], [float(v) for v in freq._den]).frequency_response_extrema()
        same = abs(e.max_magnitude - high.value) <= 1e-6 * high.value and abs(e.min_magnitude - low.value) <= 1e-6 * high.value
        out.checks.append({"text": "Extremos: la búsqueda fina y los ceros de la derivada de |H|² dan lo mismo", "ok": same, "detail": f"Derivada: máximo {num(e.max_magnitude)}, mínimo {num(e.min_magnitude)}."})


__all__ = ["EXAMPLES", "VIEWS", "Line", "Study", "num", "study"]

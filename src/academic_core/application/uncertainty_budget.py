# SPDX-License-Identifier: MIT
"""«Medida e incertidumbre»: el presupuesto de una medida, desde las lecturas y la hoja del instrumento.

Una magnitud junta todo lo que se sabe de ella (lecturas repetidas, resolución, exactitud, certificado) y cada cosa
es una fila del presupuesto. La propagación, la cobertura y el sorteo son del motor (``gum`` y ``metrology``)."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from decimal import Decimal, localcontext

from academic_core.application.circuit_rig import RigError, number, positive
from academic_core.domain.circuits import gum
from academic_core.domain.circuits.circuits.lectura_respuesta import numero
from academic_core.domain.circuits.equations import ALLOWED_FUNCS, CONSTANTS, EquationError
from academic_core.domain.circuits.metrology import o2_propagate as budget
from academic_core.domain.circuits.metrology.errors import MetrologyError
from academic_core.domain.circuits.metrology.o4_significant import format_result
from academic_core.domain.circuits.metrology.o7_montecarlo import simular_gum
from academic_core.domain.circuits.units import UnitError, parse_unit

SHAPES = (("rect", "Rectangular", "√3", 3), ("tri", "Triangular", "√6", 6), ("arc", "En U (arcoseno)", "√2", 2))
#: Lo que se escribe de cada magnitud: (clave, símbolo, qué es).
ROW = (("name", "Nombre", "como sale en el modelo"), ("unit", "Unidad", "V, mA, kΩ… o nada"), ("obs", "Lecturas", "una o varias, separadas por ;"), ("res", "Resolución", "un paso de la pantalla"),
       ("spec", "Exactitud", "± 0.5% + 2d, 0.1%FS o un valor"), ("fs", "Fondo de escala", "si la exactitud lleva %FS"), ("shape", "Reparto", "dentro de ±exactitud"), ("cert", "U del certificado", "expandida"),
       ("kc", "k", "del certificado"), ("u", "u directa", "típica, si ya se conoce"), ("nu", "ν", "de la u directa; vacío: ∞"))
TOP = (("y", "Magnitud", "lo que se quiere saber", "R"), ("eq", "Modelo", "con los nombres de abajo", "V/I"), ("unit", "Unidad", "del resultado", "Ω"), ("p", "Cobertura", "%", "95"), ("k", "k fijo", "en vez de la cobertura", ""),
       ("lo", "Mínimo admitido", "para decidir si cumple", ""), ("hi", "Máximo admitido", "para decidir si cumple", ""), ("corr", "Correlación", "V, I: 0.4", ""), ("together", "Lecturas a la vez", "", ""))
KEYS = {k for k, *_ in ROW}
MAX_ROWS, SAMPLES, SEED = 20, 10000, 1

_VI = ("Resistencia con voltímetro y amperímetro", {}, (
    {"name": "V", "unit": "V", "obs": "5.003; 5.001; 5.004; 5.002; 5.003", "res": "0.001", "spec": "0.5% + 2d"}, {"name": "I", "unit": "mA", "obs": "2.01; 2.00; 2.01; 2.02; 2.01", "res": "0.01", "spec": "1% + 3d"}))
#: (id, nombre, datos del modelo, magnitudes)
EXAMPLES = (
    ("ohm", *_VI),
    ("rc", "Corte de un filtro RC por tolerancias", {"y": "f_c", "eq": "1/(2*pi*R*C)", "unit": "Hz"}, ({"name": "R", "unit": "kΩ", "obs": "10", "spec": "1%"}, {"name": "C", "unit": "nF", "obs": "15", "spec": "5%"})),
    ("gain", "Ganancia en dB con un osciloscopio", {"y": "G", "eq": "20*log10(Vo/Vi)", "unit": ""}, ({"name": "Vo", "unit": "V", "obs": "3.14", "res": "0.02", "spec": "3%"}, {"name": "Vi", "unit": "mV", "obs": "102", "res": "1", "spec": "3%"})),
    ("shunt", "Corriente con un shunt calibrado", {"y": "I", "eq": "V/R", "unit": "A"}, ({"name": "V", "unit": "mV", "obs": "48.12; 48.15; 48.11; 48.14", "res": "0.01", "spec": "0.05% + 3d"}, {"name": "R", "unit": "mΩ", "obs": "9.998", "cert": "0.004", "kc": "2"})),
    ("meter", "Calibrar un multímetro a 100 V", {"y": "E", "eq": "Vx - Vs + dr", "unit": "V", "lo": "-0.2", "hi": "0.2"}, (
        {"name": "Vx", "unit": "V", "obs": "100.1", "res": "0.1"}, {"name": "Vs", "unit": "V", "obs": "100.0", "cert": "0.002", "kc": "2", "spec": "0.011"}, {"name": "dr", "unit": "V", "obs": "0"})),
    ("impedance", "Resistencia de una impedancia, con las tres lecturas a la vez", {"y": "R", "eq": "V*cos(phi)/I", "unit": "Ω", "together": "1"}, (
        {"name": "V", "unit": "V", "obs": "5.007; 4.994; 5.005; 4.990; 4.999"}, {"name": "I", "unit": "mA", "obs": "19.663; 19.639; 19.640; 19.685; 19.678"}, {"name": "phi", "unit": "", "obs": "1.0456; 1.0438; 1.0468; 1.0428; 1.0433"})),
)


@dataclass(frozen=True)
class Part:
    """Una causa de incertidumbre de una magnitud: una fila del presupuesto."""

    name: str
    what: str
    how: str
    quantity: gum.InputQuantity


@dataclass
class Budget:
    said: str = ""                                                         # «R = (2489 ± 27) Ω»
    kpi: list[dict] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)                         # {name, what, type, u, nu, c, share, percent}
    steps: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    bins: tuple = ()                                                       # (borde izquierdo, derecho, densidad)
    bell: tuple = ()                                                       # la campana del GUM
    marks: tuple = ()
    simulated: list[dict] = field(default_factory=list)
    verdict: dict = field(default_factory=dict)                            # {ok, text, note}
    unit: str = ""
    csv: str = ""
    error: str = ""


def _text(v, digits: int = 4) -> str:
    return numero(float(v), digits) if digits != 4 else numero(float(v))


def _with(v, unit: str) -> str:
    return f"{_text(v)} {unit}".strip()


def _list(text: str, what: str) -> list[Decimal]:
    parts = [p for p in re.split(r"[;\n]|\s{2,}", text) if p.strip()]
    if not parts:
        raise RigError(f"Falta la lectura de {what}")
    if len(parts) > 1000:
        raise RigError(f"{what} tiene más de 1000 lecturas")
    return [number(p, f"la lectura de {what}") for p in parts]


_TERM = re.compile(r"^(?P<n>.+?)\s*(?:(?P<fs>%\s*(?:fs|fe|f\.?\s?e\.?|rng|rango|range))|(?P<pct>%\s*(?:rdg|lect\w*)?)|(?P<d>d|dgt|dgts|díg\w*|dig\w*|cuentas|lsd))$", re.I)


def half_width(spec: str, reading: Decimal, resolution: Decimal | None, scale: Decimal | None, what: str) -> tuple[Decimal, str]:
    """La semianchura que dice una hoja de datos (``0.5% + 2d``) y cómo sale."""
    total, said = Decimal(0), []
    for raw in spec.replace("±", "").strip().strip("()").split("+"):
        term, m = raw.strip(), _TERM.match(raw.strip())
        if not term:
            raise RigError(f"La exactitud de {what} no se entiende. Escribe, por ejemplo, 0.5% + 2d")
        value = number(m["n"] if m else term, f"la exactitud de {what}")
        if value < 0:
            raise RigError(f"La exactitud de {what} se escribe sin signo")
        if m is None:
            total += value
            said.append(_text(value))
        elif m["pct"]:
            total += value / 100 * abs(reading)
            said.append(f"{_text(value)} % de {_text(abs(reading))}")
        elif m["fs"]:
            if scale is None:
                raise RigError(f"Falta el fondo de escala de {what}: la exactitud lleva un % de él")
            total += value / 100 * abs(scale)
            said.append(f"{_text(value)} % de {_text(abs(scale))}")
        else:
            if resolution is None:
                raise RigError(f"Falta la resolución de {what}: la exactitud cuenta dígitos")
            total += value * resolution
            said.append(f"{_text(value)}·{_text(resolution)}")
    return total, " + ".join(said)


def _parts(row: dict[str, str]) -> tuple[Decimal, list[Part], int]:
    """El valor de una magnitud, sus causas de incertidumbre y cuántas lecturas tiene."""
    name, unit = row["name"], row["unit"]
    read = _list(row["obs"], name)
    opt = {k: positive(row[k], f"{what} de {name}") if row[k] else None for k, what in (("res", "la resolución"), ("fs", "el fondo de escala"), ("cert", "la U del certificado"), ("u", "la u"), ("nu", "los grados de libertad"))}
    value = sum(read) / len(read)
    out: list[Part] = []

    def add(what: str, how: str, u: Decimal, kind: str, law: str, nu: float = math.inf) -> None:
        tag = f"{name}__{len(out)}"
        out.append(Part(name, what, f"u = {how} = {_with(u, unit)}", gum.InputQuantity(tag, Decimal(0), unit, u, kind, law, nu)))
    if len(read) > 1:
        mean, u, nu = gum.type_a_from_observations(read)
        if u:
            add("Repetición", f"s/√n = {_text(u * Decimal(len(read)).sqrt())}/√{len(read)}", u, "A", "student_t", nu)
    if opt["res"]:
        u, _nu = gum.type_b_resolution(opt["res"])
        add("Resolución", f"({_text(opt['res'])}/2)/√3", u, "B", "rectangular")
    if row["spec"]:
        a, said = half_width(row["spec"], value, opt["res"], opt["fs"], name)
        shape = next((s for s in SHAPES if s[0] == row["shape"]), SHAPES[0])
        rule = {"rect": gum.type_b_rectangular, "tri": gum.type_b_triangular, "arc": gum.type_b_ushape}[shape[0]]
        law = {"rect": "rectangular", "tri": "triangular", "arc": "ushape"}[shape[0]]
        if a:
            add("Exactitud", f"a/{shape[2]}, con a = {said} = {_with(a, unit)}", rule(a)[0], "B", law)
    if opt["cert"]:
        k = positive(row["kc"] or "2", f"la k del certificado de {name}")
        add("Certificado", f"U/k = {_text(opt['cert'])}/{_text(k)}", opt["cert"] / k, "B", "normal")
    if opt["u"]:
        nu = float(opt["nu"]) if opt["nu"] else math.inf
        add("Dada", "la escrita", opt["u"], "B", "student_t" if opt["nu"] else "normal", nu)
    return value, out, len(read)


_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_RESERVED = {*ALLOWED_FUNCS, *CONSTANTS}


def _clean(rows: list[dict]) -> list[dict[str, str]]:
    out = [{k: str(r.get(k, "")).strip() for k in KEYS} for r in rows]
    out = [r for r in out if any(v for k, v in r.items() if k != "shape")]
    if not out:
        raise RigError("Añade al menos una magnitud")
    if len(out) > MAX_ROWS:
        raise RigError(f"Como mucho {MAX_ROWS} magnitudes")
    seen: set[str] = set()
    for r in out:
        name = r["name"]
        if not _NAME.fullmatch(name) or "__" in name or name in _RESERVED:
            raise RigError(f"«{name}» no vale como nombre: letras sin acento, cifras y _, y que no sea una función" if name else "Hay una magnitud sin nombre")
        if name in seen:
            raise RigError(f"Hay dos magnitudes que se llaman {name}")
        seen.add(name)
        _unit(r["unit"], f"de {name}")
    return out


def _unit(text: str, what: str) -> None:
    if text and text != "1":
        try:
            parse_unit(text)
        except UnitError as exc:
            raise RigError(f"No conozco la unidad «{text}» {what}. Déjala vacía si no la tiene") from exc


def _pairs(text: str, readings: dict[str, int], parts: dict[str, list[Part]]) -> list[tuple[str, str, Decimal]]:
    """``V, I: 0.4``. Solo entre magnitudes con una única causa: con varias no se sabe a cuál se refiere."""
    out = []
    for raw in filter(str.strip, re.split(r"[;\n]", text)):
        m = re.fullmatch(r"\s*(\w+)\s*,\s*(\w+)\s*:\s*(.+)", raw)
        if m is None:
            raise RigError("La correlación se escribe así: V, I: 0.4")
        r = number(m[3], "la correlación")
        if abs(r) > 1:
            raise RigError("Una correlación va de −1 a 1")
        for n in (m[1], m[2]):
            if n not in parts:
                raise RigError(f"La correlación habla de {n}, que no está en la tabla")
            if len(parts[n]) != 1:
                raise RigError(f"{n} tiene {len(parts[n])} causas de incertidumbre: no se sabe a cuál se refiere la correlación. Para lecturas tomadas a la vez, marca «Lecturas a la vez»")
        if m[1] == m[2]:
            raise RigError("La correlación es entre dos magnitudes distintas")
        out.append((parts[m[1]][0].quantity.name, parts[m[2]][0].quantity.name, r))
    return out


def _together(rows: list[dict], parts: dict[str, list[Part]]) -> list[tuple[str, str, Decimal]]:
    """Las correlaciones de las medias cuando las lecturas se han tomado a la vez (GUM 5.2.3)."""
    many = {r["name"]: _list(r["obs"], r["name"]) for r in rows if parts[r["name"]] and parts[r["name"]][0].what == "Repetición"}
    if len(many) < 2 or len({len(v) for v in many.values()}) != 1:
        raise RigError("Para tratarlas como tomadas a la vez hacen falta dos o más magnitudes con el mismo número de lecturas")
    names, out = list(many), []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            x, y = many[a], many[b]
            mx, my = sum(x) / len(x), sum(y) / len(y)
            sxy, sxx, syy = (sum((p - s) * (q - t) for p, q in zip(u, v, strict=True)) for u, v, s, t in ((x, y, mx, my), (x, x, mx, mx), (y, y, my, my)))
            out.append((parts[a][0].quantity.name, parts[b][0].quantity.name, max(Decimal(-1), min(Decimal(1), sxy / (sxx * syy).sqrt()))))
    return out


def study(top: dict[str, str], rows: list[dict]) -> Budget:
    """El presupuesto entero. Un dato que no vale no lanza: va en ``error``."""
    out = Budget()
    try:
        with localcontext() as ctx:
            ctx.prec = 40
            _fill(out, {k: str(top.get(k, d)).strip() for k, _n, _w, d in TOP}, _clean(rows))
    except (RigError, MetrologyError, EquationError, UnitError, ArithmeticError, ValueError, KeyError) as exc:
        return Budget(error=_said(exc))
    return out


_ERRORS = (("incompatible dimensions", "El modelo suma o compara magnitudes que no se miden en lo mismo. Un número suelto no lleva unidades"), ("incompatible with declared", "El modelo no da la unidad pedida. Déjala vacía para ver la que sale"), ("dimensionless", "El argumento de una función tiene que ir sin unidades"),
           ("square dimensions", "La raíz de esa unidad no es ninguna unidad conocida. Deja las unidades vacías"), ("semi-definite", "Esas correlaciones no pueden darse a la vez"), ("division", "El modelo divide por cero con esos valores"), ("zero", "El modelo divide por cero con esos valores"))


def _said(exc: Exception) -> str:
    text = str(exc)
    if isinstance(exc, RigError):
        return text[:1].upper() + text[1:]
    low = text.lower()
    return next((say for key, say in _ERRORS if key in low), "El modelo no se puede calcular con esos valores. Se escribe con los nombres de la tabla, números, + − * / ^, paréntesis, pi, sqrt, exp, log, log10, sin, cos, tan…")


def _fill(out: Budget, top: dict[str, str], rows: list[dict[str, str]]) -> None:
    eq = top["eq"].replace("^", "**").replace("·", "*").replace("−", "-").replace(",", ".")
    y = top["y"] or "Y"
    if not eq:
        raise RigError("Falta el modelo")
    if "=" in eq:
        raise RigError("En el modelo va solo lo de la derecha del igual")
    if len(eq) > 500:
        raise RigError("El modelo es demasiado largo")
    _unit(top["unit"], "del resultado")
    used = set(_NAME.findall(re.sub(r"\d+(?:\.\d+)?[eE][+-]?\d+", "0", eq))) - _RESERVED
    known = {r["name"] for r in rows}
    if used - known:
        raise RigError(f"El modelo usa {', '.join(sorted(used - known))}, que no está en la tabla")
    if known - used:
        raise RigError(f"{', '.join(sorted(known - used))} está en la tabla y no en el modelo")
    values, parts, readings = {}, {}, {}
    for r in rows:
        values[r["name"]], parts[r["name"]], readings[r["name"]] = _parts(r)
    units = {r["name"]: r["unit"] for r in rows}
    if not any(parts.values()):
        raise RigError("Nada tiene incertidumbre: escribe varias lecturas, la resolución, la exactitud o el certificado")
    chosen = number(top["p"] or "95", "la cobertura")
    if not 50 <= chosen < 100:
        raise RigError("La cobertura va del 50 % a menos del 100 %")
    fixed = positive(top["k"], "la k") if top["k"] else None
    base = budget.build_model("Y", f"Y = {eq}", input_names=tuple(values), output_unit=top["unit"], input_units=units)
    slopes = {n: budget.sensitivity_of(base, n, values, units)[0] for n in values if parts[n]}
    # el modelo con cada causa como una corrección de media cero: V → (V + V__0 + V__1)
    wide = _NAME.sub(lambda m: f"({' + '.join([m[0], *(p.quantity.name for p in parts[m[0]])])})" if m[0] in parts else m[0], eq)
    all_parts = {p.quantity.name: p for ps in parts.values() for p in ps}
    fixed_in = {n: gum.InputQuantity(n, values[n], units[n], Decimal(0), "B", "explicit") for n in values}
    inputs = fixed_in | {k: p.quantity for k, p in all_parts.items()}
    model = budget.build_model("Y", f"Y = {wide}", input_names=tuple(inputs), output_unit=top["unit"], input_units={k: q.unit for k, q in inputs.items()},
                               sensitivities={**dict.fromkeys(fixed_in, Decimal(0)), **{k: slopes[p.name] for k, p in all_parts.items()}})
    related = _pairs(top["corr"], readings, parts)
    if top["together"] == "1":
        if related:
            raise RigError("Con «Lecturas a la vez» las correlaciones salen de los datos: borra las escritas")
        related = _together(rows, parts)
    links = budget.build_correlation(related) if related else None
    found = budget.evaluate_budget(model, inputs, links, float(chosen / 100), fixed)
    unit = out.unit = top["unit"] or found.measurand_unit
    value, uc, k, big, nu = found.measurand_value, found.combined_standard_uncertainty, found.coverage_factor, found.expanded_uncertainty, found.effective_degrees_of_freedom
    if not uc:
        raise RigError("La incertidumbre sale cero: el modelo no cambia al mover ninguna magnitud. En un máximo o un mínimo la propagación lineal no sirve")
    a, b = format_result(value, big)
    a, b = (_plain(v) for v in (a, b))
    out.said = f"{y} = ({a} ± {b}) {unit}".strip()
    cover = f"p ≈ {_text(chosen)} %" if fixed is None else "k elegido a mano"
    degrees = "∞" if math.isinf(nu) else _text(nu)
    out.kpi = [{"name": y, "value": _with(value, unit), "note": "con las medias en el modelo"}, {"name": "u_c", "value": _with(uc, unit), "note": "típica combinada"},
               {"name": "k", "value": _text(k), "note": cover}, {"name": "U = k·u_c", "value": _with(big, unit), "note": "expandida"},
               {"name": "U relativa", "value": f"{_text(big / abs(value) * 100)} %" if value else "—", "note": f"de {y}"}, {"name": "ν efectivos", "value": degrees, "note": "Welch-Satterthwaite"}]
    lines = sorted((r for r in found.budget.rows if r.quantity in all_parts), key=lambda r: -abs(r.contribution))
    for r in lines:
        p = all_parts[r.quantity]
        out.rows.append({"name": p.name, "what": p.what, "type": p.quantity.uncertainty_type, "u": _with(p.quantity.standard_uncertainty, units[p.name]), "nu": "∞" if math.isinf(p.quantity.degrees_of_freedom) else _text(p.quantity.degrees_of_freedom),
                         "c": _slope(r.sensitivity_coefficient, unit, units[p.name]), "share": _with(abs(r.contribution), unit), "percent": float(r.variance_contribution / sum(q.variance_contribution for q in lines) * 100)})
    _steps(out, y, eq, values, units, slopes, all_parts, lines, found, unit, related)
    _advice(out, y, lines, all_parts, found, unit, bool(related))
    _simulate(out, model, inputs, links, found, chosen, unit, y, fixed)
    _decide(out, top, value, uc, big, nu, unit, y)
    head = ["Magnitud", "Causa", "Tipo", "u", "Grados de libertad", "Sensibilidad", "Contribución", "%"]
    body = [[r["name"], r["what"], r["type"], r["u"], r["nu"], r["c"], r["share"], _text(r["percent"])] for r in out.rows]
    out.csv = "\n".join(";".join(c) for c in [head, *body]) + f"\n\n{out.said};k = {_text(k)};{cover}\n"


def _plain(text: str) -> str:
    v = Decimal(text)
    return (f"{v:f}" if -7 <= v.adjusted() <= 9 else str(v)).replace(".", ",").replace("-", "−")


def _slope(c: Decimal, top: str, below: str) -> str:
    if top == below or not (top or below):
        return _text(c)
    return f"{_text(c)} {top or '1'}/{below}" if below else _with(c, top)


def _steps(out, y, eq, values, units, slopes, parts, lines, found, unit, related) -> None:
    said = ", ".join(f"{n} = {_with(v, units[n])}" for n, v in values.items())
    out.steps.append({"title": "Valor", "text": f"{y} = {eq.replace('**', '^').replace('*', '·')} con {said}: {_with(found.measurand_value, unit)}"})
    out.steps += [{"title": f"{p.name}, {p.what.lower()}", "text": p.how} for p in parts.values()]
    out.steps += [{"title": f"Sensibilidad a {n}", "text": f"c = ∂{y}/∂{n} = {_slope(c, unit, units[n])}"} for n, c in slopes.items()]
    term = " + ".join(f"({_text(abs(r.contribution))})²" for r in lines[:6]) + (" + …" if len(lines) > 6 else "")
    more = f" + 2·ΣΣ c_i·c_j·r_ij·u_i·u_j ({_text(found.budget.covariance_term)})" if related else ""
    out.steps.append({"title": "Combinada", "text": f"u_c = √({term}{more}) = {_with(found.combined_standard_uncertainty, unit)}"})
    if related:
        out.steps.append({"title": "Correlación", "text": "; ".join(f"r({parts[a].name}, {parts[b].name}) = {_text(r)}" for a, b, r in related)})
    nu = found.effective_degrees_of_freedom
    out.steps.append({"title": "Cobertura", "text": f"ν_ef = u_c⁴/Σ(c_i·u_i)⁴/ν_i = {'∞' if math.isinf(nu) else _text(nu)} → k = {_text(found.coverage_factor)}, U = {_with(found.expanded_uncertainty, unit)}"})


def _advice(out, y, lines, parts, found, unit, related) -> None:
    total = sum(r.variance_contribution for r in lines)
    first, p = lines[0], parts[lines[0].quantity]
    if len(lines) > 1 and first.variance_contribution > total / 2 and not related:
        rest = (total - first.variance_contribution).sqrt()
        what = {"Repetición": "Más lecturas la bajarían", "Resolución": "Un instrumento con más cifras la bajaría", "Exactitud": "Un instrumento o un componente más exacto la bajaría"}.get(p.what, "Conviene conocerla mejor")
        out.notes.append(f"Manda {p.name} por {'su ' + p.what.lower() if p.what != 'Dada' else 'la u escrita'}: el {_text(first.variance_contribution / total * 100)} % de la varianza. {what}; sin ella u_c sería {_with(rest, unit)}.")
    if related and not math.isinf(found.effective_degrees_of_freedom):
        out.notes.append("Las magnitudes correlacionadas entran juntas en los grados de libertad, con los de la que menos tiene.")
    if not math.isinf(found.effective_degrees_of_freedom) and found.effective_degrees_of_freedom < 5 and not related:
        out.notes.append(f"Hay pocos grados de libertad ({_text(found.effective_degrees_of_freedom)}): con pocas lecturas, u_c se conoce mal. Repite más.")


def _simulate(out, model, inputs, links, found, chosen, unit, y, fixed) -> None:
    """El suplemento 1 del GUM: se sortean las magnitudes y se compara el intervalo, no solo la desviación."""
    tied = {n for pair, r in (links.correlations.items() if links else ()) if pair[0] != pair[1] and r for n in pair}
    if any(inputs[n].distribution not in ("normal", "student_t") for n in tied):
        out.simulated = [{"name": "Simulación", "value": "—", "note": "no se simulan correlaciones con repartos que no son normales"}]
        return
    moving = {k: q for k, q in inputs.items() if q.standard_uncertainty}
    still = {k: q.nominal_value for k, q in inputs.items() if k not in moving}
    names = {k: q.unit for k, q in inputs.items()}

    class Short:                                                           # las constantes no se sortean
        @staticmethod
        def evaluate(sample, input_units=None):                            # noqa: ARG004
            return model.evaluate({**still, **sample}, input_units=names)
    s = simular_gum(Short, moving, semilla=SEED, muestras=SAMPLES, cobertura=chosen / 100, correlation=links, resultado=found, t_escalada=False)
    lo, hi = s.intervalo
    value, big, uc = found.measurand_value, found.expanded_uncertainty, found.combined_standard_uncertainty
    out.simulated = [{"name": "Media", "value": _with(s.media, unit), "note": f"de {SAMPLES} sorteos"}, {"name": f"Intervalo del {_text(chosen)} %", "value": f"{_text(lo, 5)} a {_text(hi, 5)} {unit}".strip(), "note": "el mismo % por cada lado"},
                     {"name": "El del GUM", "value": f"{_text(value - big, 5)} a {_text(value + big, 5)} {unit}".strip(), "note": "y ± U"}]
    if fixed is None:
        delta = Decimal(10) ** uc.adjusted() / 2                           # JCGM 101, 8.1, con una cifra de u_c
        off = max(abs(value - big - lo), abs(value + big - hi))
        tail = (1 - chosen / 100) / 2                                      # lo que bailan los extremos por ser un sorteo: dos desviaciones de su puesto
        ranked, slip = sorted(s.valores), int(2 * (SAMPLES * tail * (1 - tail)).sqrt()) + 1
        ends = [int(SAMPLES * q) for q in (tail, 1 - tail)]
        noise = max((ranked[min(SAMPLES - 1, i + slip)] - ranked[max(0, i - slip)]) / 2 for i in ends)
        same = off <= delta + noise
        out.simulated.append({"name": "¿Coinciden?", "value": "sí" if same else "no", "note": f"los extremos difieren {_with(off, unit)}; se admiten {_with(delta, unit)} y otros {_with(noise, unit)} por ser un sorteo"})
        if not same:
            narrow = hi - lo < 2 * big
            why = f"U es mayor de lo necesario: domina una causa que no es normal y la cobertura real de y ± U pasa del {_text(chosen)} %" if narrow else "y ± U se queda corto: el modelo no es lineal en ese margen o hay muy pocas lecturas"
            out.notes.append(f"La simulación no confirma el intervalo del GUM. {why}. Usa el de la simulación.")
    left, right = min(lo, value - big) - uc, max(hi, value + big) + uc
    count, width = 48, (right - left) / 48
    heights = [0] * count
    for v in s.valores:
        if left <= v < right:
            heights[int((v - left) / width)] += 1
    out.bins = tuple((left + i * width, left + (i + 1) * width, Decimal(h) / (SAMPLES * width)) for i, h in enumerate(heights))
    peak = 1 / (uc * Decimal(str(math.sqrt(2 * math.pi))))
    out.bell = tuple((x, peak * (-((x - value) / uc) ** 2 / 2).exp()) for x in (left + (right - left) * i / 120 for i in range(121)))
    out.marks = ((lo, hi), (value - big, value + big))


def _decide(out, top, value, uc, big, nu, unit, y) -> None:
    """¿Cumple los límites? Solo se afirma si el intervalo entero queda a un lado (ISO 14253-1)."""
    lo, hi = (number(top[k], what) if top[k] else None for k, what in (("lo", "el mínimo"), ("hi", "el máximo")))
    if lo is None and hi is None:
        return
    if lo is not None and hi is not None and lo >= hi:
        raise RigError("El mínimo admitido tiene que ser menor que el máximo")

    def below(limit: Decimal) -> float:
        return gum.student_t_cdf(float((limit - value) / uc), nu)
    chance = (below(hi) if hi is not None else 1.0) - (below(lo) if lo is not None else 0.0)
    inside = (lo is None or value - big >= lo) and (hi is None or value + big <= hi)
    outside = (lo is not None and value + big < lo) or (hi is not None and value - big > hi)
    said = "Cumple" if inside else "No cumple" if outside else "No se puede asegurar"
    span = f"{'' if lo is None else _text(lo) + ' ≤ '}{y}{'' if hi is None else ' ≤ ' + _text(hi)} {unit}".strip()
    note = {"Cumple": "el intervalo entero queda dentro", "No cumple": "el intervalo entero queda fuera", "No se puede asegurar": "un límite cae dentro del intervalo: haría falta medir mejor"}[said]
    out.verdict = {"ok": inside, "text": f"{said}: {span}", "note": f"{note}. Probabilidad de estar dentro: {_text(max(0.0, min(1.0, chance)) * 100)} %"}


__all__ = ["Budget", "EXAMPLES", "KEYS", "MAX_ROWS", "ROW", "SHAPES", "TOP", "half_width", "study"]

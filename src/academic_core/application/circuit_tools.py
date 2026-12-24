# SPDX-License-Identifier: MIT
"""Las calculadoras del motor como herramientas de una pantalla: qué datos piden, ejecutarlas y ordenar lo que dan.

El motor lee texto con unidades y devuelve sus valores en SI sin decir la unidad. Aquí se pone la que falta al escribir
solo un número, y los resultados salen en las unidades de los libros (cm⁻³, cm²/V·s…). Nada se calcula aquí: si el
motor no comprueba un resultado, se dice."""

from __future__ import annotations

import inspect
import math
import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.application import circuit_tool_analog as analog
from academic_core.application import circuit_tool_basics as basics
from academic_core.application import circuit_tool_measurement as measurement
from academic_core.application import circuit_tool_devices as devices
from academic_core.application import circuit_tool_power as power
from academic_core.application import circuit_tool_rf as rf
from academic_core.application import circuit_tool_words as words
from academic_core.application.circuit_desk import pretty
from academic_core.application.circuit_tool_adapters import ADAPTERS
from academic_core.application.circuit_tool_adapters_basics import ADAPTERS as BASIC_ADAPTERS
from academic_core.application.circuit_tool_adapters_design import ADAPTERS as DESIGN_ADAPTERS
from academic_core.application.circuit_tool_adapters_power import ADAPTERS as POWER_ADAPTERS
from academic_core.application.circuit_tool_adapters_rf import ADAPTERS as RF_ADAPTERS
from academic_core.domain.circuits.circuits._complejos import Z
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.circuits.glosario import normaliza
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero


class ToolError(ValueError):
    """Un dato que quien usa la pantalla puede corregir."""


@dataclass(frozen=True)
class Area:
    title: str
    groups: tuple[tuple[str, tuple[str, ...]], ...]
    examples: dict[str, dict[str, str]]
    titles: dict[str, str]            # los del motor que no caben en una lista
    variants: dict[str, dict[str, dict[str, str]]]    # lo que cambia del ejemplo con otra opción


AREAS = {"devices": Area("Dispositivos", devices.GROUPS, devices.EXAMPLES, devices.TITLES, devices.VARIANTS),
         "analog": Area("Analógico y filtros", analog.GROUPS, analog.EXAMPLES, analog.TITLES, analog.VARIANTS),
         "measurement": Area("Medida e incertidumbre", measurement.GROUPS, measurement.EXAMPLES, measurement.TITLES, measurement.VARIANTS),
         "rf": Area("Alta frecuencia", rf.GROUPS, rf.EXAMPLES, rf.TITLES, rf.VARIANTS),
         "power": Area("Energía y tecnología", power.GROUPS, power.EXAMPLES, power.TITLES, power.VARIANTS),
         "calculators": Area("Circuitos y señales", basics.GROUPS, basics.EXAMPLES, basics.TITLES, basics.VARIANTS)}


def _words_of(name: str) -> dict:
    """Las palabras comunes y, por calculadora, las propias de cada pantalla: lo escrito con la calculadora delante manda."""
    out = dict(getattr(words, name))
    for module in (analog, measurement, rf, power, basics):
        own = getattr(module, name)
        out |= {f"{tool}.{k}": v for tool in module.EXAMPLES for k, v in own.items() if k.partition(".")[0] not in module.EXAMPLES}
        out |= {k: v for k, v in own.items() if k.partition(".")[0] in module.EXAMPLES}
    return out


FIELDS, RESULTS = _words_of("FIELDS"), _words_of("RESULTS")
TABLES, REPEATED = words.TABLES | analog.TABLES | measurement.TABLES | rf.TABLES | power.TABLES | basics.TABLES, words.REPEATED | analog.REPEATED | measurement.REPEATED | rf.REPEATED | power.REPEATED | basics.REPEATED


@dataclass
class Result:
    """Lo que ha dado el motor, listo para enseñar."""

    values: list[dict] = field(default_factory=list)      # {key, name, value, note}
    tables: list[dict] = field(default_factory=list)      # {title, note, heads, rows, points, names, units}
    unused: list[str] = field(default_factory=list)       # datos escritos que el motor no mira con los demás
    missing: str = ""                                     # lo que el motor deja sin valor con estos datos
    formula: str = ""
    steps: list[dict] = field(default_factory=list)       # {title, before, after, why}
    assumptions: list[str] = field(default_factory=list)
    validity: str = ""
    convention: str = ""
    checked: bool = False
    verdict: str = ""
    error: str = ""


# --------------------------------------------------------------------------- catálogo

def _engine() -> tuple[dict, dict]:
    from academic_core.domain.circuits.circuits.calculadoras import CALC
    from academic_core.domain.circuits.circuits.resolutor import _carga
    return CALC, _carga()


def _card(tool: str):
    return _engine()[0][f"CI-CALC-{tool}"]


def _function(tool: str):
    return ADAPTERS.get(tool) or RF_ADAPTERS.get(tool) or POWER_ADAPTERS.get(tool) or BASIC_ADAPTERS.get(tool) or DESIGN_ADAPTERS.get(tool) or _engine()[1][f"CI-CALC-{tool}"]


def groups(area: str, query: str = "") -> list[dict]:
    """Las herramientas por temas. Busca en el título, el tema y el nombre corto, y en los símbolos de lo que calculan."""
    words = normaliza(query).split()
    out = []
    for title, tools in AREAS[area].groups:
        rows = [{"id": t, "title": title_of(area, t)} for t in tools if all(w in _haystack(t, title) for w in words)]
        if rows:
            out.append({"title": title, "tools": rows})
    return out


def home(tool: str) -> str:
    """La pantalla en la que está una calculadora."""
    return next((a for a, x in AREAS.items() if tool in x.examples), "")


#: «Calculadoras» las enseña todas: las suyas primero y luego las de cada pantalla.
EVERY = "calculators"


def shelves(recent: list[str]) -> list[dict]:
    """Los filtros de la pantalla que las tiene todas."""
    rest = [EVERY, *(a for a in AREAS if a != EVERY)]
    out = [{"id": "", "text": "Todas", "count": sum(len(a.examples) for a in AREAS.values())}]
    return out + ([{"id": "recent", "text": "Recientes", "count": len(recent)}] if recent else []) + [{"id": a, "text": AREAS[a].title, "count": len(AREAS[a].examples)} for a in rest]


def everywhere(query: str = "", shelf: str = "", recent: list[str] | None = None) -> list[dict]:
    """Las de todas las pantallas, o las de un filtro. Lo buscado se compara también con el nombre de la pantalla."""
    if shelf == "recent":
        rows = [{"id": t, "title": title_of(home(t), t)} for t in recent or [] if _matches(query, t, home(t))]
        return [{"title": "Recientes", "tools": rows}] if rows else []
    out = []
    for area in [EVERY, *(a for a in AREAS if a != EVERY)]:
        if shelf in ("", area):
            for title, tools in AREAS[area].groups:
                rows = [{"id": t, "title": title_of(area, t)} for t in tools if _matches(query, t, area, title)]
                if rows:
                    out.append({"title": title, "tools": rows})
    return out


def _matches(query: str, tool: str, area: str, group: str = "") -> bool:
    text = _haystack(tool, group) + " " + normaliza(AREAS[area].title + " " + title_of(area, tool))
    return all(w in text for w in normaliza(query).split())


def title_of(area: str, tool: str) -> str:
    return AREAS[area].titles.get(tool) or _card(tool).titulo


def full_title(tool: str) -> str:
    return _card(tool).titulo


_HAYSTACKS: dict[tuple[str, str], str] = {}


def _haystack(tool: str, group: str) -> str:
    if (tool, group) not in _HAYSTACKS:
        card = _card(tool)
        names = [RESULTS[k][0] for k in (_key(RESULTS, tool, s) for s in card.salidas) if k]
        _HAYSTACKS[tool, group] = normaliza(" ".join([tool, card.titulo, group, *names, *(n.replace("_", "") for n in names)]))
    return _HAYSTACKS[tool, group]


def _key(words: dict, tool: str, name: str) -> str:
    return f"{tool}.{name}" if f"{tool}.{name}" in words else name if name in words else ""


# --------------------------------------------------------------------------- datos

def example(area: str, tool: str, texts: dict[str, str] | None = None) -> dict[str, str]:
    """El ejemplo, con lo que piden las opciones elegidas en ``texts``."""
    out = dict(AREAS[area].examples[tool])
    for name, text in (texts or {}).items():
        out |= AREAS[area].variants.get(tool, {}).get(f"{name}={text}", {})
    return out


def form(area: str, tool: str, texts: dict[str, str] | None = None) -> list[dict]:
    """Los datos que admite, en el orden del motor: ``kind`` es text, lines, choice o switch. ``texts``: lo ya escrito, que puede cambiar el ejemplo."""
    given = example(area, tool, texts)
    out = []
    for name, p in inspect.signature(_function(tool)).parameters.items():
        symbol, unit, note, *shape = FIELDS[_key(FIELDS, tool, name)]
        kind = "lines" if shape == ["netlist"] else "switch" if shape == ["bool"] else "choice" if shape and ":" in shape[0] else "text"
        usual = "" if p.default in (p.empty, None, (), "") else str(p.default)
        out.append({"name": name, "symbol": symbol, "unit": unit.lstrip("="), "note": note, "kind": kind,
                    "options": [dict(zip(("id", "text"), o.split(":", 1), strict=True)) for o in shape] if kind == "choice" else [],
                    "wide": shape in (["list"], ["pairs"], ["rows"], ["map"], ["netlist"]) or len(given.get(name, "")) > 24, "example": given.get(name, usual if kind != "text" else ""),
                    "usual": usual if kind == "text" else "", "needed": p.default is p.empty})
    return out


_BARE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _with_unit(text: str, unit: str) -> str:
    """Un número solo lleva la unidad que se ve al lado del campo; lo demás se deja como está escrito."""
    text = text.strip().replace("−", "-")
    dotted = text.replace(",", ".")
    if not _BARE.fullmatch(dotted):
        return text
    return dotted if not unit or unit.startswith("=") else f"{dotted} {unit}"


def _argument(tool: str, name: str, text: str):
    symbol, unit, _note, *shape = FIELDS[_key(FIELDS, tool, name)]
    kind = shape[0] if shape else ""
    if kind == "bool":
        return text == "True"
    if kind == "int":
        try:
            return int(text)
        except ValueError:
            raise ToolError(f"{symbol} tiene que ser un número entero") from None
    if kind == "list":
        return [_with_unit(x, unit) for x in text.split(";") if x.strip()]
    if kind == "netlist":
        return text
    if kind == "rows":
        return [tuple(c.strip() for c in x.split(":")) for x in text.split(";") if x.strip()]
    if kind in ("pairs", "map"):
        rows = [x.split(":") for x in text.split(";") if x.strip()]
        if any(len(r) != 2 or not all(x.strip() for x in r) for r in rows):
            raise ToolError(f"{symbol}: escribe los pares como «a : b; c : d»")
        found = [(a.strip(), _with_unit(b, unit)) for a, b in rows]
        return dict(found) if kind == "map" else found
    return text if ":" in kind else _with_unit(text, unit)


#: Ninguna magnitud física se acerca a esto, y con más ni el motor ni las gráficas acaban la cuenta.
_FAR = 60
_POWER = re.compile(r"(?<=[\d.])[eE]([+\-−]?\d+)")


def arguments(tool: str, texts: dict[str, str]) -> dict:
    """Los campos escritos, como los pide el motor. Un campo vacío no se manda: vale lo que el motor supone."""
    out = {}
    for name, p in inspect.signature(_function(tool)).parameters.items():
        text = str(texts.get(name, "")).strip()
        if text:
            if any(abs(int(e.replace("−", "-"))) > _FAR for e in _POWER.findall(text)):
                raise ToolError(f"{FIELDS[_key(FIELDS, tool, name)][0]}: la potencia de diez se sale de lo que se puede calcular (de −{_FAR} a {_FAR})")
            out[name] = _argument(tool, name, text)
        elif p.default is p.empty:
            raise ToolError(f"Falta {FIELDS[_key(FIELDS, tool, name)][0]}")
    return out


# --------------------------------------------------------------------------- resultados

#: De SI a la unidad de los libros.
_BOOK = {"m⁻³": ("cm⁻³", "1e-6"), "m⁻²": ("cm⁻²", "1e-4"), "m²/V·s": ("cm²/V·s", "1e4"), "m²/s": ("cm²/s", "1e4"), "Ω·m": ("Ω·cm", "100"), "S/m": ("S/cm", "0.01"), "V/m": ("V/cm", "0.01"),
         "A/m²": ("A/cm²", "1e-4"), "C/m²": ("C/cm²", "1e-4"), "F/m²": ("F/cm²", "1e-4"), "m⁻²s⁻¹": ("cm⁻²s⁻¹", "1e-4"), "m³/C": ("cm³/C", "1e6"), "V/√Hz": ("nV/√Hz", "1e9"), "A/√Hz": ("pA/√Hz", "1e12"), "m/s": ("cm/s", "100"), "%": ("%", "100")}
#: Con «=» delante, la unidad se deja como la da el motor: la velocidad de una onda va en m/s, no en cm/s.
def _book(unit: str) -> tuple[str, str]:
    return (unit[1:], "1") if unit.startswith("=") else _BOOK.get(unit, (unit, "1"))


#: Las que admiten prefijo (mA, kΩ, µm…).
_PREFIXED = {"V", "A", "Ω", "S", "F", "H", "Hz", "s", "W", "J", "m", "eV", "V/K"}
_TWIN = re.compile(r"_(cm[23]|V_cm|A_cm2|ohm_cm)$")


def _roots(pairs) -> str:
    """Raíces dadas como pares (real, imaginaria): «−500 ± j·9987», con una sola entrada por pareja."""
    said = []
    for a, b in pairs:
        if b >= 0:
            said.append(numero(float(a)) + (f" ± j·{numero(float(b))}" if b else ""))
    return "; ".join(said)


def phasor(z, unit: str = "") -> str:
    """``0,72 ∠ −116°``, con la unidad en el módulo."""
    size = float(z.abs())
    return f"{magnitud(size, unit)} ∠ {numero(math.degrees(math.atan2(float(z.i), float(z.r))))}°" if size > 1e-24 else magnitud(0, unit)


def rectangular(z, unit: str = "") -> str:
    """``50 + j25 Ω``; lo que es resto del redondeo frente a la otra parte no se escribe."""
    re_, im = (0.0 if abs(x) < 1e-15 * float(z.abs()) else x for x in (float(z.r), float(z.i)))
    if not im:
        return f"{numero(re_)} {unit}".strip()
    return f"{numero(re_) + (' − ' if im < 0 else ' + ') if re_ else '−' if im < 0 else ''}j{numero(abs(im))} {unit}".strip()


def quantity(value, unit: str) -> str:
    """Un valor del motor como se escribe a mano."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "sí" if value else "no"
    if isinstance(value, str):
        return pretty(_words(value))
    if isinstance(value, tuple):
        return _roots(value)
    if isinstance(value, Z):
        return phasor(value, unit[1:]) if unit.startswith("∠") else rectangular(value, unit)
    if isinstance(value, Fraction):
        value = Decimal(value.numerator) / Decimal(value.denominator)
    unit, factor = _book(unit)
    value = Decimal(value) * Decimal(factor)
    if abs(value) < Decimal("1e-24"):               # el resto de una bisección, no una medida
        value = Decimal(0)
    if unit == "°":
        return f"{numero(float(value))}°"
    return magnitud(value, unit) if unit in _PREFIXED else f"{numero(float(value))} {unit}".strip()


_SAID = {"w0": "ω_0", "base_fija": "base fija", "realimentacion": "realimentación de colector", "ec": "emisor común", "cc": "colector común", "bc": "base común", "practica": "de tabla", "cmos": "CMOS",
         "mos": "MOS", "bjt": "BJT", "saturada": "nMOS saturado", "saturacion": "saturación", "eje_iD": "corte con el eje I_D", "V_DS,max": "V_DS,máx", "gm": "g_m", "Av0": "A_v0", "triodo": "tríodo", "corto": "corta", "largo": "larga", "gradual": "gradual lineal"}


def _words(text: str) -> str:
    return _SAID.get(text, text)


def _label(tool: str, name: str) -> tuple[str, str, str]:
    """Un resultado sin rótulo sale con el nombre del motor: las pruebas buscan los que falten."""
    return RESULTS.get(_key(RESULTS, tool, name), (name, "", ""))


def _column(tool: str, name: str) -> tuple[str, str]:
    return _label(tool, name)[:2]


def _head(name: str, unit: str) -> str:
    unit = _book(unit)[0]
    return f"{name} ({unit})" if unit and unit not in _PREFIXED else name


def _axis(name: str, unit: str, values: list) -> tuple[str, str, list[float]]:
    """Un eje: rótulo, unidad de las marcas y números. Las unidades que no admiten prefijo llevan la potencia al rótulo."""
    if unit in _PREFIXED:
        return name, unit, [float(v) for v in values]
    unit, factor = _book(unit)
    numbers = [float(Decimal(v) if isinstance(v, Decimal) else Decimal(v.numerator) / Decimal(v.denominator)) * float(factor) for v in values]
    most = max(map(abs, numbers))
    power = math.floor(math.log10(most)) if most else 0
    if -3 < power < 4:
        return f"{name} ({unit})" if unit else name, "", numbers
    said = f"10{str(power).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))} {unit}".strip()
    return f"{name} ({said})", "", [v / 10 ** power for v in numbers]


def _table(tool: str, name: str, value, given: dict) -> dict:
    """Una lista del motor como tabla. ``points``, los números de una tabla de dos columnas, para poder dibujarla."""
    title, _unit, note = _label(tool, name)
    rows = [(k, *(v if isinstance(v, (tuple, list)) else (v,))) if not isinstance(v, dict) else {"": k} | v for k, v in value.items()] if isinstance(value, dict) else list(value)
    if rows and isinstance(rows[0], dict):
        first = [k for k in rows[0] if not k]
        plain = first and name == "sensibilidades"          # las filas son ω₀, Q…: cocientes sin unidad
        columns = [(k, "") if k in first else (_column(tool, k)[0], "" if plain else _column(tool, k)[1]) for k in rows[0]]
        cells = [tuple(r.values()) for r in rows]
    else:
        columns = TABLES[f"{tool}.{name}"]
        cells = [r if isinstance(r, (tuple, list)) else (i + 1, r) for i, r in enumerate(rows)]
        if columns[0][0].startswith("@"):
            source = columns[0][0][1:]
            columns = ((FIELDS[_key(FIELDS, tool, source)][0], columns[0][1]), *columns[1:])
            cells = [(Decimal(x) if _BARE.fullmatch(x) else x, y) for x, (_i, y) in zip(given[source], cells, strict=True)]
    heads = [_head(*c) for c in columns]
    text = [[quantity(v, u).removesuffix(" " + _book(u)[0]) if u and u not in _PREFIXED else quantity(v, u) for v, (_n, u) in zip(r, columns, strict=True)] for r in cells]
    drawn = len(columns) == 2 and len(cells) > 3 and columns[0][0] != "Medida" and all(isinstance(v, (Decimal, Fraction)) for r in cells for v in r)
    names, units, numbers = zip(*(_axis(*c, [r[k] for r in cells]) for k, c in enumerate(columns)), strict=True) if drawn else ((), (), ())
    return {"title": title, "note": note, "heads": heads, "rows": text, "points": list(zip(*numbers, strict=True)), "names": names, "units": units}


def _single(tool: str, name: str, value) -> dict:
    symbol, unit, note = _label(tool, name)
    return {"key": name, "name": symbol, "value": quantity(value, unit), "note": note}


def _fill(out: Result, tool: str, values: dict, given: dict) -> None:
    missing = []
    if values.get("ganancia_infinita"):              # el motor da el máximo de su derivada numérica
        values = values | {"ganancia_max": "∞ (λ = 0)", "ganancia_vm": "∞ (λ = 0)"}
    for name, value in values.items():
        if f"{tool}.{name}" in REPEATED or _TWIN.search(name) and _TWIN.sub("", name) in values:
            continue
        if name == "avisos" or name.startswith("aviso"):
            out.assumptions += [_sentence(x) for x in ([value] if isinstance(value, str) else value)]
        elif value is None:
            missing.append(_label(tool, name)[0])
        elif isinstance(value, dict) and not any(isinstance(v, (dict, tuple, list)) for v in value.values()) and f"{tool}.{name}" not in TABLES:
            title = _label(tool, name)[0]
            out.tables.append({"title": title, "note": "", "heads": [_column(tool, k)[0] for k in value], "rows": [[quantity(v, _column(tool, k)[1]) for k, v in value.items()]],
                               "points": [], "names": [], "units": []})
        elif isinstance(value, (dict, list, tuple)):
            if value:
                out.tables.append(_table(tool, name, value, given))
        else:
            out.values.append(_single(tool, name, value))
    out.missing = ", ".join(dict.fromkeys(missing))


_WORD = re.compile(r"[a-záéíóúñ]{2,}(?=[ ,:;.]|$)(?! ?[=≥≤·+−≈])")


def _sentence(text: str) -> str:
    """Mayúscula inicial solo si empieza por una palabra: «n_i», «g_m» y «σ» son símbolos."""
    text = pretty(text)
    return text[:1].upper() + text[1:] if _WORD.match(text) else text


def _said(exc: Exception, tool: str) -> str:
    """Lo que dice el motor, con cada dato llamado como en su campo: «V_th», no «param2» ni «delta_f_rampa»."""
    text = str(exc).replace("decimal_sqrt of negative value", "sale la raíz de un número negativo")
    for name in sorted(inspect.signature(_function(tool)).parameters, key=len, reverse=True):
        symbol = FIELDS[_key(FIELDS, tool, name)][0]
        if "_" in name or re.search(r"[a-z]\d", name):
            text = re.sub(rf"\b{re.escape(name)}\b", symbol, text)
        elif re.match(rf"{re.escape(name)}\b(?= (no es|debe|ha de|tiene|fuera))", text, re.I):
            text = symbol + text[len(name):]
    return _sentence(text)


def _ignored(tool: str, given: dict) -> list[str]:
    """Los opcionales escritos que no cambian nada: puesto un disparate en su lugar, el motor ni se queja."""
    out = []
    for name, p in inspect.signature(_function(tool)).parameters.items():
        symbol, _unit, _note, *shape = FIELDS[_key(FIELDS, tool, name)]
        if name in given and p.default is not p.empty and not shape:
            try:
                _function(tool)(**given | {name: "?"})
            except (ValueError, ArithmeticError, IndexError):
                continue
            out.append(symbol)
    return out


def run(tool: str, texts: dict[str, str]) -> Result:
    """Ejecuta la calculadora con lo escrito. Un dato que no vale sale en ``error``, nunca como resultado."""
    card = _card(tool)
    out = Result(convention=_sentence(card.convencion), validity=_sentence(card.validez))
    try:
        given = arguments(tool, texts)
        found = _function(tool)(**given)
    except ToolError as exc:
        out.error = str(exc)
        return out
    except EntradaInvalida as exc:
        out.error = _said(exc, tool)
        return out
    except (ArithmeticError, ValueError, IndexError) as exc:       # el motor no ha sabido rechazarlo mejor
        out.error = f"Con estos datos no hay resultado: {_said(exc, tool)}" if isinstance(exc, ValueError) else "Con estos datos no hay resultado: alguno lleva a dividir entre cero o a un número fuera de rango"
        return out
    _fill(out, tool, found.valor, given)
    out.unused = _ignored(tool, given)
    out.formula = pretty(found.formula)
    out.assumptions = [_sentence(h) for h in found.hipotesis] + out.assumptions
    out.validity = _sentence(found.validez) if found.validez else out.validity
    out.steps = [{"title": _sentence(p.etiqueta), "before": pretty(p.antes), "after": pretty(p.despues), "why": _sentence(p.motivo)} for p in found.traza.pasos]
    out.checked = found.sello.veredicto == "verificado"
    out.verdict = _sentence(found.sello.metodo if out.checked else found.sello.detalle or found.sello.metodo)
    return out


def given(tool: str, texts: dict[str, str]) -> list[tuple[str, str]]:
    """Los datos escritos: símbolo y valor con su unidad."""
    out = []
    for name, text in texts.items():
        if str(text).strip():
            symbol, unit, *_ = FIELDS[_key(FIELDS, tool, name)]
            bare = _BARE.fullmatch(str(text).strip().replace(",", ".").replace("−", "-"))
            out.append((symbol, f"{text}{' ' + unit.lstrip('=') if unit and bare else ''}"))
    return out


def as_text(tool: str, texts: dict[str, str], result: Result) -> str:
    """Datos y resultados en texto, para llevarlos a un informe."""
    lines = [_card(tool).titulo, *(f"  {symbol} = {text}" for symbol, text in given(tool, texts))]
    lines += [f"{v['name']} = {v['value']}" for v in result.values]
    for t in result.tables:
        lines += [t["title"], "\t".join(t["heads"]), *("\t".join(r) for r in t["rows"])]
    return "\n".join([*lines, f"Comprobado: {result.verdict}" if result.checked else f"Sin comprobar: {result.verdict}"])


__all__ = ["AREAS", "Area", "Result", "ToolError", "arguments", "as_text", "form", "full_title", "everywhere", "given", "groups", "home", "quantity", "run", "shelves", "title_of"]

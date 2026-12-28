# SPDX-License-Identifier: MIT
"""«Más cálculos»: cada función, objeto y acción pública del motor, en la pantalla de su laboratorio y con un formulario hecho solo.

La lista es ``resources/engine_index.json``, que escribe ``tools/engine_index.py`` recorriendo el código. Aquí se busca en ella, se
ejecuta lo elegido con lo escrito y se ordena lo que sale. No se comprueba nada aparte, y la pantalla lo dice."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from academic_core.application import engine_values as V
from academic_core.application import plazo
from academic_core.application.labs_catalog import norm
from academic_core.errors import to_ui_error

_INDEX = Path(__file__).parents[1] / "resources" / "engine_index.json"
_ROOT, _SERVICES = "academic_core.domain.", "academic_core.application."
SHOWN = 80

#: (pantalla, de qué son, qué módulos). Cada cálculo vive en la primera pantalla que encaja, y ninguno se queda sin una.
_IN = r"^circuits\.circuits\."
AREAS = (
    ("engineering/samples", "procesar muestras", r"^signals\.(adaptive_filtering|wiener|stochastic|parameter_estimation|signal_detection|empirical|measurement_uncertainty|quantize|rate_change|polyphase|multirate|sensor_array|window_measure|welch|experiment|error_surface)"),
    ("engineering/listen", "sonido e imagen", r"^signals\.(audio|sound|sonif|dtmf|media|jpeg|motion)"),
    ("engineering/filter-design", "filtros digitales", r"^signals\.(.*filter|fir_|iir_|template|biquad|direct_form|fixed_point|minimum_phase|dsp\.margins)"),
    ("engineering/dft", "DFT y espectro", r"^signals\.(.*dft|spectral|spectrum|stft|windows|discrete_transforms|line_spectrum)"),
    ("engineering/fourier", "señales y Fourier", r"^signals\.(.*fourier|phasors|harmonic|periodicity|memoryless|signal_expressions|continuous_|library|model$|piecewise_exp|symbolic_piecewise)"),
    ("engineering/convolution", "convolución y correlación", r"^signals\.(conv$|conv_view|closed_conv|matched|pulse_compression|piecewise_sequence|symbolic_sequences|dsp\.sequences)"),
    ("engineering/multiplex", "muestreo y modulación", r"^signals\.(sampling|dsp\.sampling|modulation|band_plan|ofdm|pcm)"),
    ("engineering/rf", "alta frecuencia", r"^circuits\.rf|^circuits\.certified\.(rf_|smith|touchstone)|^signals\.(s_parameters|touchstone|transmission)|^circuits\.ac\.twoport|^circuits\.mna\.linea$|" + _IN + r"(rf_|smith|touchstone|parametros_s|linea$|lineas|osciladores_rf|cotas_espectro|cuadratura)"),
    ("engineering/aerospace", "Aeroespacial", r"^circuits\.(orbital|satcom)|^circuits\.certified\.satcom|^execution\.(linkbudget|maneuvers|orbital)"),
    ("engineering/comms", "comunicaciones", r"^circuits\.comms|^circuits\.certified\.comms|^signals\.(.*constell|.*codes|eye|gray|gaussian|monte_carlo|mimo|carrier|channel|trs_|radar)"),
    ("engineering/signals", "sistemas discretos y señales", r"^signals"),
    ("learn/math", "Matemáticas", r"^circuits\.(mathlab|math|symbolic)\b|^circuits\.certified\.(correct|rigorous)|^execution\.(newton|symbolic|equation)"),
    ("learn/physics", "Física", r"^circuits\.physics"),
    ("engineering/digital-logic", "Lógica digital", r"^digital|^circuits\.digital|^execution\.digital"),
    ("engineering/control", "control", r"^circuits\.control|^execution\.control|" + _IN + r"(asintotas|nyquist|nichols|circulos_m|polo_cero|diagrama_bloques|bloques|sfg|sim_control|control_bridge|realimentacion|estabilidad|compensacion|pll|flechas)"),
    ("engineering/measurement", "medida e incertidumbre", r"^circuits\.(gum|metrology|units|certified)|^execution\.uncertainty|" + _IN + r"(medida$|medidas_reales|histograma|dispersion|mc_config|trazabilidad|prefijos|calc_unidades)"),
    ("engineering/lab", "laboratorio virtual", r"^circuits\.lab|" + _IN + r"(instrumentos|cursores|adquisicion|ancho_banda|cronometro|rangos_generador|selector)"),
    ("engineering/devices", "dispositivos", r"^circuits\.mna\.(bjt|diode|jfet|mosfet|pnjlim)|" + _IN + r"(bjt|polarizacion|calc_dispositivos|dispositivos|fisica_semi|semicond|opto|tramos|inverso_tramos|trazador|recortadores|inversor_mos|mos_|limites_disp|no_lineales|pequena_senal|asistente|banco_carac)"),
    ("engineering/analog", "electrónica analógica y filtros", _IN + r"(amplific|analisis_biquad|analisis_filtros|filtros|calc_analogico|calc_opamp|opamp|conversion_ad|convertidores_datos|integrador|derivador|calc_integrador|osciladores|wien|etapas|diseno_banda|sc_no_ideal|sintesis|ruido|carriles|sistemas_an)"),
    ("engineering/power", "energía y tecnología", _IN + r"(acoplo|magnet|control_carga|convertidor|calc_potencia|potencia|promediado|ldo|rebt|tecnologia|termica|perfil)"),
    ("engineering/transform", "fasores, Laplace y equivalentes", r"^circuits\.(ac|thevenin|structural)|" + _IN + r"(fasor|laplace|reduccion|metodo_reduccion|metodo_thevenin|grafo_transformado|modos_naturales|convenciones_ac|calc_ac)"),
    ("engineering/analysis", "simulación", r"^circuits\.(simulation|mna)|^circuit_verification|" + _IN + r"(sim_|simulacion|transitorio|ondas_spice|barrido|ventana|importa_raw|mat5|bode|respuesta|espectro|tabla_operacion|parametros|verificacion|anotaciones)"),
    ("engineering/calculators", "circuitos", _IN + r"(calculadoras|calc_|circuitos_basicos|teoremas|reciprocidad)|^circuits\.calc$|^electronics"),
    ("engineering/circuits", "circuitos", r"^circuits|^execution"),
)
#: los servicios, por cómo empieza su nombre
_OF_SERVICES = {
    "aero": "engineering/aerospace",
    "circuits": "engineering/circuits",
    "explain": "engineering/circuits",
    "digital": "engineering/digital-logic",
    "mathlab": "learn/math",
    "nota": "engineering/calculators",
    "signals": "engineering/signals",
    "simulacion": "engineering/analysis",
}
_PATTERNS = tuple((key, re.compile(how)) for key, _t, how in AREAS)
KINDS = {"f": "función", "o": "objeto", "a": "acción", "p": "dato de un objeto"}
_WORDS = {"num": "número", "int": "entero", "text": "texto", "list": "lista, separada por ;", "table": "filas separadas por ; y números por espacios", "dict": "nombre = valor; …", "fn": "función, como x^2+1", "any": "número, texto o lista",
          "array": "lista, separada por ;", "date": "fecha, como 2026-12-31", "bytes": "texto", "bool": "", "choice": "", "object": ""}
_UNITS = {"m": "m", "km": "km", "cm": "cm", "mm": "mm", "nm": "nm", "s": "s", "ms": "ms", "us": "µs", "ns": "ns", "hz": "Hz", "khz": "kHz", "mhz": "MHz", "ghz": "GHz", "db": "dB", "dbm": "dBm", "dbw": "dBW", "dbi": "dBi",
          "ohm": "Ω", "ohms": "Ω", "kg": "kg", "rad": "rad", "deg": "°", "pa": "Pa"}


@dataclass(frozen=True)
class Param:
    name: str
    kind: str
    detail: object
    default: str | None                   # None: hace falta
    mode: str

    @property
    def needed(self) -> bool:
        return self.default is None and self.kind != "trace"


@dataclass(frozen=True)
class Entry:
    id: str
    module: str
    name: str
    kind: str
    about: str
    params: tuple[Param, ...]
    gives: str


@dataclass
class Result:
    headline: str = ""
    values: list[dict] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)
    text: str = ""
    points: list = field(default_factory=list)
    of: str = ""
    steps: list[dict] = field(default_factory=list)
    error: str = ""
    found: object = None                  # lo que ha devuelto el motor, por si se guarda


@lru_cache(maxsize=1)
def _file() -> dict:
    return json.loads(_INDEX.read_text(encoding="utf-8"))


def _modules(index: dict | None = None) -> dict:
    return _file()["modules"] if index is None else index


def entry(ident: str, index: dict | None = None) -> Entry | None:
    module, _, name = ident.partition(":")
    item = next((i for i in _modules(index).get(module, {"items": ()})["items"] if i[0] == name), None)
    return Entry(ident, module, name, item[1], item[2], tuple(Param(*p) for p in item[3]), item[4]) if item else None


def example(ident: str) -> dict[str, str]:
    return _file()["examples"].get(ident, {})


@lru_cache(maxsize=None)
def area_of(module: str) -> str:
    """La pantalla de un módulo; vacío si no es de ningún laboratorio."""
    if module.startswith(_SERVICES):
        return _OF_SERVICES.get(module.removeprefix(_SERVICES).partition("_")[0], "")
    short = module.removeprefix(_ROOT)
    return next((key for key, how in _PATTERNS if how.search(short)), "")


@lru_cache(maxsize=1)
def areas() -> dict[str, dict]:
    """Pantalla → de qué son sus cálculos y cuántos hay."""
    out = {k: {"text": t, "count": 0} for k, t, _s in AREAS}
    for module, m in _modules().items():
        out[area_of(module)]["count"] += len(m["items"])
    return out


def title_of_module(module: str) -> str:
    parts = module.removeprefix(_ROOT).removeprefix(_SERVICES).split(".")
    return " · ".join(V.human(p) for p in parts[1 if len(parts) > 1 else 0:] if p not in ("circuits", "mathlab", "physics", "orbital"))


@lru_cache(maxsize=1)
def _parts() -> dict[str, str]:
    said = {m: _said(x["about"]) for m, x in _modules().items()}
    count = Counter(said.values())
    return {m: t if t and count[t] == 1 else title_of_module(m) for m, t in said.items()}


def part(module: str) -> str:
    """Cómo se llama una parte: con lo que dice de sí misma; si no, con su nombre de dentro."""
    return _parts().get(module) or title_of_module(module) or V.human(module.rpartition(".")[2])


@lru_cache(maxsize=32)
def modules(area: str) -> list[dict]:
    return sorted(({"id": m, "text": f"{part(m)}  ({len(x['items'])})"} for m, x in _modules().items() if area_of(m) == area), key=lambda r: norm(r["text"]))


def first_module(area: str) -> str:
    """Por dónde empezar un tema: la primera parte con algo ya resuelto que ver."""
    solved = {k.partition(":")[0] for k in _file()["examples"]}
    here = [m["id"] for m in modules(area)]
    return next((m for m in here if m in solved), here[0])


def title(name: str) -> str:
    return " → ".join(V.human(p) for p in name.split(".") if not (p.endswith("Service") and "." in name))


def _said(sentence: str) -> str:
    """El comienzo de una explicación, si sirve de nombre: unas palabras seguidas, no una fórmula ni media frase."""
    whole = _MARK.sub("", sentence.strip()).strip("«`")
    first = re.split(r"\s*(?:[:;(=≈→⇒—]|\.\s|\.$| - | – )", whole, maxsplit=1)[0].strip(" .`,")
    if len(first) > 64 and len(short := first.partition(", ")[0]) >= 25:
        first = short
    words = re.findall(r"[^\W\d_]{3,}", first)
    plain = sum(c.isalpha() or c in " ," for c in first)
    if not 9 <= len(first) <= 64 or len(words) < 2 or plain < 0.86 * len(first) or re.search(r"[_\\`§*/^<>|]|\bself\b|\b(?:bloque escindido|API|E\d(?:\.\d)?|F\d+-\w+|ML-?\d+)\b", first) or first.rsplit(" ", 1)[-1].lower() in _HANGING:
        return ""
    return first[0].upper() + first[1:]


#: «CI-9 (olas 13 y 16–20):», «2026-11-29:»: de dónde salió, que no le dice nada a quien lo usa
_MARK = re.compile(r"^(?:[A-Z]{1,4}\d*-?[\dA-Z.]*|\d{4}-\d\d-\d\d)(?:\s*\([^)]*\))?(?:, bloque[^:]*)?:\s*|^F\d+(?:-\w+)?\s+")
#: con esto no acaba un nombre
_HANGING = frozenset("a al as are con de del desde el en entre es for from is la las los of on or para por que se si sin the to un una where with y and by in given".split())


@lru_cache(maxsize=None)
def _titles(module: str) -> dict[str, str]:
    """Cómo se llama cada pieza: con lo que dice de sí misma; si dos dicen lo mismo, con su nombre de dentro."""
    items = _modules().get(module, {"items": ()})["items"]
    said = {i[0]: _said(i[2]) for i in items}
    out, count = {}, Counter(said.values())
    for name, text in said.items():
        if text and count[text] > 1:
            text = ""
        owner, _, _act = name.rpartition(".")
        out[name] = f"{V.human(owner)} → {text}" if text and owner and not owner.endswith("Service") else text or title(name)
    return out


def name_of(ident: str) -> str:
    module, _, name = ident.partition(":")
    return _titles(module).get(name) or title(name)


def _group(heading: str, module: str, items: list) -> dict:
    return {"title": heading, "tools": [{"id": f"{module}:{i[0]}", "title": name_of(f"{module}:{i[0]}")} for i in items]}


def of_module(module: str) -> list[dict]:
    items = _modules().get(module, {"items": ()})["items"]
    out = [_group("Funciones", module, [i for i in items if i[1] == "f"]), _group("Objetos que crear", module, [i for i in items if i[1] == "o"]), _group("Qué hacer con ellos", module, [i for i in items if i[1] in "ap"])]
    return [g for g in out if g["tools"]]


@lru_cache(maxsize=1)
def _haystack() -> list[tuple[str, str, str, str]]:
    return [(m, i[0], norm(i[0].replace("_", " ").replace(".", " ")), norm(f"{i[2]} {title_of_module(m)} {part(m)} {x['about']}")) for m, x in _modules().items() for i in x["items"]]


def search(text: str, area: str = "") -> tuple[list[dict], int]:
    """(grupos por módulo, cuántas hay), en una pantalla o en todas. Las que lo llevan en el nombre, delante."""
    words = norm(text).replace("_", " ").split()
    if not words:
        return [], 0
    found = _find(words, area)
    return found if found[1] else _find([w[:5] for w in words], area)       # «filtros» también es «filtro»


def _find(words: list[str], area: str) -> tuple[list[dict], int]:
    hits = []
    for module, name, first, more in _haystack():
        inside = sum(w in first for w in words)
        if (not area or area_of(module) == area) and all(w in first or w in more for w in words):
            hits.append((-inside, len(name), module, name))
    groups: dict[str, dict] = {}
    for _i, _l, module, name in sorted(hits)[:SHOWN]:
        groups.setdefault(module, {"title": part(module), "tools": []})["tools"].append({"id": f"{module}:{name}", "title": name_of(f"{module}:{name}")})
    return list(groups.values()), len(hits)


@lru_cache(maxsize=1)
def _users() -> dict[str, list[str]]:
    """Objeto del motor → quién lo pide como primer dato."""
    out: dict[str, list[str]] = {}
    for module, m in _modules().items():
        for i in m["items"]:
            need = next((p for p in i[3] if p[1] == "object" and p[3] is None), None)
            if need and i[1] != "p":
                out.setdefault(need[2], []).append(f"{module}:{i[0]}")
    return out


def uses(found: object) -> list[str]:
    """Qué se puede hacer con un resultado."""
    kinds = [f"{c.__module__}:{c.__qualname__}" for c in type(found).__mro__]
    return [u for k in kinds for u in _users().get(k, [])]


def makers(where: str) -> list[str]:
    """Quién da el objeto que falta: crearlo y las funciones que lo devuelven."""
    module, _, _name = where.partition(":")
    own = [where] if entry(where) else []
    return own + [f"{m}:{i[0]}" for m, x in sorted(_modules().items(), key=lambda p: p[0] != module) for i in x["items"] if i[4] == where and i[1] == "f"][:6]


def unit_of(name: str) -> str:
    """La unidad que el nombre lleva detrás: «largo_m». Con una letra delante no: «g_m» es una transconductancia y «v_s», una fuente."""
    start, _, last = name.lower().rpartition("_")
    return _UNITS.get(last, "") if len(start) >= 3 and "_per_" not in f"_{start}_" else ""


def fields(e: Entry, texts: Mapping[str, str], saved: Mapping[int, object]) -> list[dict]:
    out = []
    for p in e.params:
        if p.kind == "trace":
            continue
        note, kind, options = _WORDS[p.kind], "text", []
        usual = p.default or ""
        if p.kind == "bool":
            kind, usual = "switch", usual or "False"
        elif p.kind == "choice":
            kind, options = "choice", [{"id": i, "text": t} for i, t in p.detail[1]]
            if p.default is not None and p.detail[0] == "":
                usual = next((i for i, t in p.detail[1] if t == p.default), "")
            if p.default == "" or usual == "":
                options.insert(0, {"id": "", "text": "Sin elegir" if p.needed else "Lo normal"})
        elif p.kind == "object" and p.detail in V.READERS:
            note, kind = V.READERS[p.detail][1], "lines" if p.detail.endswith(":Circuit") else "text"
        elif p.kind == "object":
            kind, usual = "choice", ""
            cls = p.detail.rpartition(":")[2]
            fit = [n for n, x in saved.items() if any(f"{c.__module__}:{c.__qualname__}" == p.detail for c in type(x).__mro__)]
            options = [{"id": "", "text": ("Elige un guardado" if fit else f"Falta un «{cls}» guardado") if p.needed else "Ninguno"}, *({"id": f"#{n}", "text": f"#{n} · {type(saved[n]).__name__}"} for n in fit)]
            note = f"un «{cls}»"
        value = texts.get(p.name, "")
        if kind == "choice" and value not in {o["id"] for o in options}:
            value = ""
        unit = unit_of(p.name) if p.kind in ("num", "int") else ""
        out.append({"name": p.name, "symbol": V.human(p.name.rpartition("_")[0] if unit else p.name), "unit": unit, "note": note + ("" if p.needed or kind in ("switch", "choice") else " · opcional"), "kind": kind,
                    "value": value or (usual if kind in ("switch", "choice") else ""), "usual": usual, "options": options, "needed": p.needed, "wide": kind == "lines" or p.kind in ("table", "dict")})
    return out


def _given(e: Entry, texts: Mapping[str, str], saved: Mapping[int, object]) -> list[tuple[Param, list[object]]]:
    out = []
    lacking = [V.human(p.name.rpartition("_")[0] if p.kind in ("num", "int") and unit_of(p.name) else p.name) for p in e.params if p.needed and p.kind != "bool" and not texts.get(p.name, "").strip()]
    if lacking:
        raise V.Unreadable(f"Falta{'n' if len(lacking) > 1 else ''}: {', '.join(lacking)}.")
    for p in e.params:
        text = texts.get(p.name, "")
        if p.kind == "trace":
            out.append((p, [V.load(p.detail)()]))
        elif text.strip() == "" and p.kind != "bool":
            continue
        elif text.strip() or p.needed:
            try:
                out.append((p, V.read(text, p.kind, p.detail, saved)))
            except V.Unreadable as exc:
                raise V.Unreadable(f"{V.human(p.name)}: {exc}") from exc
    return out


def _call(e: Entry, given: list[tuple[Param, list[object]]], turn: int) -> object:
    fn = V.load(e.id)
    if e.kind == "p":
        owner, _, name = e.name.rpartition(".")
        fn = lambda self: getattr(self, name)  # noqa: E731
        del owner
    by_place = any(p.mode == "*" for p, _v in given)
    first, named = [], {}
    for p, values in given:
        value = values[min(turn, len(values) - 1)]
        if p.mode == "*":
            first += list(value)
        elif p.mode == "**":
            named |= value
        elif p.mode == "/" or by_place and not any(q.mode == "*" for q, _v in given[:[g[0] for g in given].index(p)]):
            first.append(value)
        else:
            named[p.name] = value
    return fn(*first, **named)


def _reason(exc: BaseException) -> str:
    """Lo que dice el motor al rechazar unos datos, sin las tripas."""
    if getattr(exc, "code", None) or type(exc).__module__.startswith("academic_core"):
        said = to_ui_error(exc)
        own = re.sub(r"^[A-Z][A-Z0-9_]+:\s*", "", str(exc)).strip()
        return own or f"{said.safe_message} {said.user_action}".strip()
    if isinstance(exc, (ValueError, ArithmeticError, LookupError)) and str(exc).strip():
        return f"El motor no puede con esos datos: {str(exc).strip()[:300]}"
    if isinstance(exc, RecursionError):
        return "El cálculo es demasiado profundo para esos datos."
    return f"El motor no admite esos datos tal como están escritos ({str(exc).strip()[:200] or type(exc).__name__})."


def run(ident: str, texts: Mapping[str, str], saved: Mapping[int, object], *, index: dict | None = None, limit: float | None = None) -> Result:
    e = entry(ident, index)
    if e is None:
        return Result(error="Eso ya no está en el motor.")

    def work() -> tuple[object, list]:
        tries = max((len(_v) for _p, _v in _given(e, texts, saved)), default=1)
        first: Exception | None = None
        for turn in range(tries):              # el mismo valor en otra forma; los apuntes, nuevos cada vez
            given = _given(e, texts, saved)
            try:
                found = _call(e, given, turn)
                if hasattr(found, "__next__"):
                    found = [x for _i, x in zip(range(10_000), found, strict=False)]
                return found, [v[0] for p, v in given if p.kind == "trace"]
            except Exception as exc:  # cualquier forma en que el motor diga que no
                first = first or exc
        raise first or V.Unreadable("Faltan datos")

    try:
        found, traces = plazo.ejecuta_con_plazo(work, plazo_s=limit) if limit else work()
        shown = V.show(found)
        steps = next((s for t in (*traces, found) if (s := V.steps(t))), [])
    except V.Unreadable as exc:
        return Result(error=str(exc))
    except Exception as exc:  # frontera: el motor dice por qué no
        return Result(error=_reason(exc))
    return Result(shown["headline"], shown["values"], shown["tables"], shown["text"], shown["points"], shown["of"], steps, "", found)


def as_text(ident: str, texts: Mapping[str, str], r: Result) -> str:
    e = entry(ident)
    lines = [name_of(e.id), *(f"{V.human(k)} = {v}" for k, v in texts.items() if v.strip()), ""]
    lines += [r.headline] if r.headline else []
    lines += [f"{v['name']} = {v['value']}" for v in r.values]
    for t in r.tables:
        lines += ["", t["title"], "\t".join(t["heads"]), *("\t".join(row) for row in t["rows"])]
    return "\n".join([*lines, *([r.text] if r.text else [])]).strip()


__all__ = ["AREAS", "Entry", "KINDS", "Param", "Result", "SHOWN", "area_of", "areas", "as_text", "entry", "example", "fields", "first_module", "makers", "modules", "of_module", "run", "search", "title", "title_of_module", "uses"]

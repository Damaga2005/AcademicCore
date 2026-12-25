# SPDX-License-Identifier: MIT
"""La mesa de Física: del formulario a la entrada del motor, y de su respuesta a lo que se enseña.

Las cuentas son del motor (``physics.calcular``). Aquí se leen los datos con sus unidades y se repite el cálculo para barrer un dato, despejarlo o propagar incertidumbres.
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field, replace

from academic_core.application.formula_text import write
from academic_core.application.math_solver import number
from academic_core.application.math_text import pretty
from academic_core.application.physics_catalog import TITLES
from academic_core.application.physics_charts import chart
from academic_core.application.physics_sketches import sketch
from academic_core.application.physics_wording import VALUES, well_said
from academic_core.application.physics_terms import BY_TOPIC, OUT, SURE, WORDS, Term, symbol, term, unit_text, warm
from academic_core.domain.circuits.physics.calculadoras import calcular
from academic_core.domain.circuits.physics.desarrollo import desarrollo
from academic_core.domain.circuits.physics.unidades import convertir, convertir_salto
from academic_core.domain.circuits.physics.variantes import OPCIONES, VARIANTES, casos, datos
from academic_core.errors import ValidationError

_NUMBER = r"[-+]?(?:\d+(?:[.,]\d*)?|[.,]\d+)"
_QUANTITY = re.compile(rf"\s*({_NUMBER})\s*(?:(?:[·x×*]\s*)?10\s*\^\s*\(?([-+]?\d+)\)?|[eE]([-+]?\d+)|/\s*({_NUMBER})(?=\s*$))?\s*(.*?)\s*$")
_UP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺", "0123456789-+")
_HIDDEN = ("pide", "modo", "submodo", "mode", "tipo", "tipus")
_DELTA = re.compile(r"(delta|salto|incremento|gradiente|diferencia)_t(emp\w*)?(_|$)", re.IGNORECASE)
#: Vectores complejos: una fila por componente, con su parte real y su parte imaginaria.
_PHASOR = re.compile(r"[EHDB]\d?(_|$)|campo_(por|fijo)|corriente_superficial")
KPIS = 4


def bad(message: str) -> ValidationError:
    return ValidationError(f"BAD_INPUT: {message}")


# -- los datos -------------------------------------------------------------------------------------------------------------

def quantity(text: str, unit: str = "", name: str = "el dato", key: str = "") -> float:
    """«5 km/h», «2·10⁶», «3,5», «1/2» → el número en ``unit``."""
    raw = str(text).replace("−", "-").strip()
    raw = re.sub(r"10\s*([⁻⁺]?[⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: "10^" + m[1].translate(_UP), raw)
    if re.match(r"[-+]?10\^", raw):
        raw = re.sub(r"10\^", "1·10^", raw, count=1)
    m = _QUANTITY.match(raw)
    if not raw:
        raise bad(f"escribe {name}")
    if not m:
        raise bad(f"«{text}» no es un número para {name}")
    value = float(f"{m[1].replace(',', '.')}e{int(m[2] or m[3] or 0)}")      # de una vez, para no perder el último decimal
    if m[4]:
        under = float(m[4].replace(",", "."))
        if not under:
            raise bad(f"no se puede dividir entre cero en {name}")
        value /= under
    said = m[5]
    if said and said != unit:
        there = value / 100 if said == "%" and not unit else convertir_salto(value, said) if _DELTA.match(key) and unit in ("K", "°C") else convertir(value, said, unit) if unit else None
        if there is None:
            raise bad(f"«{said}» no es una unidad para {name}" + (f": va en {unit}" if unit else ": no lleva unidad"))
        value = there
    if not math.isfinite(value):
        raise bad(f"{name} es demasiado grande")
    return value


def shown(v: float, digits: int = 10) -> str:
    """El número para leer y para volver a escribir: «1,67·10⁻²⁷»."""
    return "0" if v == 0 else number(float(v), digits)


def _split(path: str) -> list:
    return [int(p) if p.isdigit() else p for p in path.split(".")]


def at(entry: object, path: str) -> object:
    for p in _split(path):
        entry = entry[p]
    return entry


def with_value(entry: dict, path: str, value: object) -> dict:
    out = copy.deepcopy(entry)
    *head, last = _split(path)
    spot = out
    for p in head:
        spot = spot[p]
    spot[last] = value
    return out


def _key(path: str) -> str:
    return next(p for p in reversed(path.split(".")) if not p.isdigit())


def _term(op: str, path: str, entry: dict | None = None) -> Term:
    *up, last = path.split(".")
    if up and last in ("re", "im"):                          # un dato complejo: qué parte es, de qué, y en la unidad del dato
        whole = _term(op, ".".join(up), entry)
        return replace(whole, name=f"{whole.name}, parte {'real' if last == 're' else 'imaginaria'}")
    if up and up[-1].startswith("coeficientes") and re.fullmatch(r"(?:[xyz]\d?)+|c", last):       # los de un polinomio: «x2» es el que va con x²
        return Term("Término constante" if last == "c" else "Coeficiente de " + re.sub(r"\d", lambda m: "⁰¹²³⁴⁵⁶⁷⁸⁹"[int(m[0])], last))
    return warm(term(_key(path), op), entry or {})


def _kind(value: object) -> str:
    if value is None:                                        # una casilla en blanco: el dato que se busca
        return "num"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "num"
    if isinstance(value, str):
        return "text"
    if isinstance(value, dict):
        return "group"
    return "rows" if value and isinstance(value[0], (dict, list, tuple)) else "list"


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "; ".join(_text(v) for v in value)
    return shown(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else str(value)


def _lower(name: str) -> str:
    return name if len(name) > 1 and name[1].isupper() or len(name.split()[0]) == 1 else name[:1].lower() + name[1:]


def _one(name: str) -> str:
    """«Fuerzas conocidas» → «Fuerza conocida», para numerarlas."""
    head = re.match(r"[^(]*?(?= de | que |\s*\(|$)", name)[0]
    single = " ".join(re.sub(r"ones$", "ón", w) if w.endswith("ones") else re.sub(r"les$", "l", w) if w.endswith("les") else re.sub(r"des$", "d", w) if w.endswith("dades") else w[:-1] if w.endswith("s") else w for w in head.split())
    return single + re.sub(r"^ que (entra|sale)n", r" que \1", name[len(head):])


def fields(op: str, entry: dict, case: str = "") -> list[dict]:
    """Los campos del formulario, en orden. ``path`` es dónde va cada uno en la entrada: «cargas.0.q»."""
    selector = VARIANTES[op][0] if op in VARIANTES else ""
    out: list[dict] = []

    def walk(path: str, value: object, group: str) -> None:
        key, kind = _key(path), _kind(value)
        t = _term(op, path, entry)
        row = {"path": path, "label": t.name, "symbol": t.symbol, "unit": t.unit, "kind": kind, "group": group, "value": "", "options": [], "on": False}
        if path == selector or kind == "text" and key in _HIDDEN and (op, path) not in OPCIONES and "." not in path:
            return
        if (op, path) in OPCIONES:
            out.append(row | {"kind": "choice", "value": str(value), "options": [{"id": str(v), "text": n} for v, n in OPCIONES[op, path]]})
        elif kind == "group":
            for k, v in value.items():
                walk(f"{path}.{k}", v, t.name)
        elif kind == "rows":
            out.append(row | {"value": str(len(value))})
            phasor = _PHASOR.match(key) and len(value) == 3 and all(isinstance(x, (list, tuple)) and len(x) == 2 for x in value)
            for i, item in enumerate(value):
                if isinstance(item, dict):
                    for k, v in item.items():
                        walk(f"{path}.{i}.{k}", v, f"{_one(t.name)} {i + 1}")
                else:
                    label = f"{t.name}, en {'xyz'[i]}: parte real; imaginaria" if phasor else f"{_one(t.name)} {i + 1}"
                    out.append(row | {"path": f"{path}.{i}", "kind": "list", "label": label, "group": t.name, "value": _text(item)})
        elif kind == "bool":
            out.append(row | {"on": value, "value": "sí" if value else "no"})
        else:
            out.append(row | {"value": _text(value)})
    for k, v in entry.items():
        walk(k, v, "")
    return out


def read(op: str, entry: dict, texts: dict[str, str]) -> dict:
    """La entrada con lo que se ha escrito. Los errores dicen de qué dato son."""
    out = copy.deepcopy(entry)
    for path, text in texts.items():
        try:
            old = at(out, path)
        except (KeyError, IndexError, TypeError):
            continue
        t, key = _term(op, path, out), _key(path)
        name, kind = f"«{t.name}»", _kind(old)
        if (op, path) in OPCIONES:
            new: object = next((v for v, _n in OPCIONES[op, path] if str(v) == text), old)
        elif kind == "bool":
            new = text == "sí"
        elif kind == "num":
            if op == BY_TOPIC and not text.strip():
                out[path] = None
                continue
            v = quantity(text, t.unit, name, key)
            new = int(v) if isinstance(old, int) and v == int(v) else v
        elif kind == "list":
            parts = [p for p in re.split(r"\s*[;\n]\s*", text.strip().strip("()[]")) if p]
            if old and isinstance(old[0], str):
                new = parts
            else:
                new = [quantity(p, t.unit, name, key) for p in parts]
            if not new and old:
                raise bad(f"{name} necesita algún valor, separados con «;»")
        else:
            new = text
        out = with_value(out, path, new)
    return out


def grown(entry: dict, path: str, by: int, i: int = -1) -> dict:
    """Una fila más (copia de la última) o la fila ``i`` menos."""
    rows = list(copy.deepcopy(at(entry, path)))
    if by > 0:
        rows.append(copy.deepcopy(rows[-1]))
    elif len(rows) > 1:
        del rows[i]
    return with_value(entry, path, rows)


def same(a: object, b: object) -> bool:
    """Los mismos datos, salvo lo que redondea un campo (diez cifras)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(map(same, a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        return math.isclose(a, b, rel_tol=6e-10)
    return type(a) is type(b) and a == b


# -- el resultado ----------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Row:
    key: str
    name: str
    symbol: str
    unit: str
    text: str
    value: float | None = None                              # solo si es un número
    given: bool = False                                     # ya era un dato


@dataclass(frozen=True)
class Solved:
    op: str
    case: str
    entry: dict = field(hash=False)
    rows: tuple[Row, ...] = ()
    kpis: tuple[Row, ...] = ()
    seal: dict = field(default_factory=dict, hash=False)
    hypotheses: tuple[dict, ...] = ()
    warnings: tuple[str, ...] = ()
    steps: tuple[dict, ...] = ()
    graph: object = None                                    # la del motor o, si no trae, la de ``physics_charts``
    sketch: object = None                                   # ``physics_sketches.Sketch``


_SEALS = {"verificado": ("ok", "Comprobado", "El resultado se ha comprobado por otro camino"), "solo_numerico": ("warn", "Solo numérico", "Es una aproximación numérica, sin una comprobación exacta"),
          "no_verificado": ("warn", "Sin comprobar", "No se ha podido comprobar por otro camino"), "discrepa": ("bad", "No cuadra", "Los dos caminos no dan lo mismo: o los datos no encajan entre sí, o el resultado no es de fiar")}
#: Lo que dice el motor cuando ha usado la fórmula y no hay otro camino: no es una aproximación.
_FORMULA = re.compile("la comprobación reescribe el mismo cálculo|sin segundo camino")
_STATES = {"cumplida": ("ok", ""), "valida": ("ok", ""), "verificada": ("ok", "comprobada"), "verificado": ("ok", "comprobado"), "asumida": ("warn", "se da por supuesta"), "asumido": ("warn", "se da por supuesto"), "aproximacion": ("warn", "es una aproximación"),
           "aproximacion_al_limite": ("warn", "está al límite de lo válido"), "usar_formulas_exactas": ("warn", "aquí harían falta las fórmulas exactas"), "verificada_V_CM_cero": ("ok", "comprobada: el centro de masas no se mueve"), "refutada_W_no_nulo": ("bad", "no se cumple: el trabajo no es cero"),
           "violacion": ("bad", "no se cumple"), "no_cumplida": ("bad", "no se cumple")}
#: Palabras de las hipótesis y de los estados que ``WORDS`` no acentúa.
_MORE = {"ecuacion": "ecuación", "elastico": "elástico", "elastica": "elástica", "vacio": "vacío", "termico": "térmico", "termica": "térmica", "regimen": "régimen", "paraxial": "paraxial", "homogeneo": "homogéneo", "homogenea": "homogénea", "movimiento": "movimiento", "numero": "número", "metodo": "método", "monocromatica": "monocromática", "traslacion": "traslación", "rotacion": "rotación", "termodinamico": "termodinámico", "pequenas": "pequeñas",
         "pequeno": "pequeño", "pequena": "pequeña", "rapido": "rápido", "rapida": "rápida", "aproximacion": "aproximación", "simetria": "simetría", "relativista": "relativista", "solido": "sólido", "rigido": "rígido", "constantes": "constantes", "teorica": "teórica", "logica": "lógica", "atenuacion": "atenuación", "propagacion": "propagación", "interaccion": "interacción", "radiacion": "radiación", "estatica": "estática", "mecanica": "mecánica", "clasica": "clásica", "sinusoidal": "sinusoidal", "sin": "sin", "distribucion": "distribución", "poblacion": "población",
         "acumulacion": "acumulación", "perdidas": "pérdidas", "perdida": "pérdida", "union": "unión", "unica": "única", "unico": "único", "isotropo": "isótropo", "correccion": "corrección", "conservacion": "conservación", "gravitatorio": "gravitatorio", "analitico": "analítico", "analitica": "analítica", "critico": "crítico", "infinitamente": "infinitamente", "esferica": "esférica", "cilindrica": "cilíndrica", "ley": "ley", "dimension": "dimensión", "parametros": "parámetros", "angulo": "ángulo"}


def _words(ident: str) -> str:
    """«rozamiento_del_aire_despreciable» → «Rozamiento del aire despreciable»."""
    text = " ".join(_MORE.get(w.lower(), WORDS.get(w, w) if not re.fullmatch(r"de|la|el|y|o|en|a|sin|por|con|no|es|se", w) else w) for w in str(ident).replace("_", " ").split())
    return text[:1].upper() + text[1:]


def hypothesis(item: object) -> dict:
    name, state = (item[0], str(item[1]) if len(item) > 1 else "asumida") if isinstance(item, (tuple, list)) else (item, "asumida")
    level, said = _STATES.get(state, ("warn", _words(state).lower()))
    return {"text": _words(name), "level": level, "said": said}


_SUBS = {str(d): "₀₁₂₃₄₅₆₇₈₉"[d] for d in range(10)}
_GREEKS = ("alpha", "beta", "gamma", "theta", "phi", "omega", "omega0", "lambda", "mu", "sigma", "tau", "rho", "eta", "epsilon", "angulo")


def _line(text: str) -> str:
    """Un renglón del motor para leer: sin guiones bajos sueltos, con coma decimal."""
    t = pretty(re.sub(r"<(\w)>\s*=", r"⟨\1⟩ =", str(text)))
    t = re.sub(r"(?<![\w·])(k?m|cm|mm|s)([23])\b(?!\s*=)", lambda m: m[1] + "²³"[int(m[2]) - 2], t)
    t = re.sub(r"\d+\.\d{7,}(?![\d]*[eE])", lambda m: f"{float(m[0]):.6g}" if float(m[0]) >= 1e-4 else m[0], t)
    t = re.sub(r"(\d)\.(\d+)\s*[eE]([-+]?\d+)", lambda m: f"{m[1]}.{m[2]}·10{str(int(m[3])).translate(str.maketrans('0123456789-', '⁰¹²³⁴⁵⁶⁷⁸⁹⁻'))}", t)
    t = re.sub(r"(?<=\d)[eE]([-+]\d+)", lambda m: "·10" + str(int(m[1])).translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")), t)
    t = re.sub(r"(?<=\d), (?=[\w(])", "; ", t)
    t = re.sub(r"(?<!Ec. )(?<!Ec. \d)(?<!Ec. \d\d)(?<!Ecs. \d\d)(?<=\d)\.(?=\d)", ",", t)      # «Ec. 26.12» es un número de ecuación
    t = re.sub(r"\b([aF])_([cntr])\b", lambda m: m[1] + {"c": "", "t": "ₜ", "n": "ₙ", "r": "ᵣ"}[m[2]], t)
    t = re.sub(r"(\d),0(?!\d)", r"\1", t)
    t = re.sub(r"\bTrue\b", "sí", re.sub(r"\bFalse\b", "no", re.sub(r"(?<=[à-ÿ])(n|l)?_(?=[a-zà-ÿ]{3})", lambda m: (m[1] or "") + " ", t)))
    t = re.sub(r"(?<![\w·])([A-Za-z]+)_(\w+)", lambda m: symbol(m[1]) + _SUBS.get(m[2], " " + WORDS.get(m[2], m[2]).replace("_", " ")), t)
    t = re.sub(r"(?<![\w·])[A-Za-z]+\d*(?![\w(])", lambda m: symbol(m[0]) if re.fullmatch(r"[A-Za-z]\d+", m[0]) or m[0] in _GREEKS else _MORE.get(m[0], m[0]) if m[0].islower() and len(m[0]) > 4 else m[0], t)
    return re.sub(r"\s*->\s*", " → ", t).replace("+/-", "±")


def with_unit(text: str, unit: str) -> str:
    """«30°», «20 m/s»."""
    return f"{text}{unit}" if unit == "°" else f"{text} {unit}".strip()


def steps(trace) -> tuple[dict, ...]:
    out = []
    for s in trace:
        body = re.fullmatch(r"\\begin\{gathered\}(.*)\\end\{gathered\}", s.latex, re.S)
        lines = [p.strip() for p in re.split(r"\s*\\\\\s*", body[1])] if body else [s.latex] if s.latex else []
        out.append({"title": _line(s.label), "before": _line(s.before), "after": _line(s.after), "why": _line(s.why), "lines": [t for t in lines if t], "conditions": "; ".join(_line(c) for c in s.conditions)})
    return tuple(out)


def _flat(values: dict, units: dict, prefix: str = "") -> list[tuple[str, object, str]]:
    out: list[tuple[str, object, str]] = []
    for k, v in values.items():
        path = f"{prefix}{k}"
        if isinstance(v, dict):
            out += _flat(v, {a: units.get(f"{k}.{a}", units.get(a, "")) for a in v}, f"{path}.")
        elif isinstance(v, (list, tuple)) and v and isinstance(v[0], dict):
            for i, item in enumerate(v):
                out += _flat(item, {}, f"{path}.{i}.")
        else:
            out.append((path, v, str(units.get(k, ""))))
    return out


def _say(v: object) -> str:
    if v is None:
        return "no existe"
    if isinstance(v, bool):
        return "sí" if v else "no"
    if isinstance(v, (int, float)):
        return shown(v, 6) if math.isfinite(v) else "infinito" if v > 0 else "−infinito" if v < 0 else "no existe"
    if isinstance(v, complex):
        return f"{shown(v.real, 6)} {'−' if v.imag < 0 else '+'} {shown(abs(v.imag), 6)}·i"
    if isinstance(v, (list, tuple)):
        few = [_say(x) for x in v[:12]]
        return "(" + "; ".join(few) + (f"; … {len(v)} valores" if len(v) > 12 else "") + ")"
    said = _words(v) if re.fullmatch(r"\w+", str(v)) else _line(str(v))
    return VALUES.get(said, said)


def _numbers(entry: object) -> list[float]:
    if isinstance(entry, dict):
        return [x for v in entry.values() for x in _numbers(v)]
    if isinstance(entry, (list, tuple)):
        return [x for v in entry for x in _numbers(v)]
    return [float(entry)] if isinstance(entry, (int, float)) and not isinstance(entry, bool) else []


def _named(op: str, path: str, unit: str) -> Term:
    t = _plainly_named(op, path, unit)
    if not unit and re.search(r"_J\.(?:\w+\.)?(?:Q|W|dU|delta_U)$", path):       # la unidad va en el nombre del grupo: «procesos_J.….Q»
        t = replace(t, unit="J")
    return replace(t, name=well_said(t.name, rules=False))


def _plainly_named(op: str, path: str, unit: str) -> Term:
    parts = path.split(".")
    if len(parts) == 3 and parts[1].isdigit() and (known := SURE.get(f"{parts[0]}.*.{parts[2]}")):       # una casilla de una tabla
        return Term(f"{known[0]} ({int(parts[1]) + 1})", "", known[1])
    if known := SURE.get(f"{op}.{path}") or SURE.get(path) or SURE.get(parts[-1]):
        return Term(known[0], "", known[1])
    t = Term(OUT[parts[-1]][0], "", unit_text(unit) or OUT[parts[-1]][1]) if parts[-1] in OUT else term(parts[-1], op, unit)
    if len(parts) > 1 and parts[-2].isdigit():
        return replace(t, name=f"{t.name} ({int(parts[-2]) + 1})")
    if len(parts) > 1:
        up = _words(parts[-2]) if len(parts[-2]) > 1 else parts[-2]
        return replace(t, name=f"{up}: {_lower(t.name)}") if len(parts[-1]) > 1 else replace(t, name=f"{term(parts[-2], op, unit).name} de {parts[-1]}", symbol="", unit=t.unit or term(parts[-2], op).unit)
    return t


def rows(op: str, entry: dict, values: dict, units: dict) -> tuple[Row, ...]:
    inputs = {k: term(k, op) for k, v in entry.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    out = []
    for path, v, unit in _flat(values, units):
        if path in _HIDDEN or path == "subtipo":
            continue
        t = _named(op, path, unit)
        plain = isinstance(v, (int, float)) and not isinstance(v, bool)
        given = plain and entry.get(path, 0) is not None and any(float(entry[k]) == float(v) and (k == path or k.split("_")[0] == path.split("_")[0] or i.name == t.name) for k, i in inputs.items())
        row = Row(path, t.name, t.symbol, t.unit, _say(v), float(v) if plain and math.isfinite(v) else None, given)
        twin = next((i for i, o in enumerate(out) if (o.name, o.unit, o.text) == (row.name, row.unit, row.text) and (o.symbol == row.symbol or not (o.symbol and row.symbol))), None)
        if twin is None:
            out.append(row)
        elif row.symbol and not out[twin].symbol:            # el motor da el mismo resultado con dos claves: se enseña una vez
            out[twin] = replace(out[twin], symbol=row.symbol)
    return tuple(out)


#: Lo que se suele preguntar: va antes que lo intermedio.
_MAIN = re.compile(r"max|total|alcance|imagen|imatge|aument|final|impact|rendim|periodo|periode|equilibri|result|neta|normal|aceleracion$|acceleracio|req|ceq|eficien|orbita|fem|umbral|cinetica_max|refrac")


#: Lo que se pregunta en los problemas más comunes, en su orden. Los demás usan ``_MAIN``.
_FIRST = {
    "calculadora_dinamica_newton_general": "sentido_movimiento aceleracion_m_s2 fuerza_normal_N fuerza_rozamiento_real_N",
    "calculadora_solido_rigido_rodadura_general": "aceleracion_centro_masas_m_s2 velocidad_tras_descenso_h_m_s fuerza_rozamiento_N desliza",
    "rodadura_plano_inclinado": "aceleracion_CM fuerza_rozamiento_Fr rueda_sin_deslizar angulo_maximo_rodadura_grados",
    "curva_peraltada_rozamiento": "velocidad_optima_m_s velocidad_minima_m_s velocidad_maxima_m_s",
    "escalera_apoyada_estatica": "escalera_estable normal_suelo_N1 normal_pared_N2 coeficiente_rozamiento_minimo",
    "equilibrio_general_2d": "magnitud_1_N magnitud_2_N", "equilibrio_general_3d": "magnitud_1_N magnitud_2_N magnitud_3_N",
    "atwood_con_inercia_polea": "aceleracion_a_m_s2 tension_cuerda_m1_T1_N tension_cuerda_m2_T2_N velocidad_final_v_m_s",
    "colision_dos_cuerpos_1d": "v1f v2f V_CM variacion_energia_cinetica",
    "choque_con_muelle_1d": "compresion_maxima_muelle_m velocidad_v1f_SLAB velocidad_v2f_SLAB velocidad_CM",
    "calculadora_sistemes_particules_colisions_general": "v1_final_m_s v2_final_m_s energia_disipada_choque_J velocidad_cm_m_s masa_total_kg posicion_cm_m",
    "cruce_rio_relativo": "menor_tiempo.tiempo_segundos menor_tiempo.desviacion_aguas_abajo_metros cruce_enfrente.angulo_aguas_arriba_grados cruce_enfrente.tiempo_segundos",
    "calculadora_vibracions_ones_harmonica_optica": "distancia_imagen_s_prime_m aumento_lateral_m naturaleza_imagen orientacion_imagen periodo_s frecuencia_hz velocidad_propagacion_m_s elongacion_x_m elongacion_y_m velocidad_m_s velocidad_transversal_m_s",
    "cuerpos_en_el_plano": "carga_desconocida_C distancia_maxima_m punto_de_equilibrio_m velocidad_al_llegar_m_s fuerza_modulo_N fuerza_vector_N trabajo_del_campo_J campo_electrico_vector_N_C gravedad_vector_m_s2 campo_electrico_modulo_N_C gravedad_modulo_m_s2",
    **{f"cuerpos_en_el_plano {c}": "velocidad_al_llegar_m_s trabajo_del_campo_J fuerza_modulo_N fuerza_vector_N" for c in ("cargas_camino", "masas_camino")},
    "potencial_sistema_carregues_puntuals": "campo_electrico_vector_N_C campo_electrico_modulo_N_C potencial_V",
    "ecuacion_de_onda": "ecuacion_de_la_onda fase_inicial_rad velocidad_transversal_m_s elongacion_y_m velocidad_propagacion_m_s amplitud_m longitud_onda_m",
    "ecuacion_de_onda escrita": "longitud_onda_m periodo_s velocidad_propagacion_m_s sentido_de_la_onda",
    "calculadora_lents_primes_i_dioptres": "posicion_imagen_s_prima_m aumento_lateral tipo_imagen potencia_dioptrias_D potencia_dioptrio",
    "calculadora_snell_reflexio_total": "angulo_refraccion_deg reflexion_total_interna desviacion_minima_prisma_deg angulo_critico_deg reflectancia_R",
    "energia_solido_rodante": "v_CM velocidad_angular_omega energia_cinetica_traslacion energia_cinetica_rotacion",
    "ciclo_carnot": "rendimiento_porcentaje trabajo_util_J calor_absorbido_QH_J calor_cedido_QC_J", "ciclo_otto": "rendimiento_porcentaje trabajo_util_neto_J calor_absorbido_Q_in_J calor_cedido_Q_out_J",
    "proceso_termodinamico": "trabajo_realizado_por_gas_J calor_Q_J variacion_energia_interna_Delta_U_J T2_K",
    "calculadora_termodinamica_processos_cicles_general": "rendimiento_porcentual trabajo_neto_W_J trabajo_W_J calor_transferido_Q_J calor_absorbido_Qin_J variacion_energia_interna_J P2_Pa",
    "tensor_tensiones_2d": "sigma1_Pa sigma2_Pa sigma_von_mises_Pa estado", "oscilador_amortiguado": "regimen factor_calidad_Q pseudoperiodo_T_prime constante_tiempo_tau",
    "oscilador_forzado_estacionario": "amplitud_posicion_A frecuencia_propia_omega0 factor_calidad_Q potencia_media_absorbida",
}


def _best(found: tuple[Row, ...], op: str = "", case: str = "", wanted: str = "") -> tuple[Row, ...]:
    """Hasta cuatro resultados que no eran datos, sin repetir una magnitud en otra unidad."""
    by = {r.key: r for r in found if not r.given}
    if op == BY_TOPIC:                                       # el motor pone delante lo que se pide
        return tuple(by.values())[:KPIS]
    if asked := [by[k] for k in wanted.split(",") if k in by]:      # lo que pregunta el enunciado
        return tuple(asked[:KPIS])
    if asked := [by[k] for k in _FIRST.get(f"{op} {case}", _FIRST.get(op, "")).split() if k in by][:KPIS]:
        return tuple(asked)
    out: list[Row] = []
    for r in found:
        if r.value is None or r.given or any(o.name == r.name and o.symbol == r.symbol or r.value and o.value and o.unit != r.unit and abs(math.log10(abs(o.value / r.value)) % 3) < 1e-9 and r.name.split()[0] == o.name.split()[0] for o in out):
            continue
        if re.search(r"error|residu|discrep|numeric|verific|^numero_(cargas|masas|particulas)", r.key):
            continue
        out.append(r)
    first = [r for r in out if _MAIN.search(r.key.lower())][:KPIS]
    chosen = first + [r for r in out if r not in first][: KPIS - len(first)]
    return tuple(r for r in out if r in chosen)


def _run(op: str, entry: dict, detail: str = "detallado"):
    return calcular({"operacion": op, "entrada": copy.deepcopy(entry), "nivel_detalle": detail})


def _worked(op: str, entry: dict, r) -> tuple[dict, ...]:
    """Los pasos del motor y, si solo cuentan el método, las fórmulas comprobadas de ``desarrollo``."""
    found = steps(r.traza.steps)
    if any(s["lines"] for s in found) or not (more := desarrollo(op, entry, r.valores)):
        return found
    # el motor resume el resultado en una línea: con las fórmulas delante ya sobra
    return tuple(s | {"after": ""} for s in found) + tuple({"title": t, "before": "", "after": "", "why": "", "lines": lines, "conditions": ""} for t, lines in more)


def _warning(op: str, text: str) -> str:
    """Los avisos del motor nombran los resultados por su clave: aquí, por su nombre."""
    if not (m := re.match(r"(resultado infinito en|no definido con estos datos \(se omite\):) ([\w., ]+?)(?:: .*)?$", text)):
        return _line(text)
    names = ", ".join(f"«{_named(op, k, '').name}»" for k in m[2].split(", "))
    many = ", " in m[2]
    if m[1].startswith("no"):
        return f"{names}: {'no tienen' if many else 'no tiene'} valor con estos datos"
    return f"{names}: {'salen infinitos' if many else 'sale infinito'}. Es un caso límite, o hay un dato que no puede ser"


def solve(op: str, entry: dict, case: str = "") -> Solved:
    r = _run(op, entry)
    found = rows(op, entry, r.valores, r.unidades)
    level, name, why = _SEALS.get(r.sello.verdict, ("warn", _words(r.sello.verdict), "El motor no lo da por comprobado"))
    if r.sello.verdict == "solo_numerico" and _FORMULA.match(str(r.sello.detail)):
        name, why = "Con la fórmula", "Sale de la fórmula, sin una segunda comprobación por otro camino"
    hyps = tuple(hypothesis(h) for h in r.hipotesis)
    return Solved(op, case, entry, found, _best(found, op, case, str(entry.get("pide") or "")), {"id": level, "name": name, "why": why, "method": _words(str(r.sello.method).replace(".", ": ")), "detail": _line(r.sello.detail)}, hyps, tuple(_warning(op, str(a)) for a in r.avisos), _worked(op, entry, r), r.grafica or chart(op, entry, r.valores), sketch(op, entry, r.valores))


def _written(formula: str) -> str:
    try:
        return write(formula)
    except ValueError:                                      # mejor sin ella que con media
        return ""


def report(s: Solved) -> str:
    """El informe para pegar en unos apuntes."""
    case = dict(casos(s.op)).get(s.case, "")
    lines = [TITLES[s.op] + (f": {_lower(case)}" if case else ""), "", "Datos"]
    lines += [f"  {f['label']}{' ' + f['symbol'] if f['symbol'] else ''} = {with_unit(f['value'], f['unit'])}" for f in fields(s.op, s.entry, s.case) if f["kind"] != "rows"]
    lines += ["", "Resultados"] + [f"  {r.name}{' ' + r.symbol if r.symbol else ''} = {r.text if r.text == 'no existe' else with_unit(r.text, r.unit)}" for r in s.rows if not r.given]
    lines += ["", "Desarrollo"]
    for i, step in enumerate(s.steps, 1):
        lines += [f"  {i}. {step['title']}", *(f"     {step[k]}" for k in ("before", "why") if step[k]), *(f"     {t}" for t in map(_written, step["lines"]) if t), *([f"     {step['after']}"] if step["after"] else [])]
    if s.hypotheses:
        lines += ["", "Se supone"] + [f"  {h['text']}{': ' + h['said'] if h['said'] else ''}" for h in s.hypotheses]
    return "\n".join([*lines, *(["", *s.warnings] if s.warnings else []), "", f"{s.seal['name']}: {s.seal['method']}" + (f" ({s.seal['detail']})" if s.seal["detail"] else "")])


# -- jugar con los datos ---------------------------------------------------------------------------------------------------

def movable(op: str, entry: dict, case: str = "") -> list[dict]:
    """Los datos que son un número y se pueden mover."""
    return [f for f in fields(op, entry, case) if f["kind"] == "num" and f["value"]]


def _outputs(op: str, entry: dict) -> dict[str, float]:
    try:
        r = _run(op, entry, "resumen")
    except ValidationError:
        return {}
    return {p: float(v) for p, v, _u in _flat(r.valores, {}) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)}


@dataclass(frozen=True)
class Sweep:
    path: str
    xs: tuple[float, ...]
    curves: dict[str, tuple[float, ...]] = field(hash=False)  # clave del resultado → valores (NaN donde no hay)


def span(op: str, path: str, value: float) -> tuple[float, float]:
    """El tramo que se propone para barrer un dato."""
    unit = _term(op, path).unit
    if unit == "°":
        return (0.0, 90.0) if 0 <= value <= 90 else (-180.0, 180.0)
    if value == 0:
        return 0.0, 10.0
    return tuple(sorted((0.2 * value, 2 * value)))


def sweep(op: str, entry: dict, path: str, lo: float, hi: float, points: int = 61, stop=lambda: False) -> Sweep:
    if not lo < hi:
        raise bad("el principio del tramo tiene que ser menor que el final")
    whole = isinstance(at(entry, path), int)
    xs = [lo + (hi - lo) * i / (points - 1) for i in range(points)]
    if whole:
        xs = [float(n) for n in range(math.ceil(lo), math.floor(hi) + 1)][:201]
        if len(xs) < 2:
            raise bad("en ese tramo no caben dos números enteros")
    found = []
    for x in xs:
        if stop():
            raise bad("cancelado")
        found.append(_outputs(op, with_value(entry, path, int(x) if whole else x)))
    keys = [k for k in dict.fromkeys(k for f in found for k in f) if k in _outputs(op, entry) or sum(k in f for f in found) > len(found) // 2]
    curves = {k: tuple(f.get(k, math.nan) for f in found) for k in keys}
    if not curves:
        raise bad("en ese tramo el motor no da ningún resultado")
    return Sweep(path, tuple(xs), {k: c for k, c in curves.items() if any(math.isfinite(y) for y in c)})


def moving(s: Sweep) -> list[str]:
    """Los resultados que cambian con el barrido (los que no, no hace falta dibujarlos)."""
    out = []
    for k, c in s.curves.items():
        ys = [y for y in c if math.isfinite(y)]
        if max(ys) - min(ys) > 1e-9 * max(abs(max(ys)), abs(min(ys)), 1e-300) and any(abs(y - x) > 1e-12 * max(1.0, abs(x)) for x, y in zip(s.xs, c, strict=True) if math.isfinite(y)):
            out.append(k)
    return out


@dataclass(frozen=True)
class Goal:
    found: tuple[float, ...]
    lo: float
    hi: float


def seek(op: str, entry: dict, path: str, result: str, target: float, points: int = 121) -> Goal:
    """Los valores de un dato con los que un resultado vale lo pedido. Solo dice los que encuentra en el tramo, comprobados."""
    now = float(at(entry, path))
    if isinstance(at(entry, path), int):
        xs = [float(n) for n in range(1, 201)]
        hits = [x for x in xs if abs(_outputs(op, with_value(entry, path, int(x))).get(result, math.inf) - target) <= 1e-9 * max(1.0, abs(target))]
        return Goal(tuple(hits[:4]), 1, 200)
    unit = _term(op, path, entry).unit
    if unit == "°":
        xs = [-90 + 270 * i / (points - 1) for i in range(points)] if now < 0 else [180 * i / (points - 1) for i in range(points)]
    elif now == 0 or unit == "°C":
        size = max(abs(now), 100.0)
        xs = [now - size + 2 * size * i / (points - 1) for i in range(points)]
    else:
        xs = sorted(now * 10 ** (-4 + 8 * i / (points - 1)) for i in range(points))

    def gap(x: float) -> float:
        return _outputs(op, with_value(entry, path, x)).get(result, math.nan) - target
    ys = [gap(x) for x in xs]
    scale = max(abs(target), 1e-300) if target else max((abs(y) for y in ys if math.isfinite(y)), default=1.0)
    out: list[float] = []
    for a, b, fa, fb in zip(xs, xs[1:], ys, ys[1:], strict=False):
        if fa == 0:
            out.append(a)
        if not (math.isfinite(fa) and math.isfinite(fb)) or fa * fb >= 0:
            continue
        for _ in range(100):
            m = (a + b) / 2
            fm = gap(m)
            if not math.isfinite(fm) or m in (a, b):
                break
            if fa * fm <= 0:
                b, fb = m, fm
            else:
                a, fa = m, fm
        best = a if abs(fa) <= abs(fb) else b
        if min(abs(fa), abs(fb)) <= 1e-7 * scale:           # en un salto no se anula: no es solución
            out.append(best)
    if ys and ys[-1] == 0:
        out.append(xs[-1])
    clean: list[float] = []
    for x in out:
        if not any(math.isclose(x, c, rel_tol=1e-9, abs_tol=1e-12) for c in clean):
            clean.append(float(f"{x:.12g}"))
    return Goal(tuple(clean[:4]), xs[0], xs[-1])


@dataclass(frozen=True)
class Spread:
    value: float
    total: float
    parts: tuple[tuple[str, float], ...]                    # (dato, lo que aporta), de más a menos


def spread(op: str, entry: dict, errors: dict[str, float]) -> dict[str, Spread]:
    """Incertidumbre de cada resultado: derivadas numéricas centradas y suma en cuadratura (datos independientes, errores pequeños)."""
    base = _outputs(op, entry)
    parts: dict[str, list[tuple[str, float]]] = {k: [] for k in base}
    broken: set[str] = set()
    for path, u in errors.items():
        x = at(entry, path)
        if not u or isinstance(x, bool) or not isinstance(x, (int, float)):
            continue
        h = abs(u) * 1e-2                                   # dentro del propio error: es donde interesa la pendiente
        up, down = _outputs(op, with_value(entry, path, x + h)), _outputs(op, with_value(entry, path, x - h))
        for k in base:
            if k in up and k in down:
                parts[k].append((path, abs((up[k] - down[k]) / (2 * h)) * abs(u)))
            else:
                broken.add(k)
    return {k: Spread(v, math.sqrt(sum(p * p for _n, p in parts[k])), tuple(sorted((p for p in parts[k] if p[1] > 0), key=lambda p: -p[1]))) for k, v in base.items() if k not in broken}


def rounded(value: float, error: float) -> tuple[str, str]:
    """«9,81 ± 0,03»: el error con dos cifras si empieza por 1 y una si no, y el valor hasta ahí."""
    if not error or not math.isfinite(error):
        return shown(value, 6), "0"
    place = math.floor(math.log10(abs(error)))
    digits = 2 if abs(error) / 10**place < 1.95 else 1
    error = round(error, digits - 1 - place)
    top = math.floor(math.log10(abs(value))) if value else place
    if -4 <= top < 6 and place > -6:
        n = max(0, digits - 1 - place)
        return f"{round(value, digits - 1 - place):.{n}f}".replace(".", ",").replace("-", "−"), f"{error:.{n}f}".replace(".", ",")
    n = max(0, top - place + digits - 1)
    up = str(top).translate(str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻"))
    return f"{value / 10**top:.{n}f}·10{up}".replace(".", ",").replace("-", "−"), f"{error / 10**top:.{n}f}·10{up}".replace(".", ",")


__all__ = ["Goal", "KPIS", "Row", "Solved", "Spread", "Sweep", "at", "bad", "casos", "datos", "fields", "grown", "hypothesis", "movable", "moving", "quantity", "read", "report", "rounded", "rows", "same", "seek", "shown", "solve", "span", "spread", "steps", "sweep", "unit_text", "with_unit", "with_value"]

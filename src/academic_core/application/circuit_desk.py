# SPDX-License-Identifier: MIT
"""Resolver un circuito dibujado o escrito: qué se le puede preguntar, respuestas con sus pasos, comprobar lo
que da el estudiante, comparar métodos y ver qué pasa con las tolerancias.

Todo el cálculo es del motor (``circuits.resolutor``); aquí se le pasa el texto y se escribe lo que devuelve
como se lee en clase (``1,25 mA``, no ``0.00125 A``).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import product

from academic_core.application.circuit_sketch import GROUND, Line, is_ground, read, switched, write
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud, numero

PHASES = {"CLASSIFY": "Clasificar", "CHOOSE_METHOD": "Elegir método", "ASSUME": "Hipótesis", "FORMULATE": "Plantear",
          "SOLVE": "Resolver", "RESULT": "Resultado", "VERIFY": "Comprobar", "CHECK_ASSUMPTION": "Comprobar hipótesis",
          "BACKTRACK": "Rectificar"}
_UNIT = {"V": "V", "I": "A", "P": "W", "ZIN": "Ω", "ZOUT": "Ω", "AV": ""}
_NUM = r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?"
_QUANTITY = re.compile(rf"(?<![\w.,])({_NUM})(\s*\(= [^)]*\))?(\s*∠\s*{_NUM}°)?\s?(V|A|W|Ω|s|Hz)(?![\w/·+])")
_PLAIN = re.compile(rf"(?<![\w.,])({_NUM})(?!\w|[.,]\d)")


def split(asks: str) -> list[str]:
    """``"V(a,b), I(R1)"`` → ``["V(a,b)", "I(R1)"]``, sin repetidos."""
    out, depth, cur = [], 0, ""
    for ch in asks + ",":
        depth += (ch in "([") - (ch in ")]")
        if ch in ",;\n" and depth <= 0:
            if cur.strip() and cur.strip() not in out:
                out.append(cur.strip())
            cur, depth = "", 0
        else:
            cur += ch
    return out


def pretty(text: str) -> str:
    """Los números del motor como se escriben a mano: prefijo, coma decimal, · y −."""
    def num(x: str) -> float:                           # el resto de redondeo de un cálculo de 50 cifras es cero
        v = float(x)
        return 0.0 if abs(v) < 1e-24 else v

    def one(m) -> str:
        angle = f" ∠ {numero(num(m[3].replace('∠', '').replace('°', '')))}°" if m[3] else ""
        return f"{magnitud(num(m[1]), m[4])}{angle}"
    text = re.sub(r" de CI-\d+(?:\.\d+)?\b", "", text)       # etiquetas de desarrollo del motor, que no dicen nada a quien estudia
    out = _QUANTITY.sub(one, text)
    out = _PLAIN.sub(lambda m: m[1].replace("-", "−") if m[1].lstrip("-").isdigit() and len(m[1]) < 7 else numero(num(m[1])), out)
    out = re.sub(rf"\bj({_NUM})(?![\w.])", lambda m: "j" + numero(num(m[1])), out).replace(" - j", " − j")
    out = re.sub(r"\bs\*s\*s\b", "s³", out)
    out = re.sub(r"\bs\*s\b", "s²", out)
    out = re.sub(r"(?<=\d )u(?=[FHAVWSsm]\b)", "µ", out)
    out = re.sub(r"\b(\w+)\^2\b", r"\1²", out)
    out = re.sub(r"(\d)([kM]?Hz)\b", r"\1 \2", out)
    out = out.replace("da IC=, iniciales o el circuito de antes de t = 0", "escribe en la pieza su valor en t = 0").replace(" | regiones: ", " · ")
    return out.replace("*", "·").replace("Ohm", "Ω").replace("≈", " ≈ ").replace("  ≈  ", " ≈ ").replace("--", "").strip()


@dataclass
class Facts:
    """Lo que se sabe del circuito sin preguntar nada."""

    error: str = ""
    kind: str = ""
    summary: str = ""
    options: list[tuple[str, str, str]] = field(default_factory=list)
    entry: str = ""
    exit: str = ""
    table: object = None              # TablaOperacion, o None si no hay continua que dar
    table_error: str = ""
    methods: list[tuple[str, str, bool, str]] = field(default_factory=list)
    nonlinear: bool = False
    signal: bool = False              # alguna fuente con amplitud de alterna
    storage: bool = False
    notes: list[str] = field(default_factory=list)
    names: dict[str, str] = field(default_factory=dict)     # VS1 (motor) → S1 (dibujo)


@dataclass
class Answer:
    ask: str
    text: str = ""
    error: str = ""
    method: str = ""
    checked: bool = False
    steps: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    theory: list[tuple[str, str]] = field(default_factory=list)
    value: float | None = None        # módulo si es un fasor
    unit: str = ""
    curves: list[dict] = field(default_factory=list)


def _names(names: dict[str, str]):
    """Vuelve a llamar ``S1`` a la fuente de 0 V con la que el motor ve un interruptor cerrado."""
    if not names:
        return lambda t: t
    rx = re.compile(r"\b(" + "|".join(map(re.escape, names)) + r")\b", re.I)
    up = {k.upper(): v for k, v in names.items()}
    return lambda t: rx.sub(lambda m: up[m[1].upper()], t)


def prepare(text: str) -> tuple[str, str | None, dict[str, str], list[Line], list[str]]:
    """La netlist que entiende el motor (después y antes de t = 0), o ``ValueError`` si algo no se lee."""
    lines, extra, problems = read(text)
    if problems:
        raise ValueError("; ".join(problems))
    if not lines:
        raise ValueError("el circuito está vacío")
    after, before, names = switched(lines, extra)
    return after, before, names, lines, extra


def mega_notes(lines: list[Line]) -> list[str]:
    """CI-22: «1M» es una mili en SPICE; quien escribe una resistencia de 1M casi siempre quiere megas."""
    from academic_core.domain.circuits.circuits.resolutor import aviso_mega
    return [w for x in lines if x.kind == "R" and x.tail and (w := aviso_mega(x.ref, x.tail.split()[0]))]


def study(text: str) -> Facts:
    from academic_core.domain.circuits.circuits.resolutor import analisis_posibles, metodos_de
    from academic_core.domain.circuits.circuits.tabla_operacion import tabla_operacion
    f = Facts()
    try:
        after, before, names, lines, _extra = prepare(text)
        found = analisis_posibles(after)
    except Exception as exc:  # noqa: BLE001 — se enseña: es lo que hay que corregir en la netlist
        f.error = pretty(str(exc))
        return f
    back, f.names = _names(names), names
    f.kind = re.sub(r"\s*\((?!BJT|MOS|JFET)[^)]*\)$", "", found["tipo"])
    f.summary = back(found["resumen"])
    f.options = [(g, back(t), back(p)) for g, t, p in found["opciones"] if p]
    f.entry, f.exit = found["entrada"] or "", found["salida"] or ""
    f.nonlinear = any(x.kind in "DQMJ" for x in lines)
    f.storage = any(x.kind in "CL" for x in lines)
    f.signal = any(x.kind in "VI" and "ac" in x.tail.lower().split() for x in lines)
    f.notes = mega_notes(lines)
    if before is not None:
        f.notes.append("Un interruptor cambia en t = 0: las continuas son las de después; x(C) y x(L) parten del circuito de antes")
    if any(x.kind == "O" for x in lines):
        from academic_core.application.circuit_real_opamp import WILD, wild
        from academic_core.application.circuit_rig import RigError, rig
        try:
            if wild(rig(text)):
                f.notes.append(f"Los números son los del op-amp ideal, y no se verían en el laboratorio. {WILD} El transitorio de «Simular y medir» lo enseña.")
        except RigError:
            pass
    try:
        f.table = tabla_operacion(after)
    except Exception as exc:  # noqa: BLE001 — sin continua (un nodo al aire): el resto se puede pedir igual
        f.table_error = pretty(str(exc))
    try:
        f.methods = metodos_de(after)
    except Exception:  # noqa: BLE001 — sin lista de métodos se resuelve con el que elija el motor
        f.methods = []
    return f


_METHODS = {"MILLMAN": "Teorema de Millman", "SUPERPOSICION": "Superposición"}


def _capital(t: str) -> str:
    return t[:1].upper() + t[1:]


def _named(t: str, names: dict[str, str]) -> str:
    """Los códigos del motor (``SERIE_PARALELO``) por el nombre del método."""
    return re.sub(r"\b[A-Z_]{4,}\b", lambda m: names.get(m[0], m[0]), t)


def _steps(found: list, back) -> list[dict]:
    from academic_core.domain.circuits.circuits.resolutor import METODOS
    names = {k: v[0] for k, v in METODOS.items()} | _METHODS

    def words(t: str) -> str:
        return pretty(back(_named(t, names)))
    out = []
    for s in found:
        method = names.get(s.metodo, "" if s.metodo in ("—", "") else s.metodo)
        lines, checks = [], []
        for block in (s.antes, "" if s.fase == "CHOOSE_METHOD" else s.sustitucion, s.despues):
            for row in re.split(r"\n|; (?=[A-Zv_]+[(\w ]*=|\[\d+\] )", block):
                row = row.strip()
                if row.startswith(("✔", "✘")):
                    checks.append({"ok": row[0] == "✔", "text": words(row[1:].strip())})
                elif row and words(row) not in lines:
                    lines.append(words(row))
        rule = re.sub(r"\s*\(coste \d+\)", "", s.regla).rstrip(" :")
        rule = re.sub(r"^(\w+) fijo por (\w+)$", r"V(\1) la fija \2", words(rule))
        out.append({"phase": PHASES.get(s.fase, "Paso"), "tone": s.fase, "method": "" if method and method in rule else method,
                    "rule": _capital(rule), "lines": lines, "why": words(s.motivo),
                    "whyNot": [words(x) for x in re.split(r"; (?=[A-ZÁÉÍÓÚ_/]{3,}:)", s.motivo_no) if x.strip()], "checks": checks,
                    "assume": [re.sub(r"^✔ | \[\w+\]$", "", words(h.linea() if hasattr(h, "linea") else str(h))) for h in s.hipotesis],
                    "check": words(s.comprobacion)})
    return out


def _size(value) -> float | None:
    """El número de una respuesta; de un fasor, su módulo."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, complex):
        return abs(value)
    if hasattr(value, "re") and hasattr(value, "im"):
        return abs(complex(float(value.re), float(value.im)))
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _headline(ask: str, value, text: str) -> str:
    """La respuesta, con el valor exacto detrás si es una fracción sencilla."""
    exact = ""
    if isinstance(value, Fraction) and 1 < value.denominator <= 99 and Fraction(f"{float(value):.4g}") != value:
        exact = f" (= {value.numerator}/{value.denominator})"
    out = re.sub(r"\s+(\(|a )", r" \1", pretty(re.sub(r" \(= [^)]*\)", "", text)))
    return re.sub(r"(\S+ [a-zµ]?(?:V|A|W))\b", rf"\1{exact}", out, count=1) if exact and ask[:1].upper() == "V" else out


def _head(ask: str) -> str:
    return re.split(r"[(@]", ask.strip())[0].strip().upper()


def answer(text: str, ask: str, method: str = "", letters: bool = False) -> Answer:
    """Resuelve un pedido. Un fallo no se lanza: va en ``error``, para que las demás respuestas salgan."""
    from academic_core.domain.circuits.circuits.resolutor import resolver
    a, head = Answer(ask), _head(ask)
    try:
        after, before, names, lines, _extra = prepare(text)
        back = _names(names)
        forth = _names({v: k for k, v in names.items()})
        asked = forth(ask)
        options: dict = {}
        if head == "X" and before is not None:
            options["previo"] = before
        if method and head in ("V", "I", "P") and "@" not in ask:
            options["metodo"] = method
        if letters:
            if head not in ("V", "I", "H"):
                raise ValueError("con letras se pueden pedir V(n), I(R1) y H(in,out)")
            options["simbolos"] = {x.ref: x.ref for x in lines if x.kind in "RCLVI"}
        r = resolver(after, asked, **options)
    except Exception as exc:  # noqa: BLE001 — frontera: cada respuesta falla por su cuenta y lo dice
        a.error = pretty(str(exc)) or type(exc).__name__
        return a
    key = next(iter(r.respuestas))
    value = r.valores.get(key)
    a.text = _headline(ask, value, back(r.respuestas[key]))
    if head == "BODE":
        a.text = "Módulo y fase en la gráfica y en la tabla de los pasos"
    if head in _UNIT or head == "X":
        a.value = None if letters else _size(value)
        a.unit = _UNIT.get(head, "V" if ask.upper().replace(" ", "").startswith("X(C") else "A")
    a.steps = _steps(r.detalle, back)
    used = next((s for s in r.detalle if s.fase == "CHOOSE_METHOD"), None)
    a.method = next((s["method"] or s["rule"] for s in a.steps if s["tone"] == "CHOOSE_METHOD"), "")
    if used is not None:
        from academic_core.domain.circuits.circuits.resolutor import METODOS
        a.method = METODOS.get(used.metodo, (used.metodo,))[0]
    checks = [c for s in a.steps if s["tone"] == "VERIFY" for c in s["checks"]]
    a.checked = bool(checks) and all(c["ok"] for c in checks)
    a.notes = [pretty(back(n)) for n in r.avisos if _useful(n, ask, head)]
    a.theory = [(t, e) for t, e in r.teoria]
    a.curves = _curves(after, asked, head, value)
    return a


def _useful(note: str, ask: str, head: str) -> bool:
    if "convenio SPICE" in note or "ref libre SPICE" in note or "guardado en el netlist, no simulado" in note or "la M sola es mili" in note:
        return False                                    # el IC= sí se usa en x(C1): el aviso es de otro análisis
    if note.startswith("hay condensadores o bobinas"):
        return head in ("V", "I", "P", "THEVENIN", "NORTON") and "@" not in ask
    return True


def _curves(after: str, ask: str, head: str, value) -> list[dict]:
    """Las gráficas de una respuesta: ``{"kind": "bode"|"time", "x", "y", "unit", …}``."""
    args = [x.strip() for x in ask[ask.find("(") + 1:ask.rfind(")")].split(",")] if "(" in ask else []
    try:
        if head in ("H", "BODE", "FC") and len(args) >= 2:
            from academic_core.domain.circuits.circuits.resolutor import _circuito, _respuesta
            h = _respuesta(_circuito(after)[0], args[0], args[1])
            marks = [f for _side, f in value] if head == "FC" else []
            fs, mags = _span(h)
            z = [h(f) for f in fs]
            phase, before = [], 0.0
            for v in z:                                 # sin saltos de 360°
                p = math.degrees(math.atan2(v.imag, v.real)) if v else before
                p -= 360 * round((p - before) / 360)
                phase.append(p)
                before = p
            return [{"kind": "bode", "x": fs, "y": mags, "phase": phase, "marks": marks}]
        if head == "X" and hasattr(value, "tramos"):
            tau = [float(t.tau) for t in value.tramos if t.tau]
            slow = max(tau, default=0.0) or _slowest(value)
            end = 5 * slow if slow else 0.0
            if not end and (lone := _line_span(value)):       # una recta: sin exponencial que diga cuánto enseñar
                end = lone
            if end:
                from decimal import Decimal
                xs = [end * k / 240 for k in range(241)]
                return [{"kind": "time", "x": xs, "y": [float(value.evalua(Decimal(repr(x)))) for x in xs],
                         "unit": "V" if value.tipo == "C" else "A", "tau": tau[0] if tau else 0.0}]
    except Exception:  # noqa: BLE001 — la respuesta vale sin su gráfica
        return []
    return []


def _line_span(sol) -> float:
    """Para x₀ + k·t: lo que tarda en cambiar tanto como valía al principio (1 ms si parte de cero). 0 si no cambia."""
    from decimal import Decimal
    start, rate = float(sol.evalua(Decimal(0))), float(sol.evalua(Decimal(1)) - sol.evalua(Decimal(0)))
    return 0.0 if not rate else 2 * abs(start / rate) if start else 1e-3


def _slowest(sol) -> float:
    rates = []
    for t in [x for y in sol.tramos[-1].terminos for x in getattr(getattr(y, "resp", None), "terminos", [y])]:
        if hasattr(t, "modos_complejos"):
            rates += [abs(float(p[0])) or abs(float(p[1])) / 6 for _c, p, _m in t.modos_complejos() if any(map(float, p))]
        else:
            rates += [abs(float(p.re)) for p in t.polos if float(p.re)]
    return 1 / min(rates) if rates else 0.0


def _span(h) -> tuple[list[float], list[float]]:
    """La zona de frecuencias donde |H| cambia, con una década a cada lado, a 24 puntos por década."""
    def db(f: float) -> float:
        m = abs(h(f))
        return 20 * math.log10(m) if m > 1e-15 else -300.0
    grid = [10 ** (k / 2) for k in range(-2, 19)]
    rough = [db(f) for f in grid]
    top = max(rough)
    alive = [k for k, v in enumerate(rough) if v > top - 60]
    bends = [k for k in range(1, len(grid) - 1) if abs(rough[k + 1] - 2 * rough[k] + rough[k - 1]) > 0.4 and k in alive]
    lo, hi = (max(0, min(bends) - 3), min(len(grid) - 1, max(bends) + 3)) if bends else (4, 14)
    n = 12 * (hi - lo)
    fs = [grid[lo] * (grid[hi] / grid[lo]) ** (k / n) for k in range(n + 1)]
    return fs, [db(f) for f in fs]


# --------------------------------------------------------------------------- comprobar lo que da el estudiante

_PREFIX = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1.0, "k": 1e3, "K": 1e3,
           "M": 1e6, "G": 1e9}
_GIVEN = re.compile(r"^\s*([−+-]?\s*\d+(?:[.,]\d+)?(?:\s*(?:[eE]|[·x*×]\s*10\^?)\s*[−+-]?\d+)?|[−+-]?\s*\d+\s*/\s*\d+)\s*"
                    r"([fpnuµμmkKMG]?)\s*(V|A|W|Ω|ohmios?|ohms?|voltios?|amperios?|vatios?)?\s*$")


def parse_given(text: str, unit: str) -> float:
    m = _GIVEN.match(text)
    if m is None:
        raise ValueError("escribe un número con su unidad: 1,25 mA, −3 V, 0.5")
    raw = re.sub(r"\s*[·x*×]\s*10\^?\s*", "e", m[1].replace("−", "-").replace(",", ".")).replace(" ", "")
    number = float(Fraction(raw)) if "/" in raw else float(raw)
    word = (m[3] or "").lower()
    given = {"v": "V", "a": "A", "w": "W", "o": "Ω", "ω": "Ω"}.get(word[:1], "")
    if given and unit and given != unit:
        raise ValueError(f"eso está en {given} y lo que se pide va en {unit}")
    return number * _PREFIX[m[2]]


def check(right: float, given: str, unit: str) -> dict:
    """``{"ok", "text"}``: si coincide (1 %) y, si no, la pista del error más común. No enseña el valor."""
    mine = parse_given(given, unit)
    if right == 0:
        ok = abs(mine) < 1e-12
        return {"ok": ok, "text": "Correcto." if ok else "No coincide: repasa si por ahí puede circular corriente o hay caída."}
    ratio = mine / right
    near = lambda x: abs(ratio / x - 1) <= 0.01  # noqa: E731
    if near(1):
        return {"ok": True, "text": "Correcto."}
    if near(-1):
        return {"ok": False, "text": "El valor es bueno, pero con el signo al revés: revisa la polaridad o el sentido de referencia."}
    for k in (3, 6, 9, -3, -6, -9):
        if near(10.0 ** k) or near(-(10.0 ** k)):
            power = "10" + str(abs(k)).translate(str.maketrans("369", "³⁶⁹"))
            return {"ok": False, "text": f"Las cifras son buenas, pero es {power} veces {'mayor' if k > 0 else 'menor'} de lo que debería: "
                                         "repasa los prefijos (m, k, µ)."}
    for x, why in ((math.sqrt(2), "¿has mezclado valor eficaz y amplitud?"), (1 / math.sqrt(2), "¿has mezclado valor eficaz y amplitud?"),
                   (2, "¿un factor ½ de más o de menos?"), (0.5, "¿un factor ½ de más o de menos?")):
        if near(x) or near(-x):
            return {"ok": False, "text": f"Te sale {numero(abs(x))} veces lo que es: {why}"}
    return {"ok": False, "text": "No coincide. " + ("Te sale mayor de lo que es." if abs(ratio) > 1 else "Te sale menor de lo que es.")}


# --------------------------------------------------------------------------- comparar métodos y tolerancias

def compare(text: str, ask: str) -> list[dict]:
    """El mismo pedido por cada método que se puede aplicar, con lo que cuesta, y por qué no los demás."""
    from academic_core.domain.circuits.circuits.resolutor import METODOS
    names = {k: v[0] for k, v in METODOS.items()} | _METHODS
    out = []
    for code, name, ok, why in study(text).methods:
        row = {"code": code, "name": names.get(code, name), "usable": ok, "why": _capital(pretty(_named(why, names))), "text": "", "steps": 0, "value": None}
        if ok:
            a = answer(text, ask, method=code)
            row |= {"text": a.text or a.error, "steps": sum(s["tone"] in ("FORMULATE", "SOLVE") for s in a.steps), "value": a.value}
        out.append(row)
    return out


def _scaled(lines: list[Line], factors: dict[str, float]) -> list[Line]:
    from academic_core.domain.circuits.circuits.spice import _valor_spice
    out = []
    for x in lines:
        words = x.tail.split()
        if x.ref in factors and words:
            v = float(_valor_spice(words[0], {"R": "ohm", "C": "F", "L": "H"}[x.kind]).to_base()) * factors[x.ref]
            words[0] = repr(v)
        out.append(Line(x.ref, x.kind, x.nodes, " ".join(words), x.bulk))
    return out


CORNERS = 6                                                  # 2⁶ circuitos: unos segundos como mucho


def tolerances(text: str, ask: str, percent: float) -> dict:
    """Cuánto mueve la respuesta cada R, C y L, y el peor caso si todas se van a su extremo.

    La sensibilidad es la variación en % de la respuesta por cada 1 % del componente (diferencia central de
    ±1 %). Con hasta seis piezas el peor caso se busca en todas las combinaciones de extremos; con más, en las dos
    que dicen los signos. Además se recorre cada pieza sola por si la respuesta da la vuelta a mitad de camino
    (una resonancia): entonces los extremos no bastan y se dice."""
    if not 0 < percent < 100:
        raise ValueError("la tolerancia va de 0 a 100 %")
    _after, _before, _names_, lines, extra = prepare(text)

    def solve(factors: dict[str, float]) -> float:
        a = answer(write(_scaled(lines, factors), extra), ask)
        if a.value is None:
            raise ValueError(a.error or "esa respuesta no es un solo número: pide V, I, P, Av o Z")
        return a.value
    base = solve({})
    unit = answer(text, ask).unit
    parts = [x for x in lines if x.kind in "RCL" and x.tail]
    rows = []
    for x in parts:
        up, down = solve({x.ref: 1.01}), solve({x.ref: 0.99})
        rows.append({"ref": x.ref, "slope": (up - down) / (0.02 * base) if base else (up - down) / 0.02})
    t = percent / 100
    sign = {r["ref"]: (1 if r["slope"] > 0 else -1 if r["slope"] < 0 else 0) * (1 if base >= 0 else -1) for r in rows}
    corners = [dict(zip((x.ref for x in parts), c, strict=True)) for c in product((1 - t, 1 + t), repeat=len(parts))] if len(parts) <= CORNERS else \
        [{k: 1 + side * s * t for k, s in sign.items() if s} for side in (-1, 1)]
    ends = [solve(c) for c in corners]
    turns = []
    for x in parts:
        walk = [solve({x.ref: 1 + k * t}) for k in (-1, -0.5)] + [base] + [solve({x.ref: 1 + k * t}) for k in (0.5, 1)]
        steps, small = [b - a for a, b in zip(walk, walk[1:], strict=False)], 1e-9 * max(map(abs, walk))
        if min(steps) < -small and max(steps) > small:
            turns.append(x.ref)
        ends += walk
    how = f"Se han resuelto las {len(corners)} combinaciones de extremos" if len(parts) <= CORNERS else \
        "Con tantas piezas solo se resuelven las dos combinaciones que dicen los signos"
    how += f". Ojo: con {', '.join(turns)} la respuesta sube y luego baja (o al revés) dentro de la tolerancia, así que puede haber un caso peor a medio camino." \
        if turns else ", y con cada pieza sola la respuesta sube o baja siempre (mirada en cinco puntos)."
    rows.sort(key=lambda r: -abs(r["slope"]))
    top = max((abs(r["slope"]) for r in rows), default=0) or 1
    return {"how": how, "base": magnitud(base, unit), "low": magnitud(min(ends), unit), "high": magnitud(max(ends), unit),
            "spread": f"{numero(100 * (min(ends) / base - 1), 3)} % … +{numero(100 * (max(ends) / base - 1), 3)} %" if base else "",
            "rows": [{"ref": r["ref"], "text": f"{numero(r['slope'], 3)} %" if base else magnitud(r["slope"] / 100, unit),
                      "bar": abs(r["slope"]) / top} for r in rows]}


# --------------------------------------------------------------------------- «en este punto»

def here(facts: Facts, line: Line) -> list[str]:
    """Qué se puede calcular de una pieza."""
    a, b = line.nodes[0], line.nodes[-1] if line.kind in "QJM" else line.nodes[1]
    pair = f"V({a})" if is_ground(b) else f"V({a},{b})"
    out = [f"I({line.ref})", f"P({line.ref})"] if line.kind != "X" else []
    if line.kind not in "OX":
        out.insert(0, pair)
    if line.kind in "CL" and not facts.nonlinear:
        out.append(f"x({line.ref})")
    if facts.signal and line.kind not in ("XODQJM" if facts.nonlinear else "XO"):
        out.append(f"I({line.ref})@1kHz")
    return out


def here_net(facts: Facts, a: str, b: str = "", sources: int = 1) -> list[str]:
    """Qué se puede calcular de un nodo, o entre dos."""
    if not b:
        if is_ground(a):
            return []
        known = {p for _g, _t, p in facts.options}
        out = [f"V({a})"]
        out += [p for p in (f"Thevenin({a},0)", f"Norton({a},0)") if p in known]
        if sources > 1 and not facts.nonlinear:
            out.append(f"Superposicion(V({a}))")
        if facts.signal:
            out.append(f"V({a})@1kHz")
        if facts.nonlinear:
            out += ["Q"] + ([f"Zin({a},0)@1kHz"] if facts.signal else [])
        return out
    b_ = "0" if is_ground(b) else b
    out = [f"V({a},{b_})" if b_ != "0" else f"V({a})"]
    if not facts.nonlinear:
        out += [f"Thevenin({a},{b_})", f"Norton({a},{b_})"]
        if facts.signal:
            out.append(f"V({a},{b_})@1kHz" if b_ != "0" else f"V({a})@1kHz")
        if facts.storage and b_ != "0" and a == facts.entry:
            out.append(f"H({a},{b_})")
    return out


# --------------------------------------------------------------------------- desde el enunciado

def from_statement(statement: str, wiring: str) -> dict:
    """``{"text", "asks", "read"}``: la netlist y los pedidos que se entienden del enunciado."""
    from academic_core.application import circuit_told
    from academic_core.domain.circuits.circuits.resolutor import resolver_enunciado
    if not wiring.strip():                                       # sin conexiones: un circuito contado con palabras
        try:
            if told := circuit_told.read(statement):
                return told
        except circuit_told.NotTold as why:
            try:
                r = resolver_enunciado(statement, wiring)
            except Exception:  # noqa: BLE001 — lo que ha visto el lector de palabras explica más
                raise why from None
            readings, lines, asks = r.interpretacion
            return {"text": "\n".join(lines), "asks": list(dict.fromkeys(asks)), "read": [pretty(x) for x in dict.fromkeys(readings)]}
    r = resolver_enunciado(statement, wiring)
    readings, lines, asks = r.interpretacion
    return {"text": "\n".join(lines), "asks": list(dict.fromkeys(asks)), "read": [pretty(x) for x in dict.fromkeys(readings)]}


__all__ = ["GROUND", "PHASES", "Answer", "Facts", "answer", "check", "compare", "from_statement", "here", "here_net",
           "parse_given", "prepare", "pretty", "split", "study", "tolerances"]

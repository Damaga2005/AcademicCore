# SPDX-License-Identifier: MIT
"""Control, «Linealizar»: las ecuaciones de un sistema como se escriben en clase, su punto de trabajo y su modelo lineal.

Aquí se lee lo escrito y se cuenta lo que sale; los equilibrios, las derivadas y las curvas son de ``control_models.operating_point``."""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field, replace
from decimal import Decimal
from fractions import Fraction

from academic_core.application.circuit_rig import RigError
from academic_core.application.control_loop import Line
from academic_core.application.control_states import _kpi, _mat, _part, _poles_text, _poly, _ratio, _stability
from academic_core.application.math_graph import fmt, formula_tex
from academic_core.domain.circuits.control_models import operating_point as P
from academic_core.domain.circuits.control import state_study as T
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.symbolic import expr as X
from academic_core.errors import AcademicCoreError

EXAMPLES = (
    ("tank", "Depósito que se vacía", "S·h' = q − k·√h\nk = 2\nS = 5\ny = h", "h = 4", ""),
    ("pendulum", "Péndulo con rozamiento", "θ'' = −(g/L)·sen θ − b·θ' + u\nL = 1\nb = 0,5\ng = 9,81\ny = θ", "θ = π", ""),
    ("cart", "Carro con péndulo invertido", "(M + m)·x'' − m·L·θ''·cos θ + m·L·θ'^2·sen θ = F\nL·θ'' − x''·cos θ = g·sen θ\nM = 1\nm = 0,2\nL = 0,5\ng = 9,81\ny = θ", "F = 0", ""),
    ("tanks", "Dos depósitos en cascada", "A·h1' = q − k·√(h1 − h2)\nA·h2' = k·√(h1 − h2) − k·√h2\nk = s·√(2·g)\ns = 1\ng = 9,8\nA = 10\ny = h2", "q = 2", "0,5"),
    ("magnet", "Bola colgada de un imán", "m·z'' = m·g − C·i^2/z^2\nm = 0,05\nC = 0,0001\ng = 9,81\ny = z", "z = 0,02", "0,01"),
    ("oscillator", "Van der Pol, sin entrada", "x'' = μ·(1 − x^2)·x' − x\nμ = 0,5\ny = x", "", "0,1"),
)
FIELDS = {"text": "", "point": "", "jump": "", "pick": ""}
LONGEST = 1200
_GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "ε": "epsilon", "ζ": "zeta", "η": "eta", "θ": "theta", "κ": "kappa", "λ": "lambda", "μ": "mu", "µ": "mu", "ν": "nu",
          "ξ": "xi", "ρ": "rho", "σ": "sigma", "τ": "tau", "φ": "phi", "ϕ": "phi", "χ": "chi", "ψ": "psi", "ω": "omega", "Δ": "Delta", "Θ": "Theta", "Φ": "Phi", "Ω": "Omega"}
_BACK = {v: k for k, v in _GREEK.items() if k not in "µϕ"}
_SPOKEN = {"sen": "sin", "tg": "tan", "ln": "log", "raiz": "sqrt", "raíz": "sqrt", "arctg": "atan", "arctan": "atan", "arcsen": "asin", "arcsin": "asin", "arccos": "acos", "senh": "sinh", "tgh": "tanh"}
_SUP = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_NAME = re.compile(r"[A-Za-z_]\w*")
_RATE = re.compile(r"_([12])prime$")
_DEFINED = re.compile(r"\s*([A-Za-z_]\w*)\s*=\s*(.+)", re.S)
_OUT = ("y", "salida")
_G = Fraction("9.81")


@dataclass
class Study:
    """``rests``: los equilibrios que se pueden elegir; ``matrices``: A, B, C y D como se escriben en «Variables de estado»."""

    system: list[str] = field(default_factory=list)            # TeX
    rests: list[dict] = field(default_factory=list)
    pick: str = ""
    steps: list[dict] = field(default_factory=list)            # {title, lines (TeX), text}
    model: list[str] = field(default_factory=list)             # TeX
    kpi: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)      # out, states
    matrices: dict[str, str] = field(default_factory=dict)
    loop: str = ""                                             # G(s), como se escribe en «El lazo»
    jump: str = ""
    drive: str = ""
    known: str = ""                                            # lo que se puede escribir en el punto de trabajo
    error: str = ""


@dataclass
class _Read:
    s: P.Balances
    written: list[tuple[X.Expr, X.Expr]]                       # cada ecuación, como igualdad
    solved: list[X.Expr | None]                                # la derivada de cada estado, si está despejada
    borrowed: bool = False                                     # se ha puesto g = 9,81


def _plain(text: str) -> str:
    """Lo escrito a mano, en la gramática del motor: ``θ''`` → ``theta_2prime``, ``2h`` → ``2*h``, ``√h`` → ``sqrt(h)``."""
    raw = unicodedata.normalize("NFD", text).replace("\u0307", "'").replace("\u0308", "''")
    raw = unicodedata.normalize("NFC", raw).translate(_SUB)
    raw = re.sub(r"d\^?[2²]\s*([^\W\d]\w*)\s*/\s*dt\^?[2²]", r"\1''", raw)
    raw = re.sub(r"\bd([^\W\d]\w*)\s*/\s*dt\b", r"\1'", raw)
    raw = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹]+", lambda m: "^" + m[0].translate(_SUP), raw)
    raw = re.sub(r"[’′´]", "'", raw).replace("″", "''").replace('"', "''")
    for a, b in (("−", "-"), ("–", "-"), ("·", "*"), ("×", "*"), ("÷", "/"), ("[", "("), ("]", ")"), ("{", "("), ("}", ")"), ("π", " pi ")):
        raw = raw.replace(a, b)
    raw = re.sub(r"(\d),(\d)", r"\1.\2", raw)
    for a, b in _GREEK.items():
        raw = re.sub(f"{a}(?=[^\\W\\d_])", f"{b} ", raw).replace(a, f" {b}")
    raw = re.sub(r"([^\W\d]\w*'*)\s*\(\s*t\s*\)", lambda m: m[0] if m[1].lower() in (*X.FUNCTIONS, *_SPOKEN) else m[1], raw)     # h(t) es h
    raw = re.sub(r"\|([^|]+)\|", r"abs(\1)", raw)
    if "'''" in raw:
        raise RigError("Como mucho, segundas derivadas. Una tercera se escribe con un estado más")
    raw = re.sub(r"([A-Za-z_]\w*)\s*('{1,2})", lambda m: f"{m[1]}_{len(m[2])}prime ", raw)
    raw = re.sub(r"[A-Za-z_]+", lambda m: _SPOKEN.get(m[0].lower(), m[0]) if m[0].lower() in _SPOKEN else m[0], raw)
    fn = "|".join(X.FUNCTIONS)
    raw = re.sub(rf"\b({fn})\s*\^\s*(\d+)\s*(\([^()]*\)|[A-Za-z_]\w*)", lambda m: f"({m[1]}({m[3].strip('()')}))^{m[2]}", raw)
    raw = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)[eE]([+-]?\d{1,2})(?![\w.])", lambda m: f"({m[1]}*10^({m[2]}))", raw)
    raw = re.sub(r"(?<![\w.])(\d+(?:\.\d+)?)\s*(?=[A-Za-z_(√])", r"\1*", raw)      # 2h, 2(h+1)
    raw = re.sub(r"√\s*(\d+(?:\.\d+)?|[A-Za-z_]\w*)", r" sqrt(\1)", raw).replace("√", " sqrt")
    raw = re.sub(rf"\b({fn})\s+(?!\()(\d+(?:\.\d+)?\*)?([A-Za-z_]\w*)", lambda m: f"{m[1]}({m[2] or ''}{m[3]})", raw)
    raw = re.sub(rf"\b({fn})\s+\(", r"\1(", raw)
    raw = re.sub(r"\)\s*(?=[\w(])", ")*", raw)
    raw = re.sub(rf"\b(?!(?:{fn})\b)([A-Za-z_]\w*)\s*(?=\()", r"\1*", raw)       # k(h − 1): aquí no hay funciones del usuario
    return re.sub(r"\b([A-Za-z_]\w*)\s+(?=[A-Za-z_\d])", r"\1*", raw)


def shown(name: str) -> str:
    """El nombre como se escribió: ``theta_1prime`` → ``θ'``."""
    m = _RATE.search(name)
    base = name[:m.start()] if m else name
    head = re.match(r"[A-Za-z]+", base)
    base = _BACK[head[0]] + base[len(head[0]):] if head and head[0] in _BACK else base
    return base + "'" * int(m[1] if m else 0)


def _expr(text: str, line: str) -> X.Expr:
    try:
        return X.parse(text)
    except AcademicCoreError as exc:
        why = str(exc)
        if "EXPRESSION_LIMIT" in why:
            raise RigError(f"«{line}» es demasiado larga") from exc
        raise RigError(f"No se entiende «{line}»" + (": falta un paréntesis" if "missing )" in why else "")) from exc


def _letters(e: X.Expr) -> set[str]:
    if isinstance(e, X.Num):
        return set()
    if isinstance(e, X.Sym):
        return {e.name}
    if isinstance(e, (X.Neg, X.Fn)):
        return _letters(e.arg)
    return _letters(e.base) | _letters(e.exponent) if isinstance(e, X.Pow) else _letters(e.left) | _letters(e.right)


def _words(names, last: str = "y") -> str:
    names = [shown(n) for n in names]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" {last} " + names[-1]


def _read(text: str) -> _Read:  # noqa: C901 - una pasada por lo escrito
    if len(text) > LONGEST:
        raise RigError("Es demasiado largo")
    laws: list[tuple[str, X.Expr, X.Expr]] = []
    named: dict[str, tuple[str, X.Expr]] = {}
    for line in (part.strip() for part in re.split(r"[\n;]", text)):
        if not line:
            continue
        plain = _plain(line)
        if plain.count("=") != 1:
            raise RigError(f"«{line}» no es una ecuación: lleva un signo =")
        m = _DEFINED.fullmatch(plain)
        left, right = (_expr(side, line) for side in plain.split("="))
        if any(_RATE.search(n) for n in _letters(left)) or m is None or _RATE.search(m[1]):
            laws.append((line, left, right))
        elif m[1] in named:
            raise RigError(f"{shown(m[1])} está dada dos veces")
        elif m[1] in ("pi", "e", *X.FUNCTIONS):
            raise RigError(f"«{m[1]}» no puede ser el nombre de un dato")
        else:
            named[m[1]] = (line, right)
    # los estados, en el orden en que salen sus derivadas
    order: dict[str, int] = {}
    for line, a, b in laws:
        for n in re.findall(r"[A-Za-z_]\w*_[12]prime\b", _plain(line)):
            order[n[:-7]] = max(order.get(n[:-7], 0), int(n[-6]))
    if not order:
        raise RigError("Falta alguna derivada. Se escriben con una comilla: h' = q − k·√h, o con dos: θ'' = −9,81·sen θ")
    if len(laws) != len(order):
        raise RigError(f"Hay {len(laws)} {'ecuación' if len(laws) == 1 else 'ecuaciones'} y {len(order)} {'incógnita' if len(order) == 1 else 'incógnitas'} ({_words(order)}): tiene que haber las mismas")
    states = [n for x, k in order.items() for n in ([x] if k == 1 else [x, f"{x}_1prime"])]
    rates = [f"{x}_{k}prime" if k == 1 or i else f"{x}_speed" for x, k in order.items() for i in range(k)]
    if len(states) > P.MAX_STATES:
        raise RigError(f"Como mucho, {P.MAX_STATES} estados; aquí hay {len(states)}")
    # una definición que depende de los estados se sustituye; las demás son datos
    out = next((n for n in _OUT if n in named and n not in order and not any(n in _letters(a) | _letters(b) for _l, a, b in laws)), None)
    goal = named.pop(out)[1] if out else X.Sym(states[0])
    for n in named:
        if n in order:
            raise RigError(f"{shown(n)} ya tiene su ecuación: el valor del punto de trabajo va en su casilla")
    names = _in_order(named)
    everything = [e for _l, a, b in laws for e in (a, b)] + [goal] + [e for _l, e in named.values()]
    used = set().union(*map(_letters, everything))
    if "t" in used and "t" not in named:
        raise RigError("El sistema no puede depender de t: solo de los estados y de la entrada")
    unknown = sorted(used - set(states) - set(rates) - set(named) - {"pi", "e"} - {f"{x}_{k}prime" for x in order for k in (1, 2)})
    borrowed = "g" in unknown and len(unknown) > 1
    if borrowed:
        unknown.remove("g")
    if len(unknown) > 1:
        guess = next((n for n in ("u", "F", "q", "q_in", "V", "T", "i") if n in unknown), unknown[0])
        rest = [n for n in unknown if n != guess]
        glued = [n for n in rest if len(n) > 1 and "_" not in n and n.isalpha() and n not in _BACK]
        raise RigError(f"Falta el valor de {_words(rest)}. Solo puede quedar una letra sin valor: la entrada" + (f". Si «{glued[0]}» es un producto, sepáralo: {'·'.join(glued[0])}" if glued else ""))
    drive = unknown[0] if unknown else ""
    values = {"pi": math.pi, "e": math.e} | ({"g": float(_G)} if borrowed else {})
    moving: dict[str, X.Expr] = {}
    for n in names:
        line, e = named[n]
        for k, v in moving.items():
            e = X.substitute(e, k, v)
        if _letters(e) & {*states, *rates, drive}:
            moving[n] = e
            continue
        try:
            values[n] = P.compiled(e)(values)
        except (ValueError, ArithmeticError) as exc:
            raise RigError(f"«{line}» no da un número") from exc

    def full(e: X.Expr) -> X.Expr:
        for k, v in moving.items():
            e = X.substitute(e, k, v)
        return e
    laws = [(line, full(a), full(b)) for line, a, b in laws]
    speeds = [(X.Sym(rates[i]), X.Sym(states[i + 1])) for i, r in enumerate(rates) if r.endswith("_speed")]
    pairs, solved = _placed([(a, b) for _l, a, b in laws], rates)
    balances, written = [], []
    for i, r in enumerate(rates):
        if r.endswith("_speed"):
            a, b = speeds.pop(0)
            solved.insert(i, b)
        else:
            a, b = pairs.pop(0)
            written.append((a, b))
        if solved[i] is not None:
            a, b = X.Sym(r), solved[i]
        balances.append(X.Sub(a, b))
    return _Read(P.Balances(tuple(states), tuple(rates), drive, tuple(balances), full(goal), values), written, solved, borrowed)


def _placed(pairs: list, rates: list[str]) -> tuple[list, list]:
    """Las ecuaciones por el orden de los estados y, si en cada una solo está su derivada y a la izquierda, multiplicada por algo fijo, la derivada despejada."""
    mine = [r for r in rates if not r.endswith("_speed")]
    own = [[r for r in mine if r in _letters(a) | _letters(b)] for a, b in pairs]
    if not all(len(o) == 1 for o in own) or len({o[0] for o in own}) != len(mine):
        return list(pairs), [None] * len(pairs)
    pairs = [pairs[next(i for i, o in enumerate(own) if o[0] == r)] for r in mine]
    solved: list[X.Expr | None] = []
    for r, (a, b) in zip(mine, pairs, strict=True):
        times = [] if r in _letters(b) else _factors(a, r)
        out = b
        if times is None or any(_letters(f) & {*rates} for f in times):
            solved.append(None)
            continue
        for f in times:
            out = X.Div(out, f)
        solved.append(out)
    return pairs, solved


def _factors(e: X.Expr, r: str) -> list[X.Expr] | None:
    """``[m, L]`` en ``m·L·r``; ``None`` si no es un producto con ``r`` suelta."""
    if e == X.Sym(r):
        return []
    if isinstance(e, X.Mul):
        inside, other = (e.left, e.right) if r in _letters(e.left) else (e.right, e.left)
        more = None if r in _letters(other) else _factors(inside, r)
        return None if more is None else [*more, other]
    return None


def _in_order(named: dict) -> list[str]:
    """Los datos, de forma que cada uno vaya después de los que usa."""
    out: list[str] = []

    def visit(n: str, path: tuple = ()) -> None:
        if n in path:
            raise RigError(f"{_words(sorted(set(path)))} se {'definen unas con otras' if len(set(path)) > 1 else 'define con ella misma'}")
        if n not in out:
            for k in sorted(_letters(named[n][1]) & set(named)):
                visit(k, (*path, n))
            out.append(n)
    for n in named:
        visit(n)
    return out


def _tex(e: X.Expr) -> str:
    """En LaTeX, con las derivadas como puntos encima y los decimales como decimales."""
    hidden = {f"Z_9{i:02d}": n for i, n in enumerate(sorted(n for n in _letters(e) if _RATE.search(n)))}
    for k, n in hidden.items():
        e = X.substitute(e, n, X.Sym(k))
    numbers: dict[str, str] = {}
    out = formula_tex(X.text(_decimals(e, numbers)))
    for k, shape in ({k: _name_tex(n) for k, n in hidden.items()} | numbers).items():
        out = out.replace(f"Z_{{{k[2:]}}}", shape)
    return out.replace(r"\mathrm{i}", "i")                                 # aquí i es una corriente, no la unidad imaginaria


def _decimals(e: X.Expr, seen: dict[str, str]) -> X.Expr:
    """Cambia cada 9,81 por una letra: el motor lo guarda como 981/100 y así saldría."""
    if isinstance(e, X.Num):
        d = e.value.denominator
        while d % 2 == 0:
            d //= 2
        while d % 5 == 0:
            d //= 5
        if d != 1 or e.value.denominator in (1, 2):
            return e
        key = f"Z_8{len(seen):02d}"
        seen[key] = f"{float(abs(e.value)):.10g}".replace(".", "{,}")
        return X.Neg(X.Sym(key)) if e.value < 0 else X.Sym(key)
    if isinstance(e, X.Sym):
        return e
    if isinstance(e, X.Neg):
        return X.Neg(_decimals(e.arg, seen))
    if isinstance(e, X.Fn):
        return X.Fn(e.name, _decimals(e.arg, seen))
    if isinstance(e, X.Pow):
        return X.Pow(_decimals(e.base, seen), _decimals(e.exponent, seen))
    return type(e)(_decimals(e.left, seen), _decimals(e.right, seen))


def _name_tex(name: str) -> str:
    m = _RATE.search(name)
    times = 1 if name.endswith("_speed") else int(m[1]) if m else 0
    whole = formula_tex(name[:-6] if name.endswith("_speed") else name[:m.start()] if m else name)
    letter, _, below = whole.partition("_")                                  # el punto va sobre la letra, no sobre el subíndice
    return whole if not times else rf"\{'d' * times}ot{{{letter}}}" + (f"_{below}" if below else "")


def _grid(rows) -> str:
    return r"\begin{pmatrix}" + r" \\ ".join(" & ".join(_tex(c) for c in row) for row in rows) + r"\end{pmatrix}"


def _both(letters: str, numbers: str) -> str:
    """``con letras = con números``, o una sola vez si no hay letras."""
    return letters if letters == numbers else f"{letters} = {numbers}"


def _given(text: str, r: _Read) -> dict[str, float]:
    """``h = 4; q = 2`` → los valores que se fijan."""
    out: dict[str, float] = {}
    letters = {*r.s.states, *([r.s.drive] if r.s.drive else [])}
    for part in (p.strip() for p in re.split(r"[;\n]|,(?=\s)|\by\b", text)):
        if not part:
            continue
        m = _DEFINED.fullmatch(_plain(part))
        if m is None or m[1] not in letters:
            raise RigError(f"En el punto de trabajo va el valor de {_words(letters_in(r), "o")}: «{part}» no se entiende")
        try:
            v = P.compiled(_expr(m[2], part))(r.s.values)
        except KeyError as exc:
            raise RigError(f"«{part}»: falta el valor de {shown(str(exc.args[0]))}") from exc
        except (ValueError, ArithmeticError) as exc:
            raise RigError(f"«{part}» no da un número") from exc
        out[m[1]] = v
    return out


def letters_in(r: _Read) -> list[str]:
    return [*r.s.states, *([r.s.drive] if r.s.drive else [])]


def _say(r: _Read, at: P.Rest) -> str:
    turned = [f"{shown(n)} = {_angle(n, v)}" for n, v in zip(letters_in(r), (*at.states, at.drive)) if not (_RATE.search(n) and v == 0)]
    return "; ".join(turned)


def _angle(name: str, v: float) -> str:
    """π y sus múltiplos, si es un ángulo y lo es de verdad."""
    k = v / math.pi
    if name in ("theta", "phi", "alpha", "psi", "beta", "delta", "gamma") and k and abs(k - round(k)) < 1e-9:
        n = round(k)
        return ("−" if n < 0 else "") + ("" if abs(n) == 1 else str(abs(n))) + "π"
    return fmt(float(f"{v:.10g}"))


def study(texts: dict[str, str]) -> Study:
    out = Study()
    try:
        r = _read(texts.get("text", ""))
        _about(out, r)
        s, p = r.s, P.partials(r.s)
        at = _where(out, r, p, texts)
        if at is None:
            return out
        local = P.linear_at(s, at, p)                          # si no hay derivadas ahí, lo dice
        system = T.system(local.a, local.b, local.c, local.d)
        _derived(out, r, p, at, local)
        _judge(out, r, at, local, system)
        _curves(out, r, p, at, local, system, texts.get("jump", ""))
    except RigError as exc:
        return replace(Study(error=str(exc)), system=out.system, rests=out.rests, known=out.known, drive=out.drive)
    except ControlError as exc:
        text = re.sub(r"^[A-Z_]+: ", "", str(exc))
        return replace(Study(error=text[:1].upper() + text[1:] + "."), system=out.system, rests=out.rests, known=out.known, drive=out.drive)
    return out


def _about(out: Study, r: _Read) -> None:
    out.system = [f"{_tex(a)} = {_tex(b)}" for a, b in r.written] + [f"y = {_tex(r.s.output)}"]
    out.drive, out.known = shown(r.s.drive) if r.s.drive else "", _words(letters_in(r), "o")
    if r.borrowed:
        out.notes.append("No has dado g: se toma 9,81.")


def _where(out: Study, r: _Read, p: P.Partials, texts: dict[str, str]) -> P.Rest | None:
    given = _given(texts.get("point", ""), r)
    s = r.s
    if s.drive and not given:
        raise RigError(f"Falta el punto de trabajo: escribe cuánto vale {shown(s.drive)} o uno de los estados ({_words(s.states)})")
    found = P.rests(s, given, p)
    if not found:
        named = ", ".join(f"{shown(k)} = {fmt(v)}" for k, v in given.items())
        free = [x for x in s.states if x not in given and _RATE.search(x) is None]
        raise RigError(f"Con {named} no se encuentra ningún equilibrio: las derivadas no se hacen todas cero" + (f" para ningún valor de {_words(free)}" if free else "") if named
                       else "No se encuentra ningún equilibrio: las derivadas no se hacen todas cero")
    out.rests = [{"id": str(i), "text": _say(r, a)} for i, a in enumerate(found)]
    k = int(texts.get("pick") or 0) if str(texts.get("pick") or 0).isdigit() else 0
    k = k if k < len(found) else 0
    if not str(texts.get("pick") or ""):
        k = next((i for i, a in enumerate(found) if _smooth(s, a, p)), 0)
    out.pick, at = str(k), found[k]
    if at.loose:
        out.notes.append(f"{shown(at.loose)} puede valer cualquier cosa: hay infinitos equilibrios. Se toma este.")
    elif len(found) > 1:
        out.notes.append(f"Hay más de un equilibrio: se han encontrado {len(found)}" + (" y puede haber más" if len(found) == P.MOST_RESTS else "") + ". Cada uno tiene su modelo lineal.")
    return at


def _smooth(s: P.Balances, at: P.Rest, p: P.Partials) -> bool:
    try:
        P.linear_at(s, at, p)
    except ControlError:
        return False
    return True


def _derived(out: Study, r: _Read, p: P.Partials, at: P.Rest, local: P.Local) -> None:
    s, n = r.s, len(r.s.states)
    rest_tex = [f"0 = {_tex(X.Sub(b, a) if not isinstance(a, X.Sym) else b)}" for a, b in _still(r)]
    vector = r"\begin{pmatrix}" + r" \\ ".join(_name_tex(x) for x in s.states) + r"\end{pmatrix}"
    out.steps.append(_part("El equilibrio: todas las derivadas, cero", rest_tex, _say(r, at)))
    out.steps.append(_part("Los estados", [f"x = {vector}"] + ([f"u = {_tex(X.Sym(s.drive))}"] if s.drive not in ("", "u") else [])))
    flip = lambda m: tuple(tuple(_minus(c) for c in row) for row in m)        # noqa: E731 - el balance es ẋ − f
    if all(e is not None for e in r.solved):
        out.steps.append(_part("Las derivadas parciales", [r"A = \frac{\partial f}{\partial x} = " + _both(_grid(flip(p.x)), _mat(local.a))]
                               + ([r"B = \frac{\partial f}{\partial u} = " + _both(_grid(flip((c,) for c in p.u)), _mat(local.b))] if s.drive else []), "Las letras se cambian por su valor en el equilibrio."))
    else:
        zero = {x: X.ZERO for x in s.rates}

        def calm(m):
            """En el equilibrio las derivadas de los estados son cero."""
            return tuple(tuple(_with(c, zero) for c in row) for row in m)
        number = lambda m: _mat([[Fraction(f"{v:.12g}") for v in row] for row in m])      # noqa: E731
        out.steps.append(_part("Se deriva cada ecuación, sin despejar", [r"E\,\delta\dot{x} + F_x\,\delta x" + (r" + F_u\,\delta u" if s.drive else "") + " = 0", "E = " + _both(_grid(p.e), number(local.e)),
                                                                        "F_x = " + _both(_grid(calm(p.x)), number(local.x))] + ([f"F_u = {_grid((c,) for c in p.u)}"] if s.drive else []),
                               "Las derivadas aparecen mezcladas en varias ecuaciones; al derivar quedan como un sistema de ecuaciones lineales."))
        out.steps.append(_part("Se despeja", [r"A = -E^{-1}F_x = " + _mat(local.a)] + ([r"B = -E^{-1}F_u = " + _mat(local.b)] if s.drive else [])))
    out.steps.append(_part("La salida", [r"C = \frac{\partial y}{\partial x} = " + _both(_grid((p.c,)), _mat(local.c))] + ([f"D = {_mat(((local.d,),))}"] if local.d else [])))
    feed = f" {'+' if local.d > 0 else '-'} {_poly((abs(local.d),))}\\,\\delta u" if local.d else ""
    out.model = [rf"\delta\dot{{x}} = {_mat(local.a)}\,\delta x" + (rf" + {_mat(local.b)}\,\delta u" if s.drive else ""), rf"\delta y = {_mat(local.c)}\,\delta x{feed}"]
    out.checks.append({"text": "Las derivadas coinciden con unas diferencias numéricas", "ok": local.worst < 1e-6, "detail": ""})
    out.matrices = {"a": "; ".join(" ".join(_write(v) for v in row) for row in local.a), "b": "; ".join(_write(v[0]) for v in local.b), "c": " ".join(map(_write, local.c[0])), "d": _write(local.d)}
    assert n == len(local.a)


def _minus(e: X.Expr) -> X.Expr:
    from academic_core.domain.circuits.symbolic.normal import simplify
    return simplify(X.Neg(e), next(iter(sorted(_letters(e))), "x"))[0]


def _with(e: X.Expr, values: dict[str, X.Expr]) -> X.Expr:
    from academic_core.domain.circuits.symbolic.normal import simplify
    for k, v in values.items():
        e = X.substitute(e, k, v)
    return simplify(e, next(iter(sorted(_letters(e))), "x"))[0]


def _still(r: _Read) -> list[tuple[X.Expr, X.Expr]]:
    """Las ecuaciones en el equilibrio, con las derivadas ya a cero."""
    zero = {x: X.ZERO for x in (*r.s.rates, *(x for x in r.s.states if _RATE.search(x)))}
    out = []
    for i, (a, b) in enumerate(r.written):
        mine = [x for x in r.solved if x is not None]
        out.append((X.Sym("x"), _with(b, zero)) if len(mine) == len(r.solved) else (X.Sym("x"), _with(X.Sub(b, a), zero)))
    return out


def _write(v: Fraction) -> str:
    return f"{float(v):.12g}"


def _judge(out: Study, r: _Read, at: P.Rest, local: P.Local, system) -> None:
    verdict = _stability(system.poly, T)
    out.kpi.append(_kpi("El equilibrio es", {"en el límite": "dudoso"}.get(verdict, verdict), note="polos: " + _poles_text(system.poly)))
    if verdict == "en el límite":
        out.notes.append("Hay algún polo en el eje imaginario y ninguno a la derecha: el modelo lineal no dice si el equilibrio del sistema de verdad es estable. Deciden los términos que se han quitado.")
    out.steps.append(_part("Los polos", [rf"\det(sI - A) = {_poly(system.poly)}"], "s = " + _poles_text(system.poly)))
    if not r.s.drive:
        return
    if not any(system.transfer.num):
        out.notes.append(f"En ese punto {shown(r.s.drive)} no mueve la salida: la función de transferencia es 0.")
        return
    out.steps.append(_part("La función de transferencia", [r"\frac{\Delta Y}{\Delta U} = C\,(sI - A)^{-1}B" + (" + D" if local.d else "") + f" = {_ratio(system.minimal)}"]))
    num, den = system.minimal.num, system.minimal.den
    out.loop = f"({_plainly(num)})/({_plainly(den)})" if len(den) > 1 else ""
    if den[-1]:
        gain = float(num[-1] / den[-1])
        out.kpi.append(_kpi("Ganancia estática", fmt(gain), note=f"lo que cambia «y» por cada unidad de {shown(r.s.drive)}" + ("" if verdict == "estable" else ", si se quedara quieto")))


def _plainly(p) -> str:
    n = len(p) - 1
    terms = []
    for i, c in enumerate(p):
        size, power = f"{Decimal(_write(abs(c))):f}", "" if n == i else "s" if n - i == 1 else f"s^{n - i}"
        terms.append(power if power and size == "1" else size + ("·" if power else "") + power)
    out = ""
    for c, t in zip(p, terms, strict=True):
        if c:
            out += ("−" if c < 0 else "") + t if not out else (" − " if c < 0 else " + ") + t
    return out


def _curves(out: Study, r: _Read, p: P.Partials, at: P.Rest, local: P.Local, system, text: str) -> None:
    s, n = r.s, len(r.s.states)
    auto = not text.strip()
    if auto:
        size = abs(at.drive if s.drive else at.states[0]) / 10 or 0.1
        jump = float(f"{size:.1g}")
    else:
        try:
            jump = P.compiled(_expr(_plain(text), text))(s.values)
        except (KeyError, ValueError, ArithmeticError) as exc:
            raise RigError(f"El salto: «{text}» no es un número") from exc
        if not math.isfinite(jump) or not jump:
            raise RigError("El salto tiene que ser distinto de cero")
    out.jump = fmt(jump).replace("−", "-") if "·" not in fmt(jump) else f"{jump:g}"
    end = min(T.horizon(system.poly), Decimal("1e6"))
    size = Fraction(f"{jump:.12g}")
    if s.drive:
        model = T.move(local.a, tuple((v[0] * size,) for v in local.b), end)
        start, drive = at.states, at.drive + jump
    else:
        model = T.move(local.a, tuple((Fraction(0),) for _ in range(n)), end, (size, *[0] * (n - 1)))
        start, drive = (at.states[0] + jump, *at.states[1:]), 0.0
    env = s.values | dict.fromkeys(s.rates, 0.0) | dict(zip(s.states, at.states, strict=True)) | ({s.drive: at.drive} if s.drive else {})
    y0 = P.compiled(s.output)(env)
    feed = float(local.d) * jump if s.drive else 0.0
    line = [y0 + feed + sum(float(c) * float(x[i]) for c, x in zip(local.c[0], model.states, strict=True)) for i in range(len(model.times))]
    real = P.follow(s, start, drive, float(end), len(model.times) - 1, p)
    _plot(out, r, at, model, line, real, y0)
    if real.cut:
        out.notes.append(f"El sistema de verdad se sale a los {fmt(real.times[-1], 3)} s: " + ("no hay más solución desde ahí." if real.cut == "domain" else "crece sin parar."))
        return
    if len(real.output) < len(line) or _stability(system.poly, T) != "estable":
        if _stability(system.poly, T) == "inestable":
            out.notes.append("Es inestable: el modelo lineal solo sirve al principio, mientras no se ha separado del equilibrio.")
        return
    moved = real.output[-1] - y0
    top = max((abs(v - y0) for v in real.output), default=0.0)
    if s.drive and top:
        gap = abs(line[-1] - real.output[-1])
        out.kpi.append(_kpi("La salida acaba en", fmt(real.output[-1]), note=f"el lineal dice {fmt(line[-1])}: " + ("lo mismo" if gap <= 5e-4 * top else f"falla un {fmt(100 * gap / (abs(moved) or top), 2)} % de lo que se mueve")))
    elif top:
        out.kpi.append(_kpi("Lo más que se separan", fmt(max(abs(a - b) for a, b in zip(line, real.output))), note="el modelo lineal y el sistema"))


def _plot(out: Study, r: _Read, at: P.Rest, model, line: list[float], real: P.Path, y0: float) -> None:
    def dec(v: float) -> Decimal:
        return Decimal(f"{v:.10g}")
    t, tr = [dec(float(v)) for v in model.times], [dec(v) for v in real.times]
    # un inestable que se va muy lejos deja la otra curva plana: el lineal se corta donde triplica lo que se mueve el sistema
    top = 3 * max((abs(v - y0) for v in real.output), default=0.0) or max(abs(v - y0) for v in line) or 1.0
    until = next((i for i, v in enumerate(line) if abs(v - y0) > top), len(line))
    out.plots["out"] = [Line("El sistema", "real", tr, [dec(v) for v in real.output]), Line("Modelo lineal", "linear", t[:until], [dec(v) for v in line[:until]]), Line("Equilibrio", "rest", [t[0], t[-1]], [dec(y0)] * 2)]
    out.plots["states"] = [Line(shown(x), f"x{i}", tr, [dec(v) for v in real.states[i]]) for i, x in enumerate(r.s.states)]


__all__ = ["EXAMPLES", "FIELDS", "LONGEST", "Study", "shown", "study"]

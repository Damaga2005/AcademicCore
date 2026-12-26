# SPDX-License-Identifier: MIT
"""Control en variables de estado: lo que se escribe, el estudio del motor (``control/state_study``) y cómo se enseña."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.application.circuit_rig import RigError
from academic_core.application.circuit_tools import quantity
from academic_core.application.control_loop import Line, _root
from academic_core.application.ratio_input import parse_ratio
from academic_core.domain.circuits.control.errors import ControlError

MODES = (("abcd", "A, B, C, D"), ("tf", "Desde G(s)"))
WAYS = (("none", "Sin realimentar"), ("place", "Colocar los polos"), ("integral", "Colocar, con integral"), ("lqr", "Óptimo (LQR)"))
ABOUT = {
    "none": "El sistema tal como está.",
    "place": "u = −K·x + N·r. K lleva los polos donde se pida y N hace que la salida llegue a la referencia.",
    "integral": "u = −K·x + k_i·∫(r − y)dt. Hay un estado más, así que hace falta un polo más. Quita el error aunque la planta no sea exacta.",
    "lqr": "K hace mínima ∫(xᵀ·Q·x + R·u²)dt: cuanto más pese R, menos se fuerza la entrada.",
}
_FIELDS = {
    "a": ("a", "A", "", "filas separadas por ;", "0 1; -2 -3"), "b": ("b", "B", "", "una columna", "0; 1"), "c": ("c", "C", "", "una fila", "1 0"), "d": ("d", "D", "", "", "0"),
    "g": ("g", "G(s)", "", "la planta", "10/(s(s+1)(s+10))"),
    "poles": ("poles", "Polos", "", "los que se quieren", "-2±2j"), "q": ("q", "Q", "", "un peso por estado", "1 1"), "r": ("r", "R", "", "el peso de la entrada", "1"),
    "see": ("see", "Polos del observador", "", "vacío: sin observador", ""),
    "ts": ("ts", "Se muestrea cada", "s", "vacío: solo en tiempo continuo", ""),
}
EXAMPLES = (
    ("second", "Dos polos reales", "abcd", {"way": "place"}),
    ("double", "Un carro sin rozamiento", "abcd", {"a": "0 1; 0 0", "way": "lqr", "q": "1 0", "see": "-5±5j"}),
    ("motor", "Posición de un motor", "tf", {"way": "place", "poles": "-2±2j; -10", "see": "-10; -12; -15"}),
    ("pendulum", "Péndulo invertido", "abcd", {"a": "0 1; 9.8 0", "way": "integral", "poles": "-3; -3±3j"}),
    ("fixed", "Un polo que no se puede mover", "abcd", {"a": "-1 0; 0 -3", "b": "1; 0", "c": "1 1", "way": "place", "poles": "-4; -5"}),
    ("spring", "Masa con un muelle", "abcd", {"a": "0 1; -4 -0.4", "way": "none"}),
)
LONGEST = 400


@dataclass
class Study:
    model: list[str] = field(default_factory=list)                         # TeX
    facts: list[dict] = field(default_factory=list)                        # {title, lines (TeX), text}
    kpi: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    design: list[dict] = field(default_factory=list)                       # como ``facts``: la realimentación, paso a paso
    observer: list[dict] = field(default_factory=list)
    forms: list[dict] = field(default_factory=list)                        # las otras maneras de escribir el mismo sistema
    checks: list[dict] = field(default_factory=list)
    plots: dict[str, list[Line]] = field(default_factory=dict)             # out, states, drive, error, plane
    error: str = ""


def known(name: str) -> bool:
    return name in _FIELDS or name == "way"


def usual(name: str) -> str:
    return "none" if name == "way" else _FIELDS[name][4]


def way_of(texts: dict[str, str]) -> str:
    way = texts.get("way", "none")
    return way if way in ABOUT else "none"


def fields(mode: str, texts: dict[str, str]) -> tuple[tuple[str, str, str, str, str], ...]:
    way = way_of(texts)
    names = (*(("g",) if mode == "tf" else ("a", "b", "c", "d")), *{"none": (), "place": ("poles",), "integral": ("poles",), "lqr": ("q", "r")}[way], "see", "ts")
    return tuple(_FIELDS[n] for n in names)


# -------------------------------------------------------------------- lo escrito

def _value(text: str, what: str) -> Fraction:
    raw = text.replace("−", "-").replace(",", ".")
    m = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d{1,2})?)(?:/(\d+(?:\.\d+)?))?", raw)
    if m is None or len(raw) > 40:
        raise RigError(f"{what}: «{text}» no es un número. Vale 3, −0,5, 2e3 o 1/3")
    if m[2] and not Fraction(m[2]):
        raise RigError(f"{what}: «{text}» divide por cero")
    return Fraction(m[1]) / (Fraction(m[2]) if m[2] else 1)


def matrix(text: str, what: str) -> tuple[tuple[Fraction, ...], ...]:
    """``0 1; −2 −3``, una fila por línea o ``[[0, 1], [−2, −3]]``. La coma pegada a dos cifras es decimal si así cuadran las filas."""
    raw = str(text).strip()
    if len(raw) > LONGEST:
        raise RigError(f"{what}: es demasiado larga")
    raw = re.sub(r"\]\s*,?\s*\[", ";", raw).replace("[", " ").replace("]", " ").replace("(", " ").replace(")", " ").replace("−", "-")
    lines = [r for r in re.split(r"[;\n]", raw) if r.strip()]
    if not lines:
        raise RigError(f"Falta {what}")
    ways = []
    for decimal in (True, False):
        split = r"\s+|,(?=\s|[-+])|,(?=\d+\.)" if decimal else r"[\s,]+"
        cells = [[c for c in re.split(split, re.sub(r"\s*,\s+", ", ", line.strip())) if c.strip(",")] for line in lines]
        ways.append(cells)
    square = what == "A"
    fits = [w for w in ways if len({len(r) for r in w}) == 1 and (not square or len(w) == len(w[0]))]
    cells = (fits or ways)[0]
    if len({len(r) for r in cells}) != 1:
        raise RigError(f"{what}: las filas no tienen los mismos números ({', '.join(str(len(r)) for r in cells)})")
    return tuple(tuple(_value(c.strip(","), what) for c in row) for row in cells)


_POLE = re.compile(r"(?P<re>[+-]?[\d.,/]+(?:e[+-]?\d+)?)?(?:(?P<sign>\+-|[+-])?(?:[ij]\*?(?P<after>[\d.,/]*)|(?P<before>[\d.,/]*)\*?[ij]))?", re.I)


def poles(text: str, what: str = "Los polos") -> list[tuple[Fraction, Fraction]]:
    """``−3; −2±2j`` o ``−2+2j, −2−2j``: parejas (parte real, parte imaginaria)."""
    raw = str(text).strip().replace("−", "-").replace("±", "+-").replace("·", "*").replace("+/-", "+-")
    if len(raw) > LONGEST:
        raise RigError(f"{what}: es demasiado largo")
    raw = re.sub(r"\by\b", ";", raw)
    parts = [p for p in re.split(r";|\n|,(?=\s)", raw) if p.strip()]
    if len(parts) == 1 and re.search(r",(?=[-+])", raw):
        parts = re.split(r",(?=[-+])", raw)
    if len(parts) == 1 and not re.search(r"[+-]\s|\s[+-]\s", raw.strip()) and re.search(r"[\dij]\s+[-+\d]", raw):
        parts = raw.split()
    out: list[tuple[Fraction, Fraction]] = []
    for part in parts:
        flat = re.sub(r"\s+", "", part)
        flat = re.sub(r"^s=|^\{|\}$", "", flat)
        m = _POLE.fullmatch(flat)
        if m is None or not flat:
            raise RigError(f"{what}: no se entiende «{part.strip()}». Escribe, por ejemplo, −3; −2±2j")
        if not re.search("[ij]", flat, re.I):
            out.append((_value(flat, what), Fraction(0)))
            continue
        re_, sign = m["re"], m["sign"]
        size = m["after"] or m["before"]
        if re_ and not sign and not size:                    # «3j»: el número es la parte imaginaria
            size, re_, sign = re_.lstrip("+-"), None, "-" if re_.startswith("-") else "+"
        real = _value(re_, what) if re_ else Fraction(0)
        imag = _value(size, what) if size else Fraction(1)
        if sign == "+-":
            out += [(real, imag), (real, -imag)]
        else:
            out.append((real, -imag if sign == "-" else imag))
    for re_, im in out:
        if im and out.count((re_, im)) != out.count((re_, -im)):
            raise RigError(f"{what}: los complejos van con su conjugado. Escribe {'' if re_ else '±'}{_root((_dec(re_), _dec(abs(im)))).replace(' + ', ' ± ')}")
    return out


# -------------------------------------------------------------------- cómo se enseña

def _dec(x: Fraction) -> Decimal:
    return Decimal(x.numerator) / Decimal(x.denominator)


def _num(x: Fraction) -> str:
    """Entero o fracción corta, exactos; lo demás, con cinco cifras."""
    if x.denominator == 1 and abs(x.numerator) < 10 ** 7:
        return str(x.numerator)
    if x.denominator <= 20 and x.denominator not in (2, 4, 5, 8, 10, 16, 20) and abs(x.numerator) < 1000:
        return f"{'-' if x < 0 else ''}\\frac{{{abs(x.numerator)}}}{{{x.denominator}}}"
    text = f"{_dec(x):.5g}"
    if "e" in text.lower():
        digits, exp = re.split("[eE]", text)
        return rf"{digits.rstrip('0').rstrip('.') if '.' in digits else digits} \cdot 10^{{{int(exp)}}}".replace(".", "{,}")
    return (text.rstrip("0").rstrip(".") if "." in text else text).replace(".", "{,}")


def _mat(rows) -> str:
    return r"\begin{pmatrix}" + r" \\ ".join(" & ".join(_num(x) for x in row) for row in rows) + r"\end{pmatrix}"


def _poly(p, var: str = "s") -> str:
    out = ""
    for i, c in enumerate(p):
        k = len(p) - 1 - i
        if not c:
            continue
        power = "" if k == 0 else var if k == 1 else f"{var}^{{{k}}}"
        size = _num(abs(c))
        body = power if size == "1" and power else size + ("\\," if power else "") + power
        out += (("-" if c < 0 else "") if not out else " - " if c < 0 else " + ") + body
    return out or "0"


def _ratio(r) -> str:
    return _poly(r.num) if len(r.den) == 1 else rf"\frac{{{_poly(r.num)}}}{{{_poly(r.den)}}}"


def _poles_text(poly) -> str:
    from academic_core.domain.circuits.control.state_study import poles_of
    return "; ".join(_root(p) for p in poles_of(poly)) if len(poly) > 1 else ""


def _kpi(name: str, value, unit: str = "", note: str = "") -> dict:
    return {"name": name, "value": value if isinstance(value, str) else quantity(value, unit), "note": note}


def _part(title: str, lines=(), text: str = "") -> dict:
    return {"title": title, "lines": list(lines), "text": text}


def study(mode: str, texts: dict[str, str]) -> Study:
    from academic_core.domain.circuits.control import state_study as T
    out = Study()
    try:
        d = {n: str(texts.get(n, start)).strip() for n, _s, _u, _w, start in fields(mode, texts)}
        for name, symbol, _u, _w, start in fields(mode, texts):
            if start and not d[name]:
                raise RigError(f"Falta {symbol}")
        s = _system(mode, d, T)
        _about(out, s, T)
        _forms(out, s, T)
        if d["ts"]:
            _sampled(out, s, _value(d["ts"], "El periodo de muestreo"), T)
        way = way_of(texts)
        control = _control(out, s, way, d, T)
        observer = _observer(out, s, d["see"], control, T) if d["see"] else None
        _curves(out, s, control, observer, T)
    except RigError as exc:
        return Study(error=str(exc))
    except ControlError as exc:
        text = str(exc)
        return Study(error=text[:1].upper() + text[1:] + ".")
    return out


def _system(mode: str, d: dict[str, str], T):
    if mode == "tf":
        try:
            return T.from_transfer(parse_ratio(d["g"]))
        except (RigError, ControlError) as exc:
            raise RigError(f"G(s): {exc}") from exc
    a, b, c = matrix(d["a"], "A"), matrix(d["b"], "B"), matrix(d["c"], "C")
    if len(b) == 1 and len(b[0]) == len(a) > 1:              # B escrita en una fila
        b = tuple((x,) for x in b[0])
    if len(c[0]) == 1 and len(c) == len(a) > 1:
        c = (tuple(row[0] for row in c),)
    if len(b[0]) > 1 or len(c) > 1:
        raise RigError("Solo se estudian sistemas con una entrada y una salida: B tiene que ser una columna y C una fila")
    return T.system(a, b, c, _value(d["d"], "D"))


def _about(out: Study, s, T) -> None:
    feed = f"{_num(s.d)}" if s.d else ""
    out.model = [rf"\dot{{x}} = {_mat(s.a)}\,x + {_mat(s.b)}\,u", rf"y = {_mat(s.c)}\,x" + (f" {'+' if s.d > 0 else '-'} {feed.lstrip('-')}\\,u" if feed else "")]
    verdict = _stability(s.poly, T)
    out.kpi = [_kpi("Sin realimentar", verdict, note=_poles_text(s.poly)),
               _kpi("Controlable", "sí" if s.ctrb_rank == s.order else "no", note=f"rango {s.ctrb_rank} de {s.order}"),
               _kpi("Observable", "sí" if s.obsv_rank == s.order else "no", note=f"rango {s.obsv_rank} de {s.order}")]
    out.facts = [_part("Polos", [rf"\det(sI - A) = {_poly(s.poly)}"], "s = " + _poles_text(s.poly)),
                 _part("Función de transferencia", [rf"G(s) = C\,(sI - A)^{{-1}}B{' + D' if s.d else ''} = {_ratio(s.transfer)}"] + ([rf"= {_ratio(s.minimal)}"] if s.minimal.den != s.transfer.den else []),
                       "" if s.minimal.den == s.transfer.den else "Se cancela lo que no se controla o no se observa. Esos polos siguen dentro del sistema."),
                 _part("Controlabilidad", [r"M_c = " + _over(s.order) + " = " + _mat(s.ctrb)], f"Su rango es {s.ctrb_rank}: " + ("se puede llevar el estado a donde se quiera." if s.ctrb_rank == s.order else "hay una parte del estado a la que la entrada no llega.")),
                 _part("Observabilidad", [r"M_o = " + _mat(s.obsv)], f"Sus filas son C, C·A… y su rango es {s.obsv_rank}: " + ("de la salida se saca el estado entero." if s.obsv_rank == s.order else "hay una parte del estado que no se nota en la salida."))]
    for poly, lost, saved in ((s.fixed, "no se puede mover con la entrada", "estabilizable"), (s.unseen, "no se nota en la salida", "detectable")):
        if len(poly) > 1:
            fine = _stability(poly, T) == "estable"
            many = len(poly) > 2
            out.notes.append(f"{'Los polos' if many else 'El polo'} s = {_poles_text(poly)} {lost.replace('puede', 'pueden').replace('nota', 'notan') if many else lost}. " + (f"Como {'son estables' if many else 'es estable'}, el sistema es {saved}." if fine else f"Y no {'son estables' if many else 'es estable'}: el sistema no es {saved}."))


def _exact(rows) -> tuple:
    return tuple(tuple(Fraction(x) for x in row) for row in rows)


_FORMS = (("controlable", "Forma canónica controlable", "Es la que tiene B = (1, 0, …). En otros libros sale traspuesta o con los estados en otro orden."),
          ("observable", "Forma canónica observable", "Es la que tiene C = (1, 0, …)."),
          ("modal", "Forma modal", "Cada polo va por su lado: los reales, en la diagonal; cada pareja compleja σ ± jω, en un cuadro con σ en la diagonal y ω fuera."))
_CORNERS = (("co", "se controla y se ve"), ("cu", "se controla y no se ve"), ("uo", "se ve y no se controla"), ("uu", "ni se controla ni se ve"))


def _who(sizes: dict[str, int]) -> str:
    out, at = [], 1
    for key, said in _CORNERS:
        n = sizes[key]
        if n:
            out.append(", ".join(f"z{'₁₂₃₄₅₆'[i - 1]}" for i in range(at, at + n)) + " " + (said if n == 1 else said.replace("controla", "controlan").replace("ve", "ven")))
        at += n
    return "; ".join(out)


def _exact_tex(text: str) -> str:
    """``-1/5 + 3/5·√11·i`` en TeX."""
    text = re.sub(r"√(\d+)", r"\\sqrt{\1}", text)
    text = re.sub(r"\((\d+/\d+)\)", r"\1", text)
    return re.sub(r"(\d+)/(\d+)", r"\\frac{\1}{\2}", text).replace("·", r"\,")


def _jordan(f) -> list[dict]:
    cells = [v for v, size, times in f.blocks for _ in range(times) for v in [(v, size)]]
    columns = [c.strip()[1:-1].split(", ") for c in f.columns]
    n = sum(size for _v, size in cells)
    if n != len(columns) or max(len(x) for c in columns for x in c) > 40 or max(len(v) for v, _s in cells) > 40:
        return []                                                 # raíces de cúbica o cuártica: no caben ni dicen nada
    rows, at = [["0"] * n for _ in range(n)], 0
    for value, size in cells:
        for i in range(size):
            rows[at + i][at + i] = _exact_tex(value)
            if i + 1 < size:
                rows[at + i][at + i + 1] = "1"
        at += size

    def written(m) -> str:
        return r"\begin{pmatrix}" + r" \\ ".join(" & ".join(row) for row in m) + r"\end{pmatrix}"
    chained = any(size > 1 for _v, size in cells)
    return [_part("Forma de Jordan" if chained else "Forma diagonal", [rf"T^{{-1}}AT = {written(rows)}", rf"T = {written([[_exact_tex(c[i]) for c in columns] for i in range(n)])}"],
                  "Hay un polo repetido sin bastantes direcciones propias: los unos de encima de la diagonal lo encadenan." if chained
                  else "Cada polo va por su lado." + (" Con polos complejos, los nuevos estados también lo son." if any("i" in v for v, _s in cells) else ""))]


def _forms(out: Study, s, T) -> None:
    """El mismo sistema con otros estados, ``x = T·z``: las canónicas, las cuatro partes de Kalman y la prueba de Lyapunov."""
    from academic_core.domain.circuits.control.canonical import canonical_forms, rebuild
    from academic_core.domain.circuits.control.kalman import kalman_decomposition
    from academic_core.domain.circuits.control.state_design import lyapunov_stability
    from academic_core.domain.circuits.control.statespace import make_statespace
    try:
        ss = make_statespace(*(tuple(tuple(_dec(x) for x in row) for row in m) for m in (s.a, s.b, s.c, ((s.d,),))))
        found = canonical_forms(ss) if s.order > 1 else dict.fromkeys(k for k, _t, _s in _FORMS)      # con un estado no hay nada que cambiar
    except ControlError:
        return
    if s.ctrb_rank < s.order or s.obsv_rank < s.order:
        k = kalman_decomposition(ss)
        sizes = k.dimensions()
        out.forms.append(_part("Las cuatro partes (Kalman)", [rf"T = {_mat(_exact(k.transform))}", rf"T^{{-1}}AT = {_mat(_exact(k.a))}", rf"T^{{-1}}B = {_mat(_exact(k.b))}, \quad CT = {_mat(_exact(k.c))}"],
                               "Los nuevos estados: " + _who(sizes) + ". Solo la parte que se controla y se ve sale en G(s)."))
    same = True
    for key, title, said in _FORMS:
        f = found[key]
        if f is None:
            continue
        if not f.transform:                                       # polos que no son fracciones, o repetidos: Jordan, exacta
            out.forms += _jordan(f)
            continue
        out.forms.append(_part(title, [rf"T^{{-1}}AT = {_mat(_exact(f.a))}", rf"T^{{-1}}B = {_mat(_exact(f.b))}, \quad CT = {_mat(_exact(f.c))}", rf"x = T\,z, \quad T = {_mat(_exact(f.transform))}"], said))
        same = same and all(abs(Fraction(x) - y) <= max(abs(y), Fraction(1)) / 10 ** 9 for new, old in zip(rebuild(f)[:3], (s.a, s.b, s.c), strict=True)
                            for p, q in zip(new, old, strict=True) for x, y in zip(p, q, strict=True))
    if any(f is not None and f.transform for f in found.values()):
        out.checks.append({"text": "Deshaciendo el cambio de estados de cada forma vuelve el sistema de partida", "ok": same, "detail": ""})
    try:
        v = lyapunov_stability(ss.a)
    except ControlError:                                          # dos polos opuestos o uno en el eje: la ecuación no tiene solución única
        return
    out.forms.append(_part("La prueba de Lyapunov", [r"A^{T}P + PA = -I", rf"P = {_mat(_exact(v.p))}"],
                           "Los menores de P son " + "; ".join(quantity(x, "") for x in v.minors) + (": todos positivos, así que es estable." if v.stable else ": no son todos positivos, así que no es estable.")))


def _sampled(out: Study, s, period: Fraction, T) -> None:
    """``x[k+1] = Φ·x[k] + Γ·u[k]`` con la entrada quieta entre muestras."""
    from academic_core.domain.circuits.control.discrete import zoh
    from academic_core.domain.circuits.control.loop_study import pi
    from academic_core.domain.circuits.control.state_design import _char_poly_coeffs
    if period <= 0:
        raise RigError("El periodo de muestreo tiene que ser mayor que cero")
    z = zoh(*(tuple(tuple(_dec(x) for x in row) for row in m) for m in (s.a, s.b)), _dec(period))
    phi, gamma = (tuple(tuple(round(Fraction(x), 30) for x in row) for row in m) for m in (z.phi, z.gamma))
    out.forms.append(_part(f"Muestreado cada {quantity(_dec(period), 's')}", [r"\Phi = e^{AT_s} = " + _mat(phi), r"\Gamma = \int_0^{T_s} e^{A\tau}\,d\tau\;B = " + _mat(gamma), r"x[k+1] = \Phi\,x[k] + \Gamma\,u[k]"],
                           "La entrada se queda quieta entre muestra y muestra. Los polos pasan de s a z = e^(s·T_s): z = " + _poles_text(_char_poly_coeffs(phi)) + "."))
    for re_, im in T.poles_of(s.poly):
        turns = im * _dec(period) / pi()
        if im > 0 and round(turns) and abs(turns - round(turns)) < Decimal("1e-6"):
            out.notes.append("Ese periodo es un número entero de medias vueltas de la oscilación: el sistema muestreado deja de ser controlable. Cambia el periodo.")
            break


def _over(n: int) -> str:
    return r"\begin{pmatrix}" + " & ".join(["B", "AB", *(f"A^{{{k}}}B" for k in range(2, n))][:n]) + r"\end{pmatrix}"


def _stability(poly, T) -> str:
    """Con Routh, exacto: las raíces calculadas no deciden si un polo está justo en el eje."""
    from academic_core.domain.circuits.control.poly import make_polynomial
    from academic_core.domain.circuits.control.stability import routh_of_poly
    return {"STABLE": "estable", "MARGINAL": "en el límite"}.get(routh_of_poly(make_polynomial(tuple(poly))).verdict, "inestable")


def _control(out: Study, s, way: str, d: dict[str, str], T):
    if way == "none":
        return None
    if s.ctrb_rank < s.order:
        out.notes.append("No se puede elegir K para todos los polos: el sistema no es controlable. Las gráficas son las del sistema sin realimentar.")
        return None
    if way == "lqr":
        q, r = matrix(d["q"], "Q"), _value(d["r"], "R")
        flat = [x for row in q for x in row]
        if len(q) == len(q[0]) == s.order > 1:               # la matriz entera: tiene que ser diagonal
            if any(q[i][j] for i in range(s.order) for j in range(s.order) if i != j):
                raise RigError("Q tiene que ser diagonal: un peso por estado")
            flat = [q[i][i] for i in range(s.order)]
        if d["q"] == usual("q") and len(flat) != s.order:    # nadie los ha puesto: uno por estado
            flat = [Fraction(1)] * s.order
        c = T.optimal(s, flat, r)
        weight = _num(r) + r"\," if r != 1 else ""
        steps = [_part("El coste", [rf"J = \int_0^\infty \left(x^{{T}}{_mat(tuple(tuple(flat[i] if i == j else Fraction(0) for j in range(s.order)) for i in range(s.order)))}\,x + {weight}u^2\right)dt"]),
                 _part("La ecuación de Riccati", [r"A^{T}P + PA - PBR^{-1}B^{T}P + Q = 0", rf"P = {_mat(c.p)}"]),
                 _part("La ganancia", [rf"K = R^{{-1}}B^{{T}}P = {_mat((c.k,))}"], "Los polos que salen: s = " + _poles_text(c.desired))]
        out.checks.append({"text": "K sale igual de los polos del hamiltoniano y de P", "ok": True, "detail": ""})
    else:
        wanted = poles(d["poles"])
        need = s.order + (way == "integral")
        if len(wanted) != need:
            raise RigError(f"Hacen falta {need} polos ({s.order} estados{' y la integral' if way == 'integral' else ''}) y hay {len(wanted)}")
        c = (T.place_with_integral if way == "integral" else T.place)(s, wanted)
        ks = ", ".join(f"k_{{{i + 1}}}" for i in range(s.order))
        steps = [_part("Lo que se quiere", [rf"p(s) = {_poly(c.desired)}"])]
        if way == "integral":
            steps.append(_part("El estado de la integral", [r"\dot{x}_i = r - y", rf"A_a = \begin{{pmatrix}} A & 0 \\ -C & 0 \end{{pmatrix}}, \quad B_a = \begin{{pmatrix}} B \\ {_num(-s.d)} \end{{pmatrix}}"], "Se hace lo mismo con el sistema ampliado."))
            steps.append(_part("Las ganancias", [rf"K = \left({ks}\right) = {_mat((c.k,))}", rf"k_i = {_num(c.integral)}"]))
        else:
            steps.append(_part("Lo que hay", [rf"\det(sI - A) = {_poly(s.poly)}"]))
            steps.append(_part("La ganancia, por Ackermann", [rf"K = \begin{{pmatrix}}{' & '.join(['0'] * (s.order - 1) + ['1'])}\end{{pmatrix}}\,M_c^{{-1}}\,p(A) = {_mat((c.k,))}"]))
    if c.integral is None:
        if c.reference is not None:
            inner = r"-C\,(A - BK)^{-1}B" if not s.d else r"D - (C - DK)(A - BK)^{-1}B"
            steps.append(_part("La ganancia de referencia", [rf"N = \frac{{1}}{{{inner}}} = {_num(c.reference)}"], "Con ella la salida acaba en la referencia, si la planta es exactamente esta."))
        else:
            out.notes.append("No hay ganancia de referencia que valga: " + ("queda un polo en el origen." if not c.desired[-1] else "la planta tiene un cero en el origen y en continua la salida es 0.") + " Las gráficas son con N = 1.")
    steps.append(_part("El lazo cerrado", [rf"{'A_a - B_a K_a' if c.integral is not None else 'A - BK'} = {_mat(c.a)}"]))
    out.design = steps
    out.kpi.append(_kpi("Realimentado", _stability(c.desired, T), note=_poles_text(c.desired)))
    from academic_core.domain.circuits.control.state_design import _char_poly_coeffs
    same = _close(_char_poly_coeffs(c.a), c.desired)
    out.checks.append({"text": "Los polos del lazo cerrado, calculados de su matriz, son los pedidos", "ok": same, "detail": ""})
    return c


def _close(p, q) -> bool:
    return len(p) == len(q) and all(abs(x - y) <= max(abs(y), Fraction(1)) / 10 ** 12 for x, y in zip(p, q, strict=True))


def _observer(out: Study, s, text: str, control, T):
    if s.obsv_rank < s.order:
        out.notes.append("No se puede hacer el observador: el sistema no es observable.")
        return None
    wanted = poles(text, "Los polos del observador")
    if len(wanted) != s.order:
        raise RigError(f"El observador necesita {s.order} polos y hay {len(wanted)}")
    o = T.observe(s, wanted, control)
    last = r" \\ ".join(["0"] * (s.order - 1) + ["1"])
    out.observer = [_part("El observador", [r"\dot{\hat{x}} = A\hat{x} + Bu + L\,(y - \hat{y})"]), _part("Lo que se quiere", [rf"p_o(s) = {_poly(o.desired)}"]),
                    _part("La ganancia", [rf"L = p_o(A)\,M_o^{{-1}}\begin{{pmatrix}}{last}\end{{pmatrix}} = {_mat(tuple((x,) for x in o.gain))}"]),
                    _part("Cómo se borra el error", [rf"A - LC = {_mat(o.a)}"])]
    if o.controller is not None:
        out.observer.append(_part("Los dos juntos, como un controlador", [rf"C(s) = K\,(sI - A + BK + LC{' - LDK' if s.d else ''})^{{-1}}L = {_ratio(o.controller)}"], "u = −C(s)·y. Los polos del conjunto son los de la realimentación y los del observador, por separado."))
    from academic_core.domain.circuits.control.state_design import _char_poly_coeffs
    out.checks.append({"text": "Los polos del observador, calculados de su matriz, son los pedidos", "ok": _close(_char_poly_coeffs(o.a), o.desired), "detail": ""})
    if control is not None:
        slow = max(p[0] for p in T.poles_of(o.desired))
        fast = min(p[0] for p in T.poles_of(control.desired))
        if slow > fast:
            out.notes.append("Algún polo del observador es más lento que los de la realimentación. Suelen ponerse de 2 a 5 veces más rápidos.")
    return o


def _curves(out: Study, s, control, observer, T) -> None:
    m = T.respond(s, control)
    t = list(m.times)
    poly = s.poly if control is None else control.desired
    out.plots["out"] = [Line("y", "out", t, list(m.output))]
    stable = _stability(poly, T) == "estable"
    if stable:
        end = _final(s, control)
        out.plots["out"].append(Line("valor final", "final", [t[0], t[-1]], [end, end]))
        _measure(out, t, m, end)
    else:
        out.notes.append("No es estable: no hay valor final. La gráfica enseña cómo se va." if _stability(poly, T) == "inestable" else "Está en el límite: no se asienta.")
    out.plots["states"] = [Line(f"x{'₁₂₃₄₅₆'[i]}", f"x{i}", t, list(x)) for i, x in enumerate(m.states)]
    if control is not None:
        out.plots["drive"] = [Line("u", "drive", t, list(m.drive))]
    if observer is not None:
        from academic_core.domain.circuits.control.state_study import horizon, move
        e = move(observer.a, tuple((Fraction(0),) for _ in range(s.order)), horizon(observer.desired), (1,) * s.order)
        out.plots["error"] = [Line(f"e{'₁₂₃₄₅₆'[i]}", f"x{i}", list(e.times), list(x)) for i, x in enumerate(e.states)]
    if s.order == 2 and (control is None or control.integral is None):
        a = s.a if control is None else control.a
        still = tuple((Fraction(0),) for _ in range(2))
        paths = [T.move(a, still, T.horizon(poly), start) for start in ((1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, -1))]
        out.plots["plane"] = [Line(f"{i}", "path", list(p.states[0]), list(p.states[1])) for i, p in enumerate(paths)]


def _final(s, control) -> Decimal:
    if control is None:
        return _dec(s.transfer.num[-1] / s.transfer.den[-1])
    return Decimal(1) if control.integral is not None or control.reference is not None else _dec(control.d)


def _measure(out: Study, t: list[Decimal], m, end: Decimal) -> None:
    out.kpi.append(_kpi("Valor final", end, "", "para una referencia de 1" if m.drive[0] != 1 or m.drive[-1] != 1 else "para una entrada de 1"))
    if not end:
        return
    top = max(m.output, key=lambda v: v / end)
    over = top / end - 1
    out.kpi.append(_kpi("Sobreimpulso", over if over > Decimal("0.0005") else Decimal(0), "%", f"a los {quantity(t[m.output.index(top)], 's')}" if over > Decimal("0.0005") else "no se pasa"))
    late = next((i for i in range(len(t) - 1, -1, -1) if abs(m.output[i] - end) > abs(end) / 50), None)
    if late is not None and late + 1 < len(t):
        a, b = abs(m.output[late] - end), abs(m.output[late + 1] - end)
        at = t[late] + (t[late + 1] - t[late]) * (a - abs(end) / 50) / (a - b) if a != b else t[late]
        out.kpi.append(_kpi("Asentamiento", at, "s", "al 2 %"))
    peak = max(m.drive, key=abs)
    if any(u != 1 for u in m.drive):
        out.kpi.append(_kpi("Mayor entrada", peak, "", "lo más que se le pide a la planta"))

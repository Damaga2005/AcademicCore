# SPDX-License-Identifier: MIT
"""Dos variables: «recta de regresión de Y sobre X para x: 1, 2, 3 e y: 2, 4, 5», «correlación entre las notas de… 5, 6, 7 y las de… 4, 6, 6»,
«x̄ = 5, σx = 2, ȳ = 10, σy = 3, r = 0,8», «las rectas de regresión son y = 2x + 1 y x = 0,4y + 3», «ajusta una parábola a (0,1), (1,2), (2,5)».

Lo que se puede leer se va quitando del texto. Si queda algún número, no se propone nada: es que falta algo por entender.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess

_N = r"-?\d+(?:[.,]\d+)?"
_ABOUT = re.compile(r"\bregresion|\bcorrelacion|\bcovarianza|\bdeterminacion\b|\br\s?(?:²|\^\s?2)|\bajust|\brecta que mejor|\bminimos cuadrados|\bnube de puntos|\bdiagrama de dispersion")
_NOT_THIS = re.compile(r"\bvector aleatorio|\bdensidad|\bmatri[zc]|\bproceso|\bautocorrelacion|\bconjunta|\bdiscret|\bcos\b|\bsen\b|\bplano|\bfuncion a trozos|\bajusta la ecuacion|\bprecio|\bcorrelacion cruzada|\[[^\]]*\d\s+-?\d[^\]]*;")
#: el grupo atómico, (?>…), evita que «1,1,1,1…x» se pruebe de todas las maneras: cada coma puede separar o ser de un decimal
_RUN = rf"(?<![\w.,-]){_N}(?>(?:(?:\s*;\s*|,\s+(?:y\s+|e\s+)?|\s+y\s+|\s+|,){_N})+)(?!\w)"
_MODELS = (("parabola", r"\bparabol\w+|\bcuadratic\w+|\bsegundo grado|\bpolinomio de grado (?:2|dos)"), ("exponencial", r"\bexponencial\w*|(?:=\s*)?[ab]\s?[·*]?\s?e\s?\^\s?\(?[a-z]\s?[·*]?\s?x\)?"),
           ("potencial", r"\bpotencial\b|\bpotencia\b|(?:=\s*)?a\s?[·*]?\s?x\s?\^\s?\(?b\)?"), ("logaritmica", r"\blogaritmic\w+|(?:=\s*)?a\s?\+\s?b\s?[·*]?\s?ln\s?\(?x\)?"))


def _v(t: str) -> str:
    return t.replace(",", ".").replace(" ", "")


def _numbers(t: str) -> list[str]:
    """Con «;» o con «, », la coma pegada es la de los decimales: «5,1; 4,9», «5,1, 4,9», «5,1 4,9»."""
    t = re.sub(r",?\s+[ye]\s+", "; " if ";" in t else ", " if ", " in t else " ", t.strip(" .:,;"))
    parts = t.split(";") if ";" in t else re.split(r",\s+", t) if ", " in t else t.split() if " " in t else t.split(",")
    out = [_v(p) for p in parts if p.strip()]
    return out if len(out) > 1 and all(re.fullmatch(r"-?\d+(?:\.\d+)?", p) for p in out) else []


def _cut(t: str, m: re.Match) -> str:
    return t[:m.start()] + " " + t[m.end():]


def _asked(t: str) -> tuple[str, str]:
    """Lo que se pide y el texto sin «Y sobre X», para que esas letras no confundan luego."""
    yx, xy = r"\by (?:sobre|respecto (?:a|de)|en funcion de) x\b", r"\bx (?:sobre|respecto (?:a|de)|en funcion de) y\b"
    both = re.search(yx, t) and re.search(xy, t) or re.search(r"\b(?:dos|ambas) rectas\b|\brectas de regresion\b", t)
    what = "ambas" if both else "xy" if re.search(xy, t) else ""
    if not what and not re.search(r"\brecta|\bajust|\bestim|\bregresion", t):
        what = "r2" if re.search(r"\bdeterminacion\b|\br\s?(?:²|\^\s?2)", t) else "covarianza" if "covarianza" in t and "correlacion" not in t else "r" if "correlacion" in t else ""
    if not what and re.match(r"(?:calcula |halla |cual es |cuanto vale |di )?(?:el |la )?(?:r\s?(?:²|\^\s?2)|coeficiente de determinacion)", t):
        what = "r2"
    return what or "yx", re.sub(rf"{yx}|{xy}", " ", t)


def _estimate(t: str, names: dict[str, str]) -> tuple[dict, str]:
    """«para x = 6», «cuando y vale 10», «para un 7 en matemáticas»."""
    out: dict = {}
    for axis in "xy":
        if m := re.search(rf"\b(?:para|si|cuando|con|en|a)\s+(?:(?:un valor de|una?|el valor|que)\s+)?{axis}\s*(?:=|vale|valga|es|sea|igual a|de)\s*({_N})(?!\s*[,;]\s*{_N}|\s+{_N}|\d)", t):
            out[f"en_{axis}"] = _v(m[1])
            t = _cut(t, m)
    for axis, name in names.items():
        if name and f"en_{axis}" not in out and (m := re.search(rf"\b(?:un|una|con|de|sac\w+|tien\w+|mid\w+|pes\w+)\s+({_N})\s*(?:[a-z%€]+\s+)?(?:en|de)\s+(?:la |el |los |las )?{re.escape(name)}\b", t)):
            out[f"en_{axis}"] = _v(m[1])
            t = _cut(t, m)
    return out, t


def _line(t: str) -> tuple[Fraction, Fraction, Fraction] | None:
    """«2x − y + 1 = 0» → (2, −1, 1). None si no es una recta en x e y."""
    sides = t.replace(" ", "").replace("·", "").replace("*", "").split("=")
    if len(sides) != 2:
        return None
    total = {"x": Fraction(0), "y": Fraction(0), "": Fraction(0)}
    for sign, side in ((1, sides[0]), (-1, sides[1])):
        if not re.fullmatch(r"(?:[-+]?(?:\d+(?:[.,]\d+)?(?:/\d+)?)?[xy]?)+", side) or not side:
            return None
        for s, num, letter in re.findall(r"([-+]?)(\d+(?:[.,]\d+)?(?:/\d+)?)?([xy]?)", side):
            if num or letter:
                total[letter] += sign * (-1 if s == "-" else 1) * Fraction(_v(num) if num else "1")
    return (total["x"], total["y"], total[""]) if total["x"] and total["y"] else None


_COEF = r"(?:\d+(?:[.,]\d+)?(?:/\d+)?(?:\s?[·*]\s?)?)?"
_EQUATION = re.compile(rf"(?<![\w.,])[-+]?\s?(?:{_COEF}[xy]|\d+(?:[.,]\d+)?)(?:\s?[-+]\s?(?:{_COEF}[xy]|\d+(?:[.,]\d+)?(?:/\d+)?))*\s?=\s?[-+]?\s?(?:{_COEF}[xy]|\d+(?:[.,]\d+)?(?:/\d+)?)(?![\w])(?:\s?[-+]\s?(?:{_COEF}[xy](?![\w])|\d+(?:[.,]\d+)?(?:/\d+)?))*")


def _two_lines(t: str) -> tuple[dict, str] | None:
    """Las dos rectas de regresión dadas: hace falta saber cuál es cuál, o que solo encaje de una manera."""
    found = [(m, line) for m in _EQUATION.finditer(t) if (line := _line(m[0]))]
    if len(found) != 2:
        return None
    (m1, one), (m2, two) = found

    def pair(yx, xy) -> dict | None:
        b, d = -yx[0] / yx[1], -xy[1] / xy[0]
        return {"desde": "rectas", "yx": [str(-yx[2] / yx[1]), str(b)], "xy": [str(-xy[2] / xy[0]), str(d)]} if 0 <= b * d < 1 else None
    said = {k: re.search(p, t[:m1.start()]) for k, p in (("yx", r"\by (?:sobre|respecto (?:a|de)) x\b[^.;]*$"), ("xy", r"\bx (?:sobre|respecto (?:a|de)) y\b[^.;]*$"))}
    if bool(said["yx"]) != bool(said["xy"]):
        entry = pair(one, two) if said["yx"] else pair(two, one)
    else:
        ways = [e for e in (pair(one, two), pair(two, one)) if e]
        entry = ways[0] if len(ways) == 1 else None          # las dos juntas no pueden valer: una da r² y la otra 1/r²
    return (entry, _cut(_cut(t, m2), m1)) if entry else None


def _summary(t: str) -> tuple[dict, str]:
    """Medias, desviaciones y r, dichas con símbolos («x̄ = 5», «σx = 2») o con palabras («X tiene media 5 y desviación 2»)."""
    out: dict = {}
    eq, of = r"\s*(?:=|:|es|de|vale)?\s*", r"\s*(?:de |en |para )?(?:la |el )?(?:variable )?"
    dev = r"desviacion(?:es)?(?: tipica| estandar)?s?"
    for key, patterns in (("covarianza", (rf"\b(?:covarianza|σ\s?_?x\s?y|s\s?_?xy|cov(?:\(x, ?y\))?){eq}({_N})",)),
                          ("r", (rf"\b(?:coeficiente de )?correlacion(?: lineal)?(?: de pearson)?{eq}(?:r\s*=\s*)?({_N})", rf"(?<!\w)r\s*=\s*({_N})"))):
        for p in patterns:
            if key not in out and (m := re.search(p, t)):
                out[key] = _v(m[1])
                t = _cut(t, m)
    for axis in "xy":
        for key, patterns in ((f"varianza_{axis}", (rf"(?:σ|\bs)\s?_?{axis}\s?(?:²|\^\s?2){eq}({_N})", rf"(?:σ|\bs)\s?(?:²|\^\s?2)\s?_?{axis}{eq}({_N})", rf"\bvarianza{of}{axis}{eq}({_N})", rf"\bvar\({axis}\){eq}({_N})")),
                              (f"desviacion_{axis}", (rf"(?:σ|\bs|\bd)\s?_?\(?{axis}\)?\s*[=:]\s*({_N})", rf"\b{dev}{of}{axis}{eq}({_N})")),
                              (f"media_{axis}", (rf"\bmedia\s?_?{of}{axis}{eq}({_N})", rf"(?<!\w){axis}_?m(?:edia)?\s*=\s*({_N})", rf"(?<!\w){axis}\u0304{eq}({_N})", rf"(?<!\w){axis}barra{eq}({_N})"))):
            for p in patterns:
                if key not in out and (m := re.search(p, t)):
                    out[key] = _v(m[1])
                    t = _cut(t, m)
    for axis in "xy":                                        # «media 5 y desviación 2 en X», «X tiene media 5 y varianza 4»
        body = rf"media\s*(?:=|de|es)?\s*({_N})\s*(?:,|y|con|;)?\s*(?P<k>{dev}|varianza)\s*(?:=|de|es)?\s*({_N})"
        if f"media_{axis}" not in out and (m := re.search(rf"\b{body}\s*(?:en|para|de|la)\s+(?:la )?(?:variable )?{axis}\b", t) or re.search(rf"\b{axis}\b\s*(?:tiene|con|:|de)?\s*(?:una |de )?{body}", t)):
            out[f"media_{axis}"], out[f"{'varianza' if m['k'].startswith('var') else 'desviacion'}_{axis}"] = _v(m[1]), _v(m[3])
            t = _cut(t, m)
    return out, t


def _lists(t: str) -> tuple[dict, dict, str] | None:
    """Las dos listas (y la de frecuencias): las que llevan x o y delante, o por orden. Con ellas, cómo se llama cada variable."""
    # «1, 2, 3 y 2, 3, 5»: una sola tira con un «y» en medio que la parte en dos iguales
    if len(whole := list(re.finditer(_RUN, t))) == 1 and len(halves := re.split(r"\s+y\s+", whole[0][0])) == 2 and len(_numbers(halves[0])) == len(_numbers(halves[1])) > 1:
        return {"desde": "datos", "x": _numbers(halves[0]), "y": _numbers(halves[1])}, {}, _cut(t, whole[0])
    runs, rest = [], t
    for m in re.finditer(rf"{_RUN}", t):
        values = _numbers(m[0])
        if len(values) < 2:
            return None
        label = re.search(r"\b([xyfn])\s?_?i?\s*(?:[:=]|son)?\s*[\[({]?\s*$", t[:m.start()])
        runs.append((label[1] if label else "", values, m))
    if len(runs) not in (2, 3) or len({len(v) for _l, v, _m in runs}) != 1:
        return None
    for _l, _v2, m in reversed(runs):
        rest = _cut(rest, m)
    out: dict = {}
    names = {"x": "", "y": ""}
    free = [k for k in ("x", "y", "f") if k not in {("f" if label == "n" else label) for label, _values, _m in runs}]
    for label, values, m in runs:
        key = "f" if label == "n" else label or free.pop(0)
        if key in out:
            return None
        out[key] = values
        if not label and (said := re.search(r"([a-z]{4,})\s*(?:(?:en|\() ?(?:[a-z]{1,3}|metros|kilos|euros|horas|minutos|anos)(?:/[a-z]+)?\)?\s*)?(?:de \d+ \w+ )?(?:son|fueron|han sido|es|:|=|de)?\s*[\[({]?\s*$", t[:m.start()])) and key in names:
            names[key] = said[1]
    if len(runs) == 3 and "f" not in out or "x" not in out or "y" not in out:
        return None
    entry = {"desde": "datos", "x": out["x"], "y": out["y"]} | ({"frecuencias": out["f"]} if "f" in out else {})
    return entry, names, rest


def _points(t: str) -> tuple[dict, str] | None:
    found = list(re.finditer(rf"\(\s*({_N})\s*(;|,\s*|\s)\s*({_N})\s*\)", t))
    if len(found) < 2:
        return None
    rest = t
    for m in reversed(found):
        rest = _cut(rest, m)
    return {"desde": "datos", "x": [_v(m[1]) for m in found], "y": [_v(m[3]) for m in found]}, rest


def _pairs_as_written(t: str) -> str:
    """(1,5) son dos números, y (1,5.4) y (1; 5,4) también: se separan con «;»."""
    def split(m: re.Match) -> str:
        inside = m[1].strip()
        parts = inside.split(";") if ";" in inside else re.split(r",\s+", inside) if re.search(r",\s", inside) and len(re.split(r",\s+", inside)) == 2 else inside.split(",")
        return f"({parts[0].strip()};{parts[1].strip()})" if len(parts) == 2 else m[0]
    return re.sub(r"\(([-\d.,; ]+)\)", split, t)


def two_variables(text: str) -> list[Guess]:
    from academic_core.application.math_catalog import plain

    raw = text.replace("−", "-").replace("X̄", "x\u0304").replace("x̅", "x\u0304").replace("ȳ", "ybarra").replace("Ȳ", "ybarra").replace("x̄", "xbarra").replace("x\u0304", "xbarra")
    t = " ".join(plain(raw).split()).strip(" ¿?.")
    if len(t) > 900 or not re.search(r"\d", t) or _NOT_THIS.search(t):
        return []
    looks = _ABOUT.search(t) or re.search(r"\bx\s?[:=]\s?-?\d+(?:[.,]\d+)?\s?[,;]", t) and re.search(r"\by\s?[:=]\s?-?\d+(?:[.,]\d+)?\s?[,;]", t) and re.search(r"\bespera|\bestim|\bpredi", t)
    if not looks:
        return []
    if lines := _two_lines(t):
        entry, rest = lines
        more, rest = _summary(re.sub(r"\b[xy] sobre [xy]\b", " ", rest))
        if set(more) - {"varianza_x", "varianza_y"}:
            return []
        at, rest = _estimate(rest, {})
        return _one(entry | more | at, rest, "De las dos rectas de regresión, las medias y la correlación")
    whole = t
    pide, t = _asked(t)
    model = "recta"
    for name, pattern in _MODELS:
        if re.search(pattern, t):
            model = name
            t = re.sub(rf"(?:\by\s*=\s*)?(?:{pattern})", " ", t)
            break
    t = _pairs_as_written(t)
    entry: dict | None = None
    names: dict[str, str] = {}
    if points := _points(t):
        entry, rest = points
        at, rest = _estimate(rest, {})
    else:
        at, rest = _estimate(t, {})
        if lists := _lists(rest):
            entry, names, rest = lists
            if names.get("x") and names.get("y"):                    # «la recta del peso sobre la altura»
                over = r"\b{}\w*\s+(?:sobre|en funcion de|respecto (?:a|de)|frente a|a partir de)\s*(?:l|la|el|las|los)?\s*{}"
                if re.search(over.format(names["x"], names["y"]), whole):
                    pide = "xy"
                elif re.search(r"\b(?:recta|regresion)(?: de regresion)? (?:del?|de (?:la|los|las)) (?![xy]\b)[a-z]{3,}\w* (?:sobre|en funcion de|frente a) (?![xy]\b)[a-z]", whole) and not re.search(over.format(names["y"], names["x"]), whole):
                    return []                                    # se dice cuál sobre cuál, y no se reconoce: no se elige una
            again, rest = _estimate(rest, names)
            at |= again
        else:
            entry, rest = _summary(rest)
            if not {"media_x", "media_y"} <= set(entry) or not {"r", "covarianza"} & set(entry) or model != "recta":
                return []
            entry = {"desde": "resumen"} | entry
    n = len(entry.get("x", ()))
    if n:                                                    # «de 5 alumnos», «los 8 puntos»
        rest = re.sub(rf"\b{n}\s+(?:[a-z]+)\b", " ", rest, count=1)
    entry |= at | ({"pide": pide} if pide != "yx" else {}) | ({"modelo": model} if model != "recta" else {})
    why = {"recta": {"r": "Cómo de juntas van dos variables: su correlación", "r2": "Qué parte de los cambios de y explica la recta: r²", "covarianza": "Cómo van juntas dos variables: su covarianza", "ambas": "Las dos rectas de regresión", "xy": "La recta de regresión de X sobre Y"}.get(pide, "La recta de regresión de Y sobre X"),
           "parabola": "La parábola que mejor se ajusta", "exponencial": "La curva y = a·e^(bx) que se ajusta, con logaritmos", "potencial": "La curva y = a·x^b que se ajusta, con logaritmos", "logaritmica": "La curva y = a + b·ln x que se ajusta"}[model]
    if names.get("x") and names.get("y") and names["x"] != names["y"]:
        why += f"; x es {names['x']} e y es {names['y']}"
    return _one(entry, rest, why)


def _one(entry: dict, rest: str, why: str) -> list[Guess]:
    return [] if re.search(r"\d", re.sub(r"\br\s?\^\s?2\b", " ", rest)) else [Guess("regresion", entry, why)]


__all__ = ["two_variables"]

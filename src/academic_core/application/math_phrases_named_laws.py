# SPDX-License-Identifier: MIT
"""Una ley de probabilidad dicha por su nombre, con sus datos y lo que se pide, en cualquier orden.

«t de Student con 8 grados de libertad, P(T > 2,1)», «exponencial de media 5, P(X > 7)», «k tal que P(Z < k) = 0,9», «cuantil 0,975 de una χ² con 12 g.l.»…

Se quita del texto la ley, el suceso y cada dato con su nombre. Si después queda algún número o alguna palabra que no sea de relleno, no se propone nada.
"""

from __future__ import annotations

import re
import unicodedata
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess

_N = r"[-+−]?\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?(?:\s*%)?"
_GL = r"(?i:grados? de libertad|g\. ?l\.?|gl|ν|nu)"

#: nombre para decirlo, cómo se escribe, y sus parámetros: (clave, palabras que lo nombran), en el orden en que se dan sin nombre
LAWS: tuple[tuple[str, str, str, tuple[tuple[str, str], ...]], ...] = (
    ("binomial_negativa", "binomial negativa", r"(?i:binomial negativa|(?:ley |distribucion )?de pascal|pascal)", (("r", r"r|(?i:exitos)"), ("p", r"p|(?i:probabilidad(?: de exito)?)"))),
    ("binomial", "binomial", r"(?i:binomial)", (("n", r"n|(?i:ensayos|pruebas|intentos)"), ("p", r"p|(?i:probabilidad(?: de exito)?)"))),
    ("poisson", "de Poisson", r"(?i:poisson)", (("lambda", r"(?i:lambda|λ|media|tasa|parametro)"),)),
    ("hipergeometrica", "hipergeométrica", r"(?i:hipergeometrica)", (("N", r"N|(?i:poblacion(?: de)?)"), ("K", r"K|(?i:exitos en la poblacion)"), ("n", r"n|(?i:muestra(?: de)?)"))),
    ("geometrica", "geométrica", r"(?i:geometrica)", (("p", r"p|(?i:probabilidad(?: de exito)?|parametro)"),)),
    ("uniforme_discreta", "uniforme discreta", r"(?i:uniforme discreta)", (("a", "a"), ("b", "b"))),
    ("uniforme", "uniforme", r"(?i:uniforme(?: continua)?)", (("a", "a"), ("b", "b"))),
    ("exponencial", "exponencial", r"(?i:exponencial)", (("lambda", r"(?i:lambda|λ|tasa|parametro)"),)),
    ("chi2", "χ² (ji cuadrado)", r"(?i:(?:chi|ji)[- ]?(?:cuadrado|cuadrada|2|²)|χ\s?(?:\^\s?2|²|2)|χ)", (("gl", _GL + r"|k|n"),)),
    ("f", "F de Snedecor", r"(?:(?i:f de (?:fisher(?:[- ]snedecor)?|snedecor)|fisher(?:[- ]snedecor)?|snedecor)|F)(?![\w'′])", (("d1", r"d_?1|m"), ("d2", r"d_?2|n"))),
    ("t", "t de Student", r"(?:(?i:t[- ]?(?:de )?student|student)|t|T)(?![\w'′])", (("gl", _GL + r"|n"),)),
    ("gamma", "gamma", r"(?i:gamma|erlang)", (("k", r"(?i:forma|alfa|α)|k"), ("lambda", r"(?i:tasa|lambda|λ|beta|β)"))),
    ("beta", "beta", r"(?i:beta)", (("a", r"a|(?i:alfa|α)"), ("b", r"b|(?i:β)"))),
    ("weibull", "de Weibull", r"(?i:weibull)", (("k", r"(?i:forma)|k"), ("lambda", r"(?i:escala|lambda|λ)"))),
    ("rayleigh", "de Rayleigh", r"(?i:rayleigh)", (("sigma", r"(?i:sigma|σ|parametro|escala)"),)),
    ("lognormal", "lognormal", r"(?i:log[- ]?normal|logaritmico[- ]normal|logaritmo(?: neperiano| natural)? de x (?:es|sigue|tiene|se distribuye(?: como| segun)?) (?:una )?(?:ley |distribucion )?normal|ln\s?\(?x\)? (?:es|sigue|tiene) (?:una )?(?:ley |distribucion )?normal)", (("mu", r"(?i:mu|μ)"), ("sigma", r"(?i:sigma|σ)"))),
    ("pareto", "de Pareto", r"(?i:pareto)", (("alfa", r"(?i:alfa|alpha|α|a|forma|indice)"), ("xm", r"(?i:x_?m(?:in)?|xₘ|minimo|valor minimo|escala|k)"))),
    ("triangular", "triangular", r"(?i:triangular)", (("a", r"a|(?i:minimo)"), ("c", r"c|(?i:moda|mas probable|valor mas probable)"), ("b", r"b|(?i:maximo)"))),
    ("normal", "normal", r"(?i:normal|gaussiana)", (("mu", r"(?i:media|mu|μ)"), ("sigma", r"(?i:desviacion(?: tipica| estandar)?|sigma|σ)"))),
)

#: otra manera de dar el mismo dato
_OTHER = {"exponencial": {"lambda": ("media", r"(?i:media|esperanza)")}, "gamma": {"lambda": ("escala", r"(?i:escala|theta|θ)")}, "lognormal": {"sigma": ("sigma2", r"(?i:(?:σ|sigma)\s?(?:\^\s?2|²))")}, "normal": {"sigma": ("varianza", r"(?i:varianza|σ\s?(?:\^\s?2|²)|sigma\s?(?:\^\s?2|²))")}}

_FILLER = {"x", "y", "z", "t", "f", "e", "que", "sigue", "una", "un", "distribucion", "ley", "variable", "aleatoria", "va", "de", "del", "la", "el", "lo", "con", "tiene", "calcula", "calcular", "halla", "hallar", "encuentra", "determina", "obten", "di", "cual",
           "es", "sea", "si", "para", "en", "cuanto", "vale", "valor", "parametro", "parametros", "probabilidad", "tal", "queda", "entre", "a", "se", "sabe", "distribuye", "como", "segun", "siendo", "cuando", "k", "c", "por", "su", "dada", "donde", "~", "∼", "estandar",
           "tipificada", "suponiendo", "discreta", "continua", "modelo", "utilizando", "usando", "tabla", "tablas", "las", "sus"}


def _bare(text: str) -> str:
    """Sin tildes, pero con sus mayúsculas: en la hipergeométrica N y n no son lo mismo."""
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c)).replace("−", "-").replace("≤", "<=").replace("≥", ">=").replace("∣", "|")


def _value(t: str) -> str:
    t = re.sub(r"\s", "", t).replace(",", ".").lstrip("+")
    return f"{float(Fraction(t[:-1]) / 100):.12g}" if t.endswith("%") else t


def _event(t: str) -> tuple[dict, str] | None:
    """El suceso (o lo que se busca) y el texto sin él. None si hay más de uno o no se entiende."""
    found = re.findall(r"(?:\b[Pp]|\b[Pp]rob)\s*\(([^()]*[<>=][^()]*)\)", t)
    if len(found) > 1:
        return None
    if not found:
        return {}, t
    m = re.search(rf"\b[Pp](?:rob)?\s*\(([^()]*[<>=][^()]*)\)(?:\s*=\s*({_N}))?", t)
    if m is None:
        return None
    inside, level, rest = re.sub(r"(?<=\d),(?=\d)", ".", re.sub(r"\s", "", m[1])), m[2], t[:m.start()] + " " + t[m.end():]
    letters = re.findall(r"[A-Za-zχ²]+", inside)
    names = {c for c in letters if c in ("X", "Y", "Z", "T", "F", "x", "y", "z", "t", "χ²", "χ", "W", "V")}
    unknown = {c for c in letters if c not in names}
    if len(names) == 2 and level is not None and {"z", "x", "t"} & names and {"Z", "X", "T"} & names:      # P(Z < z) = 0,9
        unknown |= (small := {c for c in names if c.islower()})
        names -= small
    if len(names) != 1 or len(unknown) > 1:
        return None
    inside = re.sub(rf"(?<![A-Za-z]){re.escape(next(iter(names)))}(?![A-Za-z])", "X", inside)
    if level is not None:
        if len(unknown) != 1:
            return None
        k = next(iter(unknown))
        return {"busca": f"P({inside})={_value(level)}", "letra": k, "_var": next(iter(names))}, re.sub(rf"\b{k}\b", " ", rest)
    return ({"suceso": f"P({inside})", "_var": next(iter(names))}, rest) if not unknown else None


def _quantile(t: str) -> tuple[dict, str]:
    for pattern, upper in ((rf"(?i:percentil|cuantil)\s*(?:del?|al|=)?\s*({_N})", False), (rf"(?i:deja|dejan)\s+(?i:a (?:su |la )?izquierda|por debajo)\s*(?i:un area (?:de|del)|una probabilidad (?:de|del)|el|un)?\s*({_N})", False),
                           (rf"(?i:deja|dejan)\s+(?i:a (?:su |la )?derecha|por encima)\s*(?i:un area (?:de|del)|una probabilidad (?:de|del)|el|un)?\s*({_N})", True)):
        if m := re.search(pattern, t):
            said = _value(m[1])
            p = Fraction(said) / (100 if "ercentil" in m[0] and "%" not in m[1] else 1)
            if not 0 < p < 1:
                return {}, t
            return {"cuantil": f"{float(1 - p if upper else p):.12g}"}, t[:m.start()] + " " + t[m.end():]
    return {}, t


_ONE = re.compile(rf"\b[Pp](?:rob)?\s*\([^()]*[<>=][^()]*\)(?:\s*=\s*{_N})?")


def named_law(text: str) -> list[Guess]:
    """Con varios sucesos («P(X = 4) y P(X > 2)»), uno por apartado; si alguno no se entiende, ninguno."""
    t = _bare(text).strip(" ¿?.")
    events = list(_ONE.finditer(t))
    if len(events) < 2:
        return _one_law(t)
    out = []
    for i, this in enumerate(events[:8]):
        rest = t
        for other in reversed(events):
            if other is not this:
                rest = rest[:other.start()] + " " + rest[other.end():]
        if not (read := _one_law(rest)):
            return []
        out.append(Guess(read[0].op, read[0].entry, f"Apartado {'abcdefgh'[i]}: {read[0].why[:1].lower()}{read[0].why[1:]}"))
    return out if len(events) <= 8 else []


def _of_x_or_of_its_log(rest: str, inside: bool) -> str:
    """En la lognormal, «media 2» puede ser la de X o la de su logaritmo: si se dice que es la del logaritmo, es μ; si no, es la de X."""
    log = r"(?i:\s*(?:del? |en )(?:su |el )?(?:logaritmo|ln|log)(?: (?:de )?x)?)"
    for words, name in ((r"(?i:media|esperanza)", "mu"), (r"(?i:desviacion(?: tipica| estandar)?)", "sigma"), (r"(?i:varianza)", "sigma²")):
        rest = re.sub(rf"\b{words}{log if not inside else ''}(?=\s|=|:)", name, rest)
    return rest


def _one_law(t: str) -> list[Guess]:
    if (read := _event(t)) is None:
        return []
    asked, rest = read
    if not asked:
        asked, rest = _quantile(rest)
    if not asked:
        return []
    var = asked.pop("_var", "")
    found = next(((law, m) for law in LAWS for m in re.finditer(rf"(?<![\w]){law[2]}", rest) if (law[0] not in ("t", "f") or len(m[0]) > 1 or re.match(rf"\s*(?:[(_]|(?:con|de) {_N}|~)", rest[m.end():]))), None)      # una t o una F sueltas pueden ser el nombre de la variable
    if found is None:
        if var not in ("Z", "z"):
            return []
        dist, said, pars, keys = "normal", "normal de media 0 y desviación 1, que es lo que se entiende por Z", {"mu": "0", "sigma": "1"}, ()
    else:
        (dist, said, _pattern, keys), m = found
        pars = {}
        rest = rest[:m.start()] + " " + rest[m.end():]
        if dist == "lognormal":
            rest = _of_x_or_of_its_log(rest, inside="log" in m[0].lower() and "de x" in m[0].lower() or m[0].lower().startswith("ln"))
        if dist == "normal" and re.search(r"(?i)\b(?:estandar|tipificada|reducida)\b(?!\s*(?:de|=)?\s*\d)", rest) and not re.search(r"\d", rest):
            pars, keys = {"mu": "0", "sigma": "1"}, ()
    for key, words in keys:
        for name, pattern in ((key, words), _OTHER.get(dist, {}).get(key, (key, None))):
            if pattern is None or key in pars or name in pars:
                continue
            m = re.search(rf"(?<![\w]){'(?:' + pattern + ')'}(?![\w²^])\s*(?:=|:|(?i:de|es|igual a)(?=\s))?\s*(?P<v>{_N})(?![\w])", rest)
            m = m or (re.search(rf"(?<![\w.,])(?P<v>{_N})\s*(?:{pattern})(?![\w²^])", rest) if len(pattern) > 1 else None)
            if m:
                pars[name] = _value(m["v"])
                rest = rest[:m.start()] + " " + rest[m.end():]
    if dist == "lognormal" and not pars:                     # la media y la desviación de X
        for name, words in (("media_x", r"media|esperanza"), ("desviacion_x", r"desviacion(?: tipica| estandar)?"), ("varianza_x", r"varianza")):
            if m := re.search(rf"(?i)\b(?:{words})\s*(?:=|:|(?:de|es|igual a)(?=\s))?\s*(?P<v>{_N})(?![\w])", rest):
                pars[name] = _value(m["v"])
                rest = rest[:m.start()] + " " + rest[m.end():]
        said += ", con la media y la desviación de X" if pars else ""
    if not pars and keys:                                    # t(8), F(3, 10), entre 2 y 8
        listed = re.sub(r"[()\[\]]", " ", rest)
        alone = re.findall(rf"(?<![\w.,]){_N}(?![\w])", re.sub(r"[,;]\s+", " ", listed))
        if len(alone) == 1 and len(keys) == 2 and re.fullmatch(r"\d+,\d+", alone[0]):
            alone = alone[0].split(",")
        if len(alone) == len(keys) and dist not in ("gamma", "weibull", "hipergeometrica", "triangular", "pareto"):
            pars = {k: _value(v) for (k, _w), v in zip(keys, alone, strict=True)}
            rest = re.sub(r"\d+(?:[.,]\d+)*(?:\s*/\s*\d+)?(?:\s*%)?", " ", listed)
            rest = re.sub(rf"(?<!\w){_GL}(?!\w)", " ", rest)
    if keys and len(pars) != len(keys):
        return []
    left = [w for w in re.findall(r"\d+|[^\W\d_]+", rest.lower()) if w not in _FILLER]
    if left or re.search(r"[<>=]", rest.replace("k =", " ")):
        return []
    why = f"Una ley {said}" if not said.startswith(("t de", "F de", "χ")) else f"Una {said}"
    return [Guess("variable_aleatoria", {"dist": dist, "parametros": pars, **asked}, why)]


__all__ = ["LAWS", "named_law"]

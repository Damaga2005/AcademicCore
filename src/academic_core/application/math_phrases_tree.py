# SPDX-License-Identifier: MIT
"""Probabilidad total y Bayes contadas con palabras: dos o más grupos y algo que pasa en cada uno.

Se lee qué se pide (que pase, de qué grupo es si ha pasado, que pase dentro de un grupo, o las dos cosas a la vez) y si
se habla de que pase o de que no pase. «Aprueban» y «suspenden» son lo contrario; dos verbos que no se sabe si lo son, no se juntan.
"""

from __future__ import annotations

import re
from fractions import Fraction

from academic_core.application.math_phrases_base import Guess
from academic_core.application.math_phrases_words import ASK, content, num

_PC = r"(\d+(?:[.,]\d+)?)\s*(?:%|por ciento)"
_OPPOSITE = (
    (r"aprueb\w*|aprob\w*", r"suspend\w*|suspens\w*"),
    (r"puntual(?:es|mente)?", r"tarde|con retraso"),
    (r"defectuos\w*|averiad\w*|rot[oa]s?|erroneas?|fallid[oa]s?|mal[oa]s?|defectos?", r"buen[oa]s?|correct[oa]s?"),
    (r"enferm[oa]s?", r"san[oa]s?"),
    (r"positiv[oa]s?", r"negativ[oa]s?"),
    (r"aciert\w*|acert\w*", r"fall(?:a|an|e|en|ar|ado|ados)"),
)
_IS = r"(?:es|sea|son|sean|fue|fuera|era|haya sido|viv\w+|proced\w+|ven\w+|vien\w+|proven\w+|provien\w+)"
_PICK = r"(?:elig|elegi|escog|seleccion|tom[ae]|cog[ei]|extra[ei])\w*"
_FILLER = re.compile(rf"\b(?:{_PICK} (?:a )?una? [a-zñ]+|(?:un|una|uno) [a-zñ]+ (?:{_PICK} )?al azar|hecho|hizo|fabricado|fabrico|producido|produjo|se|y|resulta(?:do)?|resulto|sabe|observa|ha|han|hay|haya|que|un|una|uno|cual|es|la|el|al azar|aleatoriamente|calcul\w*|hall\w*|determin\w*|averigu\w*|{_PICK}|si|sabiendo|dado|cuando|probabilidad|porcentaje|esta|este|dich[oa]|tambien|sea|haber|ser|persona|individuo|pieza)\b")


def _sense(text: str) -> tuple[object, bool] | None:
    """(de qué se habla, si pasa): «no aprueban» y «suspenden» dan lo mismo."""
    for i, pair in enumerate(_OPPOSITE):
        hits = [(m, side) for side, p in enumerate(pair) for m in re.finditer(rf"\b(?:{p})\b", text)]
        if hits:
            if len(hits) != 1:
                return None
            m, side = hits[0]
            no = len(re.findall(r"\bno\b", text[:m.start()]))
            return (i, (side == 0) != (no == 1)) if no < 2 else None
    no = len(re.findall(r"\bno\b", text))
    words = frozenset(content(text))
    return (words, no == 0) if words and no < 2 else None


def _alike(a: str, b: str) -> bool:
    return min(len(a), len(b)) >= 3 and (a.startswith(b) or b.startswith(a))


def _same(said: object, asked: object) -> bool:
    if isinstance(said, int) or isinstance(asked, int):
        return said == asked
    return all(any(_alike(a, s) for s in said) for a in asked)


def _part(text: str, groups: dict[str, str], what: object, known: set[str]) -> tuple[list[str], bool | None] | None:
    """(grupos nombrados, si se dice que pasa o que no pasa) de un trozo de la pregunta; None si queda algo sin entender."""
    named = []
    if re.search(r"\b(?:o|ni|u)\b", text):
        return None
    for g, pattern in groups.items():
        if re.search(rf"\bno {_IS}?\s*(?:(?:de|en|por|una?|la|el|del)\s+)*{pattern}", text):
            return None
        if re.search(pattern, text):
            named.append(g)
            text = re.sub(pattern, " ", text)
    text = re.sub(r"\s+", " ", _FILLER.sub(" ", text))
    sense = _sense(text)
    if isinstance(what, frozenset) and sense and isinstance(sense[0], frozenset):      # fuera los nombres que ya salían en los datos
        rest = frozenset(w for w in sense[0] if any(_alike(w, s) for s in what) or not any(_alike(w, k) for k in known))
        sense = (rest, sense[1]) if rest else None
    elif isinstance(what, int) and sense and isinstance(sense[0], frozenset) and all(any(_alike(w, k) for k in known) for w in sense[0]):
        sense = None
    if isinstance(what, int) and sense and sense[0] == what:       # «ha aprobado y es rubio»: lo de rubio no se sabe tratar
        left = content(re.sub(r"\b(?:" + "|".join(_OPPOSITE[what]) + r")\b", " ", text))
        if any(not any(_alike(w, k) for k in known) for w in left):
            return None
    if sense is None:
        return None if re.search(r"\bno\b", text) else (named, None)
    return (named, sense[1]) if _same(what, sense[0]) else None


def _asked(tail: str, groups: dict[str, str], what: object, known: set[str]) -> tuple[str, str, bool] | None:
    """(qué se pide, de qué grupo, si se habla de que pase)."""
    found = list(re.finditer(ASK, tail))
    if len(found) != 1:
        return None
    after = tail[found[0].end():]
    cut = re.search(r"[,.;?]?\s+(?:si|sabiendo que|sabiendo|dado que|cuando|entre)\s", after)
    question, given = (after[:cut.start()], after[cut.end():]) if cut else (after, "")
    question = re.sub(r"^\s*(?:de )?(?:los |las )?(?!que\b)[a-zñ]+ que\b", " ", question)      # «porcentaje de alumnos que suspenden»
    q, c = (_part(x, groups, what, known) for x in (question, f"{tail[:found[0].start()]} {given}"))
    if q is None or c is None or len(q[0]) > 1 or len(c[0]) > 1:
        return None
    match (len(q[0]), q[1] is not None, len(c[0]), c[1] is not None):
        case (0, True, 0, False):
            return "total", "", bool(q[1])
        case (1, False, 0, True):
            return "grupo", q[0][0], bool(c[1])
        case (0, True, 1, False):
            return "dentro", c[0][0], bool(q[1])
        case (1, True, 0, False):
            return "ambas", q[0][0], bool(q[1])
    return None


def _tree(prior: dict[str, Fraction], happens: dict[str, Fraction], yes: str, no: str, asked: tuple[str, str, bool]) -> list[Guess]:
    kind, group, positive = asked
    given = happens if positive else {g: 1 - p for g, p in happens.items()}
    label = yes if positive else no
    pide = {"total": f"P({label})", "grupo": f"P({group} | {label})", "dentro": f"P({label} | {group})", "ambas": f"P({group} ∩ {label})"}[kind]
    entry = {"calculo": "bayes", "previas": {g: f"{float(p):.10g}" for g, p in prior.items()}, "verosimilitudes": {g: f"{float(p):.10g}" for g, p in given.items()}, "evidencia": label, "pide": pide}
    return [Guess("probabilidad", entry, "Probabilidad total y Bayes: por qué grupo ha podido venir")]


def _share(text: str) -> Fraction:
    return Fraction(num(text)) / 100


def _one_by_one(t: str) -> str:
    """«A hace el 60 % de las piezas con un 2 % de defectos y B el 40 % con un 5 %» → «A y B el 60% y el 40%, son defectuosas el 2% y el 5%»."""
    each = rf"(?:(?:la|una|otra|el|un|otro) )?(?:(?:maquina|fabrica|planta|linea|proveedor|taller|empresa|cadena) )?(?P<w>[a-e]) (?:(?:hace|produce|fabrica|elabora|monta|suministra) )?(?:el |un )?(?P<p>{_PC})(?: de (?:las |la |los )?(?:[a-zñ]+))?,? (?:con|y tiene) (?:un |el )?(?P<q>{_PC})(?: (?:de )?(?P<bad>defectos|defectuosas|fallos|piezas defectuosas|de ellas defectuosas))?"
    found = list(re.finditer(each, t))
    if len(found) < 2 or not any(m["bad"] for m in found) or any(re.sub(r"[\s,;y]", "", t[a.end():b.start()]) for a, b in zip(found, found[1:], strict=False)):
        return t
    join = lambda k, the="": ", ".join(m[k] for m in found[:-1]) + f" y {the}" + found[-1][k]  # noqa: E731
    return f"{t[:found[0].start()]} las maquinas {join('w')} hacen el {join('p', 'el ')} de las piezas y son defectuosas el {join('q', 'el ')}{t[found[-1].end():]}"


def machines(t: str) -> list[Guess]:
    """«Dos máquinas A y B hacen el 60 % y el 40 % de las piezas; son defectuosas el 2 % y el 5 %»."""
    t = _one_by_one(t)
    pcs = list(re.finditer(_PC, t))
    values = [_share(m[1]) for m in pcs]
    if len(values) not in (4, 6, 8) or len(re.findall(r"\d+(?:[.,]\d+)?", t)) != len(values) or re.search(r"\bresto\b", t):
        return []
    k = len(values) // 2
    names = re.search(r"\b([a-e]|[a-zñ]+)(?:\s*,\s*([a-e]))?(?:\s*,\s*([a-e]))?\s+(?:y|e)\s+([a-e])\b", t)
    who = [v.upper() for v in names.groups() if v] if names else []
    data, tail = t[:pcs[-1].end()], t[pcs[-1].end():]
    bad = re.search(r"\b(?:son|salen|resultan|estan) (?P<w>defectuosas?|averiadas?|rotas?|erroneas?|fallidas?|malas?|enferm[oa]s?|defectuosos?)\b", data + tail.split(".")[0])
    if len(who) != k or len(set(who)) != k or any(len(w) > 1 for w in who) or not bad or sum(values[:k]) != 1 or re.search(r"\bno\b", data):
        return []
    tail = re.sub(r"^[^.;]*\b(?:son|salen|resultan|estan) \w+", "", tail)
    groups = {w: rf"\b(?:(?:de|por|en|la|maquina|fabrica|planta|linea|proveedor|taller|empresa|cadena)\s+)+{w.lower()}\b" for w in who}
    asked = _asked(tail, groups, (_sense(bad["w"]) or (None,))[0], content(data))
    word = re.sub(r"s$", "", bad["w"])
    return _tree(dict(zip(who, values[:k], strict=True)), dict(zip(who, values[k:], strict=True)), word, f"no {word}", asked) if asked else []


def _described(t: str) -> str:
    """«El 85 % viven en la localidad y el resto en pueblos. El 75 % de los que vienen de fuera de la localidad…» con cada grupo por su nombre.

    Los grupos se dicen con una frase entera y luego con otra. Se queda una palabra de cada uno, y «fuera de» la primera es el segundo.
    """
    m = re.search(rf"{_PC} (?:de (?:los|las) (?P<who>[a-zñ]+)(?P<pop> del? (?:un |una |la |el )?[a-zñ]+)? (?P<one>[^.;%]+?)),? y (?:el resto|los demas|las demas) (?P<two>[^.;%]+)\.", t)
    if not m:
        return t
    pop = m["pop"].split()[-1] if m["pop"] else ""
    first = re.split(r"\b(?:en (?:la|el) que|donde|que)\b", m["one"])[0]
    names = [[w for w in re.findall(r"[a-zñ]{5,}", x) if w not in ("misma", "mismo", pop) and not re.match(_IS + "$", w)] for x in (first, m["two"])]
    if not names[0] or not names[1] or _alike(names[0][-1], names[1][0]):
        return t
    a, b = names[0][-1], names[1][0]

    def group(text: str) -> str | None:
        text = re.sub(rf"\b(?:fuera|lejos) (?:de |del )(?:la |el |su )?(?:misma |mismo )?{a}\b", b, text)
        hits = {g for g, ws in ((a, [a]), (b, names[1])) for w in re.findall(r"[a-zñ]{5,}", text) if any(_alike(re.sub("s$", "", w), re.sub("s$", "", x)) for x in ws)}
        return hits.pop() if len(hits) == 1 else None

    words = "|".join(p for pair in _OPPOSITE for p in pair)
    clause = re.compile(rf"(?P<pc>{_PC}) de (?:los|las) {m['who']} que (?P<who>[^.;%]+?) (?P<what>[a-zñ]+ (?:{words})\b[^.;%]*?)(?=,| y (?:el |un )\d|\.)")
    out, last, groups = [], m.end(), []
    for c in clause.finditer(t, m.end()):
        groups.append(group(c["who"]))
        if groups[-1] is None:
            return t
        out += [t[last:c.start()], f"{c['pc']} de los {groups[-1]} {c['what']}"]
        last = c.end()
    if sorted(map(str, groups)) != sorted((a, b)):
        return t
    tail = t[last:]
    if m["pop"]:
        tail = re.sub(rf"\b(?:de |del )(?:un |una |la |el )?{pop}\b", " ", tail)
    tail = re.sub(rf"\b(?:fuera|lejos) (?:de |del )(?:la |el |su )?{a}\b", b, tail)
    for w in names[1][1:]:
        tail = re.sub(rf"\b(?:del? )?{w}\b", " ", tail)
    tail = re.sub(rf"\ben (?:la |el )?(?:misma |mismo )({a})\b", r"en \1", tail)
    tail = re.sub(rf"\b({_PICK} (?:a )?una? {re.sub('e?s$', '', m['who'])}[a-z]*) (?:de |del )(?:el |la |un |una |ese |esa )?[a-zñ]+(?= al azar)", r"\1", tail)
    whole = re.sub(r"\bpor la (?:manana|tarde|noche)\b", " ", f"{''.join(out)}{tail}")
    return re.sub(r"\s+", " ", f"{t[:m.start()]}{m[1]}% son {a} y el resto {b}.{whole}").strip()


def two_groups(t: str) -> list[Guess]:
    """«El 40 % son mujeres. El 30 % de las mujeres y el 20 % de los hombres juegan al tenis»."""
    group = r"de (?:los|las) (?:de (?:la |los |las )?|del )?([a-zñ]+)"
    pair = re.compile(rf"{_PC} {group}(?P<first>[^%.;\d]*?)(?:,| y| e| mientras que|\.)\s*(?:el |un )?{_PC} {group}\s+(?P<what>(?:(?!, (?:calcul|hall|cual|si|que|determin))[^.;?\d])+)")
    t = _described(t)
    given, prior, before = None, [], ""
    turned = re.compile(rf"(?P<what>[^.;%\d]+?)\s+(?:en|a|al)\s+(?:el |un )?{_PC} {group}\s*(?:,|y|e|,? pero|,? mientras que)\s+(?:tambien )?(?:en|a|al)\s+(?:el |un )?{_PC} {group}")
    t = re.sub(rf"([^.;%]*\benfermedad\b[^.;%]*?) afecta al? {_PC} (?=de )", lambda m: f"el {m[2]}% enfermos ", t) if "enfermos" in t else t
    if m := turned.search(t):                                    # «el test da positivo en el 99 % de los enfermos y en el 2 % de los sanos»
        what = re.sub(r"^.*\b(?:el|la|un|una) (?=(?:test|prueba|analisis|detector|alarma)\b)", "", m["what"].strip(" ,"))
        t = f"{t[:m.start()]} . el {m[2]}% de los {m[3]} {what} y el {m[4]}% de los {m[5]} {what}{t[m.end():]}"
        if {m[3], m[5]} == {"enfermos", "sanos"}:
            t = re.sub(r"%(?= de (?:la|los|las|una) [^.;%]*\b(?:tienen?|padecen?|sufren?|esta enferm|estan enferm)[^.;%]*)", "% enfermos", t, count=1)
    for start in re.finditer(r"\d+(?:[.,]\d+)?\s*%", t):
        given, before = pair.match(t, start.start()), t[:start.start()]
        prior = re.findall(rf"{_PC}[^%.;\d]*?\b({given[2]}|{given[5]})\b", before) if given and given[2] != given[5] else []
        if prior:
            break
    if not given or not prior or len(re.findall(r"\d+(?:[.,]\d+)?", t)) != 2 + len(prior) or len({g for _p, g in prior}) != len(prior):
        return []
    a, b = given[2], given[5]
    p = {g: _share(v) for v, g in prior}
    p.setdefault(a, 1 - p.get(b, Fraction(0)))
    p.setdefault(b, 1 - p[a])
    rest = re.search(r"\bresto\b([^.;%]*)", before)
    if sum(p.values()) != 1 or not all(0 <= v <= 1 for v in p.values()) or rest and len(prior) == 1 and not re.search(rf"\b{b if prior[0][1] == a else a}\b", rest[1]):
        return []
    second = given["what"].strip(" ,.")
    first = re.sub(r"^\W+|\W+$", "", given["first"]) or second
    said = [_sense(first), _sense(second)]
    if None in said or not (_same(said[0][0], said[1][0]) and _same(said[1][0], said[0][0])):
        return []                                               # no se sabe si los dos porcentajes hablan de lo mismo
    happens = {g: _share(v) if s[1] else 1 - _share(v) for g, v, s in ((a, given[1], said[0]), (b, given[4], said[1]))}
    words = {s[1]: w for w, s in ((first, said[0]), (second, said[1]))}
    yes = words.get(True) or re.sub(r"^no ", "", words[False]) if True in words or words[False].startswith("no ") else f"no {words[False]}"
    no = words.get(False) or (re.sub(r"positiv", "negativ", yes) if "positiv" in yes else f"no {yes}")
    groups = {g: rf"\b(?:{'|'.join(dict.fromkeys((g, re.sub('s$', '', g), re.sub('es$', '', g))))})\b" for g in (a, b)}
    asked = _asked(t[given.end():], groups, said[1][0], content(f"{before} {first} {second}"))
    return _tree({a: p[a], b: p[b]}, happens, yes, no, asked) if asked else []


__all__ = ["machines", "two_groups"]
